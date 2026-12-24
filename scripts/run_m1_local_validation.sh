#!/usr/bin/env bash
set -Eeuo pipefail

# Reproducible local M1 validation for a native ROS 2 Jazzy desktop/VM.
# Software Mock only: no vendor SDK, physical robot or real motion sink.

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$ROOT" ]]; then
  echo "ERROR: run inside the navigation_standalone Git checkout." >&2
  exit 2
fi
cd "$ROOT"

STARTED_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RESULT_DIR="$ROOT/artifacts/m1-local/$STAMP"
mkdir -p "$RESULT_DIR"
RUN_LOG="$RESULT_DIR/run.log"
REPORT="$RESULT_DIR/report.md"
ROS_DOCTOR="$RESULT_DIR/ros2-doctor.txt"
FAILED_COMMAND="not recorded"
FINAL_STATUS="FAIL"
COMMIT_SHA="$(git rev-parse HEAD)"
BRANCH_NAME="$(git branch --show-current)"
WORKTREE_STATUS="$(git status --short)"
INHERITED_ROS_DISTRO="${ROS_DISTRO:-}"
unset ROS_DISTRO
RMW_IMPLEMENTATION="rmw_fastrtps_cpp"
ROS_DOMAIN_ID="not-selected"
OS_PRETTY_NAME="unknown"

exec > >(tee -a "$RUN_LOG") 2>&1

write_report() {
  local rc="$1"
  local finished_utc
  finished_utc="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  if [[ "$rc" -eq 0 ]]; then
    FINAL_STATUS="PASS"
  else
    FINAL_STATUS="FAIL (exit code $rc; failed command: $FAILED_COMMAND)"
  fi
  cat > "$REPORT" <<EOF
# M1 local ROS 2 Jazzy validation

- Result: **$FINAL_STATUS**
- Started (UTC): $STARTED_UTC
- Finished (UTC): $finished_utc
- Repository: rexyll/navigation_standalone
- Commit: $COMMIT_SHA
- Branch: $BRANCH_NAME
- Inherited ROS_DISTRO before validation: ${INHERITED_ROS_DISTRO:-unset}
- ROS_DISTRO after setup: ${ROS_DISTRO:-unknown}
- RMW_IMPLEMENTATION: $RMW_IMPLEMENTATION
- ROS_DOMAIN_ID: $ROS_DOMAIN_ID
- Kernel: $(uname -r)
- OS: $OS_PRETTY_NAME
- Run log: run.log
- ROS doctor report: ros2-doctor.txt

## Commands executed

1. colcon build --symlink-install --event-handlers console_direct+
2. colcon test --event-handlers console_direct+
3. colcon test-result --verbose
4. bash scripts/smoke_test_mock_nav2.sh

## Working-tree state before validation

    $WORKTREE_STATUS

## Boundary

This report records local software Mock validation only. The Mock base is a
differential-drive simulator, not a quadruped dynamics model. No physical
robot, vendor motion SDK, real motion sink, physical E-stop, sensor bag, or
hardware safety behaviour is validated by this script.
EOF
  echo
  echo "M1 local validation result: $FINAL_STATUS"
  echo "Evidence directory: $RESULT_DIR"
  echo "Summary report: $REPORT"
}
on_exit() {
  local rc=$?
  trap - EXIT
  write_report "$rc"
}
trap on_exit EXIT

echo "M1 local validation started at $STARTED_UTC"
echo "Repository: $ROOT"
echo "Commit: $COMMIT_SHA"
echo "Branch: $BRANCH_NAME"
echo "Results: $RESULT_DIR"

if [[ "$BRANCH_NAME" != "main" ]]; then
  echo "ERROR: local M1 validation must run from the main branch (current: $BRANCH_NAME)." >&2
  FAILED_COMMAND="main branch preflight"
  exit 2
fi

if [[ -n "$WORKTREE_STATUS" ]]; then
  echo "ERROR: local M1 validation requires a clean working tree." >&2
  echo "Uncommitted or untracked files:" >&2
  printf '%s\n' "$WORKTREE_STATUS" >&2
  FAILED_COMMAND="clean working-tree preflight"
  exit 2
fi

if [[ ! -f /opt/ros/jazzy/setup.bash ]]; then
  echo "ERROR: /opt/ros/jazzy/setup.bash is missing; native ROS 2 Jazzy is required." >&2
  FAILED_COMMAND="ROS 2 Jazzy preflight"
  exit 2
