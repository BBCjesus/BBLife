"""Restore a verified backup into a NEW isolated path; never overwrite an instance."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import tarfile
from backup import digest, validate_database


def restore(batch, destination):
    if not (batch / 'COMPLETE').is_file():
        raise ValueError('Completed backup required.')
    manifest = json.loads((batch / 'manifest.json').read_text())
    archive = batch / 'backup.tar.gz'
    if digest(archive) != manifest['archive_sha256']:
        raise ValueError('Archive digest mismatch.')
    if destination.exists() or destination.is_symlink():
        raise ValueError('Restore destination must not exist.')
    expected = {f['path']: f for f in manifest['files']}
    with tarfile.open(archive, 'r:gz') as source:
        members = source.getmembers()
        names = set()
        for member in members:
            path = PurePosixPath(member.name)
            if path.is_absolute() or '..' in path.parts or str(path) != member.name or member.name in names or not (member.isdir() or member.isfile()):
                raise ValueError('Unsafe archive member.')
            names.add(member.name)
        if {m.name for m in members if m.isfile()} != set(expected):
            raise ValueError('Archive inventory differs from manifest.')
        destination.mkdir(mode=0o700)
        for member in members:
            target = destination.joinpath(*PurePosixPath(member.name).parts)
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True, mode=0o700)
                continue
            target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with source.extractfile(member) as input_file, target.open('xb') as output_file:
                for block in iter(lambda: input_file.read(1024 * 1024), b''):
                    output_file.write(block)
            record = expected[member.name]
            if target.stat().st_size != record['bytes'] or ('sha256' in record and digest(target) != record['sha256']):
                raise ValueError('Restored file mismatch.')
    if [list(row) for row in validate_database(destination / 'instance/data/db.sqlite3')] != manifest['migrations']:
        raise ValueError('Restored migrations differ.')
    return {'restore_root': str(destination), 'files_verified': len(expected),
            'source_commit': manifest['source_commit'], 'database_integrity': 'ok', 'foreign_keys': 'ok'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    parser.add_argument('--destination', type=Path, required=True)
    args = parser.parse_args()
    if not args.destination.is_absolute() or args.destination.parent != Path('/data/docker/bblife-validation') or not args.destination.name.startswith('restore-check-'):
        raise SystemExit('Use an approved new validation restore path.')
    os.umask(0o077)
    print(json.dumps(restore(args.batch, args.destination)))
