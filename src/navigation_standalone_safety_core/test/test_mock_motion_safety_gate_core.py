"""Tests for the Mock-only Motion Safety Gate core."""

import math

import pytest

from navigation_standalone_safety_core.mock_motion_safety_gate_core import (
    MockMotionSafetyGateCore,
    REQUIRED_INPUTS,
    ZERO_TWIST,
)


COMMAND = (0.12, 0.0, 0.0, 0.0, 0.0, 0.2)


def fresh_statuses():
    return {
        name: {"state": "FRESH", "level": 0}
        for name in REQUIRED_INPUTS
    }


def make_core():
    return MockMotionSafetyGateCore(
        diagnostics_timeout_sec=0.5,
        command_timeout_sec=0.25,
    )


def open_gate(core, now=1.0):
    assert core.update_diagnostics(fresh_statuses(), now)


def test_initial_state_fails_closed():
    core = make_core()
    assert core.status(1.0)["reason"] == "diagnostics_not_received"
    assert core.output(1.0) == ZERO_TWIST


def test_command_is_rejected_before_valid_input_health():
    core = make_core()
    assert core.update_command(COMMAND, 1.0) is False
    assert core.output(1.0) == ZERO_TWIST


def test_all_required_fresh_inputs_open_gate():
    core = make_core()
    open_gate(core)
    assert core.update_command(COMMAND, 1.05)
    assert core.status(1.1)["enabled"] is True
    assert core.output(1.1) == COMMAND


@pytest.mark.parametrize("missing", REQUIRED_INPUTS)
def test_missing_diagnostic_fails_closed(missing):
    core = make_core()
    statuses = fresh_statuses()
    del statuses[missing]
    assert core.update_diagnostics(statuses, 1.0) is False
    assert core.status(1.01)["enabled"] is False
    assert core.output(1.01) == ZERO_TWIST


@pytest.mark.parametrize("bad_state", ["STALE", "INVALID", "NOT_RECEIVED", ""])
def test_non_fresh_input_fails_closed(bad_state):
    core = make_core()
    statuses = fresh_statuses()
    statuses["laser_scan"]["state"] = bad_state
    assert core.update_diagnostics(statuses, 1.0) is False
    assert core.output(1.01) == ZERO_TWIST


def test_ros_byte_diagnostic_ok_levels_are_normalized():
    core = make_core()
    statuses = fresh_statuses()
    for item in statuses.values():
        item["level"] = bytes([0])
    assert core.update_diagnostics(statuses, 1.0) is True
    assert core.health_status(1.01)["health_ok"] is True


def test_ros_byte_diagnostic_error_level_fails_closed():
    core = make_core()
    statuses = fresh_statuses()
    statuses["odometry"]["level"] = bytes([2])
    assert core.update_diagnostics(statuses, 1.0) is False
    assert core.output(1.01) == ZERO_TWIST


def test_non_ok_diagnostic_level_fails_closed():
    core = make_core()
    statuses = fresh_statuses()
    statuses["odometry"]["level"] = 2
    assert core.update_diagnostics(statuses, 1.0) is False
    assert core.output(1.01) == ZERO_TWIST


def test_health_loss_clears_cached_command_and_requires_new_command():
    core = make_core()
    open_gate(core)
    assert core.update_command(COMMAND, 1.05)
    assert core.output(1.1) == COMMAND

    statuses = fresh_statuses()
    statuses["laser_scan"]["state"] = "STALE"
    assert core.update_diagnostics(statuses, 1.2) is False
    assert core.output(1.21) == ZERO_TWIST

    open_gate(core, 1.3)
    assert core.output(1.31) == ZERO_TWIST
    assert core.update_command(COMMAND, 1.32)
    assert core.output(1.33) == COMMAND


def test_diagnostics_timeout_clears_cached_command():
    core = make_core()
    open_gate(core, 1.0)
    assert core.update_command(COMMAND, 1.1)
    assert core.output(1.2) == COMMAND
    assert core.status(1.500001)["reason"] == "diagnostics_stale"
    assert core.output(1.500001) == ZERO_TWIST


def test_command_timeout_fails_closed():
    core = make_core()
    open_gate(core)
    assert core.update_command(COMMAND, 1.05)
    assert core.output(1.30) == COMMAND
    assert core.status(1.301)["reason"] == "command_stale"
    assert core.output(1.301) == ZERO_TWIST


@pytest.mark.parametrize("bad_time", [math.nan, math.inf, -math.inf, None, True])
def test_invalid_diagnostics_time_fails_closed(bad_time):
    core = make_core()
    assert core.update_diagnostics(fresh_statuses(), bad_time) is False
    assert core.output(1.0) == ZERO_TWIST


@pytest.mark.parametrize("bad_command", [
    (math.nan, 0, 0, 0, 0, 0),
    (math.inf, 0, 0, 0, 0, 0),
    (0, 0),
])
def test_invalid_commands_are_rejected_and_zeroed(bad_command):
    core = make_core()
    open_gate(core)
    assert core.update_command(bad_command, 1.1) is False
    assert core.output(1.11) == ZERO_TWIST


def test_diagnostic_time_reversal_revokes_health():
    core = make_core()
    open_gate(core, 10.0)
    assert core.update_command(COMMAND, 10.01)
    assert core.update_diagnostics(fresh_statuses(), 9.9) is False
    assert core.output(10.02) == ZERO_TWIST


def test_diagnostics_recovery_does_not_reuse_previous_command():
    core = make_core()
    open_gate(core, 1.0)
    assert core.update_command(COMMAND, 1.05)
    statuses = fresh_statuses()
    statuses["odometry"]["state"] = "INVALID"
    assert core.update_diagnostics(statuses, 1.1) is False
    open_gate(core, 1.2)
    assert core.output(1.21) == ZERO_TWIST
    assert core.update_command(COMMAND, 1.22)
    assert core.output(1.23) == COMMAND


def test_non_finite_configuration_rejected():
    with pytest.raises(ValueError):
        MockMotionSafetyGateCore(diagnostics_timeout_sec=math.nan)
    with pytest.raises(ValueError):
        MockMotionSafetyGateCore(command_timeout_sec=0.0)
