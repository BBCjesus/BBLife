# 自托管文档入口

当前个人正式实例已迁移至 RN，日常数据以 RN 为唯一写入源，Windows 原实例据迁移记录停止保留。当前入口、镜像身份、运维分工和核验局限见 [RN 正式状态](RN_PRODUCTION_STATE.md)。以下 2026-12-26 及更早“未部署”描述仅指当时的隔离开发阶段，不是 RN 现役状态。

2026-12-26 后续浏览器/局域网验收完成：按用户具体授权临时绑定两个局域网端口，Windows Edge InPrivate 直连与代理登录、黑板编辑保存刷新、退出重登及内容一致性通过，使用已有测试CA信任，无证书绕过。临时容器已停止、端口关闭、验收窗口已关闭；其他小米服务和Windows自用环境未改。见[本轮验证后续段](DOCKER_VALIDATION_20261226.md)。下段“人工浏览器和真实网络入口待验收”为首轮历史状态。

2026-12-26 后续隔离验证已完成：37项Linux定向、真实Docker/Compose重建、Nginx代理HTTPS登录保存及备份恢复/显式升级副本通过；无日常服务部署或镜像发布，其他小米容器状态前后一致，Windows未操作。详见[本轮验证记录](DOCKER_VALIDATION_20261226.md)，人工浏览器和真实网络入口仍待验收。

2026-12-26：本轮面向可分发的 Docker 自托管源码与文档，使用 `deploy/compose.selfhost.yaml` 和 `deploy/selfhost.py`；详见 [安装部署](DOCKER_INSTALL.md)、[维护与恢复](DOCKER_MAINTENANCE.md)、[架构说明](DOCKER_ARCHITECTURE.md)。暂不部署、不发布镜像。下文保留历史测试证据，不是当前通用安装操作；特别是 `initialize.py`、`backup.py`、`restore_verify.py` 和 `compose.yaml` 仍为历史虚构验证专用，不应对实际个人数据使用。

# 历史：Docker 适配当前 main（2026-12-20）

本轮从 `main` 的 `8727776` 创建 `codex/docker-main-20261220`，移植原 `feature/bblife-xiaomi-compose` 的独立服务器入口；共用当前1.0.0应用、0063迁移和静态资源，不维护另一套业务代码。当前仅适配和虚构数据验证，不部署、不替换现有服务，不修改Windows自用入口、正式数据或公版ZIP。用户确认小米BBLife仅为测试数据，并授权隔离构建与一次性容器验证。

Linux目标为amd64 / Python3.12.15，沿用原固定摘要的官方slim-bookworm基础镜像；不要求与Windows解释器版本相同。Django同步5.2.20，新增Pillow12.3.0 Linux wheel哈希，其他既有依赖保持原锁定版本。Docker构建白名单补入LICENSE.txt；离线许可从镜像实际Python、Gunicorn和packaging提取，关于页在服务器配置下显示实际组件版本，Windows显示方式保持原样。

服务器继续使用显式 `config.server_settings`、Gunicorn直接HTTPS、SQLite和只读容器根；正常启动只预检，不建库、不迁移。首次建号网页在服务器上关闭，账户仍由离线初始化准备；Windows的首次建号流程保持原样。旧数据不能直接配新镜像启动，必须先在保护副本准备迁移并验收；本轮没有对小米旧测试实例执行迁移或部署。

`deploy/validate_container.py` 是破坏性的虚构数据验收脚本，仅供无正式数据的一次性容器：会初始化空库、写入合成内容、构造备份并在同一临时数据目录切换恢复副本。必须使用新建合成配置和tmpfs数据目录；不得对正式实例运行。测试TLS证书仅用于容器内部127.0.0.1，不安装到用户设备，不发布端口。

验证结果及镜像指纹另见本文件的本轮结果段。源码适配不代表已合并、推送或部署。历史部署路径、证书信任、旧备份批次和旧浏览器导出说明仅作为下面的2026-11-29记录，不是本轮执行指令；当前已保存的内容和界面设置均在SQLite，网页浏览器备份接口已退役，保留旧browser-backups挂载仅为旧布局兼容。

## 本轮验证结果（2026-12-20）

- 小米实际Linux镜像构建成功；Python3.12.15 / Django5.2.20 / Pillow12.3.0，依赖哈希校验及pip check通过，Compose配置校验通过。
- 54项虚构数据定向测试通过，覆盖服务器预检、HTTPS/CSRF/Cookie、关闭网页建号、备份恢复拒绝路径、领域退役、外观/头像、编辑器尺寸和黑板等；初轮发现旧构建缺少新版备份/恢复CLI，补齐后全部复验通过。
- 独立容器内真实Gunicorn HTTPS验证：登录、黑板保存刷新、0063迁移、五个离线许可链接、SQLite快照/完整性/外键及新目录恢复通过；以恢复副本启动后再次登录及内容核对通过。不是对现有小米实例做覆盖恢复，也不代表全部业务或人工浏览器交互验收。
- 仅使用无网络、无发布端口、只读根文件系统和tmpfs虚构数据的一次性测试容器；没有部署或修改自用Windows环境、公版包、现有小米服务、自启、证书信任、网络或防火墙。

