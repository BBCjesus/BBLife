"""Real forward migrations only in temporary next-release source and virtual data."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import unittest

from config.version import VERSION
from config.initialization import initialize_instance
from core import test_instance_restore as restore_tests
from core.instance_restore import restore_instance
from core.instance_backup import export_instance

APP = Path(__file__).resolve().parent.parent


class ManualUpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        restore_tests.InstanceRestoreTests.setUpClass.__func__(cls)

    def setUp(self):
        restore_tests.InstanceRestoreTests.setUp(self)
        self.next_app = self.output.parent / 'next-release-source'
        self.next_app.mkdir()
        # Only reviewed source directories, never the repository's config/data/git.
        for name in ('config', 'core', 'templates'):
            shutil.copytree(APP / name, self.next_app / name,
                            ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        shutil.copyfile(APP / 'manage.py', self.next_app / 'manage.py')
        shutil.copyfile(APP / 'LICENSE.txt', self.next_app / 'LICENSE.txt')
        version = self.next_app / 'config/version.py'
        version.write_text(version.read_text(encoding='utf-8').replace("VERSION = " + repr(VERSION), "VERSION = '1.0.1-dev'"), encoding='utf-8')
        self.migration = self.next_app / 'core/migrations/0064_synthetic_release.py'
        self.migration.write_text('''from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies = [('core', '0063_user_avatar')]
    operations = [migrations.AddField(model_name='task', name='synthetic_release_probe', field=models.IntegerField(default=7))]
''', encoding='utf-8')

    def test_matching_version_restore_still_refuses_pending_migrations(self):
        with self.assertRaises(ValueError):
            restore_instance(self.output, self.restored, self.next_app, self.env)
        self.assertFalse(self.restored.exists())

    def test_forward_upgrade_only_changes_new_copy_and_keeps_accounts(self):
        source_before = self.database.read_bytes()
        archive_before = self.output.read_bytes()
        restore_instance(self.output, self.restored, self.next_app, self.env, prepare_update=True)
        self.assertEqual(self.database.read_bytes(), source_before)
        self.assertEqual(self.output.read_bytes(), archive_before)
        receipt = json.loads((self.restored / 'update.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['source_version'], VERSION)
        self.assertEqual(receipt['target_version'], '1.0.1-dev')
        self.assertEqual(receipt['migrations'], [['core', '0064_synthetic_release']])
        self.assertEqual(json.loads((self.restored / 'initialization.json').read_text())['application_version'], '1.0.1-dev')
        with closing(sqlite3.connect(self.restored / 'data/db.sqlite3')) as connection, connection:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(connection.execute('SELECT synthetic_release_probe FROM core_task LIMIT 1').fetchone(), (7,))
            self.assertEqual(connection.execute('SELECT note, notes FROM core_habitlog').fetchone(), ('legacy note', 'current notes'))
            self.assertEqual(connection.execute('SELECT actual_minutes, estimated_minutes FROM core_task WHERE name=?', ('A task',)).fetchone(), (12, 30))
        env = dict(self.env, BBLIFE_ENV_FILE=str(self.restored / '.env'), DJANGO_SETTINGS_MODULE='config.settings',
                   PYTHONDONTWRITEBYTECODE='1')
        code = '''
import django
django.setup()
from django.conf import settings
settings.ALLOWED_HOSTS = ['testserver']
from django.test import Client
from core.models import BlackboardNote, UserSetting
for username, password, own, foreign in [('synthetic-a','Synthetic-Harbor-729!','A task','B task'), ('synthetic-b','Synthetic-Second-283!','B task','A task')]:
    client = Client()
    response = client.post('/accounts/login/', {'username': username, 'password': password})
    assert response.status_code == 302 and response.url == '/'
    page = client.get('/tasks/').content.decode()
    assert own in page and foreign not in page
assert BlackboardNote.objects.get().content == 'saved board'
first = UserSetting.objects.get(user__username='synthetic-a')
assert (first.theme, first.display_name, first.dashboard_tagline) == ('light', 'Synthetic Life', 'One step today')
assert first.editor_sizes == {'blackboard-width': 600, 'daily-completed': 450}
'''
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=self.next_app, env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Synthetic upgraded-account login/isolation failed.')

    def test_failed_migration_keeps_old_instance_and_archive_untouched(self):
        self.migration.write_text('''from django.db import migrations
def fail(apps, schema_editor):
    apps.get_model('core', 'Task').objects.update(name='temporary write before failure')
    raise RuntimeError('synthetic migration failure')
class Migration(migrations.Migration):
    dependencies = [('core', '0063_user_avatar')]
    operations = [migrations.RunPython(fail)]
''', encoding='utf-8')
        before = self.database.read_bytes(), self.output.read_bytes()
        with self.assertRaises(ValueError):
            restore_instance(self.output, self.restored, self.next_app, self.env, prepare_update=True)
        self.assertFalse(self.restored.exists())
        self.assertEqual(before, (self.database.read_bytes(), self.output.read_bytes()))

    def test_higher_source_version_and_unknown_migrations_are_refused(self):
        package = restore_tests.InstanceRestoreTests.rewrite(self, lambda m: dict(m, application_version='2.0.0'))
        with self.assertRaises(ValueError):
            restore_instance(package, self.restored, self.next_app, self.env, prepare_update=True)
        self.assertFalse(self.restored.exists())
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("INSERT INTO django_migrations(app,name,applied) VALUES('core','9999_unknown','2026-12-02')")
        future = self.output.parent / 'unknown.zip'
        export_instance(self.root, future)
        with self.assertRaises(ValueError):
            restore_instance(future, self.restored, self.next_app, self.env, prepare_update=True)
        self.assertFalse(self.restored.exists())

    def test_same_schema_code_update_and_cli_version(self):
        restore_instance(self.output, self.restored, APP, self.env, prepare_update=True)
        receipt = json.loads((self.restored / 'update.json').read_text(encoding='utf-8'))
        self.assertEqual(receipt['migrations'], [])
        result = subprocess.run([sys.executable, '-B', str(APP / 'scripts/prepare_update.py'), '--version'],
                                env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn(VERSION.encode('ascii'), result.stdout)
        cli_target = self.output.parent / 'cli-new-instance'
        command = [sys.executable, '-B', str(APP / 'scripts/prepare_update.py'),
                   '--source', str(self.output), '--instance-root', str(cli_target)]
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 0)
        before = (cli_target / 'data/db.sqlite3').read_bytes()
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 1)
        self.assertEqual((cli_target / 'data/db.sqlite3').read_bytes(), before)

    def test_real_0058_backup_updates_to_current_schema(self):
        old_root = self.output.parent / 'synthetic-0058-instance'
        initialize_instance(old_root, APP, self.env)
        old_env = dict(self.env, BBLIFE_ENV_FILE=str(old_root / '.env'),
                       DJANGO_SETTINGS_MODULE='config.settings', PYTHONDONTWRITEBYTECODE='1')
        seed = '''
import django
django.setup()
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.contrib.auth.hashers import make_password
executor = MigrationExecutor(connection)
executor.migrate([('core', '0058_retire_legacy_domains')])
old = MigrationExecutor(connection).loader.project_state([('core', '0058_retire_legacy_domains')]).apps
user = old.get_model('auth', 'User').objects.create(username='old-owner', password=make_password('Synthetic-Old-729!'))
domain = old.get_model('core', 'Domain').objects.create(user_id=user.pk, name='retired category')
old.get_model('core', 'Project').objects.create(user_id=user.pk, domain_id=domain.pk, name='kept goal')
old.get_model('core', 'Task').objects.create(user_id=user.pk, domain_id=domain.pk, name='kept task', notes='kept notes')
old.get_model('core', 'UserSetting').objects.create(user_id=user.pk, theme='light', dashboard_visible='blackboard')
'''
        result = subprocess.run([sys.executable, '-B', '-c', seed], cwd=APP, env=old_env, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Synthetic 0058 fixture creation failed.')
        receipt_path = old_root / 'initialization.json'
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        receipt['application_version'] = '0.9.0'
        receipt_path.write_text(json.dumps(receipt), encoding='utf-8')
        old_database = old_root / 'data/db.sqlite3'
        archive = self.output.parent / 'old-version.zip'
        export_instance(old_root, archive)
        old_before, archive_before = old_database.read_bytes(), archive.read_bytes()
        destination = self.output.parent / 'upgraded-0058-instance'
        restore_instance(archive, destination, APP, self.env, prepare_update=True)
        self.assertEqual((old_database.read_bytes(), archive.read_bytes()), (old_before, archive_before))
        update = json.loads((destination / 'update.json').read_text(encoding='utf-8'))
        self.assertEqual(update['source_version'], '0.9.0')
        self.assertEqual(update['target_version'], VERSION)
        self.assertEqual(update['migrations'], [['core', '0059_retire_domains'],
                                               ['core', '0060_user_appearance'],
                                               ['core', '0061_editor_sizes'],
                                               ['core', '0062_windows_preferences'],
                                               ['core', '0063_user_avatar']])
        with closing(sqlite3.connect(destination / 'data/db.sqlite3')) as database, database:
            self.assertEqual(database.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(database.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(database.execute("SELECT name, notes FROM core_task").fetchone(), ('kept task', 'kept notes'))
            self.assertEqual(database.execute("SELECT theme, dashboard_visible, editor_sizes FROM core_usersetting").fetchone(),
                             ('light', 'blackboard', '{}'))
            self.assertNotIn('core_domain', {row[0] for row in database.execute("SELECT name FROM sqlite_master WHERE type='table'")})
