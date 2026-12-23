# 新建任务默认当前时间

用户确认开始时间默认使用当前本地时间（精确到分钟），并授权更新公版包、自用正式程序及合并推送GitHub源码；不上传ZIP到GitHub Release、不部署小米。

仅在未绑定提交数据的新建TaskForm中设置默认值。现有任务（含无时间任务）、显式initial、日历指定日期、用户清空和非法提交均保留原值；结束时间及数据库模型不变，没有新增迁移。

先用虚构库复现默认为空，再完成8项定向检查：跨UTC日期的本地分钟、指定日期、显式空initial、既有空时间、既有时间、清空后保存、非法表单回显、非法时间不替换。回执为本机忽略文件build/task-start-default-checks.json。

公版拟交付build/BBLife-1.0.0-Windows-x64-public-20261223.zip（1.0.0修订包，含此前已合并修复），旧ZIP保留。公版载荷与包内验证通过后，再保护正式数据和旧入口、切换独立程序目录；不直接覆盖旧程序，不更改.env及当前数据选择。实际结果与摘要待执行后补记，不以授权替代完成。


## 实际交付

2026-12-23任务默认时间已交付：新建任务开始时间默认当前本地分钟，可清空/修改，编辑旧任务与指定日期入口不变。应用源f7adf2e；公版修订ZIP为build/BBLife-1.0.0-Windows-x64-public-20261223.zip，旧ZIP保留。自用程序切至工程根releases/bblife-1.0.0-f7adf2e/app及同级runtime，五BAT位置不变。8项定向、4886载荷/ZIP逐文件核验及包内真实数据工具流程通过；正式备份/预检/HTTP/静态/重开检查通过，无迁移，数据库摘要及聚合数量/.env/数据选择不变。旧程序和回退材料保留，未代登录或写业务。

新ZIP：30756067字节，SHA256 `83c26636a58a34f9ec16ec3c6f7f2941595ae67f0b4033a6d520d6bc45eb822e`，同目录提供.zip.sha256；没有上传GitHub Release或网站。公版回执build/task-start-public-validation/report.json，自用回执build/personal-task-start-update-report.json（均本机忽略）。源码已合入本地main，远端以实际推送核对为准；后续文档提交不改变已交付源码身份。
