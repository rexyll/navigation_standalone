# HLD — 机器狗自主导航系统软件总体设计说明书

- 文档版本：0.1
- 状态：MVP架构基线
- 主框架：ROS 2 + Nav2
- 首选部署：机器人边缘计算单元；远程操作端不承担实时安全职责

## 1. 设计目标

1. 快速复用 ROS 2 / Nav2 的成熟导航能力；
2. 明确导航、状态估计、传感器、四足运动接口和安全仲裁的边界；
3. 将机器狗专属能力集中在 Robot Adapter、Motion Adapter 和 Terrain Adapter；
4. 首个版本仅保证受控平地导航；
5. 给未来多品牌四足与人形机器人保留统一接口，但不提前实现双足控制。

## 2. 逻辑架构

```mermaid
flowchart TB
  subgraph UI[操作和开发工具]
    RV[RViz2 / ros2 CLI]
    OP[轻量操作端]
    CFG[配置/部署工具]
  end
  subgraph APP[任务和导航应用]
    ACT[Action Gateway]
    BT[Nav2 BT Navigator]
    PLAN[Planner Server]
    CTRL[Controller Server]
    COST[Global/Local Costmap]
  end
  subgraph STATE[感知与状态估计]
    LIDAR[LiDAR Driver/Adapter]
    IMU[IMU + Robot Telemetry]
    LIO[LIO/Local Odometry]
    LOC[Localization/TF Authority]
    OBS[Obstacle Adapter]
    DIAG[Input Health Monitor]
  end
  subgraph SAFE[命令与安全]
    COORD[Command Coordinator]
    SMOOTH[Velocity Smoother]
    COLL[Collision Monitor]
    GATE[Motion Safety Gate]
    ROBOT[Vendor Motion Adapter]
  end
  LIDAR --> LIO
  IMU --> LIO
  LIDAR --> OBS
  OBS --> COST
  LIO --> LOC
  IMU --> LOC
  LOC --> COST
  COST --> PLAN
  PLAN --> BT
  BT --> CTRL
  CTRL --> COORD
  OP --> ACT
  ACT --> BT
  COORD --> SMOOTH --> COLL --> GATE --> ROBOT
  DIAG --> GATE
  RV --> APP
  CFG --> STATE
  ROBOT --> IMU
  ROBOT --> DIAG
```

该图是目标架构。真实部署中节点可以组合运行，但逻辑边界、消息契约和安全责任必须保持清晰。

## 3. 运行时分层

### L0：硬件和厂商控制

- 机器狗运动控制器、关节伺服和步态控制；
- 传感器：3D LiDAR、IMU，后续增加相机/GNSS；
- 物理急停、驱动器安全状态和控制器 watchdog；
- 本层由厂商 SDK/固件负责的部分不应被 ROS 2 导航算法替代。

### L1：本体/传感器 Adapter

- 原始厂商状态只读采集；
- 单位、轴向、frame、时钟和质量统一；
- 传感器驱动与消息适配；
- 运动接口封装和命令状态握手；
- 任何真实运动命令需经过独立 Gate。

### L2：定位和环境输入

- LiDAR-IMU LIO 或经验证的本体 odometry；
- local/global localization；
- TF 管理；
- PointCloud2 过滤、自体过滤、地面/障碍基础处理；
- 输入 freshness、质量和 TF 监控。

MVP可以暂时用静态地图 + AMCL（若传感器形态适合）或固定来源 LIO/其他定位实现，具体必须根据实际传感器和运动状态验证。不要同时启用多个 `odom -> base_link` 发布者。

### L3：Nav2

- Map Server；
- Planner Server；
- Controller Server；
- BT Navigator；
- Behavior Server；
- Global/Local Costmap；
- Velocity Smoother；
- Collision Monitor；
- Lifecycle Manager。

MVP优先采用 Nav2 上游二进制/源码依赖，不维护自定义 Nav2 fork。只有在确认存在必要缺口后才开发插件。

### L4：命令仲裁与运动适配

建议逻辑链：

```text
Nav2 / Teleop / Docking intent
              |
      Command Coordinator
   (priority + lease + authority)
              |
       Velocity Smoother
              |
       Collision Monitor
              |
       Motion Safety Gate
              |
   Quadruped Motion Adapter
              |
     Vendor Motion Controller
```

现有 `robdog_nav2` 代码对 command authority、lease、arbiter、Action Gateway 和 Collision Monitor 已有实现与集成测试。迁移时应以真实 launch remap 为准重建命令流，不能只看单个节点接口。

## 4. ROS 2 软件包规划

第一轮建议控制在少量清晰的 ROS 2 packages，不要过度拆分：

