# BBLife 架构

BBLife 使用 Django 5.2、SQLite、Django Templates 和原生 JavaScript/CSS，围绕个人目标与行动管理构建。Windows 和 Docker 共用业务源码，各自使用独立启动入口与数据目录。

## 请求与运行方式

```mermaid
flowchart LR
    B[浏览器] --> W[Windows: Waitress / Docker: Gunicorn]
    W --> S[WhiteNoise 静态资源 / Django]
    S --> C[core 视图、表单与服务]
    C --> D[(SQLite)]
```

Windows 便携版在本机提供服务，浏览器访问回环地址；Docker 安装向导默认局域网 HTTP，可选 HTTPS，域名反代仍使用 HTTPS 上游。两种服务器配置与入口显式分开，不自动切换已有实例。服务器侧细节见 [Docker 架构](DOCKER_ARCHITECTURE.md)。

## 业务范围

| 模块 | 主要模型 |
| --- | --- |
| 目标与任务 | `Project`、`Task` |
| 时间与日历 | `TimeBlock`、`CalendarEvent` |
| 习惯 | `Habit`、`HabitLog` |
| 复盘与周安排 | `DailyReview`、`WeeklyReview`、`WeeklyFocusTask`、`WeeklyFreeDay` |
| 个人设置与黑板 | `UserSetting`、`BlackboardNote` |

业务数据按账户关联。首次建号及离线初始化创建普通个人账户，不授予后台管理员权限；不提供公开注册或新增第二账户入口。

## 存储与恢复

SQLite 保存账户、业务内容、图标和已保存的界面设置。浏览器临时草稿与登录状态不是业务备份的一部分。

程序与实例数据分离；更新程序不应覆盖数据库或私密配置。完整业务备份使用 SQLite 一致性快照及载荷校验清单；恢复和升级先检查备份，在新目录准备数据，保留原实例。Docker 的配置与证书需要另行保护。

不同安装之间没有自动同步或合并。多设备访问同一个 Docker 实例时使用同一份服务器数据，不代表 Windows 本地库与服务器库同步。

## 目录职责

| 目录或文件 | 职责 |
| --- | --- |
| `config/` | 配置、路由、实例预检和本地数据管理 |
| `core/` | 模型、视图、表单、服务、备份恢复及迁移 |
| `templates/`、`static/` | 模板、JavaScript、CSS 与静态素材 |
| `scripts/` | Windows 启动、数据工具、构建与验证 |
| `deploy/` | Docker 启动、Compose、HTTPS 与维护命令 |
| `docs/` | 用户、维护者和开发者文档 |
| `requirements-*.lock` | 对应平台的锁定依赖与哈希 |

历史迁移保留。正常启动检查现有数据状态，初始化与数据升级通过专用流程执行。项目不依赖 Redis、Celery 或外部 AI 服务；不提供共享数据库、多副本或多租户托管平台。

开发见[开发指南](DEVELOPMENT.md)，安装与数据边界见[部署说明](DEPLOYMENT.md)。
