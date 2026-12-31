"""Synthetic installer checks; no Docker daemon or real instance is used."""
from argparse import Namespace
from contextlib import redirect_stdout
import io
import os
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_wizard import prepare_installation, validate, MANAGER
from selfhost import prepare


def options(**changes):
    values = dict(mode='lan', protocol='https', host='127.0.0.1', port=18449, host_root='/tmp/bblife-fixture',
                  source='a' * 40, image='ghcr.io/bbcjesus/bblife@sha256:' + 'b' * 64,
                  installer_image='ghcr.io/bbcjesus/bblife-installer@sha256:' + 'c' * 64,
                  project='bblife-123-456', username='synthetic-owner',
                  owner_uid=1000, owner_gid=1000)
    return Namespace(**{**values, **changes})


class WizardValidationTests(unittest.TestCase):
    def test_manual_http_preparation_marks_new_instance_and_rejects_public_host(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'new-http'
            with self.assertRaises(ValueError):
                prepare(root, ['8.8.8.8'], transport='http')
            self.assertFalse(root.exists())
            prepare(root, ['192.168.1.20'], transport='http')
            self.assertTrue((root / 'config/lan-http.json').is_file())
            self.assertFalse((root / 'config/server.crt').exists())

    def test_http_rejects_public_addresses_proxy_mode_and_unknown_protocol(self):
        for changes in (dict(protocol='http', host='8.8.8.8'),
                        dict(protocol='http', mode='proxy', host='life.example.test'),
                        dict(protocol='ftp')):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate(options(**changes))

    def test_http_creates_no_certificates_and_does_not_require_openssl(self):
        with tempfile.TemporaryDirectory() as folder, patch('shutil.which', return_value=None), \
                patch('install_wizard.openssl') as cert_command, patch('os.chown'), redirect_stdout(io.StringIO()):
            root = Path(folder)
            (root / '.installing').touch()
            prepare_installation(root, options(protocol='http', host='192.168.1.20'))
            cert_command.assert_not_called()
            self.assertFalse((root / 'tls-authority').exists())
            self.assertFalse((root / 'BBLife-CA.crt').exists())
            self.assertFalse((root / 'instance/config/server.key').exists())
            self.assertTrue((root / 'instance/config/lan-http.json').is_file())
            compose = (root / 'compose.selfhost.yaml').read_text()
            self.assertIn('deploy/start_http.py', compose)
            self.assertIn('deploy/healthcheck_http.py', compose)
            self.assertIn('BBLIFE_BIND_IP=192.168.1.20', (root / 'compose.env').read_text())

    def test_invalid_inputs_are_rejected_before_creating_anything(self):
        cases = [dict(mode='unknown'), dict(host='0.0.0.0'), dict(host='239.1.2.3'),
                 dict(host='255.255.255.255'), dict(host='192.168.1.999'), dict(host='*'),
                 dict(host='localhost'), dict(host='127.0.0.1\nBAD=1'),
                 dict(mode='proxy', host='life.example.test\nBAD=1'),
                 dict(mode='proxy', host='https://example.test'),
                 dict(mode='proxy', host='bad_.example.test'),
                 dict(mode='proxy', host='-bad.example.test'),
                 dict(mode='proxy', host='127.0.0.1'), dict(port=0), dict(port=65536),
                 dict(host_root='relative'), dict(host_root='/tmp/../bad'),
                 dict(host_root='/tmp/path,extra'), dict(host_root='/tmp/$BAD'),
                 dict(host_root='/tmp/path\nBAD=1'), dict(username=''),
                 dict(username='invalid name!'), dict(username='a' * 151),
                 dict(source='wrong'), dict(image='bblife:latest\nBAD=1'),
                 dict(image='ghcr.io/bbcjesus/bblife:latest'),
                 dict(image='ghcr.io/other/bblife@sha256:' + 'b' * 64),
                 dict(installer_image='ghcr.io/bbcjesus/bblife-installer:latest'),
                 dict(source='a' * 40 + '+worktree'),
                 dict(project='other-project'), dict(owner_uid=-1)]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / '.installing').touch()
            for changes in cases:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    prepare_installation(root, options(**changes))
                self.assertEqual([p.name for p in root.iterdir()], ['.installing'])

    def test_missing_marker_unknown_contents_and_existing_database_are_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(ValueError): prepare_installation(root, options())
            (root / '.installing').touch()
            (root / 'database.sqlite3').write_bytes(b'synthetic original bytes')
            with self.assertRaises(ValueError): prepare_installation(root, options())
            self.assertEqual((root / 'database.sqlite3').read_bytes(), b'synthetic original bytes')

    @unittest.skipUnless(hasattr(os, 'symlink'), 'requires symlink support')
    def test_linked_marker_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'installation'
            root.mkdir()
            original = Path(folder) / 'original'
            original.write_text('synthetic preserve')
            (root / '.installing').symlink_to(original)
            with self.assertRaises(ValueError): prepare_installation(root, options())
            self.assertEqual(original.read_text(), 'synthetic preserve')

    def test_proxy_requires_domain_and_accepts_normal_domain(self):
        validate(options(mode='proxy', host='life.example.test'))
        validate(options(username='个人账户-1'))

    def test_missing_openssl_does_not_create_instance(self):
        with tempfile.TemporaryDirectory() as folder, patch('shutil.which', return_value=None):
            root = Path(folder)
            (root / '.installing').touch()
            with self.assertRaises(ValueError): prepare_installation(root, options())
            self.assertFalse((root / 'instance').exists())

    def test_certificate_failure_preserves_partial_install_and_cannot_be_retried_over_it(self):
        with tempfile.TemporaryDirectory() as folder, patch('shutil.which', return_value='/test/openssl'), \
                patch('install_wizard.openssl', side_effect=subprocess.CalledProcessError(1, 'openssl')):
            root = Path(folder)
            (root / '.installing').touch()
            with self.assertRaises(subprocess.CalledProcessError): prepare_installation(root, options())
            before = (root / 'instance/config/runtime.env').read_bytes()
            with self.assertRaises(ValueError): prepare_installation(root, options())
            self.assertEqual((root / 'instance/config/runtime.env').read_bytes(), before)
            self.assertFalse((root / 'instance/data/db.sqlite3').exists())

    def test_manager_has_no_build_or_migration_actions(self):
        self.assertIn('up -d --no-build --pull never app', MANAGER)
        self.assertNotIn('migrate', MANAGER)
        self.assertNotIn('initialize', MANAGER)
        self.assertNotIn('source ', MANAGER)


