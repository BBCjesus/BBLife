"""Recovery tests use disposable accounts, never the preview/production passwords."""
import json
import os
from pathlib import Path
import subprocess
import sys
import socket
import time
import tempfile
import unittest
from unittest.mock import patch

from config.initialization import initialize_instance
from config.local_data import clean_environment
from scripts.reset_local_password import verify_owner

APP = Path(__file__).resolve().parent.parent


class PasswordRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bblife-recovery-test-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.env = clean_environment() | {'LOCALAPPDATA': str(self.home), 'PYTHONIOENCODING': 'utf-8'}
        self.root = self.home / 'BBLife'
        initialize_instance(self.root, APP, self.env)
        worker = '''import django; django.setup()
from django.contrib.auth import get_user_model
from core.models import Task
user=get_user_model().objects.create_user(username='recovery-fixture',password='old-test-only')
get_user_model().objects.create_superuser(username='protected-admin',password='old-test-only')
Task.objects.create(user=user,name='preserved synthetic task')
'''
        self.django_env = self.env | {'BBLIFE_ENV_FILE': str(self.root / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'}
        subprocess.run([sys.executable, '-B', '-c', worker], cwd=APP, env=self.django_env, check=True, capture_output=True)

    def reset(self, username='recovery-fixture', password='2', confirmation='2', port=8000):
        return subprocess.run([sys.executable, '-B', str(APP / 'scripts/reset_local_password.py'), '--port', str(port)], cwd=APP,
                              env=self.env, input=json.dumps(dict(username=username,password=password,confirmation=confirmation),ensure_ascii=False),
                              capture_output=True, text=True, encoding='utf-8', timeout=25)

    def login(self, old, new):
        worker = '''import django,sys; django.setup()
from django.test import Client
from core.models import Task
client=Client(HTTP_HOST='127.0.0.1')
assert client.login(username='recovery-fixture',password='old-test-only') == (sys.argv[1]=='yes')
client.logout()
assert client.login(username='recovery-fixture',password='2') == (sys.argv[2]=='yes')
assert Task.objects.count()==1
'''
        result = subprocess.run([sys.executable, '-B', '-c', worker, old, new], cwd=APP, env=self.django_env,capture_output=True)
        self.assertEqual(result.returncode,0,'Synthetic password/data checks failed')

    def test_owner_gate_refuses_other_owner(self):
        with patch('scripts.reset_local_password.subprocess.run',return_value=subprocess.CompletedProcess([],1)):
            with self.assertRaises(PermissionError): verify_owner(self.root/'data/db.sqlite3')
        self.login('yes','no')

    def test_mismatch_refuses_before_data_change(self):
        result=self.reset(confirmation='different')
        self.assertEqual(result.returncode,1)
        self.login('yes','no')

    def test_reset_allows_simple_password_and_preserves_data(self):
        from config.local_runtime import runtime_file
        with socket.socket() as free:
            free.bind(('127.0.0.1',0)); port=free.getsockname()[1]
        process=subprocess.Popen([sys.executable,'-B',str(APP/'scripts/start_production.py'),
                                  '--instance-root',str(self.root),'--separate-app','--port',str(port)],
                                 cwd=APP,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def close():
            if process.poll() is None: process.terminate(); process.wait(timeout=10)
            process.stdout.close(); process.stderr.close()
        self.addCleanup(close)
        deadline=time.monotonic()+15
        while not runtime_file(self.env).exists() and time.monotonic()<deadline:
            self.assertIsNone(process.poll(),'Disposable service failed to start')
            time.sleep(0.05)
        self.assertTrue(runtime_file(self.env).exists())
        result=self.reset(port=port)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(process.wait(timeout=5),0)
        self.assertNotIn('old-test-only',result.stdout+result.stderr)
        self.login('no','yes')
        # Recovery never exposes an administrator account in the ordinary-user list.
        accounts=subprocess.run([sys.executable,'-B',str(APP/'scripts/reset_local_password.py'),'--accounts'],
                                cwd=APP,env=self.env,capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(accounts.returncode,0,accounts.stderr)
        self.assertEqual(json.loads(accounts.stdout),['recovery-fixture'])

    def test_unknown_or_administrative_account_is_not_reset(self):
        for name in ('missing-fixture','protected-admin'):
            self.assertEqual(self.reset(username=name).returncode,1)
        self.login('yes','no')
