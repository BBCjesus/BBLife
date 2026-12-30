"""Plain HTTP transport; keep the HTTPS Gunicorn configuration independent."""
bind = '0.0.0.0:8441'
workers = 1
worker_class = 'gthread'
threads = 2
timeout = 60
graceful_timeout = 30
keepalive = 5
forwarded_allow_ips = ''
secure_scheme_headers = {}
errorlog = '-'
accesslog = '-'
access_log_format = '%(s)s %(L)s'
umask = 0o077
worker_tmp_dir = '/tmp'


def on_starting(server):
    from deploy.server_runtime import operation_lock, preflight
    server.bblife_operation_lock = operation_lock()
    preflight(transport='http')
    from django.db import connections
    connections.close_all()
