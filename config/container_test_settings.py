"""Synthetic test database only; never the prepared server or Windows database."""
from .settings import *  # noqa: F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
BROWSER_BACKUP_ROOT = None
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
