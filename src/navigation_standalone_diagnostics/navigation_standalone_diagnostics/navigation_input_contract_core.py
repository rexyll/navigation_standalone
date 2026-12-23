"""Provenance: rexyll/robdog_nav2/nav @ 17e9daa399afbd11eb74288f5cfa777d8c7c7944
Original path: src/robodog_bringup/scripts/navigation_input_contract_core.py
"""

"""Pure validation helpers for Nav2 localization and obstacle inputs."""

from dataclasses import dataclass
import math
from typing import Iterable, Optional, Sequence, Tuple


NOT_RECEIVED = "NOT_RECEIVED"
FRESH = "FRESH"
STALE = "STALE"
INVALID = "INVALID"

_SYMMETRY_REL_TOL = 1e-9
_PSD_REL_TOL = 1e-10
_EIGEN_REL_TOL = 1e-14


@dataclass(frozen=True)
class ContractResult:
    """Result of validating one input message."""

    state: str
    reason: str
    metrics: Tuple[Tuple[str, str], ...] = ()


def classify_receive_age(
    last_receive_monotonic: Optional[float],
    now_monotonic: float,
    timeout_sec: float,
) -> Tuple[str, Optional[float]]:
    """Classify a stream using host monotonic receive time."""
    if not math.isfinite(timeout_sec) or timeout_sec <= 0.0:
        raise ValueError("timeout_sec must be finite and greater than zero")
    if not math.isfinite(now_monotonic):
        raise ValueError("now_monotonic must be finite")
    if last_receive_monotonic is None:
        return NOT_RECEIVED, None
    if not math.isfinite(last_receive_monotonic):
        return INVALID, None
    age = now_monotonic - last_receive_monotonic
    if age < 0.0:
        return INVALID, age
    if age > timeout_sec:
        return STALE, age
    return FRESH, age


def _stamp_ns(stamp) -> int:
    sec = int(stamp.sec)
    nanosec = int(stamp.nanosec)
    if sec < 0 or nanosec < 0 or nanosec >= 1_000_000_000:
        raise ValueError("header_stamp_invalid")
    return sec * 1_000_000_000 + nanosec


def _validate_stamp(
    stamp,
    now_ros_ns: Optional[int],
    max_age_sec: float,
    future_tolerance_sec: float,
) -> ContractResult:
    try:
        source_ns = _stamp_ns(stamp)
    except (AttributeError, TypeError, ValueError):
        return ContractResult(INVALID, "header_stamp_invalid")

    if source_ns <= 0:
        return ContractResult(INVALID, "header_stamp_zero")

    if now_ros_ns is None or now_ros_ns <= 0:
        return ContractResult(FRESH, "header_stamp_present")

    age_sec = (now_ros_ns - source_ns) / 1e9
    if age_sec < -future_tolerance_sec:
        return ContractResult(
            INVALID,
            "header_stamp_in_future",
            (("stamp_age_sec", f"{age_sec:.6f}"),),
        )
    if max_age_sec > 0.0 and age_sec > max_age_sec:
        return ContractResult(
            STALE,
            "header_stamp_stale",
            (("stamp_age_sec", f"{age_sec:.6f}"),),
        )
    return ContractResult(
        FRESH,
        "header_stamp_valid",
        (("stamp_age_sec", f"{age_sec:.6f}"),),
    )


def _finite(values: Iterable[float], field_name: str) -> Optional[str]:
    for index, value in enumerate(values):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return f"{field_name}[{index}]_not_numeric"
        if not math.isfinite(number):
            return f"{field_name}[{index}]_not_finite"
    return None


