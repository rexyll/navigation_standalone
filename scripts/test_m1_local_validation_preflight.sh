#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || true)"
if [[ -z "$ROOT" ]]; then
  echo "ERROR: run inside the navigation_standalone Git checkout." >&2
  exit 2
fi
cd "$ROOT"

SOURCE_SCRIPT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/run_m1_local_validation.sh"
if [[ ! -f "$SOURCE_SCRIPT" ]]; then
  echo "ERROR: run_m1_local_validation.sh not found beside this test." >&2
  exit 2
fi

TMP_ROOT="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP_ROOT"
}
trap cleanup EXIT

FIXTURE="$TMP_ROOT/repository"
mkdir -p "$FIXTURE/scripts"
git -C "$FIXTURE" init --quiet --initial-branch=main
git -C "$FIXTURE" config user.name "M1 preflight test"
git -C "$FIXTURE" config user.email "m1-preflight@example.invalid"
cp "$SOURCE_SCRIPT" "$FIXTURE/scripts/run_m1_local_validation.sh"
cat > "$FIXTURE/.gitignore" <<'EOF'
/artifacts/m1-local/
EOF
git -C "$FIXTURE" add .gitignore scripts/run_m1_local_validation.sh
git -C "$FIXTURE" commit --quiet -m "fixture baseline"

run_and_check_failure() {
  local expected_command="$1"
  local output_file="$2"
  local rc=0
  (
    cd "$FIXTURE"
    bash scripts/run_m1_local_validation.sh
  ) >"$output_file" 2>&1 || rc=$?

  if [[ "$rc" -eq 0 ]]; then
    cat "$output_file" >&2
    echo "ERROR: expected preflight failure '$expected_command', got exit 0." >&2
    exit 1
  fi

  local report
  report="$(find "$FIXTURE/artifacts/m1-local" -name report.md -type f -print -quit)"
  if [[ -z "$report" ]] || ! grep -Fq "$expected_command" "$report"; then
    cat "$output_file" >&2
    [[ -n "$report" ]] && cat "$report" >&2
    echo "ERROR: failed preflight report did not record '$expected_command'." >&2
    exit 1
  fi
}

# A clean checkout on a non-main branch must be rejected before ROS preflight.
git -C "$FIXTURE" switch --quiet -c validation-fixture
run_and_check_failure "main branch preflight" "$TMP_ROOT/non-main.log"
echo "PASS: non-main branch is rejected and recorded."

# A dirty main checkout must be rejected before ROS preflight.
git -C "$FIXTURE" switch --quiet main
touch "$FIXTURE/UNCOMMITTED_FIXTURE"
run_and_check_failure "clean working-tree preflight" "$TMP_ROOT/dirty-main.log"
echo "PASS: dirty main worktree is rejected and recorded."

echo "M1 local-validation preflight tests passed."
