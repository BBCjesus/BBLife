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

初次部署实际结果由部署目录的独立报告补充，不把本手册方案视为已通过。用户真实浏览器试用与技术验收分别记录。

回滚优先停止新增验证容器并保留实例、镜像与备份现场；无需更改Windows或现有小米服务。按发布记录选回匹配镜像/配置/数据库，先在新恢复目录验证。证书信任可按本机撤销入口移除。目录、容器、网络、镜像和历史备份删除需另列具体目标获准，不自动清理。

长期运行、自动重启、定时/异机备份、Kuma接入及合并发布均待独立决定。
