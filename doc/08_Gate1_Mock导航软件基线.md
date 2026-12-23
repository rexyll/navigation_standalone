# Gate 1 — Mock Nav2 导航软件基线

- 文档版本：0.1
- 日期：2026-12-23
- 状态：代码骨架已提交；GitHub Actions 构建/测试正在验证
- 范围：单机、平面、差速运动学 Mock；不代表四足实机能力

## 1. 本轮实现目标

在没有机器狗、传感器和运动 SDK 的情况下，先建立可以独立构建、启动、显示地图、发送目标点并在软件模拟器中运行的 Nav2 闭环。

当前模拟条件：
- 静态二维地图；
- 固定的 `map -> odom` identity transform；
- 模拟器发布合成 `/odom`、`/scan` 和 `odom -> base_link`；
- Nav2 负责规划和局部控制；
- Velocity Smoother 与 Collision Monitor 构成软件命令处理链；
- 模拟器仅订阅 `/mock/cmd_vel`；
- 只读监控发布 `/diagnostics/navigation_input`，不发布 TF 或 cmd_vel；
- 不启动真实硬件驱动、Lite3 SDK、真实 LIO、GNSS、双目或厂商运动接口。

## 2. 新增包和关键文件

```text
src/
├── navigation_standalone_description/
│   ├── package.xml
│   ├── CMakeLists.txt
│   ├── launch/description.launch.py
│   └── urdf/mock_quadruped.urdf.xacro
└── navigation_standalone_bringup/
    ├── package.xml
    ├── CMakeLists.txt
    ├── launch/
    │   ├── mock_nav2.launch.py
    │   └── navigation_nodes.launch.py
    ├── config/
    │   ├── maps/
    │   │   ├── mock_site.yaml
    │   │   └── mock_site.pgm
    │   └── nav2/mock_nav2_params.yaml
    ├── rviz/mock_nav2.rviz
    ├── scripts/
    │   ├── mock_base_simulator.py
    │   └── mock_geometry.py
    └── test/test_mock_base_simulator.py
```

另外已新增 `navigation_standalone_safety_core`（命令安全纯逻辑库）和 `navigation_standalone_diagnostics`（只读输入健康监控），以及 `.github/workflows/ros2-jazzy-ci.yml` 用于在 Ubuntu 24.04 / ROS 2 Jazzy 容器中构建并运行测试。

## 3. 运行时数据流

```text
Mock Base Simulator
  ├── /odom (nav_msgs/Odometry)
  ├── /scan (sensor_msgs/LaserScan)
  └── TF: odom -> base_link

Static Transform Publisher
  └── TF: map -> odom (identity; MOCK ONLY)

Nav2
  ├── Map Server -> /map
  ├── Global/Local Costmap
  ├── Planner / Controller / BT Navigator
  ├── Controller output -> cmd_vel_nav
  ├── Velocity Smoother -> /mock/cmd_vel_smoothed
  └── Collision Monitor -> /mock/cmd_vel

Mock Base Simulator
  └── subscribes ONLY to /mock/cmd_vel
```

命令链路中不存在对 `/cmd_vel` 或任何厂商内部控制 topic 的硬件发布者。后续添加真实机器人时，必须另外实现经过厂商接口与安全门禁确认的 Motion Adapter，不得把 Mock 命令 topic 重新映射到本体 SDK。

## 4. 构建和运行

### 4.1 环境依赖

当前目标基线：
- Ubuntu 24.04；
- ROS 2 Jazzy；
- Nav2 Jazzy；
- colcon；
- RViz2；
- xacro 和 robot_state_publisher。

安装依赖（实际包依赖以 rosdep 和 CI 检查为准）：

```bash
sudo apt update
sudo apt install -y \
  ros-jazzy-navigation2 \
  ros-jazzy-nav2-bringup \
  ros-jazzy-rviz2 \
  ros-jazzy-robot-state-publisher \
  ros-jazzy-xacro \
  python3-colcon-common-extensions \
  python3-rosdep
```

