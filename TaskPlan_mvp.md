# Navigation Standalone — MVP 开发实施计划

- 项目：单台机器狗自主导航 MVP
- 仓库：rexyll/navigation_standalone
- 默认分支：main
- 文档版本：1.17
- 更新时间：2026-12-24
- 上位完整产品计划：[TaskPlan.md](TaskPlan.md)
- 执行原则：**当前阶段只推进本文件；MVP通过后，再按 TaskPlan.md 的章节和 Gate 推进完整产品。**

---

## Guide（MVP阶段允许执行的工作）

1. **唯一工作入口：** 当前只执行本文件中已开放的 Gate 和任务；具体实施顺序以第 11 节“当前执行队列”为准。完整产品的其他章节只保留规划，不得并行展开。
2. **允许修改的内容：** 可以在 MVP 范围内新增、修改或删除必要的 ROS 2 package、C++/Python 源码、launch、配置、测试、CI、脚本和技术文档；删除或重构既有功能时必须保留行为和来源证据。
3. **M0/M1允许行为：** 允许使用软件 Mock、合成地图/传感器数据、模拟器和 Mock command sink；允许修复构建、安装、launch、生命周期、Nav2 Action、diagnostics、命令安全核心及相应测试。
4. **允许的代码复用：** 只迁移已审计的必要模块，并保留源 commit、路径、blob SHA 和许可证/权属信息；没有明确复用价值的旧仓库代码不引入。
5. **允许的测试：** 必须按单元测试、ROS 集成、Mock runtime、bag 回放、只读硬件、台架和实机测试分级；优先通过自动化手段复现问题，并把失败日志和修复原因写入任务记录。
6. **允许的硬件准备：** 可以核验机器人/传感器 SKU、固件、SDK 文档、网络和供电，采集只读状态及原始传感器数据；在对应 Gate 未通过前只能保持观察/采集，不得控制运动。
7. **允许的真实运动活动：** 只有 M0、M1、M2、M3 的适用退出条件和厂商安全条件全部有证据、获得明确授权并有现场监护后，才可以执行 M3/M4 计划中的受控测试。
8. **允许的计划维护：** 每次实际代码或文档变更后，更新任务状态、CI 运行号、提交 SHA、测试结果、剩余风险和下一项任务；状态只能依据可验证证据改变。
9. **允许的提交方式：** 默认只在 main 分支提交；优先把相关文档、实现和测试按一个逻辑变更原子提交。每次推送后检查对应 CI，不把排队中或失败的任务标记为通过。
10. **允许的范围调整：** 如果实现发现 HLD/SRS 存在缺口，可以提出并记录修订建议；改变 MVP 目标硬件、场地边界、真实运动策略或优先级，必须先取得用户明确指示并记录决策。

## Limit（MVP阶段严格禁止的行为）

1. **禁止跳过 Gate：** 不得因为软件包已构建、Mock 能运行或用户希望尽快演示，就提前进入真实传感器定位或真实运动阶段。
2. **M0/M1禁止真实运动：** 当前阶段只允许软件 Mock 运动；禁止加载厂商运动 SDK、启动真实运动 Adapter、开放 real motion sink 或向真实本体发送运动命令。
3. **禁止 Mock 冒充实机：** 禁止把差速 Mock 模型、合成 Odometry、合成 TF、LaserScan、地图或命令响应当作真实机器狗能力、实测定位或安全证据。
4. **禁止绕过命令安全链：** 禁止将 Nav2 cmd_vel、遥操作输入或脚本输出直接 remap/桥接到厂商控制 topic；禁止绕过 Action Gateway、Coordinator、Arbiter、限幅、Collision Monitor、Motion Safety Gate 或 Adapter。
5. **禁止触碰硬件安全保护：** 禁止屏蔽急停、watchdog、驱动器安全状态和厂商保护机制；MVP的软件停止逻辑不能替代实体急停。
6. **禁止伪造定位输入：** 禁止使用猜测的本体字段构造 Odometry；禁止把未知 covariance 填为零；禁止在未确认时间戳、时钟域、frame、单位和外参前宣称定位输入可信。
7. **禁止多重 TF 权威：** 禁止 Mock/真实定位同时发布 map→odom 或 odom→base_link；禁止真实硬件 bringup 加载 Mock Simulator/Mock TF。
8. **禁止把 2D 导航扩展解释为全地形：** MVP 不实现或宣称楼梯、台阶越障、跳跃、攀爬、悬崖/负障碍识别或足端落点规划。
9. **禁止扩大 MVP 交付范围：** 未经用户明确要求，不得开始 Web Fleet、云端平台、多机调度、自动回充、GNSS/RTK 多模式、双目 VIO、工业巡检 AI 或人形机器人功能。
10. **禁止猜测硬件参数：** 不得自行设定生产限速、加速度、footprint、传感器外参、时间偏差、定位质量门限和停止距离；必须有厂商资料、测量或经批准的测试依据。
11. **禁止无许可证迁移：** 不得将未确认权属或许可证的旧仓库、厂商或第三方代码/数据作为可分发功能提交；不得删除来源声明。
12. **禁止不受控的仓库操作：** 不得未经用户指示创建分支、强制推送、重写 main 历史、删除任务记录或提交凭据/密钥/超大 rosbag 和固件。
13. **禁止虚报测试状态：** 构建和单元测试通过不等于 runtime 通过；Mock runtime 通过不等于真实硬件通过；无相应等级证据不得将任务或 Gate 标记为已完成。
14. **禁止无人监护实机测试：** 不得在没有明确测试区域、物理急停、底层 watchdog、操作者和现场监护的情况下启动真实机器人运动。
## 1. MVP目标、边界与交付定义

### 1.1 MVP目标

在一台指定型号的真实四足机器人上，使用一套确认过的传感器/计算平台配置，在受控、近似平坦的场地内实现可重复的单机自主导航：

1. 启动真实传感器和可信局部定位；
2. 加载已保存地图并建立唯一、可信的 TF 链；
3. 接收 NavigateToPose 目标，完成全局规划、局部控制和基础障碍绕行；
4. 支持导航取消、超时、故障停止和人工接管；
5. 所有运动命令经过仲裁、限幅/平滑、碰撞监控、Motion Safety Gate 和厂商 Adapter；
6. 急停、底层 watchdog 和厂商安全停止独立于 ROS 导航进程；
7. 提供工程师可用的 RViz2、CLI、日志、rosbag 和输入/本体诊断。

### 1.2 MVP范围

- 单台机器人、一个型号/SKU、一套传感器和机载计算组合；
- 受控平地、边界清晰的室内或封闭场地；
- 一张已保存的 2D 导航地图；
- 可信的局部 Odometry 和地图定位；
- 至少一种真实障碍观测输入；
- Nav2 Map Server、Planner、Controller、BT Navigator、Costmap、恢复行为；
- NavigateToPose、反馈、取消、超时和基础重规划；
- 命令仲裁、租约、限速、Collision Monitor 和独立安全门；
- 真实本体状态只读采集，以及通过厂商和安全 Gate 后的运动 Adapter；
- 输入健康监控、日志、rosbag、RViz2 项目配置；
- CI、安装/启动说明、标定和现场验收记录。

### 1.3 MVP明确不做

- 楼梯、攀爬、跳跃、负障碍、悬崖、泥地、碎石、雪地和全地形运动；
- 足端落点规划、步态生成、关节伺服和动态平衡算法；
- 室内外无缝定位切换、复杂 GNSS/RTK 导航；
- 双目 VIO、语义视觉、多传感器大规模融合；
- 云端 Fleet、多机器人调度、自动回充、远程 OTA；
- 工业巡检 AI、BIM/CAD 数字孪生、企业 SaaS；
- 人形机器人双足导航与控制；
- 尚未经过厂商和安全 Gate 的任何真实运动输出。

### 1.4 目标硬件决策

旧仓库曾记录的预选配置包括 DEEP Robotics Lite3 Venture、Livox MID-360、Jetson AGX Orin 和可选 GNSS/RTK/双目设备。这些信息只作为候选，不视为已采购、已安装或已验证。

必须先通过现场设备铭牌、SKU、固件、SDK 文档、接口示例、实际安装、供电/网络和标定记录冻结最终配置。若本体无法提供可信 position/velocity/covariance，不得把缺失字段拼成伪 Odometry；需要评估独立 LIO/其他估计器。

---

## 2. 优先级与任务状态定义

### 2.1 优先级

- **P0：MVP阻断项**。缺少此项不能进入对应 Gate，或不能安全交付。
- **P1：MVP可选增强**。在 P0 不受影响且硬件/场景需要时再做；不得拖延最小闭环。
- **P2：不纳入 MVP**。留给 TaskPlan.md 后续阶段。

### 2.2 状态

- **已完成**：代码/文档已提交，且满足该任务自身的完成证据。
- **进行中**：已有实现，但还有验收、集成或修复工作。
- **待开始**：尚无足够实现。
- **外部阻塞**：依赖采购、厂商资料、现场标定或安全批准。
- **未验证**：实现存在，但没有相应层级的运行证据。

---

## 3. Gate 总览

| Gate | 阶段 | 状态 | 主要目标 | 退出条件 |
|---|---|---|---|---|
| M0 | 需求、来源、硬件与工程基线 | 部分完成 | 冻结需求边界、代码来源和目标硬件 | 许可证/权属清单、硬件基线、运行平台和安全责任可追溯 |
| M1 | Mock Nav2 软件闭环 | **已完成（Mock 软件范围）** | Mock bringup、诊断、命令核心和 headless runtime 测试 | M1-013 目标 VM 完整验证通过，M1-014 Gate 评审通过；仅证明软件 Mock 闭环，不代表真实硬件/运动验证 |
| M2 | 真实传感器与可信定位 | 待开始 | 接入 LiDAR/IMU、外参/时间和定位 | 真实 bag、TF、Odometry 质量和独立真值评估通过 |
| M3 | 本体只读与安全运动 Adapter | 待开始 | 本体状态、命令握手、E-stop、watchdog | 台架安全 Gate 通过，未授权/过期命令不能驱动本体 |
| M4 | 单机封闭场地导航 | 待开始 | 真实定位、避障、命令与安全闭环 | 重复场地测试和故障注入达到冻结指标 |
| M5 | MVP交付和运行手册 | 待开始 | 安装、配置、操作、日志和故障排查 | 另一名工程师可以按文档部署、运行、诊断和复现问题 |

