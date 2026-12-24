#!/usr/bin/env bash
set -Ee

# ROS setup hooks may read optional variables before assigning them.
# Source ROS and workspace environments before enabling nounset.
set +u
source /opt/ros/jazzy/setup.bash
source install/setup.bash
set -u
set -o pipefail

source scripts/m1_smoke_environment.sh
ROS_DOMAIN_ID="$(m1_select_ros_domain_id)"
M1_ROS_DOMAIN_ID="$ROS_DOMAIN_ID"
export ROS_DOMAIN_ID M1_ROS_DOMAIN_ID
export RMW_IMPLEMENTATION="${RMW_IMPLEMENTATION:-rmw_fastrtps_cpp}"

LOG_DIR="$(m1_create_smoke_log_dir)"
echo "Mock Nav2 smoke ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
echo "Mock Nav2 smoke log directory=$LOG_DIR"
LAUNCH_LOG="$LOG_DIR/mock_nav2_launch.log"
DIAG_LOG="$LOG_DIR/navigation_diagnostics.log"
GOAL_LOG="$LOG_DIR/navigate_to_pose.log"
LIFECYCLE_LOG="$LOG_DIR/lifecycle_states.log"
CANCEL_LOG="$LOG_DIR/navigate_to_pose_cancel.log"
DEADLINE_LOG="$LOG_DIR/navigate_to_pose_deadline.log"
NODE_EXIT_LOG="$LOG_DIR/nav2_node_exit.log"
RECOVERY_LOG="$LOG_DIR/navigate_to_pose_recovery_failure.log"
INPUT_FAULT_LOG="$LOG_DIR/navigation_input_fault_injection.log"
GATE_LOG="$LOG_DIR/mock_motion_safety_gate.log"
POINTCLOUD_LOG="$LOG_DIR/pointcloud2_contract.log"
WRAPPERS_LOG="$LOG_DIR/safety_core_wrappers_runtime.log"
BRIDGE_LOG="$LOG_DIR/nav2_action_gateway_bridge_runtime.log"
COMMAND_PATH_LOG="$LOG_DIR/mock_command_path_probe.log"

for log_path in \
  "$LAUNCH_LOG" "$DIAG_LOG" "$GOAL_LOG" "$LIFECYCLE_LOG" "$CANCEL_LOG" \
  "$DEADLINE_LOG" "$NODE_EXIT_LOG" "$RECOVERY_LOG" "$INPUT_FAULT_LOG" \
  "$GATE_LOG" "$POINTCLOUD_LOG" "$WRAPPERS_LOG" "$BRIDGE_LOG" \
  "$COMMAND_PATH_LOG"; do
  : >"$log_path"
done

ros2 launch navigation_standalone_bringup mock_nav2.launch.py start_rviz:=false \
  >"$LAUNCH_LOG" 2>&1 &
LAUNCH_PID=$!

cleanup() {
  if kill -0 "$LAUNCH_PID" 2>/dev/null; then
    kill -INT "$LAUNCH_PID" 2>/dev/null || true
    for _ in $(seq 1 10); do
      if ! kill -0 "$LAUNCH_PID" 2>/dev/null; then
        break
      fi
      sleep 1
    done
    kill -TERM "$LAUNCH_PID" 2>/dev/null || true
  fi
  wait "$LAUNCH_PID" 2>/dev/null || true
}
trap cleanup EXIT

