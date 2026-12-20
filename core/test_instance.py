"""Negative-first preflight checks against temporary synthetic instances only."""
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

from config.instance import StartupError, check_database, validate_layout


class ProductionPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for relative in ['app/staticfiles', 'data', 'logs', '.browser-backups']:
            (self.root / relative).mkdir(parents=True, exist_ok=True)
        self.db = self.root / 'data/db.sqlite3'

    def configure(self, **changes):
        values = {'DJANGO_SECRET_KEY': 'synthetic-preflight-only', 'DJANGO_DEBUG': '0',
                  'DJANGO_ALLOWED_HOSTS': '127.0.0.1,localhost', 'DJANGO_DATABASE_PATH': str(self.db),
                  'DJANGO_BROWSER_BACKUP_ROOT': str(self.root / '.browser-backups')}
        values.update(changes)
        (self.root / '.env').write_text('\n'.join(key + '=' + value for key, value in values.items()), encoding='utf-8')

    def database(self):
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute('CREATE TABLE django_migrations (app TEXT, name TEXT)')
            connection.execute("INSERT INTO django_migrations VALUES ('core', 'synthetic')")

    def test_missing_config_and_missing_database_never_create_database(self):
        with self.assertRaises(StartupError): validate_layout(self.root, self.root / 'app', {})
        self.configure()
        with self.assertRaises(StartupError): validate_layout(self.root, self.root / 'app', {})
        self.assertFalse(self.db.exists())

    def test_repository_location_and_relative_root_are_rejected(self):
        with self.assertRaises(StartupError): validate_layout(self.root, self.root / 'repository', {})
        with self.assertRaises(StartupError): validate_layout('relative', self.root / 'app', {})

    def test_separate_program_and_data_layout(self):
        self.configure()
        self.database()
        program_temp = tempfile.TemporaryDirectory(prefix='bblife-program-synthetic-')
        self.addCleanup(program_temp.cleanup)
        program = Path(program_temp.name)
        (program / 'staticfiles').mkdir(parents=True)
        env_file, database = validate_layout(self.root, program, {}, separate_app=True)
        self.assertEqual(env_file, self.root / '.env')
        self.assertEqual(database, self.db)
        with self.assertRaises(StartupError):
            validate_layout(self.root, program, {})
        with self.assertRaises(StartupError):
            validate_layout(self.root, self.root / 'app', {}, separate_app=True)

    def test_incomplete_or_invalid_receipt_is_rejected(self):
        self.configure()
        self.database()
        for receipt in ('{"status":"incomplete"}', '{invalid', '[]',
                        '{"status":"complete","application_version":"9.0.0"}'):
            (self.root / 'initialization.json').write_text(receipt, encoding='utf-8')
            with self.subTest(receipt=receipt), self.assertRaises(StartupError):
                validate_layout(self.root, self.root / 'app', {})

    def test_wrong_paths_debug_and_nonlocal_hosts_are_rejected(self):
        self.database()
        for changes in [{'DJANGO_DATABASE_PATH': str(self.root / 'other.sqlite3')},
                        {'DJANGO_BROWSER_BACKUP_ROOT': 'relative'}, {'DJANGO_DEBUG': '1'},
                        {'DJANGO_ALLOWED_HOSTS': '*'}, {'DJANGO_SECRET_KEY': ''}]:
            self.configure(**changes)
            with self.subTest(changes=list(changes)), self.assertRaises(StartupError):
                validate_layout(self.root, self.root / 'app', {})

    def test_conflicting_process_configuration_is_rejected(self):
        self.database(); self.configure()
        for environ in [{'BBLIFE_ENV_FILE': str(self.root / 'other.env')},
                        {'DJANGO_DATABASE_PATH': str(self.root / 'other.sqlite3')}]:
            with self.subTest(keys=list(environ)), self.assertRaises(StartupError):
                validate_layout(self.root, self.root / 'app', environ)

    def test_valid_preflight_and_database_check_do_not_change_bytes(self):
        self.database(); self.configure()
        before = hashlib.sha256(self.db.read_bytes()).hexdigest()
        _, database = validate_layout(self.root, self.root / 'app', {})
        check_database(database, {('core', 'synthetic')})
        self.assertEqual(hashlib.sha256(self.db.read_bytes()).hexdigest(), before)
        self.assertFalse(list(self.root.rglob('*-journal')))

    def test_pending_or_unknown_migrations_are_rejected_without_writes(self):
        self.database()
        before = self.db.read_bytes()
        for expected in [set(), {('core', 'later')}]:
            with self.assertRaises(StartupError): check_database(self.db, expected)
        self.assertEqual(self.db.read_bytes(), before)

    def test_unmigrated_database_is_rejected(self):
        self.db.write_bytes(b'')
        with self.assertRaises(StartupError): check_database(self.db, {('core', 'synthetic')})
        self.assertEqual(self.db.read_bytes(), b'')
