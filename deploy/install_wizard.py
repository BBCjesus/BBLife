"""Prepare one NEW installation from a network-isolated helper container."""
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import ssl
import subprocess
import sys

from image_identity import validate_image, validate_source
from selfhost import prepare
from config.instance import reject_links
from server_runtime import validate_http_hosts

MANAGER = '''#!/usr/bin/env bash
set -euo pipefail
ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
[[ -f "$ROOT/.installed" ]] || { echo '安装尚未完成，请保留现场并查看安装提示。' >&2; exit 1; }
dc() { docker compose --env-file "$ROOT/compose.env" -f "$ROOT/compose.selfhost.yaml" "$@"; }
case ${1:-status} in
    start) dc up -d --no-build --pull never app ;;
    stop) dc stop app ;;
    status) dc ps ;;
    logs) dc logs --tail 80 app ;;
    *) echo '用法：bash manage.sh start|stop|status|logs' >&2; exit 1 ;;
esac
'''


def validate(options):
    if options.protocol not in {'http', 'https'}:
        raise ValueError('请选择 HTTP 或 HTTPS。')
    if options.mode == 'lan':
        address = ipaddress.IPv4Address(options.host)
        if address.is_unspecified or address.is_multicast or int(address) == 0xffffffff:
            raise ValueError('请填写本机的明确 IPv4 地址，不使用通配或组播地址。')
        if options.protocol == 'http':
            validate_http_hosts([options.host])
    elif options.mode == 'proxy':
        if options.protocol != 'https':
            raise ValueError('域名反代使用 HTTPS 上游，不使用局域网 HTTP 模式。')
        if len(options.host) > 253 or '.' not in options.host:
            raise ValueError('请填写完整域名。')
        for label in options.host.split('.'):
            if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label):
                raise ValueError('域名格式不正确。')
        try:
            ipaddress.ip_address(options.host)
        except ValueError:
            pass
        else:
            raise ValueError('域名反代模式需要 DNS 名称。')
    else:
        raise ValueError('未知访问方式。')
    if not 1 <= options.port <= 65535:
        raise ValueError('端口必须是 1–65535。')
    if not re.fullmatch(r'/[A-Za-z0-9_./-]+', options.host_root) or any(
            part in {'.', '..'} for part in options.host_root.split('/')):
        raise ValueError('安装目录必须是简单绝对路径。')
    validate_source(options.source)
    validate_image(options.image)
    validate_image(options.installer_image, installer=True)
    if not re.fullmatch(r'bblife-[0-9]+-[0-9]+', options.project):
        raise ValueError('Compose 项目名格式不正确。')
    if not re.fullmatch(r'[\w.@+-]{1,150}', options.username):
        raise ValueError('账户名可包含文字、数字及 @ . + - _，最多 150 个字符。')
    if options.owner_uid < 0 or options.owner_gid < 0:
        raise ValueError('安装目录所有者无效。')


