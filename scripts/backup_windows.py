"""Small Windows desktop entry for whole-instance backup and new-root restore."""
import argparse
from pathlib import Path
import sqlite3
import sys
import tkinter as tk
import zipfile
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

from config.initialization import default_instance_root
from config.local_selection import SelectionError, activate_instance, selected_instance_root
from core.instance_backup import export_instance
from core.instance_restore import restore_instance


def main():
    parser = argparse.ArgumentParser(description='打开 BBLife 本机完整备份工具。')
    parser.add_argument('--instance-root', help='可选：预填当前实例目录的绝对路径')
    args = parser.parse_args()

    window = tk.Tk()
    window.title('BBLife · 数据备份与导入')
    window.resizable(False, False)
    frame = ttk.Frame(window, padding=20)
    frame.grid(sticky='nsew')
    ttk.Label(frame, text='备份此电脑上的全部 BBLife 账户和已保存的数据。').grid(
        row=0, column=0, columnspan=2, sticky='w', pady=(0, 12))
    if args.instance_root:
        selected_root = args.instance_root
    else:
        try:
            selected_root = str(selected_instance_root()[0])
        except SelectionError:
            selected_root = ''
    root_path = tk.StringVar(value=selected_root)
    ttk.Label(frame, text='数据目录').grid(row=1, column=0, sticky='w')
    ttk.Entry(frame, textvariable=root_path, width=65).grid(row=2, column=0, padx=(0, 8))
    if not root_path.get():
        messagebox.showwarning('需要选择数据目录',
                               '下次启动的数据目录记录无效。请手动选择要备份的目录，避免误备份其他数据。', parent=window)

    def choose_root():
        selected = filedialog.askdirectory(parent=window, title='选择 BBLife 数据目录')
        if selected:
            root_path.set(selected)

    ttk.Button(frame, text='选择', command=choose_root).grid(row=2, column=1)
    ttk.Label(frame, text='先保存正在编辑的内容，并确认黑板显示“已自动保存”。').grid(
        row=3, column=0, columnspan=2, sticky='w', pady=(14, 3))
    ttk.Label(frame, text='备份 ZIP 含全部账户及私人数据，请存放在自己控制的位置。').grid(
        row=4, column=0, columnspan=2, sticky='w')

    def save_backup():
        source = Path(root_path.get().strip())
        if not source.is_absolute():
            messagebox.showerror('无法备份', '请选择已有数据目录的完整路径。', parent=window)
            return
        target = filedialog.asksaveasfilename(
            parent=window, title='保存全部数据备份', defaultextension='.zip',
            filetypes=[('ZIP 备份', '*.zip')], initialfile='BBLife-backup.zip')
        if not target:
            return
        window.configure(cursor='wait')
        window.update_idletasks()
        try:
            export_instance(source, Path(target))
        except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, AttributeError):
            messagebox.showerror('备份未完成',
                                 '请检查数据目录和保存位置。不会覆盖已有 ZIP；原数据未修改。',
                                 parent=window)
        else:
            messagebox.showinfo('备份完成',
                                f'已保存到：\n{target}\n\n包含全部账户、已保存内容和界面设置。',
                                parent=window)
        finally:
            window.configure(cursor='')

    ttk.Button(frame, text='选择位置并导出 ZIP', command=save_backup).grid(
        row=5, column=0, columnspan=2, sticky='w', pady=(18, 0))

    ttk.Separator(frame).grid(row=6, column=0, columnspan=2, sticky='ew', pady=18)
    ttk.Label(frame, text='导入备份到新目录').grid(row=7, column=0, columnspan=2, sticky='w')
    ttk.Label(frame, text='选择 ZIP 后会检查版本，并将数据准备到新目录。当前数据不会被覆盖。').grid(
        row=8, column=0, columnspan=2, sticky='w', pady=(5, 10))
    default_root = default_instance_root()
    suggested_root = (Path(root_path.get()).parent / 'BBLife-imported' if args.instance_root or default_root.exists()
                      else default_root)
    target_path = tk.StringVar(value=str(suggested_root))
    ttk.Label(frame, text='新数据目录').grid(row=9, column=0, sticky='w')
    ttk.Entry(frame, textvariable=target_path, width=65).grid(row=10, column=0, padx=(0, 8))

    def choose_parent():
        selected = filedialog.askdirectory(parent=window, title='选择新数据目录的上级文件夹')
        if selected:
            target_path.set(str(Path(selected) / 'BBLife-imported'))

    ttk.Button(frame, text='选择上级目录', command=choose_parent).grid(row=10, column=1)

    def set_next_start(root):
        window.configure(cursor='wait')
        window.update_idletasks()
        try:
            activate_instance(root, Path(__file__).resolve().parent.parent)
        except (SelectionError, OSError):
            messagebox.showerror('未切换启动目录',
                                 '所选数据目录未通过启动检查，或当前程序尚未准备好。原来的启动选择保持不变。',
                                 parent=window)
        else:
            messagebox.showinfo('下次启动目录已设置',
                                f'下次启动将使用：\n{root}\n\n请先关闭当前 BBLife，再重新打开并使用原账户密码登录。原数据目录和备份仍保留。',
                                parent=window)
        finally:
            window.configure(cursor='')

    def import_backup():
        source = filedialog.askopenfilename(parent=window, title='选择 BBLife 完整备份',
                                            filetypes=[('ZIP 备份', '*.zip')])
        if not source:
            return
        target = Path(target_path.get().strip())
        if not target.is_absolute() or target.exists():
            messagebox.showerror('无法导入', '请指定尚不存在的新数据目录。', parent=window)
            return
        window.configure(cursor='wait')
        window.update_idletasks()
        try:
            restore_instance(Path(source), target, Path(__file__).resolve().parent.parent,
                             prepare_update=True)
        except (OSError, ValueError, sqlite3.Error, zipfile.BadZipFile, KeyError, TypeError,
                AttributeError, RuntimeError):
            messagebox.showerror('导入未完成',
                                 '请检查备份文件、版本和新目录。当前数据未覆盖；若新目录已创建，请保留现场。',
                                 parent=window)
        else:
            if messagebox.askyesno('数据准备完成',
                                   f'已准备数据目录：\n{target}\n\n是否设为下次启动使用？当前运行中的 BBLife 不会立即切换；原数据仍保留。',
                                   parent=window):
                set_next_start(target)
        finally:
            window.configure(cursor='')

    ttk.Button(frame, text='选择 ZIP 并导入', command=import_backup).grid(
        row=11, column=0, columnspan=2, sticky='w', pady=(12, 0))
    ttk.Label(frame, text='也可选择已有数据目录作为下次启动目录，方便切回原来的数据。').grid(
        row=12, column=0, columnspan=2, sticky='w', pady=(16, 5))

    def choose_next_start():
        selected = filedialog.askdirectory(parent=window, title='选择下次启动使用的 BBLife 数据目录')
        if selected:
            set_next_start(Path(selected))

    ttk.Button(frame, text='选择下次启动的数据目录', command=choose_next_start).grid(
        row=13, column=0, columnspan=2, sticky='w')
    window.mainloop()


if __name__ == '__main__':
    main()
