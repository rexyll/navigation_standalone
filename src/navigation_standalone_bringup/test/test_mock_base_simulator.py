import math

from navigation_standalone_bringup_mock_import import ray_box


def test_ray_hits_front_face():
    distance = ray_box(0.0, 0.0, 1.0, 0.0, (2.0, 3.0, -1.0, 1.0))
    assert math.isclose(distance, 2.0)


def test_ray_misses_box():
    distance = ray_box(0.0, 0.0, 1.0, 0.0, (2.0, 3.0, 2.0, 3.0))
    assert distance is None


def test_ray_parallel_outside_box():
    distance = ray_box(0.0, 4.0, 1.0, 0.0, (2.0, 3.0, -1.0, 1.0))
    assert distance is None
