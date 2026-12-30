"""Start only explicitly prepared LAN HTTP instances; HTTPS entry stays unchanged."""
import os
from pathlib import Path
import sys

from server_runtime import preflight

if __name__ == '__main__':
    try:
        preflight(transport='http')
    except Exception:
        print('LAN HTTP preflight failed; inspect the explicit profile and matching release.', file=sys.stderr)
        raise SystemExit(1)
    if sys.argv[1:] == ['--check']:
        print('LAN HTTP preflight passed; database checked read-only.')
    elif sys.argv[1:]:
        raise SystemExit('Only --check is supported.')
    else:
        os.execvp('gunicorn', ['gunicorn', '--config', str(Path(__file__).with_name('gunicorn_http.py')),
                              'config.production:application'])
