"""Real local import/undo/upgrade over disposable disk databases."""
from contextlib import closing
import hashlib
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from config.initialization import initialize_instance
from config.local_data import (DataOperationError, cleanup_redundant_imports, clean_environment,
                               ensure_current, import_data, operation_lock, previous_root, undo_import)
from config.local_selection import SelectionError, selected_instance_root, selection_file
from core.instance_backup import export_instance

APP = Path(__file__).resolve().parent.parent


class LocalDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bblife-round2-synthetic-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.env = clean_environment()
        self.env['LOCALAPPDATA'] = str(self.home)
        self.root = self.home / 'BBLife'
        initialize_instance(self.root, APP, self.env)

    def seed(self, root, count, *, old=False):
        worker = '''
import django, sys
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
if sys.argv[2] == 'old':
    executor = MigrationExecutor(connection)
    executor.migrate([('core', '0061_editor_sizes')])
    models = executor.loader.project_state([('core', '0061_editor_sizes')]).apps
    User, Task, Setting = models.get_model('auth', 'User'), models.get_model('core', 'Task'), models.get_model('core', 'UserSetting')
else:
    from django.contrib.auth import get_user_model
    from core.models import Task, UserSetting as Setting
    User = get_user_model()
from django.contrib.auth.hashers import make_password
user = User.objects.create(username='local-synthetic', password=make_password('1'))
Task.objects.bulk_create([Task(user_id=user.pk, name='task-' + str(i)) for i in range(int(sys.argv[1]))])
values = dict(user_id=user.pk, theme='charcoal', display_name='synthetic desk')
if sys.argv[2] != 'old': values['avatar_icon'] = 'synthetic-avatar'
Setting.objects.create(**values)
'''
        result = subprocess.run([sys.executable, '-B', '-c', worker, str(count), 'old' if old else 'new'], cwd=APP,
                                env=self.env | {'BBLIFE_ENV_FILE': str(root / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'}, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Synthetic fixture seeding failed')

    def count(self, root):
        with closing(sqlite3.connect(root / 'data/db.sqlite3')) as database, database:
            return database.execute('SELECT COUNT(*) FROM core_task').fetchone()[0]

    def test_30_import_100_and_undo_30_without_merging_or_overwriting(self):
        self.seed(self.root, 30)
        incoming = self.home / 'incoming'
        initialize_instance(incoming, APP, self.env)
        self.seed(incoming, 100)
        archive = self.home / 'incoming.zip'
        export_instance(incoming, archive)
        before = (self.root / 'data/db.sqlite3').read_bytes()
        imported = import_data(archive, APP, self.env)
        self.assertEqual(selected_instance_root(self.env)[0], imported)
        self.assertEqual(self.count(imported), 100)
        self.assertEqual(previous_root(self.env), self.root)
        with closing(sqlite3.connect(imported / 'data/db.sqlite3')) as database, database:
            self.assertEqual(database.execute('SELECT avatar_icon FROM core_usersetting').fetchone(), ('synthetic-avatar',))
        worker = "import django; django.setup(); from core.models import Task; from django.contrib.auth import get_user_model; Task.objects.create(user=get_user_model().objects.get(), name='after-import')"
        result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=APP,
                                env=self.env | {'BBLIFE_ENV_FILE': str(imported / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'}, capture_output=True)
        self.assertEqual(result.returncode, 0)
        reverted = undo_import(APP, self.env)
        self.assertEqual(reverted, self.root)
        self.assertEqual(self.count(reverted), 30)
        self.assertEqual(self.count(imported), 101)
        self.assertIsNone(previous_root(self.env))
        self.assertEqual((self.root / 'data/db.sqlite3').read_bytes(), before)

    def test_direct_upgrade_preserves_old_data_and_known_password(self):
        self.seed(self.root, 30, old=True)
        before = hashlib.sha256((self.root / 'data/db.sqlite3').read_bytes()).hexdigest()
        upgraded = ensure_current(self.root, APP, self.env)
        self.assertNotEqual(upgraded, self.root)
        self.assertEqual(self.count(upgraded), 30)
        self.assertEqual(selected_instance_root(self.env)[0], upgraded)
        self.assertEqual(hashlib.sha256((self.root / 'data/db.sqlite3').read_bytes()).hexdigest(), before)
        worker = '''
import django
django.setup()
from django.test import Client
from core.models import UserSetting
client = Client(HTTP_HOST='127.0.0.1')
assert client.login(username='local-synthetic', password='1')
assert client.get('/').status_code == 200
assert UserSetting.objects.get().theme == 'charcoal'
'''
        result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=APP,
                                env=self.env | {'BBLIFE_ENV_FILE': str(upgraded / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'}, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Upgraded original-password login failed')
        self.assertEqual(ensure_current(upgraded, APP, self.env), upgraded)

    def test_invalid_archive_and_missing_undo_leave_selection_unchanged(self):
        bad = self.home / 'bad.zip'
        bad.write_bytes(b'synthetic invalid zip')
        with self.assertRaises(Exception): import_data(bad, APP, self.env)
        self.assertFalse(selection_file(self.env).exists())
        with self.assertRaises(DataOperationError): undo_import(APP, self.env)
        self.assertEqual(selected_instance_root(self.env)[0], self.root)

    def test_concurrent_operation_is_refused(self):
        with operation_lock(self.env):
            with self.assertRaises(DataOperationError):
                with operation_lock(self.env): pass

    def test_crashed_operation_releases_os_lock(self):
        worker = "import os;from config.local_data import operation_lock\nwith operation_lock(): os._exit(7)"
        result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=APP, env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 7)
        self.assertTrue((self.home / 'BBLife-managed/operation.lock').exists())
        with operation_lock(self.env): pass

    def test_development_receipt_upgrades_copy_and_refuses_future_version(self):
        self.seed(self.root, 2)
        receipt = self.root / 'initialization.json'
        state = json.loads(receipt.read_text())
        state['application_version'] = '1.0.0-dev'
        receipt.write_text(json.dumps(state), encoding='utf-8')
        database_before = (self.root / 'data/db.sqlite3').read_bytes()
        receipt_before = receipt.read_bytes()
        upgraded = ensure_current(self.root, APP, self.env)
        self.assertNotEqual(upgraded, self.root)
        self.assertEqual(self.count(upgraded), 2)
        self.assertEqual(json.loads((upgraded / 'initialization.json').read_text())['application_version'], '1.0.0')
        self.assertEqual((self.root / 'data/db.sqlite3').read_bytes(), database_before)
        self.assertEqual(receipt.read_bytes(), receipt_before)
        self.assertTrue(list((self.home / 'BBLife-managed').glob('before-update-*.zip')))
        state['application_version'] = '9.0.0'
        receipt.write_text(json.dumps(state), encoding='utf-8')
        with self.assertRaises(ValueError): ensure_current(self.root, APP, self.env)

    def test_failed_activation_keeps_current_selection_and_original_database(self):
        self.seed(self.root, 30)
        archive = self.home / 'incoming.zip'
        export_instance(self.root, archive)
        before = (self.root / 'data/db.sqlite3').read_bytes()
        with patch('config.local_data.activate_instance', side_effect=SelectionError('synthetic preflight failure')):
            with self.assertRaises(SelectionError): import_data(archive, APP, self.env)
        self.assertEqual(selected_instance_root(self.env)[0], self.root)
        self.assertFalse(selection_file(self.env).exists())
        self.assertEqual((self.root / 'data/db.sqlite3').read_bytes(), before)

    def test_failed_upgrade_keeps_original_and_launch_selection(self):
        self.seed(self.root, 30, old=True)
        before = (self.root / 'data/db.sqlite3').read_bytes()
        with patch('config.local_data.restore_instance', side_effect=ValueError('synthetic migration failure')):
            with self.assertRaises(ValueError): ensure_current(self.root, APP, self.env)
        self.assertFalse(selection_file(self.env).exists())
        self.assertEqual((self.root / 'data/db.sqlite3').read_bytes(), before)

    def test_repeated_imports_cleanup_only_old_unchanged_unreferenced_copy(self):
        self.seed(self.root, 1)
        archive = self.home / 'repeat.zip'
        export_instance(self.root, archive)
        phases = []
        first = import_data(archive, APP, self.env, progress=phases.append)
        second = import_data(archive, APP, self.env)
        third = import_data(archive, APP, self.env)
        folder = first.parent
        protected_zips = list((folder / 'import-archives').glob('*.zip'))
        self.assertEqual(len(protected_zips), 1)
        self.assertEqual(phases, ['正在校验备份', '正在准备新数据副本', '正在预检并切换数据'])
        self.assertEqual(cleanup_redundant_imports(self.env), 0)
        future = datetime.now(timezone.utc) + timedelta(days=8)
        # A listener still using an earlier selection must also be protected.
        from config.local_runtime import runtime_file
        running = runtime_file(self.env)
        running.write_text(json.dumps({'format': 'bblife-local-listener', 'generation': 'a' * 32,
                                       'port': 8000, 'instance_root': str(first)}))
        self.assertEqual(cleanup_redundant_imports(self.env, now=future), 0)
        running.unlink()
        self.assertEqual(cleanup_redundant_imports(self.env, now=future + timedelta(days=1)), 1)
        self.assertFalse(first.exists())
        for root in (self.root, second, third): self.assertTrue(root.exists())
        self.assertTrue(archive.exists())
        self.assertTrue(protected_zips[0].exists())
        self.assertEqual(selected_instance_root(self.env)[0], third)
        self.assertEqual(previous_root(self.env), second)
        self.assertEqual(undo_import(APP, self.env), second)
        self.assertEqual(self.count(second), 1)

    def test_cleanup_preserves_modified_unknown_and_unbacked_copies(self):
        archive = self.home / 'repeat.zip'
        export_instance(self.root, archive)
        first = import_data(archive, APP, self.env)
        second = import_data(archive, APP, self.env)
        third = import_data(archive, APP, self.env)
        with closing(sqlite3.connect(first / 'data/db.sqlite3')) as db, db: db.execute('PRAGMA user_version = 1')
        folder = first.parent
        unknown = folder / ('imported-' + 'f' * 32)
        unknown.mkdir()
        # A forged path cannot escape the managed directory.
        (folder / 'import-records' / 'imported-invalid.json').write_text(json.dumps({'directory': str(self.root)}))
        future = datetime.now(timezone.utc) + timedelta(days=8)
        self.assertEqual(cleanup_redundant_imports(self.env, now=future), 0)
        self.assertTrue(first.exists())
        self.assertTrue(unknown.exists())
        # Even an unchanged copy must be retained if its protected ZIP is damaged.
        record = json.loads((folder / 'import-records' / (first.name + '.json')).read_text())
        with closing(sqlite3.connect(first / 'data/db.sqlite3')) as db, db: db.execute('PRAGMA user_version = 0')
        (folder / 'import-archives' / (record['archive_sha256'] + '.zip')).write_bytes(b'damaged synthetic archive')
        self.assertEqual(cleanup_redundant_imports(self.env, now=future + timedelta(days=1)), 0)
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())
        self.assertTrue(third.exists())
