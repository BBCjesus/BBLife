import tempfile
from pathlib import Path
import unittest
from config.environment import load_runtime_config

class EnvironmentConfigTests(unittest.TestCase):
    def test_process_environment_precedes_file_even_when_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text("DJANGO_SECRET_KEY=fixture-only\n", encoding="utf-8")
            self.assertEqual(load_runtime_config(root, {"DJANGO_SECRET_KEY": ""})["DJANGO_SECRET_KEY"], "")
    def test_quotes_and_no_shell_execution_or_expansion(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text('DJANGO_SECRET_KEY="$(not-a-command)"\n', encoding="utf-8")
            self.assertEqual(load_runtime_config(root, {})["DJANGO_SECRET_KEY"], "$(not-a-command)")
    def test_unknown_entry_error_does_not_echo_values(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text("UNKNOWN=fixture-value\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "^Invalid environment configuration at line 1"):
                load_runtime_config(root, {})
    def test_explicit_file_is_absolute_and_existing(self):
        with self.assertRaises(ValueError):
            load_runtime_config(".", {"BBLIFE_ENV_FILE": "relative.env"})
    def test_absolute_browser_export_root_is_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / ".env").write_text("DJANGO_BROWSER_BACKUP_ROOT=" + str(root / "exports") + "\n", encoding="utf-8")
            self.assertEqual(load_runtime_config(root, {})["DJANGO_BROWSER_BACKUP_ROOT"], str(root / "exports"))

    def test_missing_default_file_has_no_generated_secret(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertNotIn("DJANGO_SECRET_KEY", load_runtime_config(folder, {}))
