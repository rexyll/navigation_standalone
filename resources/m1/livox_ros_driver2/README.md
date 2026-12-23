# Livox ROS Driver 2 CustomMsg reference

## Pinned upstream source

- Repository: https://github.com/Livox-SDK/livox_ros_driver2
- Pinned commit: 21445540f0d100dc86a7e6df312dd70bbdb4afdf
- Commit message: Support Mid360L Lidar
- Commit date: 2026-09-21
- Message definitions:
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/msg/CustomMsg.msg
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/msg/CustomPoint.msg
- Time generation and publication implementation:
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/src/comm/comm.h
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/src/comm/pub_handler.cpp
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/src/lddc.cpp
  - https://github.com/Livox-SDK/livox_ros_driver2/blob/21445540f0d100dc86a7e6df312dd70bbdb4afdf/README.md

## Message schema

CustomMsg contains:
- std_msgs/Header header
- uint64 timebase: time of the first point
- uint32 point_num
- uint8 lidar_id
- uint8[3] rsvd
- CustomPoint[] points

Each CustomPoint contains:
- uint32 offset_time
- float32 x, y, z
- uint8 reflectivity, tag, line

The upstream message comments explicitly state that offset_time is relative to timebase, but they do not directly annotate its unit.

## Time-unit derivation for the pinned driver commit

The unit is derived from the implementation path rather than guessed from the uint32 type:

1. src/comm/comm.h defines kNsPerSecond = 1000000000 and kRatioOfMsToNs = 1000000, each explicitly labelled in nanoseconds.
2. src/comm/pub_handler.cpp computes RawPacket.point_interval from the packet time_interval and marks the result with a //ns comment. The same source builds each internal point timestamp as pkt.time_stamp + i * pkt.point_interval.
3. Lddc::InitCustomMsg copies pkg.base_time into CustomMsg.timebase; for ROS 2 it assigns header.stamp = rclcpp::Time(timestamp).
4. Lddc::FillPointsToCustomMsg assigns offset_time = points[i].offset_time - pkg.base_time.

For this pinned implementation, offset_time is therefore a nanosecond delta from timebase; the ROS 2 header.stamp is constructed from the same numeric base-time value. offset_time is not an absolute timestamp.

## Clock-domain limitation

The driver source defines timestamp types for NoSync, gPTP/PTP, and GPS. In NoSync mode, GetEthPacketTimestamp uses std::chrono::high_resolution_clock::now().time_since_epoch().count(); the C++ standard does not prescribe a universal period for high_resolution_clock. The CustomMsg itself does not carry the timestamp-type flag. Therefore, comparing timebase to the ROS system clock is only valid after confirming the driver build/platform clock semantics and configured timestamp mode. The validator accepts now_ros_ns only as an explicit optional input; when clock-domain comparability is not established, callers must omit that argument and still validate message structure and intra-frame nanosecond offsets.

## Project validation boundary

- The contract validator checks the pinned message structure, scalar ranges, finite XYZ, point-count consistency, header/timebase equality, and uint32 nanosecond offsets.
- Unit tests use simple Python fixtures that mirror the .msg schema; this proves the pure structural contract, not that the generated Livox ROS interface package is installed or that a physical LiDAR publishes correctly.
- This repository does not add livox_ros_driver2 as a mandatory dependency. Actual ROS message binding, QoS, timestamp-mode, device/firmware, packet-loss, and hardware-bag replay remain separate integration tasks.
- Do not infer offset_time units from a different driver version, firmware family, or unrelated ROS1 wrapper without rechecking the pinned implementation.