任何 Gate 不通过，不允许跳过失败项进入依赖它的真实硬件/运动阶段。

---

## 4. M0 — 需求、来源、硬件与工程基线

### 任务清单

| ID | 任务 | 优先级 | 状态 | 交付/验收 |
|---|---|---|---|---|
| M0-001 | 建立 PRD、SRS、HLD 和完整产品 TaskPlan | P0 | 已完成 | 文档互相引用，范围一致 |
| M0-002 | 对 robdog_nav2/nav 固定 commit 做代码复用审计 | P0 | 已完成 | 固定 commit、文件来源和复用结论留档 |
| M0-003 | 建立迁移代码来源、blob SHA 和测试映射 | P0 | 已完成 | 已迁移安全核心和诊断模块可追溯 |
| M0-004 | 第三方依赖、许可证、NOTICE 和权属清单 | P0 | **进行中** | 已建立许可证/来源审计、四包直接依赖清单；目标 VM 基础快照已采集（3,633 行 dpkg、376 项 Python 包、429 行 ROS package list、4 个 workspace packages、2 个 rosdep keys）；四包均可由当前 overlay 的 `ros2 pkg prefix` 发现，当前 commit `3b61fcb5e29bb1db4d1370a724405498ae64a4a4` 下 rosdep check 退出码 0、simulate install 退出码 0（无待安装项），rosdep keys 仍为 2 项；对应 36 个 rosdep APT 映射包在目标 VM 的 dpkg 状态均为 `installed`（36/36），状态清单 SHA256 `91ca19097b9c2f0ed56420eac333a2d6f11ba43b0d736730452c01db4dc36c09`，采集时间 `2026-12-24T13:10:42Z`。`python3` → `python3-dev` 的 rosdep 映射仍待规则来源核实。摘要与证据边界见 `docs/compliance/M0_DEPENDENCY_INVENTORY.md`、`docs/compliance/M0_VM_DEPENDENCY_SNAPSHOT_2026-12-24.md`；仍需依赖版本归因/传递闭包、完整逐文件来源清单、SBOM/NOTICE、权利人确认和发布策略闭环 |
| M0-005 | 冻结首发机器人型号/SKU、固件和 SDK 版本 | P0 | 外部阻塞 | 设备和厂商资料可核验 |
| M0-006 | 冻结 LiDAR/IMU、机载主机、供电、网络和 ROS 版本 | P0 | 外部阻塞 | 硬件配置表、兼容矩阵和 BOM |
| M0-007 | 定义运行场景、边界、速度限制来源和危险场景 | P0 | **进行中** | 已建立 `docs/safety/M0_SCENARIO_AND_HAZARD_BASELINE.md`，覆盖受控平地导航、建图、静态/动态障碍、输入失效、控制权切换及 10 项危险事件；现场边界、设备参数、速度/停止阈值和安全责任仍待用户/现场负责人及厂商证据确认 |
| M0-008 | 建立 ROS 2 Jazzy CI 和构建依赖基线 | P0 | 已完成 | CI 中依赖安装、构建和单元测试通过 |
| M0-009 | 建立参数、地图、标定、rosbag 和日志的数据管理规则 | P1 | 待开始 | Git 不混入未管理的大型数据 |

### Gate M0退出条件

- 目标 SKU、固件、SDK 和传感器不再只是猜测或候选；
- 代码迁移与第三方依赖权属有明确处理结论；
- ROS 2/Ubuntu/计算平台兼容性已经确认；
- 第一阶段场景和速度/安全限制有来源；
- 风险未关闭项被列出，并明确哪些功能必须保持禁用。

---

## 5. M1 — Mock Nav2 软件闭环（当前正在执行）

### 5.1 已提交的实现基线

| 模块 | 已实现内容 | 当前边界 |
|---|---|---|
| ROS 2 workspace/CI | ROS 2 Jazzy、Ubuntu 24.04 容器、rosdep、colcon build/test 工作流 | CI 不等于本地设备或实机验证 |
| Mock description | Mock quadruped URDF/Xacro | 仅可视化 fixture，不是实测本体模型 |
| Mock simulator | 合成 Odometry、LaserScan 和 odom→base_link TF；LaserScan 使用最近一次已发布 TF 的时间戳 | 差速运动学模拟器，不代表四足真实运动 |
| Mock Nav2 bringup | Map Server、Planner、Controller、BT Navigator、Costmap、Velocity Smoother、Collision Monitor、Lifecycle Manager | 只消费/输出 Mock topic，无真实硬件 sink |
| Mock map/RViz | 固定场景地图、Nav2 参数和 RViz 配置 | 仅用于软件测试 |
| Safety Core | Action Gateway、Command Coordinator、Protocol、Arbiter、Authority、Lease 核心和回归测试 | 纯逻辑，无 ROS wrapper、无厂商 SDK |
| Diagnostics | Odometry/LaserScan/TF 输入合同 core、只读 monitor 和测试 | 不发布 TF/cmd_vel，不控制真实运动门；PointCloud2/Livox 扩展待做 |
| Runtime smoke | headless 脚本检查诊断 freshness、Nav2 lifecycle、连续导航、cancel、deadline、BT recovery、节点退出、输入故障注入、PointCloud2合同、Mock Safety Gate、完整 cmd_vel graph、Livox CustomMsg合同、Safety Core ROS wrappers 和 Gateway Action bridge | CI 51378122561：4 packages 构建成功，243 tests 通过（0 errors/failures/skipped）；16项 Livox schema、14项 PointCloud2 单测及 PointCloud2 runtime fault injection 全部通过；5段速度图、3个 Gateway-proxied 目标、cancel/deadline/recovery、M1-007诊断、M1-008 Gate、M1-009 wrappers、M1-010 Action success/cancel/revoke/零速、动态node-exit全部通过 |

### 5.2 当前真实 CI 证据

