# 构建与发行说明

面向维护者及需要核对来源的使用者。[Windows 1.0.0 便携包](https://github.com/BBCjesus/BBLife/releases/tag/v1.0.0)已发布；Docker 的[应用镜像](https://github.com/BBCjesus/BBLife/pkgs/container/bblife)和[安装工具镜像](https://github.com/BBCjesus/BBLife/pkgs/container/bblife-installer)已在 GHCR 公开，安装见[Docker 安装](DOCKER_INSTALL.md)。源码版本、下载包和已运行实例是不同对象，不以源码提交推断用户已经升级。

## 发行物与版本

| 内容 | 约定 |
| --- | --- |
| 源码 | 明确的版本标签与完整 Git 提交号 |
| Windows 便携包 | `BBLife-<版本>-Windows-x64.zip`，包含程序、嵌入式 Python、锁定依赖、静态资源、五个入口及许可 |
| 校验文件 | 同名 `.zip.sha256`，内容为 ZIP 的 SHA256 及其实际文件名 |
| Docker | 应用 `ghcr.io/bbcjesus/bblife:<版本>`、安装工具 `ghcr.io/bbcjesus/bblife-installer:<版本>`；Linux amd64，安装固定摘要见 `deploy/images.env` |
| 版本说明 | 功能变化、Bug 修复、支持平台、升级与数据兼容注意事项 |

## 发布位置

- **GitHub Releases**：面向用户的版本页，提供 Windows 便携 ZIP、同名 SHA256 校验文件，以及功能、修复、测试范围和升级说明。自动生成的源码 ZIP 不等于 Windows 程序包。
- **GitHub Packages（GHCR）**：存放 Docker 预构建镜像。发布后记录版本标签、完整源码提交、支持架构和镜像摘要，并从对应 Release 链接到安装说明。
- **源码仓库**：保存业务源码、Dockerfile、Compose、安装向导和使用文档。源码推送、Windows Release、Docker 镜像分别记录实际交付状态。

Windows 与 Docker 发行物分别绑定来源；同一版本标签下若尚未提供某种发行物，应在 Release 中说明，不使用另一个平台的测试代替验收。当前向导直接拉取已验证的固定摘要镜像；现有 Windows v1.0.0 标签和程序包保持原来源，不因 Docker 分发更新而改变。

当前 Windows 附件为 `BBLife-1.0.0-Windows-x64.zip` 和同名 `.zip.sha256`；原 `Win11` 文件名已统一为 `Windows`，仍支持 Windows 11 x64，包内源码保持 `f7adf2e0afe6cd58affc4e0be653712c28fc886c`。ZIP 为 30057649 字节，SHA256 为 `fd265dfc2b2f1223dab3d64ac60f4cc643bd99c7da8baa61c1915dd522dedb0f`；仅改附件名称，不重新压缩或改写包内目录。

两个 Docker `1.0.0` 标签均为原镜像的别名，来源仍是 `80b21133d53c7298fefd2e7a1cce333abab16aa1`，未重新构建。原 `sha-完整提交号` 标签及固定摘要继续保留；向导不改为按可变标签安装。

不得将个人数据库、真实配置、TLS 私钥、备份、浏览器资料、日志或内部维护记录打包。发行程序不附带示例账户或真实账户。

## Windows 构建入口

以下是构建流程说明，执行前应准备匹配的独立工具链、受审干净提交及未使用的输出目录，不是用户安装命令。

1. 用 `scripts/run_release_checks.py` 运行相关定向检查，报告绑定应用源码指纹。
2. 用 `scripts/build_windows_source_payload.py --release --output build/BBLife-<版本>-Windows-x64` 生成白名单应用载荷与静态资源；目标须是尚不存在的新目录，命令中的版本占位符需替换为实际值。
3. 用 `scripts/complete_windows_runtime.py --candidate <候选目录>` 添加经 SHA256 验证的 Python 嵌入包和按锁文件校验的离线 wheel。
4. 用 `scripts/validate_windows_release.py --candidate <候选目录> --test-report <报告> --report <输出报告> --archive` 核对载荷并生成压缩包；具体参数以脚本为准。
5. 在支持的独立 Windows 环境验证首次启动、建号、五入口、保存刷新、停止重开和备份恢复。

当前运行时输入由构建脚本固定为 Python 3.14.11 x64，输入位置为仓库忽略的 `build/windows-release-input-31411/`，wheel 对应 `requirements-windows.lock`。不从日常环境复制依赖，不把候选报告或 `release_ready` 标记当成上传发布的证明。

## Docker 构建与检查

用户安装入口为根目录 `install.sh`，默认局域网 HTTP，可选 HTTPS。应用与安装工具由维护者从同一受审提交构建，用户通过 GHCR 下载。安装工具镜像由 `deploy/Dockerfile.install` 单独构建，复用同一固定 Python 基础镜像；仅在选择 HTTPS 时生成证书，不增加宿主机依赖。安装向导输入与已有实例保护由 `deploy.test_install_wizard` 检查，HTTP 模式及原 HTTPS 默认值由 `deploy.test_http_mode` 和现有部署测试覆盖。

发布入口为 `.github/workflows/docker-images.yml`：首次专用发布分支触发构建检查并上传；后续可手动运行，`publish` 默认关闭。普通 `main` 推送不会自动发布镜像。发布使用工作流临时凭据，不要求用户提供个人令牌。两个包使用 `sha-完整提交号` 标签，并带有源码仓库及 revision 标签；安装以摘要为准。

镜像发布后分别确认公开可见、空 Docker 配置下匿名拉取成功，并验证固定镜像的隔离安装，再更新 `deploy/images.env` 与用户文档。构建来源提交、两个摘要、架构和实际验证范围应可追溯。过程性报告保留本地，不作为公开发行附件。

高级源码构建仍可按[安装文档](DOCKER_INSTALL.md)使用 `deploy/compose.selfhost.yaml`；程序正常启动不自动迁移已有数据。

隔离验证包括预检、初始化、可信 HTTPS 登录、保存刷新、重建持久化、操作锁、备份、新目录恢复及适用的副本升级。代理路径需要单独验证；测试不得挂载用户日常实例。

## 发布与运行实例

每个 GitHub Release 使用[发布说明模板](RELEASE_NOTES_TEMPLATE.md)，按需写新增/改进、修复、测试与兼容、升级注意和下载说明。测试注明真实范围和未验证项，不把源码定向检查写成全部发行物验收。

发行时核对 Git 版本、产物摘要、许可及实际验收范围，再提供下载与版本说明。GitHub 推送、创建 Release、上传资产、发布镜像和升级运行实例分别处理。

运行实例应保留原程序或镜像、原配置和更新前数据备份。正常启动不迁移已有数据；数据变更按平台维护流程准备新副本，验证后再切换。程序回退不能恢复业务数据。

公开版本说明只记录用户需要的信息；测试明细、个人实例身份和具体部署回执由维护者另行保存。