fail_with_logs() {
  echo "Mock Nav2 smoke test failed: $1" >&2
  echo "===== Nav2 launch log =====" >&2
  tail -n 250 "$LAUNCH_LOG" >&2 || true
  echo "===== diagnostics log =====" >&2
  cat "$DIAG_LOG" >&2 || true
  echo "===== lifecycle states =====" >&2
  cat "$LIFECYCLE_LOG" >&2 || true
  echo "===== NavigateToPose log =====" >&2
  cat "$GOAL_LOG" >&2 || true
  echo "===== cancellation log =====" >&2
  cat "$CANCEL_LOG" >&2 || true
  echo "===== application deadline log =====" >&2
  cat "$DEADLINE_LOG" >&2 || true
  echo "===== Nav2 node exit log =====" >&2
  cat "$NODE_EXIT_LOG" >&2 || true
  echo "===== Nav2 recovery failure log =====" >&2
  cat "$RECOVERY_LOG" >&2 || true
  echo "===== navigation input fault-injection log =====" >&2
  cat "$INPUT_FAULT_LOG" >&2 || true
  echo "===== PointCloud2 contract log =====" >&2
  cat "$POINTCLOUD_LOG" >&2 || true
  echo "===== Mock Motion Safety Gate log =====" >&2
  cat "$GATE_LOG" >&2 || true
  echo "===== Safety-core wrapper runtime log =====" >&2
  cat "$WRAPPERS_LOG" >&2 || true
  echo "===== Nav2 Action Gateway bridge runtime log =====" >&2
  cat "$BRIDGE_LOG" >&2 || true
  echo "===== Mock command path probe log =====" >&2
  cat "$COMMAND_PATH_LOG" >&2 || true
  exit 1
}

wait_for_action_server() {
  local deadline=$((SECONDS + 90))
  while (( SECONDS < deadline )); do
    if ! kill -0 "$LAUNCH_PID" 2>/dev/null; then
      fail_with_logs "ros2 launch exited before the action server became ready"
    fi
    if ros2 action list 2>/dev/null | grep -Fxq "/navigate_to_pose"; then
      return 0
    fi
    sleep 1
  done
  fail_with_logs "timed out waiting for /navigate_to_pose"
}

wait_for_action_server

check_lifecycle_state() {
  local node="$1"
  local state=""
  local deadline=$((SECONDS + 60))

  # The public Action Gateway starts before Nav2 lifecycle nodes. Finding the
  # proxy action server therefore does not mean map_server or Nav2 is ready.
  # Retry discovery and activation instead of treating transient Node not
  # found / inactive responses as a runtime failure.
  while (( SECONDS < deadline )); do
    if ! kill -0 "$LAUNCH_PID" 2>/dev/null; then
      fail_with_logs "ros2 launch exited while waiting for $node to become active"
    fi

    if state="$(timeout 3s ros2 lifecycle get "$node" 2>&1)"; then
      printf "%s: %s\n" "$node" "$state" | tee -a "$LIFECYCLE_LOG"
      if grep -qE '^active([[:space:]]|$)' <<<"$state"; then
        return 0
      fi
    else
      printf "%s: lifecycle service not ready yet: %s\n" "$node" "$state" | tee -a "$LIFECYCLE_LOG"
    fi
    sleep 1
  done

  fail_with_logs "$node did not become active within 60 seconds; last response: $state"
}

for node in \
  /map_server \
  /controller_server \
  /smoother_server \
  /planner_server \
  /behavior_server \
  /bt_navigator \
  /waypoint_follower \
  /velocity_smoother \
  /collision_monitor; do
  check_lifecycle_state "$node"
done

DIAG_DEADLINE=$((SECONDS + 25))
DIAG_FRESH=false
while (( SECONDS < DIAG_DEADLINE )); do
  timeout 5s ros2 topic echo --once /diagnostics/navigation_input >"$DIAG_LOG" 2>&1 || true
  if grep -q "all_navigation_inputs_fresh" "$DIAG_LOG"; then
    DIAG_FRESH=true
    break
  fi
  sleep 1
done
if [[ "$DIAG_FRESH" != "true" ]]; then
  fail_with_logs "navigation input monitor did not report all inputs fresh"
fi

