# BBLife 发布清单与部署记录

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
