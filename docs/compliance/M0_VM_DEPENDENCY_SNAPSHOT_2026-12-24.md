# M0-004 目标 VM 依赖环境快照记录

- 采集日期：2026-12-24
- 采集 commit：`c55347539e76c9b7bbfee47007a37a784c74fcae`
- 平台：Ubuntu 24.04.5 LTS / x86_64 / VMware
- ROS 发行版：ROS 2 Jazzy
- 采集范围：目标 VM 的 dpkg 安装清单、pip 可见 Python 包、ROS workspace package 清单、rosdep key 和工具链版本
- 证据位置：目标 VM 本地 `artifacts/m0/dependencies/`
- 状态：**基础环境快照采集完成；项目依赖归因和 SBOM 尚未完成。**

## 1. 采集结果

| 项目 | 结果 |
|---|---|
| 捕获时间（UTC） | 2026-12-24T12:45:47Z |
| Git commit | `c55347539e76c9b7bbfee47007a37a784c74fcae` |
| Colcon workspace packages | 4 个：bringup、description、diagnostics、safety_core |
| rosdep keys（`--ignore-src`） | `python3`、`python3-pytest` |
| dpkg inventory | 3,633 行 |
| Python package inventory | 376 项；JSON 解析验证通过 |
| ROS_DISTRO | `jazzy` |
| RMW_IMPLEMENTATION | `unset`；本次快照没有从环境变量确认 RMW |
| Python | 3.12.3 |
| pip | 24.0（系统路径 `/usr/lib/python3/dist-packages/pip`） |
| rosdep | 0.27.0 |

Colcon 版本检查结果中，`colcon-core 0.21.3` 和 `colcon-parallel-executor 0.3.0`（以目标 VM 输出为准）提示存在较新版本；`colcon-cd 0.2.1` 显示本地版本高于其检测到的 latest release。其余列出的插件显示 up-to-date。该输出只是版本比较，不构成升级要求；当前基线保持不变。

## 2. Python 元数据告警

pip 输出：

```text
WARNING: Skipping /usr/lib/python3.12/dist-packages/pybind11-2.11.1.dist-info due to invalid metadata entry 'name'
```

进一步检查结果：

- `dpkg-query -S .../pybind11-2.11.1.dist-info/INSTALLER` 确认该文件由 Ubuntu 包 `python3-pybind11` 管理。
- `dpkg-query -L python3-pybind11` 显示该包同时列出两处 dist-info 路径：
  - `/usr/lib/python3/dist-packages/pybind11-2.11.1.dist-info/`，包含完整的 `METADATA`、`WHEEL`、`entry_points.txt`、`top_level.txt` 等文件。
  - `/usr/lib/python3.12/dist-packages/pybind11-2.11.1.dist-info/`，仅包含 7 字节的 `INSTALLER`。
- `dpkg -V python3-pybind11` 没有报告校验差异。
- `apt-cache policy python3-pybind11` 显示已安装版本与候选版本均为 `2.11.1-2`。
- Python 实际导入模块路径为 `/usr/lib/python3/dist-packages/pybind11/__init__.py`，版本 `2.11.1`。
- `python3 -m json.tool artifacts/m0/dependencies/python_packages.json` 验证通过。

解释边界：现有证据表明系统包可正常导入、dpkg 校验无报告差异，且软件包清单本身列出上述双路径布局；pip 告警针对的是 Python 3.12 专属目录中只有 INSTALLER 的部分 dist-info。当前将其记录为发行版软件包文件布局触发的 pip 扫描告警，而非已证实的软件包损坏。不要删除、手工补写或重装系统文件。

## 3. 采集文件 SHA256

以下哈希来自目标 VM 本轮终端输出：

