"""Local Windows entry: initialize missing data once, then run the prepared app."""
import argparse
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.initialization import InitializationError, initialize_instance
from config.local_selection import SelectionError, selected_instance_root
from config.local_data import DataOperationError, ensure_current
from config.instance import StartupError
from scripts.start_production import main as start_prepared_app
from scripts.local_browser import open_existing
from config.local_runtime import RuntimeStopError


def main(argv=None):
    parser = argparse.ArgumentParser(description='启动本机 BBLife；首次使用时初始化本地数据。')
    parser.add_argument('--instance-root', help='数据目录绝对路径；默认使用 LOCALAPPDATA/BBLife')
    parser.add_argument('--check', action='store_true', help='只检查已有实例，不初始化或启动服务。')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('端口必须介于 1 与 65535。')
    try:
        root, from_selection = ((Path(args.instance_root), False) if args.instance_root
                                else selected_instance_root())
        if not root.is_absolute():
            raise InitializationError('数据目录必须使用绝对路径。')
        if from_selection and not root.exists():
            raise SelectionError('上次选择的数据目录已不存在；不会创建空白数据。请在备份工具中重新选择。')
        if not args.check and not root.exists():
            if not (APP / 'staticfiles').is_dir():
                raise InitializationError('程序静态资源尚未准备好，未创建数据目录。')
            initialize_instance(root, APP)
            print(f'首次使用的数据目录已创建：{root}')
        if not args.check:
            if open_existing(root, APP, args.port):
                return 0
            root = ensure_current(root, APP, port=args.port)
    except (InitializationError, SelectionError, DataOperationError, StartupError, RuntimeStopError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return start_prepared_app(['--instance-root', str(root), '--separate-app',
                               '--port', str(args.port), *(['--check'] if args.check else ['--open-browser'])])


if __name__ == '__main__':
    raise SystemExit(main())
