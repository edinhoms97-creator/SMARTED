#!/usr/bin/env python3
"""Surgical patch of recovered 1757ac89 APK: monitor cleanup + AdMob entry gates.
No engine/helper/DEX/resource rebuild. Original binary XML is edited in place
at component enabled attributes only; SDK classes and all other entries remain.
"""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path
import struct
import zipfile
from apk_preservation import SIGNATURE, inventory

BASE_SHA = '1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
SOURCE_SHA = '7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36'
ENTRY = 'assets/addons/service.smarted.bootstrap/smart_ads.py'
DISABLED = {
    'smartedtv.full.AppOpenActivity', 'smartedtv.full.PreRollActivity',
    'com.google.android.gms.ads.MobileAdsInitProvider',
    'com.google.android.gms.ads.AdService', 'com.google.android.gms.ads.AdActivity',
    'com.google.android.gms.ads.OutOfContextTestingActivity',
    'com.google.android.gms.ads.NotificationHandlerActivity',
}
CYCLE = '''    def _ciclo_vast(self, atividade, log, caminho_inicial='', token=None):
        with self._vast_lock:
            # A delayed worker may not acquire or release a newer opportunity.
            if token is not None and (token is not self._vast_token or not self._em_vast):
                return False
            if token is None:
                if self._em_vast:
                    return False
                token = object()
                self._vast_token = token
            self._em_vast = True
            disparou = False
            try:
                disparou = abrir_anuncio(atividade, log)
                if disparou:
                    try:
                        self._volta_vast_chave = _normalizar_caminho_chave(caminho_inicial)
                    except Exception:
                        # Keep the captured content identity, not a wildcard
                        # that could suppress a different movie/channel.
                        self._volta_vast_chave = str(caminho_inicial or '').split('|', 1)[0].strip()
                    self._ate_ignorar_volta_vast = time.monotonic() + 18.0
                    self._garantir_player_tela_cheia()
                    try:
                        ads_regra.concluir_anuncio()
                    except Exception:
                        pass
                else:
                    try:
                        ads_regra.cancelar_anuncio()
                    except Exception:
                        pass
            except Exception:
                # Same existing failure bookkeeping, not a completion pixel.
                try:
                    ads_regra.cancelar_anuncio()
                except Exception:
                    pass
                raise
            finally:
                # Every terminal path releases only its own session. No timer
                # clears a live worker and no stale callback clears a new one.
                if token is self._vast_token:
                    self._em_vast = False
            alvo_vigia = self._caminho() or caminho_inicial
            if alvo_vigia and token is self._vast_token:
                self._vigiar_imagem(alvo_vigia)
            return disparou
'''
DISPATCH = '''            if android():
                # Reuse the existing lock without ever blocking Kodi callbacks.
                if not self._vast_lock.acquire(False):
                    return False
                try:
                    if self._em_vast:
                        return False
                    token = object()
                    self._vast_token = token
                    self._em_vast = True
                finally:
                    self._vast_lock.release()
                try:
                    threading.Thread(
                        target=self._ciclo_vast,
                        args=(atividade, log, caminho_atual, token),
                        name='smarted-vast-preroll',
                        daemon=True,
                    ).start()
                except Exception:
                    with self._vast_lock:
                        if token is self._vast_token:
                            self._em_vast = False
                    # Original mostrar_preroll(False) cancels the reservation;
                    # only the next real content selection may try again.
                    return False
                return True
'''


