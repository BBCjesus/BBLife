"""Set an existing local data directory for the next BBLife launch."""
import argparse
from pathlib import Path
import sys


APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.local_selection import SelectionError, activate_instance


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--instance-root', required=True)
    args = parser.parse_args(argv)
    try:
        activate_instance(Path(args.instance_root), APP)
    except (SelectionError, OSError):
        print('未切换启动目录；原来的选择保持不变。请检查数据目录与程序版本。', file=sys.stderr)
        return 1
    print('下次启动的数据目录已设置。请关闭当前 BBLife 后重新打开。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
