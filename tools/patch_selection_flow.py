#!/usr/bin/env python3
"""Pinned recovered APK -> selection hooks; preserve original engine/DEX/resources."""
import argparse
import ast
import difflib
import hashlib
import io
import json
import zipfile
from pathlib import Path
from apk_preservation import inventory, SIGNATURE
from patch_brazuca_resolver import ENTRY, PACKAGE, MEMBER, unpack, repack
from patch_vast_session_cleanup import BASE_SHA, patch_source, manifest_components

ROOT = Path(__file__).resolve().parent.parent
PREFIX = 'assets/addons/service.smarted.bootstrap/'
SMART = PREFIX + 'smart_ads.py'
AO = PREFIX + 'ao_vivo.py'
REPAIR = PREFIX + 'repair.py'
PROVIDER_SHA = 'f938c3848f4d95e0a131faf7b22c5263604ec92ec363d86800da2bb6d5df9b42'
ADDED = {PREFIX + n for n in ('selection_vast.py','selection-providers.zip','selection-providers.json')}
ALLOWED = {ENTRY, PACKAGE, SMART, AO, REPAIR, 'AndroidManifest.xml'} | ADDED


def sha(data):
    return hashlib.sha256(data).hexdigest()


def provider(source):
    if '_smarted_selection_vast' in source:
        raise ValueError('Already patched')
    tree = ast.parse(source)
    owners = {n.name:n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('playlist','player_normal')}
    assert set(owners) == {'playlist','player_normal'}
    lines = source.splitlines(True)
    edits = []
    counts = {}
    for name, node in owners.items():
        calls = [c for c in ast.walk(node) if isinstance(c,ast.Call) and (ast.unparse(c.func).endswith('.play') or ast.unparse(c.func).endswith('.setResolvedUrl'))]
        counts[name] = len(calls)
        for c in calls:
            old = ast.get_source_segment(source,c)
            func = ast.get_source_segment(source,c.func)
            assert old.startswith(func+'(')
            args = old[len(func)+1:-1]
            replacement = '_smarted_selection_vast.handoff(_smarted_selection, '+func+', '+args
            if name == 'player_normal':
                replacement += ', _smarted_repeat=is_livechannel'
            replacement += ')'
            start = sum(map(len, lines[:c.lineno-1])) + c.col_offset
            edits.append((start, start+len(old), replacement))
        first = node.body[0]
        start = sum(map(len,lines[:first.lineno-1]))
        setup = """    # Selection identity is independent of media URL and native callbacks.
    import sys as _smarted_sys
    import xbmcvfs as _smarted_vfs
    _smarted_bootstrap = _smarted_vfs.translatePath('special://xbmc/addons/service.smarted.bootstrap')
    if _smarted_bootstrap not in _smarted_sys.path:
        _smarted_sys.path.insert(0, _smarted_bootstrap)
    import selection_vast as _smarted_selection_vast
    _smarted_selection = _smarted_selection_vast.begin()
"""
        edits.append((start,start,setup))
    assert counts == {'playlist':3, 'player_normal':6}, counts
    after = source
    for a,b,new in sorted(edits,reverse=True):
        after = after[:a]+new+after[b:]
    compile(after,'<selection-provider>','exec')
    olddefs = {n.name:ast.dump(n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    newdefs = {n.name:ast.dump(n) for n in ast.parse(after).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    assert all(olddefs[n] == newdefs[n] for n in olddefs if n not in owners)
    return after, counts


def smart(source):
    result = patch_source(source)  # Retain the previous cleanup improvements.
    anchor = '    def _talvez_mostrar(self):\n'
    assert result.count(anchor) == 1
    result = result.replace(anchor, anchor + '''        # Explicit resolver handoffs now own VAST opportunities. AVStarted,
        # Ended, reconnect and automatic return are NOT new selections.
        if usar_vast():
            import selection_vast
            if selection_vast.content_active():
                self._vigiar_imagem(self._caminho())
            return
''')
    anchor = '    global _monitor\n'
    assert result.count(anchor) == 1
    result = result.replace(anchor, anchor + '''    try:
        import selection_vast
        selection_vast.install_provider()
    except Exception as error:
        if log:
            log('[SmartAds] selection provider upgrade failed: %s' % type(error).__name__)
''')
    compile(result,'<selection-monitor>','exec')
    return result


def ao(source):
    anchor = "    try:\n        if _vigia is None:"
    assert source.count(anchor) == 1
    result = source.replace(anchor, '    import selection_vast\n    alvo = selection_vast.resume_route(alvo)\n'+anchor)
    anchor = "def _vigia_selo(player):\n"
    assert result.count(anchor) == 1
    result = result.replace(anchor, anchor + '    import selection_vast\n')
    anchor = "getattr(player, '_volta_vast_chave', None))"
    assert result.count(anchor) == 1
    result = result.replace(anchor, "getattr(player, '_volta_vast_chave', None), selection_vast.identity())")
    anchor = "        return acao()"
    assert result.count(anchor) == 1
    result = result.replace(anchor, "        import selection_vast\n        return selection_vast.owned_action(vigia.selo[-1], acao)")
    anchor = "            xbmc.executebuiltin('PlayMedia(\"%s\")' % alvo.replace('\"', '%22'))"
    assert result.count(anchor) == 2
    # The second invocation is the original token-aware image watcher branch.
    offset = result.rindex(anchor)
    guarded = "            return selection_vast.owned_action(_vigia.selo[-1], lambda: (xbmc.executebuiltin('PlayMedia(\"%s\")' % alvo.replace('\"', '%22')), True)[1])"
    result = result[:offset] + result[offset:].replace(anchor, guarded, 1)
    compile(result,'<selection-live-reconnect>','exec')
    return result


def repair(source):
    anchor = '        shutil.move(temporario, target)\n'
    assert source.count(anchor) == 1
    result = source.replace(anchor, anchor + "        if addon_id == BRAZUCA_ID:\n            import selection_vast\n            selection_vast.install_provider()\n")
    compile(result,'<selection-repair>','exec')
    return result


def replacements(z):
    raw = z.read(ENTRY)
    assert sha(raw) == PROVIDER_SHA
    source, layers = unpack(raw.decode())
    updated, counts = provider(source)
    packed = repack(updated,layers).encode()
    nested = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(z.read(PACKAGE))) as a, zipfile.ZipFile(nested,'w') as b:
        nested_raw = a.read(MEMBER)
        assert sha(nested_raw) == 'e59e2e774fd7a81f6b264e276903c6a91c6175202789c560a69c005ac7b9979e'
        nested_source, nested_layers = unpack(nested_raw.decode())
        nested_updated, nested_counts = provider(nested_source)
        nested_packed = repack(nested_updated, nested_layers).encode()
        b.comment = a.comment
        for info in a.infolist():
            b.writestr(info, nested_packed if info.filename == MEMBER else a.read(info.filename))
    upgrades = {sha(raw):packed, sha(nested_raw):nested_packed}
    upgrade_manifest = {k:sha(v) for k,v in upgrades.items()}
    upgrade_zip = io.BytesIO()
    with zipfile.ZipFile(upgrade_zip,'w') as bundle:
        for key,data in sorted(upgrades.items()):
            info = zipfile.ZipInfo(key+'.py', (2020,1,1,0,0,0))
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info,data)
    manifest, gates = manifest_components(z.read('AndroidManifest.xml'),True)
    payload = {ENTRY:packed, PACKAGE:nested.getvalue(), SMART:smart(z.read(SMART).decode()).encode(),
               AO:ao(z.read(AO).decode()).encode(), REPAIR:repair(z.read(REPAIR).decode()).encode(), 'AndroidManifest.xml':manifest,
               PREFIX+'selection_vast.py':(ROOT/'android-build/selection-flow/selection_vast.py').read_bytes(),
               PREFIX+'selection-providers.zip':upgrade_zip.getvalue(), PREFIX+'selection-providers.json':(json.dumps(upgrade_manifest,sort_keys=True)+'\n').encode()}
    return payload, {'owners':counts, 'provider_raw_before':sha(raw), 'provider_raw_after':sha(packed), 'upgrade_variants':upgrade_manifest, 'nested_owners':nested_counts, 'admob_components_disabled':gates}, (source,updated)


def compare(base, candidate, out):
    assert sha(Path(base).read_bytes()) == BASE_SHA
    out = Path(out); out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(base) as a, zipfile.ZipFile(candidate) as b:
        expected, details, _ = replacements(a)
        before, after = inventory(a), inventory(b)
        changed = sorted(p for p in before.keys()|after.keys() if before.get(p)!=after.get(p))
        assert set(changed)==ALLOWED, changed
        assert all(b.read(p)==data for p,data in expected.items())
        _, gates = manifest_components(b.read('AndroidManifest.xml'))
        assert all(not r['enabled_before'] for r in gates.values())
        report = dict(base_apk_sha256=BASE_SHA,apk_sha256=sha(Path(candidate).read_bytes()), changed=changed,
                      preserved_entries=sum(before.get(p)==after.get(p) for p in before), added=sorted(ADDED),
                      all_dex_byte_identical=all(before[p]==after[p] for p in before if p.endswith('.dex')),
                      engine_tracking_bytes_identical=all(before[PREFIX+p]==after[PREFIX+p] for p in ('ads_vast.py','ads_regra.py','vast_live.py','ad_return.py','live_return.py')),
                      native_ad_cycles_tested=False, physical_device_tested=False, real_inventory_tested=False, **details)
        (out/'all-entries.json').write_text(json.dumps([dict(path=p,before=before.get(p),after=after.get(p)) for p in sorted(before.keys()|after.keys())],indent=2)+'\n')
    (out/'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def build(base, candidate, out):
    assert sha(Path(base).read_bytes()) == BASE_SHA
    out = Path(out); out.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(base) as a:
        payload, details, (before,after) = replacements(a)
        (out/'provider.py.diff').write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='base/provider',tofile='candidate/provider')))
        for p in (SMART,AO,REPAIR):
            (out/(p.rsplit('/',1)[-1]+'.diff')).write_text(''.join(difflib.unified_diff(a.read(p).decode().splitlines(True),payload[p].decode().splitlines(True),fromfile='base/'+p,tofile='candidate/'+p)))
        (out/'manifest-admob-gates.json').write_text(json.dumps(details['admob_components_disabled'],indent=2)+'\n')
        with zipfile.ZipFile(candidate,'w') as b:
            b.comment = a.comment
            for info in a.infolist():
                if not SIGNATURE.fullmatch(info.filename):
                    b.writestr(info,payload.get(info.filename,a.read(info.filename)))
            for p in sorted(ADDED):
                b.writestr(p,payload[p])
    with zipfile.ZipFile(base) as a, zipfile.ZipFile(candidate) as b:
        with zipfile.ZipFile(io.BytesIO(a.read(PACKAGE))) as x, zipfile.ZipFile(io.BytesIO(b.read(PACKAGE))) as y:
            original,_ = unpack(x.read(MEMBER).decode()); updated,_ = unpack(y.read(MEMBER).decode())
            (out/'provider-package.py.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),updated.splitlines(True),fromfile='base/provider-package',tofile='candidate/provider-package')))
    return compare(base,candidate,out)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('out');p.add_argument('--compare',action='store_true');a=p.parse_args()
    print(json.dumps(compare(a.base,a.output,a.out) if a.compare else build(a.base,a.output,a.out),indent=2))
