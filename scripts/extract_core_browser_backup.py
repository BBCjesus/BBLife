"""One-time offline extraction. Never imports Django or changes the source file.

Run with --help. Outputs a new core v1 snapshot and a metadata-only receipt.
The supplied account, origin and profile must match the source exactly.
"""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.browser_backup_format import MAX_BYTES, allowed, validate


def extract(document, account, origin, profile):
    snapshot = document.get('snapshot', document) if isinstance(document, dict) else document
    validate(snapshot, account, legacy=True)
    if snapshot['origin'] != origin or snapshot['profile'] != profile:
        raise ValueError('source identity mismatch')
    core = {key: snapshot[key] for key in ('format', 'version', 'app', 'account', 'profile', 'tab', 'origin', 'capturedAt')}
    core.update(localStorage={key: value for key, value in snapshot['localStorage'].items() if allowed(key, str(account))}, sessionStorage={}, indexedDB=None)
    validate(core, account)
    counts = {'retained_local': len(core['localStorage']), 'discarded_local': len(snapshot['localStorage']) - len(core['localStorage']), 'discarded_session': len(snapshot['sessionStorage'])}
    return core, counts


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


def safe_path(path):
    path = Path(path).absolute()
    if any(p.is_symlink() or (p.exists() and getattr(p.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT) for p in (path, *path.parents)):
        raise ValueError('linked path')
    return path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('source', 'output', 'account', 'origin', 'profile'):
        parser.add_argument('--' + key, required=True)
    args = parser.parse_args(argv)
    try:
        source, output = safe_path(args.source), safe_path(args.output)
        receipt = safe_path(str(output) + '.receipt.json')
        if not source.is_file() or source.stat().st_size > MAX_BYTES or output.exists() or receipt.exists():
            raise ValueError('source size or existing output')
        raw = source.read_bytes()
        if len(raw) > MAX_BYTES:
            raise ValueError('source size')
        document = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_object)
        core, counts = extract(document, args.account, args.origin, args.profile)
        payload = (json.dumps(core, ensure_ascii=False) + '\n').encode('utf-8')
        metadata = dict(counts, source_sha256=hashlib.sha256(raw).hexdigest(), output_sha256=hashlib.sha256(payload).hexdigest(), version=1)
        with output.open('xb') as stream:
            stream.write(payload)
        with receipt.open('x', encoding='utf-8') as stream:
            json.dump(metadata, stream, indent=2)
        print(json.dumps(metadata))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        print('Extraction refused; check source, identity, format and output paths. No source data was changed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
