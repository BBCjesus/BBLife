# Docker 自托管：镜像安装与源码构建

面向在自己的 Linux 设备保存个人数据的用户。每个实例一个个人账户，默认局域网 HTTP，可选局域网 HTTPS，也支持域名经现有反向代理访问。Windows 与 Docker 共用业务源码，不同步两端数据。许可见根目录 [LICENSE.txt](../LICENSE.txt)，使用前请阅读。

推荐安装向导从 GHCR 匿名拉取已发布镜像，无需本机构建；高级用户仍可从源码构建。相关文档：[维护与恢复](DOCKER_MAINTENANCE.md)、[架构与边界](DOCKER_ARCHITECTURE.md)。

## 推荐：安装向导

目标 Linux amd64 电脑或 NAS 需要 Bash、Git、Docker Engine 和 Compose v2，并能通过本机 Unix socket 使用 Docker。在终端执行：

```sh
git clone https://github.com/BBCjesus/BBLife.git
cd BBLife
bash install.sh
```

宿主机不需要另装 Python 或 OpenSSL；安装工具在一次性容器中准备配置，仅在选择 HTTPS 时生成证书。首次安装需要访问 GitHub、GHCR 及其镜像下载服务，不需要访问 PyPI 来安装依赖。NAS 请先准备上述工具并打开其终端；ARM64、远程 Docker 和 Windows Docker Desktop 不在本向导支持范围内。

### 镜像来源与下载

