"""Synthetic instances only; never load the current machine's runtime config."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from config.initialization import (InitializationError, default_instance_root,
                                   initialize_instance)
from config.environment import KEYS

APP = Path(__file__).resolve().parent.parent


def isolated_environment():
    return {key: value for key, value in os.environ.items()
            if key not in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}}


class InstanceInitializationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='bblife-synthetic-init-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / '中文 data' / 'BBLife'

    def test_relative_source_and_existing_roots_are_rejected_before_worker(self):
        self.root.mkdir(parents=True)
        sentinel = self.root / 'keep.txt'
        sentinel.write_text('synthetic existing data', encoding='utf-8')
        with patch('config.initialization.subprocess.run') as worker:
            for target in (Path('relative'), APP, APP / 'user-data', self.root):
                with self.subTest(target=str(target)), self.assertRaises(InitializationError):
                    initialize_instance(target, APP, {})
            worker.assert_not_called()
        self.assertEqual(sentinel.read_text(encoding='utf-8'), 'synthetic existing data')
        self.assertEqual(list(self.root.iterdir()), [sentinel])

    def test_conflicting_environment_is_rejected_without_echo_or_writes(self):
        for key in ('BBLIFE_ENV_FILE', 'DJANGO_DATABASE_PATH', 'DJANGO_SECRET_KEY', 'DJANGO_SETTINGS_MODULE'):
            with self.subTest(key=key), self.assertRaises(InitializationError) as raised:
                initialize_instance(self.root, APP, {key: 'synthetic-private-value'})
            self.assertNotIn('synthetic-private-value', str(raised.exception))
            self.assertFalse(self.root.exists())

    def test_linked_path_is_rejected_before_creation(self):
        from config.instance import StartupError
        with patch('config.initialization.reject_links', side_effect=StartupError('linked')):
            with self.assertRaises(InitializationError):
                initialize_instance(self.root, APP, {})
        self.assertFalse(self.root.exists())

    def test_default_path_requires_absolute_localappdata(self):
        for env in ({}, {'LOCALAPPDATA': 'relative'}):
            with self.assertRaises(InitializationError):
                default_instance_root(env)
        self.assertEqual(default_instance_root({'LOCALAPPDATA': str(self.root.parent)}), self.root)

    def test_failed_migration_keeps_incomplete_instance_and_refuses_retry(self):
        failure = subprocess.CompletedProcess([], 1, stdout=b'synthetic-private-value')
        with patch('config.initialization.subprocess.run', return_value=failure):
            with self.assertRaises(InitializationError) as raised:
                initialize_instance(self.root, APP, {})
        self.assertNotIn('synthetic-private-value', str(raised.exception))
        self.assertEqual(json.loads((self.root / 'initialization.json').read_text())['status'], 'incomplete')
        before = (self.root / '.env').read_bytes()
        with self.assertRaises(InitializationError):
            initialize_instance(self.root, APP, {})
        self.assertEqual((self.root / '.env').read_bytes(), before)

    def test_new_instance_migrates_and_repeat_preserves_all_files(self):
        initialize_instance(self.root, APP, isolated_environment())
        self.assertEqual(json.loads((self.root / 'initialization.json').read_text())['status'], 'complete')
        database = self.root / 'data/db.sqlite3'
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as connection, connection:
            self.assertEqual(connection.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(connection.execute('PRAGMA foreign_key_check').fetchall(), [])
            self.assertEqual(connection.execute('SELECT COUNT(*) FROM auth_user').fetchone(), (0,))
            self.assertIn(('core', '0058_retire_legacy_domains'),
                          connection.execute('SELECT app, name FROM django_migrations').fetchall())
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with self.assertRaises(InitializationError):
            initialize_instance(self.root, APP, {})
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_cli_initializes_without_starting_server_and_refuses_repeat(self):
        command = [sys.executable, '-B', str(APP / 'scripts/initialize_instance.py'),
                   '--instance-root', str(self.root)]
        result = subprocess.run(command, env=isolated_environment(), capture_output=True)
        self.assertEqual(result.returncode, 0)
        before = (self.root / 'data/db.sqlite3').read_bytes()
        result = subprocess.run(command, env=isolated_environment(), capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual((self.root / 'data/db.sqlite3').read_bytes(), before)
