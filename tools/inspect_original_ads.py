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
    args = parser.parse_args()
    if args.structure:
        class Redact(ast.NodeTransformer):
            def visit_Constant(self, node):
                if isinstance(node.value, (str, bytes)):
                    return ast.copy_location(ast.Constant(value="REDACTED"), node)
                return node

        with zipfile.ZipFile(args.path) as archive:
            prefix = 'assets/addons/service.smarted.bootstrap/'
            for name in ('ads_vast.py', 'smart_ads.py', 'service.py', 'variante.py', 'ad_return.py'):
                tree = ast.parse(archive.read(prefix + name).decode('utf-8-sig'))
                text = ast.unparse(Redact().visit(tree))
                for i in range(0, len(text), 2800):
                    message = text[i:i + 2800].replace('%', '%25').replace('\n', '%0A').replace('\r', '%0D')
                    print('::notice title=Redacted ' + name + '::' + message)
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