| 新包建议 | 主要内容 | 代码来源 |
|---|---|---|
| `nav_standalone_description` | 真实 URDF/Xacro、sensor frame、robot_state_publisher | 新开发；旧仓库 description 只有 one-link fixture |
| `nav_standalone_robot_adapter` | 厂商状态、健康、运动能力和命令适配 | 从旧 Lite3 bridge 的消息契约/健康监控借鉴，真实 SDK 需新开发 |
| `nav_standalone_sensor_bringup` | LiDAR/IMU driver bringup、外参和过滤参数 | 从旧仓库 MID-360 审计和 build script 借鉴 |
| `nav_standalone_localization` | LIO、EKF、TF authority、定位质量 | 新整合；Point-LIO POC 可作候选但未实机通过 |
| `nav_standalone_navigation` | Nav2 参数、地图、BT、planner/controller/costmap | 复用 Nav2 上游 + 旧 bringup 模式 |
| `navigation_standalone_safety_core` | Action admission、coordinator、protocol、arbiter、lease核心逻辑 | 已从旧仓库选择性迁移；ROS wrappers 尚待接线 |
| `navigation_standalone_diagnostics` | Odometry、LaserScan、TF输入健康监控 | 已迁移只读监控；PointCloud2/Livox扩展待开发 |
| `nav_standalone_diagnostics` | 输入契约监控、系统健康 | 复用旧 navigation_input_monitor/core 并精简 |
| `nav_standalone_bringup` | 仿真、实机和开发启动文件 | 由旧 mock bringup 改造成分离的 launch |
| `nav_standalone_interfaces` | 必要的定制 msg/srv/action | 能使用标准消息时优先标准消息 |
| `nav_standalone_operator` | 轻量操作端 | P1开发，不阻断第一条命令行/RViz验证 |

## 5. 关键数据流

### 5.1 定位数据流

```text
LiDAR CustomMsg + IMU
         |
  LIO/State Estimator
         |
  Odometry + Health
         |
 odom -> base_link
         |
 map localization / SLAM
         |
     map -> odom
         |
       Nav2
```

注意：
- Point-LIO CustomMsg 原始数据必须保留逐点 offset_time；不要先转成丢失 per-point time 的普通点云再送入 LIO。
- LIO 的输出 frame、参考点（IMU origin/body/base）和时间戳必须明确；
- 未填充的 Odometry twist/covariance 不能视为“零速度、零不确定度”；
- 如只有单天线 RTK，不能把其静止时航向当作可靠 heading。

### 5.2 障碍物数据流

```text
MID-360 raw CustomMsg
    |-----------------------> LIO (原始逐点时间)
    |
    +--> obstacle preprocessing
          -> self filter
          -> ground/height/range filter
          -> PointCloud2
          -> Nav2 ObstacleLayer/VoxelLayer
```

Nav2 ObstacleLayer/VoxelLayer 支持 PointCloud2，但仅配置 topic/data_type 不代表完成四足三维避障。需要验证字段 x/y/z、时间戳、TF、传感器来源质量、障碍高度、清障射线和地面过滤。MVP只覆盖设定高度范围内的基本障碍，不承诺负障碍、悬崖和复杂地形安全识别。

## 6. 地图设计

MVP采用 Nav2 2D occupancy grid + YAML 元数据：
- map frame；
- resolution；
- origin；
- occupancy thresholds；
- map version/site id。

暂不建立完整三维地形数据库。后续可新增：
- 3D point cloud/voxel map；
- elevation map；
- traversability map；
- semantic/topological map。

二维 costmap 不能表达完整坡度、台阶落差和足端支撑可行性。地形复杂导航必须另行设计 Terrain Planner/Footstep Planner。

## 7. 部署拓扑

### 单机模式

- 机载主机运行 ROS 2、传感器、定位、Nav2、诊断和命令安全链；
- 操作笔记本/平板运行 RViz2 或轻量操作端；
- 机载系统在网络断开时仍具备安全停止能力；
- 远程端不直接绕过命令仲裁连接厂商运动接口。

### 开发/仿真模式

- `nav2_mock_bringup` 启动合成 odom/scan 和 Nav2；
- 合成 TF 与真实 TF 分离；
- mock 节点命名空间与 frame 必须有明确 mock 前缀；
- 真实硬件 launch 不允许自动启动任何 mock publisher。

## 8. 配置管理

每个硬件配置用独立文件集：
- `robot.yaml`：机器人类型、速度/加速度限制、footprint、运动模式；
- `sensors.yaml`：话题、QoS、frame、时间同步；
- `localization.yaml`：估计器、协方差、TF authority；
- `nav2.yaml`：planner/controller/costmap/BT 参数；
- `safety.yaml`：超时、lease、限速、motion gate；
- `site/<site_id>/map.yaml`：地图和场地信息。

所有配置必须校验。未设置的关键 frame、速度限制或 safety timeout 不得静默使用通用默认值。

## 9. 技术栈建议

- Ubuntu 24.04 + ROS 2 Jazzy（以现有代码方向为基线，目标设备兼容性仍需验证）；
- C++17/20：高频、性能敏感、定位、传感器和核心状态模块；
- Python 3：launch、诊断、工具、测试和原型；
- Nav2：规划、控制和 BT；
- BehaviorTree.CPP：如需自定义任务行为；
- PCL / Eigen / tf2：点云、几何和坐标；
- rosbag2：数据记录和回放；
- RViz2：开发和部署调试；
- Web UI（React/TypeScript，可选）：操作员界面。

## 10. 仿真和验证环境

MVP首先复用旧仓库 Mock Nav2 launch。下一阶段建议接入 Gazebo Harmonic 或 Isaac Sim，但仿真物理模型、传感器模型和运动控制接口需要单独验证。

测试层级：
1. 单元测试（无 ROS graph）；
2. ROS 集成测试；
3. 仿真/Mock闭环；
4. 实际传感器 bag 回放；
5. 台架/本体只读数据；
6. 封闭场地运动测试；
7. 客户现场试运行。

每一层只关闭自己能证明的验收项。
