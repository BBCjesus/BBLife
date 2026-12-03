"""Offline whole-instance export. No Django setup, .env or browser profile access."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zipfile

from config.instance import reject_links
from config.version import VERSION, version_tuple


def export_instance(instance_root, output):
    root, target = Path(instance_root), Path(output)
    if not root.is_absolute() or not target.is_absolute():
        raise ValueError('实例与输出路径必须为绝对路径。')
    reject_links(root)
    reject_links(target)
    root, target = root.resolve(), target.resolve()
    if root == target or root in target.parents or target.suffix.lower() != '.zip':
        raise ValueError('请将 ZIP 保存到实例目录以外。')
    if target.exists() or not target.parent.is_dir():
        raise ValueError('输出已存在或父目录不存在；不会覆盖备份。')
    database = root / 'data/db.sqlite3'
    reject_links(database)
    if not database.is_file():
        raise ValueError('缺少已有数据库；不会创建或修复实例。')

    application_version = None
    receipt = root / 'initialization.json'
    reject_links(receipt)
    if receipt.exists():
        state = json.loads(receipt.read_text(encoding='utf-8'))
        if state['status'] != 'complete':
            raise ValueError('未完成的实例不能导出完整备份。')
        application_version = state.get('application_version')
        if application_version is not None:
            version_tuple(application_version)
    files = []
    manifest = {
        'format': 'bblife-instance-backup', 'version': 1, 'app': 'bblife',
        'application_version': application_version, 'exporter_version': VERSION,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'scope': 'all-local-accounts', 'files': files,
        'excluded': ['runtime-config-and-secret', 'login-sessions', 'application-and-python',
                     'browser-local-drafts'],
        'browser_note': '浏览器临时草稿不纳入备份；已保存内容和界面设置均在数据库中。',
    }
    # Only a completed archive is published; staging files are owned by this call.
    with tempfile.TemporaryDirectory(prefix='bblife-export-') as folder:
        snapshot = Path(folder) / 'db.sqlite3'
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as source:
            with closing(sqlite3.connect(snapshot)) as destination:
                source.backup(destination)
                if destination.execute('PRAGMA integrity_check').fetchone() != ('ok',):
                    raise ValueError('数据库完整性校验失败。')
                if destination.execute('PRAGMA foreign_key_check').fetchone() is not None:
                    raise ValueError('数据库关系校验失败。')
                migrations = destination.execute('SELECT app, name FROM django_migrations ORDER BY app, name').fetchall()
                if ('core', '0058_retire_legacy_domains') not in migrations:
                    raise ValueError('此导出工具要求已完成核心收敛的实例。')
                destination.execute('DELETE FROM django_session')
                destination.commit()
        manifest['migrations'] = migrations
        manifest['browser_exports'] = 0
        descriptor, staged_name = tempfile.mkstemp(prefix='.bblife-', suffix='.incomplete', dir=target.parent)
        try:
            with os.fdopen(descriptor, 'w+b') as stream:
                with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                    def add(name, payload):
                        archive.writestr(name, payload)
                        files.append({'path': name, 'bytes': len(payload),
                                      'sha256': hashlib.sha256(payload).hexdigest()})

                    add('data/db.sqlite3', snapshot.read_bytes())
                    archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
                stream.flush()
                os.fsync(stream.fileno())
            if os.name == 'nt':
                # Windows rename fails if a concurrent export already created target.
                os.rename(staged_name, target)
            else:
                os.link(staged_name, target)
        finally:
            Path(staged_name).unlink(missing_ok=True)
    return manifest
