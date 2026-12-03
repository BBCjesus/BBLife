"""Real forward migrations only in temporary next-release source and virtual data."""
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import unittest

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
        version.write_text(version.read_text(encoding='utf-8').replace("VERSION = '1.0.0-dev'", "VERSION = '1.0.1-dev'"), encoding='utf-8')
        self.migration = self.next_app / 'core/migrations/0062_synthetic_release.py'
        self.migration.write_text('''from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies = [('core', '0061_editor_sizes')]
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
        self.assertEqual(receipt['source_version'], '1.0.0-dev')
        self.assertEqual(receipt['target_version'], '1.0.1-dev')
        self.assertEqual(receipt['migrations'], [['core', '0062_synthetic_release']])
        self.assertEqual(json.loads((self.restored / 'initialization.json').read_text())['application_version'], '1.0.1-dev')
        with sqlite3.connect(self.restored / 'data/db.sqlite3') as connection:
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
from core.models import BlackboardNote
for username, password, own, foreign in [('synthetic-a','Synthetic-Harbor-729!','A task','B task'), ('synthetic-b','Synthetic-Second-283!','B task','A task')]:
    client = Client()
    response = client.post('/accounts/login/', {'username': username, 'password': password})
    assert response.status_code == 302 and response.url == '/'
    page = client.get('/tasks/').content.decode()
    assert own in page and foreign not in page
assert BlackboardNote.objects.get().content == 'saved board'
'''
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=self.next_app, env=env, capture_output=True)
        self.assertEqual(result.returncode, 0, 'Synthetic upgraded-account login/isolation failed.')

    def test_failed_migration_keeps_old_instance_and_archive_untouched(self):
        self.migration.write_text('''from django.db import migrations
def fail(apps, schema_editor):
    apps.get_model('core', 'Task').objects.update(name='temporary write before failure')
    raise RuntimeError('synthetic migration failure')
class Migration(migrations.Migration):
    dependencies = [('core', '0061_editor_sizes')]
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
        with sqlite3.connect(self.database) as connection:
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
        self.assertIn(b'1.0.0-dev', result.stdout)
        cli_target = self.output.parent / 'cli-new-instance'
        command = [sys.executable, '-B', str(APP / 'scripts/prepare_update.py'),
                   '--source', str(self.output), '--instance-root', str(cli_target)]
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 0)
        before = (cli_target / 'data/db.sqlite3').read_bytes()
        self.assertEqual(subprocess.run(command, env=self.env, capture_output=True).returncode, 1)
        self.assertEqual((cli_target / 'data/db.sqlite3').read_bytes(), before)
