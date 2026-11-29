# BBLife 项目协作约定

本feature分支增加小米Docker独立验证入口，见docs/SELF_HOSTED.md。Windows仍为正式权威；不导入正式数据，不自动合并/发布或接入既有监控。原repository的三份未提交备份文档更新不在本分支，后续合并须保留。Server使用config.server_settings；Windows默认入口与迁移不变。

2026-11-29小米虚构数据技术验收已通过，运行源码0f532c4，入口https://192.168.5.13:8441；后续文档HEAD不是运行镜像。独立恢复容器已停止；验证实例restart=no，无新增定时或监控。真实浏览器交互待用户试用，长期运行与合并另行决定。备份及验收回执见docs/SELF_HOSTED.md，既有Windows正式数据不迁移。

适用 `H:/Engineering/BBLife/repository`。长期架构依据为 2026-11-27 BBLIFE-2.5.5-ENGINEERING-V2；当前状态同步于 2026-11-28。用户当前明确指令优先于历史文档；已有具体授权持续有效，小型低风险改动不重复申请确认，工具审批仍须遵守。

## 接手时先读

先读 README 的当前状态、与任务相关的 docs；涉及正式实例时核对 `H:/Engineering/BBLife/production/releases/active.json` 及其发布清单，查相关最新报告。不要自动读取真实 .env、账号密码、密钥、Cookie 或浏览器私人正文。

本机维护手册入口：`H:/Engineering/BBLife/production/维护手册/00-阅读入口与当前状态.md`。它不是源码权威；路径以本机实际存在为准。仓库文档可随 Git 迁移，本机报告和配置不会自动跟随 clone。

## 当前已完成与暂缓

- D0 架构固化、D1 核心收敛、D2 Git 接入、D3 独立正式环境、D4 备份解耦、D5 真实数据接管及异机恢复验证均已完成。
- 正式实例是 production，部署源码提交 `7e281cc7f96995d5f1af16f3687d18c417f70ab0`，core 节点 `0058_retire_legacy_domains`；实际后续版本由 active.json 核实。
- 2026-11-28 精简技术验收通过，用户反馈正常使用；不要宣称全部功能或本轮全量测试全部通过。历史全量 99/100 后，排序修复 3 项定向回归通过。
- 跨浏览器真实导入专项、旧 SW 实际退役与 D6 旧目录清理均由用户暂缓。不要自主恢复这些任务或把它们当本次迁移尚未完成。
- README、AGENTS 和 docs 已同步迁移完成状态；不把旧“D3 未部署”“正式库仍是0055”等状态继续当现状。提交与推送状态通过实际 Git 检查核实。

依据：`reports/d5-cutover-20261128/report.json`、`reports/acceptance-20261128/focused-131247-141068.json`、`reports/legacy-isolation-20261128/report.json`（均位于工程根而非仓库内）。历史报告原文保留。

## 产品与技术边界

- 保持 Django 5.2 单体、core App、SQLite、Templates、原生 JS/CSS。目标→阶段计划→任务→行动→习惯→日历→日/周复盘为核心闭环。
- 保护 HabitLog.note 与 notes、Task.actual_minutes 与 estimated_minutes、BlackboardNote、用户隔离及核心关系；Blackboard 不是退役 BB NOTES。
- TimeLog、PeriodReview、生活中心及已批准的小插件退出已实施，历史迁移完整保留；不能因旧文件名/历史模型曾存在而恢复范围或再删历史迁移。
- 不开放注册、不新增外部 AI、微服务、Redis/Celery 等无需求组件。Windows 与未来 Linux/Docker 共用源码；安装包、镜像和 CI 发布不是已交付能力。WSL 不是必要链路。

## 唯一目录权威

