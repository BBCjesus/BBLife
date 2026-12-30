"""Container layout contract, separate from the Windows instance contract."""
import os
import json
import ipaddress
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
from config.environment import load_runtime_config
from config.instance import StartupError, reject_links, check_database

HTTP_MARKER = 'lan-http.json'
HTTP_PROFILE = {'version': 1, 'transport': 'http', 'scope': 'lan'}


def validate_http_hosts(hosts):
    networks = ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '127.0.0.0/8')
    for host in hosts:
        try:
            address = ipaddress.IPv4Address(host)
        except ValueError:
            raise StartupError('LAN HTTP requires explicit private or loopback IPv4 hosts.') from None
        if not any(address in ipaddress.IPv4Network(network) for network in networks):
            raise StartupError('LAN HTTP requires explicit private or loopback IPv4 hosts.')


def operation_lock(root=Path('/instance')):
    """Held by Gunicorn's master or one offline maintenance process."""
    path = Path(root) / 'data/.operation.lock'
    reject_links(path)
    handle = path.open('a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            if not handle.read(1):
                handle.write(b'0')
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BaseException:
        handle.close()
        raise StartupError('Instance is in use; stop its service before maintenance.') from None
    return handle


def configure(root=Path('/instance'), require_database=True, *, transport='https'):
    if transport not in {'http', 'https'}:
        raise StartupError('Unknown server transport.')
    root = Path(root)
    if not root.is_absolute():
        raise StartupError('An absolute instance root is required.')
    reject_links(root)
    config = root / 'config/runtime.env'
    reject_links(config)
    if not config.is_file():
        raise StartupError('Prepared instance configuration required.')
    selected = os.environ.get('BBLIFE_ENV_FILE')
    if selected is not None and Path(selected) != config:
        raise StartupError('Conflicting instance configuration.')
    settings_module = 'config.server_http_settings' if transport == 'http' else 'config.server_settings'
    if os.environ.get('DJANGO_SETTINGS_MODULE') not in (None, settings_module):
        raise StartupError('Conflicting settings selection.')
    marker = root / 'config' / HTTP_MARKER
    reject_links(marker)
    if transport == 'http':
        try:
            if json.loads(marker.read_text(encoding='utf-8')) != HTTP_PROFILE:
                raise ValueError
        except (OSError, ValueError):
            raise StartupError('An explicitly prepared LAN HTTP instance is required.') from None
    elif marker.exists():
        raise StartupError('HTTP instances require the explicit HTTP entry; no automatic protocol switch.')
    os.environ['BBLIFE_ENV_FILE'] = str(config)
    os.environ['DJANGO_SETTINGS_MODULE'] = settings_module
    values = load_runtime_config(APP)
    if len(values.get('DJANGO_SECRET_KEY', '')) < 50:
        raise StartupError('A persistent server secret of at least 50 characters is required.')
    if values.get('DJANGO_DEBUG', '').lower() not in {'0', 'false', 'no'}:
        raise StartupError('DEBUG must be explicitly disabled.')
    hosts = {h.strip() for h in values.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h.strip()}
    if not hosts or any('*' in h or '://' in h or '/' in h for h in hosts):
        raise StartupError('Explicit allowed hosts required.')
    if transport == 'http':
        validate_http_hosts(hosts)
    for key, expected in [('DJANGO_DATABASE_PATH', root / 'data/db.sqlite3'),
                          ('DJANGO_BROWSER_BACKUP_ROOT', root / 'browser-backups')]:
        actual = Path(values.get(key, ''))
        reject_links(actual)
        if not actual.is_absolute() or actual != expected:
            raise StartupError('Configured paths must match this instance.')
    for directory in (root / 'data', root / 'browser-backups', APP / 'staticfiles'):
        reject_links(directory)
        if not directory.is_dir():
            raise StartupError('Prepared data, export and static directories required.')
    if transport == 'https':
        for name in ('server.crt', 'server.key', 'ca.crt'):
            item = root / 'config' / name
            reject_links(item)
            if not item.is_file():
                raise StartupError('Prepared TLS files required.')
    database = root / 'data/db.sqlite3'
    if require_database and not database.is_file():
        raise StartupError('Existing database required; normal startup never creates or migrates it.')
    return database


def preflight(root=Path('/instance'), *, transport='https'):
    database = configure(root, transport=transport)
    import django
    django.setup()
    from django.db.migrations.loader import MigrationLoader
    check_database(database, MigrationLoader(None).disk_migrations)
    from django.contrib.auth import get_user_model
    if not get_user_model().objects.filter(is_active=True).exists():
        raise StartupError('An active account must be prepared offline before startup.')
    if not (APP / 'staticfiles/core/app.css').is_file():
        raise StartupError('Collected application static files missing.')
    return database
