"""Small packaged stop/restart entry, using the registered local listener only."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True
from config.local_data import operation_lock
from config.local_runtime import stop_local_listener


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restart', action='store_true')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535: parser.error('Invalid local port')
    try:
        with operation_lock(): stop_local_listener(port=args.port)
    except Exception:
        print('未能安全关闭 BBLife。请保存内容并检查原运行窗口；未关闭其他程序。', file=sys.stderr)
        return 1
    if args.restart:
        from scripts.start_local import main as start
        return start(['--port', str(args.port)])
    print('BBLife 已停止。浏览器标签页可以手动关闭。')
    return 0


if __name__ == '__main__': raise SystemExit(main())