def patch_source(source):
    if hashlib.sha256(source.encode()).hexdigest() != SOURCE_SHA:
        raise ValueError('Not the exact recovered smart_ads.py')
    tree = ast.parse(source)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'MonitorPreRoll')
    cycle = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '_ciclo_vast')
    lines = source.splitlines(True)
    result = ''.join(lines[:cycle.lineno-1]) + CYCLE + ''.join(lines[cycle.end_lineno:])
    old = '''            if android():
                if self._em_vast:
                    return False
                self._em_vast = True
                threading.Thread(
                    target=self._ciclo_vast,
                    args=(atividade, log, caminho_atual),
                    name='smarted-vast-preroll',
                    daemon=True,
                ).start()
                return True
'''
    if result.count(old) != 1:
        raise ValueError('Dispatcher differs from reviewed original')
    result = result.replace(old, DISPATCH, 1)
    old_init = '        self._vast_lock = threading.Lock()\n'
    if result.count(old_init) != 1:
        raise ValueError('Monitor init differs')
    result = result.replace(old_init, old_init+'        self._vast_token = None\n', 1)
    compile(result, '<session-cleanup-candidate>', 'exec')
    before, after = ast.parse(source), ast.parse(result)
    allowed = {'__init__', '_ciclo_vast', '_disparar'}
    def frozen(tree):
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name == 'MonitorPreRoll':
                node.body = [n for n in node.body if not (isinstance(n, ast.FunctionDef) and n.name in allowed)]
        return ast.dump(tree, include_attributes=False)
    if frozen(before) != frozen(after):
        raise ValueError('Unrelated smart_ads functions changed')
    return result


def strings(pool):
    _, header, size, count, styles, flags, start, style_start = struct.unpack_from('<HHIIIIII', pool)
    utf8 = bool(flags & 0x100)
    def length(pos, wide=False):
        if wide:
            n = struct.unpack_from('<H', pool, pos)[0];pos += 2
            if n & 0x8000:
                n = ((n & 0x7fff) << 16) | struct.unpack_from('<H', pool, pos)[0];pos += 2
        else:
            n = pool[pos];pos += 1
            if n & 0x80:
                n = ((n & 0x7f) << 8) | pool[pos];pos += 1
        return n, pos
    result = []
    for i in range(count):
        p = start + struct.unpack_from('<I', pool, header + i*4)[0]
        n, p = length(p, not utf8)
        if utf8:
            n, p = length(p)
        result.append(pool[p:p+n*(1 if utf8 else 2)].decode('utf-8' if utf8 else 'utf-16le'))
    return result


