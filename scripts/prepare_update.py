"""Prepare upgraded data in a new instance from an existing complete backup."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import zipfile

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.version import VERSION
from core.instance_restore import restore_instance


def main():
    parser = argparse.ArgumentParser(description='从旧版完整备份准备新版数据副本；不覆盖旧实例，不切换程序。')
    parser.add_argument('--version', action='version', version=VERSION)
    parser.add_argument('--source', required=True, help='更新前完整备份 ZIP 的绝对路径')
    parser.add_argument('--instance-root', required=True, help='不存在的新版实例绝对路径')
    args = parser.parse_args()
    print('目标程序版本：' + VERSION)
    try:
        root = restore_instance(Path(args.source), Path(args.instance_root), APP, prepare_update=True)
        receipt = json.loads((root / 'update.json').read_text(encoding='utf-8'))
    except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile, KeyError, TypeError, AttributeError, RuntimeError):
        print('更新副本未准备成功：请检查备份、版本及目标路径。原实例和备份未被覆盖；如有新目录请保留现场。', file=sys.stderr)
        return 1
    print('来源版本：' + (receipt['source_version'] or '未记录（以数据库迁移检查为准）'))
    print(f"新版数据副本已准备：{root}；执行了 {len(receipt['migrations'])} 项迁移。")
    print('尚未安装或切换程序。验证前保留旧实例；失败可继续使用旧版，禁止新旧两份数据交替写入。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
