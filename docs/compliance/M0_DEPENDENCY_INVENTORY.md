# M0-004 直接依赖盘点与 SBOM 生成基线

- 日期：2026-12-24
- 仓库：`rexyll/navigation_standalone`
- 分支：`main`
- 范围：四个当前 ROS 2 package 的 `package.xml` 声明；不包含已安装系统包、Python 环境、ROS underlay、运行时动态加载库或完整传递依赖。
- 状态：**直接依赖静态盘点完成；环境解析、版本锁定、SBOM 与许可证核验未完成。**
- 关联审计：[M0_LICENSE_PROVENANCE_AUDIT.md](M0_LICENSE_PROVENANCE_AUDIT.md)

## 1. 输入证据

以下文件来自 main 分支本次读取结果：

| Package | Manifest | Blob SHA | Version | License field |
|---|---|---|---|---|
| navigation_standalone_bringup | `src/navigation_standalone_bringup/package.xml` | `225b4c62c0cafb1d98476a1a58ddab976c5adadf` | 0.1.0 | UNSPECIFIED |
| navigation_standalone_safety_core | `src/navigation_standalone_safety_core/package.xml` | `d2edae46d2cde7156d75b034807f59001ab48a93` | 0.1.0 | UNSPECIFIED |
| navigation_standalone_diagnostics | `src/navigation_standalone_diagnostics/package.xml` | `42663a0ea9398181c4680811ed59e5dffe0994f7` | 0.1.0 | UNSPECIFIED |
| navigation_standalone_description | `src/navigation_standalone_description/package.xml` | `22c98a8ac6dcac856d3c01decd64ab649483ae73` | 0.1.0 | UNSPECIFIED |

## 2. 按包记录的直接声明依赖

### 2.1 navigation_standalone_bringup

- Build tool: `ament_cmake`
- Exec dependencies:
  - `ament_index_python`
  - `launch`, `launch_ros`, `rclpy`
  - `geometry_msgs`, `std_msgs`, `nav_msgs`, `sensor_msgs`
  - `tf2_ros`, `diagnostic_msgs`, `action_msgs`, `lifecycle_msgs`
  - `nav2_msgs`, `nav2_map_server`, `nav2_lifecycle_manager`
  - `nav2_controller`, `nav2_smoother`, `nav2_planner`, `nav2_behaviors`
  - `nav2_bt_navigator`, `nav2_waypoint_follower`, `nav2_velocity_smoother`
  - `nav2_collision_monitor`, `nav2_costmap_2d`, `nav2_navfn_planner`
  - `dwb_core`, `dwb_critics`, `dwb_plugins`, `rviz2`
  - `navigation_standalone_description`
  - `navigation_standalone_diagnostics`
  - `navigation_standalone_safety_core`
- Test dependencies: `ament_cmake_pytest`, `python3-pytest`
- Note: `tf2_ros` appears twice in the manifest; remove duplication only in a separate reviewed cleanup, not as part of this inventory.

### 2.2 navigation_standalone_safety_core

- Build tool: `ament_cmake`
- Build dependency: `ament_cmake_python`
- Exec dependency: `python3`
- Test dependencies: `ament_cmake_pytest`, `python3-pytest`

### 2.3 navigation_standalone_diagnostics

- Build tool: `ament_cmake`
- Build dependency: `ament_cmake_python`
- Exec dependencies: `python3`, `rclpy`, `diagnostic_msgs`, `nav_msgs`, `sensor_msgs`, `tf2_ros`
- Test dependencies: `ament_cmake_pytest`, `python3-pytest`

### 2.4 navigation_standalone_description

- Build tool: `ament_cmake`
- Exec dependencies: `xacro`, `robot_state_publisher`, `launch`, `launch_ros`

## 3. 汇总与当前解释边界

