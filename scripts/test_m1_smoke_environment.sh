#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
source "$SCRIPT_DIR/m1_smoke_environment.sh"

TMP_ROOT="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_ROOT"
}
trap cleanup EXIT
export RUNNER_TEMP="$TMP_ROOT"

unset M1_ROS_DOMAIN_ID || true
selected="$(m1_select_ros_domain_id)"
if [[ ! "$selected" =~ ^[0-9]+$ ]] || (( selected < 20 || selected > 219 )); then
  echo "ERROR: automatic domain selection returned invalid value '$selected'." >&2
  exit 1
fi
echo "PASS: automatic ROS domain selection returns an in-range run-specific ID ($selected)."

export M1_ROS_DOMAIN_ID=84
if [[ "$(m1_select_ros_domain_id)" != "84" ]]; then
  echo "ERROR: explicit M1_ROS_DOMAIN_ID override was not preserved." >&2
  exit 1
fi
echo "PASS: explicit ROS domain override is preserved."

if M1_ROS_DOMAIN_ID=233 m1_select_ros_domain_id >/dev/null 2>&1; then
  echo "ERROR: out-of-range ROS domain override was accepted." >&2
  exit 1
fi
if M1_ROS_DOMAIN_ID=not-a-number m1_select_ros_domain_id >/dev/null 2>&1; then
  echo "ERROR: non-numeric ROS domain override was accepted." >&2
  exit 1
fi
echo "PASS: invalid ROS domain overrides are rejected."

first_log_dir="$(m1_create_smoke_log_dir)"
second_log_dir="$(m1_create_smoke_log_dir)"
if [[ "$first_log_dir" == "$second_log_dir" || ! -d "$first_log_dir" || ! -d "$second_log_dir" ]]; then
  echo "ERROR: smoke log directories are not unique." >&2
  exit 1
fi
echo "PASS: each smoke run receives a fresh isolated log directory."

for script in \
  "$SCRIPT_DIR/test_nav2_action_gateway_bridge.py" \
  "$SCRIPT_DIR/test_pointcloud2_contract.py"; do
  if grep -Fq 'os.environ["ROS_DOMAIN_ID"] = "84"' "$script" \
    || grep -Fq 'os.environ["ROS_DOMAIN_ID"] = "86"' "$script"; then
    echo "ERROR: integration test resets the inherited ROS domain: $script" >&2
    exit 1
  fi
  if ! grep -q 'M1_ROS_DOMAIN_ID' "$script"; then
    echo "ERROR: integration test does not validate the parent M1 ROS domain: $script" >&2
    exit 1
  fi
done

if grep -Fq 'os.environ["ROS_DOMAIN_ID"] = "86"' \
  "$SCRIPT_DIR/test_safety_core_ros_wrappers.py"; then
  echo "ERROR: safety wrapper test still uses the fixed ROS domain 86." >&2
  exit 1
fi
if ! grep -q 'secrets.choice(candidates)' "$SCRIPT_DIR/test_safety_core_ros_wrappers.py"; then
  echo "ERROR: safety wrapper test does not select a per-run isolated ROS domain." >&2
  exit 1
fi

python3 -m py_compile \
  "$SCRIPT_DIR/test_nav2_action_gateway_bridge.py" \
  "$SCRIPT_DIR/test_pointcloud2_contract.py" \
  "$SCRIPT_DIR/test_safety_core_ros_wrappers.py"
echo "PASS: runtime test domain propagation/isolation and Python syntax checks."
