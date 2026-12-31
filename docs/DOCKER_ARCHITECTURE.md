# Docker 自托管：架构与设计边界

BBLife 自托管版让每位部署者拥有独立的数据实例。沿用 Django 单体、core、Templates、原生 JavaScript/CSS 和 SQLite；Windows 与 Docker 不各自维护业务分支。安装见 [镜像安装与源码构建](DOCKER_INSTALL.md)，运维见 [维护与恢复](DOCKER_MAINTENANCE.md)。推荐向导从 GHCR 拉取固定摘要镜像，高级源码构建仍保留。

## 请求路径

```mermaid
flowchart LR
    LAN[局域网浏览器] -->|HTTP 默认 / HTTPS 可选| G[Gunicorn]
    WEB[域名浏览器] -->|HTTPS| N[用户已有的反向代理]
    N -->|HTTPS 校验上游证书| G
    G --> W[WhiteNoise / Django / core]
    W --> D[(实例 SQLite)]
```

HTTPS 使用 `config.server_settings` 和原服务器入口；HTTP 使用独立的 `config.server_http_settings`、`deploy/start_http.py`、Gunicorn 配置和健康检查。HTTP 需要新实例的明确配置标记，不能靠环境变量把原 HTTPS 入口静默降级。Windows 仍使用原配置和启动器。服务器入口关闭网页首次建号，账户由离线命令准备；不开放注册和第二账户创建，不需要 Django 后台管理员。

Gunicorn 单 worker、两线程，SQLite 本机文件；本版不提供横向扩展、共享数据库、多租户托管平台或自动同步。每个实例在自己的 Compose 项目、路径和端口运行。WhiteNoise 提供镜像构建时收集的静态文件。

## 镜像与实例分离

| 对象 | 位置 | 生命周期 |
| --- | --- | --- |
| 源码与静态资源、Python/依赖 | 镜像 `/app` 与运行时 | 只读，按受审提交构建；GHCR 固定摘要或高级构建的独立本地标签 |
| 应用密钥、精确 Host、时区、TLS 文件 | `/instance/config` | 私密持久化，只读挂载 |
| 数据库、维护锁 | `/instance/data` | 持久化可写，用户自行备份 |
| 旧浏览器导出兼容目录 | `/instance/browser-backups` | 为现有路径契约保留；当前 ZIP 不收录旧浏览器草稿 |
| 临时快照和恢复副本 | `/tmp` tmpfs | 随一次容器退出消失，需按数据量规划空间 |
| 完整业务 ZIP | 显式挂载 `/transfer` | 仅维护命令使用，独立保管，不在镜像中 |

容器 UID/GID 固定 1000，根文件系统只读，删除 Linux capabilities，不挂 Docker socket。Compose 限制 CPU、内存、PID 和日志大小。实例配置与源码严格分离，构建白名单排除 `.env`、数据库和私钥。

Python 基础镜像使用现有固定摘要，Linux amd64 依赖以 `requirements-linux.lock` 哈希校验。依赖维护需要重新审阅、构建和验证；已有镜像不会因源码更新自动改变。

## HTTP 与 HTTPS 边界

安装向导默认局域网 HTTP，不生成证书，使用独立且不带 Secure 标记的会话/CSRF Cookie；会话仍为 HttpOnly、SameSite=Lax，仍校验 CSRF 与精确 Host。HTTP 不加密连接，仅接受私有局域网或回环 IPv4，不用于公网入口。

选择局域网 HTTPS 时设备验证内部证书；域名浏览器验证代理的公网/自有域名证书，代理再验证容器上游证书。原 HTTPS 配置继续使用 `__Host-`、Secure Cookie 与 HTTPS 跳转，默认服务器入口和原 Compose 不改为 HTTP。代理必须保留浏览器 Host。依据见 [Django 协议识别说明](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header) 和 [Nginx 上游 TLS 校验](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)。

两种配置均不添加 CORS、通配可信来源或信任任意转发协议头。HTTP 维护必须显式指定 `--http`，并有匹配的配置标记；默认维护命令保留 HTTPS。已有实例不会因安装向导的新默认值自动切换模式。

本版不管理域名、外部代理、公网网络、证书续期、登录限流或外部访问策略。持有服务器文件和 Docker 操作权限的人能够操作该实例；应用登录不能隔离宿主机管理员。用户决定公网可达性，本仓库不会自动开放网络。

## 初始化与维护状态

根目录 `install.sh` 提供交互安装，复用 `selfhost.py` 的配置准备与账户初始化。独立 `deploy/Dockerfile.install` 安装工具镜像负责准备配置，并仅在 HTTPS 时生成内部 CA 和服务证书；安装后退出，不挂 Docker socket，也不改变应用镜像的依赖或原 HTTPS 启动默认值。宿主机仅需要 Bash、Git 与本机 Docker/Compose。

向导仅接受新目录，生成独立项目，保存两个镜像的固定摘要与来源提交、固定运行用 Compose 副本，并提供四个管理动作。配置与 CA 签发材料保留在安装目录，CA 私钥不挂入应用；已有目录、部分失败现场和用户数据不会被覆盖或自动升级。局域网入口绑定用户指定 IP，域名模式默认仅绑定回环地址，仍由既有代理提供外部入口。

`prepare` 是宿主机标准库脚本：只为不存在的新目录生成独立配置，拒绝已有目录和链接路径；证书由维护者准备。`initialize` 在一次容器中显式迁移空库，再用现有个人账户表单创建普通账户及界面设置。密码仅交互隐藏输入，不写测试账户文件。正常服务启动从不初始化或迁移数据。

Gunicorn 主进程在工作进程启动前独占数据目录操作锁，并重做预检；离线维护获取同一把锁。锁由操作系统在进程退出时释放，锁文件可以保留。服务未停时维护失败，不触发停服请求、不误杀其他实例。启动预检还要求存在活动账户，避免未完成建号的库进入服务。

业务导出复用 `core.instance_backup.export_instance`，恢复/升级复用 `core.instance_restore.restore_instance`；不另写 ZIP 格式或迁移引擎。升级先将备份还原到临时目录，验证并正向迁移副本，再发布至新实例的空 data。启动预检与用户验收通过后才切换访问入口，原镜像和原库保留以便回退。失败的新目录保留，不自动清空重试。

数据 ZIP 不含运行配置和证书，因此业务恢复与完整部署恢复是两个层次。复原整台机器需要数据 ZIP、受保护配置/证书、相匹配的源码/镜像，以及用户自己的代理配置；Git 不能备份业务数据。

## 健康与就绪检查

`/__health__/` 用于存活检查，不访问数据库，继续供容器健康检查使用。

`/__ready__/` 使用独立 SQLite 只读连接，短超时检查 `auth_user` 能否读取；成功返回 200，失败返回 503，不缓存、不输出数据库路径或异常详情，也不会因缺文件创建数据库。它只证明必要表可读，不能证明业务可写、全库完整或备份可恢复。

就绪探测仅供私有监控。通用 Nginx 示例对 `/__ready__` 和 `/__ready__/` 均返回 404，不应为探测单独开放后端公网端口。

部署验收还需要登录、保存刷新、重建持久化和隔离恢复。健康状态不能代替这些业务检查；支持范围见[安装文档](DOCKER_INSTALL.md)。
