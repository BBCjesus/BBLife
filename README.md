# BBLife

个人目标与行动管理工具，让计划、行动和复盘连在一起。

[主要功能](#主要功能) · [快速开始](#快速开始) · [项目架构](#项目架构) · [安全与隐私](#安全与隐私) · [更新日志](#更新日志) · [联系我们](#联系我们)

## 项目介绍

BBLife 把目标、任务、习惯、日历、黑板和日周复盘放在同一个工作台：从设定目标，到安排每天要做的事，再到回顾进展，都可以在这里完成。

支持 Windows 下载解压使用，也可以通过 Docker 部署在自己的服务器上。数据由自己保管，软件免费使用。

## 主要功能

| 功能 | 可以做什么 |
| --- | --- |
| 目标与任务 | 拆分阶段计划，安排任务，记录预计与实际用时 |
| 习惯打卡 | 记录日常坚持情况和备注 |
| 时间与日历 | 安排时间块，查看日程与任务 |
| 黑板 | 随手记录想法，支持 Markdown、代码块和多色高亮 |
| 日周复盘 | 回顾行动、整理收获、安排下一步 |
| 个性化 | 切换主题，设置头像、图标、标语与工作台布局 |
| 备份恢复 | 导出已保存内容和界面设置，方便备份或换设备 |

## 快速开始

### 环境要求

| 使用方式 | 要求 |
| --- | --- |
| Windows 便携版 | Windows 11 x64、浏览器；无需另装 Python 或 Node.js |
| Docker 部署 | Linux amd64、Bash、Docker Engine、Compose v2、Git；无需在宿主机另装 Python 或 OpenSSL |

### 安装与启动

#### Windows：下载、解压、启动

1. 在 [Releases](https://github.com/BBCjesus/BBLife/releases/tag/v1.0.0) 下载 **BBLife-1.0.0-Windows-x64.zip**，可同时下载同名 `.zip.sha256` 校验文件。
2. 完整解压，双击 **启动 BBLife.cmd**。
3. 浏览器打开后创建个人账户，即可开始使用。

> 请下载上面的 Windows 程序包；页面底部的 **Source code** 是源码压缩包，不能直接作为便携程序运行。

默认地址：<http://127.0.0.1:8000/>。退出时双击 **停止 BBLife.cmd**；备份或换电脑时使用 **数据管理.cmd**。

更多操作见 [Windows 安装与更新](docs/WINDOWS_INSTALL.md)。

#### Docker：三条命令安装

安装向导会从 **GHCR 下载已发布镜像**，无需自己构建，也无需 GitHub 账户或执行 `docker login`。

当前版本标签：应用 `ghcr.io/bbcjesus/bblife:1.0.0`，一次性安装工具 `ghcr.io/bbcjesus/bblife-installer:1.0.0`。向导仍按固定 SHA256 摘要拉取，版本标签不改变已有安装。

先按使用场景选择访问方式：

| 方式 | 地址示例 | 适用场景 | 需要准备 |
| --- | --- | --- | --- |
| **局域网 HTTP（默认）** | `http://192.168.1.20:8000` | 家里电脑、手机访问自己的 NAS，优先简单 | IP、端口；无需证书 |
| [局域网 HTTPS](docs/DOCKER_INSTALL.md#可选局域网-https) | `https://192.168.1.20:8441` | 通过 IP 访问，希望连接加密 | 向导生成证书，每台访问设备首次需要信任证书 |
| [域名反代](docs/DOCKER_INSTALL.md#域名与已有反向代理) | `https://life.example.com` | 已有域名和反向代理，希望用固定网址访问 | 域名、已有反向代理和域名证书 |

下面以默认 **HTTP 局域网模式** 安装。在 Linux 的 Bash 终端执行：

```sh
git clone https://github.com/BBCjesus/BBLife.git
cd BBLife
bash install.sh
```

向导按以下顺序填写；提示中方括号内的值可直接回车采用：

| 步骤 | 怎么填写 |
| --- | --- |
| 1. 选择安装目录 | 默认 `~/bblife`（root 用户为 `/root/bblife`）；也可填写新的绝对路径，上一级目录须已存在，不能使用源码目录或已有安装目录 |
| 2. 选择访问方式 | 回车选择 `1`：局域网 HTTP；需要局域网 HTTPS 选 `2`；已有域名和反向代理选 `3` |
| 3. 填写 IP 或域名 | 局域网访问填写服务器实际内网 IPv4，例如 `192.168.1.20`；仅服务器本机访问或通过 SSH 隧道试用时填写 `127.0.0.1`。IP 当前没有默认值，需手动填写；选择 `3` 时填写域名，不带 `https://` 或端口 |
| 4. 填写端口 | HTTP 默认 `8000`，HTTPS 默认 `8441`；可回车采用，或填写未被占用的端口 |
| 5. 填写账户名 | 默认 `bblife`，也可填写自己的个人账户名；随后向导拉取镜像，再提示隐藏输入并确认密码 |

默认使用 **HTTP 局域网模式**，不生成证书，也不需要在电脑、手机上安装证书；完成后从局域网打开显示的地址即可使用，例如 `http://192.168.1.20:8000/`。填写 `127.0.0.1` 时仅服务器本机可访问，远程电脑需通过 SSH 隧道连接。云服务器不要在 HTTP 模式中填写公网 IP，公网直接访问请使用上表的域名反代方式。

首次安装需要联网访问 GitHub、GHCR 及其镜像下载服务，宿主机无需下载 Python 依赖。HTTP 不加密连接，仅用于自己信任的家庭局域网，不要直接暴露到公网。其他两种方式点击上表中的部署链接。

安装注意：

- 当前支持 **Linux amd64（x86_64）**，不支持 ARM 架构 NAS；需要 Bash、Git、Docker Engine 和 Compose v2。
- 向导只用于**全新目录**；已有实例无需重装，不会自动升级或切换协议。镜像版本固定，日常启停不会重新构建或自动换成新版。
- 镜像下载失败时先检查网络和 Docker DNS；向导不会在拉取失败后创建数据目录。源码构建方式保留在[高级安装说明](docs/DOCKER_INSTALL.md#高级源码构建与手动-https-安装)。

默认安装目录为 `~/bblife`，之后查看和停启只需：

```sh
bash ~/bblife/manage.sh status
bash ~/bblife/manage.sh stop
bash ~/bblife/manage.sh start
```

安装到其他目录时替换上述路径。已有目录不会被安装向导覆盖。证书信任、域名反代与手动安装见 [Docker 安装](docs/DOCKER_INSTALL.md)，备份与升级见 [Docker 维护](docs/DOCKER_MAINTENANCE.md)。

## 项目架构

使用 **Django 5.2 + SQLite + 原生 JavaScript/CSS**，Windows 与 Docker 共用业务源码。

```text
浏览器 → Django 应用 → SQLite 数据库

config/      配置与路由
core/        业务逻辑、模型与数据管理
templates/   页面模板
static/      样式、脚本与图片
scripts/     Windows 启动、数据工具与构建
deploy/      Docker 部署与维护
```

开发细节见[项目架构](docs/ARCHITECTURE.md)和[开发指南](docs/DEVELOPMENT.md)。

## 安全与隐私

- 账户、业务内容与个人设置保存在自己的电脑或自托管服务器中，不接入外部 AI 服务。
- 完整备份包含已保存内容，不包含未保存草稿；Docker 配置与证书需要另外保护。
- 备份与截图可能含个人信息，反馈问题前请遮挡私人内容，不要上传密码、配置或数据库。
- 请定期备份，更新前先导出数据。Docker 部署的证书与访问权限由部署者管理。

## 使用边界

面向个人使用，不开放公开注册或新增第二账户。Windows 版只供本机访问；Docker 可供电脑、手机浏览器访问同一个实例。不同安装之间不自动同步或合并数据。

当前支持 Windows 11 x64 与 Linux amd64 Docker，不承诺其他平台兼容。

## 更新日志

版本变化、修复内容与升级注意事项见 [CHANGELOG.md](CHANGELOG.md)，发行包见 [Releases](https://github.com/BBCjesus/BBLife/releases)。

## 免责声明与许可

BBLife 按现状提供，请自行保护数据。软件免费使用、源码公开；个人自用（包括工作中的个人管理）允许，销售、收费托管、代部署或商业集成需另行取得作者书面授权。

完整条款见 [LICENSE.txt](LICENSE.txt)，第三方组件见[许可说明](docs/THIRD_PARTY_NOTICES.md)。

## 联系我们

- 网站：[www.bbchaos.com](https://www.bbchaos.com)
- 问题与建议：[GitHub Issues](https://github.com/BBCjesus/BBLife/issues)
- 邮箱：bbchaos@yeah.net

报告问题时，请提供版本、安装方式、复现步骤与错误提示，详见[反馈说明](docs/SUPPORT.md)。

## 球球了 🥺

每一粒米都将成为我射向美国经济的子弹 🔫💥

| 微信 | 支付宝 | 币安 |
| :---: | :---: | :---: |
| <img src="docs/assets/support/wechat-appreciation.jpg" alt="微信赞赏码" width="240"> | <img src="docs/assets/support/alipay-receive.jpg" alt="支付宝收款码" width="240"> | <img src="docs/assets/support/binance-pay.png" alt="币安收款码" width="240"> |
