"""Destructive SYNTHETIC Linux integration check, never for a real instance.

Requires the dedicated validation image (with Nginx), a marker, network=none,
and a NEW fixture prepared by the isolated host harness. No ports are published.
"""
from contextlib import closing
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import pty
import select
import socket
import sqlite3
import ssl
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, HTTPSHandler, HTTPCookieProcessor, Request

ROOT = Path('/instance')
DOMAIN = 'life.selfhost.test'
USER = 'synthetic-personal-owner'
PASSWORD = 'Synthetic-fixture-initial-20261226'
NEXT_PASSWORD = 'Synthetic-fixture-replaced-20261226'
CONTENT = 'Synthetic selfhost proxy persistence 20261226'


def command(arguments, success=True):
    result = subprocess.run(arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
    if (result.returncode == 0) != success:
        raise AssertionError('Unexpected command outcome: ' + result.stdout[-1600:])
    return result.stdout


def cli(*arguments, success=True):
    return command([sys.executable, '-B', 'deploy/selfhost.py', *arguments], success)


def password_cli(action, password, success=True):
    """Exercise the public CLI with a terminal, including getpass echo protection."""
    master, slave = pty.openpty()
    process = subprocess.Popen([sys.executable, '-B', 'deploy/selfhost.py', action, '--username', USER],
                               stdin=slave, stdout=slave, stderr=slave)
    os.close(slave)
    received = b''
    sent = 0
    deadline = time.monotonic() + 60
    try:
        while time.monotonic() < deadline:
            if select.select([master], [], [], .1)[0]:
                try:
                    data = os.read(master, 4096)
                except OSError:
                    break
                if not data:
                    break
                received += data
                if sent == 0 and b'Password: ' in received:
                    os.write(master, password.encode() + b'\n')
                    sent = 1
                if sent == 1 and b'Password again: ' in received:
                    os.write(master, password.encode() + b'\n')
                    sent = 2
            if process.poll() is not None:
                break
        assert sent == 2, 'Both hidden password prompts must be reached.'
        assert (process.wait(timeout=5) == 0) == success, received.decode(errors='replace')[-1200:]
        assert password.encode() not in received, 'Password must never echo on the terminal.'
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
        os.close(master)


class Browser:
    """Real verified HTTPS client with independent cookie storage, not a GUI browser."""
    def __init__(self, base, cafile=ROOT / 'config/ca.crt'):
        self.base = base
        self.cookies = http.cookiejar.CookieJar()
        self.opener = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=str(cafile))),
                                   HTTPCookieProcessor(self.cookies))

    def request(self, path, fields=None, origin=None, csrf=True, extra=None, expected=200):
        headers = dict(extra or {})
        payload = None
        if fields is not None:
            fields = dict(fields)
            if csrf:
                fields['csrfmiddlewaretoken'] = next(c.value for c in self.cookies
                                                    if c.name == '__Host-bblife_validation_csrf')
            payload = urlencode(fields).encode()
            headers.update(Origin=origin or self.base, Referer=self.base + '/')
        try:
            with self.opener.open(Request(self.base + path, data=payload, headers=headers), timeout=6) as response:
                status, body = response.status, response.read().decode()
        except HTTPError as error:
            status, body = error.code, error.read().decode()
        assert status == expected, f'Unexpected HTTP status: {status} instead of {expected}'
        return body

    def login(self, password, accepted=True):
        self.request('/accounts/login/')
        body = self.request('/accounts/login/', {'username': USER, 'password': password})
        assert ('name="username"' not in body) == accepted
        if accepted:
            session = next(c for c in self.cookies if c.name == '__Host-bblife_validation_session')
            assert session.secure and session.has_nonstandard_attr('HttpOnly')


def stop(process):
    if process is not None and process.poll() is None:
        process.terminate()
        process.wait(timeout=40)


