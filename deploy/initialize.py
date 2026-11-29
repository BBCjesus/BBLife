"""Explicit initialization of a prepared EMPTY validation instance only."""
import os
from pathlib import Path
from server_runtime import configure, preflight

if __name__ == '__main__':
    os.umask(0o077)
    database = configure(require_database=False)
    if any(database.parent.iterdir()):
        raise SystemExit('Initialization requires an empty data directory; nothing overwritten.')
    import django
    django.setup()
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.contrib.auth.password_validation import validate_password
    import json
    credential = json.loads(Path('/instance/config/test-account.json').read_text())
    validate_password(credential['password'])
    call_command('migrate', interactive=False, verbosity=0)
    get_user_model().objects.create_superuser(username=credential['username'],
                                             email='', password=credential['password'])
    preflight()
    print('Fresh synthetic instance initialized and migration contract verified.')
