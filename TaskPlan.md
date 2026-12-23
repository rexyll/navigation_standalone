# Navigation Standalone — TaskPlan

- 项目：机器狗最小可用自主导航系统
- 当前分支：`main`
- 计划版本：0.1
- 更新时间：2026-12-23
- 总体目标：先完成单台机器狗、受控平地、单一硬件配置的自主导航闭环；再扩展商业能力和人形机器人适配。

## Guide（研发执行指南）

1. 先阅读 `doc/README.md`、PRD、SRS、HLD和代码复用审计。
2. 优先复用 `rexyll/robdog_nav2` 中经过审计的纯逻辑模块、测试和 Mock bringup。
3. 迁移模块时记录源仓库路径、固定 commit、许可证、修改内容及测试证据。
4. 先通过 Mock/仿真闭环，再接真实传感器、定位，最后接真实运动命令。
5. 所有导航输入必须明确时间戳、frame、单位、QoS、协方差/质量和过期行为。
6. 所有运动命令必须经过仲裁、限幅、碰撞监控、Motion Safety Gate 和厂商 Adapter。
7. 每个阶段通过自己的验收 Gate 后才能进入下一阶段。

## Limit（严格限制）

1. 未获得厂商确认和安全评审前，不得将 Nav2 `cmd_vel` 直接映射到厂商内部命令 topic。
2. 不得把 Mock Odometry、Mock TF、模拟 LaserScan 或 CI 通过结果描述为实机定位/导航通过。
3. 不得同时让多个节点发布同一条权威 TF。
4. 不得用零协方差表示未知或未估计的不确定度。
5. 不得在缺少本体 E-stop、watchdog 和安全停止证据时开放真实运动 sink。
6. 不得把整个 `robdog_nav2` 仓库无差别复制进来；只迁移明确需要的代码。
7. 不得未经许可证和版权核验复制或分发第三方/厂商 SDK、二进制、固件、数据集和模型。
8. 不得在 MVP 阶段承诺楼梯、攀爬、跳跃、负障碍、泥地/碎石等全地形能力。

## 阶段总览

| ID | 阶段 | 状态 | 完成标准 |
|---|---|---|---|
| G0 | 仓库初始化、PRD/SRS/HLD、源码复用审计 | **已完成** | 仓库和基线文档已提交 |
| G1 | Mock Nav2闭环与新仓库CI | 进行中 | Mock包、地图、参数、RViz、命令安全核心和输入诊断包已提交；需完成CI/实际启动/导航和取消验收 |
| G2 | 真实传感器、TF和定位输入 | 待开始 | 真实数据合同、时间和外参通过验证 |
| G3 | 本体只读状态与安全运动Adapter | 待开始 | 厂商接口、E-stop、watchdog和台架Gate通过 |
| G4 | 封闭场地单机导航闭环 | 待开始 | 重复实机导航和故障注入验收 |
| G5 | 操作端、部署和交付封装 | 待开始 | 操作/运维软件和文档可交付 |
| G6 | 商业版和多品牌适配 | 暂缓 | MVP稳定后单独立项 |
| G7 | 人形机器人扩展 | 暂缓 | 导航平台稳定后新增双足运动 Adapter |

## G0 已完成任务

- [x] 确认 `navigation_standalone` 为初始空仓库、默认分支 `main`、当前连接账号有写权限。
- [x] 创建仓库首页 `README.md`。
- [x] 创建 `.gitignore`。
- [x] 创建 `doc/` 文档索引。
- [x] 写入 PRD、SRS、HLD。
- [x] 审计 `robdog_nav2/nav` 的目录、核心 launch、mock、bridge、localization、参数和专题文档。
- [x] 写入代码复用报告。
- [x] 写入配套软件/交互设计、MVP任务验收计划、商业化/人形扩展和参考决策。
- [x] 建立本任务台账。

## G1 已提交工作

- [x] 创建 ROS 2 source workspace package 结构。
- [x] 锁定 ROS 2 Jazzy / Ubuntu 24.04 CI 容器。
- [x] 新建 Mock robot description fixture、Mock Base Simulator、Mock地图、Nav2参数和RViz配置。
- [x] 新建 Mock Nav2 launch 和 Nav2 Velocity Smoother / Collision Monitor remap。
- [x] 迁移 ROS-independent Action Gateway、Command Coordinator、Protocol、Lease 和 CmdVel Arbiter cores。
- [x] 迁移上述安全核心的六组 regression test 文件。
- [x] 迁移 Odometry/LaserScan/TF 输入合同 core、只读 ROS monitor 和测试。
- [x] 在 Mock bringup 中启动 `/diagnostics/navigation_input`。
- [x] 建立 Gate 1、命令安全核心和输入诊断迁移文档。
- [x] 新增 headless Mock Nav2 runtime smoke test，检查 diagnostics fresh 和 NavigateToPose 成功。

## G1 下一步任务

1. 在 ROS 2 Jazzy GitHub Actions 中完成 clean build + colcon test + headless runtime smoke test。
2. 在真实 ROS 2 Jazzy VM/桌面执行 Mock bringup，验证 lifecycle、TF、map、costmap、Nav2 action。
3. 补充 NavigateToPose cancel、命令超时和 input stale 故障注入测试。
4. 将 Action Gateway、Command Coordinator、Arbiter ROS wrappers 接入新包，仍保持 Mock motion sink。
5. 将诊断状态接入受控的 Motion Safety Gate 原型；该 Gate 只管理 Mock命令，不接实体本体。
6. 扩展 PointCloud2/Livox CustomMsg 输入合同。
7. Gate 1 通过后再开始真实传感器和定位接入。

## 当前明确未完成

- 新仓库已有 Mock ROS 2 packages，但尚未确认 CI 通过；
- 尚未在本地 ROS 2 Jazzy 环境完成 build/run；
- 已增加 headless NavigateToPose runtime smoke test，但需等待 CI 结果并在真实 ROS 2 桌面环境复验；
- NavigateToPose cancel、命令超时和 input stale 故障注入尚未全部验收；
- 已迁移的命令安全核心和输入诊断测试尚未取得本轮 CI pass 证据；
- Action Gateway、Command Coordinator/Arbiter 的纯逻辑核心已迁移，但 ROS wrappers 和 Nav2实际命令接线尚未迁移；
- Input Contract Monitor 已迁移并接入 Mock bringup，但尚未扩展 PointCloud2/Livox CustomMsg；
- 尚未确认/采购/标定目标机器狗与传感器；
- 尚未完成真实 Lite3 odometry/运动接口确认；
- 尚未完成真实 MID-360、Point-LIO、Jetson Orin 实机验证；
- 尚未开放真实机器人运动命令。
