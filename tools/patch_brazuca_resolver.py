#!/usr/bin/env python3
"""Exact 45996397116 binary -> ONLY Brazuca resolver sources, no later patches."""
import argparse
import base64
import zlib
import ast
import difflib
import hashlib
import io
import json
import zipfile
from pathlib import Path
from apk_preservation import inventory, SIGNATURE

ROOT = Path(__file__).resolve().parent.parent
BASE_SHA = '33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67'
ENTRY = 'assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py'
PACKAGE = 'assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip'
MEMBER = 'plugin.video.BrazucaPlay.Matrix/default.py'
ALLOWED = {ENTRY, PACKAGE}
HELPERS = (ROOT/'android-build/brazuca-resolver/link_errors.py').read_text()
MESSAGE_FUNCTIONS = {'overflix_resolver', 'player_normal'} | {'resolver%d_episodes' % i for i in range(1, 6)}


def unpack(source):
    layers = []
    for _ in range(50):
        if not (source.startswith('#encoded by Kodi') or source.startswith("exec((_)(b'")):
            break
        values = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and isinstance(n.value, bytes)]
        if len(values) != 1:
            raise ValueError('Unexpected original encoding')
        node = values[0]
        lines = source.splitlines(keepends=True)
        start = sum(len(x) for x in lines[:node.lineno-1])+node.col_offset
        end = sum(len(x) for x in lines[:node.end_lineno-1])+node.end_col_offset
        layers.append((source[:start], source[end:]))
        source = zlib.decompress(base64.b64decode(node.value[::-1])).decode('utf-8')
    compile(source, '<original-decoded-resolver>', 'exec')
    return source, layers


def repack(source, layers):
    for before, after in reversed(layers):
        source = before+repr(base64.b64encode(zlib.compress(source.encode('utf-8'), 9))[::-1])+after
    return source


def sha(data):
    return hashlib.sha256(data).hexdigest()


