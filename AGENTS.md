# BBLife 项目协作约定

依据：BBLIFE-2.5.5-ENGINEERING-V2，2026-11-27。本文件适用于 `H:/Engineering/BBLife/repository`；用户当前指令优先于历史报告和旧规则。架构目标不等于实施授权。

## 产品与技术边界

- BBLife V1.0 是 Local-first 的个人目标与行动管理系统。核心闭环：目标→阶段计划→任务→日常行动→习惯→日历→日/周复盘→目标调整。
- 核心范围：目标、任务、习惯、日历/时间安排、今日工作台、Blackboard、DailyReview、WeeklyReview、周计划及阶段安排。
- 保护 `HabitLog.note`、`HabitLog.notes`、`BlackboardNote`、`Task.actual_minutes`、`Task.estimated_minutes`、用户隔离及核心关系。Blackboard 不是 BB NOTES。
- TimeLog、PeriodReview、生活中心及已决定退出的健康/减脂/戒烟/财务/园艺/BB NOTES/仓位计算器/笑杯等模块、`UserSetting.tool_order` 不属于 V1.0。当前仍存实现须在 D1 分批批准退出，不因这条规则自动删除。
- 保持 Django 5.2 单体、现有 core App、SQLite、Django Templates、原生 JavaScript/CSS。不为目录整齐拆 App，不引入无明确需求的微服务、Redis、Celery 或插件框架。
- Windows Desktop 与 Docker Self-hosted 共用源码及产品版本；小米可承担 Linux 测试及后续环境。当前唯一正式实例目标以本文件目录契约为准，不能将旧 Stable/Beta 规划当已部署实例。WSL 可选，不是必要链路；阿里云只承载获准静态内容。
- 不开放公开注册；Django 认证、CSRF、服务端校验和按用户隔离保持。无外部 AI 功能，现有协议预留不等于已实现服务。

## 唯一工程权威与目录边界

| 目录 | 职责与边界 |
| --- | --- |
| `H:/Engineering/BBLife/repository` | 唯一源码和 Git 历史权威；日常开发/集成在此进行，不承担正式运行 |
| `H:/Engineering/BBLife/test-environment` | 隔离 Python、虚构数据库和测试配置；不得连接正式数据库或使用正式密钥 |
| `H:/Engineering/BBLife/production` | 唯一正式运行实例目标；与 repository 物理分离，不是第二个 Git 仓库 |
| `H:/Engineering/BBLife/protected-backups` | 经确认的保护备份、manifest 和必要恢复资料，不混入普通测试文件 |
| `H:/Engineering/BBLife/reports` | 版本化审查、实施、验收和发布记录 |

旧项目 `H:/GPT/lifeos` 在新版正式接管和恢复验证前原样保留，仍是现用数据/环境来源；不得在其中继续新版日常开发，不提前删除数据库、.venv、配置、浏览器数据或旧 Git。旧目录不再执行改名路线。后续归档/清理属于 D6，须独立批准。

现有 database-audit、git-staging 和历史工程证据继续保护，不因目标结构简图未列出就删除。真实来源副本审计不属于普通虚构测试；已知 B3.2 真实工作副本仍在 test-environment，后续整理需单独授权，不能当作合成数据自动选用。

## Git、main 与发布

