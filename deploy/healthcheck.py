"""TLS and WSGI liveness only; startup separately checks the database."""
import ssl
import urllib.request

context = ssl.create_default_context(cafile='/instance/config/ca.crt')
request = urllib.request.Request('https://127.0.0.1:8441/__health__/')
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                    urllib.request.HTTPSHandler(context=context))
with opener.open(request, timeout=5) as response:
    if response.status != 200 or response.read(64) != b'{"status": "ok"}':
        raise SystemExit(1)
