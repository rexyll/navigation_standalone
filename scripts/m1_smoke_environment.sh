#!/usr/bin/env bash
# Shared isolation helpers for local/CI software-only Mock Nav2 smoke runs.

m1_select_ros_domain_id() {
  local requested=""
  local selected

  if [[ -v M1_ROS_DOMAIN_ID ]] && [[ -n "$M1_ROS_DOMAIN_ID" ]]; then
    requested="$M1_ROS_DOMAIN_ID"
    if [[ ! "$requested" =~ ^[0-9]{1,3}$ ]]; then
      echo "ERROR: M1_ROS_DOMAIN_ID must be an integer from 0 through 232." >&2
      return 2
    fi
    selected=$((10#$requested))
  else
    # Pick a run-specific domain rather than reusing the common ROS_DOMAIN_ID
    # from an interactive shell or a previous smoke run.
    selected=$((20 + ($$ + RANDOM) % 200))
  fi

  if (( selected > 232 )); then
    echo "ERROR: selected ROS domain ID $selected is outside the supported range 0..232." >&2
    return 2
  fi

  printf '%s\n' "$selected"
}

m1_create_smoke_log_dir() {
  local root="/tmp"
  if [[ -v RUNNER_TEMP ]] && [[ -n "$RUNNER_TEMP" ]]; then
    root="$RUNNER_TEMP"
  elif [[ -v TMPDIR ]] && [[ -n "$TMPDIR" ]]; then
    root="$TMPDIR"
  fi
  mkdir -p "$root"
  mktemp -d "$root/navigation-standalone-smoke.XXXXXX"
}
