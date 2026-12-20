# BBLife 发布清单与部署记录

2026-12-20公版收尾：正式版本1.0.0，包内Python3.14.11/Django5.2.20；修复异常退出操作锁和dev到正式版的保护副本升级。189项回归、包内数据操作/密码恢复及实际19b升级演练通过。按授权从干净提交合入本地main后重包，不推送、不动production；网站待定。新运行时虚拟机人工复测待用户完成，详情见docs/WINDOWS_RELEASE_1_0_0.md。

阶段45（2026-12-19）：最新候选`build/windows-source-candidate-20261219b.zip`，含第三轮修复及五个根级CMD，5939运行文件（源码基线e726823加本地未提交修改），当前源码/静态/ZIP载荷校验通过。31项受影响模块回归、包内初始化预检/9许可、恢复表单初始化和实际UTF-8密码管道/登录、实际启停重启检查通过。SHA256 `1e021bb5d42ad097eb6fd1197ad1e753f8af4a4437f5179add3a704b8281f5b2`；报告`build/windows-validation-20261219b/report.json`。用户数据未导入，VM/ARM64及真实窗口点击仍待验收，release_ready=false，production不动。

阶段42（2026-12-19）：本地当前源码及未提交修改已生成`build/windows-source-candidate-20261219a.zip`（29,523,033字节），含阶段34—41，运行文件5932项。源码/收集静态/逐文件大小与SHA256及压缩后逐文件一致，包内虚构初始化/预检/网页静态服务/9许可链接和37项定向回归通过。用户数据导入按最新指令留给虚拟机，Forms仅组件检查；干净Windows/ARM64兼容性及按钮待实测。仍1.0.0-dev、release_ready=false，production不动。来源与验收交接见`docs/WINDOWS_CANDIDATE_20261219.md`，报告`build/windows-validation-20261219a/report.json`。

阶段35源码预览补充（2026-12-18）：黑板改为按段落可逆Markdown编辑，新增JS和文本格式标识，无数据库迁移。仅更新独立试用环境，未生成新程序ZIP；本轮`before-paragraph-editor-*.zip`只是试用数据保护。17b旧载荷不含此项变化，仍需用户认可后再封包。

阶段34源码预览（2026-12-18）：当前源码新增0063头像及第二轮反馈修复，**尚未生成新候选包**，17b清单/校验值仅代表17日载荷，不能覆盖当前源码。用户先在127.0.0.1:18084虚构隔离环境试用，认可后再打包；细节见`WINDOWS_FEEDBACK_20261218.md`。Mac AdminSite异常在原生x64未复现，原生数据管理窗口/真实IME/虚拟机复测仍待；production未动。

阶段33反馈修复候选（2026-12-17）：`build/windows-source-candidate-20261217b.zip`，29,504,535字节，SHA256 `6de140f95e901c12509a4a93375fff8b1ef38501e966f2146c0ef81a62e7889a`；包内5925载荷文件的大小/SHA256、文件集合、白名单源码一致性和压缩后CRC/逐文件SHA256通过，无数据库/`.env`。包内Python隔离初始化/只读预检/建号页、9个离线许可链接及23项封包定向检查通过；旧20261215a候选0061的虚构双账户ZIP导入新目录至0062、原密码登录/隔离/保留原主题、启用新目录及用匹配旧程序切回旧目录通过，旧库/原ZIP摘要不变。报告`build/windows-validation-20261217b/report.json`与`update-check/result.json`。交互在同轮候选a检查，b补取消裁剪状态文字；详细待试用范围见`WINDOWS_FEEDBACK_20261217.md`。来源为`e726823`加未提交源码，版本`1.0.0-dev`、`release_ready=false`；未传新虚拟机包、未操作production或公开发布。

阶段32重新构建（2026-12-15）：当前 main `e72682347a70e985351449b6212623a29a4e5d1a` 加已有未提交源码生成 `build/windows-source-candidate-20261215a`；清单明确工作区有修改，不宣称纯提交产物。5917文件及ZIP压缩后载荷SHA256、白名单源码一致性通过。ZIP为29,404,811字节，SHA256 `98e8e47d2182ba95aa95f10c7c7a935c51d4626c725a08da1afbc18a292fefd5`。包内Python隔离初始化/只读预检/首次建号页、9个本地许可链接及5项设置/时间规划定向测试通过；报告`build/windows-validation-20261215a/report.json`。版本`1.0.0-dev`、`release_ready=false`；未传包、未验收虚拟机或图形按钮，production未动。

阶段30离线许可：`build/windows-source-candidate-20261204d` 含Python与8个wheel的许可、Admin附带静态许可；设置页9个本地许可链接经包内WhiteNoise验证可离线读取。5917文件清单及SHA256复核通过，未包含业务库或`.env`。`LICENSE.txt`仍是草案、版本仍为`1.0.0-dev`，图形按钮、干净Windows及异机验收待做；清单保持`release_ready=false`，未发布。

阶段29便携入口：`build/windows-source-candidate-20261203c` 已包含包内Python、双击启动/备份CMD与调用原有备份后端的Windows Forms图形脚本；5909文件清单及虚构数据的建号、ZIP导出/导入、原密码登录通过。图形按钮人工试用、离线许可终核、正式版本切换及干净Windows验收未完成，仍非可发布载荷。

