"""Verify a portable payload and exercise it over disposable data before archiving."""
from contextlib import closing
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.request import ProxyHandler, build_opener
import zipfile

SOURCE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SOURCE))
sys.dont_write_bytecode = True
from config.environment import KEYS
from config.version import VERSION
from core.release_info import WEBSITE_URL
from scripts.build_windows_source_payload import source_files, source_fingerprint, WINDOWS_FILES


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--test-report', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--archive', action='store_true')
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    if candidate.parent != (SOURCE / 'build').resolve(): parser.error('Candidate must be under build')
    runtime_manifest = candidate / 'runtime-manifest.json'
    manifest = json.loads(runtime_manifest.read_text(encoding='utf-8'))
    checked = json.loads(args.test_report.read_text(encoding='utf-8'))
    assert checked['failures'] == 0 and checked['python'] == '3.14.11' and checked['django'] == '5.2.20'
    assert checked['source_fingerprint'] == source_fingerprint(), 'Source changed after tests'
    expected = {item['path']: item for item in manifest['files']}
    actual = {p.relative_to(candidate).as_posix(): p for p in candidate.rglob('*') if p.is_file()}
    assert set(actual) == set(expected) | {'source-manifest.json', 'runtime-manifest.json'}
    for name, item in expected.items():
        assert actual[name].stat().st_size == item['bytes'] and digest(actual[name]) == item['sha256'], name
        assert not (Path(name).name.startswith('.env') or Path(name).suffix.lower() in {'.db', '.sqlite', '.sqlite3', '.pem', '.key', '.pyc'}), name
    for source in source_files():
        assert source.read_bytes() == (candidate / 'app' / source.relative_to(SOURCE)).read_bytes(), str(source)
    for name in WINDOWS_FILES:
        assert (SOURCE / 'scripts/windows' / name).read_bytes() == (candidate / name).read_bytes()
    for source in (candidate / 'app/static/core').rglob('*'):
        if source.is_file():
            assert source.read_bytes() == (candidate / 'app/staticfiles/core' / source.relative_to(candidate / 'app/static/core')).read_bytes()
    assert (candidate / 'app/static/core/licenses/python.txt').read_bytes() == (candidate / 'runtime/LICENSE.txt').read_bytes()
    assert manifest['python_version'] == '3.14.11' and manifest['application_version'] == VERSION

    env = dict(os.environ)
    for key in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE', 'PYTHONPATH', 'PYTHONHOME'}: env.pop(key, None)
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8')
    python = candidate / 'runtime/python.exe'
    app = candidate / 'app'
    logs = args.report.resolve().parent
    logs.mkdir(parents=True, exist_ok=True)
    def run(label, arguments, extra=None, payload=None):
        result = subprocess.run([str(python), '-B', *arguments], cwd=app, env=env | (extra or {}),
                                input=payload, capture_output=True, text=True, encoding='utf-8', timeout=60)
        (logs / (label + '.log')).write_text(result.stdout + result.stderr, encoding='utf-8')
        if result.returncode: raise RuntimeError(label + ' failed; inspect isolated log')
        print(label + ': OK', flush=True)
    children = []
    with tempfile.TemporaryDirectory(prefix='bblife-release-verify-') as folder:
        home = Path(folder)
        root = home / 'BBLife'
        env['LOCALAPPDATA'] = str(home)
        run('initialize', [str(app / 'scripts/initialize_instance.py'), '--instance-root', str(root)])
        run('preflight', [str(app / 'scripts/start_local.py'), '--instance-root', str(root), '--check'])
        def django_env(instance): return {'BBLIFE_ENV_FILE': str(instance / '.env'), 'DJANGO_SETTINGS_MODULE': 'config.settings'}
        seed = "import django;django.setup();from django.contrib.auth import get_user_model;from core.models import Task;u=get_user_model().objects.create_user(username='release-fixture',password='1');Task.objects.create(user=u,name='A')"
        run('seed', ['-c', seed], django_env(root))
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0)); port = free.getsockname()[1]
        registry = home / 'BBLife-managed/listener.json'
        client = build_opener(ProxyHandler({}))
        def start(instance):
            process = subprocess.Popen([str(python), '-B', str(app / 'scripts/start_production.py'),
                                        '--instance-root', str(instance), '--separate-app', '--port', str(port)],
                                       cwd=app, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            children.append(process)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if process.poll() is not None: raise RuntimeError('Packaged listener exited')
                try:
                    with client.open(f'http://127.0.0.1:{port}/accounts/login/', timeout=0.5) as response:
                        if response.status == 200 and registry.exists(): break
                except OSError: pass
                time.sleep(0.05)
            else: raise RuntimeError('Packaged readiness timeout')
            assert Path(json.loads(registry.read_text())['instance_root']) == instance
            return process
        def data(label, arguments, process):
            run(label, [str(app / 'scripts/local_data.py'), '--progress', '--port', str(port), *arguments])
            assert process.wait(timeout=5) == 0
            assert not registry.exists()
        try:
            process = start(root)
            for name in ('python', 'django', 'pillow', 'asgiref', 'sqlparse', 'typing_extensions', 'tzdata', 'waitress', 'whitenoise'):
                with client.open(f'http://127.0.0.1:{port}/static/core/licenses/{name}.txt', timeout=2) as response:
                    assert response.status == 200 and response.read()
            archive = home / 'A.zip'
            data('export-live', ['--export', str(archive)], process)
            add = "import django;django.setup();from django.contrib.auth import get_user_model;from core.models import Task;Task.objects.create(user=get_user_model().objects.get(),name='B')"
            run('add-B', ['-c', add], django_env(root))
            process = start(root)
            data('import-live', ['--import-data', str(archive)], process)
            selected = Path(json.loads((home / 'BBLife-active.json').read_text())['instance_root'])
            with closing(sqlite3.connect(selected / 'data/db.sqlite3')) as db, db: assert db.execute('SELECT name FROM core_task').fetchall() == [('A',)]
            process = start(selected)
            data('undo-live', ['--undo'], process)
            assert Path(json.loads((home / 'BBLife-active.json').read_text())['instance_root']) == root
            with closing(sqlite3.connect(root / 'data/db.sqlite3')) as db, db: assert db.execute('SELECT name FROM core_task ORDER BY name').fetchall() == [('A',), ('B',)]
            process = start(root)
            payload = json.dumps({'username': 'release-fixture', 'password': '新2', 'confirmation': '新2'}, ensure_ascii=False)
            run('reset-live', [str(app / 'scripts/reset_local_password.py'), '--port', str(port)], payload=payload)
            assert process.wait(timeout=5) == 0
            verify = "import django;django.setup();from django.test import Client;from core.models import Task;c=Client(HTTP_HOST='127.0.0.1');assert not c.login(username='release-fixture',password='1');assert c.login(username='release-fixture',password='新2');assert Task.objects.count()==2;assert c.get('/settings/').status_code==200"
            run('login-and-data', ['-c', verify], django_env(root))
        finally:
            for process in children:
                if process.poll() is None: process.terminate(); process.wait(timeout=5)
                process.stdout.close(); process.stderr.close()
    for mode in ([], ['-PasswordReset']):
        result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                                 str(app / 'scripts/backup_windows.ps1'), '-SmokeCheck', *mode], capture_output=True)
        assert result.returncode == 0
    source_manifest = candidate / 'source-manifest.json'
    source = json.loads(source_manifest.read_text(encoding='utf-8'))
    release = source.get('release_requested', False)
    if release:
        assert not VERSION.endswith('-dev') and not source['source_worktree_modified']
        head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=SOURCE, capture_output=True, text=True, check=True).stdout.strip()
        assert head == source['source_commit']
        assert not subprocess.run(['git', 'status', '--porcelain'], cwd=SOURCE, capture_output=True, text=True, check=True).stdout.strip()
        source['release_ready'] = manifest['release_ready'] = True
        source_manifest.write_text(json.dumps(source, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        runtime_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'application_version': VERSION, 'source_commit': source['source_commit'], 'release_ready': release,
              'python': manifest['python_version'], 'payload_files': len(expected), 'tests': checked['tests'],
              'source_fingerprint': checked['source_fingerprint'], 'hashes_and_source_match': True,
              'actual_http_export_import_undo_password_checks': True, 'offline_license_links': 9,
              'production_accessed': False, 'website_pending': False, 'website_url': WEBSITE_URL}
    if args.archive:
        output = candidate.parent / (candidate.name + '.zip')
        with zipfile.ZipFile(output, 'x', compression=zipfile.ZIP_DEFLATED) as zipped:
            for name, path in sorted(actual.items()): zipped.write(path, candidate.name + '/' + name)
        with zipfile.ZipFile(output) as zipped:
            assert zipped.testzip() is None and len(zipped.namelist()) == len(actual)
            for name, path in actual.items(): assert hashlib.sha256(zipped.read(candidate.name + '/' + name)).hexdigest() == digest(path)
        checksum = digest(output)
        output.with_suffix('.zip.sha256').write_text(checksum + '  ' + output.name + '\n', encoding='ascii')
        report.update(archive=str(output), archive_sha256=checksum, archive_bytes=output.stat().st_size)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False), flush=True)


if __name__ == '__main__': main()
