"""Explicit opt-in server profile for trusted LAN HTTP installations only."""
from .server_settings import *  # noqa: F403

SESSION_COOKIE_NAME = 'bblife_lan_session'
CSRF_COOKIE_NAME = 'bblife_lan_csrf'
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
SECURE_HSTS_SECONDS = 0
# Keep the inherited HttpOnly session, SameSite, CSRF and exact Host checks.
# Neither this profile nor Gunicorn trusts forwarded protocol headers.
