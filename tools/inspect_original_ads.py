#!/usr/bin/env python3
"""Read-only inventory of ad integration candidates in the pinned Dropbox APK.

Prints paths and marker presence, never file contents or credentials.  The APK
is not extracted or modified. Intended for the Android CI runner.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

MARKERS = (b'admob', b'google.android.gms.ads', b'vast.yomeno', b'vastadtaguri',
           b'vast', b'clickadilla', b'smartedtv')


def inventory(path):
    top = Counter()
    candidates = []
    dex = []
    interesting_names = []
    with zipfile.ZipFile(path) as archive:
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            name = entry.filename
            top['/'.join(name.split('/')[:3])] += 1
            if re.search(r'(smarted|userdata|admob|vast|startup)', name, re.I):
                interesting_names.append(name)
            if entry.file_size > 8 * 1024 * 1024:
                continue
            if not re.search(r'\.(?:py|js|json|xml|html|properties|txt|dex)$', name, re.I):
                continue
            data = archive.read(entry).lower()
            hits = [marker.decode() for marker in MARKERS if marker in data]
            if hits:
                if name.endswith('.dex'):
                    dex.append([name, hits])
                elif any(h != 'smartedtv' for h in hits):
                    candidates.append([name, hits])
    return {'top': top.most_common(30), 'interesting_names': interesting_names[:200],
            'candidates': candidates[:200], 'dex': dex}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('path', type=Path)
    parser.add_argument('--structure', action='store_true')
    parser.add_argument('--manifest', type=Path)
    parser.add_argument('--keys', action='store_true')
    parser.add_argument('--integration', action='store_true')
    parser.add_argument('--lifecycle', action='store_true')
    args = parser.parse_args()
    if args.manifest:
        root = ET.parse(args.manifest).getroot()
        android = '{http://schemas.android.com/apk/res/android}'
        app = root.find('application')
        components = []
        for element in app:
            name = element.get(android + 'name', '')
            if (element.tag == 'provider' or (element.tag in ('activity', 'service', 'receiver') and any(
                    term in name.lower() for term in ('ads', 'admob', 'advert', 'mobileads')))):
                components.append({'type': element.tag, 'name': name,
                                   'enabled': element.get(android + 'enabled'),
                                   'exported': element.get(android + 'exported'),
                                   'initializers': [child.get(android + 'name') for child in element.findall('meta-data')]})
        print('::notice title=Android ad components::' + json.dumps(components))
        return
    if args.lifecycle:
        class Redact(ast.NodeTransformer):
            def visit_Constant(self, node):
                if isinstance(node.value, (str, bytes)):
                    return ast.copy_location(ast.Constant(value='REDACTED'), node)
                return node
        selected = {
            'smart_ads.py': ('iniciar_monitor', '_disparar', '_ciclo_vast',
                             'onAVStarted', 'onPlayBackStarted', 'onPlayBackStopped',
                             'abertura_depois_do_boot', 'mostrar_preroll', 'mostrar_abertura', 'abrir_anuncio', 'usar_vast'),
            'service.py': ('main',),
        }
        with zipfile.ZipFile(args.path) as archive:
            for name, names in selected.items():
                tree = ast.parse(archive.read('assets/addons/service.smarted.bootstrap/' + name).decode('utf-8-sig'))
                for fn in ast.walk(tree):
                    if isinstance(fn, ast.FunctionDef) and fn.name in names:
                        text = ast.unparse(Redact().visit(fn))
                        if len(text) > 3600:
                            text = text[:3600] + '\nTRUNCADO'
                        message = text.replace('%', '%25').replace('\n', '%0A').replace('\r', '%0D')
                        print('::notice title=Python lifecycle ' + name + ' ' + fn.name + '::' + message)
        return
    if args.integration:
        result = []
        with zipfile.ZipFile(args.path) as archive:
            prefix = 'assets/addons/service.smarted.bootstrap/'
            for entry in archive.infolist():
                if not (entry.filename.startswith(prefix) and entry.filename.endswith('.py') and entry.file_size < 1024 * 1024):
                    continue
                try:
                    tree = ast.parse(archive.read(entry).decode('utf-8-sig'))
                except (SyntaxError, UnicodeDecodeError):
                    continue
                for node in ast.walk(tree):
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    targets = set()
                    for call in ast.walk(node):
                        if not isinstance(call, ast.Call):
                            continue
                        if any(isinstance(part, (ast.Call, ast.Constant, ast.Subscript)) for part in ast.walk(call.func)):
                            continue
                        try:
                            target = ast.unparse(call.func)
                        except Exception:
                            continue
                        if any(token in target.lower() for token in ('smart_ads.', 'admob', 'ads_vast.', 'selecionar_motor_anuncio', 'tocar_anuncio', 'usar_vast')):
                            targets.add(target)
                    if targets:
                        result.append([entry.filename.removeprefix(prefix), node.name, sorted(targets)])
        print('::notice title=Bootstrap ad integration::' + json.dumps(result, ensure_ascii=True).replace('%', '%25')[:12000])
        return
    if args.keys:
        with zipfile.ZipFile(args.path) as archive:
            src = archive.read('assets/addons/service.smarted.bootstrap/ads_vast.py').decode('utf-8-sig')
        tree = ast.parse(src)
        result = {}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in ('exibir', 'reproduzir', 'exibir_e_devolver', '_candidatos_restauracao'):
                values = set()
                for item in ast.walk(node):
                    if isinstance(item, ast.Subscript) and isinstance(item.slice, ast.Constant) and isinstance(item.slice.value, str):
                        values.add(item.slice.value)
                    if isinstance(item, ast.Call) and isinstance(item.func, ast.Attribute) and item.func.attr == 'get' and item.args and isinstance(item.args[0], ast.Constant) and isinstance(item.args[0].value, str):
                        values.add(item.args[0].value)
                    if isinstance(item, ast.Dict):
                        values.update(key.value for key in item.keys if isinstance(key, ast.Constant) and isinstance(key.value, str))
                result[node.name] = sorted(values)
        print('::notice title=VAST receipt keys::' + json.dumps(result))
        return
    if args.structure:
        class Redact(ast.NodeTransformer):
            def visit_Constant(self, node):
                if isinstance(node.value, (str, bytes)):
                    value = node.value
                    allowed = {'eventos', 'impressao', 'impressoes', 'impressions', 'url', 'media', 'duracao', 'sucesso', 'iniciado', 'erro', 'motivo', 'concluido', 'admob', 'vast', 'caminho', 'plugin_path', 'url_real', 'posicao', 'ao_vivo'}
                    if not isinstance(value, str) or value not in allowed:
                        return ast.copy_location(ast.Constant(value="REDACTED"), node)
                return node

        with zipfile.ZipFile(args.path) as archive:
            prefix = 'assets/addons/service.smarted.bootstrap/'
            selected = {'ads_vast.py': ('tag_configurada', 'escolher_anuncio', 'disparar', 'reproduzir', 'exibir'),
                        'smart_ads.py': ('motor_anuncio', 'tocar_anuncio', 'tocar_anuncio_de_video'),
                        'variante.py': ('selecionar_motor_anuncio',)}
            for name, names in selected.items():
                tree = ast.parse(archive.read(prefix + name).decode('utf-8-sig'))
                for node in tree.body:
                    if isinstance(node, ast.FunctionDef) and node.name in names:
                        text = ast.unparse(Redact().visit(node))
                        message = text[:12000].replace('%', '%25').replace('\n', '%0A').replace('\r', '%0D')
                        print('::notice title=Function ' + name + ' ' + node.name + '::' + message)
        return
    data = inventory(args.path)
    for key, value in data.items():
        # GitHub Actions annotations expose the inventory without transferring
        # the 263 MB APK or including the contents of potentially private files.
        message = json.dumps(value, ensure_ascii=True).replace('%', '%25').replace('\n', '%0A').replace('\r', '%0D')
        for i in range(0, len(message), 3000):
            print('::notice title=Original APK ' + key + '::' + message[i:i + 3000])


if __name__ == '__main__':
    main()
