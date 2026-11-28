import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured
from .environment import load_runtime_config

BASE_DIR = Path(__file__).resolve().parent.parent
try:
    runtime = load_runtime_config(BASE_DIR)
except (ValueError, OSError, UnicodeError):
    raise ImproperlyConfigured("Invalid runtime configuration; inspect configuration format and access.") from None
SECRET_KEY = runtime.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY.strip():
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be configured and nonblank.")
SECRET_KEY_FALLBACKS = []
DEBUG = runtime.get("DJANGO_DEBUG", "1").lower() in {"1", "true", "yes"}
ALLOWED_HOSTS = [h.strip() for h in runtime.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",") if h.strip()]
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "core.apps.CoreConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth", "django.contrib.messages.context_processors.messages", "config.context_processors.lifeos_theme"]}}]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
database_path = runtime.get("DJANGO_DATABASE_PATH")
if database_path is not None and (not database_path.strip() or not Path(database_path).is_absolute()):
    raise ImproperlyConfigured("DJANGO_DATABASE_PATH must be an absolute path.")
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3",
                         "NAME": Path(database_path) if database_path else BASE_DIR / "db.sqlite3"}}
backup_root = runtime.get("DJANGO_BROWSER_BACKUP_ROOT")
if backup_root is not None and (not backup_root.strip() or not Path(backup_root).is_absolute()):
    raise ImproperlyConfigured("DJANGO_BROWSER_BACKUP_ROOT must be an absolute path.")
BROWSER_BACKUP_ROOT = Path(backup_root) if backup_root is not None else None
STATIC_ROOT = BASE_DIR / "staticfiles"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = runtime.get("DJANGO_TIME_ZONE", "Asia/Shanghai")
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "today"
LOGOUT_REDIRECT_URL = "login"
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"
