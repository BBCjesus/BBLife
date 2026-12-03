"""Synthetic launcher selection only; startup preflight is stubbed here."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

from config.local_selection import (SelectionError, activate_instance, selected_instance_root,
                                    selection_file)


class LocalSelectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='bblife-selector-synthetic-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.environ = {'LOCALAPPDATA': str(self.base)}
        self.app = self.base / 'program'
        (self.app / 'staticfiles').mkdir(parents=True)
        self.old = self.base / 'BBLife'
        self.old.mkdir()
        self.new = self.base / 'BBLife-imported'
        self.new.mkdir()

    def test_checked_new_directory_becomes_next_launch_and_can_switch_back(self):
        self.assertEqual(selected_instance_root(self.environ), (self.old, False))
        runner = Mock(return_value=subprocess.CompletedProcess([], 0))
        activate_instance(self.new, self.app, environ=self.environ, runner=runner)
        self.assertIn('--check', runner.call_args.args[0])
        self.assertEqual(selected_instance_root(self.environ), (self.new, True))
        activate_instance(self.old, self.app, environ=self.environ, runner=runner)
        self.assertEqual(selected_instance_root(self.environ), (self.old, True))
        self.assertEqual(json.loads(selection_file(self.environ).read_text())['format'], 'bblife-active-instance')

    def test_failed_check_preserves_prior_selection(self):
        good = Mock(return_value=subprocess.CompletedProcess([], 0))
        activate_instance(self.old, self.app, environ=self.environ, runner=good)
        before = selection_file(self.environ).read_bytes()
        failure = Mock(return_value=subprocess.CompletedProcess([], 1))
        with self.assertRaises(SelectionError):
            activate_instance(self.new, self.app, environ=self.environ, runner=failure)
        self.assertEqual(selection_file(self.environ).read_bytes(), before)
        self.assertEqual(selected_instance_root(self.environ), (self.old, True))

    def test_invalid_record_does_not_fall_back_to_default(self):
        selection_file(self.environ).write_text('{invalid', encoding='utf-8')
        with self.assertRaises(SelectionError):
            selected_instance_root(self.environ)
        activate_instance(self.new, self.app, environ=self.environ,
                          runner=Mock(return_value=subprocess.CompletedProcess([], 0)))
        self.assertEqual(selected_instance_root(self.environ), (self.new, True))
