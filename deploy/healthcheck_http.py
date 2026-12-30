"""Loopback HTTP liveness for the explicit LAN profile; never guesses transport."""
import urllib.request

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open('http://127.0.0.1:8441/__health__/', timeout=5) as response:
    if response.status != 200 or response.read(64) != b'{"status": "ok"}':
        raise SystemExit(1)
