# BBLife 正式实例与部署边界

依据：BBLIFE-2.5.5-ENGINEERING-V2，2026-11-27。production目录目标已确认；D0不创建环境、配置、服务或数据，不代表以下部署能力已经实现。

## D3 当前准备状态（2026-11-28）

正式目录骨架、独立虚拟环境与空密钥配置模板已准备；app 尚未部署、真实 .env 与数据库尚未接管，不能作为现用实例启动。

受审的新入口是 `scripts/start_production.py --instance-root H:/Engineering/BBLife/production`；增加 `--check` 只读校验，不监听端口。该脚本仅允许 instance/app 内的发布源码，显式选择根级 .env、data/db.sqlite3、.browser-backups；要求 DEBUG=0、loopback 主机及已收集的 app/staticfiles。数据库不存在或迁移集合与发行源码不符即拒绝，绝不 migrate、建库或安装依赖。生产未接管时预检拒绝是预期结果。

Waitress 仅监听 127.0.0.1，WhiteNoise 从 app/staticfiles 提供静态资源（包含 Django admin 资源）。Windows 依赖及下载哈希固定于 requirements-windows.lock，可用独立 venv 的 pip install --require-hashes -r requirements-windows.lock 重建；正式发布准备需在受控环境执行 collectstatic；不得从当前未提交工作区部署。生命周期日志写入 production/logs/startup.log，不记录配置值或业务正文，不创建后台服务。

新增可选配置 DJANGO_BROWSER_BACKUP_ROOT（绝对路径）；普通开发未设置时仍使用 BASE_DIR/.browser-backups。正式入口强制其为 production/.browser-backups。真实密钥延续和数据库迁移仍属 D5，外部备份切换仍属 D4/D5；旧开发启动及恢复脚本不用于正式实例。下文 D0 表格保留为实施前差距记录，上述已实现项以本节为准。

## 唯一正式实例

正式目标是 `H:/Engineering/BBLife/production`，不是源码仓库，也不是旧项目改名目录。repository为唯一Git权威，普通测试在test-environment使用虚构数据，protected-backups和reports分别保存恢复保护与工程记录。

```text
production/
  app/                  已验收Git版本的运行源码，不含.git或真实数据
  .venv/                独立正式Python环境
  .env                  私密实例配置
  data/db.sqlite3       明确唯一的正式数据库
  .browser-backups/     按账户/资料保存浏览器业务导出
  logs/                 运行日志
  releases/             版本与部署记录，不作为第二个活动源码权威
```

旧 `H:/GPT/lifeos` 保留当前数据、旧环境和回滚参考；新实例完成接管/恢复前不删除或移动旧库、venv、配置、浏览器数据和历史。D5正式切换前，不能同时把旧实例和production称为当前正式权威；路径切换时间需明确登记。

## 现有实现与待适配契约

| 项目 | 当前能力 | D3所需工作，需确认后实施 |
| --- | --- | --- |
| app源码 | 候选有配置加载和绝对DB路径支持 | 从验收Git清单生成，不从脏HEAD/整仓复制 |
| 配置 | 默认查源码根.env；支持BBLIFE_ENV_FILE绝对文件 | 显式选择production/.env，不依赖app/.env |
| 数据库 | 支持绝对DJANGO_DATABASE_PATH，缺省源码根db.sqlite3 | 指向production/data/db.sqlite3，缺失/歧义即停，不自动生成 |
| 浏览器导出 | 目前随settings.BASE_DIR/.browser-backups | 根级production/.browser-backups路径尚需受审适配/验证，D0不改代码或创造未支持配置键 |
| 日志 | 现有开发启动输出，不等于新布局已落地 | 选择明确日志路径/权限及启动输出方案，防止记录凭据正文 |
| 环境 | 旧venv有绝对路径依赖 | 独立创建或验证新venv；锁定来源/版本，不直接移动复制后宣称通过 |
| 启动/迁移 | 现有开发脚本自动migrate，旧恢复脚本copy覆盖 | 正式入口分离，启动不自动迁移/建库/安装依赖或修复 |

