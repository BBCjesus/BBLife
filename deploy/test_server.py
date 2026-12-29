"""Failure paths and HTTPS security contracts using synthetic fixtures only."""
import io
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from server_runtime import configure, StartupError
from restore_verify import restore
from backup import digest
from django.test import TestCase, SimpleTestCase, Client, override_settings
from config import server_settings


class ServerPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in ('config', 'data', 'browser-backups', 'app/staticfiles'):
            (self.root / name).mkdir(parents=True)
        for name in ('server.crt', 'server.key', 'ca.crt'):
            (self.root / 'config' / name).write_text('synthetic')
        self.values = {'DJANGO_SECRET_KEY': 'synthetic-' * 8, 'DJANGO_DEBUG': '0',
                       'DJANGO_ALLOWED_HOSTS': '192.168.5.13,127.0.0.1',
                       'DJANGO_DATABASE_PATH': str(self.root / 'data/db.sqlite3'),
                       'DJANGO_BROWSER_BACKUP_ROOT': str(self.root / 'browser-backups')}
        env = patch.dict(os.environ, {}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        app = patch('server_runtime.APP', self.root / 'app')
        app.start()
        self.addCleanup(app.stop)

    def configuration(self, **changes):
        values = {**self.values, **changes}
        (self.root / 'config/runtime.env').write_text('\n'.join(f'{k}={v}' for k, v in values.items()))

    def test_missing_configuration_and_database_do_not_create_database(self):
        with self.assertRaises(StartupError): configure(self.root)
        self.configuration()
        with self.assertRaises(StartupError): configure(self.root)
        self.assertFalse((self.root / 'data/db.sqlite3').exists())

    def test_wrong_paths_debug_wildcards_and_short_secret_are_rejected(self):
        for change in ({'DJANGO_DATABASE_PATH': str(self.root / 'other.sqlite3')},
                       {'DJANGO_BROWSER_BACKUP_ROOT': 'relative'}, {'DJANGO_DEBUG': '1'},
                       {'DJANGO_ALLOWED_HOSTS': '*'}, {'DJANGO_SECRET_KEY': 'short'}):
            self.configuration(**change)
            with self.subTest(change=list(change)), self.assertRaises(StartupError):
                configure(self.root, require_database=False)

    def test_config_selection_conflict_is_rejected(self):
        self.configuration()
        for change in ({'BBLIFE_ENV_FILE': '/different.env'}, {'DJANGO_SETTINGS_MODULE': 'config.settings'}):
            with patch.dict(os.environ, change), self.assertRaises(StartupError):
                configure(self.root, require_database=False)

    def test_valid_layout_preflight_does_not_change_bytes(self):
        self.configuration()
        database = self.root / 'data/db.sqlite3'
        with closing(sqlite3.connect(database)) as connection:
            connection.execute('CREATE TABLE synthetic (id INTEGER)')
        before = database.read_bytes()
        self.assertEqual(configure(self.root), database)
        self.assertEqual(database.read_bytes(), before)


SERVER_OPTIONS = {name: getattr(server_settings, name) for name in (
    'ROOT_URLCONF', 'SESSION_COOKIE_NAME', 'CSRF_COOKIE_NAME', 'SESSION_COOKIE_SECURE',
    'CSRF_COOKIE_SECURE', 'SECURE_SSL_REDIRECT', 'SECURE_PROXY_SSL_HEADER', 'CSRF_TRUSTED_ORIGINS')}


@override_settings(**SERVER_OPTIONS)
class ServerSecurityTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.create_user(username='prepared-user', password='1')

    def test_first_account_is_closed_even_for_empty_database(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.all().delete()
        for method in (self.client.get, self.client.post):
            self.assertEqual(method('/accounts/first-account/', secure=True).status_code, 403)
        self.assertFalse(get_user_model().objects.exists())

    def test_health_is_available_without_database_queries(self):
        with self.assertNumQueries(0):
            response = self.client.get('/__health__/', secure=True)
        self.assertEqual(response.json(), {'status': 'ok'})

    def test_http_redirects_to_https(self):
        response = self.client.get('/accounts/login/')
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response['Location'].startswith('https://'))

    def test_forwarded_scheme_cannot_promote_plain_http_to_https(self):
        response = self.client.get('/accounts/login/', HTTP_X_FORWARDED_PROTO='https')
        self.assertEqual(response.status_code, 301)

    @override_settings(ALLOWED_HOSTS=['life.example.com'])
    def test_proxy_preserved_host_allows_same_origin_login_and_rejects_foreign_origin(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get('/accounts/login/', secure=True, HTTP_HOST='life.example.com')
        token = page.cookies[server_settings.CSRF_COOKIE_NAME].value
        fields = {'username': 'prepared-user', 'password': '1', 'csrfmiddlewaretoken': token}
        self.assertEqual(client.post('/accounts/login/', fields, secure=True,
                                     HTTP_HOST='life.example.com',
                                     HTTP_ORIGIN='https://foreign.invalid').status_code, 403)
        self.assertEqual(client.post('/accounts/login/', fields, secure=True,
                                     HTTP_HOST='life.example.com',
                                     HTTP_ORIGIN='https://life.example.com').status_code, 302)

    def test_csrf_rejects_missing_token_and_foreign_origin(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post('/accounts/login/', {'username': 'test'}, secure=True).status_code, 403)
        page = client.get('/accounts/login/', secure=True)
        cookie = page.cookies[server_settings.CSRF_COOKIE_NAME]
        self.assertTrue(cookie['secure'])
        response = client.post('/accounts/login/', {'csrfmiddlewaretoken': cookie.value},
                               secure=True, HTTP_ORIGIN='https://foreign.invalid')
        self.assertEqual(response.status_code, 403)

    def test_authenticated_session_has_separate_secure_httponly_cookie(self):
        from django.contrib.auth import get_user_model
        get_user_model().objects.create_user(username='server-test', password='synthetic-password')
        response = self.client.post('/accounts/login/',
                                    {'username': 'server-test', 'password': 'synthetic-password'}, secure=True)
        self.assertEqual(response.status_code, 302)
        cookie = response.cookies[server_settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie['secure'])
        self.assertTrue(cookie['httponly'])
        self.assertNotEqual(server_settings.SESSION_COOKIE_NAME, 'sessionid')


@override_settings(**SERVER_OPTIONS)
class ServerReadinessTests(SimpleTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.database = Path(temporary.name) / 'synthetic.sqlite3'
        selected = override_settings(DATABASES={'default': {
            'ENGINE': 'django.db.backends.sqlite3', 'NAME': self.database}})
        selected.enable()
        self.addCleanup(selected.disable)

    def unavailable(self):
        response = self.client.get('/__ready__/', secure=True)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {'status': 'unavailable'})
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertNotIn(str(self.database), response.content.decode())

    def test_missing_file_is_not_created_and_health_stays_available(self):
        self.unavailable()
        self.assertFalse(self.database.exists())
        self.assertEqual(self.client.get('/__health__/', secure=True).status_code, 200)

    def test_missing_table_is_unavailable(self):
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute('CREATE TABLE unrelated (id INTEGER)')
        self.unavailable()

    def test_empty_required_table_is_readable_without_modifying_database(self):
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute('CREATE TABLE auth_user (id INTEGER)')
        before = self.database.read_bytes()
        response = self.client.get('/__ready__/', secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})
        self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertEqual(self.database.read_bytes(), before)

    def test_corrupt_database_is_unavailable(self):
        self.database.write_bytes(b'synthetic corrupt database')
        self.unavailable()

    def test_exclusive_lock_is_unavailable(self):
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute('CREATE TABLE auth_user (id INTEGER)')
            connection.commit()
            connection.execute('BEGIN EXCLUSIVE')
            self.unavailable()
            connection.rollback()

    def test_permission_error_is_redacted_and_post_is_rejected(self):
        with patch('config.server_urls.sqlite3.connect', side_effect=sqlite3.OperationalError('synthetic secret detail')):
            self.unavailable()
        self.assertEqual(self.client.post('/__ready__/', secure=True).status_code, 405)
        self.assertFalse(self.database.exists())


class RestoreSafetyTests(unittest.TestCase):
    def test_incomplete_or_corrupt_archive_never_creates_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / 'restore'
            with self.assertRaises(ValueError): restore(root, destination)
            (root / 'COMPLETE').write_text('synthetic')
            (root / 'backup.tar.gz').write_bytes(b'bad')
            (root / 'manifest.json').write_text(json.dumps({'archive_sha256': 'wrong'}))
            with self.assertRaises(ValueError): restore(root, destination)
            self.assertFalse(destination.exists())

    def test_path_escape_is_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / 'backup.tar.gz'
            with tarfile.open(archive, 'w:gz') as output:
                member = tarfile.TarInfo('../escape')
                member.size = 1
                output.addfile(member, io.BytesIO(b'x'))
            (root / 'COMPLETE').write_text('synthetic')
            (root / 'manifest.json').write_text(json.dumps({'archive_sha256': digest(archive), 'files': []}))
            with self.assertRaises(ValueError): restore(root, root / 'restored')
            self.assertFalse((root / 'restored').exists())
