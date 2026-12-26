bind = '0.0.0.0:8441'
workers = 1
worker_class = 'gthread'
threads = 2
timeout = 60
graceful_timeout = 30
keepalive = 5
certfile = '/instance/config/server.crt'
keyfile = '/instance/config/server.key'
forwarded_allow_ips = ''
secure_scheme_headers = {}
errorlog = '-'
# Avoid request paths, query strings, usernames and cookies in access logs.
accesslog = '-'
access_log_format = '%(s)s %(L)s'
umask = 0o077
worker_tmp_dir = '/tmp'


def on_starting(server):
    # The master retains this handle through all worker lifetimes. An offline
    # command must never modify data while this instance is serving requests.
    from deploy.server_runtime import operation_lock, preflight
    server.bblife_operation_lock = operation_lock()
    preflight()
    from django.db import connections
    connections.close_all()
