# Docker 自托管：维护、备份、恢复与升级

安装前提见 [安装部署](DOCKER_INSTALL.md)，组件与数据边界见 [架构](DOCKER_ARCHITECTURE.md)。本文面向你自己的 Linux 实例，示例路径应替换为实际配置。已有实例应保留自己的编排、证书和备份设置，不直接用示例覆盖，不重跑初始化。

## 日常查看与停启

向导安装默认目录为 `~/bblife`，日常管理可直接使用：

```sh
bash ~/bblife/manage.sh status
bash ~/bblife/manage.sh logs
bash ~/bblife/manage.sh stop
bash ~/bblife/manage.sh start
```

若需要执行下文的离线备份或改密命令，向导用户使用安装目录中的编排定义 `dc`：

```sh
install_root="$HOME/bblife"
dc() { docker compose --env-file "$install_root/compose.env" -f "$install_root/compose.selfhost.yaml" "$@"; }
# 默认 HTTP 安装：离线维护也显式选择 HTTP
transport_args=(--http)
check_script=deploy/start_http.py
```

HTTPS 安装将上面两项改为 `transport_args=()` 和 `check_script=deploy/start_server.py`。两种入口不自动互相降级；HTTP 标记不匹配时会拒绝维护。

下文 `/srv/bblife` 是手动安装示例路径；向导用户需替换为自己的安装目录，并准备供 UID/GID 1000 写入的独立备份目录。不要将手动安装的 `dc` 定义覆盖上面的向导定义。向导保存的是固定摘要的运行用编排，不含构建操作；日常启动不会拉取新版本。更新源码目录或发行清单不会自动更新已有实例。

### 手动安装的命令入口

在目标 Linux Bash 终端中，按自己的路径定义。本文命令逐项执行，每步成功后再继续；导出、恢复或预检失败时停止，不继续粘贴启动或切换命令。

```sh
dc() { docker compose --env-file /srv/bblife/compose.env -f "$HOME/src/BBLife/deploy/compose.selfhost.yaml" "$@"; }
transport_args=()
check_script=deploy/start_server.py
dc ps
dc logs --tail 80 app
dc stop app
dc up -d --no-build app
```

日志只用于定位阶段，不在问题反馈中粘贴配置、Cookie、密码或私人内容。应用请求日志只记录状态码和耗时，代理示例关闭访问日志；用户自行添加的代理日志需自己管理。

`start_server.py --check` 检查已有 HTTPS 配置、TLS 文件存在、迁移和活动账户；HTTP 使用独立的 `start_http.py --check`，不要求证书。两者均不创建库、不迁移，真正连接检查由对应健康检查执行。状态健康不等于业务验收成功。

服务启动后持有数据目录的操作锁，离线命令获取同一把锁；使用中的实例拒绝维护，避免边服务边改密、恢复。正常停止通过 Compose 等待 Gunicorn 退出，不按端口批量杀进程。维护失败时先保留现场，不重跑初始化覆盖。

## 导出业务数据

先停止本实例，使用同一受审镜像导出，再恢复运行：

```sh
dc stop app
backup_name="bblife-$(date -u +%Y%m%dT%H%M%SZ).zip"
dc run --rm --no-deps -T --volume /srv/bblife/backups:/transfer \
  app python -B deploy/selfhost.py backup "${transport_args[@]}" --output "/transfer/$backup_name"
# 仅在导出成功后继续；失败时保留现场并排查。
dc up -d --no-build app
```

ZIP 使用 SQLite 一致性快照并检查完整性与外键；已有输出不会覆盖。包含所有已保存业务数据、用户名、密码哈希和界面设置；登录会话从快照中清除，不含浏览器临时草稿、程序、TLS 私钥或运行配置。ZIP 内置载荷大小与 SHA256 清单。应将备份保管到独立设备，并按下一节做恢复演练；本仓库不自动上传或清理。

**ZIP 是数据备份，不是整个部署的备份。** 另外私密保护：

