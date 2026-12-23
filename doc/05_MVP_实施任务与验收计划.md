# MVP 实施任务与验收计划

- 文档版本：0.1
- 当前状态：仓库和文档初始化完成；尚未执行新仓库代码迁移/构建
- 原则：按 Gate 推进；Gate 未通过不得跳到真实运动控制

## 1. 最快交付路线

将项目拆成五个阶段。先在软件层复现现有 Mock 导航，再接入真实传感器和定位，最后开放运动命令。

## 2. 阶段计划

### Gate 0 — 项目初始化与代码来源审计

任务：
- [x] 创建 `navigation_standalone` 仓库初始提交；
- [x] 建立 `doc/` 下 PRD、SRS、HLD、代码复用审计和研发计划；
- [x] 审计 `robdog_nav2/nav` 源码快照；
- [ ] 添加第三方依赖和许可证清单；
- [ ] 确认新仓库代码归属及后续许可证策略；
- [ ] 冻结首发机器狗型号、固件和传感器配置。

输出：
- 可审计代码迁移清单；
- 硬件配置表；
- 初版 SBOM/Third-party inventory；
- ADR：MVP运行环境和目标场景。

### Gate 1 — 软件仿真导航闭环（不连接真机）

任务：
1. 迁移/移植 `nav2_mock_bringup.launch.py`；
2. 迁移 Mock simulator、Mock map 和 RViz配置；
3. 迁移 Action Gateway core 与测试；
4. 迁移 Command Coordinator/Arbiter core 与测试；
5. 迁移 Navigation Input Contract Monitor；
6. 明确模拟器、Mock TF、真实 TF的隔离规则；
7. 建立新仓库 ROS 2 Jazzy build/CTest CI。

验收：
- Mock bringup可一条命令启动；
- RViz显示地图、机器人位姿、障碍和路径；
- NavigateToPose成功、超时、取消可重复测试；
- 静态障碍出现后可绕行或失败停止；
- 传感器/TF过期会进入诊断异常和motion-inhibited状态；
- 任何 Mock launch 都不连接真实厂商运动接口。

阶段结果：可以证明软件 Nav2 工作流和模块集成，不证明机器狗真实导航。

### Gate 2 — 真实传感器和可信定位输入

任务：
1. 确认实际 LiDAR/IMU 型号、固件、驱动版本和网络配置；
2. 接入 MID-360 ROS Driver 2（若本体配置使用该设备）；
3. 保留 Livox CustomMsg 原始逐点 offset_time 给 LIO；
4. 建立独立障碍 PointCloud2 预处理链；
5. 选择可信 `odom -> base_link` 来源；
6. 完成传感器外参和时间同步测量；
7. 建立独立真值/轨迹评估；
8. 增加输入健康和数据年龄诊断。

定位候选选择：
- 优先索取厂商可靠 legged odometry；
- 若没有可信里程计，验证 Point-LIO / 其他 LIO/VIO候选；
- 不能将没有 position/linear velocity/covariance 的 SDK字段拼成伪 Odometry；
- 不能把 Point-LIO CI build pass 等同实机定位通过。

验收：
- 真实 LiDAR/IMU rosbag可重复回放；
- 时间戳单位、逐点时间、时钟域、轴向、外参和 TF 已有记录；
- 定位输出连续且与独立真值比较达到项目冻结阈值；
- Odometry pose/twist covariance与输出语义一致；
- 目标平台资源、温度和长期稳定性符合项目要求。

### Gate 3 — 四足本体状态与运动 Adapter（先只读，后运动）

任务：
1. 厂商书面确认目标 Lite3 SKU/固件/SDK支持范围；
2. 只读接入 IMU、JointState、RobotStatus、电池和急停状态；
3. 审核单位、坐标轴、frame、时钟域、消息频率；
4. 创建 Mock vendor sink；
5. 实现速度限制、模式握手、命令序列号/会话、lease/timeout；
6. 确认厂商安全停止、控制权切换和物理 E-stop；
7. 建立台架测试和本体离地/受控低速测试程序。

阻断规则：
- 在没有确认命令 state machine、E-stop、watchdog 和安全停止路径前，不连接真实运动命令；
- 不允许把 `/cmd_vel` 直接 remap 到 `/rl_deploy/cmd_vel` 或其他厂商控制话题；
- 不允许未经确认地切换 stand/rl_control/SDK mode；
- 不能用 ROS 诊断节点替代硬件急停。

验收：
- 状态数据与厂商定义一致；
- SDK模式和控制权限切换有确认；
- 命令过期会被本体拒绝/安全停止；
- E-stop触发后命令链被禁用；
- 速度边界、运动状态和停止反馈均可观测；
- 由安全负责人批准封闭场地低速测试。

### Gate 4 — 单机真实导航闭环

任务：
- 在限定场地加载地图；
- 真实定位；
- 真实障碍输入；
- Nav2目标点导航；
- 静态障碍绕行；
- 导航取消和安全停止；
- 数据记录、轨迹分析、故障回放；
- 完成多轮重复运行和故障注入。

验收场景：
1. 开阔平地导航；
2. 直走、转弯和目标姿态调整；
3. 通道和窄门（若本体能力允许）；
4. 静态障碍；
5. 移动行人/障碍（低速受控）；
6. 定位退化；
7. LiDAR数据中断；
8. TF中断或过期；
9. Nav2节点退出；
10. 网络中断；
11. 低电量；
12. 远程取消和人工接管。

