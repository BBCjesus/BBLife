"""Explicit local production entry: never installs, creates a database or migrates."""
import argparse
import errno
import logging
import os
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'

from config.instance import StartupError, check_database, validate_layout


def local_preflight_message(error):
    reason = str(error)
    if reason == 'Instance version does not match this program; use the matching release.':
        return '数据版本与当前程序不一致。请使用匹配版本，或先从完整备份准备新版数据目录。'
    if reason == 'Instance initialization or restoration is incomplete.':
        return '数据目录尚未准备完成。请保留现场；从备份重新导入时请选择另一个新目录。'
    if reason in {'Existing database required; startup never creates or migrates it.',
                  'Database is unreadable or has no valid migration state.',
                  'Database integrity check failed.',
                  'Database migration state does not match this release.',
                  'Database foreign key check failed.'}:
        return '本地数据库缺失或未通过检查。请确认数据目录和程序版本，不要覆盖原数据。'
    return '数据目录或程序文件未通过启动检查。请确认选择了正确的数据目录，原数据未被覆盖。'


def run_listener(application, serve, port, logger):
    print(f'正在启动 BBLife：http://127.0.0.1:{port}；按 Ctrl+C 退出。', flush=True)
    try:
        serve(application, host='127.0.0.1', port=port)
    except OSError as error:
        if error.errno == errno.EADDRINUSE or getattr(error, 'winerror', None) == 10048:
            message = f'无法启动：本机端口 {port} 已被占用。请关闭占用该端口的程序，或指定其他端口；启动器不会迁移或覆盖数据。'
        else:
            message = '本机服务已停止。请检查端口权限和程序运行环境；启动器不会迁移或覆盖数据。'
        logger.error(message)
        print(message, file=sys.stderr)
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance-root', required=True)
    parser.add_argument('--check', action='store_true', help='Read-only checks; does not bind a port.')
    parser.add_argument('--separate-app', action='store_true', help='Use a separate program directory for a local data instance.')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        root = Path(args.instance_root)
        env_file, database = validate_layout(root, APP, separate_app=args.separate_app)
        os.environ['BBLIFE_ENV_FILE'] = str(env_file)
        selected_settings = os.environ.get('DJANGO_SETTINGS_MODULE')
        if selected_settings not in (None, 'config.settings'):
            raise StartupError('Conflicting Django settings selection.')
        os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
        import django
        django.setup()
        from django.db.migrations.loader import MigrationLoader
        check_database(database, MigrationLoader(None).disk_migrations)
        # Check application imports and prepared static assets without opening a listener.
        from config.production import application
        from waitress import serve
    except StartupError as error:
        print('无法启动：' + local_preflight_message(error) if args.separate_app else str(error), file=sys.stderr)
        return 1
    except Exception:
        print('程序启动检查失败：请检查程序文件和依赖是否完整。' if args.separate_app
              else 'Production preflight failed; check installed dependencies and configuration.', file=sys.stderr)
        return 1
    if args.check:
        print('Production preflight passed; database checked read-only. No server started.')
        return 0
    logger = logging.getLogger('bblife.startup')
    try:
        handler = logging.FileHandler(root / 'logs/startup.log', encoding='utf-8')
    except OSError:
        print('无法写入启动日志。请检查数据目录是否可写；数据库未被改动。' if args.separate_app
              else 'Cannot write startup log; check instance log directory.', file=sys.stderr)
        return 1
    handler.setFormatter(logging.Formatter('%(asctime)s %(message)s'))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.info('Starting approved local application listener.')
    try:
        return run_listener(application, serve, args.port, logger)
    finally:
        logger.info('Local application listener stopped.')
        handler.close()
        logger.removeHandler(handler)


if __name__ == '__main__':
    raise SystemExit(main())
