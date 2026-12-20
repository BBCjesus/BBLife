"""Host-side consistent backup; only the selected validation container is stopped."""
import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tarfile
from zoneinfo import ZoneInfo


def run(args):
    return subprocess.check_output(args, text=True).strip()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def validate_database(path):
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as connection:
        if connection.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise RuntimeError('Backup database integrity failed.')
        if connection.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Backup foreign key check failed.')
        return connection.execute('SELECT app,name FROM django_migrations ORDER BY app,name').fetchall()


def main():
    import fcntl  # Host orchestration is Linux-only; archive verification is portable.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--app-root', type=Path, required=True)
    parser.add_argument('--instance-root', type=Path, required=True)
    parser.add_argument('--backup-root', type=Path, required=True)
    args = parser.parse_args()
    app, instance, destination = args.app_root, args.instance_root, args.backup_root
    if app != Path('/srv/docker/apps/bblife-validation') or instance != Path('/data/docker/bblife-validation/instance-20261129') or destination != Path('/data/backup/bblife-validation'):
        raise SystemExit('Only the explicitly approved validation paths are supported.')
    os.umask(0o077)
    if run(['findmnt', '-n', '-o', 'TARGET', '-T', str(instance)]) != '/data':
        raise SystemExit('Expected independent /data mount.')
    if run(['findmnt', '-n', '-o', 'TARGET', '-T', str(destination.parent)]) != '/data':
        raise SystemExit('Backup requires the mounted data disk.')
    if shutil.disk_usage(destination.parent).free < 1024**3:
        raise SystemExit('At least 1 GiB free space required.')
    compose = ['docker', 'compose', '--env-file', str(app / 'instance.env'),
               '-f', str(app / 'source/deploy/compose.yaml')]
    with (app / 'operation.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        release = json.loads((app / 'release.json').read_text())
        if release['instance'] != str(instance):
            raise RuntimeError('Release instance differs.')
        cid = run(compose + ['ps', '--all', '-q', 'app'])
        if not cid or '\n' in cid:
            raise RuntimeError('Exactly one prepared application container required.')
        image_id = run(['docker', 'inspect', '--format', '{{.Image}}', cid])
        if image_id != release['image_id']:
            raise RuntimeError('Running image differs from release record.')
        running = run(['docker', 'inspect', '--format', '{{.State.Running}}', cid]) == 'true'
        stamp = datetime.now(ZoneInfo('Asia/Shanghai'))
        batch = destination / stamp.strftime('%Y-%m-%d') / stamp.strftime('%H%M%S-%f')
        batch.mkdir(parents=True, exist_ok=False, mode=0o700)
        snapshot = batch / 'snapshot'
        try:
            if running:
                subprocess.run(compose + ['stop', 'app'], check=True)
            for item in [instance, *instance.rglob('*'), instance.parent / 'ca', *(instance.parent / 'ca').rglob('*')]:
                if item.is_symlink():
                    raise RuntimeError('Linked backup inputs are not supported.')
            (snapshot / 'instance/data').mkdir(parents=True, mode=0o700)
            with closing(sqlite3.connect((instance / 'data/db.sqlite3').as_uri() + '?mode=ro', uri=True)) as source:
                with closing(sqlite3.connect(snapshot / 'instance/data/db.sqlite3')) as target:
                    source.backup(target)
            for name in ('config', 'browser-backups'):
                shutil.copytree(instance / name, snapshot / 'instance' / name)
            shutil.copytree(instance.parent / 'ca', snapshot / 'ca')
            shutil.copy2(app / 'release.json', snapshot / 'release.json')
            migrations = validate_database(snapshot / 'instance/data/db.sqlite3')
            files = []
            for path in sorted(snapshot.rglob('*')):
                if path.is_file():
                    relative = path.relative_to(snapshot).as_posix()
                    protected = relative.startswith(('instance/config/', 'ca/'))
                    record = {'path': relative, 'bytes': path.stat().st_size, 'protected': protected}
                    if not protected:
                        record['sha256'] = digest(path)
                    files.append(record)
            archive = batch / 'backup.tar.gz'
            with tarfile.open(archive, 'w:gz') as output:
                for path in sorted(snapshot.rglob('*')):
                    output.add(path, arcname=path.relative_to(snapshot).as_posix(), recursive=False)
            manifest = {'format': 1, 'created_at': stamp.isoformat(), 'source_commit': release['source_commit'],
                        'image_id': image_id, 'archive_sha256': digest(archive),
                        'was_running': running, 'migrations': migrations, 'files': files}
            (batch / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
            # Read the complete compressed payload before accepting it.
            with tarfile.open(archive, 'r:gz') as check:
                for member in check:
                    if member.isfile():
                        with check.extractfile(member) as stream:
                            while stream.read(1024 * 1024):
                                pass
            (batch / 'COMPLETE').write_text('archive-read-and-database-verified\n')
        finally:
            if running:
                subprocess.run(compose + ['start', 'app'], check=True)
        print(json.dumps({'backup_batch': str(batch), 'files': len(files), 'resumed': running}))


if __name__ == '__main__':
    main()
