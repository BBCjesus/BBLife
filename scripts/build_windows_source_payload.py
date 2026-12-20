"""Stage a reviewable Windows app payload without a Python runtime or user data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


SOURCE = Path(__file__).resolve().parent.parent
BUILD = SOURCE / 'build'
sys.path.insert(0, str(SOURCE))
SCRIPTS = (
    'start_local.py', 'start_production.py', 'backup_windows.ps1',
    'control_local.py', 'reset_local_password.py', 'check_data_owner.ps1',
    'backup_instance.py', 'restore_instance.py', 'prepare_update.py',
    'initialize_instance.py', 'select_local_instance.py', 'local_browser.py', 'local_data.py',
)
WINDOWS_FILES = ('启动 BBLife.cmd', '停止 BBLife.cmd', '重启 BBLife.cmd', '数据管理.cmd', '忘记密码.cmd', '使用说明.txt')


def source_files():
    yield SOURCE / 'manage.py'
    yield SOURCE / 'LICENSE.txt'
    yield from sorted((SOURCE / 'config').glob('*.py'))
    yield from sorted(path for path in (SOURCE / 'core').glob('*.py')
                      if not path.name.startswith('test_') and path.name != 'tests.py')
    for folder in ('management', 'migrations', 'services', 'templatetags'):
        yield from sorted((SOURCE / 'core' / folder).rglob('*.py'))
    yield from sorted((SOURCE / 'templates').rglob('*.html'))
    yield from sorted(path for path in (SOURCE / 'static/core').iterdir()
                      if path.is_file() and path.name != 'browser-backup.js')
    yield from sorted((SOURCE / 'static/core/licenses').glob('*.txt'))
    for name in SCRIPTS:
        yield SOURCE / 'scripts' / name


def source_fingerprint():
    """Canonical text newlines bind check evidence across clean Windows checkouts."""
    paths = set(source_files()) | set((SOURCE / 'core').glob('test*.py'))
    paths.update(SOURCE / 'scripts/windows' / name for name in WINDOWS_FILES)
    paths.update(SOURCE / name for name in ('requirements-windows.lock', 'scripts/build_windows_source_payload.py',
                                          'scripts/complete_windows_runtime.py', 'scripts/run_release_checks.py',
                                          'scripts/validate_windows_release.py'))
    items = []
    for path in sorted(paths):
        data = path.read_bytes()
        if path.suffix in {'.py', '.html', '.css', '.js', '.txt', '.cmd', '.ps1', '.lock'}:
            data = data.replace(b'\r\n', b'\n')
        items.append((path.relative_to(SOURCE).as_posix(), hashlib.sha256(data).hexdigest()))
    return hashlib.sha256(json.dumps(items, ensure_ascii=True).encode('utf-8')).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, help='仓库 build 目录下尚不存在的新目录')
    parser.add_argument('--release', action='store_true', help='Require a clean committed non-development source tree')
    args = parser.parse_args(argv)
    from config.version import VERSION
    if args.release and (VERSION.endswith('-dev') or subprocess.run(['git', 'status', '--porcelain'], cwd=SOURCE, capture_output=True, text=True, check=True).stdout.strip()):
        parser.error('正式构建必须使用已提交的干净源码及正式版本标识。')
    target = Path(args.output).resolve()
    if target.parent != BUILD.resolve() or target.exists():
        parser.error('只允许输出到仓库 build 下尚不存在的直接子目录。')
    app = target / 'app'
    app.mkdir(parents=True)
    for source in source_files():
        destination = app / source.relative_to(SOURCE)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
    for name in WINDOWS_FILES:
        shutil.copy2(SOURCE / 'scripts/windows' / name, target / name)

    from config.environment import KEYS
    env = dict(os.environ)
    for key in KEYS | {'BBLIFE_ENV_FILE', 'PYTHONPATH', 'PYTHONHOME'}:
        env.pop(key, None)
    env.update(DJANGO_SECRET_KEY='synthetic-build-only-not-for-runtime',
               DJANGO_SETTINGS_MODULE='config.settings', PYTHONDONTWRITEBYTECODE='1',
               PYTHONNOUSERSITE='1')
    result = subprocess.run([sys.executable, '-B', '-c',
                             "import sys,runpy; sys.path.insert(0, '.'); sys.argv=['manage.py','collectstatic','--noinput']; runpy.run_path('manage.py',run_name='__main__')"],
                            cwd=app, env=env, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('静态资源收集失败；保留未完成载荷供检查。')

    commit = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=SOURCE,
                            capture_output=True, text=True, check=True).stdout.strip()
    dirty = bool(subprocess.run(['git', 'status', '--porcelain'], cwd=SOURCE,
                                capture_output=True, text=True, check=True).stdout.strip())
    files = []
    for path in sorted([*app.rglob('*'), *target.glob('*.cmd'), *target.glob('*.txt')]):
        if path.is_file():
            payload = path.read_bytes()
            files.append({'path': path.relative_to(target).as_posix(), 'bytes': len(payload),
                          'sha256': hashlib.sha256(payload).hexdigest()})
    manifest = {'format': 'bblife-windows-source-candidate', 'version': 1,
                'release_ready': False, 'source_commit': commit, 'source_worktree_modified': dirty,
                'runtime_included': False, 'application_version': VERSION, 'release_requested': args.release, 'files': files}
    (target / 'source-manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'源码载荷已准备：{target}；文件 {len(files)} 个；尚未包含 Python 运行时。')


if __name__ == '__main__':
    main()