| 文件 | SHA256 |
|---|---|
| `captured_at_utc.txt` | `fad6e76b11df96ecfc13937203e810ffa4585e6dc1a1dce34ff0f4644d778f0b` |
| `colcon_packages.txt` | `75ad0707fd7fc0d8517fdec80fd359d683551ff5b580be5572577466b6ce4673` |
| `dpkg_inventory.tsv` | `da102f2c03ffab884f3a937f5926e60de51518f273af9514f9cb57226bc7ee84` |
| `git_commit.txt` | `08c71c35f68117b2f46c222dec35a17375c819d7e997b48387f440c4a921fb72` |
| `package_manifest_sha256.txt` | `d2b64e278626e882340ffa8af9cdb61fd1e0b39114d90866eabe3d68d51d11ec` |
| `pip_warnings.log` | `8e14f0c56bae575aab6e27913edbac8466b534ff7b498c55440b5a6187b7426c` |
| `python_packages.json` | `9c5da6634032bb5a903dbf1960a133637f7965e8f264d31cac5e3311fbdf5e8c` |
| `rosdep_keys.txt` | `667d134b7c89c2576823691f396fc8b104dd375970057844b31589c90285d6d0` |
| `toolchain_versions.txt` | `5186055dbc3c798de4889804cc7262a190248c35c648537d04fbdb1ddcb19992` |

原始 dpkg/Python 清单保留在目标 VM 本地 artifacts 目录；本报告只记录摘要和哈希，不复制整份系统软件包清单到公共仓库。

## 4. 工作树状态与证据边界

本轮 `git status --short` 显示：

```text
?? artifacts/
?? log/latest_list
?? log/latest_version-check
```

- `artifacts/` 是本地环境采集证据，未经敏感信息审查前不应整体提交。
- `log/latest_list` 与 `log/latest_version-check` 已确认是 Colcon 自动生成的符号链接，分别指向本轮带时间戳的 `list_*`、`version-check_*` 日志目录；不应提交链接或删除其目标。已在 `.gitignore` 对这两个精确路径增加忽略规则。
- 本报告基于用户提供的终端输出；原始清单未上传到仓库，因此版本归因仍需从目标 VM 的本地文件继续完成。

## 5. 下一步

1. 对 dpkg inventory 与 Python inventory 做去重、名称规范化和依赖关系归因；区分 OS 基础包、ROS underlay、项目直接依赖和无关环境包。
2. 结合 Jazzy rosdep 数据、package manifests、CMake/launch/Python import 和运行时依赖，解析直接及传递依赖。当前仅有两个 rosdep keys 的输出必须原样记录，不得扩写成完整依赖闭包。
3. 确认 pybind11 残留目录来源及影响；不做无证据的系统清理。
4. 选择并固定 SPDX 或 CycloneDX 生成器版本，生成 SBOM 和人工许可证审查表。
5. 继续完成逐文件代码来源、权属确认、NOTICE 和发布策略。M0-004 在上述工作完成前保持进行中。

**结论：** 目标 VM 的基础依赖环境快照已采集并通过 Python JSON 完整性检查；它不是项目 SBOM，也不证明所有依赖均已识别或许可证合规。


## 6. 后续只读检查补充（2026-12-24）

目标 VM 检查确认：

- `log/latest_list -> list_2026-12-24_20-45-48`。
- `log/latest_version-check -> version-check_2026-12-24_20-46-51`。
- 两者均为 Colcon 生成的符号链接，不是源文件。
- `python3-pybind11` 拥有 `pybind11-2.11.1.dist-info/INSTALLER`；目录缺少 `METADATA`。
- Python 实际导入模块路径为 `/usr/lib/python3/dist-packages/pybind11/__init__.py`，报告版本 `2.11.1`。

后续只读检查结果：`dpkg -V python3-pybind11` 无校验差异输出；`apt-cache policy` 显示 Installed/Candidate 均为 `2.11.1-2`；`dpkg-query -L` 列出 `/usr/lib/python3/dist-packages` 下完整 dist-info 和 `/usr/lib/python3.12/dist-packages` 下仅含 INSTALLER 的 dist-info。该现象解释 pip 告警，不构成需要修复系统包的证据。


## 7. pybind11 告警归因结论（2026-12-24）

目标 VM 补充检查结果：