### 4.2 构建

```bash
source /opt/ros/jazzy/setup.bash
cd navigation_standalone

rosdep update
rosdep install --from-paths src --ignore-src --rosdistro jazzy -r -y

colcon build --symlink-install
source install/setup.bash

colcon test --event-handlers console_direct+
colcon test-result --verbose
```

### 4.3 启动软件仿真

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash

ros2 launch navigation_standalone_bringup mock_nav2.launch.py start_rviz:=true
```

若在无图形界面的机器上运行：

```bash
ros2 launch navigation_standalone_bringup mock_nav2.launch.py start_rviz:=false
```

RViz 中使用 Nav2 Goal/2D Goal Pose 工具设置目标点。Mock 初始位姿大约在 `(-1.5, 0.0)`，地图中部有一处矩形障碍。模拟器模型为差速底盘，线速度和角速度有限幅。

### 4.4 检查 ROS graph

```bash
ros2 topic list
ros2 topic echo /odom
ros2 topic echo /scan
ros2 topic echo /diagnostics/navigation_input
ros2 topic echo /mock/cmd_vel
ros2 action list
ros2 run tf2_tools view_frames
```

可在已构建的 ROS 2 Jazzy 工作区中执行自动化无头冒烟测试（会启动 Mock 栈并向模拟器发送导航目标）：

```bash
bash scripts/smoke_test_mock_nav2.sh
```

该脚本只对 Mock Simulator 发送目标；不会连接真实机器狗。

重点观察：
- `/map`；
- `/odom`；
- `/scan`；
- `/plan`；
- `/local_costmap/costmap`；
- `/global_costmap/costmap`；
- `/mock/cmd_vel_nav`；
- `/mock/cmd_vel_smoothed`；
- `/mock/cmd_vel`；
- `map -> odom -> base_link`。

## 5. 本轮完成与尚未完成

### 已提交代码

- Mock quadruped description fixture；
- Mock base simulator；
- 模拟二维 ray casting；
- Mock occupancy map；
- Nav2 planner/controller/BT/costmap launch；
- Velocity Smoother 和 Collision Monitor 命令链；
- RViz 配置；
- Mock ray casting unit tests；
- ROS 2 Jazzy GitHub Actions workflow。

### 尚未验证

- 当前最新工作流是否成功完成 runtime smoke test；
- RViz 配置是否在实际桌面环境正常显示；
- 手动在目标 ROS 2 Jazzy VM/桌面重复运行导航目标；
- 障碍物绕行是否在当前模拟地图中稳定；
- 取消目标时命令链是否立即归零；
- 该软件闭环尚未在本地 ROS 2 Jazzy 环境实际运行。

## 6. 不能从本 Mock 推断的能力

该 Demo 使用差速底盘模型，并非真实四足运动学/动力学模型。以下内容均未覆盖：
- 四足步态、足端落点、机身俯仰/横滚；
- 真实 LiDAR 点云；
- LIO/SLAM 和真实地图定位；
- GNSS/RTK；
- 真实动态障碍跟踪；
- 高程/可通行性地图；
- 台阶、楼梯和崎岖地形；
- Lite3 本体 SDK 和真实运动控制；
- 硬件 E-stop、驱动安全和本体 watchdog。

因此本阶段最多证明 Nav2 软件链、模拟器和 ROS graph 的集成，不可作为实机安全或商业性能证明。

## 7. 下一步 Gate 1 工作

1. 确认 CI build/test/runtime smoke 全部通过；
2. 在 ROS 2 Jazzy 环境启动 Mock Bringup 并提交运行日志；
3. 完成 NavigateToPose 取消、失败和 input stale 故障注入测试；
4. 将已迁移的 Action Gateway/Command Coordinator/Arbiter纯逻辑核心接入 ROS wrappers；
5. 将输入诊断扩展到 PointCloud2/Livox CustomMsg；
6. 建立更严格的 Topic/TF contract test；
7. Gate 1 通过后进入真实传感器和定位适配工作。