def start_server(log):
    process = subprocess.Popen([sys.executable, '-B', 'deploy/start_server.py'], stdout=log, stderr=log)
    for _ in range(100):
        if process.poll() is not None:
            raise AssertionError('Gunicorn exited before readiness: ' + Path('/tmp/gunicorn-selfhost.log').read_text()[-1600:])
        try:
            Browser('https://127.0.0.1:8441').request('/__health__/')
            return process
        except (OSError, URLError):
            time.sleep(.1)
    stop(process)
    raise AssertionError('Gunicorn readiness timeout')


def nginx_configuration():
    template = Path('deploy/nginx.selfhost.example.conf').read_text()
    template = template.replace('listen 443 ssl;', 'listen 127.0.0.1:9443 ssl;')
    template = template.replace('life.example.com', DOMAIN)
    template = template.replace(f'/etc/nginx/tls/{DOMAIN}/fullchain.pem', '/instance/config/server.crt')
    template = template.replace(f'/etc/nginx/tls/{DOMAIN}/privkey.pem', '/instance/config/server.key')
    template = template.replace('/srv/bblife/instance-v1/config/ca.crt', '/instance/config/ca.crt')
    bad_name = template.replace('127.0.0.1:9443', '127.0.0.1:9444').replace('proxy_ssl_name localhost;', 'proxy_ssl_name wrong.invalid;')
    bad_ca = template.replace('127.0.0.1:9443', '127.0.0.1:9445').replace('/instance/config/ca.crt', '/instance/config/unrelated-ca.crt')
    config = Path('/tmp/nginx-selfhost.conf')
    config.write_text('pid /tmp/nginx-selfhost.pid;\nerror_log /tmp/nginx-selfhost-error.log crit;\n'
                      'events {}\nhttp {\naccess_log off;\nclient_body_temp_path /tmp/nginx-client;\n'
                      'proxy_temp_path /tmp/nginx-proxy;\nfastcgi_temp_path /tmp/nginx-fastcgi;\n'
                      'uwsgi_temp_path /tmp/nginx-uwsgi;\nscgi_temp_path /tmp/nginx-scgi;\n'
                      + template + bad_name + bad_ca + '\n}\n')
    command(['nginx', '-t', '-c', str(config)])
    return config


