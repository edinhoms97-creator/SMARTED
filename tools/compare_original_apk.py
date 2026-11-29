#!/usr/bin/env python3
"""Compare APK entry bytes with the pinned original, failing closed on deviations.

Signatures are allowed to change during re-signing. No manifest, screen, skin,
QR code or other unlisted asset may change, be added or removed. This comparison
alone does not prove that an allowed ad change works on Android.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

# The allowlist must remain narrowly scoped to the original ad integration.
AD_ASSETS = frozenset({
    'assets/addons/service.smarted.bootstrap/smart_ads.py',
    'assets/addons/service.smarted.bootstrap/ads_vast.py',
})
DEX = re.compile(r'^classes(?:4)?\.dex$')
SIGNATURE = re.compile(r'^META-INF/(?:MANIFEST\.MF|[^/]+\.(?:SF|RSA|DSA|EC))$', re.I)


def digest(archive, name):
    result = hashlib.sha256()
    with archive.open(name) as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def entries(archive):
    names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
    if len(names) != len(set(names)):
        raise ValueError('Duplicate APK ZIP entries are forbidden')
    return {name for name in names if not SIGNATURE.fullmatch(name)}


def compare(base_path, candidate_path):
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(candidate_path) as candidate:
        before, after = entries(base), entries(candidate)
        if 'AndroidManifest.xml' not in before:
            raise ValueError('Base missing AndroidManifest.xml')
        if before != after:
            raise ValueError('APK entries differ: added=%s removed=%s' %
                             (sorted(after - before), sorted(before - after)))
        changed = []
        for name in sorted(before):
            old, new = digest(base, name), digest(candidate, name)
            if old != new:
                if name not in AD_ASSETS and not DEX.fullmatch(name):
                    raise ValueError('Non-ad APK content changed: ' + name)
                changed.append({'path': name, 'base_sha256': old, 'candidate_sha256': new})
        return {'entries_compared': len(before), 'changes': changed,
                'manifest_unchanged': 'AndroidManifest.xml' in before,
                'note': 'Allowed DEX differences require a separate native ad audit.'}


def verify_expected(base_path, candidate_path):
    # Recompute the exact permitted edits independently from the original.
    from patch_original_ads import patch_routing, patch_vast
    from patch_native_admob import patch_dex
    prefix = 'assets/addons/service.smarted.bootstrap/'
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(candidate_path) as result:
        expected = {
            prefix + 'ads_vast.py': patch_vast(base.read(prefix + 'ads_vast.py').decode('utf-8-sig')).encode('utf-8'),
            prefix + 'smart_ads.py': patch_routing(base.read(prefix + 'smart_ads.py').decode('utf-8-sig')).encode('utf-8'),
        }
        for name in ('classes.dex', 'classes4.dex'):
            expected[name] = patch_dex(base.read(name), name)[0]
        for name, content in expected.items():
            if base.read(name) == content or result.read(name) != content:
                raise ValueError('Missing or unexpected ad-only patch: ' + name)
    return sorted(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--verify-ads', action='store_true')
    args = parser.parse_args()
    report = compare(args.base, args.candidate)
    if args.verify_ads:
        report['exact_ad_patches'] = verify_expected(args.base, args.candidate)
    args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
