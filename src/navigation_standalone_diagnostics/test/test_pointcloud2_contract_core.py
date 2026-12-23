"""Unit tests for the PointCloud2 structural input contract."""

import unittest

from sensor_msgs.msg import PointCloud2, PointField

from navigation_standalone_diagnostics.navigation_input_contract_core import (
    FRESH,
    INVALID,
    STALE,
    validate_pointcloud2,
)


NOW_NS = 10_000_000_000


def _field(name, offset, datatype=PointField.FLOAT32, count=1):
    value = PointField()
    value.name = name
    value.offset = offset
    value.datatype = datatype
    value.count = count
    return value


def valid_cloud():
    message = PointCloud2()
    message.header.stamp.sec = 9
    message.header.stamp.nanosec = 900_000_000
    message.header.frame_id = "lidar_link"
    message.height = 1
    message.width = 2
    message.fields = [
        _field("x", 0),
        _field("y", 4),
        _field("z", 8),
    ]
    message.is_bigendian = False
    message.point_step = 12
    message.row_step = 24
    message.data = [0] * 24
    message.is_dense = True
    return message


class TestPointCloud2Contract(unittest.TestCase):
    def test_valid_cloud_with_float_xyz(self):
        result = validate_pointcloud2(
            valid_cloud(),
            expected_frame="lidar_link",
            now_ros_ns=NOW_NS,
        )
        self.assertEqual(result.state, FRESH)
        self.assertEqual(result.reason, "pointcloud2_layout_valid")
        metrics = dict(result.metrics)
        self.assertEqual(metrics["point_count"], "2")
        self.assertEqual(metrics["data_bytes"], "24")

    def test_empty_cloud(self):
        message = valid_cloud()
        message.width = 0
        message.height = 0
        message.row_step = 0
        message.data = []
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_empty")

    def test_empty_frame(self):
        message = valid_cloud()
        message.header.frame_id = ""
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_frame_empty")

    def test_frame_mismatch(self):
        result = validate_pointcloud2(
            valid_cloud(),
            expected_frame="camera_link",
            now_ros_ns=NOW_NS,
        )
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "unexpected_pointcloud_frame")

    def test_zero_stamp(self):
        message = valid_cloud()
        message.header.stamp.sec = 0
        message.header.stamp.nanosec = 0
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "header_stamp_zero")

    def test_stale_stamp(self):
        result = validate_pointcloud2(
            valid_cloud(),
            now_ros_ns=NOW_NS,
            max_stamp_age_sec=0.05,
        )
        self.assertEqual(result.state, STALE)
        self.assertEqual(result.reason, "header_stamp_stale")

    def test_row_step_smaller_than_packed_points(self):
        message = valid_cloud()
        message.row_step = 23
        message.data = [0] * 23
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_row_step_too_small")

    def test_truncated_data(self):
        message = valid_cloud()
        message.data = [0] * 23
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_data_length_mismatch")

    def test_missing_xyz_field(self):
        message = valid_cloud()
        message.fields = message.fields[:2]
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_missing_xyz_field:z")

    def test_duplicate_field_name(self):
        message = valid_cloud()
        message.fields.append(_field("x", 0))
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_duplicate_field:x")

    def test_invalid_field_datatype(self):
        message = valid_cloud()
        message.fields[0].datatype = 99
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_field_datatype_invalid:x")

    def test_xyz_must_be_single_float_value(self):
        message = valid_cloud()
        message.fields[0].datatype = PointField.UINT32
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_xyz_field_not_float:x")

    def test_field_must_fit_inside_point_step(self):
        message = valid_cloud()
        message.fields[2].offset = 10
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_field_out_of_bounds:z")

    def test_zero_field_count_is_invalid(self):
        message = valid_cloud()
        message.fields[0].count = 0
        result = validate_pointcloud2(message, now_ros_ns=NOW_NS)
        self.assertEqual(result.state, INVALID)
        self.assertEqual(result.reason, "pointcloud_field_layout_invalid:x")


if __name__ == "__main__":
    unittest.main()
