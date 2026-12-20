"""Browser readiness checks without opening a real browser."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import redirect_stdout
from io import StringIO
import threading
import unittest
from unittest.mock import Mock, patch

from scripts.local_browser import open_when_ready, serve_and_open


class LocalBrowserTests(unittest.TestCase):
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