- `instance-v1/config/`：持久化应用密钥、Host/时区及协议标记；HTTPS 还包含服务证书及私钥。
- `tls-authority/`：仅 HTTPS 内部 CA 方案，包含独立 CA 私钥；不挂进应用容器。
- `compose.env`、受审完整源码提交号、本地镜像身份，以及用户自己的代理配置和公开域名证书续期方式。

不要向 GitHub 上传上述私密材料或实际数据 ZIP。向导安装记录 `installation.json`、`compose.env` 的固定镜像摘要及 `dc images`；源码构建另外记录 `git rev-parse HEAD`。需要离线恢复时自行保留对应镜像导出和源码。通用安装不包含定时备份或证书续期服务，需要维护者自行安排并定期验证。

## 恢复到一个新实例

旧实例和备份保留，目标必须是全新实例：

1. 使用匹配源码和镜像，按手动安装准备新路径，例如 `/srv/bblife/instance-restored`，填实际 Host/时区。HTTP 目标在 `prepare` 命令加 `--http`，例如 `python3 -B deploy/selfhost.py prepare --root /srv/bblife/instance-restored --host 192.168.1.20 --http`；手动准备需要宿主机 Python，要求见安装文档的高级部分。
2. HTTP 目标不准备证书；HTTPS 目标按安装文档准备 TLS（可从受保护原实例复制匹配证书，不能覆盖旧实例）。仅为本次新目录设置 UID/GID 1000 与私密权限。`prepare` 为新实例生成独立应用密钥，旧会话不延续。
3. 新建 `/srv/bblife/compose-restore.env`，指定独立项目名、新实例、新的验证端口，并先绑定 `127.0.0.1`。镜像使用原匹配标签。该文件不是覆盖原 `compose.env`。
4. 不执行 `initialize`；用以下恢复命令导入已有账户和数据。

```sh
# 以下为 HTTP 恢复目标；HTTPS 目标去掉 compose.http.yaml，并清空 transport_args，改用 start_server.py
transport_args=(--http)
check_script=deploy/start_http.py
rc() { docker compose --env-file /srv/bblife/compose-restore.env -f "$HOME/src/BBLife/deploy/compose.selfhost.yaml" -f "$HOME/src/BBLife/deploy/compose.http.yaml" "$@"; }
rc config --quiet
rc run --rm --no-deps -T --volume /srv/bblife/backups:/transfer:ro \
  app python -B deploy/selfhost.py restore "${transport_args[@]}" --source /transfer/ACTUAL_BACKUP.zip
rc run --rm --no-deps -T app python -B "$check_script" --check
rc up -d --no-build app
rc ps
```

将 `ACTUAL_BACKUP.zip` 替换为实际文件名。导入器先在临时目录检查 ZIP 路径、清单、摘要、迁移和数据库，再发布到新数据目录；恢复不原地覆盖数据。校验失败不写业务库；若发布后检查失败，保留新实例现场，另选新目录重试。容器 `/tmp` 默认 64 MiB；数据较大时需显式增加该新恢复容器的 tmpfs 预算，至少能容纳解压库、副本迁移与快照的实际空间，不能把内存限制当作无限磁盘。

恢复后以原用户名和密码登录，检查实际内容、界面设置、保存刷新与重建后保留。备份数据格式与访问协议独立，目标协议由新配置明确指定；不要直接修改旧实例来切换协议。只有验证通过后，才由维护者决定是否切换访问入口；先停止旧实例，避免两份业务数据同时写入。回退时停止新实例，恢复旧编排入口和原镜像/原数据；新实例产生的后续编辑不会自动回到旧库。

Windows 完整 ZIP 使用同一数据格式，但该文档不宣称已验证任意历史 Windows 版本到 Docker 的实机迁移。较老数据应先按升级副本流程检查，不要直接挂载原库。

## 更新到新源码

以下副本升级流程适用于 GHCR 镜像和高级源码构建。GHCR 用户从新版本的发行清单取得镜像摘要；不重跑安装向导、不直接覆盖原实例的镜像引用。

