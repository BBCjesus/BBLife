# Windows候选与虚拟机验收交接（2026-12-19）

最新候选已更新为19b，包含第三轮修复与五个入口；请以`docs/WINDOWS_CANDIDATE_20261219B.md`为当前验收交接。下文保留19a历史记录。

## 交付与来源

程序：`build/windows-source-candidate-20261219a.zip`，29,523,033字节（约28.2 MiB）。SHA256：`1a83c0e3075669d89c18b8ca964a366a25b1f3fcb2352321965cfb708908a461`，另有同名`.zip.sha256`。

来源是本地`codex/windows-feedback-20261217`，基线HEAD `e72682347a70e985351449b6212623a29a4e5d1a` 加当前未提交源码，不是GitHub下载版本。包含阶段34—41修改，core迁移0063。随包Python3.10.9 x64和8个锁定依赖，无需另装Python/Node。Mac上Windows ARM64的x64兼容性仍待验收，此前AdminSite异常未确证根因。

仍为`1.0.0-dev`、`release_ready=false`，不是公开正式发行。程序ZIP不含账户数据库或私密配置；用户导出的测试数据单独携带。

## 实际检查

5932个运行文件大小/SHA256、当前白名单源码一致性、相关静态源文件/收集产物及压缩后逐文件校验通过。包内解释器完成独立虚构初始化、只读启动预检、首次建号页及9个离线许可链接检查；37项设置/账户/启动/黑板/导入撤销升级定向回归通过。包内Django/Waitress/WhiteNoise在临时loopback端口实际HTTP网页/静态检查通过，进程已结束。Forms按实际CMD参数完成组件检查，不等于按钮实操。

证据：`build/windows-validation-20261219a/report.json`及同目录日志。用户数据ZIP已不在原导出目录；用户明确“无需导入，给新包”，本轮未导入该ZIP。Forms首次检查遗漏CMD已有的ExecutionPolicy参数，采用相同调用方式后通过，未改系统执行策略。

## Windows虚拟机步骤

1. 复制程序ZIP、SHA256文件及自己的`BBLife-demo-data-20261219-101640.zip`到虚拟机。若虚拟机已有需保留的数据，先导出；关闭旧BBLife，保留旧目录。
2. 在ZIP所在目录运行PowerShell：`Get-FileHash .\windows-source-candidate-20261219a.zip -Algorithm SHA256`，核对上述摘要。解压到全新目录，不覆盖旧包，不在ZIP预览内直接运行。
3. 双击新包`打开完整备份工具.cmd`，点击“导入数据”，选择自己的数据ZIP。确认时保持BBLife已关闭；导入准备新目录并切换选择，原目录保留、不合并。成功后关闭工具。
4. 双击`启动 BBLife.cmd`，用原账户登录。核对数据/头像/外观；测试黑板正反及跨段选择、删除替换、保存刷新，完成勾/打卡图标，设置拖动排序/显示/宽度。退出后再次启动确认持久化。

失败时保留ZIP、旧目录及完整错误截图，不覆盖数据库或删除目录；按具体失败路径排查。干净Windows、ARM64兼容性、Forms按钮和真实输入法待用户实际验收。

## 后续聊天交接

目标：承接此候选的Windows虚拟机验收，用户自己导入其数据。源码权威`H:/Engineering/BBLife/repository`，分支/基线见上，首轮及本轮成果均仍未提交；无提交/推送/合并或production部署。关键文件：`static/core/blackboard-editor.js`、`static/core/app.css`、`static/core/settings.css`、`templates/core/settings.html`、`config/local_data.py`、`core/blackboard_format.py`。阶段记录`docs/WINDOWS_FEEDBACK_20261218.md`。

源码预览127.0.0.1:18084，隔离数据`test-environment/feedback-preview-20261218/local-user`；控制脚本`build/source-preview-20261218/control-preview.ps1`按PID/完整路径核对。production不动，不清理既有改动。下一步依用户实际反馈定向修复，影响载荷的改动须重新打包，不反复全量检查。
