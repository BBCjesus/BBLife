"""Launcher routing checks with synthetic directories; no listener or migration."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import start_local


class LocalStartTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='bblife-start-synthetic-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.app = self.base / 'program'
        (self.app / 'staticfiles').mkdir(parents=True)
        self.data = self.base / 'user-data'
        upgrade = patch.object(start_local, 'ensure_current', side_effect=lambda root, *args, **kwargs: root)
        self.upgrade = upgrade.start()
        self.addCleanup(upgrade.stop)
        existing = patch.object(start_local, 'open_existing', return_value=False)
        existing.start()
        self.addCleanup(existing.stop)

    def test_running_selected_instance_only_opens_browser(self):
        self.data.mkdir()
        with patch.object(start_local, 'open_existing', return_value=True) as existing, \
                patch.object(start_local, 'start_prepared_app') as start:
            self.assertEqual(start_local.main(['--instance-root', str(self.data)]), 0)
        existing.assert_called_once_with(self.data, start_local.APP, 8000)
        start.assert_not_called()
        self.upgrade.assert_not_called()

    def test_check_does_not_open_running_instance(self):
        self.data.mkdir()
        with patch.object(start_local, 'open_existing') as existing, \
                patch.object(start_local, 'start_prepared_app', return_value=0):
            self.assertEqual(start_local.main(['--instance-root', str(self.data), '--check']), 0)
        existing.assert_not_called()

    def test_first_start_initializes_before_selecting_new_data(self):
        with patch.object(start_local, 'APP', self.app), \
                patch.object(start_local, 'initialize_instance') as initialize, \
                patch.object(start_local, 'start_prepared_app', return_value=0) as start:
            self.assertEqual(start_local.main(['--instance-root', str(self.data)]), 0)
        initialize.assert_called_once_with(self.data, self.app)
        start.assert_called_once_with(['--instance-root', str(self.data), '--separate-app', '--port', '8000', '--open-browser'])

    def test_existing_imported_data_and_check_never_initialize(self):
        self.data.mkdir()
        with patch.object(start_local, 'APP', self.app), \
                patch.object(start_local, 'initialize_instance') as initialize, \
                patch.object(start_local, 'start_prepared_app', return_value=0) as start:
            self.assertEqual(start_local.main(['--instance-root', str(self.data), '--check']), 0)
            self.assertEqual(start_local.main(['--instance-root', str(self.data), '--port', '18082']), 0)
        initialize.assert_not_called()
        self.assertEqual(start.call_args_list[0].args[0][-1], '--check')
        self.assertEqual(start.call_args_list[1].args[0],
                         ['--instance-root', str(self.data), '--separate-app', '--port', '18082', '--open-browser'])

    def test_unprepared_program_does_not_create_data(self):
        with patch.object(start_local, 'APP', self.base / 'unprepared'), \
                patch.object(start_local, 'initialize_instance') as initialize, \
                patch.object(start_local, 'start_prepared_app') as start:
            self.assertEqual(start_local.main(['--instance-root', str(self.data)]), 1)
        self.assertFalse(self.data.exists())
        initialize.assert_not_called()
        start.assert_not_called()

    def test_missing_selected_directory_never_creates_empty_data(self):
        with patch.object(start_local, 'selected_instance_root', return_value=(self.data, True)), \
                patch.object(start_local, 'initialize_instance') as initialize, \
                patch.object(start_local, 'start_prepared_app') as start:
            self.assertEqual(start_local.main([]), 1)
        self.assertFalse(self.data.exists())
        initialize.assert_not_called()
        start.assert_not_called()

    def test_default_launch_uses_selected_imported_directory(self):
        self.data.mkdir()
        with patch.object(start_local, 'selected_instance_root', return_value=(self.data, True)), \
                patch.object(start_local, 'initialize_instance') as initialize, \
                patch.object(start_local, 'start_prepared_app', return_value=0) as start:
            self.assertEqual(start_local.main([]), 0)
        initialize.assert_not_called()
        start.assert_called_once_with(['--instance-root', str(self.data), '--separate-app', '--port', '8000', '--open-browser'])