def manifest_components(data, disable=False):
    if struct.unpack_from('<H', data)[0] != 3:
        raise ValueError('Not binary Android XML')
    chunks = [];names = None;resource_ids = [];records = {}
    pos = struct.unpack_from('<H', data, 2)[0]
    while pos < len(data):
        kind, header, size = struct.unpack_from('<HHI', data, pos)
        if size < header or pos+size > len(data):
            raise ValueError('Invalid XML chunk')
        chunk = bytearray(data[pos:pos+size]);pos += size
        if kind == 1:
            names = strings(chunk)
        elif kind == 0x180:
            resource_ids = list(struct.unpack_from('<'+'I'*((size-header)//4), chunk, header))
        elif kind == 0x102:
            tag = names[struct.unpack_from('<I', chunk, 20)[0]]
            attr_start, attr_size, count = struct.unpack_from('<HHH', chunk, 24)
            if attr_size != 20:
                raise ValueError('Unexpected manifest attribute format')
            start = 16+attr_start
            attrs = [bytes(chunk[start+i*20:start+(i+1)*20]) for i in range(count)]
            decoded = {}
            for a in attrs:
                ns, key, raw, typed_size, zero, typ, value = struct.unpack('<IIIHBBI', a)
                decoded[names[key]] = names[value] if typ == 3 else value
            name = decoded.get('name')
            if tag in ('activity', 'provider', 'service') and name in DISABLED:
                records[name] = {'tag': tag, 'enabled_before': decoded.get('enabled', True)}
                if disable:
                    idx = names.index('enabled');ns = names.index('http://schemas.android.com/apk/res/android')
                    if idx >= len(resource_ids) or resource_ids[idx] != 0x0101000e:
                        raise ValueError('enabled resource ID differs')
                    attr = struct.pack('<IIIHBBI', ns, idx, 0xffffffff, 8, 0, 0x12, 0)
                    old = next((i for i,a in enumerate(attrs) if struct.unpack_from('<I', a, 4)[0] == idx), None)
                    if old is not None:
                        attrs[old] = attr
                    else:
                        # Keep compiled Android attribute resource-ID ordering.
                        insert = next((i for i,a in enumerate(attrs) if resource_ids[struct.unpack_from('<I',a,4)[0]] > 0x0101000e), len(attrs))
                        attrs.insert(insert, attr)
                        for off in (30, 32, 34):
                            n = struct.unpack_from('<H', chunk, off)[0]
                            if n and n > insert:struct.pack_into('<H', chunk, off, n+1)
                    tail = bytes(chunk[start+count*20:])
                    chunk = chunk[:start]+b''.join(attrs)+tail
                    struct.pack_into('<H', chunk, 28, len(attrs))
                    struct.pack_into('<I', chunk, 4, len(chunk))
                    records[name]['enabled_after'] = False
        chunks.append(bytes(chunk))
    if set(records) != DISABLED:
        raise ValueError('Expected original AdMob components missing: '+str(DISABLED-set(records)))
    output = bytearray(data[:8]+b''.join(chunks))
    struct.pack_into('<I', output, 4, len(output))
    return bytes(output), records


def compare(base, candidate, out):
    with zipfile.ZipFile(base) as a, zipfile.ZipFile(candidate) as b:
        before, after = inventory(a), inventory(b)
        changed = sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))
        if changed != sorted([ENTRY, 'AndroidManifest.xml']):
            raise ValueError('Unexpected payload changes: '+str(changed))
        assert b.read(ENTRY).decode() == patch_source(a.read(ENTRY).decode())
        expected, gates = manifest_components(a.read('AndroidManifest.xml'), True)
        assert b.read('AndroidManifest.xml') == expected
        _, enabled = manifest_components(expected)
        assert all(not r['enabled_before'] for r in enabled.values())
        protected = json.loads(Path('docs/evidence/universal-ad-routing/audit.json').read_text())['protected']
        preserved = {p: {'before_sha256':before[p], 'after_sha256':after[p], 'identical':before[p]==after[p]} for p in protected}
        assert all(r['identical'] for p,r in preserved.items() if p != ENTRY)
        report = {'base_apk_sha256':BASE_SHA, 'apk_sha256':hashlib.sha256(Path(candidate).read_bytes()).hexdigest(),
                  'changed':changed, 'preserved_entries':len(before)-2, 'protected':preserved,
                  'admob_components_disabled':gates, 'all_dex_byte_identical':all(before[p]==after[p] for p in before if p.endswith('.dex')),
                  'engine_tracking_player_helpers_unchanged':True, 'native_ad_cycles_tested':False,
                  'physical_device_tested':False, 'real_inventory_tested':False}
    Path(out,'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


def build(base, output, out):
    if hashlib.sha256(Path(base).read_bytes()).hexdigest() != BASE_SHA:
        raise ValueError('Wrong recovered APK SHA-256')
    out=Path(out);out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(base) as src:
        original=src.read(ENTRY).decode();patched=patch_source(original)
        manifest,gates=manifest_components(src.read('AndroidManifest.xml'),True)
        (out/'smart_ads.py.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),patched.splitlines(True),fromfile='base/'+ENTRY,tofile='candidate/'+ENTRY)))
        (out/'manifest-admob-gates.json').write_text(json.dumps(gates,indent=2)+'\n')
        with zipfile.ZipFile(output,'w') as dst:
            dst.comment=src.comment
            for info in src.infolist():
                if SIGNATURE.fullmatch(info.filename):continue
                data=patched.encode() if info.filename==ENTRY else manifest if info.filename=='AndroidManifest.xml' else src.read(info.filename)
                dst.writestr(info,data)
    return compare(base,output,out)


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('out');p.add_argument('--compare',action='store_true');a=p.parse_args()
    print(json.dumps(compare(a.base,a.output,a.out) if a.compare else build(a.base,a.output,a.out),indent=2))
