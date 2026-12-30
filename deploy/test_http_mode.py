"""Synthetic HTTP profile checks, including unchanged HTTPS defaults."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

from django.test import Client, TestCase, override_settings
from config import server_http_settings, server_settings

sys.path.insert(0, str(Path(__file__).resolve().parent))
from server_runtime import configure, StartupError, HTTP_MARKER, HTTP_PROFILE


class HttpProfilePreflightTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for name in ('config', 'data', 'browser-backups', 'app/staticfiles'):
            (self.root / name).mkdir(parents=True)
        values = {'DJANGO_SECRET_KEY': 'synthetic-http-preflight-' + 'x' * 60,
                  'DJANGO_DEBUG': '0', 'DJANGO_ALLOWED_HOSTS': '127.0.0.1,192.168.1.20',
                  'DJANGO_DATABASE_PATH': str(self.root / 'data/db.sqlite3'),
                  'DJANGO_BROWSER_BACKUP_ROOT': str(self.root / 'browser-backups')}
        (self.root / 'config/runtime.env').write_text(''.join(f'{key}={value}\n' for key, value in values.items()))
        self.environment = patch.dict(os.environ, {}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        app = patch('server_runtime.APP', self.root / 'app')
        app.start()
        self.addCleanup(app.stop)

    def marker(self, content=HTTP_PROFILE):
        (self.root / 'config' / HTTP_MARKER).write_text(json.dumps(content))

    def test_http_requires_explicit_instance_marker(self):
        with self.assertRaises(StartupError):
            configure(self.root, require_database=False, transport='http')
        self.assertFalse((self.root / 'data/db.sqlite3').exists())
        self.assertFalse((self.root / 'config' / HTTP_MARKER).exists())

    def test_http_accepts_marker_without_certificates_and_does_not_create_database(self):
        self.marker()
        result = configure(self.root, require_database=False, transport='http')
        self.assertEqual(result, self.root / 'data/db.sqlite3')
        self.assertEqual(os.environ['DJANGO_SETTINGS_MODULE'], 'config.server_http_settings')
        self.assertFalse(result.exists())
        self.assertFalse((self.root / 'config/server.crt').exists())

    def test_https_and_http_profiles_cannot_be_implicitly_mixed(self):
        self.marker()
        for name in ('server.crt', 'server.key', 'ca.crt'):
            (self.root / 'config' / name).write_text('synthetic TLS fixture')
        with self.assertRaises(StartupError):
            configure(self.root, require_database=False)
        self.assertNotIn('DJANGO_SETTINGS_MODULE', os.environ)

    def test_unknown_marker_protocol_and_ambient_http_settings_are_rejected(self):
        for content in ({}, {'version': 2, 'transport': 'http', 'scope': 'lan'}, {'transport': 'https'}):
            self.marker(content)
            with self.assertRaises(StartupError):
                configure(self.root, require_database=False, transport='http')
        with self.assertRaises(StartupError):
            configure(self.root, require_database=False, transport='ftp')
        self.marker()
        with patch.dict(os.environ, {'DJANGO_SETTINGS_MODULE': 'config.server_http_settings'}):
            with self.assertRaises(StartupError):
                configure(self.root, require_database=False)

    def test_existing_database_bytes_unchanged_by_http_configuration(self):
        self.marker()
        database = self.root / 'data/db.sqlite3'
        with closing(sqlite3.connect(database)) as connection:
            connection.execute('CREATE TABLE synthetic (id INTEGER)')
        before = database.read_bytes()
        self.assertEqual(configure(self.root, transport='http'), database)
        self.assertEqual(database.read_bytes(), before)

    def test_original_https_security_defaults_are_unchanged(self):
        self.assertTrue(server_settings.SESSION_COOKIE_SECURE)
        self.assertTrue(server_settings.CSRF_COOKIE_SECURE)
        self.assertTrue(server_settings.SECURE_SSL_REDIRECT)
        self.assertTrue(server_settings.SESSION_COOKIE_NAME.startswith('__Host-'))
        self.assertIsNone(server_settings.SECURE_PROXY_SSL_HEADER)

    def test_http_marker_does_not_allow_public_allowed_hosts(self):
        self.marker()
        config = self.root / 'config/runtime.env'
        config.write_text(config.read_text().replace('127.0.0.1,192.168.1.20', '8.8.8.8'))
        with self.assertRaises(StartupError):
            configure(self.root, require_database=False, transport='http')
        self.assertFalse((self.root / 'data/db.sqlite3').exists())


HTTP_OPTIONS = {name: getattr(server_http_settings, name) for name in (
    'ROOT_URLCONF', 'SESSION_COOKIE_NAME', 'CSRF_COOKIE_NAME', 'SESSION_COOKIE_SECURE',
    'CSRF_COOKIE_SECURE', 'SESSION_COOKIE_HTTPONLY', 'SESSION_COOKIE_SAMESITE',
    'SECURE_SSL_REDIRECT', 'SECURE_PROXY_SSL_HEADER', 'CSRF_TRUSTED_ORIGINS')}


@override_settings(ALLOWED_HOSTS=['testserver'], **HTTP_OPTIONS)
class HttpSecurityTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from core.models import UserSetting
        user = get_user_model().objects.create_user(username='synthetic-http-user', password='1')
        UserSetting.objects.create(user=user)
        self.client = Client(enforce_csrf_checks=True)

    def login(self):
        self.assertEqual(self.client.get('/accounts/login/').status_code, 200)
        token = self.client.cookies[server_http_settings.CSRF_COOKIE_NAME].value
        response = self.client.post('/accounts/login/', {'username': 'synthetic-http-user', 'password': '1',
                                   'csrfmiddlewaretoken': token}, HTTP_ORIGIN='http://testserver')
        self.assertEqual(response.status_code, 302)
        return self.client.cookies[server_http_settings.CSRF_COOKIE_NAME].value

    def test_http_login_cookie_save_and_refresh(self):
        token = self.login()
        session = self.client.cookies[server_http_settings.SESSION_COOKIE_NAME]
        self.assertFalse(session['secure'])
        self.assertTrue(session['httponly'])
        self.assertEqual(session['samesite'], 'Lax')
        self.assertFalse(session.key.startswith('__Host-'))
        self.assertFalse(self.client.cookies[server_http_settings.CSRF_COOKIE_NAME]['secure'])
        response = self.client.post('/blackboard/', {'content': 'Synthetic HTTP saved note',
                                    'csrfmiddlewaretoken': token}, HTTP_ORIGIN='http://testserver',
                                    HTTP_X_REQUESTED_WITH='XMLHttpRequest')
        self.assertEqual(response.status_code, 200)
        self.assertContains(self.client.get('/'), 'Synthetic HTTP saved note')

    def test_http_still_rejects_missing_csrf_foreign_origin_and_wrong_host(self):
        token = self.login()
        self.assertEqual(self.client.post('/blackboard/', {'content': 'must not save'}).status_code, 403)
        self.assertEqual(self.client.post('/blackboard/', {'content': 'must not save',
                         'csrfmiddlewaretoken': token}, HTTP_ORIGIN='http://outside.invalid').status_code, 403)
        self.assertEqual(self.client.get('/', HTTP_HOST='outside.invalid').status_code, 400)
        self.assertEqual(self.client.get('/accounts/first-account/').status_code, 403)
        self.assertEqual(self.client.get('/', HTTP_X_FORWARDED_PROTO='https').status_code, 200)


if __name__ == '__main__':
    unittest.main()
