#!/usr/bin/env python3
"""Ad-only APK repackage: modify two existing bootstrap scripts and two DEX files.

Never decode, recompile, replace or add an Android manifest, skin, UI or asset.
Signing and an exhaustive comparison are separate mandatory pipeline gates.
"""
import argparse
import json
import shutil
import zipfile
from pathlib import Path

from apk_pipeline import verify_base
from compare_original_apk import SIGNATURE
from patch_original_ads import patch_routing, patch_vast
from patch_native_admob import patch_dex

PREFIX = 'assets/addons/service.smarted.bootstrap/'
TARGETS = (PREFIX + 'ads_vast.py', PREFIX + 'smart_ads.py', 'classes.dex', 'classes4.dex')


def repackage(base, destination):
    verify_base(base)  # never allow a custom base for this surgical patch
    destination = Path(destination)
    if Path(base).resolve() == destination.resolve():
        raise ValueError('Cannot overwrite original APK')
    with zipfile.ZipFile(base) as src:
        names = src.namelist()
        if len(names) != len(set(names)) or any(names.count(name) != 1 for name in TARGETS):
            raise ValueError('Original APK has duplicate or missing targets')
        vast = patch_vast(src.read(TARGETS[0]).decode('utf-8-sig')).encode('utf-8')
        routing = patch_routing(src.read(TARGETS[1]).decode('utf-8-sig')).encode('utf-8')
        dex, native = {}, {}
        for name in TARGETS[2:]:
            dex[name], native[name] = patch_dex(src.read(name), name)
        replacements = {TARGETS[0]: vast, TARGETS[1]: routing, **dex}
        with zipfile.ZipFile(destination, 'w', allowZip64=True) as out:
            for info in src.infolist():
                if SIGNATURE.fullmatch(info.filename):
                    continue
                if info.filename in replacements:
                    out.writestr(info, replacements[info.filename])
                elif info.is_dir():
                    out.writestr(info, b'')
                else:
                    with src.open(info) as read, out.open(info, 'w', force_zip64=info.file_size >= (1 << 31)) as write:
                        shutil.copyfileobj(read, write, 1024 * 1024)
    return native


def main():
    p = argparse.ArgumentParser()
    p.add_argument('base', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('--report', type=Path, required=True)
    args = p.parse_args()
    report = repackage(args.base, args.out)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print('Prepared four narrow ad changes; not signed or runtime tested.')


if __name__ == '__main__':
    main()