- `dpkg -V python3-pybind11` 未报告校验差异。
- 已安装版本和 apt 候选版本均为 `2.11.1-2`。
- dpkg 文件清单确认同一软件包包含两套 dist-info 路径：`/usr/lib/python3/dist-packages/pybind11-2.11.1.dist-info/` 下元数据完整；`/usr/lib/python3.12/dist-packages/pybind11-2.11.1.dist-info/` 下仅列出 `INSTALLER`。
- Python 导入使用完整模块目录 `/usr/lib/python3/dist-packages/pybind11/`，版本为 2.11.1。

**结论：** 当前证据支持将 pip 告警归因于 Ubuntu `python3-pybind11` 包的双路径文件布局及 Python 3.12 路径下的部分 dist-info，而不是已证实的包损坏。无需重装、升级、删除或手工补写系统文件。后续环境基线记录应保留 pip warning，避免把它误报成项目依赖故障。


## 8. ROS 包清单与项目包安装前缀补充（2026-12-24）

终端恢复后，用户在 `main` 分支（`git pull --ff-only` 显示已是最新）及 ROS 2 Jazzy 工作空间环境下执行只读采集：

- `ros2 pkg list | sort`：429 行。
- 四个项目包均存在于清单。
- `ros2 pkg prefix` 对四个项目包均返回当前工作空间的 `install/<package>` 路径。
- 用户随后回传 `project_package_xml.txt` 原始 XML。四份声明与当前 main 分支 manifest 内容核对一致；manifest blob SHA 分别为 bringup `225b4c62c0cafb1d98476a1a58ddab976c5adadf`、description `22c98a8ac6dcac856d3c01decd64ab649483ae73`、diagnostics `42663a0ea9398181c4680811ed59e5dffe0994f7`、safety_core `d2edae46d2cde7156d75b034807f59001ab48a93`。
- 原始 XML 证实四个 package 的 license 字段仍全部为 `UNSPECIFIED`；直接依赖类别和清单详见 `M0_DEPENDENCY_INVENTORY.md`。

**采集时间/commit 限制：** 原有 `captured_at_utc.txt`（12:45:47Z）和 `git_commit.txt`（`c55347539e76c9b7bbfee47007a37a784c74fcae`）属于基础快照。恢复终端后新增的 `ros2_installed_packages.txt` 与 `project_package_xml.txt` 没有独立的采集时间和 HEAD SHA 记录；虽然当时 `main` 与远端同步，且 manifest 内容与当前 main blob 一致，但不能将旧元数据冒充为这两个文件的精确采集元数据。

429 行 ROS package list 仅说明当时 ROS package index 可见的包；prefix 仅说明四个项目包在当前 overlay 中可发现。二者均不能替代依赖解析、版本锁定、传递依赖闭包或 SBOM。


## 9. rosdep 退出码复核与当前 manifest 哈希（2026-12-24）

用户先将本地 `main` 通过 fast-forward 同步到 `origin/main`，两者均为 commit `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`。本轮采集元数据为：

- UTC 时间：`2026-12-24T13:06:36Z`
- Git commit：`3b61fcb5e29bb1db4d1370a724405498ae64a4a4`
- 四份当前 `package.xml` 文件 SHA256（文件内容哈希，不是 Git blob SHA）：
  - bringup：`0e3bdc1e1c7710924041bdbc06c558954cbbd78077e04c1cdd63857641ecda8f`
  - description：`f5ff9b6dc7cf01fd2ac2cdb5099f30c85f33938390bf9884294a89646e49f1c9`
  - diagnostics：`16930daf95c253c1bf0c5ff4613c4a3937bd74b11a71517ebca97a70b5c6212b`
  - safety_core：`46f837896577c13df8d07ed6651b2df2e60232cd6816b8188f4121723f89bde5`

本轮使用 `PIPESTATUS[0]` 独立记录命令退出码，避免此前 `|| true` 掩盖退出状态：

