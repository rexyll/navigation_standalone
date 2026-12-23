"""Source-pinned structure tests for Livox ROS Driver 2 CustomMsg.

Fixtures mirror the published .msg schema without importing vendor-generated
ROS messages. They do not constitute a driver or physical LiDAR test.
"""

from types import SimpleNamespace
import unittest

from navigation_standalone_diagnostics.navigation_input_contract_core import (
    FRESH,
    INVALID,
    STALE,
    LIVOX_ROS_DRIVER2_PINNED_COMMIT,
    validate_livox_custom_msg,
)


TIMEBASE_NS = 1_700_000_000_123_456_000


def _point(
    offset_time=0,
    x=1.0,
    y=2.0,
    z=3.0,
    reflectivity=128,
    tag=0,
    line=1,
):
    return SimpleNamespace(
        offset_time=offset_time,
        x=x,
        y=y,
        z=z,
        reflectivity=reflectivity,
        tag=tag,
        line=line,
    )


def valid_message():
    sec, nanosec = divmod(TIMEBASE_NS, 1_000_000_000)
    return SimpleNamespace(
        header=SimpleNamespace(
            frame_id="livox_frame",
            stamp=SimpleNamespace(sec=sec, nanosec=nanosec),
        ),
        timebase=TIMEBASE_NS,
        point_num=2,
        lidar_id=3,
        rsvd=[0, 0, 0],
        points=[
            _point(offset_time=0),
            _point(offset_time=1_250_000, x=1.1),
        ],
    )


class TestLivoxCustomMsgContract(unittest.TestCase):
    def test_source_contract_is_pinned(self):
        self.assertEqual(
            LIVOX_ROS_DRIVER2_PINNED_COMMIT,
            "21445540f0d100dc86a7e6df312dd70bbdb4afdf",
        )

    def test_valid_custom_msg_and_nanosecond_offsets(self):
        message = valid_message()
        result = validate_livox_custom_msg(
            message, expected_frame="livox_frame", now_ros_ns=TIMEBASE_NS
        )
        self.assertEqual(result.state, FRESH)
        self.assertEqual(result.reason, "livox_custommsg_layout_valid")
        metrics = dict(result.metrics)
        self.assertEqual(metrics["offset_time_unit"], "ns")
        self.assertEqual(metrics["max_offset_time_ns"], "1250000")
        self.assertEqual(
            metrics["max_absolute_point_time_ns"],
            str(TIMEBASE_NS + 1_250_000),
        )

    def test_header_stamp_must_match_timebase(self):
        message = valid_message()
        message.header.stamp.nanosec += 1
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason, "livox_custommsg_header_timebase_mismatch"
        )

    def test_zero_timebase_is_invalid(self):
        message = valid_message()
        message.timebase = 0
        message.header.stamp.sec = 0
        message.header.stamp.nanosec = 0
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_timebase_invalid")

    def test_frame_mismatch(self):
        result = validate_livox_custom_msg(
            valid_message(), expected_frame="lidar_link"
        )
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_unexpected_frame")

    def test_point_count_must_match_array(self):
        message = valid_message()
        message.point_num = 3
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_point_count_mismatch")

    def test_empty_cloud_is_invalid(self):
        message = valid_message()
        message.point_num = 0
        message.points = []
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_point_num_invalid")

    def test_lidar_id_is_uint8(self):
        message = valid_message()
        message.lidar_id = 256
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_lidar_id_invalid")

    def test_reserved_array_shape(self):
        message = valid_message()
        message.rsvd = [0, 0]
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason, "livox_custommsg_reserved_length_invalid"
        )

    def test_offset_time_is_uint32_nanoseconds(self):
        message = valid_message()
        message.points[1].offset_time = 0x1_0000_0000
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason,
            "livox_custommsg_point[1]_offset_time_invalid",
        )

    def test_offset_time_cannot_overflow_absolute_timebase(self):
        message = valid_message()
        message.timebase = 0xFFFFFFFFFFFFFFFE
        message.header.stamp.sec = message.timebase // 1_000_000_000
        message.header.stamp.nanosec = message.timebase % 1_000_000_000
        message.points[1].offset_time = 2
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason,
            "livox_custommsg_point[1]_absolute_time_overflow",
        )

    def test_nonfinite_coordinates_are_invalid(self):
        message = valid_message()
        message.points[0].x = float("nan")
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason, "livox_custommsg_point[0]_xyz_not_finite"
        )

    def test_reflectivity_range(self):
        message = valid_message()
        message.points[0].reflectivity = 256
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason,
            "livox_custommsg_point[0]_reflectivity_invalid",
        )

    def test_tag_and_line_are_uint8(self):
        message = valid_message()
        message.points[0].tag = -1
        result = validate_livox_custom_msg(message)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "livox_custommsg_point[0]_tag_invalid")

    def test_timebase_age_is_only_checked_when_clock_is_supplied(self):
        result = validate_livox_custom_msg(
            valid_message(),
            now_ros_ns=TIMEBASE_NS + 5_000_000_000,
            max_timebase_age_sec=1.0,
        )
        self.assertEqual(result.state, STALE)
        self.assertEqual(result.reason, "livox_custommsg_timebase_stale")

        no_clock = validate_livox_custom_msg(valid_message())
        self.assertEqual(no_clock.state, FRESH)

    def test_future_timebase_with_comparable_clock_is_invalid(self):
        result = validate_livox_custom_msg(
            valid_message(),
            now_ros_ns=TIMEBASE_NS - 500_000_000,
            future_tolerance_sec=0.05,
        )
        self.assertEqual(result.state, INVALID)
        self.assertEqual(
            result.reason, "livox_custommsg_timebase_in_future"
        )


if __name__ == "__main__":
    unittest.main()
