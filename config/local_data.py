"""Local data operations prepare new copies and change one per-user selection."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import shutil
import subprocess
import sys
import tempfile
from textwrap import indent
from uuid import uuid4
import zipfile

from .environment import KEYS
from .initialization import default_instance_root
from .instance import StartupError, reject_links, validate_layout
from .local_selection import activate_instance, selected_instance_root, selection_file
from .version import VERSION, version_tuple
from core.instance_backup import export_instance
from core.instance_restore import read_manifest, restore_instance


class DataOperationError(ValueError):
    pass


def clean_environment(environ=None):
    env = dict(os.environ if environ is None else environ)
    for key in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}:
        env.pop(key, None)
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    return env


def managed_directory(environ=None):
    folder = default_instance_root(environ).parent / 'BBLife-managed'
    reject_links(folder)
    folder.mkdir(exist_ok=True)
    return folder


@contextmanager
def operation_lock(environ=None):
    path = managed_directory(environ) / 'operation.lock'
    reject_links(path)
    # Keep the file: unlinking a lock file can let two processes lock different files.
    # The OS releases the held lock even if a process crashes or loses power.
    with path.open('a+b') as handle:
        if handle.seek(0, os.SEEK_END) == 0:
            handle.write(b'0'); handle.flush()
        handle.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise DataOperationError('另一项数据操作尚未结束，请勿重复操作。') from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt': msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else: fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def previous_root(environ=None):
    # Validate the active selection before trusting its undo metadata.
    selected_instance_root(environ)
    pointer = selection_file(environ)
    if not pointer.exists():
        return None
    value = json.loads(pointer.read_text(encoding='utf-8')).get('previous_instance_root')
    if value is None:
        return None
    previous = Path(value)
    if not previous.is_absolute() or not previous.is_dir():
        raise DataOperationError('上次恢复前的数据目录已不可用；当前数据保持不变。')
    reject_links(previous)
    return previous


def inspect_archive(source):
    source = Path(source)
    if not source.is_absolute():
        raise DataOperationError('请选择绝对路径的 ZIP 文件。')
    reject_links(source)
    with zipfile.ZipFile(source) as archive:
        manifest = read_manifest(archive)
        version = manifest.get('application_version')
        if version is not None and version_tuple(version) > version_tuple(VERSION):
            raise DataOperationError('不能导入比当前程序更新的数据。')
        for entry in manifest['files']:
            digest = hashlib.sha256()
            with archive.open(entry['path']) as file:
                while chunk := file.read(1024 * 1024):
                    digest.update(chunk)
            if digest.hexdigest() != entry['sha256']:
                raise DataOperationError('ZIP 文件校验失败；当前数据未改变。')
    return manifest


def needs_upgrade(root, app, environ=None):
    env = clean_environment(environ)
    root = Path(root)
    config, _ = validate_layout(root, Path(app), env, separate_app=True, allow_older_version=True)
    receipt = root / 'initialization.json'
    recorded_version = json.loads(receipt.read_text(encoding='utf-8')).get('application_version') if receipt.exists() else None
    worker = '''
import sys, os
sys.path.insert(0, os.getcwd())
import json, sqlite3
from contextlib import closing
import django
phase = 'Django 初始化'
django.setup()
from django.conf import settings
from django.db.migrations.loader import MigrationLoader
from config.instance import check_database
from pathlib import Path
database = Path(settings.DATABASES['default']['NAME'])
phase = '迁移清单与数据库只读检查'
expected = set(MigrationLoader(None).disk_migrations)
with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as connection:
    applied = set(connection.execute('SELECT app,name FROM django_migrations'))
    if not applied <= expected:
        raise ValueError('Unknown migrations')
check_database(database, applied)
print(json.dumps({'needs_upgrade': applied != expected}))
'''
    worker = "try:\n" + indent(worker, '    ') + '''
except Exception as error:
    from config.startup_diagnostics import record_failure
    import os
    from pathlib import Path
    root = Path(os.environ['BBLIFE_ENV_FILE']).parent
    record_failure(root, '升级预检 / ' + globals().get('phase', '程序配置'), error)
    raise SystemExit(1)
'''
    result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=app,
                            env=env | {'BBLIFE_ENV_FILE': str(config), 'DJANGO_SETTINGS_MODULE': 'config.settings'}, capture_output=True, text=True)
    if result.returncode:
        raise DataOperationError('升级预检失败，未改动原数据；请先使用启动检查定位程序初始化或数据库检查阶段。')
    return json.loads(result.stdout)['needs_upgrade'] or recorded_version != VERSION


def prepare_upgrade(root, app, environ=None, *, port=None):
    root, app = Path(root), Path(app)
    if not needs_upgrade(root, app, environ):
        return root
    if port is not None:
        try:
            with socket.create_connection(('127.0.0.1', port), timeout=0.3):
                raise DataOperationError('升级前请先关闭正在运行的 BBLife；目标端口仍被占用，原数据未改动。')
        except (ConnectionRefusedError, TimeoutError, socket.timeout):
            pass
    folder = managed_directory(environ)
    identity = uuid4().hex
    backup = folder / ('before-update-' + identity + '.zip')
    target = folder / ('updated-' + identity)
    export_instance(root, backup)
    restore_instance(backup, target, app, clean_environment(environ), prepare_update=True)
    return target


def ensure_current(root, app, environ=None, *, port=None):
    with operation_lock(environ):
        upgraded = prepare_upgrade(root, app, environ, port=port)
        if upgraded != Path(root):
            activate_instance(upgraded, app, environ=environ, previous_root=previous_root(environ))
        return upgraded


def import_data(source, app, environ=None, *, progress=None, before_operation=None):
    env = clean_environment(environ)
    with operation_lock(env):
        if before_operation: before_operation()
        original, _ = selected_instance_root(env)
        if progress: progress('正在校验备份')
        inspect_archive(source)
        folder = managed_directory(env)
        archive_hash = file_digest(Path(source))
        archives = folder / 'import-archives'
        reject_links(archives)
        archives.mkdir(exist_ok=True)
        protected = archives / (archive_hash + '.zip')
        reject_links(protected)
        if not protected.exists():
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=archives, suffix='.partial', delete=False) as output:
                    temporary = Path(output.name)
                    with Path(source).open('rb') as incoming: shutil.copyfileobj(incoming, output)
                if file_digest(temporary) != archive_hash:
                    raise DataOperationError('备份文件在导入期间发生变化，当前数据未改变。')
                temporary.rename(protected)
            finally:
                if temporary is not None: temporary.unlink(missing_ok=True)
        if file_digest(protected) != archive_hash:
            raise DataOperationError('保留备份校验失败；当前数据未改变。')
        target = folder / ('imported-' + uuid4().hex)
        if progress: progress('正在准备新数据副本')
        restore_instance(protected, target, Path(app), env, prepare_update=True)
        records = folder / 'import-records'
        reject_links(records)
        records.mkdir(exist_ok=True)
        record = records / (target.name + '.json')
        config_stat = (target / '.env').stat()
        record.write_text(json.dumps({'format': 'bblife-managed-import', 'directory': target.name,
                                     'archive_sha256': archive_hash, 'database_sha256': file_digest(target / 'data/db.sqlite3'),
                                     'config_stat': [config_stat.st_size, config_stat.st_mtime_ns],
                                     'created_at': datetime.now(timezone.utc).isoformat()}), encoding='utf-8')
        if progress: progress('正在预检并切换数据')
        activate_instance(target, app, environ=env, previous_root=original if (original / 'data/db.sqlite3').is_file() else None)
        return target


def undo_import(app, environ=None, *, progress=None, before_operation=None):
    env = clean_environment(environ)
    with operation_lock(env):
        if before_operation: before_operation()
        original = previous_root(env)
        if original is None:
            raise DataOperationError('没有可撤销的恢复记录。')
        if progress: progress('正在检查导入前的数据')
        target = prepare_upgrade(original, app, env)
        if progress: progress('正在切回原数据')
        activate_instance(target, app, environ=env)
        return target


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def cleanup_redundant_imports(environ=None, *, now=None):
    """Daily maintenance of registered, unchanged imports older than seven days.

    Original/active/undo directories and protected ZIPs are never removed.
    Older unregistered imports are deliberately outside this policy.
    """
    now = now or datetime.now(timezone.utc)
    removed = 0
    with operation_lock(environ):
        folder = managed_directory(environ).resolve()
        stamp = folder / 'cleanup-check.json'
        reject_links(stamp)
        if stamp.exists():
            try:
                last = datetime.fromisoformat(json.loads(stamp.read_text(encoding='utf-8'))['checked_at'])
                if now - last < timedelta(days=1): return 0
            except (ValueError, KeyError, TypeError):
                return 0
        current, _ = selected_instance_root(environ)
        undo = previous_root(environ)
        protected_roots = {current.resolve(), default_instance_root(environ).resolve()}
        if undo is not None: protected_roots.add(undo.resolve())
        from .local_runtime import read_runtime, runtime_file
        running = runtime_file(environ)
        if running.exists():
            protected_roots.add(Path(read_runtime(running)['instance_root']).resolve())
        records = folder / 'import-records'
        reject_links(records)
        for record in records.glob('imported-*.json'):
            try:
                reject_links(record)
                info = json.loads(record.read_text(encoding='utf-8'))
                name = record.stem
                if (info.get('format') != 'bblife-managed-import' or info.get('directory') != name
                        or len(name) != 41 or any(c not in '0123456789abcdef' for c in name[9:])): continue
                created = datetime.fromisoformat(info['created_at'])
                if now - created < timedelta(days=7): continue
                target = folder / name
                reject_links(target)
                target = target.resolve()
                if target.parent != folder or target in protected_roots or not target.is_dir(): continue
                digest = info['archive_sha256']
                if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest): continue
                archive = folder / 'import-archives' / (digest + '.zip')
                reject_links(archive)
                if not archive.is_file() or file_digest(archive) != digest: continue
                database = target / 'data/db.sqlite3'
                config_stat = (target / '.env').stat()
                if info.get('config_stat') != [config_stat.st_size, config_stat.st_mtime_ns]: continue
                # Unknown files, WALs, or linked paths make a directory ineligible.
                allowed = {'.env', 'initialization.json', 'update.json', 'data/db.sqlite3'}
                eligible = True
                for directory, directories, files in os.walk(target, followlinks=False):
                    for name in directories + files: reject_links(Path(directory) / name)
                    if any((Path(directory) / name).relative_to(target).as_posix() not in allowed for name in files):
                        eligible = False
                        break
                if not eligible: continue
                if file_digest(database) != info['database_sha256']: continue
                shutil.rmtree(target)
                record.unlink()
                removed += 1
            except (OSError, ValueError, KeyError, TypeError, StartupError):
                continue
        stamp.write_text(json.dumps({'checked_at': now.isoformat()}), encoding='utf-8')
    return removed
