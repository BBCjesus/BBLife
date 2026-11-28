"""Read-only preflight for an explicitly selected local production instance."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3

from .environment import load_runtime_config


class StartupError(ValueError):
    pass


def reject_links(path):
    for part in (path, *path.parents):
        if part.exists() or part.is_symlink():
            if part.is_symlink() or getattr(part.lstat(), 'st_file_attributes', 0) & 0x400:
                raise StartupError('Linked instance paths are not supported.')


def validate_layout(instance_root, app_root, environ=None):
    root, app = Path(instance_root), Path(app_root)
    if not root.is_absolute() or not app.is_absolute():
        raise StartupError('Instance and application paths must be absolute.')
    reject_links(root)
    reject_links(app)
    if app.resolve() != (root / 'app').resolve():
        raise StartupError('Run only the released application under instance/app.')
    env_file = root / '.env'
    reject_links(env_file)
    if not env_file.is_file():
        raise StartupError('Instance configuration is missing; nothing was created.')
    env = dict(os.environ if environ is None else environ)
    selected = env.get('BBLIFE_ENV_FILE')
    if selected is not None and Path(selected).resolve() != env_file.resolve():
        raise StartupError('Conflicting environment file selection.')
    env['BBLIFE_ENV_FILE'] = str(env_file)
    try:
        values = load_runtime_config(app, env)
    except (ValueError, OSError, UnicodeError):
        raise StartupError('Invalid instance configuration.') from None
    if not values.get('DJANGO_SECRET_KEY', '').strip():
        raise StartupError('A persistent instance secret is required.')
    if values.get('DJANGO_DEBUG', '').lower() not in {'0', 'false', 'no'}:
        raise StartupError('Production requires DEBUG disabled explicitly.')
    hosts = {host.strip() for host in values.get('DJANGO_ALLOWED_HOSTS', '').split(',') if host.strip()}
    if not hosts or not hosts <= {'localhost', '127.0.0.1'}:
        raise StartupError('This entry supports loopback hosts only.')
    for key, wanted in [('DJANGO_DATABASE_PATH', root / 'data/db.sqlite3'),
                        ('DJANGO_BROWSER_BACKUP_ROOT', root / '.browser-backups')]:
        actual = Path(values.get(key, ''))
        if not actual.is_absolute() or actual.resolve() != wanted.resolve():
            raise StartupError('Instance data paths must be explicit and match the layout.')
        reject_links(actual)
    for directory in (root / 'logs', root / '.browser-backups', app / 'staticfiles'):
        reject_links(directory)
        if not directory.is_dir():
            raise StartupError('Prepared log, browser backup and collected static directories are required.')
    reject_links(root / 'logs/startup.log')
    database = root / 'data/db.sqlite3'
    if not database.is_file():
        raise StartupError('Existing database required; startup never creates or migrates it.')
    return env_file, database


def check_database(database, expected_migrations):
    """Use SQLite URI read-only mode; no Django DB connection or writes."""
    try:
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as connection:
            connection.execute('PRAGMA query_only=ON')
            if connection.execute('PRAGMA quick_check').fetchone() != ('ok',):
                raise StartupError('Database integrity check failed.')
            applied = set(connection.execute('SELECT app, name FROM django_migrations'))
            if applied != set(expected_migrations):
                raise StartupError('Database migration state does not match this release.')
            if connection.execute('PRAGMA foreign_key_check').fetchone() is not None:
                raise StartupError('Database foreign key check failed.')
    except sqlite3.Error:
        raise StartupError('Database is unreadable or has no valid migration state.') from None
