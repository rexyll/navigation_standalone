# `robdog_nav2/nav` 分支代码复用审计

- 审计对象：[rexyll/robdog_nav2/tree/nav](https://github.com/rexyll/robdog_nav2/tree/nav)
- 固定快照：`17e9daa399afbd11eb74288f5cfa777d8c7c7944`
- 最后提交时间：2026-12-22
- 目标仓库：`rexyll/navigation_standalone`
- 审计类型：GitHub 目录、README、ROS package、launch、参数、专项设计文档和源文件静态审计；未在新仓库执行代码迁移/构建，也未接入机器狗实机。
- 结论：**选择性复用价值高；整仓库复制价值低；核心实机闭环仍有关键缺口。**

## 1. 结论摘要

`robdog_nav2/nav` 已经积累了大量有价值的项目代码：
- Nav2 Mock bringup、仿真底盘和地图配置；
- Nav2 启动封装、Action Gateway；
- Command Coordinator、命令租约/权限、速度仲裁和足迹健康门控；
- Velocity Smoother / Collision Monitor 集成与故障注入测试；
- Navigation Input Contract Monitor；
- Lite3 状态数据契约、只读健康监控和 Mock publisher；
- Localization reset coordinator 和接口；
- GNSS transport、质量、时间、接口包；
- Livox MID-360、Point-LIO、时间同步、Costmap、地形分析专题审计；
- Point-LIO Jazzy x86_64 与通用 ARM64 Ubuntu 24.04 构建 workflow。

但其关键生产闭环未完成：
1. Lite3 bridge README 明确标识 read-only scaffold，不连接真实厂商 SDK，不发布实际运动命令；
2. Localization ROS package 是 reset-control shell，没有 estimator backend，不发布真实 Odometry/TF；
3. Bringup README 明确 Mock launch 不启动 production SLAM、perception、gait controller、vendor SDK 或 robot command publisher；
4. Nav2 Mock 使用合成 Odometry/TF/LaserScan，不是 MID-360 或真实里程计；
5. 真实 Lite3 速度命令、安全状态机、E-stop、watchdog 和命令反馈尚未形成经厂商确认的执行链；
6. Point-LIO build/CI 通过不等于 Orin + MID-360 + Lite3 实时运动定位验收。

因此建议把旧仓库作为技术来源和验证样板，逐包迁移，不把整个仓库的目录、实验资料和大型审计归档直接复制进新项目。

## 2. 代码模块清单与复用建议

| 旧仓库路径/模块 | 当前已具备内容 | 复用判定 | 在新仓库中的用途 |
|---|---|---|---|
| `src/robodog_bringup/launch/nav2_mock_bringup.launch.py` | 独立的 Nav2 Mock 启动入口 | **直接复用（仅仿真）** | 第一条可运行链路和回归测试 |
| `src/robodog_bringup/scripts/mock_navigation_simulator.py` | 合成 2D scan、odom、TF、障碍场景 | **直接复用（仅仿真）** | 仿真/Mock测试；绝不能作为实机状态源 |
| `src/robodog_bringup/launch/navigation_launch_robodog.py` | Nav2 planner/controller/BT/smoother/collision/docking 生命周期与 remap 启动封装 | **复用后审查** | 可作为 launch 模式参考；尽量优先 include 上游 nav2_bringup，避免维护 fork |
| `config/nav2/nav2_mock_params.yaml` | Nav2 参数示例、MPPI、Costmap、Collision Monitor | **不能直接用于实机** | 参数结构参考；需按真实底盘、3D LiDAR、footprint 和速度能力重做 |
| `cmd_vel_arbiter.py` + `cmd_vel_arbiter_core.py` | 命令仲裁、输入超时、授权/租约及消息检查 | **强复用候选** | 自主/遥控/维护命令仲裁 |
| `cmd_vel_authority_core.py` / `cmd_vel_lease_core.py` / `cmd_vel_protocol_authority_core.py` | 控制权和协议租约逻辑 | **强复用候选** | Command Coordinator 的纯逻辑核心 |
| `command_coordinator.py` / `command_coordinator_core.py` | 命令会话与协调 | **强复用候选** | 自主、遥控和维护控制优先级/所有权 |
| `action_gateway.py` / `action_gateway_core.py` | NavigateToPose、NavigateThroughPoses、Dock/Undock public action gateway | **强复用候选** | 统一外部导航动作入口；先迁移纯逻辑和测试 |
| `navigation_input_monitor.py` / `navigation_input_contract_core.py` | Odometry、LaserScan、TF 新鲜度/字段/有效性监控 | **强复用候选** | 定位和传感器输入安全诊断；扩展 PointCloud2/Livox Contract |
| `footprint_*` cores/validators | Footprint 消息校验、新鲜度和运动 Gate | **复用后审查** | 机器人轮廓/Costmap 足迹状态检查；确认四足移动中的语义适用性 |
| `docking_action_proxy.py` / docking cores | Dock/Undock 任务代理及协调 | **暂缓** | MVP不做自动回充，后续复用 |
| `robodog_lite3_bridge/telemetry_contract.py` | version/session/sequence/frame/unit/finite-value等遥测契约检查 | **直接复用纯逻辑部分** | 本体网关输入校验 |
| `robodog_lite3_bridge/topic_contract_monitor.py` | Mock状态消息新鲜度诊断 | **复用模式/部分代码** | 真实状态输入 freshness monitor |
| `robodog_lite3_bridge/mock_state_publisher.py` | 合成 Odometry/IMU/JointState | **仅仿真复用** | 不可连接真实定位或运动控制 |
| `robodog_localization_core/reset_coordinator.cpp` | ROS独立 C++ reset coordinator | **部分复用** | LIO/EKF重置事务和epoch状态语义参考 |
| `robodog_localization_ros` | Lifecycle reset shell、诊断和 fail-closed reset service | **复用接口/生命周期模式** | 不能视为定位算法 |
| `robodog_description` | one-link `base_link` fixture | **仅测试复用** | 必须根据实物重建真实 URDF/Xacro |
| `robodog_tf_fixture` | identity map/odom TF测试fixture | **仅测试复用** | 不得和真实定位节点同时发布 |
| `robodog_gnss_*` | GNSS接口、USB ingress、质量/时间处理 | **P1复用候选** | 未来户外 RTK；MVP可先不集成 |
| `scripts/build_point_lio_jazzy.sh`、Point-LIO workflows | 固定版本准备、Jazzy编译和检查 | **复用脚本设计与CI思路** | 按新仓库目录改造，先做安全的只读 preflight |
| `docs/implementation/*`、`doc/Navigation/*` | 传感器、TF、Nav2、Point-LIO、地形与供应商专项审计 | **知识复用** | 将已验证结论转成新仓库 ICD/ADR/测试项 |
| `kernel-source-audit/` | 大规模外部内核源码审计材料 | **不迁移** | 与 MVP 导航执行链无关，避免放大仓库 |

## 3. 最有价值的可复用部分

### 3.1 命令权限和安全控制

优先迁移以下文件组及其测试，保持纯逻辑核心与 ROS 节点分离：
- `cmd_vel_arbiter_core.py`
- `cmd_vel_authority_core.py`
- `cmd_vel_lease_core.py`
- `cmd_vel_protocol_authority_core.py`
- `command_coordinator_core.py`
- `coordinator_protocol_core.py`
- `action_gateway_core.py`
- `navigation_input_contract_core.py`
- 相关 `tests/`

迁移要求：
1. 先迁移无 ROS 依赖的 core 和单元测试；
2. 核对每个输入、输出、timeout、lease、错误码和重入行为；
3. 再迁移 ROS wrapper；
4. 通过集成测试重建 command topic/remap 图；
5. 最后接入模拟厂商 Adapter；
6. 确认真实 E-stop/SDK mode/watchdog 前，真实运动 sink 必须 disabled。

### 3.2 Nav2 启动和 Mock 测试

`nav2_mock_bringup.launch.py` 可以作为第一周/第一轮的主要测试入口。其文档明确说明它使用合成底盘、Mock Odometry/TF/Scan，且默认不代表机器人能运动。

建议复制或移植：
- Mock launch；
- mock simulator；
- mock map；
- Nav2参数的测试子集；
- cmd chain integration tests；
- Action Gateway tests。

但请将目录/节点显式标记为 `mock`，避免日后误用为实机 bringup。

### 3.3 传感器输入健康监控

现有 `navigation_input_monitor.py` 审查内容包括：
- Odometry stamp、frame、有限数值和 covariance；
- LaserScan ranges/intensities 合法性；
- map/odom/base TF 可查询性和时间有效性；
- 输入状态 NOT_RECEIVED/FRESH/STALE/INVALID。

新项目应在此基础上增加：
- PointCloud2 字段 x/y/z、数据长度和 NaN/Inf检查；
- Livox CustomMsg per-point offset_time 语义监控；
- LiDAR/IMU 时间差与时间域；
- sensor frame 外参可用性；
- 点云处理延迟和 observation age；
- 本体状态/电量/急停/命令反馈 freshness。

监控节点只发布诊断，不得在没有正式安全仲裁设计的情况下自行绕过 Motion Gate。

## 4. 不能直接复用或必须重做的模块

### 4.1 Nav2 mock 参数不能进入实机

现有 `nav2_mock_params.yaml` 使用：
- `/scan` + `LaserScan`；
- 二维 Costmap；
- `robot_radius` 和 `base_link/base_footprint`；
- 通用 MPPI/NavFn/行为树示例；
- Mock map 和 scan；
- 模拟器输出 odom/TF。

新项目需要基于实物确认：
- 机器狗的 footprint 或 polygon；
- 四足侧移/原地旋转能力；
- 速度/加速度/制动能力；
- 3D LiDAR 点云处理；
- obstacle height/range；
- 真实 TF 时间戳；
- 传感器 QoS 和更新率；
- 失效时安全行为。

### 4.2 真实里程计尚未闭合

现有 `robodog_localization_ros` README 明确声明没有 estimator backend；没有 Odometry、Pose、Twist、TF 或 Nav2 输入。

Lite3 公开 SDK 审计指出可读到 IMU、关节和接触状态，但公开 RobotStatus 字段不能证明提供完整 base xyz position 和 linear velocity。不得把 base RPY、关节角或 IMU 积分伪造成高置信度 `nav_msgs/Odometry`。

可行路径：
- 向厂商索取目标 SKU/固件的官方 legged odometry 和质量字段；
- 若无可靠本体 odometry，则评估 LIO/VIO；
- 所有候选均需真实四足运动 bag、独立真值、足端滑移/机身冲击测试；
- 只有通过定位质量 Gate 后才发布导航可消费的 odometry/TF。

### 4.3 Point-LIO 是候选，不是已经验收的生产定位

旧仓库 Point-LIO POC 文档给出的证据：
- 固定源码可在 Ubuntu 24.04 / ROS 2 Jazzy x86_64 构建；
- 通用原生 ARM64 Ubuntu 24.04 / Jazzy CI 构建成功；
- 有 MID-360 输入配置和构建脚本；
- 但尚未完成真实 MID-360、Jetson AGX Orin、Lite3 四足走动、PTP时间同步和实机轨迹精度验收；
- 专项审计发现部分固定 Point-LIO ROS2输出路径未填充 Odometry twist/covariance，不能把零值当作真实物理量或真实协方差；
- 不能把通用 ARM64 CI 构建等同 Jetson JetPack 设备实测。

此外必须区分不同上游候选：
- 新版 `point_lio_jazzy_poc_baseline.md` 使用固定 Point-LIO 来源（BSD-3-Clause）和 Intel ROS2移植/补丁来源（Apache-2.0）；
- 另一份 CTU Point-LIO fork / FAST-LIO2 审计记录了不同固定来源及 GPL-2.0 与包元数据不一致风险；
- 这些不是同一个代码来源，不能混为一谈。

### 4.4 Lite3 adapter 尚未连接真实 SDK

旧 `robodog_lite3_bridge` 只是 read-only mock scaffold：
- 不连接 Lite3 vendor SDK/DRDDS；
- 不发布真实本体 odometry；
- 不发布实际 `cmd_vel` 或关节命令；
- mock topic 使用隔离命名空间和 frame；
- 其 telemetry contract 可复用，但 wire protocol/SDK command path 未实现。

真实 adapter 必须重新开发并通过目标固件、SDK模式、消息单位、时间戳、轴向、E-stop和watchdog验证。

## 5. 仓库迁移策略

**建议：选择性迁移 ROS package，而不是整仓库合并或直接 submodule 引入全部内容。**

理由：
- 旧仓库包含大量资料、日志、数据集和大型 `kernel-source-audit`，不属于 MVP runtime；
- 新项目要形成简洁的 runtime workspace；
- 不同组件具有不同完成度与许可证来源；
- 直接 submodule 会引入旧仓库大量非运行资料并使新项目依赖活动分支。

迁移流程：
1. 对照旧仓库固定 commit 建立源文件清单；
2. 仅迁移必要源码和测试；
3. 每个迁移模块在新仓库 README 注明 upstream path、commit、原作者/版权、许可证、修改记录；
4. 保留适用 LICENSE/NOTICE 文件；
5. 迁移后在新仓库 CI 独立构建与测试；
6. 不删除/修改旧仓库源文件；
7. 功能性改动在新仓库完成，除非用户另行要求回写旧仓库。

## 6. 许可证和供应链注意事项

本次检查在 `robdog_nav2` 根目录未找到 `LICENSE` 或 `COPYING` 文件。若用户对该仓库全部自有代码拥有完整版权，可以按权属安排内部复用/后续授权；但不能把“公开可访问”视为第三方对整仓库取得了通用再分发许可。若存在贡献者或复制来的第三方代码，必须逐项核验来源和许可证。

还应注意：
- `navigation_launch_robodog.py` 带有 Intel/Apache-2.0 版权许可头，迁移时必须保留；
- ROS 2/Nav2、Livox SDK/Driver、Point-LIO、厂商 Lite3 SDK各有独立许可证和再分发边界；
- 不将厂商二进制、固件、模型、数据集或 SDK 整仓复制到公开仓库，除非已获授权；
- 新仓库建立第三方组件清单/SBOM，记录版本、commit、许可证、修改和分发义务。

## 7. 迁移优先级

| 顺序 | 模块 | 迁移方式 | 前置条件 |
|---|---|---|---|
| 1 | Mock Nav2 bringup + simulator +测试地图 | 直接移植并改命名空间 | 明确仅仿真 |
| 2 | Action Gateway core + tests | 直接移植 | 接口和许可证核对 |
| 3 | Command Coordinator/Arbiter cores + tests | 直接移植 | 明确控制权和lease语义 |
| 4 | Input Contract Monitor + tests | 移植并扩展 PointCloud2 | ROS接口冻结 |
| 5 | Velocity Smoother/Collision Monitor launch接线 | 参考旧 launch 重建 | 先完成 topic graph 审计 |
| 6 | Lite3 telemetry contract / read-only state | 移植纯逻辑和监控 | vendor SDK字段复核 |
| 7 | 真实 Robot Motion Adapter | 新开发 | 厂商命令和安全 Gate 书面确认 |
| 8 | LIO / local odometry | 选择候选并验证 | 数据集、真值、许可证、目标平台 |
| 9 | RTK/GNSS | P1 | 户外场景决定后启动 |
| 10 | Stereo/depth/semantic | P1/P2 | 先证明 LiDAR MVP不足 |

## 8. 初始静态审计的证据边界

本节记录原始审计完成时的状态；截至 2026-12-23，选择性迁移已在第 9 节和第 10 节补充记录。

- 初始审计阶段尚未将源代码复制进新仓库；
- 尚未在新仓库取得可复现的 colcon build/test 通过证据；
- 没有进行两仓库代码差异级逐函数安全审查；
- 没有执行真实 Lite3 SDK、MID-360、RTK或双目驱动；
- 没有完成 Point-LIO 真实设备运行；
- 没有提供任何真实机器狗导航成功率或安全认证结论。

后续每个模块迁移 PR 必须记录自己的构建和测试证据。


## 9. 已执行的选择性迁移（2026-12-23）

本节更新了前述审计的“尚未复制代码”状态。当前新仓库已经实际迁移 Mock 软件导航骨架和 ROS-independent 命令安全核心，但还没有迁移真实机器人驱动、定位后端或运动控制器。

### 9.1 Mock Nav2 软件包

新仓库新增：
- `navigation_standalone_description`：只有 Mock URDF 与 robot_state_publisher launch；
- `navigation_standalone_bringup`：Mock 底盘、地图、Nav2参数、启动文件、RViz配置和几何测试；
- `ros2-jazzy-ci.yml`：Ubuntu 24.04 / ROS 2 Jazzy clean workspace build/test。

Mock运动模型是差速底盘。Nav2输出最终只到 `/mock/cmd_vel`，由 Mock Simulator 消费。该代码只为软件集成回归服务，不是 Lite3 适配，也不是四足运动学模型。

### 9.2 命令安全核心包

新仓库新增 `navigation_standalone_safety_core`，迁移：
- Action Gateway 操作槽和 goal UUID 绑定；
- Command Coordinator 操作状态协调；
- Coordinator protocol version/epoch/sequence/replay protection；
- Dock/Undock feedback state helper；
- NAV/DOCKING command arbitration；
- command freshness 和 heartbeat lease；
- protocol authority 与 velocity authority 联动；
- 六组对应 pytest regression suites。

逐文件源路径、源 blob SHA 和测试来源请见 [命令安全核心迁移记录](09_命令安全核心迁移记录.md)。

### 9.3 当前未迁移

- ROS Action Gateway/Command Coordinator/Arbiter wrappers；
- 真实 Lite3 SDK；
- 真实 MID-360 driver、LIO和localization backend；
- PointCloud2/Livox CustomMsg 诊断扩展；
- 厂商运动命令 Adapter；
- 硬件急停和物理 watchdog；
- 全地形/足端规划。

### 9.4 验收状态

- Mock bringup、命令安全核心和输入健康诊断包源码已经提交；
- GitHub Actions 正在进行/待最终复验，不能在 workflow success 前声明 build/test pass；
- 本轮没有本地实体机器狗、真实传感器或机器人运动测试；
- Gate 1 仍处于进行中，Mock launch 的运行级验证也须单独关闭。
