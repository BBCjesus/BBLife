"""Bash failure-path checks using a fake Docker CLI, never a Docker daemon."""
import json
import os
from pathlib import Path
if os.name == 'posix':
    import pty
import select
import shutil
import subprocess
import tempfile
import time
import unittest

SOURCE = Path(__file__).resolve().parent.parent
REVISION = 'a' * 40
APP = 'ghcr.io/bbcjesus/bblife@sha256:' + 'b' * 64
HELPER = 'ghcr.io/bbcjesus/bblife-installer@sha256:' + 'c' * 64


@unittest.skipUnless(os.name == 'posix' and shutil.which('bash'), 'POSIX Bash required')
class ImageDistributionTests(unittest.TestCase):
    def run_wizard(self, changes=None, failure='pull', existing=False):
        with tempfile.TemporaryDirectory(prefix='bblife-image-unit-') as folder:
            root = Path(folder)
            checkout = root / 'checkout'
            (checkout / 'deploy').mkdir(parents=True)
            shutil.copyfile(SOURCE / 'install.sh', checkout / 'install.sh')
            values = dict(SCHEMA='1', STATUS='ready', SOURCE_COMMIT=REVISION,
                          APP_IMAGE=APP, INSTALLER_IMAGE=HELPER)
            values.update(changes or {})
            (checkout / 'deploy/images.env').write_text(''.join(f'{k}={v}\n' for k, v in values.items()))
            target = root / 'installation'
            if existing:
                target.mkdir()
                (target / 'sentinel').write_bytes(b'synthetic existing data')
            binary = root / 'bin'
            binary.mkdir()
            log = root / 'calls.jsonl'
            fake = '''#!/usr/bin/env python3
import json,os,sys
args=sys.argv[1:]
with open(os.environ['FIXTURE_LOG'],'a') as stream: stream.write(json.dumps(args)+'\\n')
if args[0]=='context': print('unix:///synthetic/docker.sock')
elif args[0]=='info' and '--format' in args: print('linux/x86_64')
elif args[0]=='pull':
    if os.environ['FIXTURE_FAILURE']=='pull' and '/bblife@' in args[-1]: raise SystemExit(1)
elif args[:2]==['image','inspect']:
    revision='d'*40 if os.environ['FIXTURE_FAILURE']=='identity' else 'a'*40
    architecture='arm64' if os.environ['FIXTURE_FAILURE']=='architecture' else 'amd64'
    print('linux/'+architecture+' '+revision+' https://github.com/BBCjesus/BBLife')
elif args[0]=='run': raise SystemExit(1)
elif args[0]=='build': raise SystemExit('Unexpected build')
'''
            (binary / 'docker').write_text(fake)
            (binary / 'docker').chmod(0o700)
            master, slave = pty.openpty()
            environment = {**os.environ, 'PATH': str(binary) + os.pathsep + os.environ['PATH'],
                           'FIXTURE_LOG': str(log), 'FIXTURE_FAILURE': failure, 'HOME': str(root)}
            # Do not inherit a user's remote daemon selection.
            environment.pop('DOCKER_HOST', None)
            environment.pop('DOCKER_CONTEXT', None)
            process = subprocess.Popen(['bash', str(checkout / 'install.sh')], stdin=slave,
                                       stdout=slave, stderr=slave, env=environment)
            os.close(slave)
            prompts = [('安装目录 [', str(target)), ('选择 [1]:', ''),
                       ('本机局域网 IPv4', '127.0.0.1'), ('访问端口 [', '18000'),
                       ('个人账户名 [bblife]:', 'synthetic-owner')]
            output, step = b'', 0
            deadline = time.monotonic() + 20
            try:
                while time.monotonic() < deadline:
                    if select.select([master], [], [], .1)[0]:
                        try:
                            part = os.read(master, 32768)
                        except OSError:
                            break
                        if not part:
                            break
                        output += part
                        if step < len(prompts) and prompts[step][0] in output.decode(errors='replace'):
                            os.write(master, prompts[step][1].encode() + b'\n')
                            step += 1
                    if process.poll() is not None:
                        break
                result = process.wait(timeout=2)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                os.close(master)
            self.assertNotEqual(result, 0)
            calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
            self.assertFalse(any(call[0] == 'build' for call in calls))
            if existing:
                self.assertEqual((target / 'sentinel').read_bytes(), b'synthetic existing data')
                self.assertFalse(any(call[0] == 'pull' for call in calls))
            elif failure == 'prepare' and not changes:
                self.assertTrue((target / '.installing').exists())
                self.assertFalse((target / '.installed').exists())
            else:
                self.assertFalse(target.exists())
            return output.decode(errors='replace'), calls

    def test_pending_manifest_refuses_installation(self):
        output, calls = self.run_wizard({'STATUS': 'pending'})
        self.assertIn('预构建镜像尚未发布', output)
        self.assertFalse(any(call[0] == 'pull' for call in calls))

    def test_invalid_references_never_pull_or_execute_manifest(self):
        for changes in ({'APP_IMAGE': 'ghcr.io/bbcjesus/bblife:latest'},
                        {'INSTALLER_IMAGE': APP}, {'SOURCE_COMMIT': REVISION + '+worktree'},
                        {'APP_IMAGE': '$(touch /tmp/bblife-unwanted)'}, {'EXTRA': 'value'},
                        {'SCHEMA': '2'}, {'STATUS': 'ready\nSTATUS=ready'}):
            with self.subTest(changes=changes):
                _, calls = self.run_wizard(changes)
                self.assertFalse(any(call[0] == 'pull' for call in calls))

    def test_second_pull_failure_creates_no_directory(self):
        output, calls = self.run_wizard()
        self.assertIn('应用镜像拉取失败', output)
        self.assertEqual([call[-1] for call in calls if call[0] == 'pull'], [HELPER, APP])

    def test_wrong_source_and_architecture_refused_before_preparation(self):
        for failure in ('identity', 'architecture'):
            with self.subTest(failure=failure):
                output, _ = self.run_wizard(failure=failure)
                self.assertIn('镜像架构或源码身份与清单不符', output)

    def test_existing_directory_is_untouched_without_pulling(self):
        self.run_wizard(existing=True)

    def test_helper_failure_preserves_directory_and_uses_no_network(self):
        output, calls = self.run_wizard(failure='prepare')
        self.assertIn('安装未完成，已保留', output)
        helper = next(call for call in calls if call[0] == 'run')
        self.assertIn(HELPER, helper)
        self.assertEqual(helper[helper.index('--pull') + 1], 'never')
        self.assertEqual(helper[helper.index('--network') + 1], 'none')