@unittest.skipUnless(shutil.which('openssl'), 'OpenSSL required for real certificate checks')
class WizardCertificateTests(unittest.TestCase):
    def prepare_fixture(self, root, **changes):
        (root / '.installing').touch()
        output = io.StringIO()
        with patch('os.chown') as chown, redirect_stdout(output):
            prepare_installation(root, options(**changes))
        return output.getvalue(), chown.call_args_list

    def test_lan_trust_key_permissions_and_repeat_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            output, ownership = self.prepare_fixture(root)
            context = ssl.create_default_context(cafile=str(root / 'BBLife-CA.crt'))
            self.assertTrue(context.check_hostname)
            cert = root / 'instance/config/server.crt'
            key = root / 'instance/config/server.key'
            self.assertNotIn('DJANGO_SECRET_KEY=', output)
            self.assertNotIn('PRIVATE KEY', output)
            self.assertIn('SHA256', output)
            self.assertFalse((root / 'instance/data/db.sqlite3').exists())
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            self.assertEqual((root / 'tls-authority/ca.key').stat().st_mode & 0o777, 0o600)
            self.assertTrue(any(call.args[1:] == (1000, 1000) for call in ownership))
            public_key = subprocess.check_output(['openssl', 'pkey', '-in', str(key), '-pubout'])
            cert_key = subprocess.check_output(['openssl', 'x509', '-in', str(cert), '-pubkey', '-noout'])
            self.assertEqual(public_key, cert_key)
            env = (root / 'compose.env').read_text()
            self.assertIn('BBLIFE_BIND_IP=127.0.0.1', env)
            self.assertNotIn('build:', (root / 'compose.selfhost.yaml').read_text())
            before = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            with self.assertRaises(ValueError): prepare_installation(root, options())
            after = {str(p.relative_to(root)): p.read_bytes() for p in root.rglob('*') if p.is_file()}
            self.assertEqual(before, after)

    def test_proxy_loopback_binding_and_certificate_names(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.prepare_fixture(root, mode='proxy', host='life.example.test')
            self.assertIn('BBLIFE_BIND_IP=127.0.0.1', (root / 'compose.env').read_text())
            self.assertIn('DJANGO_ALLOWED_HOSTS=127.0.0.1,life.example.test',
                          (root / 'instance/config/runtime.env').read_text())
            subprocess.run(['openssl', 'verify', '-CAfile', str(root / 'BBLife-CA.crt'),
                            '-verify_hostname', 'localhost', str(root / 'instance/config/server.crt')],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)


if __name__ == '__main__':
    unittest.main()