镜像：`bblife:main-check-083e0b984a14`；镜像ID：`sha256:cdab2219a8f3d99f07bfc9766cc83e7218f9bceb11d9b33662cae2e2776fea08`。

受测源码白名单载荷SHA256：`083e0b984a140428b9430ffd1335a4dfee83a3d8c32f0711e609bd494f87bfd9`，来源为main `8727776`加本工作区适配，不能把基线提交单独当成镜像完整源码身份。载荷包含应用/适配/测试脚本，不含正式数据库、配置或凭据。

远端回执：`/srv/docker/apps/bblife-main-check-20261220-083e0b984a14/report.json`；本机忽略回执：原repository下`build/docker-main-20261220/report.json`，同目录保留测试/集成日志和源码载荷。测试镜像及隔离构建目录保留，未清理历史数据。本次用户已明确授权提交、合并到main并推送GitHub；执行结果以Git记录和远端核对为准。该授权不包括部署，Windows自用环境和公版包保持不变。

## 历史：2026-11-29自托管验证

# BBLife 小米自托管验证实例

本分支从 `8ae001e` 适配；Windows production 继续为唯一正式实例。小米只使用虚构测试数据，两端不自动同步，不导入正式数据，不开放注册或公网。部署与源码合并是分别授权的动作。

## 结构与边界

浏览器 HTTPS → Gunicorn（1 worker / 2 threads）→ 现有 WhiteNoise / Django / core → SQLite。代码与收集后的静态文件在固定镜像内；实例目录持久化，配置只读挂载。Windows继续使用 config.settings 与 start_production.py；本实例显式选择 config.server_settings 与 deploy/start_server.py。

Linux使用Python 3.12.15官方slim-bookworm镜像，基础摘要在Dockerfile固定；Django和WhiteNoise与Windows锁版本一致，Gunicorn及完整Linux依赖采用哈希锁。Windows锁文件不变。不添加模型或修改历史迁移。

| 对象 | 路径或值 |
| --- | --- |
| Compose权威来源 | `/srv/docker/apps/bblife-validation/source/deploy/compose.yaml` |
| 发布身份 | `/srv/docker/apps/bblife-validation/release.json` |
| 非秘密Compose变量 | `/srv/docker/apps/bblife-validation/instance.env` |
| 实例 | `/data/docker/bblife-validation/instance-20261129` |
| 数据库 | 实例下 `data/db.sqlite3` |
| 配置、测试账号、服务证书 | 实例下 `config/`，目录700、文件600 |
| 浏览器业务导出 | 实例下 `browser-backups/` |
| 独立CA | `/data/docker/bblife-validation/ca`，私钥不挂入容器 |
| 独立备份 | `/data/backup/bblife-validation/日期/批次/` |
| 验证入口 | `https://192.168.5.13:8441` |

部署源是受审提交的git archive，不在服务器开展日常开发。镜像标签关联提交，release同时记录源码包哈希和实际镜像ID。现有三个未提交备份文档改动保留在原repository，不纳入此分支；合并文档时需要协调，不能以本分支旧备份描述覆盖原工作区更新。

## 初始化和启动

仅对已经准备好配置、TLS和空data目录的新实例显式初始化。初始化执行完整历史迁移并创建独立测试管理员（已有信号会创建初始领域与习惯）；不是Windows账号。

小米bb终端，先确认以下变量指向本验证实例：

```sh
cd /srv/docker/apps/bblife-validation
docker compose --env-file instance.env -f source/deploy/compose.yaml config --quiet
# 一次性初始化；拒绝非空data目录，不用于正常启动。
docker compose --env-file instance.env -f source/deploy/compose.yaml run --rm --no-deps app python -B deploy/initialize.py
# 正常启动不建库、不迁移、不安装依赖。
docker compose --env-file instance.env -f source/deploy/compose.yaml up -d app
docker compose --env-file instance.env -f source/deploy/compose.yaml ps
```

容器非root、只读根文件系统，只有data、browser-backups及临时/tmp可写；不挂Docker socket。验证阶段restart=no，无新增开机任务、定时备份、监控或自动更新。CPU上限2、内存512MiB；部署构建的短时资源占用另行观察。容器healthy只证明TLS/WSGI存活，不能代替核心业务验收或备份可恢复性。

## HTTPS、认证与浏览器

Gunicorn直接终止TLS；只发布小米指定局域网IP的8441，不发布HTTP，不信任代理请求头。Django DEBUG关闭、Host精确限制，同源POST保留CSRF检查，不启用CORS或通配可信来源。独立`__Host-`前缀Session/CSRF Cookie使用Secure及Lax，Session为HttpOnly。

新CA只为本实例生成。Windows当前用户导入公开CA前核对指纹；其他设备需要用户自行信任。提供对应撤销入口，撤销后浏览器将再次提示不受信任。不使用跳过证书错误作为验收结果。