- 以上是从四个 manifest 读取的直接声明，不是按安装环境解析后的依赖闭包。
- 包名/rosdep key 不一定等于 Ubuntu Debian 包名；必须通过目标 ROS 发行版对应的 rosdep 数据解析。
- 当前清单没有提供依赖版本、源仓库 commit、APT repository snapshot、Python wheel hash 或传递依赖许可证。
- `package.xml` 中的 `UNSPECIFIED` 是项目包自身的许可证元数据缺口，不应被依赖包许可证替代。
- 不能仅凭 CI 成功或 `rosdep install` 成功就宣称许可证审计/SBOM 已完成。

ROS 2 的依赖声明应完整，并按 build、build-export、exec、test 等用途正确区分。rosdep 根据 package manifest 中的 rosdep keys 解析平台包；因此，后续必须同时保存 manifest 输入和目标环境解析结果。

## 4. 目标 VM 的可复现采集步骤

在目标 Ubuntu 24.04 / ROS 2 Jazzy VM 的仓库根目录执行。以下步骤只读取环境，不启用真实运动：

```bash
set -Eeuo pipefail
cd ~/workspace/navigation_standalone

mkdir -p artifacts/m0/dependencies
date -u +%Y-%m-%dT%H:%M:%SZ | tee artifacts/m0/dependencies/captured_at_utc.txt
git rev-parse HEAD | tee artifacts/m0/dependencies/git_commit.txt
git status --short | tee artifacts/m0/dependencies/git_status.txt
find src -name package.xml -print0 | sort -z | xargs -0 sha256sum \
  | tee artifacts/m0/dependencies/package_manifest_sha256.txt
colcon list --base-paths src \
  | tee artifacts/m0/dependencies/colcon_packages.txt
rosdep keys --from-paths src --ignore-src --rosdistro jazzy \
  | sort -u | tee artifacts/m0/dependencies/rosdep_keys.txt
dpkg-query -W -f='${binary:Package}\t${Version}\t${source:Package}\n' \
  | sort | tee artifacts/m0/dependencies/dpkg_inventory.tsv
python3 -m pip list --format=json \
  > artifacts/m0/dependencies/python_packages.json
```

注意：
- `rosdep keys` 是声明 key 清单，不等于实际安装清单。
- `dpkg-query` 和 `pip list` 是环境快照；它们可能包含与本项目无关的软件，后续必须通过依赖关系和构建输入进行归因。
- 不要将完整 VM 环境快照直接宣称为项目 SBOM。
- 生成文件需审查是否包含私有索引、内部路径或敏感环境信息后再提交。
- 若命令缺失，先记录缺失工具及版本，不要静默跳过。

## 5. SBOM 生成与验收流程

1. 固定仓库 commit、ROS distro、Ubuntu image/digest、APT sources 状态和 Python interpreter。
2. 从 package manifests、CMake、Python packaging metadata、系统依赖及构建产物分别提取组件。
3. 解析直接/传递依赖，保留每个组件的来源、版本、包管理器标识和证据来源。
4. 选择 SPDX 或 CycloneDX 格式的生成器，记录生成器名称/版本/参数；不要假设当前环境已安装特定工具。
5. 对无法确定版本、来源或许可证的组件标记为 UNKNOWN/NOASSERTION，并进入人工复核队列；不得推测许可证。
6. 将 SBOM 与人工核验后的 NOTICE、来源映射和发布清单交叉检查。
7. 对相同 commit 和相同环境快照重复生成，比较差异并解释非确定性字段。

交付物建议：
- `artifacts/m0/dependencies/rosdep_keys.txt`
- `artifacts/m0/dependencies/dpkg_inventory.tsv`
- `artifacts/m0/dependencies/python_packages.json`
- `artifacts/m0/dependencies/sbom.spdx.json` 或 `sbom.cdx.json`
- `artifacts/m0/dependencies/sbom_generation_report.md`
- `artifacts/m0/dependencies/license_review.csv`

## 6. 下一步与关闭条件

