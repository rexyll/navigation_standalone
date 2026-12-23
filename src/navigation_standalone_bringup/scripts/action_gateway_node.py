#!/usr/bin/env python3
"""ROS 2 adapter for the ROS-independent ActionGatewayCore.

Transport contract:
- Request: std_msgs/String JSON on /navigation/action_gateway/request.
- State:   std_msgs/String JSON on /navigation/action_gateway/state.
- Reply:   std_msgs/String JSON on /navigation/action_gateway/response.

This node reserves and reports operation state. It does not execute Nav2
actions itself and does not publish velocity commands.
"""

import json

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import String

from navigation_standalone_safety_core.action_gateway_core import (
    ActionGatewayCore,
)


class ActionGatewayNode(Node):
    """Single-operation, fail-closed ROS wrapper around ActionGatewayCore."""

    def __init__(self):
        super().__init__("action_gateway")
        self.declare_parameter(
            "request_topic", "/navigation/action_gateway/request"
        )
        self.declare_parameter(
            "state_topic", "/navigation/action_gateway/state"
        )
        self.declare_parameter(
            "response_topic", "/navigation/action_gateway/response"
        )
        self.declare_parameter("publish_rate_hz", 10.0)

        request_topic = str(self.get_parameter("request_topic").value)
        state_topic = str(self.get_parameter("state_topic").value)
        response_topic = str(self.get_parameter("response_topic").value)
        publish_rate = float(self.get_parameter("publish_rate_hz").value)
        if publish_rate <= 0.0:
            raise ValueError("publish_rate_hz must be positive")

        self._core = ActionGatewayCore()
        self._state_pub = self.create_publisher(String, state_topic, 10)
        self._response_pub = self.create_publisher(String, response_topic, 10)
        self._request_sub = self.create_subscription(
            String, request_topic, self._on_request, 10
        )
        self._timer = self.create_timer(
            1.0 / publish_rate, self._publish_state
        )
        self._publish_state()
        self.get_logger().info(
            "Action Gateway adapter ready; state is admission-only and "
            "no action execution or velocity output is attached."
        )

    def _snapshot_dict(self):
        operation = self._core.active_operation()
        if operation is None:
            return {
                "action_type": "none",
                "goal_uuid": "",
                "phase": "idle",
                "cancel_requested": False,
                "docking_feedback": None,
            }
        return {
            "action_type": operation.action_type,
            "goal_uuid": operation.goal_uuid or "",
            "phase": operation.phase,
            "cancel_requested": operation.cancel_requested,
            # Docking feedback is a separate, not-yet-wired adapter contract.
            # Null means the coordinator must not infer docking authority.
            "docking_feedback": None,
        }

    def _publish_state(self):
        message = String()
        message.data = json.dumps(
            self._snapshot_dict(),
            separators=(",", ":"),
            sort_keys=True,
        )
        self._state_pub.publish(message)

    @staticmethod
    def _validate_request(data):
        if not isinstance(data, dict):
            raise ValueError("request_not_object")
        event = data.get("event")
        if not isinstance(event, str):
            raise ValueError("event_missing_or_invalid")
        allowed = {
            "reserve": {"event", "action_type", "reservation_id", "request_id"},
            "bind_goal": {"event", "reservation_id", "goal_uuid", "request_id"},
            "mark_executing": {"event", "goal_uuid", "request_id"},
            "request_cancel": {"event", "goal_uuid", "request_id"},
            "finish": {"event", "goal_uuid", "request_id"},
            "release_reservation": {"event", "reservation_id", "request_id"},
        }
        if event not in allowed:
            raise ValueError("unsupported_event")
        if set(data) - allowed[event]:
            raise ValueError("unexpected_request_fields")
        request_id = data.get("request_id", "")
        if not isinstance(request_id, str) or len(request_id) > 128:
            raise ValueError("invalid_request_id")
        return event, request_id

    def _apply_request(self, data):
        event, request_id = self._validate_request(data)
        if event == "reserve":
            accepted = self._core.reserve(
                data.get("action_type"), data.get("reservation_id")
            )
        elif event == "bind_goal":
            accepted = self._core.bind_goal(
                data.get("reservation_id"), data.get("goal_uuid")
            )
        elif event == "mark_executing":
            accepted = self._core.mark_executing(data.get("goal_uuid"))
        elif event == "request_cancel":
            accepted = self._core.request_cancel(data.get("goal_uuid"))
        elif event == "finish":
            accepted = self._core.finish(data.get("goal_uuid"))
        elif event == "release_reservation":
            accepted = self._core.release_reservation(
                data.get("reservation_id")
            )
        else:
            raise ValueError("unsupported_event")

        return {
            "request_id": request_id,
            "event": event,
            "accepted": bool(accepted),
            "reason": "accepted" if accepted else "operation_state_rejected",
            "active_operation": self._active_operation_dict(),
        }

    def _active_operation_dict(self):
        operation = self._core.active_operation()
        if operation is None:
            return None
        return {
            "action_type": operation.action_type,
            "reservation_id": operation.reservation_id,
            "goal_uuid": operation.goal_uuid,
            "phase": operation.phase,
            "cancel_requested": operation.cancel_requested,
        }

    def _on_request(self, message):
        try:
            data = json.loads(message.data)
            response = self._apply_request(data)
        except (TypeError, ValueError, KeyError) as exc:
            response = {
                "request_id": (
                    data.get("request_id", "")
                    if isinstance(locals().get("data"), dict)
                    else ""
                ),
                "event": (
                    data.get("event", "")
                    if isinstance(locals().get("data"), dict)
                    else ""
                ),
                "accepted": False,
                "reason": str(exc) or "invalid_request",
                "active_operation": self._active_operation_dict(),
            }
        result = String()
        result.data = json.dumps(
            response, separators=(",", ":"), sort_keys=True
        )
        self._response_pub.publish(result)
        self._publish_state()


def main(args=None):
    rclpy.init(args=args)
    node = ActionGatewayNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
