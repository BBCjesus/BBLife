# Docker 自托管：架构与设计边界

BBLife 自托管版让每位部署者拥有独立的数据实例。沿用 Django 单体、core、Templates、原生 JavaScript/CSS 和 SQLite；Windows 与 Docker 不各自维护业务分支。安装见 [从源码安装](DOCKER_INSTALL.md)，运维见 [维护与恢复](DOCKER_MAINTENANCE.md)。本轮完成源码、文档及 Linux Docker/Nginx 隔离集成验证，未发布镜像或部署日常服务。

## 请求路径

```mermaid
flowchart LR
    LAN[局域网浏览器] -->|HTTPS| G[Gunicorn]
    WEB[域名浏览器] -->|HTTPS| N[用户已有的反向代理]
    N -->|HTTPS 校验上游证书| G
    G --> W[WhiteNoise / Django / core]
    W --> D[(实例 SQLite)]
```

容器使用独立的 `config.server_settings` 和 `config.server_urls`。Windows 仍使用原配置和启动器。服务器入口关闭网页首次建号，账户由离线命令准备；不开放注册和第二账户创建，不需要 Django 后台管理员。

Gunicorn 单 worker、两线程，SQLite 本机文件；本版不提供横向扩展、共享数据库、多租户托管平台或自动同步。每个实例在自己的 Compose 项目、路径和端口运行。WhiteNoise 提供镜像构建时收集的静态文件。

## 镜像与实例分离

| 对象 | 位置 | 生命周期 |
| --- | --- | --- |
| 源码与静态资源、Python/依赖 | 镜像 `/app` 与运行时 | 只读，按受审提交构建和固定本地标签 |
| 应用密钥、精确 Host、时区、TLS 文件 | `/instance/config` | 私密持久化，只读挂载 |
| 数据库、维护锁 | `/instance/data` | 持久化可写，用户自行备份 |
| 旧浏览器导出兼容目录 | `/instance/browser-backups` | 为现有路径契约保留；当前 ZIP 不收录旧浏览器草稿 |
| 临时快照和恢复副本 | `/tmp` tmpfs | 随一次容器退出消失，需按数据量规划空间 |
| 完整业务 ZIP | 显式挂载 `/transfer` | 仅维护命令使用，独立保管，不在镜像中 |

容器 UID/GID 固定 1000，根文件系统只读，删除 Linux capabilities，不挂 Docker socket。Compose 限制 CPU、内存、PID 和日志大小。实例配置与源码严格分离，构建白名单排除 `.env`、数据库和私钥。

Python 基础镜像使用现有固定摘要，Linux amd64 依赖以 `requirements-linux.lock` 哈希校验。本轮未更新运行时版本、基础镜像或依赖锁，也未声称旧镜像已经包含本轮源码；后续依赖维护需重新审阅、构建和验证。

## 两种入口共用 HTTPS

局域网设备验证内部证书，域名浏览器验证代理的公网/自有域名证书；代理再验证容器上游证书。这样应用始终从真实 TLS 连接识别协议，不需新增“信任任意代理请求头”的运行模式。

会话和 CSRF Cookie 继续使用独立 `__Host-` 名称、Secure、同源 CSRF 验证；不添加 CORS 或通配可信来源。保留已有 `validation` Cookie 名以避免扩大兼容改动，名字不代表数据仍为测试实例。代理必须保留浏览器 Host。依据见 [Django 协议识别说明](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header) 和 [Nginx 上游 TLS 校验](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)。

本版不管理域名、外部代理、公网网络、证书续期、登录限流或外部访问策略。持有服务器文件和 Docker 操作权限的人能够操作该实例；应用登录不能隔离宿主机管理员。用户决定公网可达性，本仓库不会自动开放网络。

## 初始化与维护状态

`prepare` 是宿主机标准库脚本：只为不存在的新目录生成独立配置，拒绝已有目录和链接路径；证书由维护者准备。`initialize` 在一次容器中显式迁移空库，再用现有个人账户表单创建普通账户及界面设置。密码仅交互隐藏输入，不写测试账户文件。正常服务启动从不初始化或迁移数据。

Gunicorn 主进程在工作进程启动前独占数据目录操作锁，并重做预检；离线维护获取同一把锁。锁由操作系统在进程退出时释放，锁文件可以保留。服务未停时维护失败，不触发停服请求、不误杀其他实例。启动预检还要求存在活动账户，避免未完成建号的库进入服务。

业务导出复用 `core.instance_backup.export_instance`，恢复/升级复用 `core.instance_restore.restore_instance`；不另写 ZIP 格式或迁移引擎。升级先将备份还原到临时目录，验证并正向迁移副本，再发布至新实例的空 data。启动预检与用户验收通过后才切换访问入口，原镜像和原库保留以便回退。失败的新目录保留，不自动清空重试。

数据 ZIP 不含运行配置和证书，因此业务恢复与完整部署恢复是两个层次。复原整台机器需要数据 ZIP、受保护配置/证书、相匹配的源码/镜像，以及用户自己的代理配置；Git 不能备份业务数据。

## 验证边界

RN 后续增加的服务器数据库只读探测已并入统一源码：存活检查仍为 `/__health__/`，`/__ready__/` 仅检查必要表的可读性，不能替代写入、完整性和恢复验收。反向代理应拒绝该探测的公网访问，两种尾斜杠形式均在通用示例中返回 404。补丁与运维记录的对齐依据见 [RN Docker 源码对齐](RN_DOCKER_ALIGNMENT.md)。

2026-12-26 本机 Windows 离线虚构验证：`deploy.test_selfhost` 与 `deploy.test_server` 共 21 项通过，覆盖个人账户权限、拒绝重复初始化、ZIP 备份与新目录恢复、显式升级副本、密码重置与会话清除、业务正文保留、操作锁和同源代理请求。测试显式选择合成配置和虚构库。Python 语法、Compose YAML 及变量/挂载静态检查、文档相对链接和 Git 差异检查通过；这不是 Docker Compose CLI 或 Nginx 配置加载验证。没有使用真实数据或密钥，没有修改 Windows 程序和数据，没有远程上传或部署。

随后按用户授权，在小米完成真实 Linux Docker 构建、37 项定向、Gunicorn 主进程锁生命周期、Compose 重建持久化、Nginx 配置加载及实际 HTTPS 登录/保存/恢复验证。首轮容器均为无网络、无发布端口、无自动重启的一次性容器；仅修正验证脚本对只读 Nginx 临时目录/默认日志的适配，未修改应用运行代码。后续又按具体授权临时绑定两个局域网端口，在 Windows Edge InPrivate 完成浏览器登录、保存刷新、退出重登及直连/代理读取检查，复用已有 CA 信任，无证书绕过；验收后窗口与临时入口均已关闭，其他服务状态一致。详情、边界及源码指纹见[本轮隔离验证](DOCKER_VALIDATION_20261226.md)。公网入口和全新设备证书安装仍未验收。