| ID | 工作 | 状态 | 关闭证据 |
|---|---|---|---|
| DEP-AUD-001 | 四个 package manifest 直接依赖静态盘点 | 已完成 | 本文第 1、2 节及 manifest blob SHA |
| DEP-AUD-002 | 目标 VM 环境快照与 rosdep key 解析 | **基础快照已采集** | 目标 VM 3,633 行 dpkg、376 项 Python 包、4 个 workspace packages、2 个 rosdep keys；摘要和哈希见 `M0_VM_DEPENDENCY_SNAPSHOT_2026-12-24.md`；依赖归因仍待完成 |
| DEP-AUD-003 | 直接/传递依赖版本归因 | 待执行 | 组件级来源和版本清单 |
| DEP-AUD-004 | SPDX/CycloneDX SBOM 生成 | 待执行 | SBOM 文件、生成器版本和报告 |
| DEP-AUD-005 | 许可证表达式、NOTICE 和分发义务复核 | 待执行 | 人工审核记录与权利人确认 |

**当前结论：** 直接声明依赖已经形成静态基线，但 M0-004 仍保持进行中。没有目标 VM 环境采集、完整依赖闭包、SBOM 和权利人授权证据前，不得宣称供应链审计完成或允许再分发。


## 7. 目标 VM 基础环境快照（2026-12-24）

目标 VM 已执行本文件第 4 节的采集工作，并补充采集 dpkg 与 Python 包清单。基础结果如下：

- 捕获 commit：`c55347539e76c9b7bbfee47007a37a784c74fcae`。
- Ubuntu 24.04.5 LTS / ROS 2 Jazzy / Python 3.12.3 / pip 24.0 / rosdep 0.27.0。
- Colcon 识别 4 个 workspace packages；rosdep key 输出为 `python3`、`python3-pytest`。
- dpkg 清单 3,633 行；Python 包清单 376 项，JSON 解析通过。
- pip 对 `pybind11-2.11.1.dist-info` 发出缺少有效 `name` 元数据的告警；dpkg 确认 `INSTALLER` 由 `python3-pybind11` 管理，但目录缺少 `METADATA`；模块仍可按版本 2.11.1 导入。待执行 dpkg 完整性验证，不据此判定构建失败。
- `RMW_IMPLEMENTATION` 在采集时为 `unset`，不将其推断为某个具体 RMW。
- 摘要、文件哈希和完整限制见 [M0_VM_DEPENDENCY_SNAPSHOT_2026-12-24.md](M0_VM_DEPENDENCY_SNAPSHOT_2026-12-24.md)。

原始系统清单保留在目标 VM 的 `artifacts/m0/dependencies/`，未经审查不提交公共仓库。基础快照完成不等于依赖归因、传递依赖闭包或 SBOM 完成；DEP-AUD-003 至 DEP-AUD-005 仍待执行。


Colcon 本轮额外生成的 `log/latest_list` 与 `log/latest_version-check` 已确认是指向时间戳日志目录的符号链接，仓库对这两个精确路径增加了 ignore 规则；不忽略整个 `log/` 目录。


## 8. pybind11 环境告警归因补充

目标 VM 的 `python3-pybind11` 包校验未报告差异，apt Installed/Candidate 均为 `2.11.1-2`。dpkg 文件清单显示 `/usr/lib/python3/dist-packages` 下存在完整 dist-info，而 `/usr/lib/python3.12/dist-packages` 下的同名 dist-info 仅含 INSTALLER；Python 模块从前一路径正常导入，版本 2.11.1。当前将 pip warning 归类为系统包文件布局触发的环境扫描告警，不视为已证实的依赖损坏；不执行系统目录清理或重装。


## 9. 目标 VM ROS 包清单与 package.xml 二次核对（2026-12-24）

用户在恢复终端并确认 `main` 与 `origin/main` 同步、ROS 2 Jazzy 工作空间可加载后，补充执行了 ROS 包清单和四个项目包的 XML 导出：

- `ros2 pkg list` 输出共 429 行。
- 四个项目包均出现在该清单中，且 `ros2 pkg prefix` 均解析到当前工作空间的 `install/<package>`：
  - `navigation_standalone_bringup`
  - `navigation_standalone_description`
  - `navigation_standalone_diagnostics`
  - `navigation_standalone_safety_core`
