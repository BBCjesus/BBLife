"""Restore an instance backup to a new directory, without migration or startup."""
import argparse
from pathlib import Path
import sqlite3
import sys
import zipfile

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from core.instance_restore import restore_instance


def main():
    parser = argparse.ArgumentParser(description='将完整备份恢复到不存在的新实例目录，不覆盖、不迁移、不启动服务。')
    parser.add_argument('--source', required=True, help='完整备份 ZIP 的绝对路径')
    parser.add_argument('--instance-root', required=True, help='尚不存在的新实例绝对路径')
    args = parser.parse_args()
    try:
        root = restore_instance(Path(args.source), Path(args.instance_root), APP)
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile, KeyError, TypeError, AttributeError, RuntimeError):
        print('恢复未完成：请检查备份格式、校验、版本和新目录。不会覆盖已有实例；若新目录已创建，请保留现场。', file=sys.stderr)
        return 1
    print('备份已恢复到新实例：' + str(root))
    print('使用原用户名和密码重新登录；已保存的内容和界面设置随数据库恢复。')
    print('本次未启动服务，未安装程序或 Python。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