send_navigation_goal() {
  local label="$1"
  local x="$2"
  local y="$3"
  local goal_yaml

  GOAL_LOG="$LOG_DIR/navigate_to_pose_${label}.log"
  goal_yaml="$(printf \
    '{ pose: { header: {frame_id: map}, pose: { position: {x: %s, y: %s, z: 0.0}, orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0} } } }' \
    "$x" "$y")"

  if ! timeout 100s ros2 action send_goal --feedback \
    /navigate_to_pose \
    nav2_msgs/action/NavigateToPose \
    "$goal_yaml" >"$GOAL_LOG" 2>&1; then
    fail_with_logs "NavigateToPose goal '$label' command failed or timed out"
  fi

  if ! grep -q "Goal finished with status: SUCCEEDED" "$GOAL_LOG"; then
    fail_with_logs "NavigateToPose goal '$label' did not return SUCCEEDED"
  fi

  echo "NavigateToPose goal '$label' succeeded at ($x, $y)."
}

# Consecutive goals exercise repeated planning, control, and goal completion.
if ! timeout 30s python3 scripts/test_mock_nav2_gate_command_path.py >"$COMMAND_PATH_LOG" 2>&1; then
  fail_with_logs "Mock Safety Gate command path probe failed: topic wiring, single sink publisher, or Mock movement check failed"
fi
cat "$COMMAND_PATH_LOG"

send_navigation_goal north_east 1.50 1.50
send_navigation_goal south_east 1.50 -1.50
send_navigation_goal south_west -1.50 -1.50

if ! timeout 45s python3 scripts/test_cancel_mock_nav2.py >"$CANCEL_LOG" 2>&1; then
  fail_with_logs "NavigateToPose cancellation or Mock base stop verification failed"
fi
cat "$CANCEL_LOG"

if ! timeout 45s python3 scripts/test_nav2_deadline_mock.py >"$DEADLINE_LOG" 2>&1; then
  fail_with_logs "application navigation deadline did not cancel and stop the Mock base"
fi
cat "$DEADLINE_LOG"

if ! timeout 45s python3 scripts/test_nav2_recovery_failure_mock.py >"$RECOVERY_LOG" 2>&1; then
  fail_with_logs "injected BT recovery branch did not fail and stop the Mock base safely"
fi
cat "$RECOVERY_LOG"

if ! timeout 90s python3 scripts/test_navigation_input_fault_injection.py >"$INPUT_FAULT_LOG" 2>&1; then
  fail_with_logs "navigation input fault-injection monitor failed to classify stale/invalid ROS inputs"
fi
cat "$INPUT_FAULT_LOG"

if ! timeout 90s python3 scripts/test_pointcloud2_contract.py >"$POINTCLOUD_LOG" 2>&1; then
  fail_with_logs "PointCloud2 structural diagnostics failed to classify valid/stale/invalid input layouts"
fi
cat "$POINTCLOUD_LOG"

if ! timeout 90s python3 scripts/test_mock_motion_safety_gate.py >"$GATE_LOG" 2>&1; then
  fail_with_logs "Mock Motion Safety Gate failed to block invalid/stale inputs or failed to resume safely"
fi
cat "$GATE_LOG"

if ! timeout 90s python3 scripts/test_safety_core_ros_wrappers.py >"$WRAPPERS_LOG" 2>&1; then
  fail_with_logs "Action Gateway/Command Coordinator/command authority ROS wrapper integration failed"
fi
cat "$WRAPPERS_LOG"

if ! timeout 180s python3 scripts/test_nav2_action_gateway_bridge.py >"$BRIDGE_LOG" 2>&1; then
  fail_with_logs "Nav2 NavigateToPose Action Gateway bridge failed lifecycle, authority, cancel, or zero-stop verification"
fi
cat "$BRIDGE_LOG"

if ! M1_NAV2_LAUNCH_PID="$LAUNCH_PID" timeout 90s python3 scripts/test_nav2_node_exit_mock.py >"$NODE_EXIT_LOG" 2>&1; then
  fail_with_logs "Nav2 controller_server exit did not terminate the active goal and stop the Mock base"
fi
cat "$NODE_EXIT_LOG"

echo "Mock Nav2 smoke test passed: diagnostics fresh, 3 consecutive goals succeeded, cancel/deadline/injected recovery failure/input diagnostics/Mock Safety Gate/Action Gateway bridge/controller_server exit were handled safely in the Mock runtime."
