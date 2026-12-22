"""Cooperative shutdown of this user's local BBLife listener, never by PID kill."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import threading
import time
from uuid import uuid4

from .initialization import default_instance_root
from .instance import reject_links


class RuntimeStopError(ValueError):
    pass


def runtime_file(environ=None):
    return default_instance_root(environ).parent / 'BBLife-managed' / 'listener.json'


def listening(port):
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=0.2): return True
    except OSError:
        return False


def read_runtime(path):
    reject_links(path)
    info = json.loads(path.read_text(encoding='utf-8'))
    generation = info.get('generation', '')
    if (info.get('format') != 'bblife-local-listener' or len(generation) != 32
            or any(c not in '0123456789abcdef' for c in generation)
            or type(info.get('port')) is not int or not 1 <= info['port'] <= 65535):
        raise RuntimeStopError('本地运行记录无效，未关闭任何进程，请先检查运行窗口。')
    return info


def prepare_local_listener(environ=None):
    from .local_data import operation_lock
    with operation_lock(environ):
        path = runtime_file(environ)
        reject_links(path)
        if path.exists():
            if listening(read_runtime(path)['port']):
                raise RuntimeStopError('BBLife 已在运行，请先关闭现有实例。')
            path.unlink()


def stop_local_listener(environ=None, *, port=8000, timeout=15, progress=None):
    path = runtime_file(environ)
    reject_links(path)
    if progress: progress('正在关闭 BBLife，请稍候')
    if not path.exists():
        if listening(port):
            raise RuntimeStopError('该端口有未登记的服务，无法确认归属。请先用原启动窗口关闭 BBLife，未执行数据操作。')
        return
    info = read_runtime(path)
    if not listening(info['port']):
        path.unlink()
        if listening(port):
            raise RuntimeStopError('仍有未登记的服务运行，未执行数据操作。请先关闭 BBLife。')
        return
    request = path.parent / ('stop-' + info['generation'] + '.request')
    reject_links(request)
    request.touch(exist_ok=True)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not path.exists():
            if listening(info['port']) or (port != info['port'] and listening(port)):
                raise RuntimeStopError('服务端口仍被占用，未执行数据操作。')
            return
        if read_runtime(path)['generation'] != info['generation']:
            raise RuntimeStopError('运行实例发生变化，未执行数据操作，请重试。')
        time.sleep(0.1)
    raise RuntimeStopError('BBLife 尚未完成关闭，数据操作已中止。请保存内容并关闭运行窗口后重试。')


@contextmanager
def managed_listener(server, instance_root, app_root, environ=None):
    from .local_data import operation_lock
    path = runtime_file(environ)
    generation = uuid4().hex
    request = path.parent / ('stop-' + generation + '.request')
    finished = threading.Event()
    with operation_lock(environ):
        reject_links(path)
        if path.exists():
            raise RuntimeStopError('BBLife 已在运行，请先关闭现有实例。')
        temporary = path.with_name('listener-' + generation + '.tmp')
        temporary.write_text(json.dumps({'format': 'bblife-local-listener', 'generation': generation,
                                         'port': int(server.effective_port), 'pid': os.getpid(),
                                         'instance_root': str(Path(instance_root).resolve()),
                                         'app_root': str(Path(app_root).resolve())}), encoding='utf-8')
        os.replace(temporary, path)

    def watch():
        while not finished.wait(0.1):
            if not request.exists(): continue
            # Stop accepting requests, then let existing work finish before closing sockets.
            server.readable = lambda: False
            dispatcher = server.task_dispatcher
            while not finished.wait(0.1):
                with dispatcher.lock:
                    idle = dispatcher.active_count == 0 and not dispatcher.queue
                if idle: break
            if finished.is_set(): return
            dispatcher.shutdown()
            from waitress import wasyncore
            server.trigger.pull_trigger(lambda: wasyncore.close_all(server._map))
            return

    worker = threading.Thread(target=watch, daemon=True)
    worker.start()
    try:
        yield generation
    finally:
        finished.set()
        worker.join(timeout=1)
        if path.exists() and read_runtime(path)['generation'] == generation: path.unlink()
        request.unlink(missing_ok=True)
