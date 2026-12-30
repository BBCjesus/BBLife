# 第三方许可说明

本清单对应 `requirements-windows.lock`，不是最终安装包已完成审计的声明。BBLife 的受限许可只适用于作者原创部分，不收回或限制第三方组件各自授予的权利。

| 组件 | 锁定版本 | 许可及来源 |
| --- | --- | --- |
| Python 运行时 | 3.14.11 x64 | 官方嵌入包 `LICENSE.txt`，副本在 `static/core/licenses/python.txt`；包含 Python 及附带组件条款 |
| Pillow | 12.3.0 | MIT-CMU及附带声明；已安装Windows发行物LICENSE副本在 `static/core/licenses/pillow.txt` |
| Django | 5.2.20 | BSD-3-Clause；已安装发行物的 LICENSE / LICENSE.python，副本在 `static/core/licenses/django.txt` |
| asgiref | 3.12.1 | BSD-3-Clause；已安装发行物 LICENSE，副本在 `static/core/licenses/asgiref.txt` |
| sqlparse | 0.6.1 | BSD-3-Clause；已安装发行物 LICENSE，副本在 `static/core/licenses/sqlparse.txt` |
| typing_extensions | 4.16.0 | PSF-2.0；已安装发行物 LICENSE，副本在 `static/core/licenses/typing_extensions.txt` |
| tzdata | 2026.6 | Python 包为 Apache-2.0，所含 IANA 时区数据另按其来源条款；LICENSE 及 Apache 全文副本在 `static/core/licenses/tzdata.txt` |
| Waitress | 3.0.2 | 锁定 wheel 的 ZPL-2.1 原文在 `static/core/licenses/waitress.txt`；[上游版权声明](https://github.com/Pylons/waitress/blob/v3.0.2/COPYRIGHT.txt)在 `static/core/licenses/waitress-copyright.txt` |
| WhiteNoise | 6.12.0 | 锁定 wheel 的 MIT 原文在 `static/core/licenses/whitenoise.txt` |

发行物应保留对应运行时、依赖及其附带组件的许可原文。Windows 载荷包含 Python、锁定依赖及 Waitress 版权声明；Django Admin 静态资源包含 jQuery、Select2、XRegExp 及图片许可。用户可在“设置 → 关于”离线查看相关许可。

Docker 使用 `requirements-linux.lock`，还包括 Gunicorn 等服务器组件；Dockerfile 通过 `deploy/collect_licenses.py` 收集实际安装组件的许可。具体版本以对应平台锁文件、基础镜像与发行清单为准，不能将 Windows 表格当作全部 Linux 组件清单。

默认品牌与打卡素材随 BBLife 发行。第三方组件及素材的许可范围以其各自声明为准，BBLife 原创部分的条款见 [LICENSE.txt](../LICENSE.txt)。
