# BBLife 正式实例、部署与恢复

Windows 首发源码口径（2026-12-03）：新用户默认数据目录为 `%LOCALAPPDATA%/BBLife`，程序放在独立目录；`scripts/start_local.py` 使用独立数据目录，旧正式实例仍由下文原入口启动。当前源码的完整 ZIP 为数据库一致性快照加清单，账户及已保存的界面设置都在数据库中，不再把浏览器临时草稿视为恢复必需项。下文 production 布局与历史部署记录只描述现役正式实例，不能直接套用到未来 Windows 发行载荷。

外观自定义源码补充（2026-12-02）：0060_user_appearance添加账户名称/标语及两个规范化图标字段，图标存SQLite，无新附件目录。图片依赖Pillow12.3.0已锁定cp310 Windows x64哈希，仅隔离venv安装；虚构预览已迁移并通过相关定向检查，production依赖/数据库未改。完整备份恢复仍留到封包前，须覆盖新增外观字段。

领域退出源码补充（2026-12-02）：按用户最新授权新增0059_retire_domains，移除领域表及目标/任务领域字段，保留目标任务本身。只在虚构数据库完成迁移与相关业务9项定向验证，本机production未部署或迁移。当前备份/恢复及更新测试已按用户要求留到封包前统一验收，不以旧0058专项结果代表0059通过；原正式版本历史说明继续保留。

手动更新源码准备（2026-12-02）：`scripts/prepare_update.py` 从完整备份在新实例准备迁移后的副本，只接受核心收敛0058之后、当前代码已知且可正向迁移的状态；不改旧实例，不部署或切换程序。当前开发版本 `1.0.0-dev`，备份区分实例与工具版本，启动预检校验已记录版本。模拟新版迁移及失败保护仅在临时虚构实例演练，不代表正式更新或安装包已交付；实际操作计划与边界见 [Windows 首发准备](WINDOWS_FIRST_RELEASE.md)。

源码首发准备已增加独立本机备份/恢复入口：`scripts/backup_instance.py` 导出标准布局业务库一致性快照与有效浏览器导出，不读取 `.env`，不含运行程序；`scripts/restore_instance.py` 校验后仅恢复到不存在的新目录，生成新本机配置，沿用原账户密码，不自动迁移或覆盖，不自动写入浏览器存储。未完成实例会被启动预检拒绝。整实例包含所有账户，网页不提供该下载。当前只用虚构数据验证本机导出/恢复，没有运行于 production，实际异机及浏览器恢复未验收。使用与边界见 [Windows 首发准备](WINDOWS_FIRST_RELEASE.md)。

Windows 新用户初始化补充（2026-12-02）：源码级 `scripts/initialize_instance.py` 可准备全新数据实例，默认 `%LOCALAPPDATA%/BBLife`，也可显式指定新绝对路径。只允许不存在的目标，失败保留现场，重复执行不覆盖；不替代本页正式启动器，不更新已有实例。空库登录已引导创建第一个普通本地账户，有任意账户后入口关闭；设置页支持确认当前密码后创建其他普通账户及修改自己的密码，不需要后台权限。尚未交付运行载荷或安装包。详见 [Windows 首发准备](WINDOWS_FIRST_RELEASE.md)。本机 production 配置与路径不变。

状态同步：2026-11-28。D3 环境建设、D4 备份解耦、D5 数据接管与独立恢复验证已完成。本文取代旧准备阶段状态说明；历史工程报告不回写。

## 当前实例

唯一正式根为 H:/Engineering/BBLife/production：app 是受审运行载荷；.venv 是独立正式 Python；.env 是私密配置；data/db.sqlite3 是真实库；.browser-backups 为导出；logs 为日志；releases 为版本记录。根级本机 BAT、说明与维护手册不属于 Git 发布载荷。

日常地址 <http://127.0.0.1:8000/>。Waitress 仅监听 loopback，WhiteNoise 从 app/staticfiles 提供收集后的静态文件，包括 admin 资源。没有新增 Windows 服务、开机自启或公网入口。

```powershell
# 正式启动；前台按 Ctrl+C 停止本次进程。
& 'H:\Engineering\BBLife\production\.venv\Scripts\python.exe' -B 'H:\Engineering\BBLife\production\app\scripts\start_production.py' --instance-root 'H:\Engineering\BBLife\production'
# 只读预检，不监听端口。
& 'H:\Engineering\BBLife\production\启动BBLife.bat' --check
```

启动要求现有配置、现有数据库、指定目录、静态资源、DEBUG=0、loopback hosts 和迁移集合匹配。永不自动建库、迁移、安装依赖或“修复”。旧开发启动器与 restore_windows.bat 不能用于正式实例。

## 配置与依赖

