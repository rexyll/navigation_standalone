# SRS — 机器狗自主导航系统软件需求规格说明书

- 文档版本：0.1
- 状态：MVP需求基线；接口名称和阈值须在硬件冻结后评审
- 规范用词：**必须**为强制要求；**建议**为设计建议；**可选**为非MVP功能

## 1. 系统边界

系统包括：
1. 机器人侧 ROS 2 节点：驱动适配、定位、地图/感知、Nav2、命令仲裁、安全和诊断；
2. 开发/部署工具：RViz2、配置文件、地图服务、日志与 rosbag；
3. 轻量操作端：状态、地图、目标点、暂停/取消、手动接管；
4. 机器人本体厂商控制栈：由本项目 Adapter 调用，不属于本项目内部实现。

Nav2 不负责四足步态生成、关节伺服或动态平衡。MVP将四足本体视作具有受限平面运动能力的移动平台，由厂商控制器处理步态。

## 2. 功能需求

### 2.1 本体与传感器接入

| ID | 需求 | 优先级 | 验收证据 |
|---|---|---|---|
| FR-ROB-001 | 系统必须通过独立 Robot Adapter 获取本体运行模式、电池、健康状态和可用运动能力 | P0 | 接口契约测试 |
| FR-ROB-002 | 本体状态必须包含来源时间、接收时间、frame、单位、序列号/会话和质量状态 | P0 | 消息校验测试 |
| FR-SEN-001 | 系统必须接入至少一种真实障碍传感器；首选 MID-360 PointCloud2 管线 | P0 | 实际驱动和 rosbag 证据 |
| FR-SEN-002 | LiDAR 输入必须明确 CustomMsg/PointCloud2 的 frame、stamp、字段、时间单位和 QoS | P0 | 消息契约及数据回放 |
| FR-SEN-003 | IMU 输入必须明确角速度/加速度单位、轴向、frame、时钟和协方差 | P0 | 标定报告和回放 |
| FR-SEN-004 | 每个输入源必须监测超时、无效值、时间倒退、队列堆积和 frame 错误 | P0 | Fault injection 测试 |
| FR-SEN-005 | 双目、GNSS/RTK 可作为后续输入；未标定/未验证数据不得默认加入定位或安全链 | P1 | 独立传感器 Gate |

### 2.2 定位、坐标与地图

| ID | 需求 | 优先级 | 验收证据 |
|---|---|---|---|
| FR-LOC-001 | 系统必须提供连续、可信的局部机器人位姿/里程计输入 | P0 | 独立真值/回放评测 |
| FR-LOC-002 | 里程计必须提供 pose/twist、frame、时间戳和有效协方差/质量；未知协方差不得伪造为零 | P0 | 数据结构与质量测试 |
| FR-LOC-003 | `map -> odom` 与 `odom -> base_link` 各自必须只有一个权威 TF 发布者 | P0 | TF graph 审计 |
| FR-LOC-004 | 传感器到本体的静态外参必须可配置、可追溯并由标定/测量确认 | P0 | 标定记录 |
| FR-MAP-001 | MVP必须支持加载已保存的 Nav2 地图及地图元数据 | P0 | 启动/切图测试 |
| FR-MAP-002 | 可选支持 SLAM 在线建图和保存；若 MVP 采用预建图定位，可延后在线建图 | P1 | Map save/load 测试 |
| FR-MAP-003 | 地图 frame、分辨率、原点、地图版本和场地标识必须记录 | P0 | 配置校验 |

### 2.3 导航与避障

| ID | 需求 | 优先级 | 验收证据 |
|---|---|---|---|
| FR-NAV-001 | 系统必须支持 NavigateToPose 目标点导航 | P0 | Action 集成测试 |
| FR-NAV-002 | 系统必须支持取消目标并确认旧命令已撤销 | P0 | cancel/停止测试 |
| FR-NAV-003 | Nav2 必须具备 Global Planner、Controller、BT Navigator、Costmap 和恢复行为 | P0 | 运行图及动作测试 |
| FR-NAV-004 | 系统必须支持静态障碍物标记和局部重规划 | P0 | 仿真和实机障碍场景 |
| FR-NAV-005 | 动态障碍物无法安全绕行时，必须停止或报告失败，不得盲目持续前进 | P0 | 动态障碍故障注入 |
| FR-NAV-006 | 所有 Nav2 速度/加速度/角速度约束必须与实际四足本体能力一致 | P0 | 厂商数据和实测 |
| FR-NAV-007 | MVP仅保证受控平地导航；台阶、楼梯和崎岖地形不得宣称可通行 | P0 | 产品边界审查 |
| FR-NAV-008 | 多航点和路线录制可作为 P1，不是 P0 阻断项 | P1 | Waypoint 测试 |

