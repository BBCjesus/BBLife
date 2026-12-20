# 第三方许可说明（Windows 首发准备）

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

初次整理时未安装、升级依赖；后续为图片校验仅在隔离venv新增Pillow12.3.0，按PyPI的CPython3.10 Windows x64 wheel哈希安装，不改production。便携候选现已按锁文件哈希准备全部8个wheel及官方Python嵌入包；本地许可文件共10份（Python、8个依赖、Waitress版权声明），随包的 Admin 静态资源含 jQuery、Select2、XRegExp 及图片许可原文。设置页开发预览不代表最终发行验收。

本轮按官方嵌入包及实际锁定wheel更新Python、Django和Pillow许可副本；最终构建仍须核对载荷摘要。默认Logo和打卡素材由用户提供，并已于2026-12-19确认可随公版分发。未公开上传。