应用镜像：[bblife](https://github.com/BBCjesus/BBLife/pkgs/container/bblife)；一次性安装工具：[bblife-installer](https://github.com/BBCjesus/BBLife/pkgs/container/bblife-installer)。两个镜像均为 Linux amd64，公开匿名下载，不要求 GitHub 账户、个人令牌或 `docker login`。

当前版本标签分别为 `ghcr.io/bbcjesus/bblife:1.0.0` 与 `ghcr.io/bbcjesus/bblife-installer:1.0.0`，指向已发布的原镜像。版本标签用于识别发行物，不代表 Windows 和 Docker 由同一源码提交构建，也不会自动更新已有实例。

向导读取仓库中的[镜像发行清单](../deploy/images.env)，按固定 SHA256 摘要拉取，并核对架构和来源提交；不跟随 `latest`。镜像源码提交可能早于后续文档提交，以清单与安装生成的 `installation.json` 为准。

若拉取失败，先检查目标设备到 GHCR 的连接及 Docker 容器 DNS，不要关闭 TLS 验证或向他人提供令牌。向导在两个镜像下载并核对成功后才创建安装目录。高级源码构建见下文，需要另外访问基础镜像源和 PyPI。

### 局域网使用

1. 安装目录默认 `~/bblife`，可改为 NAS 上自己的新目录；上一级目录应已存在，路径使用英文字母、数字、下划线、横线和斜杠，不放在源码目录内。
2. 访问方式直接回车，使用 **1：局域网 HTTP**；填写该设备实际的局域网 IPv4，只绑定这个地址，端口默认 8000。
3. 填写个人账户名，按提示输入两次密码，密码隐藏输入。
4. 等待镜像拉取、配置与健康检查通过，使用显示的地址访问，例如 `http://192.168.1.20:8000/`，不需要证书。

HTTP 不加密登录与业务传输，仅用于可信局域网，不直接对公网开放。安装和运行预检仅接受私有局域网或回环 IPv4，不接受通配地址、公网 IP 或域名作为 HTTP Host；公网访问选择域名反代。

### 可选：局域网 HTTPS

选择 **2：局域网 HTTPS**，默认端口 8441。向导生成证书，访问地址如 `https://192.168.1.20:8441/`。首次使用前，从安装目录取得 **BBLife-CA.crt**，将其 SHA256 指纹与安装终端显示值核对，再在电脑或手机的证书设置中信任此 CA。向导不会自动安装系统根证书；不要通过忽略浏览器警告登录。只传递公开证书，不分享 `.key`、配置或整个安装目录。

镜像拉取或版本核对失败时尚未创建数据目录，排查后可重新运行向导。配置、建号或启动阶段中断时则保留提示和目录。向导发现已有目录会停止，不重建数据库、重置密码或自动升级；已有未完成目录需排查后另选新目录，原目录保留。

### 域名与已有反向代理

访问方式选 **3**，输入域名，例如 `life.example.com`。应用只绑定本机 `127.0.0.1`，上游继续使用 `https://127.0.0.1:所选端口`。域名反代不使用局域网 HTTP 配置。

向导不安装或修改反向代理。按[域名代理说明](#域名与已有-nginx)接入自己的代理；使用安装目录中的 `instance/config/ca.crt` 验证上游，按 `localhost` 校验名称，保留浏览器 Host。浏览器端使用域名自己的可信证书，无需信任内部 CA。示例文件中的 `/srv/bblife/instance-v1` 应改为实际安装目录下的 `instance`。

### 安装后的文件与管理

| 文件或目录 | 用途 |
| --- | --- |
| `instance/` | 应用配置、业务数据，以及 HTTPS 模式的服务证书；归容器 UID/GID 1000 使用 |
| `tls-authority/` | 仅 HTTPS：私密 CA 签发材料，不挂载到运行中的应用 |
| `BBLife-CA.crt` | 仅 HTTPS：供客户端核对并信任的公开 CA 证书 |
| `compose.env`、`compose.selfhost.yaml` | 本实例的固定镜像与编排；运行用副本不包含构建操作 |
| `installation.json` | 安装方式、协议、地址、两个镜像的摘要与源码身份，不含密码 |
| `manage.sh` | `status`、`start`、`stop`、`logs` 四个管理动作 |

例如 `bash ~/bblife/manage.sh logs` 查看日志。日常启动只使用本地固定镜像，不构建、不自动拉取新版；若自行清理了镜像，应按 `compose.env` 中的原摘要重新拉取，再启动。移动源码目录不影响管理入口；程序版本和数据升级仍按维护文档操作，不重新运行安装向导，也不自动切换已有实例的协议。HTTPS 服务证书有效期 365 天，CA 有效期 3650 天，需由维护者跟踪和续签；HTTP 没有证书续签步骤。向导不安装备份或其他宿主机定时服务。

## 高级：源码构建与手动 HTTPS 安装

下文使用源码本地构建，供需要自行控制目录、证书与编排的用户选择。向导安装不需要逐项执行这些手动步骤；以下示例使用 `/srv/bblife`，与向导默认 `~/bblife` 分开。

## 支持范围与准备

- Linux amd64；宿主机已安装 Docker Engine、Compose v2、Python 3.9+（含时区数据库）、OpenSSL 和 Git。安装这些软件按各项目官方文档完成。
- SQLite 放在本机磁盘；本版不支持共享数据库、多副本、NFS 数据目录、ARM64 或子路径部署。
- 镜像在用户机器构建；依赖下载需要访问 Docker 官方镜像源和 PyPI。运行中的应用不依赖这些服务。
- 一台服务器的 Nginx 反向代理是本文示例；代理已有，BBLife 不替用户安装代理、申请域名、开端口或修改防火墙。

以下均在目标 Linux 主机的 Bash 终端逐项执行，每步成功后再继续；失败即停止，不略过错误继续复制配置或启动。示例源码为 `$HOME/src/BBLife`，管理目录 `/srv/bblife`，实例 `/srv/bblife/instance-v1`，局域网地址 `192.168.1.20`，域名 `life.example.com`。请统一替换为实际值。数据目录必须在源码目录以外。不要将实例放入 Git 或公开分享。

## 1. 取得与标记源码

选择明确的源码提交安装并记录来源，不直接跟随分支更新已运行实例。

```sh
mkdir -p "$HOME/src"
git clone https://github.com/BBCjesus/BBLife.git "$HOME/src/BBLife"
cd "$HOME/src/BBLife"
# 将 REVIEWED_COMMIT 替换为实际受审提交。
git switch --detach REVIEWED_COMMIT
git status --short
git rev-parse HEAD
```

工作区应干净。保留完整提交号，后续本地镜像标签与它对应。

## 2. 准备独立实例

下列命令创建新的管理目录；若已有安装，按维护文档操作，不对已有实例重新初始化。

```sh
sudo install -d -m 0700 -o "$(id -u)" -g "$(id -g)" /srv/bblife
python3 -B deploy/selfhost.py prepare \
  --root /srv/bblife/instance-v1 \
  --host 192.168.1.20 --host life.example.com --time-zone Asia/Shanghai
cp deploy/selfhost.env.example /srv/bblife/compose.env
```

`prepare` 拒绝已有目标目录，生成独立持久化配置，不创建数据库或账户，不生成证书。只使用域名代理时可省略局域网 `--host`；只使用局域网时可省略域名。Host 不带协议或端口，时区使用 IANA 名称。首版安装助手支持 DNS 名称和 IPv4。

用编辑器修改 `/srv/bblife/compose.env`：

| 变量 | 填写内容 |
| --- | --- |
| `BBLIFE_PROJECT` | 本实例唯一的 Compose 项目名，例如 `bblife` |
| `BBLIFE_IMAGE` | 本地唯一标签，如 `bblife:local-完整提交号`；不得复用旧标签覆盖旧镜像 |
| `BBLIFE_SOURCE_COMMIT` | 上一步实际完整提交号 |
| `BBLIFE_INSTANCE` | `/srv/bblife/instance-v1` |
| `BBLIFE_BIND_IP` | 域名代理用 `127.0.0.1`；局域网直连用本机实际局域网 IPv4 |
| `BBLIFE_PORT` | 未占用的端口，如 `8441` |

该文件只存非秘密编排参数；不要把密码、密钥写入其中。`config/runtime.env` 是实例私密配置，不打印、不提交；不要用 shell `source` 执行它。两种访问入口同时启用时，绑定指定局域网地址，并把代理上游地址改为该地址。

## 3. 准备容器 HTTPS 证书

本节手动方案使用 HTTPS，健康检查访问 `127.0.0.1`。需要 `config/server.crt`（证书及中间链）、`server.key`（无口令服务私钥）、`ca.crt`（信任根），证书 SAN 必须包含 `127.0.0.1`，代理示例还要求 `localhost`。局域网直连需包含实际访问 IP 或 DNS 名称。

已有符合要求的证书可放到以上三个位置。没有时，可在此新安装中创建独立内部 CA；下列命令仅用于尚无证书的新目录。示例 CA 私钥只留宿主机，不挂入容器：

```sh
umask 077
mkdir /srv/bblife/tls-authority
openssl req -x509 -newkey rsa:3072 -nodes -days 3650 \
  -subj '/CN=BBLife private installation CA' \
  -addext 'basicConstraints=critical,CA:TRUE' \
  -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -keyout /srv/bblife/tls-authority/ca.key \
  -out /srv/bblife/tls-authority/ca.crt
openssl req -new -newkey rsa:3072 -nodes -subj '/CN=localhost' \
  -keyout /srv/bblife/instance-v1/config/server.key \
  -out /srv/bblife/tls-authority/server.csr
cat > /srv/bblife/tls-authority/server.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:localhost,IP:127.0.0.1,IP:192.168.1.20,DNS:life.example.com
EOF
openssl x509 -req -days 365 -sha256 \
  -in /srv/bblife/tls-authority/server.csr \
  -CA /srv/bblife/tls-authority/ca.crt \
  -CAkey /srv/bblife/tls-authority/ca.key -CAcreateserial \
  -extfile /srv/bblife/tls-authority/server.ext \
  -out /srv/bblife/instance-v1/config/server.crt
cp /srv/bblife/tls-authority/ca.crt /srv/bblife/instance-v1/config/ca.crt
openssl verify -CAfile /srv/bblife/instance-v1/config/ca.crt \
  -verify_ip 127.0.0.1 /srv/bblife/instance-v1/config/server.crt
```

最后应输出 `OK`。参数说明见 [OpenSSL req 官方手册](https://docs.openssl.org/3.0/man1/openssl-req/)。证书有效期需由维护者跟踪。只分发公开的 `ca.crt`，核对其指纹后由用户在各设备上决定是否信任；不要分发任何 `.key`。局域网设备需要信任内部 CA；域名代理的浏览器端使用代理自己的有效证书，不需要信任此内部 CA。

容器固定 UID/GID 为 `1000:1000`。仅对本次新建实例设置归属，不对其他目录递归改权限：

```sh
sudo chown -R 1000:1000 /srv/bblife/instance-v1
sudo chmod 0600 /srv/bblife/instance-v1/config/runtime.env /srv/bblife/instance-v1/config/server.key
sudo install -d -m 0700 -o 1000 -g 1000 /srv/bblife/backups
```

## 4. 构建、建号与启动

回到受审源码目录，定义当前终端使用的便捷函数：

```sh
cd "$HOME/src/BBLife"
dc() { docker compose --env-file /srv/bblife/compose.env -f "$HOME/src/BBLife/deploy/compose.selfhost.yaml" "$@"; }
dc config --quiet
dc build app
dc run --rm --no-deps app python -B deploy/selfhost.py initialize --username your-name
dc run --rm --no-deps -T app python -B deploy/start_server.py --check
dc up -d --no-build app
dc ps
```

初始化会在终端隐藏输入并确认两次密码；密码不通过命令参数、环境变量或账户 JSON 文件传递。创建的是普通个人账户，不是 Django 管理员。不开放网页注册或第二账户创建；初始化拒绝非空数据目录。应用沿用个人版的非空密码规则，建议自托管用户设置独立强密码。

正常启动只检查已有库与迁移，不自动建库或升级。Compose 配置了 `unless-stopped`，用户实际执行启动后容器可随 Docker 恢复运行；不会安装宿主机定时任务。`healthy` 只说明 TLS/WSGI 存活，还需用户登录，新增虚构内容、刷新并重建容器确认持久化。

## 5. 选择访问入口

### 局域网直连

选择指定局域网 IP 绑定端口并让客户端信任上述内部 CA，然后访问 `https://192.168.1.20:8441/`。以浏览器正常验证通过为准，不以跳过证书错误作为完成。不要使用明文 HTTP 登录。

### 域名与已有 Nginx

数据库可读性探测 `/__ready__` 和 `/__ready__/` 只供私有监控，示例中对两种形式均返回 404。保持原有 `/__health__/` 容器健康检查，不为监控开放后端公网端口；探测能力与限制见 [Docker 架构](DOCKER_ARCHITECTURE.md#健康与就绪检查)。

`deploy/nginx.selfhost.example.conf` 面向与 Docker 同一宿主机运行的现有 Nginx，按实际域名、浏览器端证书和路径调整后纳入用户已有代理配置。该示例只提供 443 HTTPS；若需要 80 跳转，应在现有代理上将 HTTP 直接跳转到 HTTPS，不能转发明文访问到应用。公网 DNS、证书续期、访问策略与登录限流由部署者管理；BBLife 不包含这些平台服务。

上游为 `https://127.0.0.1:8441`，开启证书校验，使用实例 `ca.crt`，按 `localhost` 验证上游名，保留浏览器 Host。不要改成 `proxy_ssl_verify off` 或添加通配可信来源。其依据见 [Nginx 上游 TLS 官方说明](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)。

若代理本身在其他容器中，`127.0.0.1` 指代理容器自身，不能照抄此上游。需由部署者显式设计私有网络连接和证书名校验；首版文档的可复制路径以宿主机 Nginx 为准。Docker 容器与宿主机端口的区别见 [Compose 网络说明](https://docs.docker.com/compose/how-tos/networking/)。

代理到应用仍走 HTTPS，因此无需信任 `X-Forwarded-Proto`，应用继续以真实连接判断协议，保留同源 CSRF 检查。参见 [Django 代理协议设置](https://docs.djangoproject.com/en/5.2/ref/settings/#secure-proxy-ssl-header)。

代理配置由用户检查成功后按自己的维护流程启用。验收域名 HTTPS 登录、保存与刷新，确认后端端口没有意外暴露；本仓库不自动修改网络或启停代理。