- `H:/Engineering/BBLife/repository`：唯一源码/Git 权威，日常开发；不存正式数据、密钥、venv。
- `H:/Engineering/BBLife/test-environment`：隔离测试；普通测试只选虚构数据。历史真实来源副本（如 B3.2）不得自动用于普通测试或清理。
- `H:/Engineering/BBLife/production`：唯一真实运行实例；布局 app、.venv、.env、data/db.sqlite3、.browser-backups、logs、releases。根级 BAT/说明/维护手册为本机资料，无独立 Git。
- `protected-backups`、`reports`、`database-audit`、`git-staging`：继续保护，不因未入简图而删除。
- `H:/GPT/lifeos`：保留历史，不接受新版日常开发；旧 BAT 停用，旧手动 runserver 限 127.0.0.1:18000，旧 Cookie 独立命名。旧写入不会同步新版。清理需具体授权。

## 开发、Git 与发布

- main 为稳定发布基线，develop 为日常开发/集成；feature/* 按任务使用，release/* 仅在需要冻结验收且继续并行开发时创建。分支不等于实例，不自动部署。
- 保留根提交 `fe4ca15cbffe819bb23f248b87b941932c2e8749` 和历史；不 reset --hard、不强推、不覆盖未提交成果。仅按任务审查并暂存具体文件，不能用 git add . 代替内容审查。
- 提交/推送等按用户实际授权执行；未授权上传时不自动推送，不索要或输出凭据，不改全局身份或认证以掩盖问题。
- 从受审 Git 版本按白名单生成 app 载荷，记录 SHA256、来源提交、迁移与验证结果。不整仓覆盖 production、不用镜像删除，不覆盖 .env、data、venv、浏览器导出、日志或发布记录。
- 本次文档同步不改变已经部署的 7e281cc7 运行版本。后续功能/发布变化同步 README、AGENTS 和相关 docs；历史报告不改写，新增报告记录新事实。

## 数据、配置、运行与恢复

- 正式启动入口 `app/scripts/start_production.py --instance-root ...production`；--check 只读预检。启动不建库、不迁移、不安装依赖，缺失或歧义即停止。
- Waitress 监听 127.0.0.1:8000，WhiteNoise 提供收集后的静态文件。当前无新增 Windows 服务或开机自启，不因维护任务自行添加。
- 显式选择 production/.env 和绝对数据库、导出路径。进程同名变量优先；不读取输出私密配置，不更换原 SECRET_KEY、不使用测试密钥。
- 模型/结构变更用新增迁移；保留历史迁移，禁止 fake、手改 django_migrations、盲目 migrate 或直接 DROP 来消除版本不匹配。正式数据删除、覆盖恢复和结构迁移须先明确影响、保护和具体授权。
- 外部备份来源已为 production；解释器已与旧 .venv 解耦。SQLite 用一致性快照；浏览器导出单独核验；.env/.venv 不在外部项目归档中，私密配置单独保护。不得因为 Git 成功就声称数据已备份。
- 恢复先在新隔离位置校验，实际覆盖前保护当前数据、匹配代码/数据库/配置并确认停写。Git 回滚不恢复业务数据；反向迁移未必找回退役数据。

## 精准修改与验证

先追踪入口和必要依赖，只改需求相关内容；共享编辑器、日期处理、复盘日历等不按历史来源整体删除。避免无关重构、格式规范化、前端版本号变更。

测试必须指定独立配置和虚构库，不指向 production/旧正式库。历史编排器可能创建测试库、迁移和改写测试日志，先审查再使用；不要将所有 GET、导入 Django 或 manage.py 命令一概描述为零写入。

低风险改动运行必要定向检查；失败先复现修复后复验。报告注明本轮与历史结果、真实范围和未验证项，不用旧全绿替代新检查。文档专改检查内容、引用、差异和保护边界，不重跑应用全量。

遇路径、摘要、数据或依赖与预期不符，停止相关动作保留现场，不自动建库、升级、迁移或恢复覆盖。删除、正式覆盖、权限/网络/服务改动及外部上传仍遵循用户确认和工具权限要求。