阶段28运行时暂存：`scripts/complete_windows_runtime.py` 已将官方 Python 3.10.9 x64 嵌入包和按 `requirements-windows.lock` 哈希下载的8个wheel离线组装到 `build/windows-source-candidate-20261203b`。`runtime-manifest.json` 逐项记录应用和运行时5906个文件并通过复核；包内解释器初始化虚构实例、通过启动预检及首次建号页GET。仍缺不依赖Tk的图形备份入口、双击入口、静态资源许可终核和干净Windows验收，`release_ready=false`；不发布、不部署。

阶段27暂存：`scripts/build_windows_source_payload.py` 已在 `build/windows-source-candidate-20261203a` 生成仅源码/模板/静态资源的281文件及逐文件SHA256清单；清单明确 `release_ready=false`、未包含Python运行时且工作区有未提交修改。当前缺含Tk的可再分发运行时、Waitress/WhiteNoise及最终离线许可，不能作为发行载荷。未部署或发布。

Windows 首发载荷待核对（2026-12-03）：新布局的程序与数据分开。运行程序至少需包含 `manage.py`、完整 `config/`（含 `local_selection.py`）与 `core/`（含迁移、备份/恢复及发行信息）、所用 `templates/`、`scripts/start_local.py`、`scripts/start_production.py`、`scripts/backup_windows.py`、根级 `LICENSE.txt` 及收集后的 `staticfiles/`；构建输入以 `requirements-windows.lock` 锁定。`%LOCALAPPDATA%/BBLife-active.json` 是当前电脑的启动目录选择记录，不是业务备份内容。当前 `static/core/licenses/` 只有六份本地许可文本，Waitress、WhiteNoise 及 Python 本身的随包许可仍须封包时核对。此为清单待办，尚未生成受审载荷或逐文件 SHA256。

设置与许可载荷补充（2026-12-02）：未来运行白名单应包含根级 LICENSE.txt（设置页读取）、core/release_info.py、static/core/settings.css/settings.js 及 static/core/licenses。当前LICENSE为按用户要求整理的首发草案，封包前须最终确认；完整第三方许可及Python/静态依赖版权以实际载荷核对，不能只带在线链接后宣称离线许可齐全。没有在本轮生成或发布载荷。

首发源码准备补充（2026-12-02）：`config/version.py` 当前为 `1.0.0-dev`，不是受审公开发布版本或 Git 来源证明。完整备份的实例/工具版本与迁移清单、更新候选的 `update.json` 只证明数据准备过程，不替代本页运行载荷、提交、逐文件摘要和实际部署记录。手动更新准备工具不复制或切换正式 app，未来发行仍须明确受审来源与载荷安装步骤。

设计依据：2026-11-27 工程V2；状态同步：2026-11-28。设计已在本次真实接管中使用，不再描述为“没有实际 manifest”。这不等于已经提供通用自动部署工具或完整 Schema 校验器。

## 三类记录

- 源码审查清单：reports 中的范围、差异、敏感信息与白名单审查，不是删除脚本。
- release-manifest.json：绑定受审 Git 提交、检出规则、运行文件、字节数、SHA256、迁移契约和验证依据。
- deployment.json：绑定具体实例根、配置来源路径、数据路径、保护备份、实际部署/迁移/启动结果。

规则与设计可入 Git；本机部署记录、私密配置与真实数据不反向提交。记录配置来源路径即可，绝不记录密钥值或密钥摘要、密码、会话或私人正文。

## 当前落地

production/releases/active.json 指向 bblife-core-7e281cc7-20261128；对应子目录保存 release-manifest.json、deployment.json 和浏览器提取回执。当前提交7e281cc7f96995d5f1af16f3687d18c417f70ab0，清单包含250个运行文件（受审源码及生成静态资源），core迁移0058。未来发布以实际 active.json 为准，不复用本次固定文件数量。

本次源文件按原始 Git blob 字节构建，生成静态资源另记录；工作区行尾与发布字节可能不同，比较时遵循声明的口径，不把换行变化误判为功能修改。

## 文件与迁移契约

source.commit/tree 必须来自受审可恢复 Git 状态，不能填 HEAD 却部署未提交补丁。files 记录相对 source/target、role、bytes、sha256。未来发布保持同等可追溯性，不能只写“已复制”。

路径必须位于声明根内，拒绝绝对路径、..、重复或大小写冲突、链接/重解析点与路径逃逸。运行载荷排除 .git、venv、真实 .env、数据库/侧车、浏览器资料、日志、附件/备份；历史迁移完整保留。

迁移契约声明实际允许起点、批准目标和数据影响。文件存在不意味着允许执行，不能把旧“只0056”计划用于0058或以后版本；不 fake、不手改记录、不盲目 migrate。

## 发布与恢复保护

受审源码 → Git基线 → 白名单/敏感检查 → 相关验证 → 具体发布计划 → 保护与批准迁移 → 发布/校验/启动 → 新证据。

app 以外的 .env、.venv、data、.browser-backups、logs、releases、本机说明和手册均不被源码同步覆盖或清理；未知现存文件先登记，不默认删除。不得整个 repository 覆盖 production 或使用 /MIR。

数据库快照摘要与逻辑数据验证分别记录；活跃 WAL 时主文件摘要不是完整业务状态。SQLite backup API 输出也不必与源主文件逐字节一致。清单本身不自引用其 SHA，清单摘要存于外部 active/deployment 记录。

异常即停止并保护现场，不自动升级、建库、覆盖恢复。回滚须匹配程序、库、配置及必要浏览器状态，先保护回滚前新增数据。旧报告原文不改，后续结果新增记录。
