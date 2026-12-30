# 开发指南

技术与目录职责见[架构](ARCHITECTURE.md)，协作规则见 [AGENTS.md](../AGENTS.md)。开发仅使用独立配置和合成数据，避免连接正在使用的实例。

## 准备环境

取得源码后先核对分支与工作区：

```sh
git clone https://github.com/BBCjesus/BBLife.git
cd BBLife
git status --short --branch
```

依赖以目标平台锁文件为准。Windows 发行工具链采用 Python 3.14.11 x64；不要把依赖安装到日常使用的程序目录或全局环境。Windows 终端示例：

```powershell
py -3.14 -m venv .venv
& .venv/Scripts/python.exe -m pip install --require-hashes -r requirements-windows.lock
```

需要预先安装匹配的 Python 与 pip。Docker 构建使用 Dockerfile 和 `requirements-linux.lock`，不复用 Windows 虚拟环境。

## 定向测试

Windows 示例使用显式合成配置运行相关测试：

```powershell
& .venv/Scripts/python.exe -B scripts/run_release_checks.py core.test_settings_page
```

`run_release_checks.py` 使用合成配置与内存测试库；传入与改动有关的实际测试标签。测试过程可能在临时目录创建虚构实例、启动子进程并生成报告，不应指向个人数据。

Docker 专用测试为 `deploy.test_selfhost` 与 `deploy.test_server`，其真实 Linux、容器及代理行为还需要隔离集成验证。宿主机定向测试不能代替容器启动与浏览器验收。

修复 Bug 时先复现失败路径，修改后复验；模型变化新增迁移并检查迁移一致性。文档改动检查内容、链接和差异，无需因此重跑应用全量。

## 本地运行

源码开发前配置独立应用密钥和数据位置，环境项参考 `.env.example`；勿复用日常实例配置。`manage.py` 命令可能创建或修改数据库，运行前核对其实际目标。

用户安装流程以[Windows 安装](WINDOWS_INSTALL.md)或[Docker 安装](DOCKER_INSTALL.md)为准；不要将开发服务器当作交付入口。Windows 启动器要求已准备的静态资源，发行载荷由构建脚本生成。

## Git 与贡献

- `main` 是长期稳定基线，功能与修复在范围明确的任务分支中完成。
- 保留已有修改，按具体文件审阅差异；不强推、不覆盖他人工作、不批量暂存无关内容。
- PR 描述问题、修改后的行为和实际验证范围；用户可感知的变化同步到[更新日志](../CHANGELOG.md)。
- 不提交数据库、真实配置、登录状态、日志、备份、依赖环境和本地维护材料。
- 发现问题可按[反馈说明](SUPPORT.md)提交 Issue，提交修改须遵守现有[许可](../LICENSE.txt)。

## 构建与发行

发行从受审、可恢复的 Git 提交构建，绑定版本、来源、载荷摘要与实际验证。Windows 构建入口是 `scripts/build_windows_source_payload.py`、`scripts/complete_windows_runtime.py` 和 `scripts/validate_windows_release.py`；构建输入与发行检查见[发行说明](RELEASE_MANIFEST.md)。

公开文档维护当前使用方式；个人部署记录和开发过程保存在维护者自己的交接材料中。发布软件不会自动更新任何运行实例。