- 保留根提交 `fe4ca15cbffe819bb23f248b87b941932c2e8749`，不 reset、覆盖工作区、重写历史或清理已验收未提交成果。
- main 的正式职责是经过验收的 V1.0 核心产品；本地与 GitHub main 已落地核心基线 932e7a98，包含 HabitLog/B2/D0/D1 成果；原根历史保留。D3 改动当前在 develop 工作区，须验收后提交，不能以旧 main 覆盖未提交适配。
- develop 已在 D2 基线之后按 D3 授权建立，负责日常集成；feature/* 承载独立任务；release/* 用于冻结验收。分支不等于实例，不自动触发部署。
- Git 提交、分支、合并、标签、GitHub 认证、远程创建与推送分别按授权执行；不得 git add . 代替逐项审查，不自动推送。保留已验收仓库身份，设备认证独立，不共享私钥。
- main 准入：核心范围明确、无新增已知回归、Python/JavaScript/必要浏览器结果清楚、模型与迁移一致、无真实配置/数据/venv、提交可追溯且可从 Git 重建发布清单。
- 既有首页排序失败保留修改前对照与复现记录；一次通过不等于修复，不跳过或改断言伪装通过。既有问题须单独登记并在产品验收中明确处理。
- 发布从受审 Git 版本按白名单生成，记录检出规则、SHA256、迁移与测试证据；禁止整个 repository 覆盖 production。实例配置、数据、venv、浏览器导出、日志及 .git 不进入源码发布包。详见 [发布清单设计](docs/RELEASE_MANIFEST.md)。

## 实例、配置与备份

- production 目标布局：app/、.venv/、.env、data/db.sqlite3、.browser-backups/、logs/、releases/。D3 已准备目录、独立 venv 与空密钥 .env.example；真实 .env、数据库及源码发布仍待后续批准。
- 当前源码 BASE_DIR 指向 app 根；外置 `.env` 需明确 `BBLIFE_ENV_FILE`，正式数据库需明确绝对 `DJANGO_DATABASE_PATH`。D3 已新增 DJANGO_BROWSER_BACKUP_ROOT 绝对路径支持和正式启动生命周期日志；production 目前只有环境骨架，尚未部署 app 或接管真实配置/数据库。
- 正式启动与迁移入口必须分离；启动失败不自动建库、migrate、安装依赖或修复。现有开发启动器会迁移，旧恢复脚本会覆盖数据库，不得当正式安全入口或只读检查运行。
- 原正式 SECRET_KEY 不随意更换，不用测试密钥；真实来源不明则停止配置操作，不输出密钥或凭据。环境文件/真实配置永不入 Git。
- 正式环境 .venv 的创建或验证在 D3 获准后进行；不能直接移动/复制旧虚拟环境便宣称可用。旧 .venv 仍有外部备份依赖，保持原样。
- 外部统一备份与项目内浏览器备份分别核验。D4 需审查 Run-Backup.ps1、backup.py、project_archive.py、现役任务、解释器、数据库与导出路径及恢复工具；恢复验证前不解除旧依赖，不清理历史成功备份。

## 分阶段授权与停止规则

| 阶段 | 当前制度 |
| --- | --- |
| D0 | 在获准范围更新架构文档、AGENTS 和发布清单设计；不改业务源码/数据库 |
| D1 | 每批先提交精确差异/共享依赖/数据影响，等待批准；源码退出和数据删除分开审批，不改历史迁移 |
| D2 | 核心基线、敏感信息/白名单/测试/可恢复提交审查；Git 与 GitHub 动作分别批准 |
| D3 | production 环境/配置/入口建设须确认，不启动旧入口指向新版数据库 |
| D4 | 外部备份程序/任务改造须确认，保留旧备份恢复能力 |
| D5 | 明确维护窗口、停写、版本/配置/保护备份后才能接管数据库及执行批准迁移 |
| D6 | 新实例接管并恢复验收后，另批审查旧项目归档/清理 |
| E | D 阶段完成后的正式验收，真实结果与历史结果分开记录 |

D1 可能增加 0056 之后的迁移；届时 D5 的旧“仅0056待执行”清单失效，必须按实际图重新审批，不能让普通 migrate 顺带执行其他未获准数据删除。D4 可先做解耦准备与隔离验证，实际备份来源切换须与 D5 唯一正式实例切换协调，不能提前中断旧保护。

任何摘要、数据库、配置来源或依赖与预期不符，停止对应操作保留证据，不自行改业务代码、重置库或恢复覆盖。不自动跨阶段。

## 精准修改与验证

- 修改前追踪视图、表单、服务、URL、模板和前端引用。不得按名称、历史来源或未发现引用直接删文件；复盘日历、日期工具、编辑器、布局等共享基础设施单独判断。
- 核心行为、富文本清理、黑板尺寸/草稿、目标任务/周计划关系和习惯追踪按产品约定保护；BB NOTES 退出不授权删除共享编辑器或双备注。
- 完整保留历史迁移；增量迁移先审查再在获准副本验证。禁止 fake、手改 django_migrations、直接 DROP 或以源码回滚代替数据库恢复。
- 测试使用隔离虚构数据；真实来源副本演练需另批路径/读写授权。不要把浏览器 GET 或导入 Django 一概视为零写入操作。
- 按实际风险运行必要检查，记录环境/范围/失败/未验证项。文档专改用文档与保护校验，不引用历史测试冒充本轮运行。
- .gitattributes 的检出规则保持；行尾规范化单独审核，不擅自 renormalize。没有新静态资源改动，不顺手变更前端版本号。

相关文档：[架构决策](docs/ARCHITECTURE.md)、[开发制度](docs/DEVELOPMENT.md)、[部署边界](docs/DEPLOYMENT.md)。
