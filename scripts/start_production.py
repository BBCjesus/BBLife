"""Explicit local production entry: never installs, creates a database or migrates."""
import argparse
import logging
import os
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

from config.instance import StartupError, check_database, validate_layout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance-root', required=True)
    parser.add_argument('--check', action='store_true', help='Read-only checks; does not bind a port.')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        root = Path(args.instance_root)
        env_file, database = validate_layout(root, APP)
        os.environ['BBLIFE_ENV_FILE'] = str(env_file)
        selected_settings = os.environ.get('DJANGO_SETTINGS_MODULE')
        if selected_settings not in (None, 'config.settings'):
            raise StartupError('Conflicting Django settings selection.')
        os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
        import django
        django.setup()
        from django.db.migrations.loader import MigrationLoader
        check_database(database, MigrationLoader(None).disk_migrations)
        # Check application imports and prepared static assets without opening a listener.
        from config.production import application
        from waitress import serve
    except StartupError as error:
        print(str(error), file=sys.stderr)
        return 1
    except Exception:
        print('Production preflight failed; check installed dependencies and configuration.', file=sys.stderr)
        return 1
    if args.check:
        print('Production preflight passed; database checked read-only. No server started.')
        return 0
    logger = logging.getLogger('bblife.startup')
    handler = logging.FileHandler(root / 'logs/startup.log', encoding='utf-8')
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.info('Starting approved local application listener.')
    print(f'Serving BBLife at http://127.0.0.1:{args.port}; Ctrl+C stops it.', flush=True)
    try:
        serve(application, host='127.0.0.1', port=args.port)
    finally:
        logger.info('Local application listener stopped.')
        handler.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
