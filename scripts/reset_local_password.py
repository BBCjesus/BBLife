"""Local owner-only recovery. New passwords arrive on stdin, never command lines."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.instance import check_database, reject_links, validate_layout
from config.local_data import clean_environment, operation_lock
from config.local_runtime import stop_local_listener
from config.local_selection import selected_instance_root


def verify_owner(database):
    reject_links(database)
    if os.name != 'nt': raise PermissionError()
    result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
                             str(APP / 'scripts/check_data_owner.ps1'), '-Database', str(database)],
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if result.returncode: raise PermissionError()


def prepare(root, environ):
    verify_owner(root / 'data/db.sqlite3')
    config, database = validate_layout(root, APP, environ, separate_app=True)
    os.environ.update(environ | {'BBLIFE_ENV_FILE': str(config), 'DJANGO_SETTINGS_MODULE': 'config.settings'})
    import django
    django.setup()
    from django.db.migrations.loader import MigrationLoader
    check_database(database, MigrationLoader(None).disk_migrations)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--progress', action='store_true')
    parser.add_argument('--accounts', action='store_true')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535: parser.error('Invalid local port')
    try:
        env = clean_environment()
        if args.accounts:
            root, _ = selected_instance_root(env)
            prepare(root, env)
            from django.contrib.auth import get_user_model
            print(json.dumps(list(get_user_model().objects.filter(is_active=True, is_superuser=False, is_staff=False)
                                  .order_by('username').values_list('username', flat=True)), ensure_ascii=True))
            return 0
        # Bound input and validate before stopping the application or touching data.
        raw = sys.stdin.buffer.read(16385)
        if len(raw) > 16384: raise ValueError()
        values = json.loads(raw.decode('utf-8'))
        name, password, confirmation = (values.get(key) for key in ('username', 'password', 'confirmation'))
        if (not isinstance(name, str) or not name or not isinstance(password, str) or not password
                or password != confirmation):
            print('请输入账户名及两次一致的非空新密码。原密码未修改。', file=sys.stderr)
            return 1
        with operation_lock(env):
            root, _ = selected_instance_root(env)
            prepare(root, env)
            print('BBLIFE_PHASE 正在关闭 BBLife', flush=True)
            stop_local_listener(env, port=args.port)
            from django.contrib.auth import get_user_model
            from django.db import transaction
            print('BBLIFE_PHASE 正在重置本地账户密码', flush=True)
            with transaction.atomic():
                user = get_user_model().objects.get(username=name, is_active=True, is_superuser=False, is_staff=False)
                user.set_password(password)
                user.save(update_fields=['password'])
        print('密码已重置，请重新启动 BBLife 并使用新密码登录。')
        return 0
    except PermissionError:
        print('请使用拥有该数据文件的 Windows 账户运行工具。未修改密码。', file=sys.stderr)
    except Exception:
        print('密码未重置，请检查账户选择、数据版本及运行状态。不要覆盖现有数据库。', file=sys.stderr)
    return 1


if __name__ == '__main__': raise SystemExit(main())
