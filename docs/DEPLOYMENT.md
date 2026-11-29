# BBLife 正式实例、部署与恢复

本feature分支的Docker验证实例另见[SELF_HOSTED](SELF_HOSTED.md)。下文仍描述Windows正式环境，不授权将正式数据导入小米，也不代表该分支已合并或部署。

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

外部备份工具位于 C:/Users/Lenovo/Documents/ChatGPT/本地电脑配置修改/backup-system。BBLife 来源已为 production，手动入口使用 D:/Anaconda3/python.exe，与旧项目 .venv 解耦。项目周备份保持周日20:00，任务定义未因迁移重建。

2026-11-28 项目批次 /data/backup/legion/projects/2026-11-28 已成功，并在独立目录验证 250 个运行文件、13 个核心模型及21份浏览器导出。此为该批次证据，不保证之后每次备份均成功。成功以回执和校验为准；同日期成功批次拒绝覆盖；保留最近4次成功项目备份。

SQLite 使用 backup API 一致性快照；浏览器最新成功导出另保护；私密配置单独安全保存。未导出的草稿不能假定已保护。恢复先在新目录验证摘要、结构、关系及版本，再决定真实覆盖；覆盖前停写并保护失败后新增数据。禁止用普通复制覆盖运行中数据库。

## 旧环境与暂缓项

H:/GPT/lifeos 原库、旧源码/环境/Git/浏览器原档保留，已退出正式使用。旧 BAT 停用，手动入口限127.0.0.1:18000，独立 Cookie 名；不是备用同步主库。D6 清理未授权。

跨浏览器真实导入、旧 SW 退役部署按用户决定暂缓。安装包、Docker/公网/TLS/自动升级等不是已部署能力。

当前证据：工程根 reports/d5-cutover-20261128/report.json、reports/legacy-isolation-20261128/report.json、reports/acceptance-20261128/focused-131247-141068.json；常用命令见 production/常用命令与配置.md，完整手册见 production/维护手册。
