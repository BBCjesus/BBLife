"""Validate an instance backup and restore only to a nonexistent local directory."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import zipfile

from config.initialization import validate_new_root, write_instance_config, write_state
from config.instance import reject_links
from .browser_backup_format import MAX_BYTES, validate

MAX_TOTAL = 2 * 1024 ** 3


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('备份 JSON 包含重复字段。')
        result[key] = value
    return result


def read_manifest(archive):
    members = archive.infolist()
    if len(members) > 10000 or sum(item.file_size for item in members) > MAX_TOTAL:
        raise ValueError('备份解压内容超过支持范围。')
    names = [item.filename for item in members]
    if len(set(name.casefold() for name in names)) != len(names):
        raise ValueError('备份包含重复或大小写冲突路径。')
    for item in members:
        path = PurePosixPath(item.filename)
        if (item.is_dir() or item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16)
                or path.is_absolute() or str(path) != item.filename
                or any(part in {'.', '..'} or ':' in part or '\\' in part
                       or part.endswith((' ', '.')) or PureWindowsPath(part).is_reserved() for part in path.parts)):
            raise ValueError('备份包含不安全路径或不支持的文件。')
    if archive.getinfo('manifest.json').file_size > 2 * 1024 ** 2:
        raise ValueError('备份清单过大。')
    manifest = json.loads(archive.read('manifest.json'), object_pairs_hook=unique_object)
    if (manifest['format'] != 'bblife-instance-backup' or type(manifest['version']) is not int
            or manifest['version'] != 1 or manifest['app'] != 'bblife'
            or manifest['scope'] != 'all-local-accounts'):
        raise ValueError('不支持此备份格式或版本。')
    entries = manifest['files']
    if not isinstance(entries, list) or len({entry['path'].casefold() for entry in entries}) != len(entries):
        raise ValueError('备份载荷清单重复或无效。')
    if set(names) != {'manifest.json'} | {entry['path'] for entry in entries}:
        raise ValueError('备份载荷与清单不一致。')
    if sum(entry['path'] == 'data/db.sqlite3' for entry in entries) != 1:
        raise ValueError('缺少唯一业务数据库。')
    for entry in entries:
        path = PurePosixPath(entry['path'])
        if entry['path'] != 'data/db.sqlite3' and not (
                len(path.parts) == 4 and path.parts[0] == 'browser' and path.suffix == '.json'):
            raise ValueError('备份包含不支持的载荷。')
        size = entry['bytes']
        if (type(size) is not int or size < 0 or size != archive.getinfo(entry['path']).file_size
                or (path.parts[0] == 'browser' and size > MAX_BYTES)):
            raise ValueError('载荷大小不匹配。')
    return manifest


def restore_instance(source, instance_root, app_root, environ=None, *, prepare_update=False):
    env = dict(os.environ if environ is None else environ)
    root = validate_new_root(instance_root, app_root, env)
    source = Path(source)
    if not source.is_absolute():
        raise ValueError('备份文件必须使用绝对路径。')
    reject_links(source)
    if not source.is_file():
        raise ValueError('备份文件不存在。')
    with tempfile.TemporaryDirectory(prefix='bblife-restore-') as folder:
        staging = Path(folder)
        with zipfile.ZipFile(source) as archive:
            manifest = read_manifest(archive)
            for entry in manifest['files']:
                destination = staging.joinpath(*PurePosixPath(entry['path']).parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                with archive.open(entry['path']) as incoming, destination.open('xb') as outgoing:
                    while chunk := incoming.read(1024 * 1024):
                        digest.update(chunk)
                        outgoing.write(chunk)
                if digest.hexdigest() != entry['sha256']:
                    raise ValueError('备份文件 SHA256 校验失败。')
        database = staging / 'data/db.sqlite3'
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as connection:
            migrations = [list(row) for row in connection.execute('SELECT app, name FROM django_migrations ORDER BY app, name')]
            if manifest['migrations'] != migrations or connection.execute('SELECT COUNT(*) FROM django_session').fetchone() != (0,):
                raise ValueError('数据库迁移清单不一致或包含不支持的登录会话。')
            accounts = {str(row[0]) for row in connection.execute('SELECT id FROM auth_user')}
        write_instance_config(staging, root)
        env.update(BBLIFE_ENV_FILE=str(staging / '.env'), DJANGO_SETTINGS_MODULE='config.settings',
                   PYTHONDONTWRITEBYTECODE='1')
        worker = '''
import sys, os
sys.path.insert(0, os.getcwd())
import json
from pathlib import Path
import django
django.setup()
from django.db.migrations.loader import MigrationLoader
from config.instance import check_database
from config.version import VERSION
database = Path(sys.argv[1])
expected = MigrationLoader(None).disk_migrations
update = json.loads(sys.argv[2])
if update is not None:
    from django.conf import settings
    from django.db import connection, connections
    from django.db.migrations.executor import MigrationExecutor
    from django.core.management import call_command
    from config.version import VERSION, version_tuple
    source_version = update.get('source_version')
    if source_version is not None and version_tuple(source_version) > version_tuple(VERSION):
        raise ValueError('Downgrade refused.')
    settings.DATABASES['default']['NAME'] = database
    executor = MigrationExecutor(connection)
    applied = set(executor.loader.applied_migrations)
    if applied - set(expected):
        raise ValueError('Unknown migrations refused.')
    if ('core', '0058_retire_legacy_domains') not in applied:
        raise ValueError('Historical pre-release data needs separate review.')
    check_database(database, applied)
    executor.loader.check_consistent_history(connection)
    targets = executor.loader.graph.leaf_nodes()
    plan = executor.migration_plan(targets)
    if any(backwards for migration, backwards in plan):
        raise ValueError('Backward migration refused.')
    call_command('migrate', interactive=False, verbosity=0)
    connections.close_all()
    update.update(target_version=VERSION, migrations=[[m.app_label, m.name] for m, _ in plan])
check_database(database, expected)
print(json.dumps({'application_version': VERSION, 'update': update}))
'''
        update = {'source_version': manifest.get('application_version')} if prepare_update else None
        result = subprocess.run([sys.executable, '-B', '-c', worker, str(database), json.dumps(update)],
                                cwd=app_root, env=env, capture_output=True)
        if result.returncode:
            raise ValueError('数据库或版本检查失败，或副本迁移失败；原备份未修改，不会反向迁移。')
        checked = json.loads(result.stdout)
        update = checked['update']
        browser_count = 0
        for entry in manifest['files']:
            path = PurePosixPath(entry['path'])
            if path.parts[0] != 'browser':
                continue
            document = json.loads(staging.joinpath(*path.parts).read_bytes(), object_pairs_hook=unique_object)
            snapshot = document.get('snapshot', document)
            account = snapshot['account']
            validate(snapshot, account)
            if account not in accounts or path.parts[1:3] != ('user-' + account, snapshot['profile']):
                raise ValueError('浏览器快照账户或目录不匹配。')
            browser_count += 1
        if type(manifest['browser_exports']) is not int or manifest['browser_exports'] != browser_count:
            raise ValueError('浏览器快照数量不匹配。')
        # All archive/database checks finish before reserving the new target.
        root.mkdir(parents=True, exist_ok=False)
        try:
            write_state(root, 'incomplete')
            for directory in ('data', 'logs', '.browser-backups', 'releases'):
                (root / directory).mkdir()
            shutil.copyfile(database, root / 'data/db.sqlite3')
            shutil.copyfile(staging / '.env', root / '.env')
            if browser_count:
                shutil.copytree(staging / 'browser', root / '.browser-backups', dirs_exist_ok=True)
            if prepare_update:
                (root / 'update.json').write_text(json.dumps(dict(update, status='prepared'),
                                                          ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            write_state(root, 'complete', checked['application_version'])
        except (Exception, KeyboardInterrupt):
            raise ValueError('恢复未完成，保留新目录现场；不会覆盖或自动重试，请使用另一个新路径。') from None
    return root
