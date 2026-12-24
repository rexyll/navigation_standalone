# M1 Gate pre-review

**Current decision: NOT PASSED — local M1-013 evidence is still missing.**

This document records the pre-review against current GitHub CI evidence. It is not an authorization to enter M2/M3 or enable real motion.

## Evidence reviewed

| Scope | Evidence | Result |
|---|---|---|
| M1-006: cancel/deadline/recovery/node exit | CI 51325813366 and later full regressions | Mock runtime passes |
| M1-007: input diagnostics fault injection | CI 51328658676; repeated in later full CI | Mock fault classification passes |
| M1-008: Mock-only Motion Safety Gate | CI 51372921558 and CI 51375753544 / later full regressions | Fail-closed, stale stop, recovery and zero output pass |
| M1-009: Gateway/Coordinator/Authority wrappers | CI 51356783273 and later full regressions | Bootstrap, reserve, authorize, cancel/revoke and finish pass |
| M1-010: default Action and command chain | CI 51372921558 and later full regressions | Public NavigateToPose proxy, UUID binding, authority, cancel and zero-stop pass |
| M1-011: PointCloud2 structural contract | CI 51375753544 and CI 51378122561 | 14 unit tests and synthetic ROS runtime fault injection pass |
| M1-012: Livox CustomMsg structural contract | CI 51378122561 | 16 source-pinned schema tests pass |

Latest workflow run: [CI 51380968651](https://github.com/rexyll/navigation_standalone/actions/runs/51380968651),
commit `7ce077c15619853a9803b27228f4c929a3a738f8`. All job steps completed
successfully, including dependency installation, workspace build, tests, the
headless Mock Nav2 runtime smoke test, and test-result reporting. The preceding
full test run [CI 51378122561](https://github.com/rexyll/navigation_standalone/actions/runs/51378122561)
recorded 4 packages built and 243 tests passed with 0 errors/failures/skips.
These are GitHub-hosted Jazzy container results, not a local desktop/VM run.

## Remaining acceptance gaps

1. **M1-013 is not done.** No local ROS 2 Jazzy desktop/VM execution report has been produced in this repository. GitHub-hosted CI is not a substitute.
2. The simulator is a differential-drive software Mock, not a four-legged robot dynamics model.
3. PointCloud2 validation has been tested with synthetic ROS messages only. No actual LiDAR data bag or hardware QoS/network behaviour is included.
4. Livox validation is pinned to upstream source commit 21445540f0d100dc86a7e6df312dd70bbdb4afdf and uses Python fixtures matching its message schema. The generated vendor ROS message package, actual driver, device firmware and sensor bag have not been integrated.
5. Livox NoSync timebase semantics depend on the platform high_resolution_clock; the validator intentionally avoids comparing that timebase with ROS time unless the caller has confirmed clock-domain comparability.
6. No physical robot motion sink, vendor motion SDK, physical E-stop, base watchdog or HIL test is part of these results.

## Local verification procedure

From a clean checkout on the target native Ubuntu/ROS 2 Jazzy desktop or VM:

    git checkout main
    git pull --ff-only
    bash scripts/run_m1_local_validation.sh

The script first requires branch `main` and an empty `git status --short`;
otherwise it writes a failed preflight report and exits without running tests.
Generated evidence under `artifacts/m1-local/` is ignored by Git so a failed
run can be repeated without deleting its evidence. The script writes a
timestamped directory containing report.md, run.log, environment.txt and
ros2-doctor.txt. Review and archive the result; do not edit a failing log to
make it appear passed.

## Gate decision

- M1-001 through M1-012: GitHub CI Mock/software evidence recorded.
- M1-013: pending local verification.
- M1-014: final Gate decision pending M1-013.

**Gate outcome: NOT PASSED / HOLD. Do not begin M2/M3 and do not enable real motion.**
