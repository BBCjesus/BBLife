"""CLI backend for the three native data-management buttons."""
import argparse
import json
from pathlib import Path
import sys
import zipfile

APP = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(APP))
sys.dont_write_bytecode = True

from config.local_data import (DataOperationError, cleanup_redundant_imports, import_data,
                               inspect_archive, previous_root, undo_import)
from config.local_data import operation_lock
from config.local_runtime import RuntimeStopError, stop_local_listener
from config.local_selection import SelectionError, selected_instance_root
from core.instance_backup import export_instance


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--progress', action='store_true')
    parser.add_argument('--port', type=int, default=8000)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--status', action='store_true')
    group.add_argument('--inspect', metavar='ZIP')
    group.add_argument('--export', metavar='ZIP')
    group.add_argument('--import-data', metavar='ZIP')
    group.add_argument('--undo', action='store_true')
    group.add_argument('--maintain', action='store_true')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535: parser.error('端口无效')
    def phase(message):
        if args.progress: print('BBLIFE_PHASE ' + message, flush=True)
    def stop_running():
        stop_local_listener(port=args.port, progress=phase)
    try:
        if args.status:
            root, _ = selected_instance_root()
            print(json.dumps({'current': str(root), 'can_export': (root / 'data/db.sqlite3').is_file(), 'can_undo': previous_root() is not None}, ensure_ascii=True))
        elif args.inspect:
            phase('正在校验备份')
            inspect_archive(Path(args.inspect))
            print('备份格式及文件校验通过。')
        elif args.export:
            with operation_lock():
                stop_running()
                root, _ = selected_instance_root()
                phase('正在打包已保存的数据')
                export_instance(root, Path(args.export))
            print('导出数据完成。')
        elif args.import_data:
            import_data(Path(args.import_data), APP, progress=phase, before_operation=stop_running)
            print('导入数据完成，请重新打开 BBLife。')
        elif args.undo:
            undo_import(APP, progress=phase, before_operation=stop_running)
            print('已撤销上次导入，请重新打开 BBLife。')
        else:
            phase('正在检查历史副本')
            cleanup_redundant_imports()
            print('历史副本检查完成。')
    except (DataOperationError, SelectionError, RuntimeStopError) as error:
        print(str(error), file=sys.stderr)
        return 1
    except zipfile.BadZipFile:
        print('不是有效的 ZIP 文件，或文件已损坏。当前数据未改变。', file=sys.stderr)
        return 1
    except PermissionError:
        print('没有文件或目录的访问权限。请检查保存位置；原数据未覆盖。', file=sys.stderr)
        return 1
    except FileNotFoundError:
        print('所选文件或所需数据目录不存在。原数据未覆盖，请重新选择。', file=sys.stderr)
        return 1
    except Exception:
        print('操作未完成，请检查备份、程序版本与路径权限。原数据未覆盖；如有新目录请保留现场。', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