### 2.4 命令与安全

| ID | 需求 | 优先级 | 验收证据 |
|---|---|---|---|
| FR-CMD-001 | 自主、遥控、维护和停止命令必须进行互斥仲裁 | P0 | 命令仲裁测试 |
| FR-CMD-002 | 手动控制必须支持 deadman/租约超时；输入停止后命令必须归零/撤销 | P0 | Teleop timeout 测试 |
| FR-CMD-003 | Nav2 Twist 不得未经适配直接映射为厂商 SDK 命令 | P0 | 代码审查 |
| FR-CMD-004 | Adapter 必须校验本体状态机、允许运动模式、速度边界和命令时效 | P0 | 模拟 SDK 测试 |
| FR-CMD-005 | 真实命令输出必须具有底层 watchdog/ACK 或等效故障检测 | P0 | 台架/厂商接口证据 |
| FR-SAFE-001 | 急停状态必须进入运动许可判断；急停触发时关闭运动命令门 | P0 | E-stop 接口测试 |
| FR-SAFE-002 | 定位失效、TF 丢失、障碍观测过期或本体状态不健康时必须触发配置好的安全停止策略 | P0 | Fault injection |
| FR-SAFE-003 | 软件 Collision Monitor 不得被视为安全认证装置，也不得替代硬件急停/驱动安全链 | P0 | 风险评审 |
| FR-SAFE-004 | 网络中断不得导致机器人继续接收过期远程命令 | P0 | Network loss 测试 |

### 2.5 诊断、日志和操作

| ID | 需求 | 优先级 | 验收证据 |
|---|---|---|---|
| FR-DIAG-001 | 系统必须聚合传感器、定位、TF、Costmap、Nav2 和本体诊断 | P0 | DiagnosticArray |
| FR-DIAG-002 | 诊断状态至少区分 NOT_RECEIVED、FRESH、STALE、INVALID、DEGRADED | P0 | 状态机单测 |
| FR-LOG-001 | 必须支持记录关键 ROS topics、参数快照、地图版本和软件版本 | P0 | rosbag/日志回放 |
| FR-UI-001 | 开发人员必须能够在 RViz2 查看地图、位姿、目标、规划路径和障碍观测 | P0 | RViz配置 |
| FR-UI-002 | 操作端必须支持连接状态、导航目标、暂停/取消、模式和故障显示 | P1 | UI验收 |
| FR-UI-003 | 操作端手动控制必须受同一命令仲裁和安全门保护 | P1 | 集成测试 |

## 3. 非功能需求

| ID | 类别 | 要求 |
|---|---|---|
| NFR-001 | 可部署性 | 采用固定 ROS 2 发行版和依赖锁定；同一源码应支持可复现构建 |
| NFR-002 | 模块化 | 传感器、定位、Nav2、机器人运动接口分离，不能把厂商 SDK 依赖扩散到 Nav2 核心 |
| NFR-003 | 实时性 | 关键节点记录采样时间、接收时间和处理延迟；目标频率和延迟阈值按目标硬件实测冻结 |
| NFR-004 | 健壮性 | 输入过期、时间回退、DDS断连、节点崩溃必须有可检测结果和安全降级 |
| NFR-005 | 可维护性 | 参数有默认值、范围校验和说明；配置变更有版本记录 |
| NFR-006 | 可测试性 | 核心逻辑可单测，ROS接口可集成测试，传感器链路可 bag 回放 |
| NFR-007 | 可观测性 | 统一诊断、结构化日志、状态转移和错误码 |
| NFR-008 | 安全性 | 运动命令默认关闭；未经授权的节点不得发布真实本体命令 |
| NFR-009 | 数据管理 | rosbag、地图和日志不默认提交到 Git；大文件用独立制品/数据管理策略 |
| NFR-010 | 可扩展性 | 使用稳定的导航 API 和 Embodiment Adapter 为不同四足/人形本体预留边界 |