fi

if [[ -n "$INHERITED_ROS_DISTRO" && "$INHERITED_ROS_DISTRO" != "jazzy" ]]; then
  echo "ERROR: this shell was already configured for ROS_DISTRO='$INHERITED_ROS_DISTRO'; start a clean Jazzy shell." >&2
  FAILED_COMMAND="ROS environment preflight"
  exit 2
fi

# ROS setup scripts may inspect unset variables such as COLCON_TRACE.
set +u
source /opt/ros/jazzy/setup.bash
set -u

if [[ "$ROS_DISTRO" != "jazzy" ]]; then
  echo "ERROR: expected ROS_DISTRO=jazzy, got '$ROS_DISTRO'." >&2
  FAILED_COMMAND="ROS_DISTRO validation"
  exit 2
fi
OS_PRETTY_NAME="$(. /etc/os-release 2>/dev/null; echo "$PRETTY_NAME")"

command -v ros2 >/dev/null 2>&1 || {
  echo "ERROR: ros2 command is unavailable." >&2
  FAILED_COMMAND="ros2 availability"
  exit 2
}
command -v colcon >/dev/null 2>&1 || {
  echo "ERROR: colcon command is unavailable." >&2
  FAILED_COMMAND="colcon availability"
  exit 2
}

# Select an isolated DDS domain for this run. Set M1_ROS_DOMAIN_ID explicitly
# to reproduce a particular domain when diagnosing a failure.
source scripts/m1_smoke_environment.sh
FAILED_COMMAND="ROS domain selection"
ROS_DOMAIN_ID="$(m1_select_ros_domain_id)"
M1_ROS_DOMAIN_ID="$ROS_DOMAIN_ID"
export ROS_DOMAIN_ID M1_ROS_DOMAIN_ID
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp

FAILED_COMMAND="ROS domain and smoke-environment regression tests"
bash scripts/test_m1_smoke_environment.sh

{
  echo "===== Host ====="
  uname -a
  cat /etc/os-release
  echo "===== CPU ====="
  (lscpu || true)
  echo "===== Memory ====="
  (free -h || true)
  echo "===== Disk ====="
  (df -h . || true)
  echo "===== Git ====="
  git rev-parse HEAD
  git branch --show-current
  git status --short
  echo "===== ROS ====="
  echo "ROS_DISTRO=$ROS_DISTRO"
  echo "ROS_DOMAIN_ID=$ROS_DOMAIN_ID"
  echo "M1_ROS_DOMAIN_ID=$M1_ROS_DOMAIN_ID"
  echo "RMW_IMPLEMENTATION=$RMW_IMPLEMENTATION"
  echo "--- nav2_bringup (base ROS installation) ---"
  ros2 pkg prefix nav2_bringup 2>&1 || true
} | tee "$RESULT_DIR/environment.txt"

ros2 doctor --report > "$ROS_DOCTOR" 2>&1 || {
  echo "WARNING: ros2 doctor returned non-zero; see ros2-doctor.txt."
}

FAILED_COMMAND="colcon build"
echo "===== colcon build ====="
colcon build --symlink-install --event-handlers console_direct+

FAILED_COMMAND="source install/setup.bash"
# colcon-generated setup files may read unset COLCON_TRACE; do not source them
# while Bash nounset (-u) is active.
set +u
source install/setup.bash
set -u

FAILED_COMMAND="workspace ROS package discovery"
{
  echo "===== Workspace ROS package prefixes ====="
  for package in navigation_standalone_description navigation_standalone_diagnostics navigation_standalone_safety_core navigation_standalone_bringup; do
    echo "--- $package ---"
    ros2 pkg prefix "$package"
  done
} | tee -a "$RESULT_DIR/environment.txt"

FAILED_COMMAND="colcon test"
echo "===== colcon test ====="
colcon test --event-handlers console_direct+

FAILED_COMMAND="colcon test-result --verbose"
echo "===== colcon test-result ====="
colcon test-result --verbose

FAILED_COMMAND="scripts/smoke_test_mock_nav2.sh"
echo "===== Full M1 Mock runtime smoke ====="
bash scripts/smoke_test_mock_nav2.sh

FAILED_COMMAND="complete local validation"
echo "All M1 local Mock validation commands completed successfully."
