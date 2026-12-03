# BBLife V1.0

Windows 首发源码准备已在本地提交 `060de47` 并快进合入 `main`，未推送或部署；[人工审阅基线](docs/WINDOWS_SOURCE_REVIEW.md)记录提交前的文件范围、定向检查和封包前待办。

数据备份与导入工具现支持导入后选择“下次启动使用”，也可重新选择旧数据目录；启动器读取本机选择记录。选择前执行只读启动预检，失败保留原选择；目录丢失时不会创建空库或自动退回。源码定向检查通过，发行版图形工具与实际恢复仍待封包验收。

本地启动入口现对版本不匹配、数据准备未完成和端口占用给出可理解的提示；不会自行停止占用端口的程序或迁移、覆盖原数据。端口冲突已用虚构本机监听做定向检查，发行载荷实测仍待封包前完成。

Windows 首发源码增加 `scripts/start_local.py`：已准备静态资源的程序首次启动时初始化独立数据目录；导入后的新目录可显式指定启动。现有正式实例的旧入口不变，发行包入口和完整换机/更新演练仍待封包前完成。

设置“关于 → 联系我们”已填写反馈邮箱 `bbchaos@yeah.net`，GitHub 仓库以猫形图标链接展示，网站暂标待定。隔离预览可查看，production未更新。

图形导入现在统一按换机/更新场景校验备份和准备新版数据副本；现阶段不自动切换程序，封包前接入并做完整演练。详情见 [Windows 首发准备](docs/WINDOWS_FIRST_RELEASE.md)。

隔离预览的“数据与备份”现有导入备份说明；同一个本机图形工具可将 ZIP 导入到尚不存在的新数据目录，当前实例不会被覆盖。导入只准备新实例，启动入口切换留到封包阶段。详情见 [Windows 首发准备](docs/WINDOWS_FIRST_RELEASE.md)。

隔离测试环境现有可双击的 `H:/Engineering/BBLife/test-environment/settings-preview-20261202/打开完整备份工具.cmd`，预填虚构实例目录；设置页备份说明已简化。发行包中的入口待封包时接入，详情见 [Windows 首发准备](docs/WINDOWS_FIRST_RELEASE.md)。

最新数据规则（2026-12-03）：已保存的业务内容和界面设置统一存 SQLite，包括黑板与复盘编辑框尺寸（0061）。完整备份只收录数据库和校验清单，不再收录浏览器临时草稿，设置页只保留完整备份说明。本轮9项相关定向检查通过，隔离预览已更新；整包恢复/更新验收仍留到封包前。

最新样式试用：设置侧栏整列同色，默认打卡图标预览去黑底，按钮与已打卡底色调整为浅绿色；已在虚构预览浏览器核对，正式实例未更新。

最新外观自定义：支持按账户设置应用名称、工作台标语、品牌及已打卡图标，规范化图片存SQLite，新增0060迁移。15项相关定向检查通过，虚构预览已更新供试用；production未迁移，整体备份恢复仍待封包前统一验收。

Windows x64 免费首发准备（2026-12-02）：已补源码级初始化、本地账户流程、独立整实例备份/新目录恢复及手动更新数据副本准备，并完成定向验证；当前开发版本标识 `1.0.0-dev`。实际异机恢复、运行载荷安装切换和安装包尚未交付或验收；本机正式实例不变。阶段结果与待办见 [Windows 首发准备](docs/WINDOWS_FIRST_RELEASE.md)。

领域已按用户最新决定整体退出当前源码，新增 `0059_retire_domains` 删除领域表与目标/任务领域字段，目标、任务本身保留；历史迁移保留。9 项迁移及相关业务定向测试通过。尚未部署或迁移 production；整体备份恢复验收按用户要求留到封包前统一进行。

设置页已改为分类导航与单一内容区，包含版本、实际数据库位置、单份完整备份、许可草案、第三方说明和反馈邮箱。独立虚构预览位于 `http://127.0.0.1:18081/settings/`，运行信息见首发准备文档，不是正式实例。源码公开/受限商用的许可方向已确认，根级 `LICENSE.txt` 为待发行前最终确认的草案；第三方说明见 [第三方许可](docs/THIRD_PARTY_NOTICES.md)。

Local-first 的个人目标与行动管理系统。使用 Django 5.2、SQLite、Django Templates 和原生 JavaScript/CSS，围绕目标、阶段计划、任务、习惯、日历、Blackboard 与日/周复盘工作。不开放公开注册，不接入外部 AI 服务。

## 当前状态（2026-11-28）

Git 接入、核心产品收敛、独立运行环境、真实数据迁移、备份切换和精简技术验收已完成。唯一正式实例是 `H:/Engineering/BBLife/production`，入口为 <http://127.0.0.1:8000/>。旧 `H:/GPT/lifeos` 已退出日常使用，保留历史，不再是正式数据源。

当前已部署源码提交为 `7e281cc7f96995d5f1af16f3687d18c417f70ab0`，发布标识为 `bblife-core-7e281cc7-20261128`，core 迁移节点为 `0058_retire_legacy_domains`。源码文档提交不会自动改变正式运行版本。以后以 `production/releases/active.json` 和对应发布清单核实实际部署版本，不把此处日期快照当永久状态。

2026-11-28 精简验收时，main、当时的 develop 及本地 origin 跟踪引用处于上述基线；仓库当时干净。2026-12-01 起，main 为唯一长期分支，不再维护 develop。当前工作区是否干净、提交是否已推送，应通过 git status 和远端同步结果核实。私有远端为 <https://github.com/BBCjesus/BBLife>；跟踪引用只代表上次同步状态。

## 目录职责