- `project_package_xml.txt` 的原始内容已由用户回传；逐包声明与本文第 2 节一致，并与当前 `main` 分支对应 manifest 内容核对一致。当前 manifest blob SHA：
  - bringup: `225b4c62c0cafb1d98476a1a58ddab976c5adadf`
  - description: `22c98a8ac6dcac856d3c01decd64ab649483ae73`
  - diagnostics: `42663a0ea9398181c4680811ed59e5dffe0994f7`
  - safety_core: `d2edae46d2cde7156d75b034807f59001ab48a93`

**证据边界：** `captured_at_utc.txt` 和 `git_commit.txt` 是此前基础环境快照的元数据（12:45:47Z、commit `c55347539e76c9b7bbfee47007a37a784c74fcae`），而 `project_package_xml.txt` 与 `ros2_installed_packages.txt` 是终端恢复后追加生成的文件。追加采集时虽确认 `main` 与远端同步，但没有单独记录追加采集的时间戳和 `git rev-parse HEAD`；因此不得把旧元数据直接当作这两个新增文件的精确采集时间/commit 证明。已通过当前 main manifest blob SHA 对照确认四个项目包的声明内容一致。

**当前解释：** 429 行是该 VM 当时 ROS 2 package index 可见包名清单，不等于项目依赖闭包。四个 prefix 证明当前 overlay 中可发现对应安装包，不证明所有依赖版本、传递依赖来源、运行时动态库或许可证已核验。DEP-AUD-003 至 DEP-AUD-005 继续保持待执行。


## 10. rosdep 依赖检查退出码复核（2026-12-24）

在目标 VM 将 `main` fast-forward 同步至 `3b61fcb5e29bb1db4d1370a724405498ae64a4a4` 后，于 `2026-12-24T13:06:36Z` 重新记录四份 package manifest 文件 SHA256，并使用 Bash `PIPESTATUS[0]` 获取每条命令的真实退出码：

- `rosdep check --from-paths src --ignore-src --rosdistro jazzy`：输出 `All system dependencies have been satisfied`，退出码 0。
- `rosdep install --from-paths src --ignore-src --rosdistro jazzy --simulate`：无待安装项输出，退出码 0。
- `rosdep keys --from-paths src --ignore-src --rosdistro jazzy`：输出仍为 `python3`、`python3-pytest`，退出码 0。

本轮采集 HEAD 与 `origin/main` 均为 `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`。四份 manifest 的文件 SHA256 记录在 VM 本地 `artifacts/m0/dependencies/current_manifest_sha256.txt`；采集时间和 commit 分别记录在 `ros_package_capture_time_utc.txt`、`ros_package_capture_commit.txt`。

**解释边界：** 这确认 rosdep 对当前四份 manifest 的系统依赖检查通过，模拟安装没有待安装项；它不是 apt/dpkg/Python/ROS 的完整传递依赖闭包，不证明所有运行时动态库、插件、版本来源或许可证均已识别。M0-004 继续进行中。


## 11. rosdep APT 映射包安装状态核验（2026-12-24）

目标 VM 对 rosdep 解析得到的 36 个 APT 包执行逐项 `dpkg-query -W`。结果为 36 个包均返回 dpkg 状态 `installed`，未发现未安装或其他状态的软件包。状态清单保存在 VM 本地 `artifacts/m0/dependencies/resolved_apt_package_status.tsv`，SHA256 为 `91ca19097b9c2f0ed56420eac333a2d6f11ba43b0d736730452c01db4dc36c09`，采集时间 `2026-12-24T13:10:42Z`，仓库 HEAD `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`。

该结果仅证明 dpkg 数据库状态为 installed，不代表包文件完整性、运行时可用性或传递依赖闭包已完整审计。另需单独核实 `python3` rosdep key 解析为 `python3-dev` 的规则来源和适用条件。


## 12. `python3` 运行时声明与 rosdep 开发包映射（2026-12-24）

