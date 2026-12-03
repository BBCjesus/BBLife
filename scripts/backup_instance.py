"""Local whole-instance backup; deliberately unavailable as a web endpoint."""
import argparse
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

from config.initialization import default_instance_root
from core.instance_backup import export_instance


def main():
    parser = argparse.ArgumentParser(description='导出全部本地账户和业务数据，不读取 .env，不覆盖已有备份。')
    parser.add_argument('--instance-root', help='实例绝对路径；默认 LOCALAPPDATA/BBLife')
    parser.add_argument('--output', required=True, help='实例目录以外的新 ZIP 文件绝对路径')
    args = parser.parse_args()
    try:
        root = Path(args.instance_root) if args.instance_root else default_instance_root()
        export_instance(root, Path(args.output))
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, AttributeError):
        print('备份未完成：请检查实例、数据库及输出路径。未修改源业务数据；不会覆盖已有备份。', file=sys.stderr)
        return 1
    print('完整实例备份已生成（包含所有账户及业务数据，请妥善保管）：' + args.output)
    print('包含已保存的业务内容和界面设置；浏览器临时草稿不纳入备份。')
    print('不包含登录会话、.env、程序及 Python；恢复请使用独立本机恢复工具。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