- 最近一次权限修复提交：76e47e13be5ba5dc43eb09d931a6a5d2f7779cc2。
- CI 运行 51275869417：4 个 package 构建成功，179 项测试全部通过；模拟器与诊断 monitor 均成功启动，证明 shebang/Git executable bit 修复生效。
- 该次 headless runtime smoke 随后失败：Nav2 controller_server 创建 local_costmap 时，参数 `height` 类型不匹配（参数声明类型为 integer，YAML 覆盖值为 double），controller_server 以异常退出。该问题是 Mock Nav2 参数类型错误，不是脚本安装问题。
- 当前修复将 local_costmap 的 `width` 和 `height` 设置为整数米值（4），保留 `resolution: 0.05` 为浮点数；后续由 CI 验证 Nav2 能否继续完成 lifecycle 和 NavigateToPose。
- CI 运行 51276708783（提交 `dd8d4f50da572ac392f08fe35eea0f7ead7a719b`）：4 个 package 构建成功，179 项测试全部通过；Nav2 lifecycle manager 报告 managed nodes active，`/navigate_to_pose` 成功接收目标，但随后 Action 返回 `ABORTED`。
- 该次 runtime 日志显示 `/scan` 在 Costmap 侧持续出现 TF message-filter 丢弃，Collision Monitor 报 TF extrapolation，最终 `controller_server` 报 `Costmap timed out waiting for update`。根因是 Mock LaserScan 使用独立的“当前时间”戳记，而 `odom→base_link` 动态 TF 只发布到上一个仿真更新时刻，扫描戳记可能领先可用 TF。
- 本次修复让 Mock LaserScan 复用最近一次已发布 `odom→base_link` TF 的时间戳；在动态 TF 尚未产生前不发布扫描，并新增两项时间戳合同回归测试。该修复完成后仍须由下一轮 ROS 2 Jazzy CI 验证，不能仅凭单测判定运行时通过。
- CI 运行 51278085099（代码提交 `ef1733aedb37440a7a9c131d40fde21d676ce0c4`）：4 个 package 构建成功；181 项测试全部通过（0 errors、0 failures、0 skipped）；headless Mock Nav2 smoke 报告 `diagnostics fresh and NavigateToPose succeeded`。这证明该 CI 环境下单目标 Mock 导航闭环已成功，但不代表多目标重复性、取消/超时、障碍故障注入、真实传感器或实机运动通过。
- CI 运行 51283576278：9 个关键节点（Map Server、Controller、Smoother、Planner、Behavior、BT Navigator、Waypoint Follower、Velocity Smoother、Collision Monitor）全部返回 `active`；输入诊断报告 `all_navigation_inputs_fresh`，单目标 NavigateToPose 返回 `SUCCEEDED`；181 项测试全部通过。
- CI 运行 51289967687（提交 `836396493996e2a4e41cebaa55d561e10f07e7b5`）：4 个 package 构建成功、181 项测试全部通过；9 个关键 lifecycle 节点全部 `active`，输入诊断 fresh；三个连续 NavigateToPose 目标 `(1.50,1.50)`、`(1.50,-1.50)`、`(-1.50,-1.50)` 全部独立返回 `SUCCEEDED`。这是 CI 中的 Mock 连续导航证据，不代表实机运动。
- CI 运行 51290945523（提交 `b96d980858be9f64ca09fa9225bc479edccdc579`）：4 个 package 构建成功；181 项测试全部通过；运行时三目标导航、9 个 lifecycle 检查通过；取消测试确认产生过底盘运动、取消请求获确认、Action 结果为 `CANCELED`，并在取消后观察到连续 10 个零速度 Odometry 样本。
- CI 运行 51291803624（提交 `6c8e68faf3c46ca9b115d96f344ae4e2b3942bc5`）：4 个 package 构建成功；181 项测试全部通过（0 errors、0 failures、0 skipped）；9 个关键 lifecycle 节点全部 `active`，输入诊断 fresh；三个连续目标均 `SUCCEEDED`；cancel 和 1.5 秒应用层 deadline 两项测试均确认在途运动、取消获确认、Action `CANCELED`，且各自取得 10 个连续零速度 Odometry 样本。该结果只证明应用层 deadline 取消闭环，不代表 Nav2 内置 planner timeout。
- CI 运行 51322773375（提交 `1670e1607bf86a7c709bf8fc3a05fc5c9171e7ae`）：4 个 package 构建成功；181 项测试全部通过（0 errors、0 failures、0 skipped）；9 个 lifecycle 节点 `active`，诊断输入 fresh，三个连续目标全部 `SUCCEEDED`；cancel 和 1.5 秒应用层 deadline 测试分别获得 `CANCELED` 与 10 个连续零速度样本；随后在 Mock 运动期间终止 `controller_server`（PID 6895），NavigateToPose 返回 `ABORTED`，Mock 底盘连续 10 个零速度 Odometry 样本。以上均为 CI Mock 环境证据，不是实机安全证明。
- CI 运行 51324609629（提交 `28b3725ec55aa18f640e89a3be409b2258d04d12`）：4 个 package 构建成功，181 项测试全部通过；常规三目标/cancel/deadline 测试通过，但 runtime smoke 在恢复失败测试处失败。地图外目标虽返回 `ABORTED`，但反馈 `number_of_recoveries=0`，不能证明 BT recovery 分支执行；该次运行不作为 M1-006 recovery 通过证据。
- CI 运行 51325813366（提交 `b23ccd6db99f970e850aa05058daa5277d308b29`）：4 个 package 构建成功；181 项测试全部通过（0 errors、0 failures、0 skipped）；9 个 Nav2 lifecycle 节点 active，诊断 fresh，三个连续目标全部 SUCCEEDED；cancel 和 deadline 测试各自确认 CANCELED 与 10 个连续零速度样本；专用 BT fixture 的主节点失败后执行 `Wait(0.35s)` recovery 分支并失败，NavigateToPose 返回 ABORTED（elapsed 0.505s、feedback_count 42、successful_recoveries 1），Mock 底盘 10 个连续零速度样本；随后 `controller_server` 退出测试也返回 ABORTED 并观察到 10 个连续零速度样本。M1-006 的 deadline、节点退出和确定性 recovery 失败子项现均有 CI Mock 证据。
- CI 运行 51328658676（提交 `bdcda6099cf81076727cd983bee21435f999816a`）：4 个 package 构建成功；181 项测试全部通过（0 errors、0 failures、0 skipped）；9 个 lifecycle 节点 active，三个连续目标成功，cancel/deadline/确定性 BT recovery 失败/controller_server 退出测试全部通过；新增独立 ROS 诊断故障注入覆盖缺失 TF、TF 过期、Odometry/Scan header stamp 过期、数据接收超时、错误 frame、Odometry NaN/Inf、LaserScan NaN/-Inf，并验证恢复后诊断回到 FRESH。所有注入仅使用合成输入和隔离 topic/TF namespace，不接入运动命令链。M1-007 已有 ROS runtime CI 证据。
- CI 运行 51345519254（提交 `4cbd9cfcf01047c4847bd9d7f4b3924af32a234b`）：4 个 package 构建成功，209 项测试通过（0 errors、0 failures、0 skipped），但 headless runtime 首个导航目标在约 100 秒后因 controller `Failed to make progress` 失败；Nav2 lifecycle active、输入诊断 summary 为 FRESH，Mock 初始位姿未移动。该次 CI 不能作为 M1-008 或命令链通过证据。当前已增加 Gate 命令路径探针：核对中间 topic 的 publisher/subscriber、`/mock/cmd_vel` 唯一发布者、通过 Gate 输入端短时注入 Mock command 并检查 Odometry 位移，再复测导航。
- CI 运行 51350285726（提交 `81d089d6c303991e7c1281035757b8db5e48051c`）：4 个 package 构建成功；211 项测试全部通过（0 errors、0 failures、0 skipped）。命令路径探针等待 ROS 2 graph 连续 3 次稳定后确认 `/cmd_vel_nav`、`/mock/cmd_vel_smoothed`、`/mock/cmd_vel_collision`、`/mock/cmd_vel` 全部端点存在，`/mock/cmd_vel` 唯一发布者为 `/mock_motion_safety_gate`；从 Gate 输入端注入短脉冲后 Mock Odometry 前进 0.0432m。三个 NavigateToPose 目标均 SUCCEEDED，cancel/deadline/BT recovery failure/controller_server exit 全部通过；M1-007 输入故障注入通过；Gate runtime 验证 missing Input Health 时零速、健康输入可转发、stale LaserScan 清缓存并持续零速、健康恢复不重用旧命令、diagnostics timeout 持续零速。M1-008 已取得完整 CI Mock runtime 证据。
- CI 运行 51352548568（提交 `fbd57747ddd9ca1bc3eff645a772d1e41ff9e20a`）：4 个 package 构建成功，211 项测试全部通过；Nav2 三目标、cancel/deadline、BT recovery、M1-007 输入故障注入和 M1-008 Gate runtime 均通过。新增 M1-009 三 wrapper 独立集成测试失败在 startup readiness：节点已启动并持续发布 Gateway state、Coordinator protocol，Gate 与命令路径均正常；但测试把 `/diagnostics/command_coordinator`、`/diagnostics/cmd_vel_authority` 这两个 topic 名误当成 `DiagnosticStatus.name`。实际状态名为 `navigation_standalone/command_coordinator` 与 `navigation_standalone/cmd_vel_authority`。现修正状态名断言，并在发送 JSON 请求之前等待 request/NAV command subscriber 与 authorized output publisher 的 ROS graph discovery。
- CI 运行 51353756184（提交 `1ab24e5e3d7cc87abfae0415c9cabfd89625c1d4`）：4 个 package 构建成功，211 项测试全部通过；M1-006~M1-008 的全部 runtime 及三节点启动/readiness 均通过，Gateway reserve 也通过。但在执行 NAV 协议时 Authority 持续拒绝 `epoch_requires_idle_bootstrap`：DDS 发现竞态让其错过 Coordinator 首条 canonical idle，第一帧收到已授权 executing 状态。协议核心的 fail-closed 校验不应放宽；现加入 Coordinator↔Authority bootstrap ACK，Coordinator 在收到当前 epoch 的 ACK 前只发布 canonical idle（sequence 持续递增），收到 ACK 后才发送真正授权快照；Authority 对每帧回 ACK，拒绝时通知 Coordinator 重新 bootstrap。集成测试也等待 Authority diagnostics 显示已完成 bootstrap。
- CI 运行 51355479048（提交 `7b842a845294b80ddec06e34c49539c1b2fb3c27`）：4 个 package 构建成功，211 项测试全部通过；M1-006~M1-008 的导航、cancel/deadline/recovery、输入诊断注入、Gate闭锁/恢复/超时全部通过；新增 bootstrap ACK 已使 Authority readiness 成功，Coordinator 在 ACK 前只发 canonical idle。但 Authority 收到协议后因脚本缺少 `import json` 抛出 NameError 并退出，wrapper 集成测试超时。该错误已定位为单文件缺失导入，不是协议状态机问题；补齐导入后重跑完整 CI。
- CI 运行 51356783273（提交 `bb9110d6b359acc11b0f4eb9f7a793f699d4e7be`）：4 个 package 构建成功，211 项测试全部通过（0 errors、0 failures、0 skipped）；命令链探针确认 ROS graph 稳定、`/mock/cmd_vel` 唯一发布者为 Mock Safety Gate，Gate 脉冲驱动 Mock 位移 0.0408m；三个 NavigateToPose 目标均 SUCCEEDED，cancel/deadline/BT recovery failure/controller_server exit 均通过；M1-007 输入诊断故障注入和 M1-008 Gate fail-closed/健康转发/stale stop/恢复不重用旧命令/diagnostics timeout 均通过。新增 M1-009 wrapper runtime 集成通过：canonical idle bootstrap 与 epoch ACK、未授权 NAV 命令阻断、Gateway reserve/bind/execute 后协议授权和新鲜 NAV Twist 转发、cancel 撤权并回到零速、finish 回 idle。M1-009 取得完整 ROS 2 Jazzy CI Mock 集成证据。
- CI 运行 51347456768（提交 `67d702b7ccbb3a20a887d5815797834c818ed5b6`）：4 个 package 构建成功，209 项测试全部通过；新命令路径探针确认 `/cmd_vel_nav`、`/mock/cmd_vel_smoothed`、`/mock/cmd_vel_collision`、`/mock/cmd_vel` 的 graph endpoints 存在，且 `/mock/cmd_vel` 唯一发布者为 Gate。但 Gate 一直拒绝输入，原因为 `diagnostic_level_not_ok:odometry`。同一时刻 `/diagnostics/navigation_input` 的 Odometry 状态为 `FRESH`、level=OK。定位到根因：ROS `DiagnosticStatus.level` 在 rclpy 中按单字节值（如 `b'\\x00'`）读取，Gate core 与整数 `0` 比较导致合法 OK 误判为非 OK。现增加 byte/int level 归一化和单元测试，待下一轮 CI 验证 Gate 开闸及 Mock 位移。
- CI 运行 51348176998（提交 `2c8438853f1b99cb71db1e00e135bc4500391d4b`）：4 个 package 构建成功；211 项汇总中出现 2 个失败（1 个 byte 单测 fixture 将 `b'\\\\x00'`/ `b'\\\\x02'` 写成了转义文本，1 个 Gate runtime 断言要求 stale 原因优先于 severity）。与此同时，运行时链路正向证据已齐：Gate health FRESH、`/mock/cmd_vel` 唯一发布者为 Gate，受控 Gate 输入脉冲使 Mock Odometry 前进 0.048m；三个 Nav2 目标、cancel、deadline、BT recovery 和 M1-007 stale/invalid 诊断注入均通过。Gate stale LaserScan 故障时已持续零速，但错误优先报告 `diagnostic_level_not_ok:laser_scan`，没有报告更具体的 `input_not_fresh:laser_scan`。本轮已调整为先判断显式 state，再判断 severity，并将 byte fixtures 改为 `bytes([0])`/`bytes([2])`。
- CI 运行 51372921558（提交 `a4b79d7f975baf7072c5e6503178622f41d61aad`）：4 个 package 构建成功，211 tests 全通过（0 errors、0 failures、0 skipped）；默认 Nav2 九节点全部 active，五段 cmd_vel graph 稳定，`/navigation/cmd_vel/authorized` 唯一 publisher 为 `/cmd_vel_authority`，`/mock/cmd_vel` 唯一 publisher 为 `/mock_motion_safety_gate`；3 个 NavigateToPose 目标成功，cancel/deadline/recovery/input fault/Gate/wrapper 全部通过；代理 Action 在默认 stack 同时验证 matching UUID、pre-forward Coordinator authorization、success、Gateway-first cancel、Coordinator revoke、authorized Twist zero 与 Mock Odometry zero；node-exit fixture 从当前位姿 `(1.433, 1.365)` 选远端角点 `(-1.50, -1.50)`，确认 Mock 运动后终止 controller_server，Action ABORTED，10 个连续零速 Odometry 样本；整套 headless Mock Nav2 smoke 通过。
- CI 运行 51378122561（提交 `606bf87d833f82b97d7a0cf1e1ac96cbf70b1c67`）：4 packages 构建成功，243 tests 全通过（0 errors、0 failures、0 skipped）；新增 Livox CustomMsg 固定版本 schema test 16/16 passed，PointCloud2 contract test 14/14 passed，PointCloud2 ROS runtime fault injection 的有效布局、空点云、frame/stamp、row/data、field layout、datatype、field bounds、receive timeout 全部通过；完整 Nav2 九节点、五段 cmd_vel graph、3 个 Gateway-proxied goals、cancel/deadline/recovery/input faults/Gate/wrappers/bridge success-cancel/Gateway-first revoke/动态 controller_server node-exit 全部通过。仅为 Jazzy CI Mock 和源代码固定版本的纯逻辑 schema 证据，不是实际 Livox 设备或本地环境验证。
- CI 运行 51375753544（提交 `1002cadd33b0995611326f61d3f04eb9cd2fd198`）：4 个 package 构建成功，226 tests 全通过（0 errors、0 failures、0 skipped）；M1-011 PointCloud2 结构单测和独立 ROS runtime fault injection 全通过：有效布局 FRESH；空点云、错误 frame、zero stamp、row_step/data 长度错误、缺失 XYZ、非法 datatype、字段越界均正确分类 INVALID；过期 header stamp 与发布静默分别分类 STALE；原有三目标导航、cancel/deadline、BT recovery、M1-007 输入诊断故障注入、M1-008 Gate、M1-009 wrappers、M1-010 Gateway Action success/cancel 和动态 controller_server node-exit 回归全通过。
- CI 运行 51372921558（提交 `a4b79d7f975baf7072c5e6503178622f41d61aad`）：4 个 package 构建成功，211 tests 全通过（0 errors、0 failures、0 skipped）；默认 Nav2 九节点全部 active，五段 cmd_vel graph 稳定，`/navigation/cmd_vel/authorized` 唯一 publisher 为 `/cmd_vel_authority`，`/mock/cmd_vel` 唯一 publisher 为 `/mock_motion_safety_gate`；3 个 NavigateToPose 目标成功，cancel/deadline/recovery/input fault/Gate/wrapper 全部通过；代理 Action 在默认 stack 同时验证 matching UUID、pre-forward Coordinator authorization、success、Gateway-first cancel、Coordinator revoke、authorized Twist zero 与 Mock Odometry zero；node-exit fixture 从当前位姿 `(1.433, 1.365)` 选远端角点 `(-1.50, -1.50)`，确认 Mock 运动后终止 controller_server，Action ABORTED，10 个连续零速 Odometry 样本；整套 headless Mock Nav2 smoke 通过。
- CI 运行 51362554317（提交 `0e0b1383dd06db0f8d38c68335dd216c945685fc`）：workspace build 成功，211 项测试全部通过；默认 bringup 的五段 cmd_vel graph 审计通过，`/navigation/cmd_vel/authorized` 唯一发布者为 Command Authority、`/mock/cmd_vel` 唯一发布者为 Mock Motion Safety Gate；默认公开 `/navigate_to_pose` 的三个 Gateway-proxied 目标均成功，cancel/deadline/BT recovery、M1-007 输入故障注入、M1-008 Gate 故障测试和 M1-009 wrappers 测试全部通过。最后的独立 domain-85 Action bridge 测试在 Nav2 Lifecycle Manager 尚未完成激活时抢先发送 goal，BT Navigator 日志为 `Action server is inactive. Rejecting the goal`，同一时刻 local costmap 尚未拿到 `odom→base_link` TF；该失败是专项测试 startup readiness race，并非默认 domain-84 的公开代理导航失败。现增加明确 readiness 门：9 个 Nav2 lifecycle 节点全部 active、收到 Mock Odometry，且 `map→odom`、`odom→base_link` 均可查询后才提交 bridge goal。
- CI 运行 51364945795（提交 `1e441ad3256e2190ab3d6bcab4cb299de6cb54e4`）：workspace build 成功，211 项测试全部通过；runtime smoke 在首个 `/map_server` lifecycle 查询处失败。原因是 `wait_for_action_server` 发现的是先启动的 Gateway proxy，脚本随即只查询一次 `/map_server`，而 Nav2 lifecycle 服务尚未发现，CLI 返回 `Node not found`；本轮尚未执行 graph probe 或 domain-85 bridge readiness 测试。现将 shell lifecycle check 改为逐节点等待服务发现与 `active` 状态，最多 60 秒，避免将启动瞬时竞态误判为功能错误。
- 之前 `AMENT_TRACE_SETUP_FILES` 的 strict Bash 环境变量错误已通过加载 ROS setup 时暂时关闭 nounset 修复。
- 179 tests passed 只证明当前 CI 单元测试，不代表 M1 Gate 已通过。
- 当前没有真实机器人传感器、定位、运动或现场导航验收证据。

