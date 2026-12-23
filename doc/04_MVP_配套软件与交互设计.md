# MVP 配套软件与交互设计

- 文档版本：0.1
- 目标：用尽可能少的应用完成开发、部署、操作和故障排查
- 原则：先使用成熟工具完成闭环，再投入开发完整桌面端/云端产品

## 1. MVP需要哪些软件

第一阶段不需要一次性开发大型 Web Fleet 平台、Android App、任务流程设计器和云端 SaaS。建议按以下最小组合实现：

| 软件 | MVP是否必须 | 首版方案 | 主要用户 |
|---|---|---|---|
| 机器人端 Navigation Runtime | 必须 | ROS 2 Jazzy packages + Nav2 | 系统本身 |
| RViz2 开发/部署工具 | 必须 | RViz2 + 自定义配置 | 开发/部署工程师 |
| ROS 2 CLI/rosbag工具 | 必须 | ros2 topic/action/service、rosbag2、tf2_tools | 开发工程师 |
| 轻量操作端 | 建议P1 | 本地 Web UI 或桌面 UI | 现场操作员 |
| 地图编辑器 | MVP可用现有工具 | RViz2 + map_saver_cli + YAML | 部署工程师 |
| 完整远程运维平台 | 暂缓 | 后续 Web 平台 | 运维人员 |
| Android/iOS App | 暂缓 | 后续 | 操作员 |
| Mission Designer | 暂缓 | 后续行为树/工作流编辑器 | 业务集成商 |
| Fleet Manager | 暂缓 | 后续多机调度 | 企业客户 |

## 2. 软件一：机器人端 Navigation Runtime

必须提供的能力：
- 启动传感器、定位和 Nav2；
- 管理生命周期节点；
- 输入质量和 TF 监控；
- 接收导航目标和取消请求；
- 命令仲裁、限速、碰撞监控；
- 机器人状态和故障码发布；
- 记录必要日志和 rosbag；
- 失效时关闭运动命令门。

机器人端必须在没有 Web UI、没有 Wi-Fi/5G、没有云端服务时具备安全停止能力。

## 3. 软件二：RViz2 开发与部署工具

第一版不从头开发地图软件，先利用 RViz2 配置：
- Map display；
- TF display；
- RobotModel；
- Odometry/Pose；
- LaserScan/PointCloud2；
- Global/Local Costmap；
- Path；
- Navigation Goal；
- ParticleCloud（使用 AMCL 时）。

应提供项目自有的 `rviz/navigation.rviz` 配置文件，让工程师启动后即可看到完整导航链路。

部署工程师通过已验证的 map server/SLAM 工具创建地图；使用 Nav2 map saver 保存地图及 YAML。最初不需要自研复杂三维地图编辑器。

### RViz2操作步骤（初版）

1. 启动项目 bringup；
2. 加载 RViz2 配置；
3. 检查 TF、地图和机器人模型；
4. 检查传感器观测和 Costmap；
5. 使用 2D Goal Pose 或导航面板指定目标；
6. 在 Path/Costmap 中查看规划结果；
7. 通过 Action/命令面板取消或暂停任务；
8. 故障时查看 `/diagnostics` 和 rosbag。

RViz2适合作为工程师工具，不应直接当作最终客户操作产品。

## 4. 软件三：轻量操作端（建议P1）

建议先做本地部署的 Web 应用（可在机器人本机或同一局域网内运行），不要一开始设计多租户云平台。

### 4.1 页面组成

| 页面 | 主要显示 | 用户操作 |
|---|---|---|
| 机器人总览 | 连接状态、电量、运行模式、定位状态、急停状态 | 连接/断开 |
| 地图导航 | 2D地图、机器人位置、航迹、规划路线、目标点 | 设置目标、暂停、继续、取消 |
| 遥操作 | 机器人状态、速度和模式 | 摇杆控制、停止、deadman |
| 传感器 | LiDAR/IMU/里程计更新率、时间戳、数据年龄 | 开启录包、查看健康 |
| 诊断 | 告警、错误码、TF、输入超时、控制器状态 | 确认/导出诊断 |
| 配置 | 机器人型号、地图、导航参数版本 | 只允许授权人员修改/发布 |

### 4.2 关键交互约束

- UI不得直接发布到厂商原始运动 SDK topic；
- 所有自主/人工控制都必须经 Command Coordinator 和 Motion Safety Gate；
- 摇杆必须采用 deadman：松开后立即撤销手动控制租约；
- UI显示“已下发”与“机器人已执行/已停止”必须区分；
- 命令取消后要显示本体确认状态，而不仅是客户端按钮变灰；
- 网络断开必须提示并让机器人端按本地安全策略运行；
- 急停按钮应显示真实硬件/控制器反馈；UI急停不能替代实体急停按钮。

### 4.3 通信架构

建议：
- Web UI -> 本地 Operation API -> ROS 2 Action/Service；
- 状态通过 WebSocket/SSE 推送；
- 视频用 WebRTC（P1）；
- ROS 2 DDS 不直接暴露到公网；
- 操作 API 必须做身份验证、角色授权、命令租约、审计日志和速率限制。

可以评估 rosbridge_suite 作为研发快速原型，但生产网络应限制访问面。对控制安全有要求的命令建议走项目自有 typed API，而非把任意 ROS topic 发布权限开放给浏览器。

## 5. 软件四：地图部署工具

MVP使用：
- `nav2_map_server` 加载栅格地图；
- `nav2_map_saver_cli` 保存地图；
- RViz2 标记航点/目标点；
- YAML配置文件管理 frame、地图分辨率、原点、障碍代价和站点标识；
- Git仅保存小型文本配置和必要测试地图；真实大地图/点云/rosbag按数据制品策略保存。

P1再开发独立地图编辑器，支持：
- 地图校正；
- 禁行区/限速区；
- 充电点/等待点；
- 航点和路线；
- 地图版本发布/回滚。

## 6. 开发、部署和运行模式

### Development
- 完整 ROS 2 graph；
- RViz2、ros2 CLI、rosbag；
- Mock/仿真默认启用，真实运动 sink 禁用。

### Field Setup
- 真实传感器、真实定位；
- 在运动 sink 禁用状态下验证地图、TF、Costmap和规划；
- 只有全部输入 Gate 通过后进入受控运动测试。

### Operation
- Robot Runtime 本地运行；
- 操作端只发 Action/受限控制命令；
- 本体安全链独立；
- 有网络时同步数据，无网络时本地运行和缓存。

## 7. 不属于MVP的配套软件

- 多机集群调度；
- 云端机器人资产中心；
- SaaS租户/计费；
- 可视化行为树任务设计器；
- 工业巡检业务平台；
- AI仪表识别/热成像/异常分析；
- 自动充电站和 Docking；
- BIM/CAD数字孪生。

这些项目应在单机导航真实验收之后立项。