| 命令 | 关键输出 | 退出码 |
|---|---|---:|
| `rosdep check --from-paths src --ignore-src --rosdistro jazzy` | `All system dependencies have been satisfied` | 0 |
| `rosdep install --from-paths src --ignore-src --rosdistro jazzy --simulate` | 无待安装项输出 | 0 |
| `rosdep keys --from-paths src --ignore-src --rosdistro jazzy` | `python3`、`python3-pytest` | 0 |

**结论：** 在上述 commit、Ubuntu 24.04.5 / ROS 2 Jazzy 目标 VM 和当前 rosdep 数据环境下，四个项目 manifest 声明的 rosdep 系统依赖检查通过，模拟安装没有报告待安装项。该结论仅覆盖 manifest 可解析的 rosdep 系统依赖，不等于完整构建/运行时传递依赖闭包，不提供所有组件版本/来源/许可证，也不替代 SBOM。

本轮 `git status --short` 仅显示 `?? artifacts/`；原始采集材料继续保留在 VM 本地，未将整个目录提交公共仓库。此前 12:45:47Z 基础快照和本轮 13:06:36Z rosdep 复核是两个不同采集时点，必须分别引用各自 commit/元数据。


## 10. rosdep 解析出的 APT 包安装状态（2026-12-24）

本轮在目标 VM 对 `resolved_apt_packages.tsv` 中的 36 个包逐项执行 `dpkg-query -W`，并将数据库状态和版本写入 `artifacts/m0/dependencies/resolved_apt_package_status.tsv`。

- 解析包数量：36
- dpkg 状态为 `installed`：36
- 未找到或其他状态：0
- 采集时间：`2026-12-24T13:10:42Z`
- 仓库 HEAD：`3b61fcb5e29bb1db4d1370a724405498ae64a4a4`
- 状态清单 SHA256：`91ca19097b9c2f0ed56420eac333a2d6f11ba43b0d736730452c01db4dc36c09`

此前 rosdep key、解析结果和 APT 包映射文件哈希分别为：

- `declared_dependency_keys.txt`: `f77f3df9a07d687734da03edba42d98a67970e949f4f0543fd496a4f054b797f`
- `rosdep_resolve.txt`: `19e9c2a317d64e4691f727003217aacc2e34beb89af3449e577afeb0e3104dad`
- `resolved_apt_packages.tsv`: `cab5e208a67e3323c9cca9ccb5194b072660083cd5b65b6686df3cee95584220`

**证据边界：** dpkg 的 `installed` 状态证明包管理数据库将这些包标记为已安装，不等于逐包文件完整性校验、运行时加载验证或安全审计。该结果也只覆盖当前 rosdep 解析出的 36 个直接声明映射包，不是完整的 APT 传递依赖闭包。特别是 `python3` 映射为 `python3-dev` 的原因仍需核实。


## 11. `python3` rosdep key 映射核查（2026-12-24）

目标 VM 返回的 `rosdep where-defined python3` 指向：

`https://raw.githubusercontent.com/ros/rosdistro/master/rosdep/python.yaml`

目标 VM 的 `rosdep resolve --rosdistro jazzy python3` 输出 `#apt\npython3-dev`；`python3-dev` key 本身也解析为 `python3-dev`。本轮上游 `rosdep/python.yaml` 查询显示，`python3` 条目将 Debian 和 Ubuntu 映射到 `python3-dev`；`python3-dev` 条目的 Ubuntu 映射同样为 `python3-dev`。

仓库当前两个 Python 包的 manifest 均声明 `<exec_depend>python3</exec_depend>`：
- `navigation_standalone_safety_core`
- `navigation_standalone_diagnostics`

代码核查确认项目实际包含 Python 模块及 Python 可执行脚本；例如 diagnostics 的 `navigation_input_monitor.py` 使用 `#!/usr/bin/env python3`。因此 Python 解释器属于实际运行需求。另一方面，rosdep key 的 Ubuntu 映射会带入 `python3-dev`，它包含开发用途组件；不能仅凭 key 名称或映射结果推断项目源码本身需要 Python C 开发头文件。

