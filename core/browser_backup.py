"""Authenticated application export; no raw browser profiles or credential keys."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

MAX_BYTES = 64 * 1024 * 1024
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', re.I)

def allowed(key, account, session=False):
    if session:
        return key == f'bb-life.notes-draft.{account}'
    smoking = f'bb-smoking.v1.user.{account}'
    return key == f'bblife:blackboard-draft:{account}' or key in {
        smoking, smoking + '.pending', smoking + '.browser-backup', smoking + '.conflict-backup',
    } or re.fullmatch(r'bblife:blackboard-size:v[12]|bblife:review-height:.*|xiaobei-history', key) is not None

def validate(snapshot, account):
    if not isinstance(snapshot, dict) or snapshot.get('format') != 'legion-browser-backup' or snapshot.get('version') != 1:
        raise ValueError('format')
    if snapshot.get('app') != 'bblife' or snapshot.get('account') != str(account):
        raise ValueError('account')
    for key in ('profile', 'tab'):
        if not isinstance(snapshot.get(key), str) or not UUID.fullmatch(snapshot[key]):
            raise ValueError('identity')
    if not isinstance(snapshot.get('origin'), str) or len(snapshot['origin']) > 256:
        raise ValueError('origin')
    stamp = datetime.fromisoformat(snapshot['capturedAt'].replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('timestamp')
    for key, session in (('localStorage', False), ('sessionStorage', True)):
        entries = snapshot.get(key)
        if not isinstance(entries, dict) or any(not isinstance(v, str) or not allowed(k, str(account), session) for k, v in entries.items()):
            raise ValueError('storage keys')
    if snapshot.get('indexedDB') is not None:
        raise ValueError('unsupported database')

@login_required
@require_POST
def browser_backup(request):
    try:
        raw = request.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            return JsonResponse({'error': 'backup_too_large'}, status=413)
        body = json.loads(raw)
        snapshot = body['snapshot']
        validate(snapshot, request.user.pk)
        reason = body.get('reason', 'automatic')
        if reason not in ('automatic', 'manual', 'pre-restore'):
            raise ValueError('reason')
    except (ValueError, TypeError, KeyError, AttributeError):
        return JsonResponse({'error': 'invalid_browser_backup'}, status=400)
    root = Path(settings.BASE_DIR) / '.browser-backups'
    profile = snapshot['profile']
    directory = root / f'user-{request.user.pk}' / profile
    for component in (root, directory.parent, directory):
        if component.is_symlink():
            return JsonResponse({'error': 'unsafe_backup_path'}, status=409)
        component.mkdir(mode=0o700, exist_ok=True)
    suffix = datetime.now(timezone.utc).strftime('-%Y%m%dT%H%M%S%f') if reason == 'pre-restore' else ''
    target = directory / f"{snapshot['tab']}{suffix}.json"
    if target.is_symlink():
        return JsonResponse({'error': 'unsafe_backup_path'}, status=409)
    record = {'receivedAt': datetime.now(timezone.utc).isoformat(), 'reason': reason, 'snapshot': snapshot}
    payload = (json.dumps(record, ensure_ascii=False) + '\n').encode('utf-8')
    descriptor, temporary = tempfile.mkstemp(prefix='.incomplete-', dir=directory)
    try:
        with os.fdopen(descriptor, 'wb') as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return JsonResponse({'ok': True, 'receivedAt': record['receivedAt'], 'sha256': hashlib.sha256(payload).hexdigest()})