`crypto.randomUUID()`需要安全上下文，浏览器导出应在受信任HTTPS页面验证。新的IP/协议/端口是独立浏览器来源；旧Windows草稿和偏好不会自动出现，也不应导入真实资料。共有JS只调整导出提示，使“导出到应用后台”与“独立备份”含义准确；不改变业务格式和Windows行为。

登录页不写业务库，业务首页/周计划等GET可能写库，不能用作无副作用探针。Server专用`/__health__/`不调用ORM；容器健康检查验证证书与该路由。请求日志只记录状态码与耗时，不记录URL、Cookie、正文或用户名。

## 备份与隔离恢复

以下仅对本验证实例执行；同盘备份不是异机灾难恢复。无新增定时触发，不自动清理历史。程序检查/data真实挂载、空间、镜像身份和运行锁。备份只短停本实例，SQLite用backup API创建快照，再拷贝已停写的导出、配置及独立CA。完成后恢复原运行状态；本来已停止则保持停止。

```sh
python3 /srv/docker/apps/bblife-validation/source/deploy/backup.py \
  --app-root /srv/docker/apps/bblife-validation \
  --instance-root /data/docker/bblife-validation/instance-20261129 \
  --backup-root /data/backup/bblife-validation
```

成功输出准确批次。批次包含受保护snapshot、backup.tar.gz、manifest.json与COMPLETE。验证压缩包完整读取、数据库完整性/外键、非秘密文件摘要和归档整体哈希；配置/私钥只登记受保护路径和大小，不输出值或单独密钥摘要。恢复材料含凭据，700/600保存在服务器，不进入Git或普通业务包。

```sh
# 将两个占位值替换为本次实际批次与不存在的restore-check目录。
python3 /srv/docker/apps/bblife-validation/source/deploy/restore_verify.py \
  --batch /data/backup/bblife-validation/实际日期/实际批次 \
  --destination /data/docker/bblife-validation/restore-check-实际批次
```

恢复先检查COMPLETE、归档摘要、成员清单及路径安全，拒绝覆盖已有目标；恢复后核对文件、数据库与迁移。随后用相同镜像、新Compose项目、新实例挂载和`127.0.0.1:18441`验证登录及虚构业务。不能覆盖原测试库代替恢复验证；版本回退也不能替代数据恢复。

## 验收和回滚

新增测试覆盖缺配置/缺库拒绝、路径/DEBUG/Host/配置冲突、HTTPS Cookie、CSRF、无ORM健康检查、损坏/越界恢复拒绝。复用现有访问控制、核心流程、HabitLog备注安全、浏览器导出及Windows启动契约测试，测试库固定为内存虚构库。另以真实HTTPS请求验证核心读写、容器重建、一次一致性备份及独立恢复。

2026-11-29技术验收：实际运行源码`0f532c40fec5ed37e0df02ff64108f5c794d84aa`，镜像`bblife:validation-0f532c40fec5`。此后的文档提交不代表镜像更新。Linux虚构库103项、Windows启动/配置13项、浏览器导出JS29项检查通过。真实HTTPS请求验证独立登录、Secure/HttpOnly Cookie、CSRF拒绝、静态资源、九类核心记录、浏览器导出接口与两路并发写入；容器重建后账号和记录保留。

一致性备份批次为`/data/backup/bblife-validation/2026-11-29/114605-929661`；13个文件在全新`/data/docker/bblife-validation/restore-check-20261129-114659`恢复，数据库完整性、外键、迁移、登录、核心页面及虚构记录通过。恢复容器已停止，原验证实例保持healthy。完整回执：服务器`/srv/docker/apps/bblife-validation/validation-report.json`，本机`C:/Users/Lenovo/Documents/ChatGPT/小米工作站/bblife-deployment-20261129/validation-report.json`。

Lenovo当前用户已信任专用CA；Edge确认登录页正常打开。内置浏览器不接受该用户CA，未绕过警告。用户真实浏览器登录、编辑与自动导出仍待试用，不能把HTTPS程序测试描述为全部浏览器交互通过。Django部署检查仅有预期HSTS警告W004：验证阶段保留可撤销证书信任，不启用HSTS；其余部署检查通过。

Windows便捷入口：`C:/Users/Lenovo/Documents/ChatGPT/小米工作站/Open-BBLife-Xiaomi.cmd`，测试用户名`bblife-test`。脚本按提示复制独立测试密码、打开页面、清空该密码；本机副本使用当前用户DPAPI及新受限目录保护，不在聊天显示密码。撤销信任入口为同目录`Remove-BBLife-Validation-CA.ps1`，不会自动执行。不要在验证实例输入正式私人资料。

回滚优先停止新增验证容器并保留实例、镜像与备份现场；无需更改Windows或现有小米服务。按发布记录选回匹配镜像/配置/数据库，先在新恢复目录验证。证书信任可按本机撤销入口移除。目录、容器、网络、镜像和历史备份删除需另列具体目标获准，不自动清理。

长期运行、自动重启、定时/异机备份、Kuma接入及合并发布均待独立决定。
