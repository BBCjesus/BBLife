# BBLife V1.0

Local-first 的个人目标与行动管理系统，围绕目标、阶段计划、任务、行动、习惯、日历与日/周复盘形成闭环。技术基础保持 Django 5.2、SQLite、Django Templates、原生 JavaScript/CSS；不开放公开注册，不接入外部 AI 服务。

依据：2026-11-27《BBLIFE-2.5.5-ENGINEERING-V2》。本文描述已确认的长期制度和实际实施状态，不表示新版生产实例已经建成。

## 核心产品范围

- 目标、任务、习惯、日历及时间安排。
- 今日工作台、轻量 Blackboard、DailyReview、WeeklyReview。
- 周计划、阶段安排、用户认证和数据隔离。

保留 HabitLog.note、HabitLog.notes、BlackboardNote、Task.actual_minutes、Task.estimated_minutes 及核心关系。Blackboard 是核心工作台随手记，不属于退役 BB NOTES。

TimeLog、PeriodReview、生活中心及已确认退出的小插件、UserSetting.tool_order 不属于 V1.0，已从候选运行实现中退出。历史迁移完整保留；源码收敛不代表正式数据库已执行退役迁移。笑杯仅保留一次性 SW 退役桥接，真实部署及最终删除仍待批准。

## 长期工程目录

| 目录 | 职责 |
| --- | --- |
| `H:/Engineering/BBLife/repository` | 唯一源码和 Git 历史权威，日常开发/集成 |
| `H:/Engineering/BBLife/test-environment` | 隔离 Python、虚构测试数据与配置 |
| `H:/Engineering/BBLife/production` | 唯一正式运行实例目标，与仓库物理分离 |
| `H:/Engineering/BBLife/protected-backups` | 保护备份及必要恢复资料 |
| `H:/Engineering/BBLife/reports` | 工程审查、实施、验收与发布记录 |

旧项目 `H:/GPT/lifeos` 在新版接管和恢复验证前保留为现用数据/旧环境及回滚参考，不接受新版日常开发，不改名为另一个正式目标，不提前清理。现有 database-audit/git-staging 是受保护历史资料，不因简图省略就删除。

## 当前状态与下一步

- 仓库根提交 fe4ca15cbffe819bb23f248b87b941932c2e8749 保留。HabitLog 修复、B2 模型退役、0056及D1收敛已进入核心基线932e7a98；develop工作区的D3适配尚待验收与提交。
- 正式旧库的 B4 已验证状态是0055、两个退役表各0条；正式0056尚未执行。维护窗口、配置、代码/数据配套和执行授权均须再次确认。
- D0 文档固化与 D1.3 核心源码收敛已完成；D2 核心 Git 基线 932e7a98 已提交并上传私有 GitHub 仓库。D3 已按批准范围准备独立环境及启动适配，待验收；D4备份解耦、D5数据接管、D6旧环境退出及E正式验收仍待逐阶段批准。
- 候选保留13个核心模型，新增0057/0058退役迁移；空库重建和虚构旧结构升级已验证。正式数据库迁移须按实际起点另行批准，不能沿用“仅0056”清单。历史工程报告保留原文。
- 工作台目标在同优先级、同创建时间时，以主键倒序稳定排序。固定并列时间戳测试已先复现失败，修复后3项定向测试通过；按用户批准未重跑全量。D1.3原有99/100结果保留，不改写为本轮全量通过。

production现已准备目录骨架及独立环境，尚未部署源码或接管真实配置/数据库，未启动正式实例。核心基线已提交上传，develop已建立；外部备份系统与正式库均未改变。隔离虚构验证单独记录。

## 配置与运行边界

目标production布局为 app/、.venv/、.env、data/db.sqlite3、.browser-backups/、logs/、releases/。源码只从验收Git版本按发布manifest生成，不复制整个repository，不在production维护第二套Git历史。

