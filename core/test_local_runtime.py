"""Real disposable listener/data-operation regression; no user instance access."""
from contextlib import closing
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import threading
import unittest
from urllib.request import ProxyHandler, build_opener

from config.initialization import initialize_instance
from config.local_data import clean_environment
from config.local_runtime import RuntimeStopError, managed_listener, runtime_file, stop_local_listener
from config.local_selection import selected_instance_root
from core.instance_backup import export_instance

APP = Path(__file__).resolve().parent.parent


class LocalRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bblife-runtime-test-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.env = clean_environment() | {'LOCALAPPDATA': str(self.home), 'PYTHONIOENCODING': 'utf-8'}
        self.root = self.home / 'BBLife'

    def test_unregistered_listener_is_not_stopped(self):
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0)); server.listen()
            port = server.getsockname()[1]
            with self.assertRaises(RuntimeStopError): stop_local_listener(self.env, port=port)
            output = self.home / 'blocked.zip'
            result = subprocess.run([sys.executable, '-B', str(APP / 'scripts/local_data.py'),
                                     '--port', str(port), '--export', str(output)], cwd=APP, env=self.env,
                                    capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(output.exists())
            with socket.create_connection(('127.0.0.1', port), timeout=1): pass

    def test_shutdown_waits_for_inflight_request(self):
        from waitress import create_server
        entered, release, written, stopped = (threading.Event() for _ in range(4))
        def app(environ, start_response):
            entered.set()
            release.wait(5)
            written.set()
            start_response('200 OK', [('Content-Length', '2')])
            return [b'ok']
        server = create_server(app, host='127.0.0.1', port=0)
        def serve():
            try:
                with managed_listener(server, self.root, APP, self.env): server.run()
            finally:
                server.close(); server.task_dispatcher.shutdown()
        thread = threading.Thread(target=serve, daemon=True); thread.start()
        deadline = time.monotonic() + 3
        while not runtime_file(self.env).exists() and time.monotonic() < deadline: time.sleep(0.02)
        def request():
            try:
                with build_opener(ProxyHandler({})).open(f'http://127.0.0.1:{server.effective_port}/', timeout=5) as response:
                    response.read()
            except OSError: pass
        client = threading.Thread(target=request, daemon=True); client.start()
        self.assertTrue(entered.wait(3))
        failures = []
        def stop():
            try: stop_local_listener(self.env, port=int(server.effective_port), timeout=5)
            except Exception as error: failures.append(type(error).__name__)
            finally: stopped.set()
        stop_thread = threading.Thread(target=stop, daemon=True); stop_thread.start()
        try:
            self.assertFalse(stopped.wait(0.3))
        finally:
            release.set()
        self.assertTrue(stopped.wait(5))
        thread.join(3); client.join(3); stop_thread.join(3)
        self.assertFalse(failures)
        self.assertTrue(written.is_set())
        self.assertFalse(thread.is_alive())

    def test_import_export_undo_stop_real_listener_and_reopen_selected_data(self):
        initialize_instance(self.root, APP, self.env)
        seed = '''import django,sys; django.setup()
from django.contrib.auth import get_user_model
from core.models import Task
user,_=get_user_model().objects.get_or_create(username='synthetic-runtime')
Task.objects.create(user=user,name=sys.argv[1])
'''
        def add(name):
            subprocess.run([sys.executable, '-B', '-c', seed, name], cwd=APP,
                           env=self.env | {'BBLIFE_ENV_FILE': str(self.root / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'},
                           check=True, capture_output=True)
        add('A')
        archive = self.home / 'A.zip'
        export_instance(self.root, archive)
        add('B')
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0)); port = free.getsockname()[1]
        def start(root):
            process = subprocess.Popen([sys.executable, '-B', str(APP / 'scripts/start_production.py'),
                                        '--instance-root', str(root), '--separate-app', '--port', str(port)],
                                       cwd=APP, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            def close():
                if process.poll() is None:
                    process.terminate(); process.wait(timeout=10)
                process.stdout.close(); process.stderr.close()
            self.addCleanup(close)
            client = build_opener(ProxyHandler({}))
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if process.poll() is not None: self.fail('Disposable listener exited at startup')
                try:
                    with client.open(f'http://127.0.0.1:{port}/accounts/login/', timeout=0.5) as response:
                        if response.status == 200: break
                except OSError: time.sleep(0.1)
            else: self.fail('Disposable listener did not become ready')
            info = json.loads(runtime_file(self.env).read_text())
            self.assertEqual(Path(info['instance_root']), root)
            return process
        def operation(args, process):
            result = subprocess.run([sys.executable, '-B', str(APP / 'scripts/local_data.py'),
                                     '--progress', '--port', str(port), *args], cwd=APP, env=self.env,
                                    capture_output=True, text=True, encoding='utf-8', timeout=25)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('正在关闭 BBLife', result.stdout)
            self.assertEqual(process.wait(timeout=5), 0)
            self.assertFalse(runtime_file(self.env).exists())
        original = start(self.root)
        operation(['--import-data', str(archive)], original)
        imported = selected_instance_root(self.env)[0]
        with closing(sqlite3.connect(imported / 'data/db.sqlite3')) as db, db:
            self.assertEqual(db.execute('SELECT name FROM core_task ORDER BY name').fetchall(), [('A',)])
        running_import = start(imported)
        operation(['--export', str(self.home / 'exported.zip')], running_import)
        running_import = start(imported)
        operation(['--undo'], running_import)
        self.assertEqual(selected_instance_root(self.env)[0], self.root)
        with closing(sqlite3.connect(self.root / 'data/db.sqlite3')) as db, db:
            self.assertEqual(db.execute('SELECT name FROM core_task ORDER BY name').fetchall(), [('A',), ('B',)])
        reopened = start(self.root)
        stop_local_listener(self.env, port=port)
        self.assertEqual(reopened.wait(timeout=5), 0)
