# M1 Gate pre-review

**Current decision: M1 MOCK SOFTWARE GATE PASSED — M1-013 target-VM validation passed on 2026-12-24.**

This decision closes the M1 software/Mock validation scope only. It does not authorize M2/M3, vendor SDK integration, a real motion sink, or physical robot movement. M0 hardware, provenance/licensing, and site-safety prerequisites remain separate blockers.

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

Latest completed workflows:
- [CI 51470250871](https://github.com/rexyll/navigation_standalone/actions/runs/51470250871), commit `08c96985bb6707457137e986b5939ce90835b550`: all steps passed, including runner Bash syntax validation, dependency installation, workspace build, tests, full headless Mock Nav2 runtime smoke and test-result reporting.
- [CI 51534911662](https://github.com/rexyll/navigation_standalone/actions/runs/51534911662), commit `dd3a571c1913c714d2b774bba4b57a006704bdb3`: all steps passed after the node-exit test was scoped to the active `ros2 launch` process tree.
- [CI 51537457298](https://github.com/rexyll/navigation_standalone/actions/runs/51537457298), commit `d53d9043c88b974c38a0058f8c576834256a6429`: dependency installation, all 4 package builds and 243 tests passed; headless smoke failed at the PointCloud2 runtime test. The monitor logged that it was ready, but the test did not observe the first valid sample (`NOT_RECEIVED/no_message_received`). A repeat-publication fix has been pushed and is being revalidated.
- [CI 51575881818](https://github.com/rexyll/navigation_standalone/actions/runs/51575881818), commit `83bd2ed1eb536775023cdb38863d702aef8802fc`: all workflow steps passed, including domain/log isolation regressions, runner preflight tests, dependencies, 4-package build, 243 tests, full headless Mock Nav2 runtime smoke and test-result reporting. This validates the fixes in the CI container, not the target VM.
- [CI 51380968651](https://github.com/rexyll/navigation_standalone/actions/runs/51380968651): prior full M1 mock workflow passed.
- [CI 51378122561](https://github.com/rexyll/navigation_standalone/actions/runs/51378122561): 4 packages built and 243 tests passed with 0 errors/failures/skips.

The new fail-closed preflight behaviour test initially failed in CI 51525455171 because it incorrectly depended on the caller's current directory being a Git worktree. The test was corrected to locate its sibling runner by script directory; the report step now skips `colcon test-result` when no build directory exists. The corrected rerun, [CI 51525585873](https://github.com/rexyll/navigation_standalone/actions/runs/51525585873) on commit `cf2306b28b4b9c5e810bc27b3413739ad473c335`, completed successfully end to end. Bash syntax validation and both fail-closed preflight behaviour cases passed; ROS development tools and rosdep dependencies installed; all 4 ROS packages built; `colcon test` and final `colcon test-result --verbose` reported 243 tests, 0 errors, 0 failures and 0 skipped. The headless Mock Nav2 smoke passed its sequential navigation, cancel, 1.5-second application deadline, injected BT recovery failure, input-diagnostics fault injection, PointCloud2 structural contract, Mock Safety Gate, Action Gateway bridge, and controller-server-exit/zero-stop checks. This workflow commit is in the ancestry of the current `main` branch. These are GitHub-hosted runner results, not a local target-desktop/VM run.

All CI results are GitHub-hosted container evidence, not a local desktop/VM run.

## First local M1-013 attempt (2026-12-24)

The user-provided run log identifies Ubuntu 24.04.5 LTS in VMware, kernel
7.0.0-44-generic, x86_64 with 8 vCPUs and 11 GiB RAM. ROS 2 Jazzy was found,
with `rmw_fastrtps_cpp` and `ROS_DOMAIN_ID=84`, on commit
`8651aac6e7101459ef1ab33781363c8b8e921c8c`. Branch/clean-tree preflight and
ROS base setup passed. All four workspace packages built successfully.
The run then failed at `source install/setup.bash` because Bash nounset was
enabled and the generated setup script read unset `COLCON_TRACE`:
`install/setup.bash: line 11: COLCON_TRACE: unbound variable`. No local
`colcon test`, `colcon test-result`, or Mock Nav2 runtime smoke was reached.

The runner correction temporarily disables nounset around both ROS base and
workspace setup sourcing, removes its own `ROS_DISTRO=unknown` placeholder
(which had caused a misleading setup warning), and verifies all four
workspace package prefixes after sourcing the overlay. The CI test step is
also tightened to use `set -Eeuo pipefail` and the same safe sourcing
sequence. M1-013 remains open until a full target-VM rerun passes.

## Second local M1-013 attempt (2026-12-24)

The second target-VM run used commit
`dd1bfa1ec3d9ab2f55298414ef2c009c96cd41c9` on Ubuntu 24.04.5 / ROS 2
Jazzy. The corrected setup sourcing succeeded; all four workspace packages
built, all four installed package prefixes resolved, and
`colcon test-result --verbose` reported 243 tests, 0 errors, 0 failures and
0 skipped.

The full Mock Nav2 smoke progressed through its navigation goals, cancel,
application deadline, injected recovery failure, input diagnostics,
PointCloud2 contract, Mock Safety Gate, ROS safety-core wrappers, Action
Gateway bridge and command-path audit. It then failed before the node-exit
SIGTERM injection because the test's host-wide `/proc` scan found two
`controller_server` processes:
`Expected exactly one controller_server process before fault injection,
found [222808, 1164645]`. The previous test did not scope PIDs to the
current launch instance, so another ROS session on the VM could be counted.
The test is corrected to discover and monitor only `controller_server`
descendants of the current smoke-test `ros2 launch` PID, passed as
`M1_NAV2_LAUNCH_PID`. This avoids signalling unrelated ROS processes. The
local validation runner executable bit is restored to mode 100755. A third
full target-VM run is required; M1-013 remains open.

## Third local M1-013 attempt (2026-12-24)

The third target-VM run used commit `b7eee67039ac85563c44f6fdbb6fbdee19774db9`
on Ubuntu 24.04.5 / ROS 2 Jazzy. Workspace setup and package-prefix checks
passed; all four packages built, and `colcon test-result --verbose` reported
243 tests, 0 errors, 0 failures and 0 skipped.

The smoke test stopped at its first command-path graph audit. It reported two
publisher endpoint entries with the same node name
`/cmd_vel_authority` on `/navigation/cmd_vel/authorized`. The node-exit
test was not reached on this run. The failure output also included a stale
node-exit log from the previous attempt because the smoke script reused the
fixed `/tmp/navigation-standalone-smoke` directory. The runner used fixed
`ROS_DOMAIN_ID=84`, allowing other ROS sessions on the VM to be visible in
the same DDS graph. The graph audit is intentionally not weakened or
deduplicated: multiple publishers remain a hard failure.

The remediation gives each run a dedicated ROS domain (automatic selection
in 20..219, with `M1_ROS_DOMAIN_ID` as an explicit reproducibility override),
a fresh `mktemp` log directory, and richer endpoint GID/type/domain details
on duplicate-publisher errors. A fourth full target-VM run is required;
M1-013 remains open.

## Fourth local M1-013 attempt (2026-12-24)

The fourth target-VM run used commit
`d53d9043c88b974c38a0058f8c576834256a6429` at 2026-12-24 11:02:42Z on
Ubuntu 24.04.5 / ROS 2 Jazzy. The runner selected `ROS_DOMAIN_ID=203` and
created a unique smoke log directory. All four packages built, package-prefix
checks passed, and `colcon test-result --verbose` reported 243 tests, 0
errors, 0 failures and 0 skipped.

The smoke command-path graph audit passed with exactly one
`/cmd_vel_authority` publisher for the authorized Twist topic and exactly
one `/mock_motion_safety_gate` publisher for the Mock sink. Three sequential
NavigateToPose goals succeeded. Cancel, application deadline, injected BT
recovery failure, input diagnostics, PointCloud2 contract, Mock Motion Safety
Gate and the ROS safety-core wrapper integration test all passed.

The Nav2 Action Gateway bridge subtest failed because
`scripts/test_nav2_action_gateway_bridge.py` overwrote the inherited
`ROS_DOMAIN_ID=203` with the old fixed value `84`. It therefore did not
attach to the current smoke-test graph; its log reported more than one
`/navigate_to_pose` Action Server, showed a foreign Gateway/protocol state,
and timed out waiting for a nonzero authorized Twist. This was a test
isolation defect, not evidence that the Domain 203 command graph contained
duplicate publishers. The controller-server node-exit subtest was not
reached in this attempt.

The same commit's CI run, 51537457298, failed earlier at the PointCloud2
runtime test. The monitor process logged that it was ready, but the test
observed `NOT_RECEIVED/no_message_received` for the first valid layout. The
test had sent only a short initial burst before waiting, leaving a
startup/DDS-delivery race on the hosted runner.

Corrective commits now make the Gateway bridge and PointCloud2 runtime test
inherit and validate the parent ROS domain; the separate safety-wrapper
integration test selects a per-run domain from 220..232, distinct from the
parent. The PointCloud2 runtime test republishes each fixture while awaiting
the expected classification and refreshes the timestamp for the valid/FRESH
fixture. Regression checks are run by the local M1 runner. The latest CI must
pass before the fifth full target-VM run; node-exit must be observed in that
run.

## Fifth local M1-013 attempt (2026-12-24)

The fifth target-VM invocation used commit
`83bd2ed1eb536775023cdb38863d702aef8802fc` and exited immediately at the
runner's clean-working-tree preflight with exit code 2. No ROS setup, build,
colcon test or Mock runtime smoke was executed. The only reported changes
were `M log/latest_build`, `M log/latest_test` and
`M log/latest_test-result`.

Repository inspection showed that `log/latest`, `log/latest_build`,
`log/latest_test` and `log/latest_test-result` are Colcon-managed symbolic
links rewritten during local builds/tests. They should not be tracked as
source files. The repository now ignores these four exact paths and has
removed them from Git tracking. `log/COLCON_IGNORE` and the user's
`log/log1.txt` validation record remain tracked and preserved. These changes
are in commits `474fa38`, `8627517`, `cf747a7`, `17859f3` and `13a0861`.
The local VM must restore or back up its old symlink entries before pulling
the deletions, then rerun the full M1 runner.

The latest code CI, 51575881818 on commit `83bd2ed`, completed successfully
through the full Mock Nav2 runtime smoke. M1-013 remains open because the
fifth local invocation did not get past preflight and the target-VM node-exit
verification is still outstanding.

## Sixth local M1-013 validation (2026-12-24)

The sixth target-VM run used `main` commit `4399e2e092bf4ae5a20327e78d677429c4321793` at 2026-12-24 12:35:12Z. The user first restored only the four Colcon-generated `log/latest*` symlink paths, fast-forwarded `main`, and confirmed the resulting commit. The repository was clean at runner preflight. Environment: Ubuntu 24.04.5 LTS, VMware, Linux 7.0.0-44-generic, x86_64, 8 vCPU, 11 GiB RAM; ROS 2 Jazzy with `rmw_fastrtps_cpp`; runner selected isolated `ROS_DOMAIN_ID=67`.

All local runner stages passed: domain/log-isolation regression checks; four-package `colcon build`; all four installed package prefixes; `colcon test-result --verbose` reported 243 tests, 0 errors, 0 failures and 0 skipped; and the complete headless Mock runtime smoke. Runtime evidence includes the five-topic command graph audit with unique `/cmd_vel_authority` authorized publisher and unique `/mock_motion_safety_gate` Mock sink publisher; three sequential NavigateToPose successes; cancel and 1.5-second deadline cancellation with ten consecutive zero-velocity Odometry samples; deterministic BT recovery failure returning ABORTED with ten zero-velocity samples; navigation-input and PointCloud2 contract fault injection; Mock Motion Safety Gate fail-closed/stale/recovery/diagnostics-timeout behavior; isolated safety-core wrapper integration; Gateway reserve/bind/execute/success and Gateway-first cancel/revoke/zero-output integration; and PID-tree-scoped `controller_server` termination returning ABORTED with ten consecutive zero-velocity samples.

The runner ended with the exact acceptance marker `M1 local validation result: PASS`. Evidence is in the target VM at `artifacts/m1-local/20261224T123512Z/`, with summary `report.md` and full `run.log`. This is target-VM software/Mock evidence. It is not physical HIL, real sensor validation, quadruped dynamics, or a safety certification.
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

## Remaining acceptance gaps

1. M1 Mock software scope is complete, but the simulator remains a differential-drive software Mock, not a four-legged robot dynamics model.
2. PointCloud2 validation uses synthetic ROS messages only. No actual LiDAR data bag or hardware QoS/network behaviour is included.
3. Livox validation is pinned to upstream source commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf` and uses schema fixtures. The generated vendor ROS message package, actual driver, device firmware and sensor bag have not been integrated.
4. Livox NoSync timebase semantics depend on the platform `high_resolution_clock`; the validator intentionally avoids comparing that timebase with ROS time unless the caller has confirmed clock-domain comparability.
5. No physical robot motion sink, vendor motion SDK, physical E-stop, base watchdog or HIL test is part of these results.
6. M0 external prerequisites remain open: target robot/SKU, firmware/SDK, sensor/compute configuration, licensing/provenance closure, and site-specific risk/safety limits require independent evidence and approval.

## Gate decision

- M1-001 through M1-012: CI Mock/software evidence recorded.
- M1-013: **PASS** — complete target-VM runner passed on commit `4399e2e092bf4ae5a20327e78d677429c4321793`; 243 tests and all Mock runtime subtests passed, including Gateway bridge and controller-server node-exit.
- M1-014: **PASS** — this review accepts M1 as a completed Mock software validation gate, with the limitations and external blockers above explicitly retained.

**Gate outcome: M1 MOCK SOFTWARE GATE PASSED.** This is not authorization to start M2/M3 or enable real motion. Keep the real motion sink disabled. M2 requires a separately reviewed hardware/source baseline and explicit authorization; M3 requires its own read-only and safety/bench gates. No physical motion is permitted by this M1 result.
