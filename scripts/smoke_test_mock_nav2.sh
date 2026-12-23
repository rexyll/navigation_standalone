#!/usr/bin/env bash
set -Ee

# ROS setup hooks may read optional variables before assigning them.
# Source ROS and workspace environments before enabling nounset.
set +u
source /opt/ros/jazzy/setup.bash
source install/setup.bash
set -u
set -o pipefail

export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-84}"
export RMW_IMPLEMENTATION="${RMW_IMPLEMENTATION:-rmw_fastrtps_cpp}"

LOG_DIR="${RUNNER_TEMP:-/tmp}/navigation-standalone-smoke"
mkdir -p "$LOG_DIR"
LAUNCH_LOG="$LOG_DIR/mock_nav2_launch.log"
DIAG_LOG="$LOG_DIR/navigation_diagnostics.log"
GOAL_LOG="$LOG_DIR/navigate_to_pose.log"
LIFECYCLE_LOG="$LOG_DIR/lifecycle_states.log"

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
  local state
  if ! state="$(timeout 8s ros2 lifecycle get "$node" 2>&1)"; then
    printf "%s: lifecycle query failed: %s\\n" "$node" "$state" | tee -a "$LIFECYCLE_LOG"
    fail_with_logs "failed to query lifecycle state for $node"
  fi
  printf "%s: %s\\n" "$node" "$state" | tee -a "$LIFECYCLE_LOG"
  if ! grep -qE '^active([[:space:]]|$)' <<<"$state"; then
    fail_with_logs "$node is not active"
  fi
}

: >"$LIFECYCLE_LOG"
for node in \\
  /map_server \\
  /controller_server \\
  /smoother_server \\
  /planner_server \\
  /behavior_server \\
  /bt_navigator \\
  /waypoint_follower \\
  /velocity_smoother \\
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

GOAL_YAML='{
  pose: {
    header: {frame_id: map},
    pose: {
      position: {x: 1.50, y: 1.50, z: 0.0},
      orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}
    }
  }
}'

if ! timeout 100s ros2 action send_goal --feedback \
  /navigate_to_pose \
  nav2_msgs/action/NavigateToPose \
  "$GOAL_YAML" >"$GOAL_LOG" 2>&1; then
  fail_with_logs "NavigateToPose command failed or timed out"
fi

if ! grep -q "Goal finished with status: SUCCEEDED" "$GOAL_LOG"; then
  fail_with_logs "NavigateToPose did not return SUCCEEDED"
fi

echo "Mock Nav2 smoke test passed: diagnostics fresh and NavigateToPose succeeded."
