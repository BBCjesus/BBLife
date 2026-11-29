"""Explicit private HTTPS server settings; Windows keeps config.settings."""
from .settings import *  # noqa: F403

ROOT_URLCONF = 'config.server_urls'
SESSION_COOKIE_NAME = '__Host-bblife_validation_session'
CSRF_COOKIE_NAME = '__Host-bblife_validation_csrf'
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_HTTPONLY = True
SECURE_SSL_REDIRECT = True
SECURE_CONTENT_TYPE_NOSNIFF = True
# No forwarded headers are trusted: Gunicorn terminates TLS itself.
SECURE_PROXY_SSL_HEADER = None
CSRF_TRUSTED_ORIGINS = []
SECURE_HSTS_SECONDS = 0
DATA_UPLOAD_MAX_MEMORY_SIZE = 65 * 1024 * 1024
BBLIFE_SERVER_INSTANCE = True
