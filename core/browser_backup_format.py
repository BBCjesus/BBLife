"""Version 1 BBLife browser snapshot contract; no Django or storage access."""
from datetime import datetime
import re
from urllib.parse import urlsplit

MAX_BYTES = 64 * 1024 * 1024
UUID = re.compile(r'[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}', re.I)
REVIEW_KEYS = frozenset('bblife:review-height:' + name for name in (
    'daily-completed', 'daily-problem', 'daily-next_step',
    'weekly-wins', 'weekly-habit_summary', 'weekly-project_progress',
    'weekly-reflection', 'weekly-next_week',
))


def allowed(key, account, session=False):
    return not session and (key == f'bblife:blackboard-draft:{account}' or
        key in {'bblife:blackboard-size:v1', 'bblife:blackboard-size:v2'} or key in REVIEW_KEYS)


def legacy_allowed(key, account, session=False):
    if session:
        return key == f'bb-life.notes-draft.{account}'
    smoking = f'bb-smoking.v1.user.{account}'
    return allowed(key, account) or key in {smoking + suffix for suffix in (
        '', '.pending', '.browser-backup', '.conflict-backup',
    )} or key == 'xiaobei-history' or key.startswith('bblife:review-height:')


def validate(snapshot, account, *, legacy=False):
    if not isinstance(snapshot, dict) or snapshot.get('format') != 'legion-browser-backup' or type(snapshot.get('version')) is not int or snapshot['version'] != 1:
        raise ValueError('format')
    if snapshot.get('app') != 'bblife' or snapshot.get('account') != str(account):
        raise ValueError('account')
    for key in ('profile', 'tab'):
        if not isinstance(snapshot.get(key), str) or not UUID.fullmatch(snapshot[key]):
            raise ValueError('identity')
    origin = snapshot.get('origin')
    if not isinstance(origin, str) or len(origin) > 256:
        raise ValueError('origin')
    parsed = urlsplit(origin)
    if parsed.scheme not in {'http', 'https'} or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise ValueError('origin')
    stamp = datetime.fromisoformat(snapshot['capturedAt'].replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('timestamp')
    checker = legacy_allowed if legacy else allowed
    for key, session in (('localStorage', False), ('sessionStorage', True)):
        entries = snapshot.get(key)
        if not isinstance(entries, dict) or any(not isinstance(k, str) or not isinstance(v, str) or not checker(k, str(account), session) for k, v in entries.items()):
            raise ValueError('storage keys')
    if snapshot.get('indexedDB') is not None:
        raise ValueError('unsupported database')
