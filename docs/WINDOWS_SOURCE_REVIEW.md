# Windows 首发源码审阅基线（2026-12-03）

供封包前人工审阅。以下 Git 状态是**提交前快照**：当时 `feature/windows-instance-init` 与 `main` 都指向 `8ac20b8`，成果仍是工作区改动。审阅通过后，81个文件已提交为 `060de47` 并快进合入本地 `main`；未推送或部署。本文件不是发布清单，也不证明安装包已可发行。

## 本次审阅范围

| 范围 | 重点文件与结论 |
| --- | --- |
| 首次使用与账户 | `config/initialization.py`、`scripts/start_local.py`、`core/forms.py`、`core/views.py`、`templates/registration/first_account.html`；空库建首个普通账户，登录后创建第二账户及改密。 |
| 数据模型 | `core/migrations/0059`～`0061`、`core/models.py`；领域退出，账户外观与编辑器尺寸入库，历史迁移保留。 |
| 备份、恢复与更新 | `core/instance_backup.py`、`core/instance_restore.py`、`scripts/backup_windows.py`；一份 ZIP 保存业务库，导入只准备新目录，启动选择另存本机路径。完整流程留封包前实测。 |
| 启动与目录选择 | `config/instance.py`、`config/local_selection.py`、`scripts/start_production.py`；程序与数据分离，失败不自动覆盖旧目录，端口冲突有提示。现役 production 继续使用原入口。 |
| 设置与外观 | `templates/core/settings.html`、`static/core/settings.css`、`static/core/settings.js`、`static/core/editor-sizes.js`、`static/core/app.css`；设置分栏、数据路径、许可和联系入口。 |
| 发行材料 | `LICENSE.txt`、`core/release_info.py`、`requirements-windows.lock`、`docs/THIRD_PARTY_NOTICES.md`；许可仍为草案，封包依赖与离线许可待最终核对。 |

## 本轮检查结果

- 只审查源码仓库的已改动/新增文件名与内容；未读取正式数据库、真实 `.env` 或私人正文。改动文件名中未见数据库、`.env`、私钥文件；定向扫描未发现常见私钥块或 API 令牌字面量。此扫描不替代最终发行载荷审查。
- `makemigrations --check --dry-run` 通过；账户、领域退出、外观、编辑器和设置页共 33 项定向测试通过。未重跑全量测试或完整备份恢复专项。
- `app.js`、`editor-sizes.js`、`settings.js`、`browser-backup.js` 的语法检查通过；`git diff --check` 无空白错误。Git 对现有 CRLF 行尾发出提示，不影响该检查结果。
- 运行模板已不引用 `static/core/browser-backup.js`；该旧脚本仍被 `scripts/test_browser_backup.cjs` 使用。当前不删除历史兼容文件，封包白名单需确认是否需要带入。
- 许可草案末尾的“联系方式待补”与已确定邮箱不一致，本轮已改为 `bbchaos@yeah.net`；商业限制及最终许可文字仍需发行前由作者确认。

## 提交和封包前待办

1. 人工审阅本分支的源码、许可草案及数据目录选择流程。审阅通过后再决定提交范围；目前不暂存、不提交、不合并、不推送。
2. 确定正式版本号，构建受审 Windows x64 程序载荷，逐文件记录 SHA256；确认不包含测试库、真实配置、私人数据和无关旧脚本。
3. 补齐实际随包的 Python、Waitress、WhiteNoise、Admin 静态依赖及其他资源许可；核对软件许可最终文字。
4. 按用户约定在封包前统一实测：完整 ZIP 导出/异机恢复、旧版更新失败保护、真实图形目录切换，以及干净 Windows 10/11 x64 首启、双账户隔离、重启持久化和端口占用提示。

production 与隔离预览数据本轮均未修改；未制作安装包或公开发布。