| 目录 | 用途 |
| --- | --- |
| `H:/Engineering/BBLife/repository` | 唯一源码与 Git 权威，日常开发 |
| `H:/Engineering/BBLife/test-environment` | 隔离解释器、测试配置和虚构数据；历史真实副本不得自动选用 |
| `H:/Engineering/BBLife/production` | 正式运行实例，无第二套 Git 历史 |
| `H:/Engineering/BBLife/protected-backups` | 数据、配置及实施前保护副本 |
| `H:/Engineering/BBLife/reports` | 历史审查、迁移、发布与验收证据 |

`database-audit`、`git-staging` 和旧目录均继续保护；未列出不表示可以删除。

## 日常使用

先访问正式网址；未运行时双击 `H:/Engineering/BBLife/production/启动BBLife.bat`，保持窗口打开，按 Ctrl+C 停止本次启动。该 BAT 不安装依赖、不迁移、不建库，不提交 Git。当前没有新增 Windows 服务或开机自启。

PowerShell 只读预检：

```powershell
& 'H:\Engineering\BBLife\production\启动BBLife.bat' --check
```

正式数据库是 `production/data/db.sqlite3`，私密配置是 `production/.env`，浏览器导出是 `production/.browser-backups`。源码发布在 `production/app`；不得在此日常修代码，不得运行旧开发启动器或恢复 BAT 指向正式数据库。

## 开发、发布与备份

从 main 创建临时 feature/* 或 fix/* 分支，按需使用独立 worktree；在 test-environment 使用明确隔离的配置和虚构数据测试；验收后按授权合入 main，再按发布清单单独授权部署 app。Git 分支不是运行环境，push 不会部署生产。历史迁移保留；正式迁移和覆盖恢复须有具体数据影响、保护与授权。

SQLite 使用 backup API 等一致性快照。外部项目备份已指向 production，并完成 2026-11-28 批次的独立恢复校验。浏览器导出、数据库和私密配置分别保护；Git 不备份业务数据。外部项目日备份为每天 20:00，成功以回执为准，不保证每次计划自动成功。

## 验证范围与暂缓项

- D1.3 历史全量为 99/100，排序问题随后修复并通过 3 项定向回归；没有宣称重跑全量后全绿。
- 当前精简验收核对了启动预检、250 个运行文件、Git 基线、HTTP 可用性和既有备份恢复证据；用户曾反馈正常使用无明显问题，不等于枚举了所有业务写操作。
- 跨浏览器真实导入专项、旧 SW 退役部署、旧目录归档清理按用户决定暂缓，不阻塞本次 Git 接入与迁移收尾。
- 桌面安装包、Docker 发布、跨设备同步与自动部署没有因目录建设而完成。

## 文档入口

- [协作与安全边界](AGENTS.md)
- [架构](docs/ARCHITECTURE.md) · [开发与 Git](docs/DEVELOPMENT.md) · [部署与恢复](docs/DEPLOYMENT.md) · [发布清单](docs/RELEASE_MANIFEST.md)
- 本机完整手册：`H:/Engineering/BBLife/production/维护手册/00-阅读入口与当前状态.md`
- 本机常用命令：`H:/Engineering/BBLife/production/常用命令与配置.md`
- 本次接管证据：`H:/Engineering/BBLife/reports/d5-cutover-20261128/report.json`
- 精简验收：`H:/Engineering/BBLife/reports/acceptance-20261128/focused-131247-141068.json`

后续维护必须结合实际文件和最新报告判断；旧报告中的“待实施”是当时状态，不推翻已完成事实。代码/运行状态变化时同步本 README、AGENTS 和相关文档，不依赖单个聊天记忆。


备份复核（2026-11-28）：外部采集包含production与repository；本轮新增本机完整备份并做隔离文件/数据库验证，未上传。下一异机批次待现有日任务执行后核验，私密配置独立保护仍有缺口。详见docs/DEPLOYMENT.md的迁移后备份复核；不新建长期基线目录、不自动清理历史。


项目备份现行策略（2026-11-28）：每天20:00北京时间，小米保留14次成功批次；项目任务名称Legion-Xiaomi-Projects-Daily，实际触发器Daily，旧Weekly任务已移除。WSL月度/2次不变。此次未触发上传或历史删除，改动及回滚记录见当前工作区backup-daily-20261128。


## 最新备份方案（2026-11-30已实施，优先于旧备份交接）

W1每天20:00/14次，仅完整保护BBLife、BBTrading、BBTools。含全部Git分支与登记worktree的已保存修改、实际数据实例、SQLite一致性快照、浏览器有效导出、配置私密包及离线运行恢复材料。旧H:/GPT五项目及六个WSL项目退出W1；W2完整WSL月度/2次保留。
BBTools真实数据在test-environment主/园艺/财务三个实例，均已纳入；笑杯无自动导出，用户确认当前无需要保存历史。私密包以独立归档和受限目录权限保护，未静态加密，不进入Git。原BBLife宽权限旧保护区按用户决定不改。
W3 Windows拉取已停用；小米BBTrading应用备份保持暂停，Kuma备份已暂停但监控不停止；Portainer、系统默认备份继续，BBLife验证不加定时。个人资料不新增备份，历史资料不清理。
11月30日W1已成功上传并取回，在新目录重建3个Python环境，7个Git工作目录和数据恢复通过，6次隔离HTTP启动检查通过，测试进程已关闭；未覆盖正式数据或调用付费模型，未执行真实浏览器覆盖导入。今天基线恢复优先用小米/home/bb/legion-backup/recovery-tools-20261130.zip修订工具；不覆盖日期批次。
用户查看总览：C:/Users/Lenovo/Documents/ChatGPT/小米工作站/备份现状与恢复指南-20261130.txt；实施与回滚证据：backup-consolidation-20261130。新机器须先准备Windows及匹配基础Python；不宣称Windows整机或账号登录可直接恢复。
