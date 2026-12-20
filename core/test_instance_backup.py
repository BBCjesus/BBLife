"""Whole-instance export against temporary, synthetic disk databases only."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

from config.environment import KEYS
from config.version import VERSION
from config.initialization import initialize_instance
from core.instance_backup import export_instance

APP = Path(__file__).resolve().parent.parent


class InstanceBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = tempfile.TemporaryDirectory(prefix='bblife-synthetic-backup-fixture-')
        cls.addClassCleanup(cls.fixture.cleanup)
        cls.baseline = Path(cls.fixture.name) / 'instance'
        env = {k: v for k, v in os.environ.items()
               if k not in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}}
        initialize_instance(cls.baseline, APP, env)
        env.update(BBLIFE_ENV_FILE=str(cls.baseline / '.env'), DJANGO_SETTINGS_MODULE='config.settings',
                   PYTHONDONTWRITEBYTECODE='1')
        code = '''
import django
django.setup()
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.utils import timezone
from core.models import Task, Habit, HabitLog, BlackboardNote, UserSetting
from core.appearance import normalize_icon
from django.core.files.uploadedfile import SimpleUploadedFile
from io import BytesIO
from PIL import Image

def icon(color):
    stream = BytesIO()
    Image.new('RGBA', (300, 150), color).save(stream, format='PNG')
    return normalize_icon(SimpleUploadedFile('synthetic.png', stream.getvalue(), content_type='image/png'))
a = get_user_model().objects.create_user(username='synthetic-a', password='Synthetic-Harbor-729!')
b = get_user_model().objects.create_user(username='synthetic-b', password='Synthetic-Second-283!')
Task.objects.create(user=a, name='A task', actual_minutes=12, estimated_minutes=30)
Task.objects.create(user=b, name='B task')
habit = Habit.objects.create(user=a, name='A habit')
HabitLog.objects.create(user=a, habit=habit, date=timezone.localdate(), note='legacy note', notes='current notes')
BlackboardNote.objects.create(user=a, content='saved board')
UserSetting.objects.create(user=a, theme='light', display_name='Synthetic Life',
                           dashboard_tagline='One step today', dashboard_subtitle='One thing at a time',
                           show_weekday=False, bookmark_tip_dismissed=True,
                           brand_icon=icon('green'), habit_icon=icon('blue'), avatar_icon=icon('orange'),
                           editor_sizes={'blackboard-width': 600, 'daily-completed': 450})
UserSetting.objects.create(user=b, theme='charcoal', display_name='Second Space', brand_icon=icon('purple'))
Session.objects.create(session_key='synthetic-session', session_data='synthetic-session-data', expire_date=timezone.now())
'''
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=APP, env=env, capture_output=True)
        if result.returncode:
            raise RuntimeError('Synthetic backup fixture creation failed.')

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bblife-synthetic-backup-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / '实例 with space'
        shutil.copytree(self.baseline, self.root)
        self.database = self.root / 'data/db.sqlite3'
        self.output = Path(self.temp.name) / '完整备份.zip'

    def browser_export(self):
        profile = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
        data = {'format': 'legion-browser-backup', 'version': 1, 'app': 'bblife',
                'account': '1', 'profile': profile, 'tab': profile,
                'origin': 'http://127.0.0.1:8000', 'capturedAt': '2026-12-02T01:00:00Z',
                'localStorage': {'bblife:blackboard-draft:1': 'synthetic draft'},
                'sessionStorage': {}, 'indexedDB': None}
        target = self.root / '.browser-backups' / 'user-1' / profile / 'tab.json'
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps({'snapshot': data}), encoding='utf-8')
        return target

    def test_invalid_paths_and_existing_output_do_not_write(self):
        self.output.write_bytes(b'existing backup')
        with self.assertRaises(ValueError):
            export_instance(self.root, self.output)
        self.assertEqual(self.output.read_bytes(), b'existing backup')
        for root, output in ((Path('relative'), self.output),
                             (self.root, self.root / 'backup.zip'),
                             (self.root / 'missing', self.output.parent / 'new.zip')):
            with self.subTest(root=str(root)), self.assertRaises(ValueError):
                export_instance(root, output)
        self.assertFalse((self.root / 'missing').exists())

    def test_invalid_database_is_refused_and_source_preserved(self):
        self.database.write_bytes(b'synthetic-invalid-database')
        with self.assertRaises(sqlite3.Error):
            export_instance(self.root, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.database.read_bytes(), b'synthetic-invalid-database')

    def test_browser_snapshots_are_excluded_even_when_invalid(self):
        path = self.browser_export()
        path.write_text('{invalid json', encoding='utf-8')
        before = self.database.read_bytes()
        manifest = export_instance(self.root, self.output)
        self.assertEqual(manifest['browser_exports'], 0)
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(set(archive.namelist()), {'manifest.json', 'data/db.sqlite3'})
        self.assertEqual(self.database.read_bytes(), before)

    def test_broken_foreign_keys_refuse_export(self):
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute('UPDATE core_task SET user_id=-1')
        before = self.database.read_bytes()
        with self.assertRaises(ValueError):
            export_instance(self.root, self.output)
        self.assertFalse(self.output.exists())
        self.assertEqual(self.database.read_bytes(), before)

    def test_linked_paths_are_refused(self):
        from unittest.mock import patch
        from config.instance import StartupError
        with patch('core.instance_backup.reject_links', side_effect=StartupError('synthetic link')):
            with self.assertRaises(ValueError):
                export_instance(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_old_receipt_version_is_not_guessed_and_incomplete_is_refused(self):
        receipt = self.root / 'initialization.json'
        receipt.write_text('{"status":"complete"}', encoding='utf-8')
        manifest = export_instance(self.root, self.output)
        self.assertIsNone(manifest['application_version'])
        self.assertEqual(manifest['exporter_version'], VERSION)
        receipt.write_text('{"status":"incomplete"}', encoding='utf-8')
        with self.assertRaises(ValueError):
            export_instance(self.root, self.output.parent / 'incomplete.zip')

    def test_archive_scope_hashes_and_source_preservation(self):
        self.browser_export()
        (self.root / 'logs/private.log').write_text('not part of backup', encoding='utf-8')
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        manifest = export_instance(self.root, self.output)
        self.assertEqual(manifest['browser_exports'], 0)
        self.assertEqual(manifest['application_version'], VERSION)
        self.assertEqual(manifest['exporter_version'], VERSION)
        with zipfile.ZipFile(self.output) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {'manifest.json'} | {f['path'] for f in manifest['files']})
            for entry in manifest['files']:
                payload = archive.read(entry['path'])
                self.assertEqual(len(payload), entry['bytes'])
                self.assertEqual(hashlib.sha256(payload).hexdigest(), entry['sha256'])
            restored = self.output.parent / 'snapshot.sqlite3'
            restored.write_bytes(archive.read('data/db.sqlite3'))
        with closing(sqlite3.connect(restored)) as connection, connection:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM auth_user').fetchone(), (2,))
            with closing(sqlite3.connect(self.database)) as source, source:
                self.assertEqual(connection.execute('SELECT username, password FROM auth_user ORDER BY id').fetchall(),
                                 source.execute('SELECT username, password FROM auth_user ORDER BY id').fetchall())
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM django_session').fetchone(), (0,))
            self.assertEqual(connection.execute('SELECT note, notes FROM core_habitlog').fetchone(), ('legacy note', 'current notes'))
            self.assertEqual(connection.execute('SELECT actual_minutes, estimated_minutes FROM core_task WHERE name=?', ('A task',)).fetchone(), (12, 30))
            self.assertEqual(connection.execute('SELECT content FROM core_blackboardnote').fetchone(), ('saved board',))
        self.assertEqual(before, {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_wal_commits_are_included_without_changing_source_rows(self):
        with closing(sqlite3.connect(self.database)) as source, source:
            source.execute('PRAGMA journal_mode=WAL')
            source.execute("UPDATE core_task SET name='latest WAL task' WHERE name='A task'")
            source.commit()
            export_instance(self.root, self.output)
            self.assertEqual(source.execute('SELECT COUNT(*) FROM django_session').fetchone(), (1,))
            with zipfile.ZipFile(self.output) as archive:
                snapshot = self.output.parent / 'wal-snapshot.sqlite3'
                snapshot.write_bytes(archive.read('data/db.sqlite3'))
            with closing(sqlite3.connect(snapshot)) as restored, restored:
                self.assertEqual(restored.execute("SELECT COUNT(*) FROM core_task WHERE name='latest WAL task'").fetchone(), (1,))

    def test_cli_reports_success_and_refuses_overwrite(self):
        command = [sys.executable, '-B', str(APP / 'scripts/backup_instance.py'),
                   '--instance-root', str(self.root), '--output', str(self.output)]
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
        before = self.output.read_bytes()
        self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
        self.assertEqual(self.output.read_bytes(), before)
