"""Create a new local instance explicitly; never repair or upgrade an existing one."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

from .environment import KEYS
from .instance import StartupError, reject_links
from .version import VERSION


class InitializationError(ValueError):
    pass


def default_instance_root(environ=None):
    env = os.environ if environ is None else environ
    local = Path(env.get('LOCALAPPDATA', ''))
    if not local.is_absolute():
        raise InitializationError('无法确定本机数据目录，请显式指定 --instance-root 的绝对路径。')
    return local / 'BBLife'


def validate_new_root(instance_root, app_root, environ):
    root, app = Path(instance_root), Path(app_root).resolve()
    if not root.is_absolute():
        raise InitializationError('实例目录必须使用绝对路径。')
    try:
        reject_links(root)
    except StartupError:
        raise InitializationError('实例目录及其父目录不能包含链接或重解析点。') from None
    root = root.resolve()
    if root == app or app in root.parents or root in app.parents:
        raise InitializationError('用户数据目录必须与源码或程序目录分离。')
    if root.exists():
        raise InitializationError('目标目录已存在，未读取或修改其中内容。请使用新的空白实例路径。')
    if any(key in environ for key in KEYS | {'BBLIFE_ENV_FILE', 'DJANGO_SETTINGS_MODULE'}):
        raise InitializationError('检测到已有 Django 配置环境变量，请使用未配置这些变量的终端初始化。')
    if not (app / 'manage.py').is_file():
        raise InitializationError('缺少应用源码入口，未创建实例。')
    return root


def write_state(root, status, application_version=VERSION):
    # This receipt contains no secret or user content.
    (root / 'initialization.json').write_text(
        json.dumps({'format': 'bblife-instance-initialization', 'version': 1,
                    'status': status, 'application_version': application_version}, ensure_ascii=False) + '\n', encoding='utf-8')


def write_instance_config(directory, data_root):
    values = {
        'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
        'DJANGO_DEBUG': '0',
        'DJANGO_ALLOWED_HOSTS': '127.0.0.1,localhost',
        'DJANGO_TIME_ZONE': 'Asia/Shanghai',
        'DJANGO_DATABASE_PATH': str(data_root / 'data/db.sqlite3'),
        'DJANGO_BROWSER_BACKUP_ROOT': str(data_root / '.browser-backups'),
    }
    with (directory / '.env').open('x', encoding='utf-8') as output:
        output.write('\n'.join(key + '=' + value for key, value in values.items()) + '\n')


def initialize_instance(instance_root, app_root, environ=None):
    env = dict(os.environ if environ is None else environ)
    root = validate_new_root(instance_root, app_root, env)
    try:
        # Exclusive creation is also the concurrent initialization guard.
        root.mkdir(parents=True, exist_ok=False)
    except OSError:
        raise InitializationError('无法独占创建实例目录，未执行数据库初始化。') from None
    try:
        write_state(root, 'incomplete')
        for directory in ('data', 'logs', '.browser-backups', 'releases'):
            (root / directory).mkdir()
        write_instance_config(root, root)
        env.update(BBLIFE_ENV_FILE=str(root / '.env'), DJANGO_SETTINGS_MODULE='config.settings',
                   PYTHONDONTWRITEBYTECODE='1')
        # A fresh process avoids cached settings and never selects a developer .env.
        worker = '''
import sys, os
sys.path.insert(0, os.getcwd())
import django
django.setup()
from django.conf import settings
from django.core.management import call_command
from django.db import connections
from django.db.migrations.loader import MigrationLoader
from config.instance import check_database
call_command('migrate', interactive=False, verbosity=0)
connections.close_all()
check_database(settings.DATABASES['default']['NAME'], MigrationLoader(None).disk_migrations)
'''
        result = subprocess.run([sys.executable, '-B', '-c', worker], cwd=app_root,
                                env=env, capture_output=True)
        if result.returncode:
            raise InitializationError('数据库初始化或校验失败。')
        write_state(root, 'complete')
    except (Exception, KeyboardInterrupt):
        raise InitializationError(
            '初始化未完成，已保留新目录中的现场；不会自动覆盖、修复或重新迁移。'
            '请保留该目录，排查后使用另一个新路径重试。') from None
    return root
