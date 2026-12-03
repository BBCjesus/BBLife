"""Explicit first-use initialization, separate from everyday startup."""
import argparse
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.initialization import InitializationError, default_instance_root, initialize_instance


def main():
    parser = argparse.ArgumentParser(description='创建全新的 BBLife 本地数据实例，不启动服务，不创建账户。')
    parser.add_argument('--instance-root', help='新实例的绝对路径；默认使用 LOCALAPPDATA/BBLife')
    args = parser.parse_args()
    try:
        selected = Path(args.instance_root) if args.instance_root else default_instance_root()
        root = initialize_instance(selected, APP)
    except InitializationError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(f'本地数据实例已初始化：{root}')
    print('数据库已校验；尚未创建账户或启动服务。启动后可在首次建号页创建本地账户。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
