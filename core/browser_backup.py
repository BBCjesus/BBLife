"""Authenticated application export; no raw browser profiles or credential keys."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import tempfile

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .browser_backup_format import MAX_BYTES, allowed, validate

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
    root = Path(settings.BROWSER_BACKUP_ROOT) if settings.BROWSER_BACKUP_ROOT is not None else Path(settings.BASE_DIR) / '.browser-backups'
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
