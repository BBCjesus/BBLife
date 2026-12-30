"""Explicit self-hosted installation and offline maintenance; never a web endpoint."""
import argparse
from contextlib import contextmanager
import getpass
import os
from pathlib import Path
import re
import secrets
import shutil
import sys
import tempfile
import warnings
from zoneinfo import ZoneInfo

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
from config.environment import KEYS
from config.instance import reject_links


def prepare(root, hosts, time_zone='Asia/Shanghai', *, transport='https'):
    """Host-side only: reserve a NEW directory and persist configuration, not TLS."""
    root = Path(root)
    if not root.is_absolute():
        raise ValueError('Use an absolute new instance directory.')
    reject_links(root)
    if root.exists() or not root.parent.is_dir():
        raise ValueError('Instance must not exist; its parent must exist.')
    resolved = root.resolve()
    if resolved == APP or APP in resolved.parents or resolved in APP.parents:
        raise ValueError('Keep instance data outside the source tree.')
    if not hosts or any(not re.fullmatch(r'[A-Za-z0-9.-]+', h) for h in hosts):
        raise ValueError('Supply explicit DNS names or IPv4 addresses without ports.')
    if transport not in {'http', 'https'}:
        raise ValueError('Unknown server transport.')
    if transport == 'http':
        from server_runtime import validate_http_hosts
        validate_http_hosts(hosts)
    ZoneInfo(time_zone)
    root.mkdir(mode=0o700)
    for name in ('config', 'data', 'browser-backups'):
        (root / name).mkdir(mode=0o700)
    values = {
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'DJANGO_DEBUG': '0',
        'DJANGO_ALLOWED_HOSTS': ','.join(dict.fromkeys(['127.0.0.1', *hosts])),
        'DJANGO_TIME_ZONE': time_zone,
        'DJANGO_DATABASE_PATH': '/instance/data/db.sqlite3',
        'DJANGO_BROWSER_BACKUP_ROOT': '/instance/browser-backups',
    }
    with (root / 'config/runtime.env').open('x', encoding='utf-8') as stream:
        stream.write(''.join(f'{key}={value}\n' for key, value in values.items()))
    if transport == 'http':
        import json
        from server_runtime import HTTP_MARKER, HTTP_PROFILE
        with (root / 'config' / HTTP_MARKER).open('x', encoding='utf-8') as stream:
            json.dump(HTTP_PROFILE, stream)
            stream.write('\n')


def read_password():
    # Refuse redirected input instead of allowing getpass to echo a fallback.
    if not sys.stdin.isatty():
        raise ValueError('An interactive terminal is required for hidden password entry.')
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        first = getpass.getpass('Password: ')
        second = getpass.getpass('Password again: ')
    if not first.strip() or first != second:
        raise ValueError('Passwords must be nonblank and identical.')
    return first


@contextmanager
def operation(root):
    from server_runtime import operation_lock
    handle = operation_lock(root)
    try:
        yield
    finally:
        handle.close()


def require_empty_data(root):
    if any(item.name != '.operation.lock' for item in (root / 'data').iterdir()):
        raise ValueError('A new empty data directory is required; nothing overwritten.')


def create_account(username, password):
    from core.forms import FirstAccountForm
    from core.models import UserSetting
    from django.contrib.auth import get_user_model
    from django.db import transaction
    form = FirstAccountForm({'username': username, 'password1': password, 'password2': password})
    if not form.is_valid():
        raise ValueError('Invalid username or password; account not created.')
    with transaction.atomic():
        if get_user_model().objects.exists():
            raise ValueError('An account already exists; initialization refused.')
        user = form.save()
        UserSetting.objects.create(user=user)
    return user


def initialize(root, username, password, *, transport='https'):
    from server_runtime import configure, preflight
    configure(root, require_database=False, transport=transport)
    with operation(root):
        require_empty_data(root)
        import django
        django.setup()
        # Validate credentials BEFORE creating a database.
        from django.contrib.auth import get_user_model
        get_user_model()._meta.get_field('username').clean(username, None)
        if not password.strip():
            raise ValueError('Invalid username or password.')
        from django.core.management import call_command
        call_command('migrate', interactive=False, verbosity=0)
        create_account(username, password)
        preflight(root, transport=transport)


def backup(root, output, *, transport='https'):
    from server_runtime import preflight
    from core.instance_backup import export_instance
    with operation(root):
        preflight(root, transport=transport)
        export_instance(root, output)


def restore(root, source, upgrade=False, *, transport='https'):
    from server_runtime import configure, preflight
    from core.instance_restore import restore_instance
    configure(root, require_database=False, transport=transport)
    with operation(root):
        require_empty_data(root)
        # The existing importer checks archive paths, hashes, SQLite and migration
        # history, and migrates ONLY a temporary copy when explicitly requested.
        env = {k: v for k, v in os.environ.items()
               if k not in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}}
        with tempfile.TemporaryDirectory(prefix='bblife-selfhost-') as temporary:
            staged = restore_instance(source, Path(temporary) / 'restored', APP, env,
                                      prepare_update=upgrade)
            database = root / 'data/db.sqlite3'
            with (staged / 'data/db.sqlite3').open('rb') as incoming, database.open('xb') as outgoing:
                shutil.copyfileobj(incoming, outgoing)
            preflight(root, transport=transport)


def reset_password(root, username, password, *, transport='https'):
    from server_runtime import preflight
    with operation(root):
        preflight(root, transport=transport)
        from django.contrib.auth import get_user_model
        from django.contrib.sessions.models import Session
        from django.db import transaction
        if not password.strip():
            raise ValueError('Password must not be blank.')
        with transaction.atomic():
            user = get_user_model().objects.get(username=username, is_superuser=False, is_staff=False)
            user.set_password(password)
            user.save(update_fields=['password'])
            Session.objects.all().delete()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    command = sub.add_parser('prepare', help='Host: create a new instance configuration, without TLS or database')
    command.add_argument('--root', type=Path, required=True)
    command.add_argument('--host', action='append', required=True)
    command.add_argument('--time-zone', default='Asia/Shanghai')
    command.add_argument('--http', action='store_true', help='Prepare a trusted LAN HTTP profile without TLS')
    for name in ('initialize', 'backup', 'restore', 'reset-password'):
        command = sub.add_parser(name)
        command.add_argument('--http', action='store_true', help='Only for explicitly prepared LAN HTTP instances')
        if name in ('initialize', 'reset-password'):
            command.add_argument('--username', required=True)
        elif name == 'backup':
            command.add_argument('--output', type=Path, required=True)
        else:
            command.add_argument('--source', type=Path, required=True)
            command.add_argument('--upgrade', action='store_true', help='Migrate only a new restored copy')
    args = parser.parse_args()
    root = Path('/instance')
    try:
        if args.action == 'prepare':
            prepare(args.root, args.host, args.time_zone, transport='http' if args.http else 'https')
        elif args.action == 'initialize':
            initialize(root, args.username, read_password(), transport='http' if args.http else 'https')
        elif args.action == 'backup':
            backup(root, args.output, transport='http' if args.http else 'https')
        elif args.action == 'restore':
            restore(root, args.source, args.upgrade, transport='http' if args.http else 'https')
        else:
            reset_password(root, args.username, read_password(), transport='http' if args.http else 'https')
    except (Exception, KeyboardInterrupt):
        print('Operation failed. Check arguments, stopped service, permissions and matching release. '
              'Existing data is never overwritten by initialization/restore; preserve any new partial directory.',
              file=sys.stderr)
        return 1
    print('Operation completed. No service was started; keep configuration and backups private.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
