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
from config.local_runtime import RuntimeStopError


def local_preflight_message(error):
    reason = str(error)
    if reason == 'Instance version does not match this program; use the matching release.':
        return '数据版本与当前程序不一致。请使用匹配版本，或先从完整备份准备新版数据目录。'
    if reason == 'Instance initialization or restoration is incomplete.':
        return '数据目录尚未准备完成。请保留现场；从备份重新导入时请选择另一个新目录。'
    if reason == 'Database migration state does not match this release.':
        return '数据结构与当前程序版本不一致。正常启动将先保护旧数据并升级新副本；本次只读检查不会迁移数据。'
    if reason in {'Existing database required; startup never creates or migrates it.',
                  'Database is unreadable or has no valid migration state.',
                  'Database integrity check failed.',
                  'Database foreign key check failed.'}:
        return '本地数据库缺失或未通过检查。请确认数据目录和程序版本，不要覆盖原数据。'
    return '数据目录或程序文件未通过启动检查。请确认选择了正确的数据目录，原数据未被覆盖。'


def run_listener(application, serve, port, logger, *, open_browser=False, instance_root=None):
    print(f'正在启动 BBLife：http://127.0.0.1:{port}；按 Ctrl+C 退出。', flush=True)
    try:
        if open_browser or instance_root is not None:
            from scripts.local_browser import serve_and_open
            serve_and_open(application, port, instance_root=instance_root, app_root=APP, open_browser=open_browser)
        else:
            serve(application, host='127.0.0.1', port=port)
    except RuntimeStopError as error:
        print(str(error), file=sys.stderr)
        return 1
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
    parser.add_argument('--open-browser', action='store_true', help='Open one browser tab after the local listener is ready.')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        stage = '数据目录检查'
        root = Path(args.instance_root)
        env_file, database = validate_layout(root, APP, separate_app=args.separate_app)
        os.environ['BBLIFE_ENV_FILE'] = str(env_file)
        selected_settings = os.environ.get('DJANGO_SETTINGS_MODULE')
        if selected_settings not in (None, 'config.settings'):
            raise StartupError('Conflicting Django settings selection.')
        os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
        import django
        stage = 'Django 初始化'
        django.setup()
        from django.db.migrations.loader import MigrationLoader
        stage = '数据库结构检查'
        check_database(database, MigrationLoader(None).disk_migrations)
        # Check application imports and prepared static assets without opening a listener.
        stage = '应用与运行依赖检查'
        from config.production import application
        from waitress import serve
    except StartupError as error:
        print('无法启动：' + local_preflight_message(error) if args.separate_app else str(error), file=sys.stderr)
        return 1
    except Exception as error:
        if not args.check:
            from config.startup_diagnostics import record_failure
            record_failure(root, stage, error)
        print(f'程序启动检查失败（阶段：{stage}；类型：{type(error).__name__}）。请检查程序文件与依赖；启动时的脱敏记录见数据目录 logs/startup-diagnostic.json。', file=sys.stderr)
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
        return run_listener(application, serve, args.port, logger, open_browser=args.open_browser,
                            instance_root=root if args.separate_app else None)
    finally:
        logger.info('Local application listener stopped.')
        handler.close()
        logger.removeHandler(handler)


if __name__ == '__main__':
    raise SystemExit(main())