def main():
    assert os.environ.get('BBLIFE_SYNTHETIC_VALIDATION') == '1'
    assert (ROOT / 'config/SYNTHETIC-VALIDATION-ONLY').read_text().strip() == '20261226'
    assert sys.argv[1:] and sys.argv[1] in {'fresh', 'base-recreated', 'recreated', 'restored', 'upgraded'}
    phase = sys.argv[1]
    # Resolve only the reserved synthetic domain inside this test process. There
    # is no DNS change on the host, and network=none prevents external requests.
    resolve = socket.getaddrinfo
    socket.getaddrinfo = lambda host, *args, **kwargs: resolve('127.0.0.1' if host == DOMAIN else host, *args, **kwargs)
    report = {'phase': phase, 'gui_browser': False}
    database = ROOT / 'data/db.sqlite3'
    if phase == 'fresh':
        command([sys.executable, '-B', 'deploy/start_server.py', '--check'], success=False)
        assert not database.exists()
        password_cli('initialize', PASSWORD)
        original = hashlib.sha256(database.read_bytes()).hexdigest()
        password_cli('initialize', PASSWORD, success=False)
        assert hashlib.sha256(database.read_bytes()).hexdigest() == original
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as connection:
            assert connection.execute('SELECT username,is_staff,is_superuser FROM auth_user').fetchall() == [(USER, 0, 0)]
        report.update(ordinary_account=True, initialization_refuses_overwrite=True, hidden_password_tty=True)
    elif phase in {'restored', 'upgraded'}:
        Path('/transfer/corrupt.zip').write_bytes(b'synthetic-corrupt-archive')
        cli('restore', '--source', '/transfer/corrupt.zip', success=False)
        assert not database.exists()
        args = ['restore', '--source', '/transfer/fresh.zip']
        if phase == 'upgraded':
            args += ['--upgrade']
        cli(*args)
        report.update(corrupt_archive_rejected=True, copied_restore=True, explicit_upgrade=(phase == 'upgraded'))
    command([sys.executable, '-B', 'deploy/start_server.py', '--check'])
    if phase == 'base-recreated':
        # Run in the unmodified application image, without validation Nginx packages.
        server = None
        with Path('/tmp/gunicorn-selfhost.log').open('ab') as log:
            try:
                server = start_server(log)
                command([sys.executable, '-B', 'deploy/healthcheck.py'])
                browser = Browser('https://127.0.0.1:8441')
                browser.login(PASSWORD)
                assert CONTENT in browser.request('/')
            finally:
                stop(server)
        cli('backup', '--output', '/transfer/base-recreated.zip')
        report.update(unmodified_application_image=True, recreated_container_login=True,
                      recreated_container_content=True, shutdown_releases_lock=True)
        print(json.dumps(report, sort_keys=True), flush=True)
        return
    nginx_config = nginx_configuration()
    server = proxy = None
    with Path('/tmp/gunicorn-selfhost.log').open('ab') as log:
        def start():
            return start_server(log)
        try:
            server = start()
            command([sys.executable, '-B', 'deploy/healthcheck.py'])
            cli('backup', '--output', '/transfer/blocked.zip', success=False)
            assert not Path('/transfer/blocked.zip').exists()
            second = command([sys.executable, '-B', 'deploy/start_server.py'], success=False)
            assert 'Instance is in use' in second
            proxy = subprocess.Popen(['nginx', '-c', str(nginx_config), '-g', 'daemon off;'], stdout=log, stderr=log)
            for _ in range(80):
                if proxy.poll() is not None:
                    raise AssertionError('Nginx exited before readiness')
                try:
                    Browser(f'https://{DOMAIN}:9443').request('/__health__/')
                    break
                except (OSError, URLError):
                    time.sleep(.1)
            else:
                raise AssertionError('Nginx readiness timeout')
            direct = Browser('https://127.0.0.1:8441')
            direct.request('/accounts/first-account/', expected=403)
            direct.request('/__health__/', extra={'X-Forwarded-Proto': 'http'})
            direct.login(PASSWORD)
            web = Browser(f'https://{DOMAIN}:9443')
            web.request('/accounts/login/')
            web.request('/accounts/login/', {'username': USER}, csrf=False, expected=403)
            web.request('/accounts/login/', {'username': USER}, origin='https://foreign.invalid', expected=403)
            web.login(PASSWORD)
            if phase == 'fresh':
                web.request('/blackboard/', {'content': CONTENT})
            assert CONTENT in web.request('/')
            assert CONTENT in direct.request('/')
            for port in (9444, 9445):
                Browser(f'https://{DOMAIN}:{port}').request('/accounts/login/', expected=502)
            try:
                Browser(f'https://{DOMAIN}:9443', ROOT / 'config/unrelated-ca.crt').request('/__health__/')
            except URLError as error:
                assert isinstance(error.reason, ssl.SSLCertVerificationError)
            else:
                raise AssertionError('Untrusted frontend certificate must fail verification')
            report.update(direct_https_login=True, proxy_https_login=True, same_origin_save_refresh=True,
                          secure_httponly_cookie=True, csrf_missing_and_foreign_origin_rejected=True,
                          upstream_wrong_name_and_ca_rejected=True, frontend_untrusted_ca_rejected=True,
                          maintenance_and_second_server_excluded=True, nginx_template_loaded=True,
                          persisted_content=True)
        finally:
            stop(proxy)
            stop(server)
        if phase == 'recreated':
            password_cli('reset-password', NEXT_PASSWORD)
            try:
                server = start()
                Browser('https://127.0.0.1:8441').login(PASSWORD, accepted=False)
                Browser('https://127.0.0.1:8441').login(NEXT_PASSWORD)
            finally:
                stop(server)
            report.update(hidden_password_reset=True, replaced_password_login=True)
    # A new process can acquire the Linux lock after graceful server exit.
    cli('backup', '--output', f'/transfer/{phase}.zip')
    cli('backup', '--output', f'/transfer/{phase}.zip', success=False)
    report.update(shutdown_releases_lock=True, backup_and_no_overwrite=True)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
