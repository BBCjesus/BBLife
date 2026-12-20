# Windows 1.0.0 本地封包记录（2026-12-20）

用户授权收尾后提交、合入本地 main 并重包；不推送、不操作 production。网站地址仍待用户提供。既有业务反馈与界面试用沿用阶段33—45记录，不增加业务功能。

## 本轮收尾

- 操作锁使用操作系统文件锁，异常退出自动释放，保留并发互斥。
- 升级预检接受已知较旧版本，普通启动仍严格校验；开发候选升级到1.0.0先生成保护ZIP，在新目录迁移、预检后切换，保留原目录，拒绝未来版本。
- 正式版本1.0.0，许可去草案，授权范围不变；用户确认Logo和打卡素材可随公版分发。包内增加使用说明，保留普通浏览器和五入口。
- 只替换包内Python为3.14.11、Django为5.2.20和匹配ABI的Pillow wheel；不更改主机、已有venv和正式实例。显式关闭测试SQLite连接，避免新运行时下临时目录清理时句柄残留。

## 验证证据

`build/public-release-review-20261220/regression.json`：新运行时下189项定向回归全部通过，涵盖核心业务、初始化、备份恢复、升级、数据管理、密码恢复、账户、外观和黑板。

`payload-checks.json`：包内真实HTTP服务、9份离线许可、导出自动停服、导入A替换A/B、撤销回到A/B、UTF-8密码重置及重新登录通过；数据管理和恢复密码WinForms组件初始化通过，不等同按钮人工验收。

`actual-dev-upgrade.json`：用原19b的Python3.10.9创建全新虚构数据，再由新版Python3.14.11升级；保护ZIP、新目录和1.0.0回执存在，原库及回执摘要不变，原密码及任务保留。

最终来源提交、载荷逐文件摘要、压缩后逐文件一致性和ZIP摘要记录在 `build/public-release-review-20261220/final-report.json`、包内两个manifest及ZIP旁`.sha256`。构建脚本只在干净已提交源码及验证通过后标记release_ready；该标记表示本地封包检查完成，不表示上传发布或新运行时已通过虚拟机人工验收。

## 构建输入与复现

使用[Python官方3.14.11嵌入运行时](https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip)，SHA256：`52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`。Django补丁依据[5.2.20发布说明](https://docs.djangoproject.com/en/5.2/releases/5.2.20/)。所有wheel由官方PyPI取得，以`requirements-windows.lock`逐项哈希校验，Pillow使用cp314-win_amd64。

输入放在忽略目录`build/windows-release-input-31411/`：嵌入ZIP与`wheels/`，下载来源及实测摘要在`inputs.json`。构建不从现有venv拷贝文件，不携带数据库、.env、测试数据或私人配置。

在仓库根使用已准备的独立工具链运行：

```powershell
& build/windows-toolchain-31411/runtime/python.exe -B scripts/build_windows_source_payload.py --release --output H:/Engineering/BBLife/repository/build/BBLife-1.0.0-Windows-x64
# 使用已有隔离构建解释器（需要pip），离线安装锁定wheel到候选runtime，不能安装到主机环境
python -B scripts/complete_windows_runtime.py --candidate H:/Engineering/BBLife/repository/build/BBLife-1.0.0-Windows-x64
& build/windows-toolchain-31411/runtime/python.exe -B scripts/validate_windows_release.py --candidate H:/Engineering/BBLife/repository/build/BBLife-1.0.0-Windows-x64 --test-report build/public-release-review-20261220/regression.json --report build/public-release-review-20261220/final-report.json --archive
```

测试报告绑定源码指纹；代码变化后必须更新相关测试证据，不能直接复用旧报告。目标目录或ZIP已存在时构建拒绝覆盖。

## 下一步

把新的Windows x64 ZIP解压到新目录，在Windows虚拟机验证五入口、首次建号或导入用户自行保管的测试ZIP、黑板编辑、退出重开和数据持久化。Mac上的Win11 ARM64仍须重新确认新版x64运行时的实际兼容性。保留旧程序目录、原数据和导出ZIP；不替用户自动导入真实数据。

网站地址后补；不建设官网、不公网映射、不新增后台服务、不删除旧分支、不推送。长对话可在此检查点换新聊天，接手先读本文件及final-report，再按虚拟机实际反馈定向修复和重包。