目标 VM 的 rosdep 规则来源为 `rosdep/python.yaml`。查询结果显示 Ubuntu/Debian 的 `python3` key 映射到 `python3-dev`；`python3-dev` key 在 Ubuntu 上也映射到同一包。仓库的 `navigation_standalone_safety_core` 和 `navigation_standalone_diagnostics` 均声明 `exec_depend python3`，代码中存在 Python 模块和以 `python3` 为解释器的脚本。

据此区分：项目需要 Python 解释器运行时；rosdep 当前规则解析出的 APT 开发包则是规则映射结果，不足以证明源码需要 Python C 开发头文件。现阶段保留正确表达运行时需求的 manifest 声明，不将其机械改成 `python3-dev`，也不删除。发布依赖策略审查时再评估是否采用更精确的平台表达。

规则来源 URL 指向上游可变的 `master`；本次 VM 哈希是 rosdep 查询输出文件的哈希，不是规则 YAML 的内容哈希。可复现审计仍需固定具体规则文件版本。


## 13. rosdep Python 规则固定版本与内容校验（2026-12-24）

目标 VM 下载 `ros/rosdistro` 的 `master/rosdep/python.yaml` 和固定 commit `de2217b88638f7beb1e0758df07def9bceae1d83` 对应文件。执行 `cmp -s` 得到 `MATCH`，两者 SHA256 均为 `4052ed055e35b30104be5a1c4a8f4aa581acd381d045f3d3528f8d82caa4a4bf`。固定版本确认 `python3` 在 Ubuntu/Debian 上映射到 `python3-dev`。

因此，之前的 rosdep 解析是由固定版本规则解释的，规则来源证据已可复现。VM 本地保留两个 YAML 文件，未将其原始内容上传公共仓库；文档记录固定 commit 和哈希即可复核。


## 14. 源文件来源审计的初始范围（2026-12-24）

目标 VM 在 `2026-12-24T13:16:57Z` 采集到 90 个 Git 跟踪文件：21 Markdown、46 Python、5 Shell、5 TXT、5 XML、2 YAML、1 YML、1 PGM、1 RViz、1 Xacro、2 无扩展名文件。采集时本地 HEAD 为 `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`。

早期提交记录显示仓库初始化后逐步加入产品/设计文档和 Mock 导航软件组件。此结果仅用于确定审计规模和后续调查入口；不构成逐文件来源、作者、版权或许可证结论。工作树搜索许可证候选时输出含本次新建的未跟踪采集文件，需在下一步用 `git ls-files` 对跟踪文件范围做精确复核。原始采集文件仅保存在目标 VM 的 `artifacts/m0/provenance/`。


## 15. Git 元数据与实际权属的区分

2026-12-24 目标 VM 对 90 个 Git 跟踪文件生成了逐文件首次添加提交和当前 blob SHA 记录。所有首次添加提交的 Git author 字段均显示为 `rexyll`；跟踪文件范围内没有命中常见许可证/版权声明文件名。

这仅说明仓库提交元数据和文件名扫描结果。Git author 不足以证明实际作者或权利人；也无法排除从旧仓库复制、改写或引入第三方内容。M0-004 仍需检查文件内容、历史仓库对应路径/blob、第三方代码片段和资源文件的许可条件。


## 16. 迁移文件的旧仓库 Blob 核验结果

2026-12-24 对固定旧仓库快照 `rexyll/robdog_nav2@17e9daa399afbd11eb74288f5cfa777d8c7c7944` 进行核验。固定提交的 `src` 子树完整返回 272 个条目；迁移记录列出的 17 个源文件（8 个命令安全 core、6 个命令安全测试、2 个输入诊断实现、1 个输入诊断测试）均在该快照中找到，Git blob SHA 与迁移记录完全一致。

旧仓库元数据未声明统一许可证（GitHub `license=null`），固定快照根目录未发现通用 LICENSE/COPYING。故这些迁移文件的来源路径和历史 blob 已有可复现证据，但许可授权/版权权属仍需权利人确认；不能因旧仓库公开或 Git author 相同而自动视为允许再分发。迁移时的 import 修改也意味着新文件应单独做差异审查。