正式入口显式选根级 .env。允许项：DJANGO_SECRET_KEY、DJANGO_DEBUG、DJANGO_ALLOWED_HOSTS、DJANGO_TIME_ZONE、DJANGO_DATABASE_PATH、DJANGO_BROWSER_BACKUP_ROOT。数据与导出需匹配实例绝对路径。进程同名变量优先于文件；配置格式不执行 Shell 或变量展开。

原 SECRET_KEY 已安全延续并单独本机保护，不输出、不写 Git/普通日志、不生成替代密钥。外部项目归档排除 .env/.venv，恢复环境需另行保护配置并按锁文件重建。

Windows 依赖以 requirements-windows.lock 的版本/哈希为准；重建使用独立环境和 --require-hashes，发布准备执行 collectstatic。现用 .venv 不因普通 Bug 修复自动升级/重装，不直接复制旧 venv 作为有效恢复。

## 当前版本与发布原则

当前发布 bblife-core-7e281cc7-20261128，源码 7e281cc7f96995d5f1af16f3687d18c417f70ab0，250 个运行文件，core 节点0058。以后通过 releases/active.json 和对应 release-manifest/deployment 记录核实。文档修改不会自动更新运行载荷。

从受审 Git 引用按白名单生成 app，逐文件摘要核验；不整仓覆盖、不镜像删除，不把运行数据反向同步入 repository。部署、启动、迁移分开，没有现成的自动更新服务。源码回退不会恢复业务数据。

## 备份与恢复

外部备份工具位于 C:/Users/Lenovo/Documents/ChatGPT/本地电脑配置修改/backup-system。BBLife 来源已为 production，手动入口使用 D:/Anaconda3/python.exe，与旧项目 .venv 解耦。项目备份已于2026-11-28改为每天20:00，保留14次成功批次；任务名称已统一为Legion-Xiaomi-Projects-Daily。

2026-11-28 项目批次 /data/backup/legion/projects/2026-11-28 已成功，并在独立目录验证 250 个运行文件、13 个核心模型及21份浏览器导出。此为该批次证据，不保证之后每次备份均成功。成功以回执和校验为准；同日期成功批次拒绝覆盖；保留最近14次成功项目备份。

SQLite 使用 backup API 一致性快照；浏览器最新成功导出另保护；私密配置单独安全保存。未导出的草稿不能假定已保护。恢复先在新目录验证摘要、结构、关系及版本，再决定真实覆盖；覆盖前停写并保护失败后新增数据。禁止用普通复制覆盖运行中数据库。

## 旧环境与暂缓项

H:/GPT/lifeos 原库、旧源码/环境/Git/浏览器原档保留，已退出正式使用。旧 BAT 停用，手动入口限127.0.0.1:18000，独立 Cookie 名；不是备用同步主库。D6 清理未授权。

跨浏览器真实导入、旧 SW 退役部署按用户决定暂缓。安装包、Docker/公网/TLS/自动升级等不是已部署能力。

当前证据：工程根 reports/d5-cutover-20261128/report.json、reports/legacy-isolation-20261128/report.json、reports/acceptance-20261128/focused-131247-141068.json；常用命令见 production/常用命令与配置.md，完整手册见 production/维护手册。


## 2026-11-28 迁移后备份复核

用户已批准保留现有日期目录，项目改为每日20:00及14次保留，WSL月计划不变，不新建 legion-baselines，不删除历史备份，不覆盖正式数据。项目任务现为每日20:00（北京时间），下一次为2026-11-29；任务已启用但尚无定时执行成功证据。当前用户须登录、电脑开机、交流电及网络可用；不主动唤醒。

外部 backup.py 已补齐两个 repository 的独立归档；production 是正式数据来源，旧 lifeos/BB-Trading 不重复采集。BBTrading 普通归档保留 releases/active.json，其他发布目录、config、runtime、logs、data/providers 继续排除；依赖、凭据及私密配置仍不进入普通项目包。Git不代替业务或浏览器数据备份。

本轮仅对两项目生成本机完整备份：`H:\backup\legion-staging\projects-local-20261128-201119-9fd4c6f3`。SHA256清单逐项通过并在全新隔离目录恢复源码、业务文件和浏览器导出；BBLife SQLite完整性及外键检查通过。实际计数、路径和时间见工程根 `reports/backup-review-20261128-201119-9fd4c6f3/local-backup-verification.json`。备份范围不含私密配置、运行环境或CLI登录；未做真实浏览器覆盖导入、依赖重建或整套应用启动恢复。

本轮没有远端上传。远端2026-11-28日期已经占用：它覆盖BBLife新production，但BBTrading仍是旧工程。不得删除或覆盖该批次强行重跑，不得伪造未来日期。由现有日任务在新日期生成下一异机批次；届时还须核对回执、来源、浏览器时间及载荷校验。当前本机副本不能防H盘整体损坏，也不能因为预检通过就标为异机完成。

