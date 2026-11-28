"""Small non-executable .env reader; values never appear in errors."""
import os
from pathlib import Path

KEYS = {"DJANGO_SECRET_KEY", "DJANGO_DEBUG", "DJANGO_ALLOWED_HOSTS",
        "DJANGO_TIME_ZONE", "DJANGO_DATABASE_PATH", "DJANGO_BROWSER_BACKUP_ROOT"}

def load_runtime_config(base_dir, environ=None):
    env = os.environ if environ is None else environ
    selected = env.get("BBLIFE_ENV_FILE")
    path = Path(selected) if selected is not None else Path(base_dir) / ".env"
    if selected is not None and (not path.is_absolute() or not path.is_file()):
        raise ValueError("BBLIFE_ENV_FILE must name an existing absolute file.")
    values = {}
    if path.is_file():
        for number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            key, separator, value = line.partition("=")
            key, value = key.strip(), value.strip()
            if not separator or key not in KEYS:
                raise ValueError(f"Invalid environment configuration at line {number}.")
            if value.startswith(('"', "'")):
                if len(value) < 2 or value[-1] != value[0]:
                    raise ValueError(f"Invalid environment configuration at line {number}.")
                value = value[1:-1]
            values[key] = value
    values.update({key: env[key] for key in KEYS if key in env})
    return values
