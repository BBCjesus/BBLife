"""Public release information; no account credentials or runtime secrets."""
from pathlib import Path

FEEDBACK_EMAIL = 'bbchaos@yeah.net'
GITHUB_URL = 'https://github.com/BBCjesus/BBLife'
WEBSITE_URL = 'https://www.bbchaos.com'
LICENSE_TEXT = (Path(__file__).resolve().parent.parent / 'LICENSE.txt').read_text(encoding='utf-8')
THIRD_PARTY_COMPONENTS = [
    {'name': 'Python', 'version': '3.14.11', 'license': 'PSF License / 附带组件许可', 'url': '/static/core/licenses/python.txt'},
    {'name': 'Pillow', 'version': '12.3.0', 'license': 'MIT-CMU / 附带组件许可', 'url': '/static/core/licenses/pillow.txt'},
    {'name': 'Django', 'version': '5.2.20', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/django.txt'},
    {'name': 'asgiref', 'version': '3.12.1', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/asgiref.txt'},
    {'name': 'sqlparse', 'version': '0.6.1', 'license': 'BSD-3-Clause', 'url': '/static/core/licenses/sqlparse.txt'},
    {'name': 'typing_extensions', 'version': '4.16.0', 'license': 'PSF-2.0', 'url': '/static/core/licenses/typing_extensions.txt'},
    {'name': 'tzdata', 'version': '2026.6', 'license': 'Apache-2.0 / IANA', 'url': '/static/core/licenses/tzdata.txt'},
    {'name': 'Waitress', 'version': '3.0.2', 'license': 'ZPL-2.1', 'url': '/static/core/licenses/waitress.txt'},
    {'name': 'WhiteNoise', 'version': '6.12.0', 'license': 'MIT', 'url': '/static/core/licenses/whitenoise.txt'},
]
