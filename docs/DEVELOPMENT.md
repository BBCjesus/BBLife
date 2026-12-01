# BBLife 开发、Git 与验证

开发流程同步：2026-12-01；迁移状态记录：2026-11-28。Git 接入与正式迁移已完成，开发流程不再等待 D2/D3 建设。规则与 [AGENTS](../AGENTS.md) 一致；具体动作仍以用户授权为准。

## 开发与测试位置

唯一源码是 H:/Engineering/BBLife/repository。production 已正式接管，不在 app 内日常编辑，不反向复制生产源码覆盖仓库。测试使用 test-environment 的隔离解释器、明确配置和虚构数据；不得选用其历史真实来源副本或连接正式数据库。

config 管配置与路由；core 管模型、视图、表单、服务、后台和迁移；templates/static 管界面；scripts 包含受审正式启动器、历史开发入口和前端测试。修改前追踪真实依赖，不按名称删除共享组件。

## Git 日常流程

```powershell
Set-Location 'H:\Engineering\BBLife\repository'
git status
git branch -vv
git fetch origin
# 比较本地与远端；有分叉先说明，不直接 pull。
git rev-list --left-right --count main...origin/main
# 基线明确且工作区适合切换时，替换下面的任务名。
git switch -c feature/任务名 main
# 需要并行隔离时，改用以下命令，不切换现有工作区：
# git worktree add -b feature/任务名 '明确的独立目录' main
# 修改并完成相关检查后，仅在获得提交授权时执行：
git add -- '实际修改的相对路径'
git diff --cached
git commit -m '说明问题与修改结果'
# 验收后按授权合入 main；推送及正式部署分别按授权执行。
```

工作区不干净时保留已有修改，优先按需使用独立 worktree，不强行切换、拉取或覆盖。main 为唯一长期分支；feature/* 或 fix/* 处理单个任务，验证后按授权合回 main。不再维护 develop，不预建集成或发布分支。已有适用任务分支/worktree 优先复用；合并后清理本地或远端分支须有具体授权，不连带删除 worktree 或文件。分支不等于运行实例，push 不部署生产。

保留根提交 fe4ca15cbffe819bb23f248b87b941932c2e8749 和历史。不强推、不 reset --hard、不自动 git add .、不修改全局认证。远端为 BBCjesus/BBLife 私有仓库；本地 origin 引用只代表最近同步状态。

当前已部署源码为 7e281cc7f96995d5f1af16f3687d18c417f70ab0。工作区和提交状态以实际 Git 检查为准，不得依据文档中的历史状态覆盖已有修改。

## 验证与 main 准入

小改动做直接相关检查；业务缺陷先复现再最小修复；跨模块或迁移按实际风险扩大。不要为文档修改重跑全量。禁止跳过/删除断言伪装通过。

历史 D1.3 全量为 99/100，排序问题随后修复，3 项定向回归通过，未重新跑全量；D3/D4 和 D5 有各自独立证据。精简验收是当前文件、预检和备份证据核查，不能声称完成所有真实业务写操作和跨浏览器验收。

旧 test-environment/run_checks.py 会迁移测试库、运行全量并改写测试日志，不是通用只读检查。先看当前代码/配置和指定的虚构目标再调用，不给日常任务默认全量。Python/JS 命令、退出码和未验证项如实记录。

main 要求范围明确、无新增已知回归、相关测试清楚、模型/迁移一致、无真实配置/数据/浏览器资料/venv，并可从 Git 重建受审发布载荷。

## 发布与数据变更

任务分支验收后按获准流程合 main；从受审提交按白名单构建 app 和 collectstatic，记录清单、迁移契约和验证。真实发布需保护当前版本、数据与配置并明确维护窗口；没有通用的一键自动部署链路。

不整仓覆盖生产，不动 .env、data、.venv、.browser-backups、logs、releases 或本机手册。模型变化新增迁移，不改历史节点，不 fake、不手改 django_migrations。正式结构迁移、数据删除/覆盖、版本回退按实际影响确认，不拿本页当执行许可。

## 文档与历史维护

运行/架构变化同时更新 README、AGENTS 和相关 docs，保留历史报告，另写新记录。源码文档属于 Git；本机配置、报告与 production 手册不自动推送。按 .gitattributes 保持行尾；格式规范化独立审查，不顺手 renormalize。

本次文档更新后，原报告中的 D3 未接管/D4 未切换等字样仍是当时事实。现状以 active.json、最新相关证据和实际检查为准，不要求新对话记住此前聊天。