每次保留原镜像摘要或标签、原源码、原数据和更新前备份。不要对现役数据直接运行 `migrate`，也不要修改启动命令为自动迁移。

1. 按上节停止原实例并导出更新前 ZIP；确认备份成功，记录原源码和镜像。
2. 在另一源码目录检出新版本，选择发行清单中的固定镜像摘要（或从受审源码构建新的本地镜像）；准备新的空实例及 `compose-next.env`，先用独立项目名和验证端口。不要移动或删除原源码目录。
3. 用新源码对应 Compose 文件定义 `nc`，只在导入新副本时明确加 `--upgrade`：

```sh
# SOURCE_NEXT 替换为新提交的独立源码目录绝对路径。
# HTTP 新目标使用下列定义；HTTPS 目标去掉 HTTP overlay，并选择 HTTPS 维护入口。
transport_args=(--http)
check_script=deploy/start_http.py
nc() { docker compose --env-file /srv/bblife/compose-next.env -f SOURCE_NEXT/deploy/compose.selfhost.yaml -f SOURCE_NEXT/deploy/compose.http.yaml "$@"; }
nc config --quiet
nc pull app
# 高级源码构建用户将上一行改为 nc build app。
nc run --rm --no-deps -T --volume /srv/bblife/backups:/transfer:ro \
  app python -B deploy/selfhost.py restore "${transport_args[@]}" --source /transfer/PRE_UPDATE.zip --upgrade
nc run --rm --no-deps -T app python -B "$check_script" --check
nc up -d --no-build app
```

4. 验证登录、原内容、保存刷新与容器重建持久化；确认后才切换用户入口。否则停止新实例并恢复旧实例，保留新副本用于分析。

副本升级复用通用恢复器：拒绝未知迁移、反向迁移及可识别的新版本数据降级，迁移只发生在临时副本。历史数据备份可能没有应用版本字段，迁移图检查仍执行；它不能保证任意历史格式兼容。更新可能改变数据结构，使用前阅读该版本说明。Git 回退和镜像回退都不能替代原数据库保护。

## 忘记密码

仅限持有宿主机数据访问权的维护者操作普通个人账户。先备份并停止本实例，再隐藏输入两次新密码：

```sh
dc stop app
dc run --rm --no-deps app python -B deploy/selfhost.py reset-password "${transport_args[@]}" --username your-name
dc run --rm --no-deps -T app python -B "$check_script" --check
dc up -d --no-build app
```

命令拒绝管理员账户，不显示旧密码，原子更新目标密码并清除实例登录会话；不更改业务内容。不存在的账户或不一致/空白密码会失败。只有改密成功并确认预检通过后才恢复运行；若失败，先根据状态排查，不继续启动。不会绕过认证提供网页重置入口。

## 常见问题

| 现象 | 检查方向 |
| --- | --- |
| 初始化/恢复拒绝非空目录 | 是否误选原实例、已有失败现场；保留原路径，另准备新实例 |
| 操作锁冲突 | 原服务、另一个维护命令是否仍使用同一 data；停止准确的 Compose 项目 |
| 权限错误 | 仅核对本实例及备份目录是否由 UID/GID 1000 访问，不放宽为 777 |
| 健康检查失败 | HTTP 核对协议标记、HTTP 启动与健康检查入口；HTTPS 再核对 SAN、CA 与证书有效期 |
| 域名登录 400/403 | runtime.env 中 Host 是否精确匹配；代理是否保留原 Host、浏览器是否为同源 HTTPS |
| 代理 502 或重定向异常 | 是否误用 HTTP 上游、上游证书名/信任链错误，或把宿主机回环地址当成另一容器地址 |
| 恢复临时空间不足 | 新恢复容器的 /tmp tmpfs、容器内存预算、数据与备份磁盘余量 |

证书或 Host 修改属于用户自己的配置维护：先私密备份，定向修改，检查并只重建此应用。不要通过禁用证书校验、通配 Host 或关闭 CSRF 来消除错误。