当前配置实现可通过进程变量 `BBLIFE_ENV_FILE` 指定已存在的绝对配置文件，通过 `DJANGO_DATABASE_PATH` 指定绝对数据库路径。进程环境优先于选定文件，空环境变量也优先；程序不自动生成或轮换密钥。配置缺失/空密钥会拒绝启动。

当前允许的文件项为 DJANGO_SECRET_KEY、DJANGO_DEBUG、DJANGO_ALLOWED_HOSTS、DJANGO_TIME_ZONE、DJANGO_DATABASE_PATH、DJANGO_BROWSER_BACKUP_ROOT；一行KEY=VALUE，支持整行注释和成对引号，不执行Shell或变量展开。真实配置与Git隔离，示例空值不能上线。

**当前BASE_DIR仍是源码根。** 将源码放到production/app后，必须在D3明确选中production/.env和production/data/db.sqlite3；缺省app/.env、app/db.sqlite3不是正式路径契约。浏览器导出可通过 DJANGO_BROWSER_BACKUP_ROOT 外置，未设置时仍随 BASE_DIR。D3 新增正式启动入口及生命周期日志；production 当前只有环境骨架和模板，app、真实配置与数据库仍待验收版本发布及后续接管。详见部署文档 D3 节。

同一实例升级不随意更换原SECRET_KEY，不复用测试密钥；来源未知则停止配置接管。正式环境的独立venv在D3获准后创建或验证，不直接移动旧venv。旧venv仍被外部手动备份入口引用，保持原样直到D4/D6批准。

正式启动和迁移须分离。现有 scripts/run_windows.bat / start_windows.py 是开发入口，会自动迁移，缺少环境时还可能安装依赖；--check也不能视为获准的正式安全预检。本文件不提供自动运行这些旧入口的操作步骤。

## 备份与恢复

外部统一备份与项目内浏览器导出分别核验。外部Run-Backup.ps1、backup.py、project_archive.py及现役任务仍有旧项目路径或解释器依赖；D4需在批准后指向production并验证一致性、成功记录和独立恢复，不能只改一个目录名。

SQLite使用backup API等一致性方法，不复制正在写入的裸主文件。保护代码版本、配置来源、数据库迁移、文件摘要和浏览器最近成功导出；数据库与浏览器导出不能相互替代。关闭页面或导出失败时不能声称已捕获最新草稿。

旧 scripts/restore_windows.bat 会直接覆盖根库，不符合新实例布局与保护流程，不得自动执行。恢复到新隔离位置验证，与真实恢复覆盖正式库分别批准。正式接管并验证新备份恢复前，不解除旧备份来源或清理历史归档。

## 开发、Git与验证

main只接收已确认、验收的V1.0核心产品；develop在D2验收并获准后建立，feature/*承载独立任务、release/*负责冻结验收。提交、分支、远程认证与推送分别批准，不重写根历史，不自动覆盖已验收未提交补丁。

测试使用明确的隔离配置和虚构数据库，不能连接正式库。真实来源副本核验属于另批授权。Python、JavaScript、浏览器、权限、Blackboard及日周复盘均记录真实结果；代码测试通过不替代正式运行和恢复验收。

Windows Desktop与Docker Self-hosted继续共用核心源码；小米Linux测试/后续环境、桌面包装和容器发布链路仍按需建设，不把规划当已部署能力。WSL不是必要开发/恢复链路。

## 工程文档

- [协作规则](AGENTS.md)
- [架构与决策](docs/ARCHITECTURE.md)
- [开发、Git与测试](docs/DEVELOPMENT.md)
- [正式实例与部署边界](docs/DEPLOYMENT.md)
- [发布清单与部署manifest设计](docs/RELEASE_MANIFEST.md)

V2取代此前将旧项目改名作为正式运行目标及保留全部历史功能进入main的路线；历史报告保留原文，当前工程规则以本组文档为准。
