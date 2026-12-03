# 第三方许可说明（Windows 首发准备）

本清单对应 `requirements-windows.lock`，不是最终安装包已完成审计的声明。BBLife 的受限许可只适用于作者原创部分，不收回或限制第三方组件各自授予的权利。

| 组件 | 锁定版本 | 许可及来源 |
| --- | --- | --- |
| Pillow | 12.3.0 | MIT-CMU及附带声明；已安装Windows发行物LICENSE副本在 `static/core/licenses/pillow.txt` |
| Django | 5.2.18 | BSD-3-Clause；已安装发行物的 LICENSE / LICENSE.python，副本在 `static/core/licenses/django.txt` |
| asgiref | 3.12.1 | BSD-3-Clause；已安装发行物 LICENSE，副本在 `static/core/licenses/asgiref.txt` |
| sqlparse | 0.6.1 | BSD-3-Clause；已安装发行物 LICENSE，副本在 `static/core/licenses/sqlparse.txt` |
| typing_extensions | 4.16.0 | PSF-2.0；已安装发行物 LICENSE，副本在 `static/core/licenses/typing_extensions.txt` |
| tzdata | 2026.6 | Python 包为 Apache-2.0，所含 IANA 时区数据另按其来源条款；LICENSE 及 Apache 全文副本在 `static/core/licenses/tzdata.txt` |
| Waitress | 3.0.2 | [ZPL-2.1](https://github.com/Pylons/waitress/blob/v3.0.2/LICENSE.txt)，[版权声明](https://github.com/Pylons/waitress/blob/v3.0.2/COPYRIGHT.txt) |
| WhiteNoise | 6.12.0 | [MIT](https://whitenoise.readthedocs.io/en/stable/#license)，[上游许可全文](https://github.com/evansd/whitenoise/blob/main/LICENSE) |

初次整理时未安装、升级依赖；后续为图片校验仅在隔离venv新增Pillow12.3.0，按PyPI的CPython3.10 Windows x64 wheel哈希安装，不改production。六份本地许可来自隔离解释器已安装且与锁文件版本一致的发行物；Waitress、WhiteNoise 的说明核对了上游许可，预览环境未安装它们。设置页使用开发服务器预览，不代表已验证生产静态载荷。

封包前仍须按最终真实载荷保留相应版本的完整版权及许可原文，补齐 Python 运行时及其附带组件；若包含 Django admin 静态文件，还需保留其附带的 jQuery、Select2、XRegExp 等许可。图片、字体及其他附带资源以实际载荷核对，不能用依赖表代替所有资源审查。此项与完整备份恢复等最终验收一起收尾，本轮不制作安装包或公开上传。
