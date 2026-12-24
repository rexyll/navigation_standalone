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
