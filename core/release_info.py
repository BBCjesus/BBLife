"""Public release information; no account credentials or runtime secrets."""
from pathlib import Path

FEEDBACK_EMAIL = 'bbchaos@yeah.net'
GITHUB_URL = 'https://github.com/BBCjesus/BBLife'
LICENSE_TEXT = (Path(__file__).resolve().parent.parent / 'LICENSE.txt').read_text(encoding='utf-8')
THIRD_PARTY_COMPONENTS = [
    {'name': 'Pillow', 'version': '12.3.0', 'license': 'MIT-CMU / 附带组件许可', 'url': '/static/core/licenses/pillow.txt'},
    {'name': 'Django', 'version': '5.2.18', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/django.txt'},
    {'name': 'asgiref', 'version': '3.12.1', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/asgiref.txt'},
    {'name': 'sqlparse', 'version': '0.6.1', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/sqlparse.txt'},
    {'name': 'typing_extensions', 'version': '4.16.0', 'license': 'PSF-2.0', 'url': '/static/core/licenses/typing_extensions.txt'},
    {'name': 'tzdata', 'version': '2026.6', 'license': 'Apache-2.0 / IANA', 'url': '/static/core/licenses/tzdata.txt'},
    {'name': 'Waitress', 'version': '3.0.2', 'license': 'ZPL-2.1', 'url': 'https://github.com/Pylons/waitress/blob/v3.0.2/LICENSE.txt'},
    {'name': 'WhiteNoise', 'version': '6.12.0', 'license': 'MIT', 'url': 'https://whitenoise.readthedocs.io/en/stable/#license'},
]
