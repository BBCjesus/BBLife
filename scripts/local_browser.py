"""Open one local browser tab only after this process has bound and served HTTP."""
import threading
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
import webbrowser
from contextlib import nullcontext


def open_when_ready(url, stopped, *, opener=None, timeout=15):
    browser = opener or webbrowser.open
    # Loopback readiness must not use a machine's HTTP proxy.
    client = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while not stopped.is_set() and time.monotonic() < deadline:
        try:
            with client.open(url, timeout=0.5) as response:
                ready = response.status == 200
        except (URLError, OSError):
            ready = False
        if ready and not stopped.is_set():
            try:
                if browser(url):
                    return
            except (webbrowser.Error, OSError):
                pass
            break
        stopped.wait(0.1)
    if not stopped.is_set():
        print(f'未能自动打开浏览器。请复制 {url} 到浏览器地址栏重试；保持此窗口打开。', flush=True)


def serve_and_open(application, port, *, instance_root=None, app_root=None, open_browser=True):
    from waitress import create_server
    if instance_root is not None:
        from config.local_runtime import prepare_local_listener
        prepare_local_listener()
    server = create_server(application, host='127.0.0.1', port=port)
    stopped = threading.Event()
    worker = threading.Thread(target=open_when_ready, args=(f'http://127.0.0.1:{server.effective_port}/', stopped), daemon=True)
    try:
        if instance_root is not None:
            from config.local_runtime import managed_listener
            context = managed_listener(server, instance_root, app_root)
        else:
            context = nullcontext()
        with context:
            if open_browser: worker.start()
            server.run()
    finally:
        stopped.set()
        server.close()
        server.task_dispatcher.shutdown()
        if worker.ident is not None: worker.join(timeout=1)
