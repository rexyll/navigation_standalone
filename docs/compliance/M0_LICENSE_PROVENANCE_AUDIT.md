# M0-004 代码来源、依赖与许可证初步审计

- 审计日期：2026-12-24
- 仓库：`rexyll/navigation_standalone`
- 审计分支：`main`
- 范围：当前已迁移的 ROS 2 软件包清单、package.xml 元数据、仓库根许可证文件状态、已记录的来源仓库快照，以及直接依赖静态盘点。
- 结论：**审计基线已建立；许可证/权属 Gate 尚未关闭。当前不得宣称项目可按某一开源许可证再分发。**

## 1. 当前仓库证据

以下四个 package manifest 均声明 `<license>UNSPECIFIED</license>`：

| ROS package | package.xml blob SHA | 声明许可证 | 结论 |
|---|---|---|---|
| `navigation_standalone_bringup` | `225b4c62c0cafb1d98476a1a58ddab976c5adadf` | UNSPECIFIED | 必须核实本仓库自有代码权属及每个复制/改写文件来源 |
| `navigation_standalone_safety_core` | `d2edae46d2cde7156d75b034807f59001ab48a93` | UNSPECIFIED | 迁移自旧仓库的安全核心必须逐文件关联源 commit/path/blob 和许可证 |
| `navigation_standalone_diagnostics` | `42663a0ea9398181c4680811ed59e5dffe0994f7` | UNSPECIFIED | 迁移的输入诊断代码必须保留逐文件来源与权属 |
| `navigation_standalone_description` | `22c98a8ac6dcac856d3c01decd64ab649483ae73` | UNSPECIFIED | 当前是非物理 demo fixture；仍需明确本仓库自有文件的许可证声明 |

> 注：以上 SHA 均为对应 package.xml 的 Git blob SHA；后续应由脚本自动导出并持续更新，避免人工登记误差。

仓库根目录 `LICENSE` 与 `NOTICE` 在本次 GitHub Contents 查询中均未找到。旧来源仓库 `rexyll/robdog_nav2` 的固定审计快照为 `17e9daa399afbd11eb74288f5cfa777d8c7c7944`；既有复用审计已指出其根目录缺少 LICENSE。该事实不等于所有文件都没有版权人，也不等于代码自动进入公有领域。

## 2. 已知代码来源与复用边界

- 来源仓库：`https://github.com/rexyll/robdog_nav2`
- 来源分支：`nav`
- 固定来源 commit：`17e9daa399afbd11eb74288f5cfa777d8c7c7944`
- 已有来源审计：`doc/03_robdog_nav2_nav_代码复用审计.md`
- 当前新仓库采用选择性迁移策略，不整体复制来源仓库。
- 已迁移的安全核心、Action Gateway、Coordinator、Authority、输入健康诊断等模块，必须以文件级 manifest 追踪源路径、源 blob SHA、目标路径、改动摘要、测试映射及许可证/权属证据。
- Point-LIO、Livox Driver、ROS 2/Nav2 等第三方项目只是候选依赖或资料来源；未实际纳入仓库的源码不应登记为已 vendored 代码。若后续引入，必须固定版本并单独审计其许可证、NOTICE、依赖传递链及再分发要求。

## 3. 当前可确认与不可确认事项

### 可确认
1. 当前已检查的四个 ROS package manifest 都将许可证标为 `UNSPECIFIED`。
2. 新仓库根目录未找到 `LICENSE` 和 `NOTICE` 文件。
3. 来源审计固定到上述旧仓库 commit，并已指出来源仓库根目录缺少 LICENSE。
4. 仓库当前有逐模块迁移审计文档，但这不能代替完整的逐文件来源与权属清单。\n5. 四个 package manifest 的直接声明依赖已静态盘点，详见 [M0_DEPENDENCY_INVENTORY.md](M0_DEPENDENCY_INVENTORY.md)；该盘点不包含目标 VM 实际安装版本和完整传递依赖。

### 尚不可确认
1. 新仓库原创代码的权利人/授权主体及用户希望采用的项目许可证。
2. 旧仓库迁移文件是否全部由用户独立创作，是否存在雇佣、委托、共同开发或第三方贡献。
3. 旧仓库中每个迁移文件是否具有独立版权声明、历史来源或第三方代码片段。
4. ROS 依赖及其传递依赖的完整版本、许可证和 NOTICE 义务；当前只有 manifest 直接声明依赖静态基线。
5. 是否允许将目标仓库公开发布、提供二进制发行包或商业分发。

## 4. 必须完成的后续工作

| ID | 工作 | 验收证据 |
|---|---|---|
| LIC-001 | 由权利人确认新仓库自有代码的权属及期望许可证 | 明确的书面决策；未确认前不添加猜测的 LICENSE |
| LIC-002 | 对所有已迁移文件生成来源映射 | source repo/commit/path/blob SHA、target path/blob SHA、改动摘要、测试映射 |
| LIC-003 | 审查旧仓库逐文件版权头、历史提交和贡献来源 | 无来源不明文件；不明确项隔离并禁用再分发 |
| LIC-004 | 导出所有 package.xml、CMake、Python requirements/系统依赖 | 已完成四个 package manifest 的直接依赖静态盘点（见 `M0_DEPENDENCY_INVENTORY.md`）；仍需目标 VM 环境快照、版本归因和传递依赖闭包 |
| LIC-005 | 生成 SPDX 或 CycloneDX SBOM，并核验许可证表达式 | 工具版本、输入锁定、报告文件和审查记录 |
| LIC-006 | 根据实际依赖生成 NOTICE/第三方声明 | 声明与实际分发内容逐项匹配 |
| LIC-007 | 定义发布策略 | 明确仅私有开发、公开源码、二进制分发或商业分发边界 |

## 5. 当前限制

- 本审计不是法律意见，也不是许可证兼容性认证。
- 不得把 `UNSPECIFIED` 自动替换为 MIT、Apache-2.0、BSD 或其他许可证。
- 不得因来源仓库由用户维护，就推定所有文件均无第三方权利负担。
- 在 LIC-001~LIC-007 完成前，不得将来源不明的迁移代码作为可再分发产品发布。
- 本任务不授权接入真实硬件、厂商 SDK 或真实运动控制。

## 6. 本轮结果

M0-004 保持“进行中”：初步审计范围、四个 package manifest 的直接依赖静态清单和已知风险已建立；权属、许可证选择、完整逐文件来源、目标环境依赖闭包、SBOM 与 NOTICE 仍未闭环。下一步在目标 Jazzy VM 采集环境快照并解析依赖，再由权利人确认项目许可证及发布范围。
