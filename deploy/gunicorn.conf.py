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
