"""Add a verified embedded Python runtime and locked wheels to a source candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile


SOURCE = Path(__file__).resolve().parent.parent
BUILD = SOURCE / 'build'
PYTHON_VERSION = '3.14.11'
PYTHON_ZIP = BUILD / 'windows-release-input-31411/python-3.14.11-embed-amd64.zip'
PYTHON_SHA256 = '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
WHEELS = BUILD / 'windows-release-input-31411/wheels'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assemble_runtime(runtime):
    if not PYTHON_ZIP.is_file() or digest(PYTHON_ZIP) != PYTHON_SHA256:
        raise ValueError('Python 官方嵌入包缺失或 SHA256 不匹配。')

    runtime.mkdir()
    with zipfile.ZipFile(PYTHON_ZIP) as archive:
        if archive.testzip() is not None:
            raise ValueError('Python 嵌入包损坏。')
        archive.extractall(runtime)
    site_packages = runtime / 'Lib/site-packages'
    subprocess.run([sys.executable, '-B', '-m', 'pip', 'install', '--no-index', '--no-compile',
                    '--find-links', str(WHEELS), '--require-hashes', '--target', str(site_packages),
                    '--python-version', '3.14', '--platform', 'win_amd64', '--implementation', 'cp',
                    '--abi', 'cp314', '--only-binary=:all:',
                    '-r', str(SOURCE / 'requirements-windows.lock')], check=True)
    (runtime / 'python314._pth').write_text(
        'python314.zip\n.\nLib\\site-packages\n..\\app\n', encoding='ascii')
    subprocess.run([str(runtime / 'python.exe'), '-B', '-c',
                    'import sqlite3,django,waitress,whitenoise,PIL; print("runtime imports: OK")'],
                   cwd=runtime.parent, check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True, help='已生成的 build 直接子目录')
    args = parser.parse_args(argv)
    candidate = Path(args.candidate).resolve()
    if candidate.parent != BUILD.resolve() or not (candidate / 'source-manifest.json').is_file():
        parser.error('只接受仓库 build 下的源码候选目录。')
    runtime = candidate / 'runtime'
    if runtime.exists():
        parser.error('运行时目录已存在；请选择全新的源码候选目录。')
    assemble_runtime(runtime)

    files = []
    for path in sorted([*(candidate / 'app').rglob('*'), *(candidate / 'runtime').rglob('*'),
                        *candidate.glob('*.cmd'), *candidate.glob('*.txt')]):
        if path.is_file():
            files.append({'path': path.relative_to(candidate).as_posix(),
                          'bytes': path.stat().st_size, 'sha256': digest(path)})
    source_manifest = json.loads((candidate / 'source-manifest.json').read_text(encoding='utf-8'))
    manifest = {'format': 'bblife-windows-runtime-candidate', 'version': 1,
                'release_ready': False, 'source_commit': source_manifest['source_commit'],
                'source_worktree_modified': source_manifest['source_worktree_modified'],
                'release_requested': source_manifest.get('release_requested', False),
                'application_version': source_manifest.get('application_version'),
                'python_version': PYTHON_VERSION, 'python_archive_sha256': PYTHON_SHA256,
                'runtime_included': True, 'gui_backup_entry_included': True,
                'files': files}
    (candidate / 'runtime-manifest.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'便携运行时候选已准备：{candidate}；清单文件 {len(files)} 个。')


if __name__ == '__main__':
    main()
