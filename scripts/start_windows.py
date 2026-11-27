"""Windows development entry; --check does not migrate or start a server."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        from django.conf import settings
        database = settings.DATABASES["default"]["NAME"]
        if not settings.SECRET_KEY.strip():
            raise ValueError()
    except Exception:
        print("Configuration invalid: provide a nonblank instance secret and valid runtime configuration.", file=sys.stderr)
        return 1
    if args.check:
        print("Configuration valid. Database: " + str(database))
        return 0
    result = subprocess.run([sys.executable, str(ROOT / "manage.py"), "migrate"], cwd=ROOT)
    if result.returncode:
        return result.returncode
    return subprocess.call([sys.executable, str(ROOT / "manage.py"), "runserver", "127.0.0.1:8000"], cwd=ROOT)

if __name__ == "__main__":
    raise SystemExit(main())