## 4. 软件运行接口（建议基线）

以下为项目接口建议，不代表所有名称已在新仓库实现。最终以接口控制文档（ICD）冻结为准。

### 4.1 输入 Topics

| Topic | ROS类型 | 说明 |
|---|---|---|
| `/livox/lidar` | `livox_ros_driver2/msg/CustomMsg` | MID-360 原始输入；保留逐点时间字段供 LIO 使用 |
| `/livox/imu` | `sensor_msgs/msg/Imu` | LiDAR驱动的IMU输出，单位/时钟须核验 |
| `/robot/imu/data` | `sensor_msgs/msg/Imu` | 统一本体IMU接口（若由厂商桥接） |
| `/robot/odometry` | `nav_msgs/msg/Odometry` | 仅在真实位置/速度和质量可信后发布 |
| `/points/obstacles` | `sensor_msgs/msg/PointCloud2` | 经过过滤的障碍观测，可供 Nav2 costmap |
| `/scan` | `sensor_msgs/msg/LaserScan` | 仅用于已有二维雷达或明确验证的降维方案 |
| `/robot/status` | 标准诊断或项目消息 | 电量、模式、急停、控制器健康、命令超时 |

### 4.2 TF

预期树：

```text
map
 └── odom
      └── base_link
           ├── imu_link
           ├── lidar_link
           ├── left_camera_optical_frame
           └── right_camera_optical_frame
```

约束：
- SLAM/全局定位或定位管理器负责 `map -> odom`；
- 可信局部里程计负责 `odom -> base_link`；
- robot_state_publisher/静态外参负责传感器固定变换；
- 不允许 Mock TF 和真实定位同时发布同一 child frame；
- 每条 TF 必须记录发布者、时间源和有效性。

### 4.3 输出 Topics / Actions

| 接口 | 类型 | 说明 |
|---|---|---|
| `/navigate_to_pose` | Nav2 Action | 目标点导航 |
| `/navigate_through_poses` | Nav2 Action | 多航点导航，P1 |
| `/cmd_vel_nav` | Twist/TwistStamped | Nav2内部意图命令 |
| `/cmd_vel_smoothed` | Twist/TwistStamped | 限速/平滑后的命令 |
| `/cmd_vel_safe` | Twist/TwistStamped | 通过软件碰撞监控后的命令 |
| `/cmd_vel_vendor` | 厂商协议/内部类型 | 只能由 Adapter 发布，需安全 Gate |
| `/diagnostics/navigation_input` | DiagnosticArray | 输入新鲜度、TF、定位健康 |
| `/diagnostics/robot` | DiagnosticArray | 本体状态和运动接口健康 |

Velocity topic 名称、Twist 与 TwistStamped 选择、命令仲裁顺序和 remapping 必须在 bringup 接线审计后锁定。

## 5. 状态机和故障策略

推荐状态：

```text
DISCONNECTED
  -> CONNECTED
  -> INPUTS_CHECKING
  -> READY
  -> LOCALIZED
  -> NAVIGATING
  -> STOPPING
  -> READY

任何运行态出现急停、输入过期、定位失效、本体故障：
  -> MOTION_INHIBITED
  -> FAULT / OPERATOR_REQUIRED
```

关键约束：
- `READY` 不等于允许运动；必须再满足运动许可条件。
- 导航 Action 成功/取消不替代本体停止 ACK。
- 失联时停止接收远程命令，不能继续保持上一条非零速度。
- 无法确认当前速度/停止状态时，进入故障锁止，要求人工检查。

## 6. 配置要求

每个机器人型号至少有一份独立配置：
- 机器人形状/footprint；
- base frame 与各传感器 frame；
- 最大线速度、角速度、加速度；
- 允许运动模式及侧移能力；
- 传感器 topic、QoS、频率和最大数据年龄；
- costmap obstacle height/range；
- TF tolerance；
- 定位质量门限；
- 命令 timeout、lease 和 watchdog；
- 急停/本体故障状态映射。

不允许直接使用 Nav2 默认 TurtleBot/差速参数作为 Lite3 生产参数。

## 7. 验收要求

每项 P0 需求必须至少关联一个单元测试或集成测试。真实硬件行为还须有台架/实机记录。仿真成功只能关闭仿真测试项，不能关闭传感器、定位、运动控制和安全实机 Gate。
