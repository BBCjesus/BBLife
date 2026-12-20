# Windows候选19b验收交接

程序：`build/windows-source-candidate-20261219b.zip`，29,536,683字节（约28.2MiB）。SHA256：`1e021bb5d42ad097eb6fd1197ad1e753f8af4a4437f5179add3a704b8281f5b2`，另有同名`.zip.sha256`。

来源：本地`codex/windows-feedback-20261217`、HEAD `e72682347a70e985351449b6212623a29a4e5d1a`及未提交源码。包含此前反馈及第三轮修复，普通浏览器方式；不是GitHub下载版本。随包Python3.10.9 x64/锁定依赖，core迁移0063，仍`1.0.0-dev`、`release_ready=false`。

## 五个入口

- `启动 BBLife.cmd`：启动并自动打开普通浏览器。
- `停止 BBLife.cmd`：安全停止已登记的本地服务，不关闭其他程序。
- `重启 BBLife.cmd`：先停服务，再按当前数据选择启动。
- `数据管理.cmd`：导出、导入、撤销上次导入；三操作确认后自动停BBLife服务，完成后重新启动。原目录保留，不合并数据。
- `忘记密码.cmd`：选择普通BBLife账户，输入两次新密码。重置的是BBLife密码，不是Windows登录密码；必须用数据文件所属的Windows用户运行。不显示原密码，不重置后台管理员。

## 虚拟机操作

1. 先保存内容并关闭旧版BBLife，保留旧包和已有数据ZIP。完整解压新包到新目录；确认`app`、`runtime`与五个CMD同时存在。
2. 可用PowerShell `Get-FileHash .\windows-source-candidate-20261219b.zip -Algorithm SHA256`核对摘要。
3. 双击“数据管理.cmd”导入自己的测试ZIP，完成后双击“启动 BBLife.cmd”并用原账户登录。不要在ZIP预览中直接运行。
4. 复测A/B：只有A时导出A.zip，再加B；导入A.zip后重新启动应只有A，撤销后重启应A/B都有。三项操作应有提示、进度、禁重复点击，并关闭BBLife服务。浏览器旧标签页可手动关闭。
5. 在虚构测试数据上试忘记密码：重置新密码后重新启动，新密码可登录、旧密码不可登录，任务/习惯/设置仍在。不要把测试密码或账户私密内容写入反馈。

历史副本按保守策略维护：工具打开/成功导入时最多每日检查，7天后只回收已登记、未改动、有完整保护ZIP且未被运行/当前/撤销引用的冗余目录；有改动或无法确认的目录保留，不删独立ZIP。旧版未登记目录不自动处理。

## 检查证据和边界

5939运行文件/当前白名单源码/相关静态/压缩后逐文件校验通过；包内初始化、预检、首次建号和9离线许可通过。31项定向回归通过。包内实际.NET异步标准输入管道以UTF-8传入虚构中文新密码，复验旧密码失效/新密码登录/业务数据保留；恢复窗体账户列表、掩码控件初始化检查通过。包内真实监听器启动、重启、停止通过（自动开浏览器的外部动作被mock，监听器真实运行）。

报告：`build/windows-validation-20261219b/report.json`、`password-ui-transport-report.json`、`packaged-control-report.json`及日志。用户实际密码、真实业务数据、production均未修改，用户导出的ZIP未导入。Mac Win11 ARM64上的兼容性及五入口的实际点击仍由虚拟机验收，不以本机检查替代。

后续聊天可承接：分支/来源见上，所有已有未提交成果保留，无提交推送/production部署。关键文件`config/local_runtime.py`、`config/local_data.py`、`scripts/backup_windows.ps1`、`scripts/reset_local_password.py`、`scripts/check_data_owner.ps1`、`scripts/control_local.py`；详情`docs/WINDOWS_FEEDBACK_20261219.md`阶段43—45。旧19a保留。下一步只根据虚拟机反馈定向复现修复，影响载荷的修改须重新打包。