**当前处理决定：** 暂时保留两个 manifest 中语义正确的 Python 运行时依赖声明，不将其机械替换成 `python3-dev`，也不因开发包映射而删除运行时依赖。是否在未来发布包元数据中改用更精确的平台依赖表达，留待发布策略与跨平台兼容性审查时决定。

本轮 VM 输出文件哈希：
- `python3_rosdep_definition.txt`: `d8fe0ad09bf53d638a9f11281dea22a2db1f4f85661f83f745b8d7889d193785`
- `python3_rosdep_resolution.txt`: `036ae3e10cc12ef9dcb354a91679a5e762dcc97e3adde85b470d1a116b0fb185`
- `python3_dev_rosdep_resolution.txt`: `036ae3e10cc12ef9dcb354a91679a5e762dcc97e3adde85b470d1a116b0fb185`

**证据边界：** `rosdep where-defined` 仅标识规则文件来源 URL；URL 指向上游 `master`，不是不可变版本快照。当前记录的哈希覆盖 VM 生成的输出文本，不是上游 YAML 文件内容。后续如需审计复现，应保存具体 rosdep 规则文件内容或对应 rosdistro commit。


## 12. rosdep Python 规则文件固定版本核验（2026-12-24）

目标 VM 分别下载了 ros/rosdistro 的可变 `master` 路径和固定 commit 路径：

- 可变路径：`https://raw.githubusercontent.com/ros/rosdistro/master/rosdep/python.yaml`
- 固定 commit：`de2217b88638f7beb1e0758df07def9bceae1d83`
- 固定路径：`https://raw.githubusercontent.com/ros/rosdistro/de2217b88638f7beb1e0758df07def9bceae1d83/rosdep/python.yaml`

两份文件经 `cmp -s` 比较结果为 `MATCH`，SHA256 完全一致：

`4052ed055e35b30104be5a1c4a8f4aa581acd381d045f3d3528f8d82caa4a4bf`

固定版本文件中：
- `python3` 的 Debian 映射为 `python3-dev`，Ubuntu 映射为 `python3-dev`。
- `python3-dev` 的 Debian 映射为 `python3-dev`，Ubuntu 映射为 `python3-dev`。

固定上游提交：`de2217b88638f7beb1e0758df07def9bceae1d83`。该提交的文件内容与 VM 首次下载的 master 文件逐字节一致。本轮 VM 的 `git rev-parse HEAD` 为 `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`。

**证据边界：** VM 中的 `rosdep_python.yaml` 与 `rosdep_python_pinned.yaml` 保留在本地 `artifacts/m0/dependencies/`，未上传到公共仓库。仓库文档记录固定上游 commit、文件 SHA256 和逐字节匹配结果；审计复现时可从该 commit 重新获取文件并核对哈希。


## 13. Git 跟踪文件与来源归因初始盘点（2026-12-24）

目标 VM 于 `2026-12-24T13:16:57Z` 采集，采集时本地 HEAD 为 `3b61fcb5e29bb1db4d1370a724405498ae64a4a4`，远端配置为 SSH 地址 `git@github.com:rexyll/navigation_standalone.git`。

`git ls-files` 共列出 90 个跟踪文件，扩展名分布：

| 类型 | 数量 |
|---|---:|
| .md | 21 |
| .py | 46 |
| .sh | 5 |
| .txt | 5 |
| .xml | 5 |
| .yaml | 2 |
| .yml | 1 |
| .pgm | 1 |
| .rviz | 1 |
| .xacro | 1 |
| 无扩展名 | 2 |

在仓库工作树中搜索 LICENSE/COPYING/NOTICE/AUTHORS/COPYRIGHT 候选时，没有发现项目根目录或源码目录中的许可证/声明文件；当时搜索命令的输出包含本次新建的未跟踪采集文件 `artifacts/m0/provenance/license_notice_candidates.txt`，因此不能将该输出简单解释为严格的“跟踪文件范围搜索”。此前已确认根目录没有 LICENSE/NOTICE。后续应以 `git ls-files` 范围复核许可证文件缺失情况。