def transform(source):
    if '_SmartedLinkError' in source:
        raise ValueError('Already patched or unknown resolver')
    tree = ast.parse(source)
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    get = functions['getMovieData']
    original = ast.get_source_segment(source, get)
    updated = original
    tls = "        if verify:\n            verify = ssl_verify if not node == 'xboxone' else False"
    if updated.count(tls) != 1:
        raise ValueError('Unknown original TLS contract')
    updated = updated.replace(tls, '        verify = ssl_verify', 1)
    # Remove the insecure recursive SSLError retry, preserve all request options.
    handlers = [n for n in ast.walk(get) if isinstance(n, ast.ExceptHandler) and n.type is not None and ast.unparse(n.type) in ('requests.exceptions.SSLError', 'Exception') and n.lineno > get.end_lineno - 8]
    if len(handlers) != 2:
        raise ValueError('Unknown original network error handlers')
    for node in handlers:
        old = ast.get_source_segment(source, node)
        replacement = 'except %s as %s:\n        raise _smarted_link_error(%s) from %s' % (ast.unparse(node.type), node.name, node.name, node.name)
        if updated.count(old) != 1:
            raise ValueError('Ambiguous network handler')
        updated = updated.replace(old, replacement, 1)
    for old, new in (
        ("        request.encoding = 'utf-8'", "        request.raise_for_status()\n        request.encoding = 'utf-8'"),
        ('            return request\n        else:', '            request.raise_for_status()\n            return request\n        else:'),
        ('        response = request.text', "        response = request.text\n        if not response.strip():\n            raise _SmartedLinkError('empty')"),
        ("                response = decoded_data['text']", "                response = decoded_data['text']\n                if not response.strip() and not head:\n                    raise _SmartedLinkError('empty')"),
    ):
        if updated.count(old) != 1:
            raise ValueError('Unknown original response contract: '+old)
        updated = updated.replace(old, new, 1)
    edits = [(get.lineno, get.end_lineno, original, updated)]
    changed_functions = ['getMovieData']
    # The content API wrapper must not swallow the classified transport error.
    if 'resolver_api' in functions:
        n = functions['resolver_api']
        old = ast.get_source_segment(source, n)
        handlers = [h for h in ast.walk(n) if isinstance(h, ast.ExceptHandler)]
        if len(handlers) != 1:
            raise ValueError('Unknown original content API error handler')
        handler = handlers[0]
        original_handler = ast.get_source_segment(source, handler)
        replacement = 'except Exception as error:\n' + ' ' * (handler.col_offset+4) + 'raise _smarted_link_error(error) from error'
        new = old.replace(original_handler, replacement, 1)
        edits.append((n.lineno, n.end_lineno, old, new))
        changed_functions.append('resolver_api')
    # Only the metadata resolver; source-selected hosts and provider inventory stay.
    if 'overflix_resolver' in functions:
        n = functions['overflix_resolver']
        old = ast.get_source_segment(source, n)
        new = old
        replacements = {
            'getMovieData(data["redirect"], url,': 'getMovieData(_smarted_link_url(data["redirect"], base_api), url,',
            '            return link_final': '            return _smarted_link_url(link_final)',
            '        idioma_escolhido = None': "        if not (tem_dublado or tem_legendado):\n            raise _SmartedLinkError('empty')\n        idioma_escolhido = None",
        }
        for a, b in replacements.items():
            if new.count(a) != 1:
                raise ValueError('Unknown original metadata resolver: '+a)
            new = new.replace(a, b, 1)
        edits.append((n.lineno, n.end_lineno, old, new))
        changed_functions.append(n.name)
    # Message literals ONLY: no changes to playback, dialogs, layout or routes.
    message_count = 0
    for name in sorted(functions):
        n = functions[name]
        old = ast.get_source_segment(source, n)
        existing = next((x for x in edits if x[0] == n.lineno), None)
        new = existing[3] if existing else old
        literals = [v for v in ast.walk(n) if isinstance(v, ast.Constant) and isinstance(v.value, str) and (('1.1.1.1' in v.value or 'warp' in v.value.lower()) and 'operador' in v.value.lower() or 'operadoras bloqueando' in v.value.lower() or '1.1.1.1 + warp' in v.value.lower())]
        for literal in literals:
            text = ast.get_source_segment(source, literal)
            if not new.count(text):
                raise ValueError('Original error message missing')
            new = new.replace(text, '_smarted_link_failure_message()', 1)
            message_count += 1
        if literals:
            if existing:
                edits.remove(existing)
            edits.append((n.lineno, n.end_lineno, old, new))
            if name not in changed_functions:
                changed_functions.append(name+' (error literal only)')
    if not message_count and 'overflix_resolver' in functions:
        raise ValueError('Original misleading message missing')
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1]+len(line))
    result = source
    for start, end, old, new in sorted(edits, reverse=True):
        a = offsets[start-1]
        b = a+len(old)
        if result[a:b] != old:
            raise ValueError('Unrelated source coordinates')
        result = result[:a]+new+result[b:]
    # Definitions only, inserted immediately before existing HTTP helper.
    anchor = offsets[get.lineno-1]
    result = result[:anchor]+HELPERS+'\n\n'+result[anchor:]
    compile(result, '<original-brazuca-resolver-candidate>', 'exec')
    # Full unaffected-function AST gate, in addition to coordinate-based edits.
    after = {n.name: n for n in ast.parse(result).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    allowed_names = {x.split(' ')[0] for x in changed_functions}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name not in allowed_names:
            if ast.dump(n) != ast.dump(after[n.name]):
                raise ValueError('Unrelated function changed: '+n.name)
    return result, {'functions': changed_functions, 'error_literals_replaced': message_count,
                    'all_other_source_bytes_preserved': True, 'no_endpoint_header_retry_timeout_changes': True}


def patch_raw(raw):
    source, layers = unpack(raw.decode())
    updated, details = transform(source)
    return repack(updated, layers).encode(), details, source, updated


def patch_package(raw):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as source, zipfile.ZipFile(out, 'w') as target:
        if len(source.namelist()) != len(set(source.namelist())):
            raise ValueError('Duplicate nested ZIP entries')
        patched, detail, before, after = patch_raw(source.read(MEMBER))
        target.comment = source.comment
        for info in source.infolist():
            target.writestr(info, patched if info.filename == MEMBER else source.read(info.filename))
    return out.getvalue(), detail, before, after


def compare(base, result, report_dir=None):
    with zipfile.ZipFile(base) as source, zipfile.ZipFile(result) as target:
        before, after = inventory(source), inventory(target)
        changed = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
        if set(changed) != ALLOWED:
            raise ValueError('Forbidden APK changes: '+repr(changed))
        expected, _, _, _ = patch_raw(source.read(ENTRY))
        if target.read(ENTRY) != expected:
            raise ValueError('Unexpected seed resolver payload')
        expected, _, _, _ = patch_package(source.read(PACKAGE))
        if target.read(PACKAGE) != expected:
            raise ValueError('Unexpected nested package payload')
        with zipfile.ZipFile(io.BytesIO(source.read(PACKAGE))) as a, zipfile.ZipFile(io.BytesIO(target.read(PACKAGE))) as b:
            inner_before, inner_after = inventory(a), inventory(b)
            inner_changed = sorted(k for k in inner_before.keys() | inner_after.keys() if inner_before.get(k) != inner_after.get(k))
            if inner_changed != [MEMBER]:
                raise ValueError('Unrelated addon ZIP files changed')
        rows = [{'path': k, 'before_sha256': before.get(k), 'after_sha256': after.get(k), 'identical': before.get(k) == after.get(k)} for k in sorted(before.keys() | after.keys())]
    result = {'base_sha256': BASE_SHA, 'base_build': 45996397116, 'changed': changed,
              'nested_zip_changed': inner_changed, 'preserved_entries': sum(x['identical'] for x in rows),
              'dex_libraries_vast_admob_manifest_resources_skin_startup_identical': True,
              'no_other_runtime_file_changes': True, 'entry_count': len(rows)}
    if report_dir:
        (report_dir/'all-entries.json').write_text(json.dumps(rows, indent=2)+'\n')
    return result


def build(base, out, report):
    raw = base.read_bytes()
    if sha(raw) != BASE_SHA:
        raise ValueError('Wrong reference APK; build refused')
    report.parent.mkdir(parents=True, exist_ok=True)
    original = report.parent/'reference-original.apk'
    if original.exists() and sha(original.read_bytes()) != BASE_SHA:
        raise ValueError('Original backup mismatch')
    if not original.exists():
        original.write_bytes(raw)
        original.chmod(0o444)
    details = {}
    with zipfile.ZipFile(base) as source, zipfile.ZipFile(out, 'w') as target:
        target.comment = source.comment
        for info in source.infolist():
            if SIGNATURE.fullmatch(info.filename):
                continue
            data = source.read(info.filename)
            if info.filename in ALLOWED:
                data, detail, before, after = (patch_raw(data) if info.filename == ENTRY else patch_package(data))
                details[info.filename] = detail
                label = 'seed' if info.filename == ENTRY else 'package'
                (report.parent/(label+'-resolver.diff')).write_text(''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='reference/'+label, tofile='candidate/'+label)))
            target.writestr(info, data)
    result = compare(base, out, report.parent)
    result['source_changes'] = details
    result['original_backup_sha256'] = sha(original.read_bytes())
    report.write_text(json.dumps(result, indent=2)+'\n')
    print('::notice title=Brazuca resolver source audit::'+json.dumps(result))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('base', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    build(args.base, args.out, args.report)
