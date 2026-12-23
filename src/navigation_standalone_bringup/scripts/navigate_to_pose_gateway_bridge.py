#!/usr/bin/env python3
"""Proxy NavigateToPose through Gateway admission and Coordinator authority.

Public action: /navigation/gated_navigate_to_pose
Upstream Nav2 action: /navigate_to_pose

The bridge reserves the operation, binds the caller's UUID, marks it executing,
and waits for the matching authorized Coordinator protocol before forwarding the
goal. Cancellation revokes Gateway authority before requesting Nav2 cancel.

This node publishes no Twist and does not connect authorized velocity to the
Mock base or any physical motion sink.
"""

import json
import threading
import time
import uuid

import rclpy
from action_msgs.msg import GoalStatus
from nav2_msgs.action import NavigateToPose
from rclpy.action import (
    ActionClient,
    ActionServer,
    CancelResponse,
    GoalResponse,
)
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from std_msgs.msg import String


class NavigateToPoseGatewayBridge(Node):
    """Single-goal, Gateway-first proxy for Nav2 NavigateToPose."""

    def __init__(self):
        super().__init__("navigate_to_pose_gateway_bridge")
        self.declare_parameter(
            "public_action_name", "/navigation/gated_navigate_to_pose"
        )
        self.declare_parameter("nav2_action_name", "/navigate_to_pose")
        self.declare_parameter(
            "gateway_request_topic", "/navigation/action_gateway/request"
        )
        self.declare_parameter(
            "gateway_response_topic", "/navigation/action_gateway/response"
        )
        self.declare_parameter(
            "coordinator_protocol_topic", "/navigation/coordinator/protocol"
        )
        self.declare_parameter("gateway_response_timeout_sec", 2.0)
        self.declare_parameter("protocol_timeout_sec", 2.0)
        self.declare_parameter("nav2_server_timeout_sec", 15.0)

        public_name = str(self.get_parameter("public_action_name").value)
        nav2_name = str(self.get_parameter("nav2_action_name").value)
        request_topic = str(self.get_parameter("gateway_request_topic").value)
        response_topic = str(self.get_parameter("gateway_response_topic").value)
        protocol_topic = str(
            self.get_parameter("coordinator_protocol_topic").value
        )
        self._gateway_timeout = float(
            self.get_parameter("gateway_response_timeout_sec").value
        )
        self._protocol_timeout = float(
            self.get_parameter("protocol_timeout_sec").value
        )
        self._nav2_timeout = float(
            self.get_parameter("nav2_server_timeout_sec").value
        )
        if min(
            self._gateway_timeout,
            self._protocol_timeout,
            self._nav2_timeout,
        ) <= 0.0:
            raise ValueError("bridge timeouts must be positive")

        self._callback_group = ReentrantCallbackGroup()
        self._lock = threading.RLock()
        self._protocol_condition = threading.Condition(self._lock)
        self._pending_requests = {}
        self._latest_protocol = None
        self._contexts = {}
        self._active_goal_uuid = ""
        self._pending_goal = False

        self._gateway_request_pub = self.create_publisher(
            String, request_topic, 10
        )
        self._gateway_response_sub = self.create_subscription(
            String,
            response_topic,
            self._on_gateway_response,
            20,
            callback_group=self._callback_group,
        )
        self._protocol_sub = self.create_subscription(
            String,
            protocol_topic,
            self._on_protocol,
            20,
            callback_group=self._callback_group,
        )
        self._nav2_client = ActionClient(
            self,
            NavigateToPose,
            nav2_name,
            callback_group=self._callback_group,
        )
        self._action_server = ActionServer(
            self,
            NavigateToPose,
            public_name,
            execute_callback=self._execute,
            goal_callback=self._goal,
            cancel_callback=self._cancel,
            handle_accepted_callback=self._handle_accepted,
            callback_group=self._callback_group,
        )
        self.get_logger().warning(
            "NavigateToPose Gateway bridge ready: "
            f"{public_name} -> {nav2_name}; matching Coordinator authority "
            "is required before forwarding; no motion sink is connected."
        )

    @staticmethod
    def _goal_uuid(goal_handle):
        return bytes(goal_handle.goal_id.uuid).hex()

    def _goal(self, request):
        del request
        with self._lock:
            if self._pending_goal or self._active_goal_uuid:
                self.get_logger().warning(
                    "Rejecting NavigateToPose goal: operation slot occupied"
                )
                return GoalResponse.REJECT
            self._pending_goal = True
        return GoalResponse.ACCEPT

    def _handle_accepted(self, goal_handle):
        goal_uuid = self._goal_uuid(goal_handle)
        context = {
            "goal_handle": goal_handle,
            "goal_uuid": goal_uuid,
            "reservation_id": uuid.uuid4().hex,
            "cancel_requested": threading.Event(),
            "nav2_goal_handle": None,
        }
        with self._lock:
            self._pending_goal = False
            self._active_goal_uuid = goal_uuid
            self._contexts[goal_uuid] = context
        goal_handle.execute()

    def _on_gateway_response(self, message):
        try:
            response = json.loads(message.data)
        except (TypeError, ValueError):
            return
        if not isinstance(response, dict):
            return
        request_id = response.get("request_id")
        with self._lock:
            pending = self._pending_requests.get(request_id)
            if pending is not None:
                pending["response"] = response
                pending["event"].set()

    def _on_protocol(self, message):
        try:
            protocol = json.loads(message.data)
        except (TypeError, ValueError):
            return
        if not isinstance(protocol, dict):
            return
        with self._protocol_condition:
            self._latest_protocol = protocol
            self._protocol_condition.notify_all()

    def _gateway_event(self, event, **fields):
        request_id = uuid.uuid4().hex
        payload = {"event": event, "request_id": request_id, **fields}
        pending = {"event": threading.Event(), "response": None}
        with self._lock:
            self._pending_requests[request_id] = pending

        message = String()
        message.data = json.dumps(
            payload, separators=(",", ":"), sort_keys=True
        )
        self._gateway_request_pub.publish(message)
        try:
            if not pending["event"].wait(self._gateway_timeout):
                raise TimeoutError(
                    f"Action Gateway did not reply to {event}"
                )
            response = pending["response"]
            if not isinstance(response, dict):
                raise RuntimeError(
                    f"Action Gateway returned invalid {event} response"
                )
            return response
        finally:
            with self._lock:
                self._pending_requests.pop(request_id, None)

    def _wait_for_protocol(self, goal_uuid, context):
        deadline = time.monotonic() + self._protocol_timeout
        with self._protocol_condition:
            while True:
                if context["cancel_requested"].is_set():
                    return False
                protocol = self._latest_protocol
                if (
                    protocol is not None
                    and protocol.get("authorized") is True
                    and protocol.get("source") == "nav"
                    and protocol.get("action_type") == "navigate_to_pose"
                    and protocol.get("goal_uuid") == goal_uuid
                    and protocol.get("phase") == "executing"
                ):
                    return True
                remaining = deadline - time.monotonic()
                if remaining <= 0.0:
                    return False
                self._protocol_condition.wait(min(0.05, remaining))

    def _wait_future(self, future, timeout_sec, description):
        done = threading.Event()
        future.add_done_callback(lambda _: done.set())
        if not done.wait(timeout_sec):
            raise TimeoutError(f"Timed out waiting for {description}")
        return future.result()

    @staticmethod
    def _set_result_error(result, message):
        if hasattr(result, "error_msg"):
            result.error_msg = str(message)[:256]
        if hasattr(result, "error_code"):
            result.error_code = 1

    def _feedback(self, goal_handle, feedback_message):
        try:
            goal_handle.publish_feedback(feedback_message.feedback)
        except Exception as exc:
            self.get_logger().warning(f"Could not relay Nav2 feedback: {exc}")

    def _cleanup(self, context, bound):
        goal_uuid = context["goal_uuid"]
        try:
            if bound:
                response = self._gateway_event(
                    "finish", goal_uuid=goal_uuid
                )
            else:
                response = self._gateway_event(
                    "release_reservation",
                    reservation_id=context["reservation_id"],
                )
            if response.get("accepted") is not True:
                self.get_logger().error(
                    f"Gateway cleanup rejected for {goal_uuid}: {response}"
                )
        except Exception as exc:
            self.get_logger().error(
                f"Gateway cleanup failed for {goal_uuid}: {exc}"
            )
        finally:
            with self._lock:
                self._contexts.pop(goal_uuid, None)
                if self._active_goal_uuid == goal_uuid:
                    self._active_goal_uuid = ""
                self._pending_goal = False

    def _execute(self, goal_handle):
        goal_uuid = self._goal_uuid(goal_handle)
        with self._lock:
            context = self._contexts.get(goal_uuid)
        result = NavigateToPose.Result()
        if context is None:
            self._set_result_error(result, "bridge_context_missing")
            goal_handle.abort()
            return result

        reserved = False
        bound = False
        try:
            reserve = self._gateway_event(
                "reserve",
                action_type="navigate_to_pose",
                reservation_id=context["reservation_id"],
            )
            if reserve.get("accepted") is not True:
                raise RuntimeError(
                    f"Gateway reservation rejected: {reserve.get('reason')}"
                )
            reserved = True

            binding = self._gateway_event(
                "bind_goal",
                reservation_id=context["reservation_id"],
                goal_uuid=goal_uuid,
            )
            if binding.get("accepted") is not True:
                raise RuntimeError(
                    f"Gateway UUID binding rejected: {binding.get('reason')}"
                )
            bound = True

            executing = self._gateway_event(
                "mark_executing", goal_uuid=goal_uuid
            )
            if executing.get("accepted") is not True:
                raise RuntimeError(
                    "Gateway execution transition rejected: "
                    f"{executing.get('reason')}"
                )

            if not self._wait_for_protocol(goal_uuid, context):
                raise TimeoutError(
                    "Coordinator did not authorize this exact goal UUID "
                    "before Nav2 forwarding"
                )
            if context["cancel_requested"].is_set():
                raise RuntimeError("goal canceled before Nav2 forwarding")

            if not self._nav2_client.wait_for_server(
                timeout_sec=self._nav2_timeout
            ):
                raise TimeoutError("Nav2 NavigateToPose server unavailable")

            # Reuse the caller UUID so Gateway/proxy/Nav2 share one identity.
            future = self._nav2_client.send_goal_async(
                goal_handle.request,
                feedback_callback=lambda feedback: self._feedback(
                    goal_handle, feedback
                ),
                goal_uuid=goal_handle.goal_id,
            )
            nav2_goal_handle = self._wait_future(
                future, self._nav2_timeout, "Nav2 goal acceptance"
            )
            if not nav2_goal_handle.accepted:
                raise RuntimeError("Nav2 rejected the authorized goal")

            with self._lock:
                context["nav2_goal_handle"] = nav2_goal_handle

            if context["cancel_requested"].is_set():
                self._wait_future(
                    nav2_goal_handle.cancel_goal_async(),
                    5.0,
                    "Nav2 cancel after early proxy cancel",
                )

            wrapped = self._wait_future(
                nav2_goal_handle.get_result_async(),
                180.0,
                "Nav2 NavigateToPose result",
            )
            result = wrapped.result
            if wrapped.status == GoalStatus.STATUS_SUCCEEDED:
                goal_handle.succeed()
            elif wrapped.status == GoalStatus.STATUS_CANCELED:
                goal_handle.canceled()
            else:
                goal_handle.abort()
            return result

        except Exception as exc:
            self.get_logger().error(
                f"NavigateToPose bridge failed for {goal_uuid}: {exc}"
            )
            self._set_result_error(result, exc)
            if context["cancel_requested"].is_set():
                goal_handle.canceled()
            else:
                goal_handle.abort()
            return result
        finally:
            if reserved:
                self._cleanup(context, bound)
            else:
                with self._lock:
                    self._contexts.pop(goal_uuid, None)
                    if self._active_goal_uuid == goal_uuid:
                        self._active_goal_uuid = ""
                    self._pending_goal = False

    def _cancel(self, goal_handle):
        goal_uuid = self._goal_uuid(goal_handle)
        with self._lock:
            context = self._contexts.get(goal_uuid)
        if context is None:
            return CancelResponse.REJECT

        try:
            response = self._gateway_event(
                "request_cancel", goal_uuid=goal_uuid
            )
        except Exception as exc:
            self.get_logger().error(
                f"Could not revoke Gateway authority for cancel: {exc}"
            )
            return CancelResponse.REJECT
        if response.get("accepted") is not True:
            self.get_logger().warning(
                f"Gateway rejected cancel for {goal_uuid}: {response}"
            )
            return CancelResponse.REJECT

        context["cancel_requested"].set()
        with self._protocol_condition:
            self._protocol_condition.notify_all()

        nav2_goal_handle = context.get("nav2_goal_handle")
        if nav2_goal_handle is not None:
            try:
                response = self._wait_future(
                    nav2_goal_handle.cancel_goal_async(),
                    5.0,
                    "upstream Nav2 cancellation acknowledgement",
                )
                if not response.goals_canceling:
                    self.get_logger().warning(
                        "Nav2 did not report an active canceling goal; "
                        "Gateway authority has already been revoked"
                    )
            except Exception as exc:
                self.get_logger().error(
                    f"Upstream Nav2 cancellation request failed: {exc}"
                )
                return CancelResponse.REJECT
        return CancelResponse.ACCEPT


def main(args=None):
    rclpy.init(args=args)
    node = NavigateToPoseGatewayBridge()
    executor = MultiThreadedExecutor(num_threads=6)
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
