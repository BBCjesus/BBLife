"""Synthetic offline distribution workflow; no listener or Docker daemon required."""
from contextlib import closing
import io
import getpass
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from selfhost import prepare, read_password, require_empty_data, APP
from server_runtime import operation_lock
from config.environment import KEYS


class PreparationTests(unittest.TestCase):
    def test_invalid_hosts_timezone_relative_and_existing_root_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'new'
            for hosts, zone in [(['*'], 'UTC'), (['host\nDEBUG=1'], 'UTC'),
                                (['https://host'], 'UTC'), (['host'], 'Invalid/Zone')]:
                with self.subTest(hosts=hosts, zone=zone), self.assertRaises((ValueError, KeyError)):
                    prepare(root, hosts, zone)
                self.assertFalse(root.exists())
            with self.assertRaises(ValueError): prepare(Path('relative'), ['localhost'])
            with self.assertRaises(ValueError): prepare(Path(folder), ['localhost'])

    def test_prepare_persists_secret_without_printing_it_or_creating_database(self):
        with tempfile.TemporaryDirectory() as folder, patch('sys.stdout', new_callable=io.StringIO) as output:
            root = Path(folder) / 'new'
            prepare(root, ['life.example.com'], 'UTC')
            values = dict(line.split('=', 1) for line in (root / 'config/runtime.env').read_text().splitlines())
            self.assertGreaterEqual(len(values['DJANGO_SECRET_KEY']), 50)
            self.assertEqual(values['DJANGO_ALLOWED_HOSTS'], '127.0.0.1,life.example.com')
            self.assertEqual(values['DJANGO_DATABASE_PATH'], '/instance/data/db.sqlite3')
            self.assertFalse((root / 'data/db.sqlite3').exists())
            self.assertEqual(output.getvalue(), '')
            before = (root / 'config/runtime.env').read_bytes()
            with self.assertRaises(ValueError): prepare(root, ['other'])
            self.assertEqual((root / 'config/runtime.env').read_bytes(), before)

    def test_hidden_password_requires_terminal_and_matching_nonblank_values(self):
        with patch('sys.stdin.isatty', return_value=False), patch('getpass.getpass') as prompt:
            with self.assertRaises(ValueError): read_password()
            prompt.assert_not_called()
        for values in (['', ''], [' ', ' '], ['one', 'two']):
            with patch('sys.stdin.isatty', return_value=True), patch('getpass.getpass', side_effect=values):
                with self.assertRaises(ValueError): read_password()
        def fallback(*args):
            warnings.warn('synthetic echo fallback', getpass.GetPassWarning)
        with patch('sys.stdin.isatty', return_value=True), patch('getpass.getpass', side_effect=fallback):
            with self.assertRaises(getpass.GetPassWarning): read_password()

    def test_operation_lock_excludes_server_and_maintenance_until_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'data').mkdir()
            handle = operation_lock(root)
            try:
                require_empty_data(root)
                with self.assertRaises(ValueError): operation_lock(root)
            finally:
                handle.close()
            operation_lock(root).close()


class DistributionWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.instance('original')

    def instance(self, name):
        root = self.base / name
        prepare(root, ['localhost'], 'UTC')
        # All credentials and TLS text in these offline tests are synthetic.
        (root / 'config/runtime.env').write_text(
            'DJANGO_SECRET_KEY=synthetic-selfhost-offline-test-' + 'x' * 60 + '\n'
            'DJANGO_DEBUG=0\nDJANGO_ALLOWED_HOSTS=localhost,127.0.0.1\n'
            f'DJANGO_DATABASE_PATH={root / "data/db.sqlite3"}\n'
            f'DJANGO_BROWSER_BACKUP_ROOT={root / "browser-backups"}\n', encoding='utf-8')
        for name in ('server.crt', 'server.key', 'ca.crt'):
            (root / 'config' / name).write_text('synthetic-offline-not-a-certificate')
        return root

    def worker(self, expression, root=None, success=True):
        root = root or self.root
        env = {k: v for k, v in os.environ.items()
               if k not in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}}
        # Supply all selectors explicitly; never fall back to a developer .env.
        env.update(BBLIFE_ENV_FILE=str(root / 'config/runtime.env'), PYTHONDONTWRITEBYTECODE='1')
        code = ('import sys; from pathlib import Path; '
                f'sys.path.insert(0, {str(APP / "deploy")!r}); '
                'import selfhost; from server_runtime import configure, preflight; '
                f'root=Path({str(root)!r}); ' + expression)
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=APP, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, success,
                         'Unexpected synthetic worker outcome: ' + result.stderr[-1800:])
        return result

    def test_initialize_backup_restore_upgrade_and_password_reset(self):
        self.worker("selfhost.initialize(root, 'personal-test', 'synthetic-first-password')")
        self.worker("configure(root); import django; django.setup(); "
                    "from django.contrib.auth import get_user_model; "
                    "from core.models import BlackboardNote; "
                    "from django.contrib.sessions.models import Session; "
                    "from django.utils import timezone; "
                    "BlackboardNote.objects.create(user=get_user_model().objects.get(), content='synthetic saved note'); "
                    "Session.objects.create(session_key='synthetic-session', session_data='synthetic', expire_date=timezone.now())")
        database = self.root / 'data/db.sqlite3'
        with closing(sqlite3.connect(database)) as connection:
            self.assertEqual(connection.execute('SELECT username,is_staff,is_superuser FROM auth_user').fetchall(),
                             [('personal-test', 0, 0)])
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM core_usersetting').fetchone(), (1,))
        before = database.read_bytes()
        self.worker("selfhost.initialize(root, 'second', 'synthetic-password')", success=False)
        self.assertEqual(database.read_bytes(), before)
        archive = self.base / 'saved.zip'
        self.worker(f'selfhost.backup(root, Path({str(archive)!r}))')
        self.assertEqual(database.read_bytes(), before)
        archive_bytes = archive.read_bytes()
        self.worker(f'selfhost.backup(root, Path({str(archive)!r}))', success=False)
        self.assertEqual(archive.read_bytes(), archive_bytes)
        with zipfile.ZipFile(archive) as source:
            self.assertEqual(set(source.namelist()), {'data/db.sqlite3', 'manifest.json'})
            self.assertEqual(json.loads(source.read('manifest.json'))['browser_exports'], 0)
        for upgrade in (False, True):
            target = self.instance('upgraded' if upgrade else 'restored')
            self.worker(f'selfhost.restore(root, Path({str(archive)!r}), {upgrade!r})', target)
            self.worker("configure(root); import django; django.setup(); "
                        "from django.contrib.auth import authenticate; "
                        "from core.models import BlackboardNote; "
                        "from django.contrib.sessions.models import Session; "
                        "assert authenticate(username='personal-test', password='synthetic-first-password'); "
                        "assert BlackboardNote.objects.get().content == 'synthetic saved note'; "
                        "assert not Session.objects.exists()", target)
            self.worker(f'selfhost.restore(root, Path({str(archive)!r}))', target, success=False)
        self.worker("selfhost.reset_password(root, 'personal-test', 'synthetic-next-password')")
        self.worker("configure(root); import django; django.setup(); "
                    "from django.contrib.auth import authenticate; "
                    "from django.contrib.sessions.models import Session; "
                    "from core.models import BlackboardNote; "
                    "assert authenticate(username='personal-test', password='synthetic-next-password'); "
                    "assert authenticate(username='personal-test', password='synthetic-first-password') is None; "
                    "assert not Session.objects.exists(); "
                    "assert BlackboardNote.objects.get().content == 'synthetic saved note'")
        self.assertEqual(archive.read_bytes(), archive_bytes)

    def test_startup_rejects_database_without_active_account(self):
        self.worker("selfhost.initialize(root, 'personal-test', 'synthetic-password')")
        self.worker("configure(root); import django; django.setup(); "
                    "from django.contrib.auth import get_user_model; "
                    "get_user_model().objects.update(is_active=False)")
        self.worker('preflight(root)', success=False)

    def test_bad_inputs_never_publish_database(self):
        self.worker("selfhost.initialize(root, 'invalid username!', 'synthetic-password')", success=False)
        self.assertFalse((self.root / 'data/db.sqlite3').exists())
        self.worker("selfhost.initialize(root, 'valid-user', ' ')", success=False)
        self.assertFalse((self.root / 'data/db.sqlite3').exists())
        bad = self.base / 'bad.zip'
        bad.write_bytes(b'not a backup')
        self.worker(f'selfhost.restore(root, Path({str(bad)!r}))', success=False)
        self.assertFalse((self.root / 'data/db.sqlite3').exists())

    def test_maintenance_refuses_active_instance(self):
        handle = operation_lock(self.root)
        try:
            self.worker("selfhost.initialize(root, 'personal-test', 'synthetic-password')", success=False)
            self.assertFalse((self.root / 'data/db.sqlite3').exists())
        finally:
            handle.close()