`git log --reverse` 的前 30 条提交显示仓库于 2026-12-23 初始化，随后逐步加入产品文档、设计文档、Mock机器人描述、差速模拟器、Nav2 Mock配置等。该输出只包含前 30 条提交，不能代替完整文件级来源追踪。

采集文件及其哈希保留在目标 VM 本地 `artifacts/m0/provenance/`，未上传公共仓库。当前初步盘点仅能说明 Git 跟踪范围、文件类型和早期提交主题；**不能仅凭 Git 历史或文件扩展名确认每个文件的作者、版权归属、第三方来源或许可证**。下一步需逐路径核对首次引入提交、后续修改、可能的旧仓库来源及第三方内容。


## 14. Git 跟踪文件首次引入记录（2026-12-24）

目标 VM 同步到 `main` 后采集，HEAD 为 `9905ba45277c0015399cfe26b9fd8e5af6a73390`。按 Git 跟踪路径统计仍为 90 个文件；在跟踪文件范围内精确搜索 `LICENSE/COPYING/NOTICE/AUTHORS/COPYRIGHT` 候选，结果为空。

逐文件记录当前 HEAD blob SHA、首次添加提交 SHA、Git author、提交日期和提交主题，共生成 90 条记录，未发现无法关联首次添加提交的路径。Git author 汇总为 `rexyll: 90`。

**重要限制：** Git author 字段是提交元数据，可被配置或代提交，不等同于实际创作者、版权权利人或第三方来源证明；首次添加提交也不排除文件从其他仓库复制后再提交。当前空许可证候选只表示 Git 跟踪路径中未命中上述文件名，不代表不存在嵌入式许可证文本或外部许可条件。

本轮本地证据文件：
- `audit_head.txt`
- `tracked_license_candidates.txt`
- `per_file_first_introduction.tsv`
- `provenance_audit_SHA256SUMS.txt`

其中首次引入记录 SHA256：`d478a5f9bffd310de88f74ab48186c8766349883eb3754ab15fba681557bace4`；许可证候选清单 SHA256（空文件）：`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`。原始文件只保存在目标 VM 本地 `artifacts/m0/provenance/`。


## 15. 旧仓库迁移源 Blob 核验（2026-12-24）

针对新仓库迁移记录中明确列出的命令安全核心和输入诊断文件，读取旧仓库 `rexyll/robdog_nav2` 的固定提交 `17e9daa399afbd11eb74288f5cfa777d8c7c7944`。该提交对应 Git tree：`6cc6c08f4ad12caa484a0a36f4dd860103c4625e`。由于旧仓库固定快照含大型内核源码归档，递归总树响应被 GitHub API 截断；审计改为读取固定提交根树中的 `src` 子树，子树递归结果完整（272 entries，truncated=false）。

在固定 `src` 子树中，确认以下迁移记录列出的旧源路径和 Git blob SHA 均存在且匹配：
- 命令安全核心：8 个 Python core 文件；
- 命令安全回归测试：6 个测试文件；
- 输入健康诊断：2 个 Python 实现文件和 1 个测试文件。

合计 **17 个源文件**。对应 SHA 与新仓库迁移记录中的来源 Blob SHA 一致。这证明迁移文档所列的旧仓库路径/blob 在固定快照中存在；不单独证明新仓库文件与旧源逐字节相同（迁移过程明确调整了 import/package 布局），也不证明所有权或第三方许可证。

旧仓库 GitHub API 元数据的 `license` 字段为 null，固定快照根目录未发现通用 LICENSE/COPYING 文件。该结论不能替代对每个源文件的版权声明、贡献者和第三方片段审查。公开仓库可访问不构成通用再分发许可。

旧仓库当前 `main` 与 `nav` 分支在固定快照之后继续变化；本审计以迁移文档声明的固定 commit 为准，不以当前分支头替代历史来源。
