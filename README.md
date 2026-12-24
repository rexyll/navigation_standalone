# Navigation Standalone

面向四足机器人（第一阶段）及后续人形机器人的独立自主导航软件项目。

## 项目目标

在最短研发路径下，交付一套可复现、可测试、可在单台机器狗上运行的最小自主导航闭环：

1. 接入可信的机器人位姿/里程计和 LiDAR 障碍观测；
2. 使用 ROS 2 Nav2 完成地图导航、路径规划、局部避障和目标取消；
3. 通过独立的命令安全链把导航意图转换为机器人厂商运动接口；
4. 提供 RViz2 开发调试能力和轻量操作端；
5. 对传感器、定位、TF、导航和运动命令链路进行健康监测。

第一阶段不追求完整工业级全地形能力。先限定为**单一机器人型号、单一传感器配置、受控平地环境、单机导航**。楼梯、碎石、泥地、攀爬、室内外无缝切换、多机调度和人形机器人控制均属于后续阶段。

## 当前仓库状态

- 默认分支：`main`
- 本仓库从空仓库初始化。
- 本次初始化首先建立产品需求、软件需求、总体设计、复用审计、交互软件和研发计划文档。
- 已按固定来源快照选择性迁移 Mock Nav2 软件骨架和 ROS-independent 命令安全核心；每个迁移模块记录源路径、blob SHA 和测试来源。真实本体 Adapter、传感器定位和运动执行链尚未完成。

## 首要技术基础

主要参考：[rexyll/robdog_nav2，nav 分支](https://github.com/rexyll/robdog_nav2/tree/nav)

本次审计固定到源码快照：

- Branch：`nav`
- Commit：`17e9daa399afbd11eb74288f5cfa777d8c7c7944`
- Commit date：2026-12-22
- 说明：该仓库具有 Nav2 mock bringup、命令仲裁、Action Gateway、输入健康监控、Lite3 mock bridge、GNSS/时间同步和 Point-LIO 构建研究；但真实 Lite3 运动执行、真实 MID-360 定位和机器人端到端导航尚未通过实机验收。

## 快速启动（Mock 软件仿真）

当前仓库已增加 ROS 2 Jazzy 的软件仿真导航骨架。它使用合成里程计、LaserScan 和静态 Mock 地图，不连接任何实体机器狗或厂商 SDK。

```bash
source /opt/ros/jazzy/setup.bash
cd navigation_standalone
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y
colcon build --symlink-install
source install/setup.bash
ros2 launch navigation_standalone_bringup mock_nav2.launch.py start_rviz:=true
```

目标点可在 RViz2 中使用 Nav2 Goal 工具下发。Nav2 命令最终只发布至 `/mock/cmd_vel`，由 Mock Simulator 消费。构建后也可运行 `bash scripts/smoke_test_mock_nav2.sh` 做无头导航到达冒烟测试。

详细说明：[Gate 1 Mock 导航软件基线](doc/08_Gate1_Mock导航软件基线.md)。

**注意：** Mock 模型采用差速底盘运动学，不代表真实机器狗四足运动能力。真实运动适配、定位和安全链尚未完成。

## 文档

从 [doc/README.md](doc/README.md) 开始阅读。

| 文档 | 内容 |
|---|---|
| [PRD 产品需求](doc/00_PRD_产品需求说明书.md) | 产品定位、MVP边界、用户场景、产品指标 |
| [SRS 软件需求](doc/01_SRS_软件需求规格说明书.md) | 功能/非功能需求、ROS接口、异常和安全约束 |
| [HLD 软件总体设计](doc/02_HLD_软件总体设计说明书.md) | 分层架构、模块、数据流、TF和部署设计 |
| [代码复用审计](doc/03_robdog_nav2_nav_代码复用审计.md) | 对现有分支逐模块评估直接复用、改造和禁止复用项 |
| [交互软件设计](doc/04_MVP_配套软件与交互设计.md) | RViz2、轻量操作端和部署配置工具 |
| [MVP实施计划](doc/05_MVP_实施任务与验收计划.md) | 任务顺序、阶段门禁、测试及验收条件 |
| [扩展路线](doc/06_商业化与人形机器人扩展.md) | 商业版和人形机器人复用边界 |
| [参考资料与决策](doc/07_参考资料与技术决策.md) | 固定版本、外部资料、风险和待确认事项 |
| [Gate 1 Mock 基线](doc/08_Gate1_Mock导航软件基线.md) | Mock导航软件启动、数据流和验证边界 |
| [命令安全核心迁移记录](doc/09_命令安全核心迁移记录.md) | 旧仓库安全核心迁移、来源SHA和回归测试 |
| [输入健康监控迁移记录](doc/10_输入健康监控迁移记录.md) | Odometry、LaserScan、TF只读诊断与待扩展项 |

## 推荐的第一条可运行链路

```text
LiDAR + IMU + Robot Odometry
             |
     Sensor / State Adapter
             |
   Localization + TF Authority
             |
       Nav2 Costmaps
             |
 Global Planner + Local Controller
             |
       Command Coordinator
             |
    Velocity Smoother / Collision Monitor
             |
  Motion Safety Gate + Quadruped Command Adapter (disabled until vendor gate)
             |
       Vendor Motion Controller
```

在真实运动接口、安全停止链和厂商控制状态机通过验证之前，机器人命令输出必须保持禁用。仿真/Mock 数据不得冒充真实传感器或定位结果。

## 当前阶段状态与优先级

- **M1 Mock 软件 Gate：已通过（2026-12-24）**。目标 Ubuntu 24.04 / ROS 2 Jazzy VM 完整验证通过，243 项测试通过；该结果只证明 Mock 软件闭环，不代表真实传感器、四足动力学、实机安全或真实运动验证。
- **当前执行阶段：M0 工程基线收尾**。M0-004 许可证/代码权属审计、M0-005/006 目标硬件与传感器冻结、M0-007 场景与危险分析仍未全部关闭。
- **下一优先级：**
  1. 完成迁移文件逐项来源/权属清单、第三方依赖盘点、SBOM 和 NOTICE；
  2. 由用户/设备权利人确认目标机器狗型号/SKU、固件与 SDK 版本；
  3. 冻结 LiDAR/IMU、机载计算、供电、网络和 ROS 版本；
  4. 结合真实场地和厂商资料，确认运动边界、速度/加速度/停止距离、急停和 watchdog 责任；
  5. M0 Gate 单独评审通过后，才制定并授权 M2 真实传感器只读采集计划。
- **禁止事项：** 不得因 M1 PASS 自动进入 M2/M3；不得加载真实运动 Adapter、启用 real motion sink 或向本体发送运动命令。

## 研发约束

- 默认只在 `main` 分支开发；除非用户明确要求，不创建分支。
- 不把 Mock、仿真或 CI 构建成功描述为实机验证通过。
- 不未经验证把 Nav2 `cmd_vel` 直接映射到厂商内部控制话题。
- 任何传感器/定位输入必须定义时间戳、frame、单位、QoS、协方差/质量和过期行为。
- 安全停止、硬件急停和底层 watchdog 必须独立于导航主进程。
- 第三方代码迁移必须保留版权/许可证/NOTICE，并建立来源清单。