def openssl(*arguments):
    # Do not expose key contents or raw process diagnostics in installer output.
    subprocess.run(['openssl', *map(str, arguments)], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def write_new(path, content, mode=0o600):
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(content)
    path.chmod(mode)


def prepare_tls(root, instance, options):
    authority = root / 'tls-authority'
    authority.mkdir(mode=0o700)
    ca_key, ca_cert = authority / 'ca.key', authority / 'ca.crt'
    key, certificate = instance / 'config/server.key', instance / 'config/server.crt'
    openssl('req', '-x509', '-newkey', 'rsa:3072', '-nodes', '-days', '3650',
            '-subj', '/CN=BBLife private installation CA',
            '-addext', 'basicConstraints=critical,CA:TRUE',
            '-addext', 'keyUsage=critical,keyCertSign,cRLSign',
            '-keyout', ca_key, '-out', ca_cert)
    openssl('req', '-new', '-newkey', 'rsa:3072', '-nodes', '-subj', '/CN=localhost',
            '-keyout', key, '-out', authority / 'server.csr')
    san = 'DNS:localhost,IP:127.0.0.1'
    san += (',IP:' if options.mode == 'lan' else ',DNS:') + options.host
    extensions = authority / 'server.ext'
    write_new(extensions, 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n'
              'extendedKeyUsage=serverAuth\nsubjectAltName=' + san + '\n')
    openssl('x509', '-req', '-days', '365', '-sha256', '-in', authority / 'server.csr',
            '-CA', ca_cert, '-CAkey', ca_key, '-CAcreateserial', '-extfile', extensions, '-out', certificate)
    openssl('verify', '-CAfile', ca_cert, '-verify_ip', '127.0.0.1', certificate)
    openssl('verify', '-CAfile', ca_cert, '-verify_ip' if options.mode == 'lan' else '-verify_hostname',
            options.host, certificate)
    for destination in (instance / 'config/ca.crt', root / 'BBLife-CA.crt'):
        with destination.open('xb') as stream:
            stream.write(ca_cert.read_bytes())
    ca_key.chmod(0o600)
    (root / 'BBLife-CA.crt').chmod(0o644)
    return authority


def prepare_installation(root, options):
    validate(options)
    reject_links(root)
    if not root.is_dir() or {p.name for p in root.iterdir()} != {'.installing'}:
        raise ValueError('安装目录不是本次预留的空目录；未覆盖现有内容。')
    if (root / '.installing').is_symlink() or not (root / '.installing').is_file():
        raise ValueError('安装标记无效。')
    if options.protocol == 'https' and not shutil.which('openssl'):
        raise ValueError('安装工具缺少 OpenSSL。')
    instance = root / 'instance'
    prepare(instance, [options.host], transport=options.protocol)
    if options.protocol == 'https':
        authority = prepare_tls(root, instance, options)
    bind_ip = options.host if options.mode == 'lan' else '127.0.0.1'
    values = {'BBLIFE_PROJECT': options.project, 'BBLIFE_IMAGE': options.image,
              'BBLIFE_SOURCE_COMMIT': options.source, 'BBLIFE_INSTANCE': options.host_root + '/instance',
              'BBLIFE_BIND_IP': bind_ip, 'BBLIFE_PORT': str(options.port)}
    write_new(root / 'compose.env', ''.join(f'{key}={value}\n' for key, value in values.items()))
    # Freeze a runtime-only Compose copy with a digest reference;
    # managing this installation cannot build or switch to another release.
    compose = Path(__file__).with_name('compose.selfhost.yaml').read_text(encoding='utf-8')
    first, last = compose.index('    build:\n'), compose.index('    platform:')
    compose = compose[:first] + compose[last:]
    if options.protocol == 'http':
        compose = compose.replace('    platform:', '    command: [python, -B, deploy/start_http.py]\n    platform:', 1)
        compose = compose.replace('deploy/healthcheck.py', 'deploy/healthcheck_http.py')
    write_new(root / 'compose.selfhost.yaml', compose)
    write_new(root / 'manage.sh', MANAGER, 0o700)
    write_new(root / 'installation.json', json.dumps({
        'schema': 2, 'mode': options.mode, 'protocol': options.protocol, 'host': options.host, 'port': options.port,
        'project': options.project, 'image': options.image, 'installer_image': options.installer_image,
        'source': options.source,
    }, ensure_ascii=False, indent=2) + '\n')
    for path in (instance, *instance.rglob('*')):
        reject_links(path)
        os.chown(path, 1000, 1000)
        path.chmod(0o700 if path.is_dir() else 0o600)
    owner_files = [root / name for name in ('compose.env', 'compose.selfhost.yaml', 'manage.sh', 'installation.json')]
    if options.protocol == 'https':
        owner_files += [authority, *authority.iterdir(), root / 'BBLife-CA.crt']
    for path in owner_files:
        os.chown(path, options.owner_uid, options.owner_gid)
    if options.protocol == 'https':
        fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert((authority / 'ca.crt').read_text(encoding='ascii'))).hexdigest().upper()
        print('内部 CA 的 SHA256 指纹：' + ':'.join(fingerprint[i:i + 2] for i in range(0, len(fingerprint), 2)))
        print('证书已准备：服务证书有效期 365 天，CA 有效期 3650 天；不会自动续签。')
    else:
        print('已准备局域网 HTTP 模式，不生成证书；仅用于可信局域网。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('host', 'mode', 'host-root', 'source', 'image', 'installer-image', 'project', 'username'):
        parser.add_argument('--' + name, required=True)
    for name in ('port', 'owner-uid', 'owner-gid'):
        parser.add_argument('--' + name, required=True, type=int)
    parser.add_argument('--protocol', choices=('http', 'https'), default='http')
    options = parser.parse_args()
    try:
        prepare_installation(Path('/installation'), options)
    except (ValueError, OSError, subprocess.SubprocessError):
        print('配置或证书准备失败，请核对输入、目录权限并保留现场；未覆盖已有实例。', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
