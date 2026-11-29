#!/usr/bin/env python3
"""Inventory ad entry points in a pinned APK; evidence is static, not runtime.

Only class names, method names, file paths and aggregate counts are emitted.
It cannot resolve reflection, native code, virtual dispatch or downloaded code.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import zipfile

from androguard.core.dex import DEX
from loguru import logger
logger.remove()

ADS = ('Lcom/google/android/gms/ads/', 'Lcom/google/android/gms/internal/ads/')
APP = ('Lsmartedtv/', 'Lorg/xbmc/')
FOCUS = ('Lsmartedtv/full/AdTela;', 'Lsmartedtv/full/AtualizaActivity;',
         'Lsmartedtv/full/SmartAds;', 'Lsmartedtv/full/AppOpenActivity',
         'Lsmartedtv/full/PreRollActivity', 'Lcom/google/android/gms/ads/MobileAdsInitProvider;',
         'Lcom/google/android/gms/ads/AdService;', 'Lcom/google/android/gms/ads/AdActivity;')
INVOKE = re.compile(r'(L[^\s,]+;)->([^\s(]+)\(')
TEXT = re.compile(rb'admob|google\.android\.gms\.ads|smartads|smart_ads|ads_vast', re.I)


def audit(path):
    out = {'dex_files': [], 'native_focus_methods': [], 'native_focus_callers': [],
           'app_to_gma': [], 'other_library_to_gma': [], 'google_non_ads_to_gma': [],
           'dynamic_loading_app': [], 'text_marker_files': [], 'native_marker_files': [],
           'python_dispatch': [], 'limitations': [
               'Call sites are static references, not an execution trace; dead code may be included.',
               'Reflection, JNI, virtual callbacks, remote modules, web content and dynamic code are not resolved.',
               'Provider framework invocation is implicit and is not a DEX call site.',
               'No absence-of-network, initialization, or ART behavior can be inferred.']}
    counts = Counter()
    with zipfile.ZipFile(path) as apk:
        for entry in apk.infolist():
            name = entry.filename
            if re.fullmatch(r'classes(?:\d+)?\.dex', name):
                out['dex_files'].append(name)
                dex = DEX(apk.read(entry))
                for cls in dex.get_classes():
                    owner = cls.get_name()
                    if owner.startswith(ADS):
                        counts['gma_classes'] += 1
                    for method in cls.get_methods():
                        code = method.get_code()
                        if not code:
                            continue
                        src = owner + '->' + method.get_name() + method.get_descriptor().replace(' ', '')
                        focus = owner.startswith(FOCUS)
                        calls = []
                        for insn in code.get_bc().get_instructions():
                            if not insn.get_name().startswith('invoke-'):
                                continue
                            match = INVOKE.search(insn.get_output())
                            if not match:
                                continue
                            target, called = match.groups()
                            label = target + '->' + called
                            if focus:
                                if target.startswith(('Lsmartedtv/', 'Lcom/google/android/gms/ads/',
                                                      'Lcom/google/android/gms/internal/ads/',
                                                      'Landroid/app/', 'Landroid/content/', 'Landroid/os/')):
                                    calls.append(label)
                            if target.startswith(FOCUS) and target != owner:
                                out['native_focus_callers'].append([src, label])
                            if target.startswith(ADS) and not owner.startswith(ADS):
                                if owner.startswith(APP):
                                    bucket = 'app_to_gma'
                                elif owner.startswith('Lcom/google/'):
                                    bucket = 'google_non_ads_to_gma'
                                else:
                                    bucket = 'other_library_to_gma'
                                out[bucket].append([src, label])
                            if owner.startswith(APP) and (target.startswith(('Ljava/lang/reflect/', 'Ldalvik/system/')) or
                                                           (target == 'Ljava/lang/Class;' and called in ('forName', 'getMethod', 'getDeclaredMethod'))):
                                out['dynamic_loading_app'].append([src, label])
                        if focus:
                            out['native_focus_methods'].append([src, sorted(set(calls))])
                del dex
            elif not entry.is_dir() and entry.file_size <= 8 * 1024 * 1024 and name.lower().endswith(('.py', '.js', '.java', '.kt', '.xml', '.html')):
                data = apk.read(entry)
                if TEXT.search(data):
                    out['text_marker_files'].append(name)
                if name.startswith('assets/addons/service.smarted.bootstrap/') and name.endswith('.py'):
                    try:
                        tree = ast.parse(data.decode('utf-8-sig'))
                    except (SyntaxError, UnicodeError):
                        continue
                    for fn in ast.walk(tree):
                        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            continue
                        calls = set()
                        for node in ast.walk(fn):
                            if not isinstance(node, ast.Call) or any(isinstance(x, (ast.Call, ast.Constant, ast.Subscript)) for x in ast.walk(node.func)):
                                continue
                            value = ast.unparse(node.func)
                            if re.search(r'smart_ads|ads_vast|admob|anuncio|executebuiltin|usar_vast|selecionar_motor', value, re.I):
                                calls.add(value)
                        if calls:
                            out['python_dispatch'].append([name.rsplit('/', 1)[-1], fn.name, sorted(calls)])
            elif not entry.is_dir() and name.endswith('.so') and entry.file_size <= 100 * 1024 * 1024:
                if TEXT.search(apk.read(entry)):
                    out['native_marker_files'].append(name)
    for key in ('native_focus_methods', 'native_focus_callers', 'app_to_gma', 'other_library_to_gma',
                'google_non_ads_to_gma', 'dynamic_loading_app', 'python_dispatch'):
        out[key].sort()
        counts[key] = len(out[key])
    out['counts'] = dict(counts)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('apk', type=Path, nargs='?')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--lifecycle', action='store_true')
    parser.add_argument('--library-loads', action='store_true')
    args = parser.parse_args()
    if args.library_loads:
        result = json.loads(args.report.read_text())
        selected = [item for item in result['google_non_ads_to_gma'] + result['other_library_to_gma']
                    if item[1].endswith(('->initialize', '->load', '->show'))]
        print('::notice title=Library ad load call sites::' + json.dumps(selected)[:3900])
        return
    if args.lifecycle:
        result = json.loads(args.report.read_text())
        for src, calls in result['native_focus_methods']:
            important = (any(k in src for k in ('AdTela;->onCreate', 'AtualizaActivity;->onCreate',
                         'AppOpenActivity;->onCreate', 'PreRollActivity;->onCreate',
                         'MobileAdsInitProvider;-><init>', 'MobileAdsInitProvider;->attachInfo',
                         'MobileAdsInitProvider;->onCreate', 'AdService;->on')))
            if important:
                print('::notice title=Lifecycle ' + src + '::' + json.dumps(calls))
        return
    if args.apk is None:
        parser.error('apk required for audit')
    result = audit(args.apk)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2, ensure_ascii=True) + '\n')
    # Separate annotations prevent one gigantic truncated entry. The full
    # result remains available in the CI artifact, not the source APK.
    for key in ('counts', 'native_focus_callers', 'native_focus_methods', 'app_to_gma',
                'other_library_to_gma', 'google_non_ads_to_gma', 'dynamic_loading_app',
                'python_dispatch', 'text_marker_files', 'native_marker_files'):
        text = json.dumps(result[key], ensure_ascii=True)
        if len(text) > 50000:
            text = text[:50000] + ' ... TRUNCATED; see artifact'
        print('::notice title=Audit ' + key + '::' + text.replace('%', '%25'))


if __name__ == '__main__':
    main()