CI记录：
- [修复脚本权限后的 CI（构建与179项测试通过；runtime发现Costmap类型错误）](https://github.com/rexyll/navigation_standalone/actions/runs/51275869417)
- [脚本权限问题修复前的失败 smoke](https://github.com/rexyll/navigation_standalone/actions/runs/51273769145)

### 5.3 M1下一步任务（按顺序执行）

| ID | 任务 | 优先级 | 状态 | 依赖 | 验收 |
|---|---|---|---|---|---|
| M1-001 | 修复 Mock Simulator 与输入诊断脚本的 ROS 2 可执行入口（首行 shebang、Git executable bit、symlink-install） | P0 | 已完成 | CI smoke 日志 | 日志确认两个脚本均能启动 |
| M1-002 | 修复 Mock Nav2 参数类型与 Scan/TF 时间戳一致性，并复跑 build、回归测试和 headless smoke | P0 | 已完成 | M1-001 | CI 51278085099：4 packages build、181 tests、single-goal NavigateToPose smoke 全部通过 |
| M1-003 | 验证 Mock bringup lifecycle、Map Server、TF、Costmap、Planner 和 Action Server | P0 | 已完成 | M1-002 | CI 51283576278：9 个关键 lifecycle 节点 active、输入诊断 fresh、单目标 NavigateToPose SUCCEEDED，181 tests 全通过 |
| M1-004 | 修正 headless NavigateToPose 目标与场景，使其能重复到达 | P0 | 已完成 | M1-003 | CI 51289967687：三个连续目标均独立返回 SUCCEEDED，4 packages build、181 tests 全通过 |
| M1-005 | 增加 NavigateToPose cancel 测试 | P0 | 已完成 | M1-004 | CI 51290945523：确认在途运动、cancel acknowledged、result CANCELED、取消后 10 个连续零速度 Odometry 样本 |
| M1-006 | 增加目标超时、Nav2节点退出和恢复失败测试 | P0 | 已完成 | M1-005 | CI 51325813366：应用层 deadline、controller_server 退出、专用 BT recovery 分支执行后失败均通过，Action 终态与 10 个零速样本得到验证 |
| M1-007 | 增加 stale Odometry、stale Scan、TF 丢失、frame错误和 NaN/Inf 故障注入 | P0 | 已完成 | Diagnostics monitor | CI 51328658676：上述输入故障均被识别为预期 STALE/INVALID，诊断恢复可回到 FRESH |
| M1-008 | 将 Input Health 状态接入 Mock-only Motion Safety Gate 原型 | P0 | 已完成 | M1-007 | CI 51350285726：Gate 唯一 sink publisher、健康输入转发、stale/恢复/诊断超时闭锁、零速与导航回归全部通过；仅限软件 Mock |
| M1-009 | 为 Action Gateway、Command Coordinator、Arbiter 增加 ROS wrapper | P0 | 已完成 | Safety Core 已迁移 | CI 51356783273：三节点启动 canonical idle，协议 epoch bootstrap ACK，reserve/bind/execute 授权 NAV、新鲜 Twist 转发、cancel 撤权零速、finish 回 idle；authorized 输出仍与 Nav2/Mock/真实 sink 隔离 |
| M1-010 | 审计完整 cmd_vel remap 和命令流 | P0 | 已完成 | M1-009 | CI 51372921558：默认公开 `/navigate_to_pose` 由 Gateway proxy 接管；9 个 Nav2 lifecycle 节点 active；5 段速度图稳定；`/navigation/cmd_vel/authorized` 唯一发布者为 Command Authority，`/mock/cmd_vel` 唯一发布者为 Mock Motion Safety Gate；3 个目标成功，Action bridge success/cancel、UUID绑定、撤权、authorized Twist 与 Mock 底盘零速、controller_server 退出 10 个零速样本均通过 |
| M1-011 | 将 PointCloud2 基础结构检查加入输入诊断 | P0 | 已完成 | Diagnostics | CI 51375753544：PointCloud2 可选只读订阅（默认关闭）及结构合同通过；13 项 PointCloud2 单测与 runtime 注入覆盖有效、空、frame/stamp、row_step/data、字段布局、datatype、越界、接收超时；整轮 226 tests、0 errors/failures/skipped |
| M1-012 | 加入 Livox CustomMsg 专项数据合同测试 | P0 | 已完成（固定版本 schema/纯逻辑合同） | 官方固定版本源代码 | CI 51378122561：固定 `livox_ros_driver2` commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf`；源代码链确认 `offset_time` 是相对 `timebase` 的 ns、ROS2 header stamp 来自同一 timebase；16 项 CustomMsg schema 单测通过；NoSync clock-domain 比较保持可选；不依赖厂商 ROS message 包，真实驱动/设备 bag 验证未包含 |
| M1-013 | 在真实 ROS 2 Jazzy 桌面/VM复跑 Mock 导航并存档 | P0 | **已完成** | M1-002~M1-012 | 第六轮目标 VM 完整验证于 2026-12-24 12:35:12Z 在 commit `4399e2e092bf4ae5a20327e78d677429c4321793` 通过；Ubuntu 24.04.5 / ROS 2 Jazzy / `rmw_fastrtps_cpp`，隔离 Domain 67；4 packages build/prefix 通过，243 tests、0 errors/failures/skipped；完整 smoke 包括 Gateway bridge 和 controller_server PID-tree node-exit 均通过，最终出现 `M1 local validation result: PASS`。证据位于目标 VM `artifacts/m1-local/20261224T123512Z/`（report.md、run.log、environment.txt、ros2-doctor.txt）。
| M1-014 | 完成 M1 Gate 评审和遗留问题清单 | P0 | **已完成（M1 Mock 软件 Gate PASS）** | 全部 M1 P0 | `docs/validation/M1_GATE_REVIEW.md` 已记录第六轮目标 VM PASS、243 tests 和完整 Mock runtime 证据；M1 仅在 Mock 软件范围通过。M0 硬件/SKU/固件/SDK、许可证权属和现场安全基线仍有外部阻塞；不授权进入 M2/M3 或启用真实运动 |

### M1退出验收矩阵

| 测试 ID | 场景 | 通过条件 | 测试等级 |
|---|---|---|---|
| M1-T01 | clean colcon build | 所有 package 成功构建 | CI |
| M1-T02 | 纯逻辑回归 | 当前安全核心和诊断单测全通过 | CI |
| M1-T03 | Mock bringup | 一条命令启动，无真实设备依赖 | ROS集成 |
| M1-T04 | 生命周期和 TF | 关键节点 active，frame 唯一发布者且无错误跳变 | ROS集成 |
| M1-T05 | NavigateToPose | 在 Mock 场景内可重复 SUCCEEDED | runtime |
| M1-T06 | 取消/超时 | 取消旧目标、撤销租约，超时进入安全状态 | runtime/故障注入 |
| M1-T07 | 障碍绕行 | 静态障碍触发重规划或安全失败停止 | runtime |
| M1-T08 | 输入过期/错误 | stale/invalid 数据被诊断，Mock Gate 关闭 | 故障注入 |
| M1-T09 | 命令来源冲突 | 未授权命令无法通过仲裁核心 | 单测/集成 |
| M1-T10 | Mock与真实隔离 | Mock launch 不启动任何厂商 SDK/真实运动发布者 | 静态审计/集成 |

**M1通过仅表示 Mock 软件导航基线通过，不代表真实机器狗导航、真实定位或运动安全已经通过。**

---

## 6. M2 — 真实传感器、坐标和可信定位

### 任务清单

| ID | 任务 | 优先级 | 状态 | 交付/验收 |
|---|---|---|---|---|
| M2-001 | 冻结真实机器人、LiDAR、IMU、机载计算和固件组合 | P0 | 外部阻塞 | 铭牌、SKU、固件、接口和兼容矩阵 |
| M2-002 | 完成传感器供电、网络、安装位置和视场检查 | P0 | 外部阻塞 | 接线/网络图和安装记录 |
| M2-003 | 接入真实 LiDAR 驱动并记录原始 rosbag | P0 | 待开始 | 原始数据、QoS、时钟、丢包率记录 |
| M2-004 | 接入 IMU 或可信本体 IMU 数据 | P0 | 待开始 | 角速度/加速度单位、轴向和时钟验证 |
| M2-005 | 保留 Livox CustomMsg 原始逐点时间供 LIO | P0 | 待开始 | offset_time/单位/时钟域核验 |
| M2-006 | 完成 LiDAR-IMU 与本体外参测量/标定 | P0 | 待开始 | 标定参数、方法、误差和版本记录 |
| M2-007 | 建立时间同步和传感器数据年龄监控 | P0 | 待开始 | 设备时间、系统时间和 ROS 时间偏差证据 |
| M2-008 | 选择可信 odom→base_link 来源 | P0 | 外部阻塞 | 厂商里程计或经过验证的 LIO/估计器 |
| M2-009 | 对 Point-LIO/FAST-LIO/其他候选开展固定版本评估 | P0 | 待开始 | 目标平台构建、bag回放、资源与真值评估 |
| M2-010 | 建立真实 Odometry 消息和协方差语义校验 | P0 | 待开始 | position/velocity/frame/covariance 有真实来源 |
| M2-011 | 建立 map→odom 定位接口和唯一 TF authority | P0 | 待开始 | TF树审计和时间连续性记录 |
| M2-012 | 建立 PointCloud2 障碍点云预处理 | P0 | 待开始 | 自体/地面/高度/距离滤波和真实场景检查 |
| M2-013 | 接入 Nav2 Costmap 的真实障碍观测 | P0 | 待开始 | 标记/清除、TF和更新频率通过数据测试 |
| M2-014 | 真实地图加载、初始定位和重定位检查 | P0 | 待开始 | map YAML、frame、地图版本和定位稳定 |
| M2-015 | 建立独立真值或轨迹对比方法 | P0 | 待开始 | 定位误差和漂移阈值根据目标机型冻结 |
| M2-016 | 完成真实数据回放、故障注入和资源评估 | P0 | 待开始 | 数据可重放，输入中断/退化可识别 |

### M2硬性限制

- 如果没有可靠的本体里程计字段，不得发布伪造的 nav_msgs/Odometry。
- Point-LIO/FAST-LIO 的 build/CI 通过不能替代目标平台真实传感器 bag 回放和独立真值评估。
- LIO 需要的原始逐点时间不得在预处理时被丢弃。
- 传感器安装外参和时钟偏差不得使用未经测量的通用默认值。
- 在 M2 完成前，真实输入只能用于只读观察和数据采集，不开放真实运动。

### Gate M2退出条件

真实传感器输入、时间/外参、数据合同、可信局部里程计、TF authority、Nav2障碍观测和定位质量已通过记录在案的测试。不能通过的定位来源必须替换或调整 MVP 硬件方案。

---

## 7. M3 — 本体只读 Adapter 与安全运动链

### 任务清单

| ID | 任务 | 优先级 | 状态 | 交付/验收 |
|---|---|---|---|---|
| M3-001 | 获取并审查厂商 SDK、接口文档、许可和固件兼容性 | P0 | 外部阻塞 | 正式资料和版本记录 |
| M3-002 | 只读接入本体 IMU、关节、本体模式、电池和健康状态 | P0 | 待开始 | 消息语义和时效测试 |
| M3-003 | 确认控制权限、运动模式切换和命令输入状态机 | P0 | 外部阻塞 | 厂商确认和台架观察 |
| M3-004 | 确认急停、watchdog、ACK、命令超时和停止行为 | P0 | 外部阻塞 | 厂商文档与独立实测 |
| M3-005 | 定义项目内部 Motion Adapter typed interface | P0 | 待开始 | 单位、坐标、模式、序号、状态和错误码 |
| M3-006 | 实现 Mock Vendor Sink 和模拟协议回环 | P0 | 待开始 | 可测试正常、拒绝、超时、断链和过期命令 |
| M3-007 | 实现速度/加速度/角速度/模式约束和命令限幅 | P0 | 待开始 | 参数来源明确并覆盖边界值 |
| M3-008 | 集成 Command Coordinator、lease、protocol authority 和 safety Gate | P0 | 待开始 | 未授权/过期/冲突命令全部被拒绝 |
| M3-009 | 接入真实本体 ACK、状态反馈和安全停止回执 | P0 | 外部阻塞 | 台架记录和错误处理测试 |
| M3-010 | 建立物理 E-stop 测试和人工复位流程 | P0 | 外部阻塞 | 实体急停触发后运动命令确实停止 |
| M3-011 | 建立机器人离地/固定台架及受控低速测试流程 | P0 | 待开始 | 风险评审批准的测试方案 |
| M3-012 | 建立 real_motion_enabled 默认关闭和授权配置机制 | P0 | 待开始 | 未配置/未授权时真实 sink 不可启动 |
| M3-013 | 代码审计真实命令唯一路径 | P0 | 待开始 | 不存在绕过 Gate 的 topic、service 或 SDK调用 |

### Gate M3退出条件

- 厂商协议、状态机和控制权切换已核验；
- 本体 E-stop、底层 watchdog 和停止反馈经过台架/实机测试；
- 运动命令经过完整 Coordinator→Smoother→Collision Monitor→Safety Gate→Adapter 链；
- 真实运动输出有显式授权、默认关闭和可审计的 enable 条件；
- 安全负责人批准进入受控低速运动测试。

---

## 8. M4 — 单机真实导航闭环

### 任务清单

| ID | 任务 | 优先级 | 状态 | 交付/验收 |
|---|---|---|---|---|
| M4-001 | 构建真实硬件 bringup，确保无 Mock 节点和 Mock TF | P0 | 待开始 | 启动图、节点清单和 TF authority 审计 |
| M4-002 | 加载真实地图并启动可信定位 | P0 | 待开始 | 定位质量门限满足冻结值 |
| M4-003 | 将真实障碍点云接入 Costmap | P0 | 待开始 | 障碍标记、清除和距离语义经过现场验证 |
| M4-004 | 根据机器人能力冻结 Nav2 运动参数 | P0 | 待开始 | 最大速度、加速度、footprint、运动模型有来源 |
| M4-005 | 低速直线、转弯、目标姿态和停止测试 | P0 | 待开始 | 受控场地测试记录 |
| M4-006 | 开阔平地 NavigateToPose 重复测试 | P0 | 待开始 | 成功率、位置/姿态误差达到项目阈值 |
| M4-007 | 静态障碍绕行和无法绕行安全停止测试 | P0 | 待开始 | 绕行/停止行为符合预期 |
| M4-008 | 导航取消、人工接管和控制权切换测试 | P0 | 待开始 | 旧命令撤销且本体停止/接管状态可确认 |
| M4-009 | LiDAR断流、IMU异常、定位退化和TF丢失故障注入 | P0 | 待开始 | Motion Gate关闭并有明确故障原因 |
| M4-010 | 本体异常、低电量、网络断开和 Nav2 进程退出测试 | P0 | 待开始 | 机器人按本地安全策略停止/锁止 |
| M4-011 | 重复运行、长时间运行和轨迹/资源分析 | P0 | 待开始 | 延迟、温度、CPU/内存、成功率达到冻结阈值 |
| M4-012 | 归档 rosbag、日志、配置、软件/固件清单和视频证据 | P0 | 待开始 | 每次试验可以复盘和复现 |

### Gate M4退出条件

受控场地中的重复导航、障碍、取消、接管和故障注入全部达到事先冻结的验收标准；任何失败场景都进入可预测的安全状态。阈值必须来源于具体机器人、运行速度和风险评估。

---

## 9. M5 — MVP交付与运维基线

| ID | 任务 | 优先级 | 状态 | 交付/验收 |
|---|---|---|---|---|
| M5-001 | 完成工程师 RViz2 配置和启动说明 | P0 | 进行中 | 地图、TF、RobotModel、点云、Costmap、Path 可查看 |
| M5-002 | 完成 CLI、Action、地图加载和 rosbag 操作手册 | P0 | 待开始 | 新工程师按文档可执行 |
| M5-003 | 完成设备/驱动/参数/地图/标定配置模板 | P0 | 待开始 | schema校验，缺少关键配置即拒绝启动 |
| M5-004 | 完成 install/launch 部署脚本和依赖安装说明 | P0 | 待开始 | 干净环境可重复安装和启动 |
| M5-005 | 完成统一 diagnostics、结构化日志和错误码说明 | P0 | 待开始 | 故障可定位，日志有版本和时间上下文 |
| M5-006 | 完成 rosbag 录制、导出和故障回放流程 | P0 | 待开始 | 可以复现关键问题 |
| M5-007 | 完成硬件/软件兼容矩阵和已知限制 | P0 | 待开始 | 发布版本与支持配置一致 |
| M5-008 | 完成现场安装、标定、启动、停止和故障排查手册 | P0 | 待开始 | 可交付给部署工程师 |
| M5-009 | 完成版本发布检查表和回滚说明 | P1 | 待开始 | 可追溯发布及恢复 |
| M5-010 | MVP最终 Gate 评审与演示 | P0 | 待开始 | G0至G5证据齐备，MVP边界与未支持能力明确 |

### MVP最终交付包

1. ROS 2 workspace 源码、依赖清单和可重复构建流程；
2. 单机真实 bringup、Nav2 配置和地图；
3. 真实 Robot Adapter、Sensor Adapter 和定位输入；
4. 命令仲裁、安全 Gate 和厂商 Motion Adapter；
5. 急停、watchdog、故障锁止和人工接管流程；
6. RViz2 配置、CLI/rosbag工具与诊断模块；
7. CI、单元/集成/故障注入和实机测试报告；
8. 安装、标定、运行、排障和升级文档；
9. 硬件/软件版本、配置、许可证和来源清单。

---

## 10. MVP风险与决策清单

| 风险/待决策 | 影响 | 处理动作 | 当前状态 |
|---|---|---|---|
| 真实本体/SDK能否提供可信位置和速度 | 可能无法直接使用本体 Odometry | 获取正式字段定义和样例；否则评估 LIO | 外部阻塞 |
| MID-360 与目标计算平台兼容性 | 影响驱动、LIO和性能 | 确认驱动版本、ROS发行版、平台和网络 | 待确认 |
| 真实安装外参和时间同步不确定 | 定位漂移、点云畸变 | 测量标定并保存报告 | 待确认 |
| 四足运动学与 Nav2 运动模型不完全匹配 | 路径可达但本体无法执行 | 与厂商确认侧移/转弯/速度包络，必要时自定义接口 | 待确认 |
| 厂商控制状态机和 E-stop 未确认 | 运动控制风险 | 只读优先，运动 sink 默认关闭 | 阻断真实运动 |
| 旧仓库缺少根 LICENSE | 代码再分发风险 | 确认权属并建立许可证/NOTICE清单 | 待处理 |
| Mock runtime 故障覆盖尚未完成 | 最新代码已修复 Gateway/PointCloud2 Domain 与时序问题，CI 51575881818 完整 smoke 通过；目标 VM 第五轮尚未真正开始构建和 runtime 测试，原因是 Colcon 动态 latest symlink 被 Git 跟踪导致 clean-tree guard 拒绝 | 已把 `/log/latest*` 四个符号链接从 Git 跟踪中移除并精确忽略；保留 `log/log1.txt`。目标 VM 还需同步该仓库清理提交并执行完整 runner，确认 node-exit 与全链条本机通过 | M1 阶段进行中 |
| 本地 ROS 2 桌面/VM 未留存运行证据 | 不能只依赖 CI | 在目标 Jazzy 环境复验并归档 | 未验证 |

---

## 11. 当前执行队列（唯一工作入口）

按以下顺序执行，不提前跳到 M2/M3：

1. **M1-001 已完成：** CMake 安装规则本来就存在；实际问题是 colcon --symlink-install 下源脚本缺少 Git executable bit。现已将 mock_base_simulator.py 和 navigation_input_monitor.py 的 Git mode 设为 100755，并将 diagnostics monitor 的 shebang 移至第一行；CI 日志确认两个脚本均已启动。
2. **M1-002 已完成：** local_costmap `width`/`height` 参数类型已修复为整数，`resolution` 保持浮点；Mock LaserScan 使用最近一次已发布 `odom→base_link` TF 时间戳。CI 51278085099 在 ROS 2 Jazzy 环境中 4 个 package 构建成功、181 项测试全通过，headless smoke 的单次 NavigateToPose 返回 SUCCEEDED。
3. **M1-003 已完成：** CI 51283576278 确认 `/map_server`、`/controller_server`、`/smoother_server`、`/planner_server`、`/behavior_server`、`/bt_navigator`、`/waypoint_follower`、`/velocity_smoother`、`/collision_monitor` 全部 lifecycle `active`；诊断报告输入 fresh，单目标 NavigateToPose 返回 `SUCCEEDED`，181 项测试全部通过。
4. **M1-004 已完成：** CI 51289967687 中三个连续目标 `(1.5, 1.5)`、`(1.5, -1.5)`、`(-1.5, -1.5)` 均独立返回 `SUCCEEDED`，9 个生命周期节点仍全部 active，181 项测试全通过。
5. **M1-005 已完成：** CI 51290945523 中，`scripts/test_cancel_mock_nav2.py` 先确认 Mock 底盘确实运动，再取消在途 NavigateToPose 目标；取消获确认、Action 返回 `CANCELED`，取消后连续 10 个 Odometry 样本为零速度。
6. **M1-006 deadline 子项已通过 CI 51291803624：** `scripts/test_nav2_deadline_mock.py` 模拟应用层 1.5 秒 deadline；到期取消活动目标，Action 返回 `CANCELED`，并观察到 10 个连续零速度样本。该项只验证 Action Gateway/上层超时，不代表 Nav2 内置 planner timeout。
7. **M1-006 节点退出子项已通过 CI 51322773375：** `scripts/test_nav2_node_exit_mock.py` 在观测到 Mock 底盘运动后终止 `controller_server`；进程确实退出，NavigateToPose 返回 `ABORTED`，Mock 底盘连续 10 个 Odometry 样本为零速度。
8. **M1-006 恢复失败测试第一次尝试未通过（CI 51324609629）：** 地图外目标最终虽返回 `ABORTED`，但 `number_of_recoveries=0`，未能证明 BT recovery 分支真正执行；不得将该次测试记为通过。
9. **M1-006 已完成（CI 51325813366）：** deadline、`controller_server` 进程退出和专用 BT recovery 分支失败三个子项均验证通过。Recovery 测试使用独立的 `mock_recovery_failure.xml`，主节点 `AlwaysFailure`，恢复子树执行 `Wait(0.35s)` 后 `AlwaysFailure`；Action 返回 `ABORTED`，测试确认 Wait 确实执行、feedback 有更新，并观察到 10 个连续零速度样本。它只验证确定性故障路径，不表示默认现场 BT 的全部恢复行为已覆盖。
10. **M1-007 已完成（CI 51328658676）：** 独立 ROS 端到端注入覆盖缺失/过期 TF、Odometry/Scan header stamp 过期、接收超时、错误 frame、Odometry NaN/Inf、LaserScan NaN/-Inf；逐项核对 `DiagnosticStatus.state/reason`，并确认恢复后 summary 回到 FRESH。测试使用合成输入和隔离 topic/TF namespace，不接触 Nav2 命令链。
11. **M1-008 已完成（CI 51350285726）：** Input Health 五项状态及诊断接收时效已接入 Mock-only Motion Safety Gate；Gate 位于 Collision Monitor 与 Mock Simulator 之间。CI 验证 topic graph 连续 3 次稳定、`/mock/cmd_vel` 唯一发布者是 Gate、受控 Gate 输入脉冲引起 0.0432m Mock Odometry 位移；Gate 独立 runtime 验证 missing health 时 fail-closed、健康输入转发、stale LaserScan 清缓存并持续零速、恢复后不重放旧命令、diagnostics timeout 持续零速。该 Gate 仅是软件 Mock 逻辑原型，不构成真实机器人安全保护。
12. **M1-009 已完成（CI 51356783273）：** Action Gateway、Command Coordinator、CmdVel Protocol Authority 三节点通过独立 ROS runtime 集成测试；协议采用 versioned JSON `std_msgs/String`，Gateway 支持 reserve/bind/execute/cancel/finish；Coordinator 与 Authority 之间有 epoch bootstrap ACK，新 epoch 未完成 canonical idle 握手前只发布 idle；未授权 NAV 命令被阻断，执行状态下新鲜 NAV Twist 转发，cancel 后撤权并连续输出零速，finish 后回 idle。授权 Twist 只发布到 `/navigation/cmd_vel/authorized`，未连接 Nav2、Mock 或真实 sink。该测试验证的是核心 wrapper 的独立协议闭环，不表示 Nav2 NavigateToPose 已经由 Gateway 驱动。
13. **M1-010 已完成（CI 51372921558）：** 默认 `mock_nav2.launch.py` 将公开 `/navigate_to_pose` 交给 Gateway proxy，原生 BT Navigator Action Server 位于内部 `/navigation/nav2/navigate_to_pose`；`/navigate_through_poses` 也重映射到内部名称，避免暴露未桥接的 public motion entry。Gateway proxy 以同一 UUID 完成 reserve/bind/mark_executing，等待 Coordinator matching authorized protocol 后才向 Nav2 转发；cancel 先 request_cancel 撤权，再调用下游 Nav2 cancel。默认 velocity graph 为 `cmd_vel_nav → /mock/cmd_vel_smoothed → /mock/cmd_vel_collision → Command Authority → /navigation/cmd_vel/authorized → Mock Motion Safety Gate → /mock/cmd_vel → Mock simulator`；`/mock/cmd_vel` 只由 Gate 发布。CI 验证五段 topic 稳定、两个唯一 publisher、3 个默认 Gateway-proxied 目标成功、Action bridge success/cancel、matching UUID、Gateway/Coordinator 撤权后 authorized Twist 归零、Mock 底盘零速；node-exit 动态选择远离当前位姿的地图角点，在运动中终止 controller_server，Action 返回 ABORTED 且 10 个连续零速样本。211 项测试及完整 headless smoke 均通过。仅为软件 Mock 证据，不代表实机安全。
14. **M1-011 已完成（CI 51375753544）：** 纯逻辑函数 `validate_pointcloud2` 检查 Header frame/stamp、宽高、point_step/row_step、data 长度、field name/offset/datatype/count 与字段边界、XYZ 必需字段且必须为单值 FLOAT32/FLOAT64；输出只包含结构 metrics，不解码或修改点数据。Input Monitor 新增可选 `pointcloud_topic`，默认空字符串（禁用）；只有明确配置后才订阅点云并把 point_cloud 状态纳入 Input Health summary。CI 中 13 项 PointCloud2 单测及独立 runtime 注入覆盖有效布局、空点云、wrong frame、zero/stale stamp、row_step 太小、data 截断、缺失 z、datatype 不支持、字段越界和接收超时；所有分类均通过。当前 Mock bringup 未启用 PointCloud2，导航闭环不依赖 LiDAR 点云。
15. **M1-012 已完成（CI 51378122561，固定版本 schema/纯逻辑合同）：** 官方 `livox_ros_driver2` commit `21445540f0d100dc86a7e6df312dd70bbdb4afdf` 的 `CustomMsg.msg` / `CustomPoint.msg` 定义已核对，来源与关键派生依据归档在 `resources/m1/livox_ros_driver2/README.md`。该 commit 的 `comm.h` 明确 ns 常量；`pub_handler.cpp` 的 point_interval 以 ns 计算，逐点时间按 `pkt.time_stamp + i * point_interval` 生成；`lddc.cpp` 将 `pkg.base_time` 写入 `timebase`，用 ROS2 `rclcpp::Time(timestamp)` 构造 header stamp，并将每点时间减去首点 base_time 写入 uint32 offset_time。因此该固定实现的 offset_time 是相对 timebase 的 nanosecond delta。新增 validator 检查 timebase/header 一致、point_num 与 points 长度、lidar_id/rsvd/reflectivity/tag/line 范围、XYZ finite、offset_time uint32 ns 边界/绝对时间溢出及可选 stale/future age；16 项 schema fixture tests 全部通过。NoSync 模式 `high_resolution_clock` 的周期由编译平台决定，CustomMsg 不携带 timestamp_type；未确认 clock domain 前不得将其与 ROS clock 比较，因此 `now_ros_ns` 为可选。该任务按“无真实数据时仅作结构测试”的验收范围完成；真实生成消息包、固件、QoS、timestamp mode 和设备 rosbag 验证仍不包含在此状态。
16. **M1-013 本地复验 runner 已完成：** `scripts/run_m1_local_validation.sh` 在目标 native Ubuntu/ROS 2 Jazzy desktop/VM 的干净 checkout 执行：

        git checkout main
        git pull --ff-only
        bash scripts/run_m1_local_validation.sh

脚本现在先强制检查当前分支为 `main` 且 `git status --short` 为空；不满足时只生成 FAIL 预检报告并退出，不执行构建或 runtime 测试。生成目录 `artifacts/m1-local/` 已加入 .gitignore，保留本地证据且不污染后续 clean-checkout 检查。
脚本会预检 ROS_DISTRO=jazzy，记录 commit/branch/working tree、OS/kernel/CPU/RAM/disk、ROS package prefixes、ros2 doctor；然后执行 colcon build、colcon test、colcon test-result 和完整 smoke_test_mock_nav2.sh。结果写入 artifacts/m1-local/<timestamp>/：report.md、run.log、environment.txt、ros2-doctor.txt。
CI 51380968651（提交 `7ce077c15619853a9803b27228f4c929a3a738f8`）完整工作流全部成功。随后 CI 51470250871（提交 `08c96985bb6707457137e986b5939ce90835b550`）增加本地验收 runner 的 Bash 语法检查，并再次通过依赖安装、workspace build、tests 和完整 headless Mock runtime smoke。
新增 `scripts/test_m1_local_validation_preflight.sh`，在临时 Git 仓库中验证非 `main` 分支和 dirty worktree 均会 fail-closed 且生成准确失败报告。首次 CI 51525455171 暴露测试脚本错误依赖调用者工作目录的 Git 根；已由提交 `b09e86000b428349671903034c9a0e5f6395a2f8` 修复为按脚本目录定位，并由 `cf2306b28b4b9c5e810bc27b3413739ad473c335` 避免在 build 尚未创建时产生二次 test-result 错误。重跑 CI 51525585873（提交 `cf2306b28b4b9c5e810bc27b3413739ad473c335`）已完整结束并全部成功：Bash 语法检查通过；非 `main` 分支和 dirty worktree 两项 fail-closed preflight 行为测试通过；ROS 开发工具与 rosdep 依赖安装通过；4 个 ROS package 构建通过；`colcon test` 汇总为 243 项、0 errors、0 failures、0 skipped；headless Mock Nav2 smoke 覆盖连续目标导航、cancel、1.5 秒应用层 deadline、BT recovery 故障注入、输入诊断、PointCloud2 结构合同、Mock Safety Gate、Action Gateway bridge 和 controller_server 退出，全部通过。日志还确认最终 `colcon test-result --verbose` 汇总为 243 tests、0 errors、0 failures、0 skipped。CI 51525585873 是 GitHub-hosted runner 证据，不代替本地 Jazzy 桌面/VM 复验；该工作流提交 `cf2306b...` 位于当前 main HEAD 的祖先历史中。
2026-12-24 用户提供了目标 VM 的三轮本机验证输出。目标环境为 Ubuntu 24.04.5 LTS / VMware，Linux 7.0.0-44-generic，x86_64，8 vCPU，11 GiB RAM；ROS 2 Jazzy，RMW 为 rmw_fastrtps_cpp。
第一轮使用 commit `8651aac6e7101459ef1ab33781363c8b8e921c8c`：预检与 4 个 package 构建通过，但 source `install/setup.bash` 时因 Bash nounset 下 `COLCON_TRACE` 未定义而退出；colcon tests 和 runtime smoke 未执行。提交 `dd1bfa1ec3d9ab2f55298414ef2c009c96cd41c9` 已修复 setup sourcing。
第二轮使用 commit `dd1bfa1ec3d9ab2f55298414ef2c009c96cd41c9`（07:11:26Z）：setup sourcing 成功，4 个 package 构建与 prefix 检查成功，243 tests、0 errors、0 failures、0 skipped；runtime smoke 通过连续导航、cancel、deadline、recovery、diagnostics、PointCloud2、Safety Gate、Gateway bridge 等子项，但 node-exit 检查全局扫描 `/proc`，发现两个 `controller_server` PID（`222808`、`1164645`），在 SIGTERM 前退出。提交 `dd3a571c1913c714d2b774bba4b57a006704bdb3` 将 PID 查找限制为当前 smoke `ros2 launch` 进程树；CI 51534911662 全流程成功。
第三轮使用 commit `b7eee67039ac85563c44f6fdbb6fbdee19774db9`（07:27:42Z）：setup、4 个 package build/prefix、243 tests 全部通过；但 smoke 在最前面的 command-path graph audit 失败，提示 `/navigation/cmd_vel/authorized` 有两个同名 `/cmd_vel_authority` publisher。该测试本轮在 node-exit 阶段之前退出，因此不能认定新的 PID-scoped node-exit 测试已在本机通过。失败输出中的 node-exit 日志是固定 `/tmp/navigation-standalone-smoke` 目录残留的上轮日志，并非本轮再次执行的结果。runner 固定使用共享 `ROS_DOMAIN_ID=84`，同一 VM 的其他 ROS 会话可污染 DDS graph。当前修复为每轮选择独立 ROS domain（自动选择 20..219，可通过 `M1_ROS_DOMAIN_ID` 显式复现）、每轮创建唯一 smoke 日志目录，并在 publisher 数量异常时输出 endpoint GID/type 和 domain 诊断；仍严格拒绝重复 publisher，不通过去重隐藏异常。CI 与第四轮目标 VM 完整 smoke 通过后，方可关闭 M1-013。

17. **第四轮 M1-013 本机复验（2026-12-24，commit `d53d9043c88b974c38a0058f8c576834256a6429`）：** 目标 VM 为 Ubuntu 24.04.5 / ROS 2 Jazzy，自动选择 `ROS_DOMAIN_ID=203`。4 个 package build、prefix 检查和 243 tests（0 errors/0 failures/0 skipped）通过；smoke command graph audit 确认 authorized Twist 唯一 publisher 为 `/cmd_vel_authority`，Mock sink 唯一 publisher 为 `/mock_motion_safety_gate`；三个连续目标、cancel、1.5s deadline、recovery failure、输入诊断、PointCloud2、Mock Safety Gate 和 safety wrappers 均通过。Gateway bridge 子测试把 ROS_DOMAIN_ID 硬编码重置为 84，连接错误 DDS domain 并报告重复 `/navigate_to_pose` Action Server，随后等待 NAV Twist 超时；node-exit 子项未执行。CI 51537457298 的 build 和 243 tests 通过，但 PointCloud2 runtime smoke 在 monitor ready 后未收到有效样本。修复已推送：`a1543dd` 使 Gateway bridge 继承父域；`3e2486e` 修复 PointCloud2 runtime test 的 DDS 样本投递竞态；`05f824e` 让 safety wrapper test 动态选择独立 domain；`5e3aec9` 增加 domain 静态回归检查；`e9cd2a3` 将其加入本机 runner。最新 CI 和第五轮目标 VM 完整 smoke 通过后才可关闭 M1-013。
18. **第五轮 M1-013 本机尝试（2026-12-24，commit `83bd2ed1eb536775023cdb38863d702aef8802fc`）：** 用户执行 `run_m1_local_validation.sh` 后，脚本在 clean-working-tree preflight 以 exit code 2 退出，未进入 ROS setup、build、colcon test 或 runtime smoke。唯一报告的工作树改动是 `M log/latest_build`、`M log/latest_test`、`M log/latest_test-result`。核验仓库树发现 `log/latest`、`log/latest_build`、`log/latest_test`、`log/latest_test-result` 是 Colcon 自动更新的 Git 跟踪符号链接，不应作为源代码维护。提交 `474fa38` 为四个链接增加精确 .gitignore 规则，提交 `8627517`、`cf747a7`、`17859f3`、`13a0861` 将它们从 Git 移除；`log/log1.txt` 和 `log/COLCON_IGNORE` 保留。修复后的代码 CI [51575881818](https://github.com/rexyll/navigation_standalone/actions/runs/51575881818) 在提交 `83bd2ed` 上全流程成功：环境/Domain 回归测试、preflight、依赖安装、4 包 build、243 tests、完整 headless Mock smoke、最终测试汇总均通过。此 CI 通过不能替代目标 VM 本机验收。目标 VM 需备份或还原旧 symlink 状态、pull 当前 main 后重新运行完整 runner；该轮 node-exit 测试尚未取得本机证据。
19. **第五轮 M1-013 记录：** commit `83bd2ed...` 的 runner 在 clean-working-tree preflight 因 Colcon 跟踪 symlink 被更新而退出；未执行 build/test。四个 `log/latest*` symlink 已从 Git 移除并加入精确 ignore 规则，`log/log1.txt` 与 `log/COLCON_IGNORE` 保留。CI 51575881818 全流程通过，但不替代本机验收。

20. **第六轮 M1-013 目标 VM 完整复验通过（2026-12-24 12:35:12Z）：** 用户恢复四个 Colcon latest symlink 路径后 fast-forward 到 `main` commit `4399e2e092bf4ae5a20327e78d677429c4321793`，工作区预检通过。环境为 Ubuntu 24.04.5 LTS / VMware / Linux 7.0.0-44-generic / x86_64 / 8 vCPU / 11 GiB RAM / ROS 2 Jazzy / `rmw_fastrtps_cpp`，自动选择隔离 `ROS_DOMAIN_ID=67`。Domain/log isolation checks、4 包构建和 prefix 检查通过；`colcon test-result --verbose` 汇总 243 tests、0 errors、0 failures、0 skipped。完整 Mock runtime smoke 通过：五段 velocity graph 端点稳定且授权 publisher `/cmd_vel_authority`、Mock sink publisher `/mock_motion_safety_gate` 均唯一；三个连续 NavigateToPose 成功；cancel、1.5s deadline、BT recovery failure 均验证 10 个连续零速 Odometry 样本；输入诊断和 PointCloud2 fault injection 通过；Mock Safety Gate fail-closed、健康转发、stale/恢复/timeout 通过；安全 wrapper 与 Gateway reserve/bind/execute/success/cancel/revoke/zero-output 集成通过；PID-tree-scoped `controller_server` 退出返回 ABORTED 且 10 个连续零速样本。最终 runner 输出 `M1 local validation result: PASS`。证据位于本机 `artifacts/m1-local/20261224T123512Z/`，包括 report.md、run.log、environment.txt、ros2-doctor.txt。
22. **M0-004 初步许可证/来源审计已建立（2026-12-24）：** 新增 `docs/compliance/M0_LICENSE_PROVENANCE_AUDIT.md`。检查当前四个 ROS package 的 `package.xml` 均声明 `UNSPECIFIED`；新仓库根目录未发现 `LICENSE`/`NOTICE`，旧来源仓库固定快照 `17e9daa399afbd11eb74288f5cfa777d8c7c7944` 的既有审计也记录根 LICENSE 缺失。该结果只证明元数据/文件现状，不推定代码权属或许可证。M0-004 从待开始调整为进行中；不得自行添加猜测许可证，不得将来源不明代码作为可再分发产品发布。后续需要权利人明确授权/许可证选择、迁移文件逐项 source commit/path/blob SHA 映射、依赖版本与传递依赖盘点、SBOM/NOTICE 和发布策略。
24. **M0-004 直接依赖静态盘点已建立（2026-12-24）：** 新增 `docs/compliance/M0_DEPENDENCY_INVENTORY.md`，逐包记录四个 ROS package 的直接声明依赖、manifest blob SHA、依赖类别及当前证据边界；明确该清单不等于目标 VM 实际安装清单或完整传递依赖 SBOM。附目标 Ubuntu 24.04 / ROS 2 Jazzy VM 的只读采集步骤和后续 SPDX/CycloneDX 生成验收流程。M0-004 仍为进行中，需在目标 VM 执行采集并完成版本归因、SBOM、NOTICE 与权属确认。\n\n23. **M0-007 场景与危险分析基线已建立（2026-12-24）：** 新增 `docs/safety/M0_SCENARIO_AND_HAZARD_BASELINE.md`，把单机四足、受限边界、近似平坦场地、地图导航、基础障碍避让/停止、任务取消和人工接管作为MVP场景；明确排除楼梯、台阶、碎石/泥地、攀爬、悬崖/负障碍安全保证、开放公共区域无人值守及原厂伺服/步态开发。列出10项危险事件、软件检测响应与必须依赖的外部保护，并明确速度/加速度/停止距离/坡度/footprint/定位门限/E-stop/watchdog等参数不得猜测。M0-007仍为进行中，须待实际场地、设备参数来源和责任人评审后关闭。
21. **M1-014 最终评审通过（Mock 软件范围）：** `docs/validation/M1_GATE_REVIEW.md` 已更新为 M1 MOCK SOFTWARE GATE PASSED。M1-001~M1-014 的 Mock 软件验收闭环完成；M1 Gate 不构成实机、HIL、动力学或安全认证。M0 的目标硬件/SKU、固件/SDK、传感器/计算配置、许可证权属和现场风险/安全限制仍需证据闭环。不得因 M1 PASS 自动开始 M2/M3或启用真实运动 sink。

**M0-004 目标 VM 基础依赖环境快照已采集（2026-12-24）：** 用户在 commit `c55347539e76c9b7bbfee47007a37a784c74fcae` 的 Ubuntu 24.04.5 / ROS 2 Jazzy VM 上生成 dpkg inventory（3,633 行）、Python inventory（376 项，JSON 有效）、4 个 Colcon workspace package 清单、rosdep key 清单（`python3`、`python3-pytest`）及工具链版本记录；所有九个采集文件均提供 SHA256。pip 扫描发现 `pybind11-2.11.1.dist-info` 在 Python 3.12 专属路径下仅含 INSTALLER；dpkg 文件清单同时列出 `/usr/lib/python3/dist-packages` 下完整 dist-info。`dpkg -V python3-pybind11` 无校验差异，apt Installed/Candidate 均为 2.11.1-2，Python 模块正常导入且版本 2.11.1。当前归类为发行版包双路径布局触发的 pip 扫描告警，不认定为包损坏，不重装或手工修改系统文件。Colcon 的 `log/latest_list` 与 `log/latest_version-check` 已确认是自动生成符号链接，并对这两个精确路径增加 ignore 规则。RMW_IMPLEMENTATION 为 unset。摘要及哈希记录在 `docs/compliance/M0_VM_DEPENDENCY_SNAPSHOT_2026-12-24.md`。该快照不是项目 SBOM；依赖归因、传递闭包、SBOM、NOTICE 和权属确认仍未完成。

**当前不允许事项：** 不得启用真实运动 sink，不得把 Mock 模拟器的 Odometry/TF/Scan 用于真实机器人；M1 PASS 仅表示软件 Mock Gate 通过，不代表完整 MVP 已完成、实机已验证或获得真实运动授权。

- M0-004 依赖审计补充：36 个 rosdep 解析出的 APT 包均为 installed；已核查 `python3` rosdep key 在 Ubuntu/Debian 映射到 `python3-dev`，但源码只据此确认需要 Python 解释器运行时，尚无证据证明需要 Python C 开发头文件。两个 manifest 的 `exec_depend python3` 暂时保留，待发布依赖策略审查；上游规则 `master` 尚未固定到不可变 commit。

- M0-004 依赖规则证据补充：目标 VM 的 rosdep `python.yaml` 可变 master 文件与固定上游 commit `de2217b88638f7beb1e0758df07def9bceae1d83` 文件逐字节 MATCH，SHA256 `4052ed055e35b30104be5a1c4a8f4aa581acd381d045f3d3528f8d82caa4a4bf`；固定规则确认 Ubuntu/Debian 的 `python3` key 映射到 `python3-dev`。原始 YAML 保留在 VM 本地 artifacts，不上传公共仓库。

- M0-004 来源归因初始盘点：目标 VM 采集到 90 个 Git 跟踪文件及文件类型分布；早期提交主题已初步记录。逐文件作者/来源/许可证仍未确认，不得据此宣称来源清晰或可分发。

- M0-004 Git来源元数据初步盘点：90个跟踪文件均有首次添加提交记录，Git author均为`rexyll`；跟踪路径未发现常见LICENSE/COPYING/NOTICE/AUTHORS/COPYRIGHT文件名。该证据不等同于作者/权利人证明，仍需与旧仓库和第三方来源比对。

- M0-004 旧仓库迁移源核验：在`robdog_nav2@17e9daa399afbd11eb74288f5cfa777d8c7c7944`固定快照的`src`子树中核实17个迁移源文件路径及blob SHA与迁移记录一致（8个core、6个安全测试、3个输入诊断文件）。旧仓库无统一许可证声明，权属/再分发授权仍待确认。
