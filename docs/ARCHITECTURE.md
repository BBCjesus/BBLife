# BBLife Architecture V1.0

首发精简（2026-12-02）：用户已决定整体退出领域。当前源码移除 Domain 及目标/任务领域外键，新增0059_retire_domains；历史迁移保留，当前为12个核心模型。虚构数据迁移与相关业务定向验证通过，未迁移或部署production。详情见 `WINDOWS_FIRST_RELEASE.md`。

长期决策依据：2026-11-27 BBLIFE-2.5.5-ENGINEERING-V2。实施状态同步：2026-11-28。架构版本不是软件标签，也不表示未来交付能力已经实现。

## 产品和运行机制

Local-first 的目标与行动管理系统；目标、阶段计划、任务、日常行动、习惯、日历、Blackboard 与日/周复盘构成核心闭环。不开放注册，不接入外部 AI。

浏览器 → 本机 Waitress → WhiteNoise / Django 中间件与路由 → core 视图/表单/服务 → Django ORM → SQLite。模板、原生 JavaScript/CSS 形成界面。浏览器 localStorage 与服务器数据库是两类存储，导出 JSON 连接其备份流程，不等于实时跨设备同步。

保持 Django 5.2 单体与一个 core App；不引入无需求的服务拆分、插件平台或 Redis/Celery。Windows 当前承担正式运行；未来 Docker/Linux 与 Windows 共用源码。安装包、容器发布、跨设备同步和 CI 自动部署均未作为本次交付。

## ADR-021：唯一工程根与实例分离

`H:/Engineering/BBLife` 为工程根。repository 是唯一源码/Git 权威；test-environment 是隔离测试；production 是已接管的唯一正式实例；protected-backups 保存保护资料；reports 保存工程证据。database-audit/git-staging 继续保留。

正式布局：app（发布载荷）、.venv、.env、data/db.sqlite3、.browser-backups、logs、releases。根级便捷 BAT、说明和维护手册为本机资料，不进入源码 Git。无第二个正式 Git 仓库。

旧 H:/GPT/lifeos 已退出日常使用，原数据和历史保留；旧 BAT 停用，手动入口限 127.0.0.1:18000，独立 Cookie 名避免普通登录冲突。新版为 127.0.0.1:8000；不同端口不是 Cookie 安全边界。旧写入不自动同步新版，D6 清理暂缓。

## ADR-022：核心 main 与分阶段退役

当前源码12个核心模型：Project、Task、TimeBlock、CalendarEvent、Habit、HabitLog、DailyReview、WeeklyReview、WeeklyFocusTask、WeeklyFreeDay、UserSetting、BlackboardNote。已部署0058版本的历史模型数量不同，不能混为一谈。

已批准退役功能/模型及 tool_order 已退出新版，历史迁移完整保留；原库不删除。保护 HabitLog.note/notes、Task 两个时间字段和 BlackboardNote、用户隔离与核心关系。Blackboard 不属于退役 BB NOTES。

2026-12-01 起，main 是唯一长期分支和稳定发布基线；任务从 main 创建临时 feature/* 或 fix/* 分支，按需使用独立 worktree，验证后按授权合回 main。不再维护 develop，以减少当前个人开发流程的分支同步成本。原根提交及历史保留。D1/D2 收敛与已知排序修复已实施，不再描述为未提交候选。

## ADR-023：版本化发布与数据兼容

受审 Git 引用 → 发布白名单/生成静态资源 → SHA256 清单 → 受控发布 app → 独立数据与配置校验。不能整个 repository 覆盖实例，不能 /MIR 清理生产文件。

当前发布为 bblife-core-7e281cc7-20261128，源码 7e281cc7f96995d5f1af16f3687d18c417f70ab0，250 个运行文件；生产 core 节点0058。实际版本以 production/releases/active.json 及对应 manifest 为准。发布清单不是通用自动部署工具。

启动和迁移分离；原 SECRET_KEY 持久保存；缺库/缺配置/迁移不符即拒绝启动，不自动修复。数据迁移不能由“源码包含迁移文件”推导授权；不 fake、不删历史节点。

## 备份、验收与历史关系

D0–D5 已完成；真实数据迁移、2026-11-28 异机备份和独立恢复均有报告。SQLite 一致性快照、浏览器成功导出和私密配置分别保护。Git 不保护正式数据；代码回退与数据库恢复需要成套匹配。

精简技术验收通过，不等于本轮全量业务测试全部重跑。跨浏览器真实导入、旧 SW 退役和 D6 清理按用户决定暂缓。D 阶段编号用于本次工程组织，不是长期程序模块或以后每次更新都必须重复的审批流程。

ADR-018 全历史功能留 main、ADR-019 旧 Dev/Beta/Stable 改名路线已被当前工程根与核心范围取代；共用源码/独立数据原则保留。ADR-020 各设备认证独立、保护原仓库身份仍有效。

证据见工程根 reports/d5-cutover-20261128/report.json、reports/acceptance-20261128/focused-131247-141068.json。历史报告保留当时状态，不用旧“尚未接管”推翻当前事实。
