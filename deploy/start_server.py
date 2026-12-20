"""No installation, database creation or migration during normal startup."""
import os
import sys
from pathlib import Path
from server_runtime import preflight

if __name__ == '__main__':
    try:
        preflight()
    except Exception:
        print('Server preflight failed; inspect prepared instance and matching release.', file=sys.stderr)
        raise SystemExit(1)
    if sys.argv[1:] == ['--check']:
        print('Server preflight passed; database checked read-only.')
    elif sys.argv[1:]:
        raise SystemExit('Only --check is supported.')
    else:
        os.execvp('gunicorn', ['gunicorn', '--config', str(Path(__file__).with_name('gunicorn.conf.py')),
                              'config.production:application'])
