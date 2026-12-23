import sys
from pathlib import Path
import math

from builtin_interfaces.msg import Time
from sensor_msgs.msg import LaserScan

SCRIPTS_DIR = Path(__file__).parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from mock_base_simulator import _set_scan_stamp_from_transform
from mock_geometry import ray_box


def test_ray_hits_front_face():
    distance = ray_box(0.0, 0.0, 1.0, 0.0, (2.0, 3.0, -1.0, 1.0))
    assert math.isclose(distance, 2.0)


def test_ray_misses_box():
    distance = ray_box(0.0, 0.0, 1.0, 0.0, (2.0, 3.0, 2.0, 3.0))
    assert distance is None


def test_ray_parallel_outside_box():
    distance = ray_box(0.0, 4.0, 1.0, 0.0, (2.0, 3.0, -1.0, 1.0))
    assert distance is None


def test_scan_uses_latest_available_transform_stamp():
    scan = LaserScan()
    transform_stamp = Time(sec=123, nanosec=456)

    assert _set_scan_stamp_from_transform(scan, transform_stamp)
    assert scan.header.stamp == transform_stamp


def test_scan_is_not_published_before_transform_exists():
    scan = LaserScan()

    assert not _set_scan_stamp_from_transform(scan, None)
    assert scan.header.stamp.sec == 0
    assert scan.header.stamp.nanosec == 0
