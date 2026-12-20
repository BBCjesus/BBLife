"""Disposable Linux-only end-to-end validation with synthetic data and loopback TLS."""
from contextlib import closing
import http.cookiejar
import json
from pathlib import Path
import shutil
import sqlite3
import ssl
import subprocess
import sys
import tarfile
import time
from urllib.request import build_opener, ProxyHandler, HTTPSHandler, HTTPCookieProcessor, Request
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode

sys.path.insert(0, '/app/deploy')
from backup import digest, validate_database
from restore_verify import restore

root = Path('/instance')
base = 'https://127.0.0.1:8441'
credential = json.loads((root/'config/test-account.json').read_text())
subprocess.run([sys.executable,'-B','deploy/initialize.py'],check=True)
jar = http.cookiejar.CookieJar()
browser = build_opener(ProxyHandler({}),HTTPSHandler(context=ssl.create_default_context(cafile=str(root/'config/ca.crt'))),HTTPCookieProcessor(jar))
def request(path, fields=None):
    headers={}
    data=None
    if fields is not None:
        token=next(c.value for c in jar if c.name=='__Host-bblife_validation_csrf')
        data=urlencode({**fields,'csrfmiddlewaretoken':token}).encode()
        headers={'Origin':base,'Referer':base+'/','X-CSRFToken':token}
    with browser.open(Request(base+path,data=data,headers=headers),timeout=5) as response:
        return response.status,response.read().decode('utf-8')

log = open('/tmp/server-validation.log','ab')
server=None
def start():
    global server
    server=subprocess.Popen([sys.executable,'-B','deploy/start_server.py'],stdout=log,stderr=log)
    for _ in range(100):
        if server.poll() is not None: raise RuntimeError('Synthetic listener exited.')
        try:
            assert request('/__health__/')[0]==200
            return
        except (OSError,URLError): time.sleep(.1)
    raise RuntimeError('Listener readiness timeout.')
def stop():
    server.terminate()
    server.wait(timeout=40)
def login():
    request('/accounts/login/')
    status,body=request('/accounts/login/',{'username':credential['username'],'password':credential['password']})
    assert status==200 and 'name="username"' not in body
    assert any(c.name=='__Host-bblife_validation_session' and c.secure for c in jar)

try:
    start()
    try: request('/accounts/first-account/')
    except HTTPError as error: assert error.code==403
    else: raise AssertionError('Server registration must stay closed.')
    login()
    assert request('/blackboard/',{'content':'Docker synthetic saved and refreshed'})[0]==200
    assert 'Docker synthetic saved and refreshed' in request('/')[1]
    settings=request('/settings/')[1]
    assert 'Gunicorn' in settings and 'Waitress' not in settings
    for name in ('gunicorn','packaging','python','pillow','django'):
        assert request('/static/core/licenses/'+name+'.txt')[0]==200
    stop()
    batch=Path('/tmp/synthetic-backup'); batch.mkdir()
    snapshot=batch/'snapshot'; (snapshot/'instance/data').mkdir(parents=True)
    with closing(sqlite3.connect(root/'data/db.sqlite3')) as source:
        with closing(sqlite3.connect(snapshot/'instance/data/db.sqlite3')) as target: source.backup(target)
    migrations=validate_database(snapshot/'instance/data/db.sqlite3')
    assert ('core','0063_user_avatar') in [tuple(row) for row in migrations]
    archive=batch/'backup.tar.gz'
    with tarfile.open(archive,'w:gz') as tar: tar.add(snapshot/'instance',arcname='instance')
    db=snapshot/'instance/data/db.sqlite3'
    manifest={'archive_sha256':digest(archive),'source_commit':'synthetic-worktree',
              'migrations':migrations,'files':[{'path':'instance/data/db.sqlite3','bytes':db.stat().st_size,'sha256':digest(db)}]}
    (batch/'manifest.json').write_text(json.dumps(manifest))
    (batch/'COMPLETE').write_text('synthetic')
    restored=Path('/tmp/synthetic-restore')
    result=restore(batch,restored)
    # All data is disposable; preserve the first DB and start the restored copy.
    (root/'data/db.sqlite3').rename(root/'data/original.sqlite3')
    shutil.copyfile(restored/'instance/data/db.sqlite3',root/'data/db.sqlite3')
    start(); jar.clear(); login()
    assert 'Docker synthetic saved and refreshed' in request('/')[1]
    stop()
    print(json.dumps({'https_login':True,'save_refresh':True,'restored_login_and_content':True,
                      'server_registration_closed':True,'offline_licenses':5,'migration':'0063_user_avatar',
                      'backup_restore':result},sort_keys=True))
finally:
    if server is not None and server.poll() is None: stop()
    log.close()