def _minimum_symmetric_eigenvalue(
    matrix: Sequence[Sequence[float]],
    scale: float,
) -> float:
    """Return the minimum eigenvalue using Jacobi rotations for small matrices."""
    dimension = len(matrix)
    work = [list(row) for row in matrix]
    if scale == 0.0:
        return 0.0

    threshold = _EIGEN_REL_TOL * scale
    max_iterations = 100 * dimension * dimension
    for _ in range(max_iterations):
        p, q = 0, 1
        largest = 0.0
        for row in range(dimension):
            for column in range(row + 1, dimension):
                candidate = abs(work[row][column])
                if candidate > largest:
                    largest = candidate
                    p, q = row, column
        if largest <= threshold:
            return min(work[index][index] for index in range(dimension))

        app = work[p][p]
        aqq = work[q][q]
        apq = work[p][q]
        tau = (aqq - app) / (2.0 * apq)
        tangent = math.copysign(1.0, tau) / (
            abs(tau) + math.hypot(1.0, tau)
        )
        cosine = 1.0 / math.sqrt(1.0 + tangent * tangent)
        sine = tangent * cosine

        for index in range(dimension):
            if index == p or index == q:
                continue
            aip = work[index][p]
            aiq = work[index][q]
            new_aip = cosine * aip - sine * aiq
            new_aiq = sine * aip + cosine * aiq
            work[index][p] = new_aip
            work[p][index] = new_aip
            work[index][q] = new_aiq
            work[q][index] = new_aiq

        work[p][p] = app - tangent * apq
        work[q][q] = aqq + tangent * apq
        work[p][q] = 0.0
        work[q][p] = 0.0

    raise ValueError("covariance_eigenvalue_check_did_not_converge")


def validate_covariance(
    values: Sequence[float],
    field_name: str,
    dimension: int = 6,
) -> Optional[str]:
    """Validate covariance length, finite entries, symmetry, and PSD."""
    if dimension < 2:
        return f"{field_name}_invalid_dimension"
    expected = dimension * dimension
    if len(values) != expected:
        return f"{field_name}_invalid_length"

    non_finite = _finite(values, field_name)
    if non_finite:
        return non_finite

    matrix = [
        [float(values[row * dimension + column]) for column in range(dimension)]
        for row in range(dimension)
    ]
    scale = max((abs(float(value)) for value in values), default=0.0)
    symmetry_tolerance = _SYMMETRY_REL_TOL * max(scale, 1e-30)
    diagonal_tolerance = _PSD_REL_TOL * scale

    for index in range(dimension):
        if matrix[index][index] < -diagonal_tolerance:
            return f"{field_name}_negative_diagonal"

    for row in range(dimension):
        for column in range(row + 1, dimension):
            upper = matrix[row][column]
            lower = matrix[column][row]
            if abs(upper - lower) > symmetry_tolerance:
                return f"{field_name}_not_symmetric"
            average = 0.5 * upper + 0.5 * lower
            matrix[row][column] = average
            matrix[column][row] = average

    try:
        minimum = _minimum_symmetric_eigenvalue(matrix, scale)
    except ValueError:
        return f"{field_name}_eigenvalue_check_failed"
    if minimum < -diagonal_tolerance:
        return f"{field_name}_not_positive_semidefinite"
    return None


