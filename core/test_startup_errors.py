"""Focused startup failure messages; no application server or business data."""
from contextlib import redirect_stderr, redirect_stdout
import io
import logging
import socket
import unittest

from config.instance import StartupError
from scripts.start_production import local_preflight_message, run_listener


class StartupMessageTests(unittest.TestCase):
    def test_migration_mismatch_explains_readonly_check_and_copy_upgrade(self):
        message = local_preflight_message(StartupError('Database migration state does not match this release.'))
        self.assertIn('升级新副本', message)
        self.assertIn('只读检查不会迁移', message)

    def test_version_and_incomplete_data_explain_next_step(self):
        version = local_preflight_message(StartupError(
            'Instance version does not match this program; use the matching release.'))
        incomplete = local_preflight_message(StartupError(
            'Instance initialization or restoration is incomplete.'))
        self.assertIn('版本', version)
        self.assertIn('完整备份', version)
        self.assertIn('保留现场', incomplete)
        self.assertIn('新目录', incomplete)

    def test_occupied_loopback_port_reports_without_starting_server(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
            occupied.bind(('127.0.0.1', 0))
            occupied.listen(1)
            port = occupied.getsockname()[1]

            def conflicting_serve(_application, *, host, port):
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                    listener.bind((host, port))

            output = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(output):
                result = run_listener(None, conflicting_serve, port, logging.getLogger('bblife-synthetic-startup'))
        self.assertEqual(result, 1)
        self.assertIn('端口', output.getvalue())
        self.assertIn(str(port), output.getvalue())
        self.assertIn('不会迁移或覆盖数据', output.getvalue())