production参数不能仅因为目录规划已写出便自动进入配置。D3先出差异/环境输入/验证方案；D0没有新增环境变量、配置加载器、启动器或部署程序。

## Git版本、配置与密钥

发布从已验收Git版本生成白名单与SHA256，部署清单记录实例根、配置来源路径、数据库绝对路径、批准迁移目标及回退版本。只同步app载荷，不覆盖.env、data、venv、browser、logs、releases；不在production放第二套Git历史。清单设计见[RELEASE_MANIFEST](RELEASE_MANIFEST.md)。

原正式SECRET_KEY来源须可信、持久并经授权延续，不随意更换、不使用测试密钥、不打印真实值或写入普通manifest/Git。若安全策略需要更换，独立确认会话/签名影响与恢复规则，不能借本次目录建设自动轮换。

不同测试实例使用独立虚构数据和测试配置。D0未读密钥、未创建.env。D3出现未知配置来源或缺失数据库时停止，不回退到另一个库或自动初始化。

## D4外部备份解耦

审查Run-Backup.ps1、backup.py、project_archive.py、项目/WSL计划任务、解释器、数据库与浏览器导出路径、恢复程序及快捷方式。手动入口依赖旧.venv，计划任务用Anaconda解释器，两者不能混称。D4修改分别批准，不能因文档改变就假定现役备份已迁移。

目标为显式备份production，保留逻辑应用标识、版本/数据库/导出来源，使用稳定明确解释器；保留既有成功历史及恢复能力，不自动清理。外部整机/项目备份与应用内浏览器导出分别核验，成功需有文件/摘要/清单/独立恢复证据，任务启用不是成功证明。

D3未接管数据库时，D4先做准备和隔离验证；旧项目保护继续有效。真实备份来源切换与D5协调，完成新来源一致性备份及独立恢复验证前，不把旧依赖断开或删除旧venv。旧备份里的历史路径保留为来源证据，不能批量改写。

## D5正式数据与版本接管

B4实查基线为旧库0055、TimeLog/PeriodReview各0、0053已应用且diet_details不存在，保护备份已通过；这些是历史预检状态。D5必须重新核对当前库摘要/侧车/状态和版本，变化即停，不能套用旧记录。

D1若新增迁移或改变模型，D5的源码/数据库兼容矩阵必须重新审查。不得盲目migrate全部最新、顺带删除其他业务表，不能fake、手改迁移记录、重跑0053或reset数据库。V2中的0056步骤不是对以后所有迁移的许可。

明确维护窗口、停写、保护旧库和恢复资料、确认production源码/配置/库路径，再按批准的一致性接管方式将数据放到production/data/db.sqlite3；原库不提前删除。接管前后核心数据、外键/索引/结构及批准迁移状态逐项比较，异常保留现场，不自行还原覆盖。旧源码不能启动迁移后的库。

## 恢复与D6退出

SQLite一致性快照、配置/密钥、附件和浏览器最近成功导出分别保护；不能复制正在写入的裸主文件或把数据库备份当浏览器备份。恢复先在新隔离位置验证版本、摘要、完整性、关联及核心行为；真实覆盖、停服/重启、密钥/权限/网络变更另获许可。

回滚需成套匹配代码、数据库、浏览器与配置；Git回滚不恢复数据，反向DeleteModel/数据迁移也可能无法找回内容。先保护失败后的新数据，再按批准方案恢复，不能以旧启动器自动迁移破坏回退现场。

production正式接管并完成恢复验证后，D6先列旧源码/.git/.venv/数据库/配置/浏览器/任务/快捷方式/备份依赖清单，再独立审批归档或清理。新版能启动不代表旧项目可删除。

## 平台与验收

Windows Desktop、Linux/Docker复用核心源码；小米Linux测试与后续环境、桌面包装/签名/更新、容器入口/镜像/TLS等继续按需确认，不作为D0已交付能力。WSL不是必要链路，不新增服务/自启/防火墙或公网入口。

E在D阶段完成后记录Git可恢复、生产清单一致、数据库状态、Python/JS/浏览器/用户隔离/CSRF/Blackboard/双备注/日周复盘/排序、新路径备份与恢复、启动停止流程的真实结果；历史通过不替代本次正式验收。
