"""New-directory restoration tests; all archives and accounts are synthetic."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import zipfile
import unittest
from unittest.mock import patch

from config.environment import KEYS, load_runtime_config
from config.instance import StartupError, validate_layout
from core.instance_backup import export_instance
from core.instance_restore import restore_instance
from core import test_instance_backup as backup_tests

APP = Path(__file__).resolve().parent.parent


class InstanceRestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        backup_tests.InstanceBackupTests.setUpClass.__func__(cls)

    def setUp(self):
        backup_tests.InstanceBackupTests.setUp(self)
        backup_tests.InstanceBackupTests.browser_export(self)
        export_instance(self.root, self.output)
        self.restored = self.output.parent / '恢复的新实例'
        self.env = {k: v for k, v in os.environ.items()
                    if k not in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}}

    def rewrite(self, change):
        target = self.output.parent / 'modified.zip'
        with zipfile.ZipFile(self.output) as original, zipfile.ZipFile(target, 'w') as result:
            for info in original.infolist():
                data = original.read(info)
                if info.filename == 'manifest.json':
                    data = (json.dumps(change(json.loads(data))) + '\n').encode()
                result.writestr(info, data)
        return target

    def test_existing_target_is_untouched(self):
        self.restored.mkdir()
        sentinel = self.restored / 'keep.txt'
        sentinel.write_text('existing data', encoding='utf-8')
        with self.assertRaises(ValueError):
            restore_instance(self.output, self.restored, APP, self.env)
        self.assertEqual(sentinel.read_text(), 'existing data')
        self.assertEqual(list(self.restored.iterdir()), [sentinel])

    def test_bad_format_version_hash_and_migration_list_create_no_target(self):
        changes = [lambda m: dict(m, version=2),
                   lambda m: dict(m, migrations=[]),
                   lambda m: dict(m, browser_exports=99),
                   lambda m: dict(m, files=[dict(item, sha256='0' * 64) for item in m['files']])]
        for number, change in enumerate(changes):
            with self.subTest(case=number), self.assertRaises(ValueError):
                restore_instance(self.rewrite(change), self.restored, APP, self.env)
            self.assertFalse(self.restored.exists())

    def test_unsafe_members_and_unlisted_files_are_refused(self):
        for name in ('../escaped.txt', '/absolute.txt', 'C:/escaped.txt', 'browser/../escaped.txt',
                     'browser\\escaped.txt', 'data/CON.json', 'data/db.sqlite3', 'MANIFEST.JSON', 'extra.txt'):
            with self.subTest(name=name):
                target = self.output.parent / 'unsafe.zip'
                with zipfile.ZipFile(self.output) as original, zipfile.ZipFile(target, 'w') as result:
                    for info in original.infolist():
                        result.writestr(info, original.read(info))
                    import warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter('ignore', UserWarning)
                        result.writestr(name, b'synthetic')
                with self.assertRaises(ValueError):
                    restore_instance(target, self.restored, APP, self.env)
                self.assertFalse(self.restored.exists())
        target = self.output.parent / 'linked.zip'
        with zipfile.ZipFile(self.output) as original, zipfile.ZipFile(target, 'w') as result:
            for info in original.infolist():
                if info.filename == 'data/db.sqlite3':
                    info.external_attr = (stat.S_IFLNK | 0o777) << 16
                result.writestr(info, original.read(info))
        with self.assertRaises(ValueError):
            restore_instance(target, self.restored, APP, self.env)
        self.assertFalse(self.restored.exists())

    def test_unknown_database_migration_is_refused_even_with_matching_hashes(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("INSERT INTO django_migrations(app,name,applied) VALUES('core','9999_future','2026-12-02')")
        future = self.output.parent / 'future.zip'
        export_instance(self.root, future)
        with self.assertRaises(ValueError):
            restore_instance(future, self.restored, APP, self.env)
        self.assertFalse(self.restored.exists())

    def test_partial_copy_stays_incomplete_and_startup_refuses_it(self):
        with patch('core.instance_restore.shutil.copyfile', side_effect=OSError('synthetic disk full')):
            with self.assertRaises(ValueError):
                restore_instance(self.output, self.restored, APP, self.env)
        self.assertEqual(json.loads((self.restored / 'initialization.json').read_text())['status'], 'incomplete')
        with self.assertRaises(StartupError):
            validate_layout(self.restored, self.restored / 'app', {})
        with self.assertRaises(ValueError):
            restore_instance(self.output, self.restored, APP, self.env)

    def test_roundtrip_preserves_database_and_original_files(self):
        source_before = self.database.read_bytes()
        archive_before = self.output.read_bytes()
        restore_instance(self.output, self.restored, APP, self.env)
        self.assertEqual(self.database.read_bytes(), source_before)
        self.assertEqual(self.output.read_bytes(), archive_before)
        config = load_runtime_config(self.restored, {})
        old_config = load_runtime_config(self.root, {})
        self.assertNotEqual(config['DJANGO_SECRET_KEY'], old_config['DJANGO_SECRET_KEY'])
        self.assertEqual(config['DJANGO_DATABASE_PATH'], str(self.restored / 'data/db.sqlite3'))
        self.assertEqual(config['DJANGO_BROWSER_BACKUP_ROOT'], str(self.restored / '.browser-backups'))
        self.assertEqual(config['DJANGO_DEBUG'], '0')
        self.assertEqual(json.loads((self.restored / 'initialization.json').read_text())['status'], 'complete')
        self.assertFalse(list((self.restored / '.browser-backups').rglob('*.json')))
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual((self.restored / 'data/db.sqlite3').read_bytes(), archive.read('data/db.sqlite3'))
        env = dict(self.env, BBLIFE_ENV_FILE=str(self.restored / '.env'), DJANGO_SETTINGS_MODULE='config.settings',
                   PYTHONDONTWRITEBYTECODE='1')
        worker = '''
import django
django.setup()
from django.conf import settings
settings.ALLOWED_HOSTS = ['testserver']
from django.test import Client
from django.contrib.auth import get_user_model
from core.models import HabitLog, Task, BlackboardNote, UserSetting
assert get_user_model().objects.count() == 2
for username, password, own, foreign in [('synthetic-a','Synthetic-Harbor-729!','A task','B task'), ('synthetic-b','Synthetic-Second-283!','B task','A task')]:
    client = Client()
    response = client.post('/accounts/login/', {'username': username, 'password': password})
    assert response.status_code == 302 and response.url == '/'
    page = client.get('/tasks/').content.decode()
    assert own in page and foreign not in page
    assert client.get('/accounts/first-account/').url == '/'
assert HabitLog.objects.get().note == 'legacy note'
assert HabitLog.objects.get().notes == 'current notes'
assert Task.objects.get(name='A task').actual_minutes == 12
assert Task.objects.get(name='A task').estimated_minutes == 30
assert BlackboardNote.objects.get().content == 'saved board'
first = UserSetting.objects.get(user__username='synthetic-a')
second = UserSetting.objects.get(user__username='synthetic-b')
assert (first.theme, first.display_name, first.dashboard_tagline) == ('light', 'Synthetic Life', 'One step today')
assert first.editor_sizes == {'blackboard-width': 600, 'daily-completed': 450}
assert (first.dashboard_subtitle, first.show_weekday, first.bookmark_tip_dismissed) == ('One thing at a time', False, True)
assert first.brand_icon.startswith('data:image/png;base64,') and first.habit_icon.startswith('data:image/png;base64,')
assert first.avatar_icon.startswith('data:image/png;base64,') and first.avatar_icon != first.brand_icon
assert first.brand_icon != second.brand_icon and first.habit_icon != first.brand_icon
assert (second.theme, second.display_name, second.editor_sizes) == ('charcoal', 'Second Space', {})
'''
        result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=APP, env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Synthetic restored-instance login/business checks failed.')

    def test_cli_success_and_repeat_refusal(self):
        command = [sys.executable, '-B', str(APP / 'scripts/restore_instance.py'),
                   '--source', str(self.output), '--instance-root', str(self.restored)]
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 0)
        before = (self.restored / 'data/db.sqlite3').read_bytes()
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 1)
        self.assertEqual((self.restored / 'data/db.sqlite3').read_bytes(), before)