def validate_odometry(
    message,
    expected_odom_frame: str = "odom",
    expected_base_frame: str = "base_link",
    now_ros_ns: Optional[int] = None,
    max_stamp_age_sec: float = 1.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate the structural input contract for nav_msgs/Odometry."""
    if message.header.frame_id != expected_odom_frame:
        return ContractResult(INVALID, "unexpected_odom_frame")
    if message.child_frame_id != expected_base_frame:
        return ContractResult(INVALID, "unexpected_base_frame")

    stamp_result = _validate_stamp(
        message.header.stamp,
        now_ros_ns,
        max_stamp_age_sec,
        future_tolerance_sec,
    )
    if stamp_result.state in (INVALID, STALE):
        return stamp_result

    pose = message.pose.pose
    twist = message.twist.twist
    pose_values = (
        pose.position.x, pose.position.y, pose.position.z,
        pose.orientation.x, pose.orientation.y,
        pose.orientation.z, pose.orientation.w,
    )
    twist_values = (
        twist.linear.x, twist.linear.y, twist.linear.z,
        twist.angular.x, twist.angular.y, twist.angular.z,
    )
    problem = _finite(pose_values, "pose")
    if problem:
        return ContractResult(INVALID, problem)
    problem = _finite(twist_values, "twist")
    if problem:
        return ContractResult(INVALID, problem)

    quaternion_norm = math.sqrt(sum(float(value) ** 2 for value in pose_values[3:7]))
    if quaternion_norm < 1e-6:
        return ContractResult(INVALID, "orientation_quaternion_degenerate")

    problem = validate_covariance(message.pose.covariance, "pose_covariance")
    if problem:
        return ContractResult(INVALID, problem)
    problem = validate_covariance(message.twist.covariance, "twist_covariance")
    if problem:
        return ContractResult(INVALID, problem)

    return ContractResult(FRESH, "odometry_contract_valid", stamp_result.metrics)


def validate_laser_scan(
    message,
    expected_frame: str = "base_link",
    now_ros_ns: Optional[int] = None,
    max_stamp_age_sec: float = 1.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate the structural input contract for sensor_msgs/LaserScan."""
    if message.header.frame_id != expected_frame:
        return ContractResult(INVALID, "unexpected_scan_frame")

    stamp_result = _validate_stamp(
        message.header.stamp,
        now_ros_ns,
        max_stamp_age_sec,
        future_tolerance_sec,
    )
    if stamp_result.state in (INVALID, STALE):
        return stamp_result

    scalar_values = (
        message.angle_min,
        message.angle_max,
        message.angle_increment,
        message.time_increment,
        message.scan_time,
        message.range_min,
        message.range_max,
    )
    problem = _finite(scalar_values, "scan_parameters")
    if problem:
        return ContractResult(INVALID, problem)

    if message.angle_increment <= 0.0:
        return ContractResult(INVALID, "angle_increment_not_positive")
    if message.angle_max <= message.angle_min:
        return ContractResult(INVALID, "angle_bounds_invalid")
    if message.range_min < 0.0 or message.range_max <= message.range_min:
        return ContractResult(INVALID, "range_bounds_invalid")
    if message.time_increment < 0.0 or message.scan_time < 0.0:
        return ContractResult(INVALID, "scan_timing_negative")
    if len(message.ranges) < 2:
        return ContractResult(INVALID, "scan_has_too_few_ranges")
    if message.intensities and len(message.intensities) != len(message.ranges):
        return ContractResult(INVALID, "intensity_length_mismatch")

    problem = _finite(message.intensities, "intensities")
    if problem:
        return ContractResult(INVALID, problem)

    for index, value in enumerate(message.ranges):
        value = float(value)
        if math.isnan(value) or value == -math.inf:
            return ContractResult(INVALID, f"ranges[{index}]_invalid")
        # Positive infinity is a valid no-return measurement in LaserScan.
        # Finite values outside range_min/range_max are ignored by consumers.
    return ContractResult(FRESH, "laser_scan_contract_valid", stamp_result.metrics)

_POINTFIELD_TYPE_SIZES = {
    1: 1,  # INT8
    2: 1,  # UINT8
    3: 2,  # INT16
    4: 2,  # UINT16
    5: 4,  # INT32
    6: 4,  # UINT32
    7: 4,  # FLOAT32
    8: 8,  # FLOAT64
}


def validate_pointcloud2(
    message,
    expected_frame: str = "",
    now_ros_ns: Optional[int] = None,
    max_stamp_age_sec: float = 1.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate a PointCloud2 layout without decoding or modifying point data.

    This is a structural contract only. It checks frame/time, dimensions,
    strides, buffer length, field layout, and the required floating-point XYZ
    fields. It deliberately does not assume any vendor-specific point-time
    encoding (for example, Livox CustomMsg offset_time).
    """
    try:
        frame_id = str(message.header.frame_id)
    except (AttributeError, TypeError, ValueError):
        return ContractResult(INVALID, "pointcloud_header_missing")

    if not frame_id.strip():
        return ContractResult(INVALID, "pointcloud_frame_empty")
    if expected_frame and frame_id != expected_frame:
        return ContractResult(INVALID, "unexpected_pointcloud_frame")

    try:
        stamp_result = _validate_stamp(
            message.header.stamp,
            now_ros_ns,
            max_stamp_age_sec,
            future_tolerance_sec,
        )
    except (AttributeError, TypeError, ValueError):
        return ContractResult(INVALID, "pointcloud_header_stamp_invalid")
    if stamp_result.state in (INVALID, STALE):
        return stamp_result

    try:
        width = int(message.width)
        height = int(message.height)
        point_step = int(message.point_step)
        row_step = int(message.row_step)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return ContractResult(INVALID, "pointcloud_layout_missing")

    if width <= 0 or height <= 0:
        return ContractResult(INVALID, "pointcloud_empty")
    if point_step <= 0:
        return ContractResult(INVALID, "pointcloud_point_step_invalid")
    if row_step < point_step * width:
        return ContractResult(INVALID, "pointcloud_row_step_too_small")

    try:
        data_length = len(message.data)
    except (AttributeError, TypeError):
        return ContractResult(INVALID, "pointcloud_data_missing")
    expected_data_length = row_step * height
    if data_length != expected_data_length:
        return ContractResult(
            INVALID,
            "pointcloud_data_length_mismatch",
            (
                ("expected_data_bytes", str(expected_data_length)),
                ("actual_data_bytes", str(data_length)),
            ),
        )

    try:
        fields = list(message.fields)
    except (AttributeError, TypeError):
        return ContractResult(INVALID, "pointcloud_fields_missing")
    if not fields:
        return ContractResult(INVALID, "pointcloud_fields_empty")

    names = set()
    field_map = {}
    for index, field in enumerate(fields):
        try:
            name = str(field.name)
            offset = int(field.offset)
            datatype = int(field.datatype)
            count = int(field.count)
        except (AttributeError, TypeError, ValueError, OverflowError):
            return ContractResult(
                INVALID, f"pointcloud_field[{index}]_metadata_invalid"
            )

        if not name.strip():
            return ContractResult(
                INVALID, f"pointcloud_field[{index}]_name_empty"
            )
        if name in names:
            return ContractResult(INVALID, f"pointcloud_duplicate_field:{name}")
        names.add(name)

        type_size = _POINTFIELD_TYPE_SIZES.get(datatype)
        if type_size is None:
            return ContractResult(
                INVALID, f"pointcloud_field_datatype_invalid:{name}"
            )
        if offset < 0 or count <= 0:
            return ContractResult(
                INVALID, f"pointcloud_field_layout_invalid:{name}"
            )
        field_end = offset + type_size * count
        if field_end > point_step:
            return ContractResult(
                INVALID, f"pointcloud_field_out_of_bounds:{name}"
            )
        field_map[name] = (datatype, count, offset)

    for axis in ("x", "y", "z"):
        if axis not in field_map:
            return ContractResult(
                INVALID, f"pointcloud_missing_xyz_field:{axis}"
            )
        datatype, count, _ = field_map[axis]
        if datatype not in (7, 8) or count != 1:
            return ContractResult(
                INVALID, f"pointcloud_xyz_field_not_float:{axis}"
            )

    point_count = width * height
    metrics = (
        ("frame_id", frame_id),
        ("width", str(width)),
        ("height", str(height)),
        ("point_count", str(point_count)),
        ("point_step", str(point_step)),
        ("row_step", str(row_step)),
        ("data_bytes", str(data_length)),
        ("field_count", str(len(fields))),
    )
    return ContractResult(FRESH, "pointcloud2_layout_valid", metrics)

# Source-pinned contract for Livox-SDK/livox_ros_driver2.
# Upstream message comments state only that offset_time is relative to
# timebase. The pinned driver implementation derives it from nanosecond
# per-point intervals and maps timebase to the ROS 2 nanosecond Time value.
LIVOX_ROS_DRIVER2_REPOSITORY = "https://github.com/Livox-SDK/livox_ros_driver2"
LIVOX_ROS_DRIVER2_PINNED_COMMIT = (
    "21445540f0d100dc86a7e6df312dd70bbdb4afdf"
)
LIVOX_CUSTOMMSG_OFFSET_TIME_UNIT = "ns"
_LIVOX_UINT8_MAX = 0xFF
_LIVOX_UINT32_MAX = 0xFFFFFFFF
_LIVOX_UINT64_MAX = 0xFFFFFFFFFFFFFFFF


def validate_livox_custom_msg(
    message,
    expected_frame: str = "",
    now_ros_ns: Optional[int] = None,
    max_timebase_age_sec: float = 0.0,
    future_tolerance_sec: float = 0.05,
) -> ContractResult:
    """Validate the source-pinned livox_ros_driver2 CustomMsg structure.

    For commit 21445540f0d100dc86a7e6df312dd70bbdb4afdf, offset_time is a
    nanosecond delta from timebase. Pass now_ros_ns only if the selected
    timestamp source is known to be comparable with the ROS clock.
    """
    try:
        frame_id = str(message.header.frame_id)
        header_ns = _stamp_ns(message.header.stamp)
        timebase_ns = int(message.timebase)
        point_num = int(message.point_num)
        lidar_id = int(message.lidar_id)
        reserved = list(message.rsvd)
        points = list(message.points)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return ContractResult(INVALID, "livox_custommsg_header_or_metadata_invalid")

    if not frame_id.strip():
        return ContractResult(INVALID, "livox_custommsg_frame_empty")
    if expected_frame and frame_id != expected_frame:
        return ContractResult(INVALID, "livox_custommsg_unexpected_frame")

    if timebase_ns <= 0 or timebase_ns > _LIVOX_UINT64_MAX:
        return ContractResult(INVALID, "livox_custommsg_timebase_invalid")
    if header_ns <= 0:
        return ContractResult(INVALID, "livox_custommsg_header_stamp_zero")
    if header_ns != timebase_ns:
        return ContractResult(INVALID, "livox_custommsg_header_timebase_mismatch")

    if point_num <= 0 or point_num > _LIVOX_UINT32_MAX:
        return ContractResult(INVALID, "livox_custommsg_point_num_invalid")
    if len(points) != point_num:
        return ContractResult(INVALID, "livox_custommsg_point_count_mismatch")
    if lidar_id < 0 or lidar_id > _LIVOX_UINT8_MAX:
        return ContractResult(INVALID, "livox_custommsg_lidar_id_invalid")
    if len(reserved) != 3:
        return ContractResult(INVALID, "livox_custommsg_reserved_length_invalid")
    try:
        reserved_values = [int(value) for value in reserved]
    except (TypeError, ValueError, OverflowError):
        return ContractResult(INVALID, "livox_custommsg_reserved_value_invalid")
    if any(value < 0 or value > _LIVOX_UINT8_MAX for value in reserved_values):
        return ContractResult(INVALID, "livox_custommsg_reserved_value_invalid")

    if now_ros_ns is not None and int(now_ros_ns) > 0:
        if (
            not math.isfinite(max_timebase_age_sec)
            or max_timebase_age_sec < 0.0
            or not math.isfinite(future_tolerance_sec)
            or future_tolerance_sec < 0.0
        ):
            return ContractResult(INVALID, "livox_custommsg_time_limits_invalid")
        age_sec = (int(now_ros_ns) - timebase_ns) / 1e9
        if age_sec < -future_tolerance_sec:
            return ContractResult(
                INVALID,
                "livox_custommsg_timebase_in_future",
                (("timebase_age_sec", f"{age_sec:.9f}"),),
            )
        if max_timebase_age_sec > 0.0 and age_sec > max_timebase_age_sec:
            return ContractResult(
                STALE,
                "livox_custommsg_timebase_stale",
                (("timebase_age_sec", f"{age_sec:.9f}"),),
            )

    max_offset_ns = 0
    for index, point in enumerate(points):
        try:
            x = float(point.x)
            y = float(point.y)
            z = float(point.z)
            raw_offset = point.offset_time
            offset_ns = int(raw_offset)
            reflectivity = int(point.reflectivity)
            tag = int(point.tag)
            line = int(point.line)
        except (AttributeError, TypeError, ValueError, OverflowError):
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_field_invalid"
            )

        if not all(math.isfinite(value) for value in (x, y, z)):
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_xyz_not_finite"
            )
        if offset_ns != raw_offset or offset_ns < 0 or offset_ns > _LIVOX_UINT32_MAX:
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_offset_time_invalid"
            )
        if timebase_ns + offset_ns > _LIVOX_UINT64_MAX:
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_absolute_time_overflow"
            )
        if reflectivity < 0 or reflectivity > _LIVOX_UINT8_MAX:
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_reflectivity_invalid"
            )
        if tag < 0 or tag > _LIVOX_UINT8_MAX:
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_tag_invalid"
            )
        if line < 0 or line > _LIVOX_UINT8_MAX:
            return ContractResult(
                INVALID, f"livox_custommsg_point[{index}]_line_invalid"
            )
        max_offset_ns = max(max_offset_ns, offset_ns)

    metrics = (
        ("frame_id", frame_id),
        ("timebase_ns", str(timebase_ns)),
        ("timebase_unit", "ns"),
        ("offset_time_unit", "ns"),
        ("point_num", str(point_num)),
        ("lidar_id", str(lidar_id)),
        ("max_offset_time_ns", str(max_offset_ns)),
        ("max_absolute_point_time_ns", str(timebase_ns + max_offset_ns)),
    )
    return ContractResult(FRESH, "livox_custommsg_layout_valid", metrics)

