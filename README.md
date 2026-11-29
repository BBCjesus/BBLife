# BBLife V1.0

小米独立自托管验证方案见 [SELF_HOSTED](docs/SELF_HOSTED.md)。Windows仍为正式环境；此分支不迁移正式数据、不实施同步，实际部署状态另看发布记录。

2026-11-29小米虚构数据技术验收通过，运行源码`0f532c4`；保持独立验证用途，真实浏览器交互待试用。验收证据、恢复批次和本机入口见上述说明，未合并发布到Windows。

Local-first 的个人目标与行动管理系统。使用 Django 5.2、SQLite、Django Templates 和原生 JavaScript/CSS，围绕目标、阶段计划、任务、习惯、日历、Blackboard 与日/周复盘工作。不开放公开注册，不接入外部 AI 服务。

## 当前状态（2026-11-28）

Git 接入、核心产品收敛、独立运行环境、真实数据迁移、备份切换和精简技术验收已完成。唯一正式实例是 `H:/Engineering/BBLife/production`，入口为 <http://127.0.0.1:8000/>。旧 `H:/GPT/lifeos` 已退出日常使用，保留历史，不再是正式数据源。

当前已部署源码提交为 `7e281cc7f96995d5f1af16f3687d18c417f70ab0`，发布标识为 `bblife-core-7e281cc7-20261128`，core 迁移节点为 `0058_retire_legacy_domains`。源码文档提交不会自动改变正式运行版本。以后以 `production/releases/active.json` 和对应发布清单核实实际部署版本，不把此处日期快照当永久状态。

截至精简验收，main、develop 及本地 origin 跟踪引用处于上述基线；仓库当时干净。当前工作区是否干净、提交是否已推送，应通过 git status 和远端同步结果核实。私有远端为 <https://github.com/BBCjesus/BBLife>；跟踪引用只代表上次同步状态。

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

在 repository 的 develop 修改；在 test-environment 使用明确隔离的配置和虚构数据测试；验收后合入 main，再按发布清单部署 app。Git 分支不是运行环境，push 不会部署生产。历史迁移保留；正式迁移和覆盖恢复须有具体数据影响、保护与授权。

SQLite 使用 backup API 等一致性快照。外部项目备份已指向 production，并完成 2026-11-28 批次的独立恢复校验。浏览器导出、数据库和私密配置分别保护；Git 不备份业务数据。外部项目周备份为周日 20:00，成功以回执为准，不保证每次计划自动成功。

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
