#!/usr/bin/env python3
"""Read-only resolver audit. Native DNS, verified TLS, no proxy/DNS/VPN bypass.

Does not import the addon, change an APK, execute player/ads or disable TLS.
"""
import argparse
import ast
import hashlib
import json
import socket
import ssl
import time
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import requests
from inspect_content_links import transfer
from patch_content_links import unpack

BASE_SHA = '33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67'
ENTRY = 'assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py'


def failure(error):
    chain = []
    for _ in range(8):
        if error is None or id(error) in {x[0] for x in chain}:
            break
        chain.append((id(error), type(error).__name__, getattr(error, 'errno', None)))
        error = getattr(error, 'reason', None) or error.__cause__ or error.__context__
    return [{'type': kind, 'errno': number} for _, kind, number in chain]


def phase(fn):
    start = time.monotonic()
    try:
        return {'ok': True, 'value': fn(), 'seconds': round(time.monotonic() - start, 3)}
    except Exception as error:
        return {'ok': False, 'errors': failure(error), 'seconds': round(time.monotonic() - start, 3)}


def probe(host, user_agent):
    result = {'host': host, 'request_path': '/', 'native_dns_only': True}
    result['dns'] = phase(lambda: sorted({r[4][0] for r in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}))
    # Keep TCP/TLS/HTTP timings separate, never infer TLS failure from ReadTimeout.
    connection = None
    secure = None
    try:
        def tcp():
            nonlocal connection
            connection = socket.create_connection((host, 443), timeout=6)
            return {'peer': connection.getpeername()[0]}
        result['tcp'] = phase(tcp)
        if result['tcp']['ok']:
            def tls():
                nonlocal secure
                context = ssl.create_default_context()
                secure = context.wrap_socket(connection, server_hostname=host, do_handshake_on_connect=False)
                secure.settimeout(10)
                secure.do_handshake()
                return {'protocol': secure.version(), 'certificate_verified': True}
            result['tls'] = phase(tls)
            if result['tls']['ok']:
                def http():
                    secure.sendall(('GET / HTTP/1.1\r\nHost: '+host+'\r\nUser-Agent: '+user_agent+'\r\nConnection: close\r\n\r\n').encode('ascii'))
                    first = secure.recv(2048).split(b'\r\n', 1)[0].decode('ascii', errors='replace')
                    return {'status_line': first[:150]}
                result['http_first_bytes'] = phase(http)
    finally:
        if secure is not None:
            secure.close()
        if connection is not None:
            connection.close()
    session = requests.Session()
    # No environment proxies. No custom resolver; default certificate validation.
    session.trust_env = False
    try:
        def request():
            response = session.get('https://'+host+'/', headers={'User-Agent': user_agent}, timeout=(6, 15), verify=True)
            return {'status': response.status_code, 'bytes': len(response.content),
                    'redirects': [{'host': urlparse(x.url).hostname, 'status': x.status_code,
                                   'location_host': urlparse(x.headers.get('Location', '')).hostname,
                                   'relative_location': bool(x.headers.get('Location')) and not bool(urlparse(x.headers['Location']).netloc)}
                                  for x in response.history],
                    'final_host': urlparse(response.url).hostname,
                    'content_type': response.headers.get('Content-Type')}
        result['https_get_verified'] = phase(request)
    finally:
        session.close()
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument('apk', type=Path)
    p.add_argument('--out', type=Path, required=True)
    args = p.parse_args()
    before = hashlib.sha256(args.apk.read_bytes()).hexdigest()
    if before != BASE_SHA:
        raise ValueError('Not the exact restored 45996397116 APK')
    with zipfile.ZipFile(args.apk) as apk:
        raw = apk.read(ENTRY)
        source, _ = unpack(raw.decode())
    contracts = []
    import io
    with zipfile.ZipFile(args.apk) as apk:
        candidates = [(ENTRY, raw)]
        for name in apk.namelist():
            if '/addons/packages/' in name and 'BrazucaPlay' in name and name.endswith('.zip'):
                with zipfile.ZipFile(io.BytesIO(apk.read(name))) as package:
                    for member in package.namelist():
                        if member.endswith('/default.py'):
                            candidates.append((name+'!'+member, package.read(member)))
    for name, data in candidates:
        decoded, _ = unpack(data.decode())
        contracts.append({'path': name, 'functions': {n.name: ast.get_source_segment(decoded, n) for n in ast.parse(decoded).body if isinstance(n, ast.FunctionDef) and n.name in ('getMovieData', 'overflix_resolver')}})
    transfer('Original link function contracts', contracts)
    tree = ast.parse(source)
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in ('OVERFLIXTV_HOST', 'useragent', 'TIMEOUT_DEFAULT'):
                    constants[target.id] = value
    sites = []
    functions = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        text = ast.get_source_segment(source, node)
        messages = [n for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                    and any(s in n.value.lower() for s in ('operadoras bloqueando', '1.1.1.1 + warp'))]
        if messages:
            sites.append({'function': node.name, 'function_line': node.lineno,
                          'message_lines': [n.lineno for n in messages]})
        if node.name in ('getMovieData', 'valide_v2', 'overflix_domain', 'overflix_resolver', 'resolver_api'):
            functions.append({'name': node.name, 'line': node.lineno, 'end_line': node.end_lineno,
                              'source_sha256': hashlib.sha256(text.encode()).hexdigest(),
                              'exception_handlers': [{'type': ast.unparse(n.type) if n.type else 'bare except',
                                                       'line': n.lineno,
                                                       'returns_empty_string': any(isinstance(v, ast.Return) and isinstance(v.value, ast.Constant) and v.value.value == '' for s in n.body for v in ast.walk(s)),
                                                       'retries_with_verify_false': any(isinstance(v, ast.Call) and any(k.arg == 'verify' and isinstance(k.value, ast.Constant) and k.value.value is False for k in v.keywords) for s in n.body for v in ast.walk(s))}
                                                      for n in ast.walk(node) if isinstance(n, ast.ExceptHandler)]})
    report = {'kind': 'read-only-exact-restored-APK-native-network-not-phone', 'base_sha256': before,
              'addon_entry': ENTRY, 'addon_sha256': hashlib.sha256(raw).hexdigest(),
              'generic_error_sites': sites, 'resolver_functions': functions,
              'configured_host': constants['OVERFLIXTV_HOST'], 'original_timeout': constants.get('TIMEOUT_DEFAULT'),
              'no_alternative_dns_proxy_vpn': True, 'no_apk_or_profile_writes': True,
              'physical_tests': {k: 'not available; NOT executed' for k in ('wifi', 'independent_network', 'mobile', 'android_tv_box')},
              'native_network': []}
    user_agent = constants.get('useragent', 'SMARTED-resolver-diagnostic')
    # The second host is a previously observed redirect, comparison ONLY. It is
    # never selected as a replacement endpoint and not injected into the addon.
    for host in dict.fromkeys((constants['OVERFLIXTV_HOST'], 'www.overflix.living')):
        report['native_network'].append(probe(host, user_agent))
    report['apk_bytes_unchanged'] = hashlib.sha256(args.apk.read_bytes()).hexdigest() == before
    if not report['apk_bytes_unchanged']:
        raise RuntimeError('Audit changed the APK')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    transfer('Surgical resolver native audit', report)


if __name__ == '__main__':
    main()
