"""Production WSGI application; static files are collected during release preparation."""
from django.conf import settings
from whitenoise import WhiteNoise

from .wsgi import application as django_application

application = WhiteNoise(django_application, root=str(settings.BASE_DIR / 'staticfiles'),
                         prefix='static/', allow_all_origins=False, max_age=300)
