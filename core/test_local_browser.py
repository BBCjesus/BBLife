"""Browser readiness checks without opening a real browser."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import redirect_stdout
from io import StringIO
import threading
import unittest
import json
import os
from pathlib import Path
import tempfile
import time
from unittest.mock import Mock, patch

from scripts.local_browser import open_when_ready, serve_and_open, open_existing


class LocalBrowserTests(unittest.TestCase):
    def test_registered_live_listener_reopens_without_starting_another_server(self):
        from config.local_runtime import runtime_file, read_runtime, stop_local_listener
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'LOCALAPPDATA': folder}):
            root, app = Path(folder) / 'data', Path(folder) / 'app'
            root.mkdir(); app.mkdir()
            errors = []
            def application(environ, start_response):
                start_response('200 OK', [('Content-Type', 'text/plain')])
                return [b'synthetic']
            def run():
                try:
                    serve_and_open(application, 0, instance_root=root, app_root=app, open_browser=False)
                except Exception as error:
                    errors.append(type(error).__name__)
            worker = threading.Thread(target=run, daemon=True)
            worker.start()
            path = runtime_file()
            deadline = time.monotonic() + 5
            while not path.exists() and time.monotonic() < deadline: time.sleep(.02)
            try:
                info = read_runtime(path)
                browser = Mock(return_value=True)
                self.assertFalse(open_existing(root / 'other', app, info['port'], opener=browser))
                self.assertFalse(open_existing(root, app / 'other', info['port'], opener=browser))
                self.assertFalse(open_existing(root, app, info['port'] + 1, opener=browser))
                browser.assert_not_called()
                self.assertTrue(open_existing(root, app, info['port'], opener=browser))
                browser.assert_called_once_with(f"http://127.0.0.1:{info['port']}/")
                self.assertEqual(read_runtime(path), info)
                failed_browser = Mock(return_value=False)
                with redirect_stdout(StringIO()) as output:
                    self.assertTrue(open_existing(root, app, info['port'], opener=failed_browser))
                self.assertIn('http://127.0.0.1:', output.getvalue())
            finally:
                stop_local_listener(timeout=5, port=read_runtime(path)['port'])
                worker.join(5)
            self.assertFalse(worker.is_alive())
            self.assertFalse(errors)

    def test_stale_registration_never_opens_an_unrelated_http_server(self):
        from config.local_runtime import runtime_file
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200); self.end_headers()
            def log_message(self, *args): pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        try:
            with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'LOCALAPPDATA': folder}):
                root, app = Path(folder) / 'data', Path(folder) / 'app'
                path = runtime_file(); path.parent.mkdir(parents=True)
                path.write_text(json.dumps({'format':'bblife-local-listener','generation':'a'*32,
                    'port':server.server_port,'instance_root':str(root),'app_root':str(app)}))
                browser = Mock()
                self.assertFalse(open_existing(root, app, server.server_port, opener=browser))
                browser.assert_not_called()
        finally:
            server.shutdown(); server.server_close(); worker.join()

    def test_one_tab_after_successful_http_response(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'local synthetic server')

            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = Mock(return_value=True)
            url = f'http://127.0.0.1:{server.server_port}/'
            open_when_ready(url, threading.Event(), opener=browser, timeout=2)
            browser.assert_called_once_with(url)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_stopped_service_never_opens_browser(self):
        stopped = threading.Event()
        stopped.set()
        browser = Mock()
        open_when_ready('http://127.0.0.1:1/', stopped, opener=browser)
        browser.assert_not_called()

    def test_failed_bind_never_starts_browser_worker(self):
        with patch('waitress.create_server', side_effect=OSError('port occupied')), patch('scripts.local_browser.open_when_ready') as open_tab:
            with self.assertRaises(OSError):
                serve_and_open(lambda e, s: [], 8000)
            open_tab.assert_not_called()

    def test_readiness_timeout_keeps_address_and_does_not_open_tab(self):
        browser = Mock()
        output = StringIO()
        with redirect_stdout(output):
            open_when_ready('http://127.0.0.1:1/', threading.Event(), opener=browser, timeout=0)
        browser.assert_not_called()
        self.assertIn('http://127.0.0.1:1/', output.getvalue())