本机 projects-local 批次是明确保留的本轮恢复点，不是远端成功回执；不自动清理，也不能用次日 --resume（现有恢复上传要求同日）。确认新远端批次通过验证后，才提出准确路径的清理清单。

私密保护缺口：BBLife既有 `protected-backups/d5-cutover-20261128/instance-private` 权限较宽；用户明确暂不收紧，因此本轮未改权限、未往该目录增加配置副本。私密配置独立异机/离线加密保存仍待确定；不得把旧保护副本存在写成已具备整盘灾难恢复。模型凭据未配置时无需凭空创建；已有API Key可重新配置，CLI正常重新登录，不复制Cookie或登录令牌。

BBTrading现役config及两个既有业务令牌已作为4个文件复制至本机 `H:/Engineering/BBTrading/protected-backups/current-config-20261128-201119-9fd4c6f3`，字节校验通过，目标父目录现有权限仅限用户/SYSTEM/管理员；未修改权限、未输出值、未上传。该副本不是持续自动配置备份，配置变更后须另行保护。

本轮现役 `Run-Backup.ps1 -Kind projects -Check` 已通过：26份BBLife及14份BBTrading导出、本机空间、小米连接及目标空间符合预检。它没有执行归档上传，不能作为下一次任务成功证据。该本机验证阶段未改任务；随后已批准并完成项目每日20:00/14次保留调整，WSL不变。

历史保留：远端11月25日、28日及迁移前必要数据/配置组合暂留。新覆盖完整、至少两个连续新实例成功批次、隔离恢复验证和必要历史恢复点保护满足后，才按具体删除授权精简。恢复解包件、失败暂存、重复文档/构建产物先列候选；不能按文件名、JSON类型或Git上传成功判定可删。旧lifeos清理及BBLife跨浏览器专项继续暂缓。小米自身与WSL备份单独管理。


## 项目备份日计划（2026-11-28生效）

项目备份已改为每天20:00（北京时间），小米保留最近14次经校验成功的项目批次；这是成功次数，不保证恰好覆盖14个日历日。WSL仍为每月首个周日21:00、保留2次。项目任务名称为 Legion-Xiaomi-Projects-Daily，实际触发器为Daily；旧Weekly任务已移除，只有一个项目任务。

下一项目计划时间为2026-11-29 20:00。原执行入口、当前用户登录、交流电/网络要求、不主动唤醒、错过允许补跑及运行锁均保留。小米接收端与本机副本的projects保留值均为14；后续上传校验成功时才按规则轮换，损坏/未知批次不计入成功数。本次没有启动备份、上传或真实历史清理；5项接收端虚构数据测试通过，WSL任务XML核对未变。

归档读取已保存到磁盘且未被排除的文件，Git未提交/未跟踪文件也可纳入；编辑器未保存内容、测试环境、私密配置及依赖等排除项不会因此自动备份。浏览器仍依赖应用成功导出，本次未改变其导出机制。本机暂存区仍不是定期保留本机副本的计划。

回滚原件和核验记录在 C:/Users/Lenovo/Documents/ChatGPT/小米工作站/backup-daily-20261128；远端接收脚本原件为 /home/bb/legion-backup/receiver.py.before-daily-20261128。回滚会改变现行策略，须按后续授权执行，不自动恢复旧周期。


## 最新备份方案（2026-11-30已实施，优先于旧备份交接）

W1每天20:00/14次，仅完整保护BBLife、BBTrading、BBTools。含全部Git分支与登记worktree的已保存修改、实际数据实例、SQLite一致性快照、浏览器有效导出、配置私密包及离线运行恢复材料。旧H:/GPT五项目及六个WSL项目退出W1；W2完整WSL月度/2次保留。
BBTools真实数据在test-environment主/园艺/财务三个实例，均已纳入；笑杯无自动导出，用户确认当前无需要保存历史。私密包以独立归档和受限目录权限保护，未静态加密，不进入Git。原BBLife宽权限旧保护区按用户决定不改。
W3 Windows拉取已停用；小米BBTrading应用备份保持暂停，Kuma备份已暂停但监控不停止；Portainer、系统默认备份继续，BBLife验证不加定时。个人资料不新增备份，历史资料不清理。
11月30日W1已成功上传并取回，在新目录重建3个Python环境，7个Git工作目录和数据恢复通过，6次隔离HTTP启动检查通过，测试进程已关闭；未覆盖正式数据或调用付费模型，未执行真实浏览器覆盖导入。今天基线恢复优先用小米/home/bb/legion-backup/recovery-tools-20261130.zip修订工具；不覆盖日期批次。
用户查看总览：C:/Users/Lenovo/Documents/ChatGPT/小米工作站/备份现状与恢复指南-20261130.txt；实施与回滚证据：backup-consolidation-20261130。新机器须先准备Windows及匹配基础Python；不宣称Windows整机或账号登录可直接恢复。
