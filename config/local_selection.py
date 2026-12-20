"""Small per-Windows-user pointer to the data directory used on the next launch."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from .environment import KEYS
from .initialization import default_instance_root
from .instance import StartupError, reject_links


class SelectionError(ValueError):
    pass


def selection_file(environ=None):
    return default_instance_root(environ).parent / 'BBLife-active.json'


def selected_instance_root(environ=None):
    pointer = selection_file(environ)
    try:
        reject_links(pointer)
        if not pointer.exists():
            return default_instance_root(environ), False
        state = json.loads(pointer.read_text(encoding='utf-8'))
        if (not isinstance(state, dict) or state.get('format') != 'bblife-active-instance'
                or type(state.get('version')) is not int or state['version'] != 1
                or not isinstance(state.get('instance_root'), str)):
            raise ValueError()
        root = Path(state['instance_root'])
        if not root.is_absolute():
            raise ValueError()
        reject_links(root)
        return root, True
    except (OSError, ValueError, StartupError):
        raise SelectionError('下次启动的数据目录记录无效。请在备份工具中重新选择数据目录；不会自动改用其他目录。') from None


def activate_instance(root, app_root, *, environ=None, runner=subprocess.run, previous_root=None):
    root, app = Path(root), Path(app_root)
    if not root.is_absolute() or not root.is_dir():
        raise SelectionError('请选择已导入且存在的数据目录。')
    if not (app / 'staticfiles').is_dir():
        raise SelectionError('当前程序尚未准备好静态资源，不能设为下次启动。')
    pointer = selection_file(environ)
    try:
        reject_links(root)
        reject_links(pointer)
    except StartupError:
        raise SelectionError('数据目录或选择记录不能是链接。') from None
    clean_env = dict(os.environ if environ is None else environ)
    for key in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}:
        clean_env.pop(key, None)
    result = runner([sys.executable, '-B', str(app / 'scripts/start_production.py'),
                     '--instance-root', str(root), '--separate-app', '--check'],
                    cwd=app, env=clean_env, capture_output=True)
    if result.returncode:
        raise SelectionError('新数据目录未通过启动检查。原来的启动选择保持不变，请核对程序版本和导入结果。')
    # An explicit user selection may replace a malformed record after preflight.
    payload = {'format': 'bblife-active-instance', 'version': 1, 'instance_root': str(root)}
    if previous_root is not None:
        previous = Path(previous_root)
        if not previous.is_absolute() or not previous.is_dir() or previous.resolve() == root.resolve():
            raise SelectionError('撤销目标目录无效，原来的选择保持不变。')
        reject_links(previous)
        payload['previous_instance_root'] = str(previous)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=pointer.parent,
                                         prefix='BBLife-active-', suffix='.tmp', delete=False) as output:
            temporary = Path(output.name)
            json.dump(payload, output, ensure_ascii=False)
            output.write('\n')
        os.replace(temporary, pointer)
    except OSError:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        raise SelectionError('无法保存下次启动的数据目录；原来的选择保持不变。') from None
    return root