对于任何失败场景，系统必须进入可预测的安全状态。通过率、误差、停止距离、延迟和连续运行时间阈值应由实际硬件与风险评估确定。

### Gate 5 — 操作软件与交付封装

任务：
- RViz2配置完善；
- 轻量操作端；
- 参数/地图版本管理；
- 结构化日志、诊断导出和 rosbag；
- 一键部署脚本；
- 故障排查手册；
- 版本兼容矩阵和升级回滚策略。

## 3. MVP开发 backlog（建议执行顺序）

| 编号 | 工作项 | 优先级 | 依赖 | 交付 |
|---|---|---|---|---|
| MVP-001 | 创建 colcon workspace 和 CI | P0 | Gate 0 | 可构建骨架 |
| MVP-002 | Mock Nav2 bringup迁移 | P0 | MVP-001 | Mock可启动 |
| MVP-003 | Mock场景、RViz和地图 | P0 | MVP-002 | 可视化导航 |
| MVP-004 | Action Gateway core + tests | P0 | MVP-001 | 导航动作入口 |
| MVP-005 | Command Coordinator/Arbiter迁移 | P0 | MVP-001 | 控制权与租约 |
| MVP-006 | Input Contract Monitor迁移 | P0 | MVP-001 | 输入健康诊断 |
| MVP-007 | 真实机器人描述和TF树 | P0 | 硬件冻结 | 真实frame模型 |
| MVP-008 | MID-360/IMU接入 | P0 | 硬件冻结 | 传感器数据 |
| MVP-009 | 定位来源选择和适配 | P0 | MVP-008/厂商接口 | 可信Odometry |
| MVP-010 | PointCloud2障碍预处理 | P0 | MVP-008 | Nav2观测 |
| MVP-011 | Nav2实机参数 | P0 | MVP-007~010 | 实机导航配置 |
| MVP-012 | Lite3只读桥接 | P0 | 厂商SDK确认 | 本体状态 |
| MVP-013 | Motion Adapter/Mock sink | P0 | MVP-005/012 | 安全运动接口 |
| MVP-014 | E-stop/watchdog/command Gate | P0 | 厂商接口 | 运动许可 |
| MVP-015 | 封闭场地导航验证 | P0 | Gate 1~4 | 端到端证据 |
| MVP-016 | 操作端Web UI | P1 | MVP-015 | 操作界面 |
| MVP-017 | GNSS/RTK支持 | P1 | 户外MVP决定 | 全局户外定位 |
| MVP-018 | 双目视觉 | P2 | LiDAR MVP不足 | 语义/补充深度 |

## 4. 阶段验收测试矩阵

| ID | 测试 | 方法 | 通过条件 |
|---|---|---|---|
| T-001 | 依赖和构建 | clean workspace build | 所有目标包成功，版本可追溯 |
| T-002 | Mock启动 | launch测试 | 无真实设备时一键启动 |
| T-003 | NavigateToPose | Action test | goal反馈和结果符合状态机 |
| T-004 | Cancel | Action/命令链 test | 旧命令撤销，运动许可关闭 |
| T-005 | Obstacle | Mock/实测 | 绕行或安全停止 |
| T-006 | TF重复发布 | graph audit | 每个 child frame 唯一权威 |
| T-007 | Stale sensor | fault injection | 输入过期被发现并关闭运动门 |
| T-008 | NaN/Inf和frame错误 | unit/integration | 数据被拒绝并诊断 |
| T-009 | LIO输入时间 | bag audit | per-point time和IMU时钟语义正确 |
| T-010 | Odometry covariance | semantic test | 不存在未定义的零协方差假象 |
| T-011 | Command lease | integration test | lease过期命令不再输出 |
| T-012 | 网络中断 | fault injection | 远程命令失效，机器人本地执行安全策略 |
| T-013 | E-stop | 台架/本体 | 运动命令被物理安全链停止 |
| T-014 | 长时间运行 | soak test | 无不可接受内存/队列/温度/频率退化 |
| T-015 | 真机重复导航 | 封闭场地 | 达到项目冻结的成功率和误差门槛 |

## 5. 第一轮明确不做的事

- 不先做 Android App；
- 不先做云端 Fleet Manager；
- 不先做可视化行为树编辑器；
- 不先做全地形/楼梯算法；
- 不同时做室内 LiDAR SLAM、室外 RTK、双目 VIO 三种定位模式；
- 不接入真实运动命令，直到 Gate 3；
- 不在新仓库复制整个 `robdog_nav2`；
- 不把历史测试报告或 CI 成功当作当前新仓库测试通过。

## 6. 当前状态

| 项目 | 状态 |
|---|---|
| 目标仓库 `navigation_standalone` | 已初始化 |
| PRD/SRS/HLD/代码复用审计 | 已写入 `doc/` |
| 旧仓库静态审计 | 已完成初始基线 |
| 新仓库 workspace/CI | 未实施 |
| Mock Nav2代码迁移 | 未实施 |
| 真实硬件和本体SDK接入 | 未实施 |
| 真实定位和运动闭环 | 未实施 |
