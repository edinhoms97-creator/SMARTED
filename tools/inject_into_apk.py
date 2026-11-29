#!/usr/bin/env python3
"""Inject VAST files directly into an APK (zip) without rebuilding.
More reliable than relying on apktool to copy assets.
"""
import os
import sys
import zipfile
import shutil

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

# (repo_source, apk_path)
FILES = [
    ("kodi-addon/script.smartedtv.welcome/vast.py",
     "assets/addons/script.smartedtv.welcome/vast.py"),
    ("kodi-addon/script.smartedtv.welcome/vast_player.py",
     "assets/addons/script.smartedtv.welcome/vast_player.py"),
    ("smartedtv/js/vast.js", "assets/smartedtv/js/vast.js"),
    ("smartedtv/js/config.js", "assets/smartedtv/js/config.js"),
]


def inject(apk_path):
    """Add/replace files in APK zip, preserving other entries."""
    tmp_path = apk_path + ".tmp"
    added = 0
    replaced = 0
    with zipfile.ZipFile(apk_path, 'r') as zin:
        with zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as zout:
            existing = set(zin.namelist())
            for item in zin.infolist():
                data = zin.read(item.filename)
                # Check if this file is being replaced
                replace_with = None
                for src_rel, apk_path in FILES:
                    if item.filename == apk_path:
                        src = os.path.join(REPO, src_rel)
                        with open(src, 'rb') as sf:
                            data = sf.read()
                        replace_with = src_rel
                        replaced += 1
                        break
                zout.writestr(item, data)
            # Add any new files that didn't exist
            for src_rel, apk_path in FILES:
                if apk_path not in existing:
                    src = os.path.join(REPO, src_rel)
                    with open(src, 'rb') as sf:
                        data = sf.read()
                    zout.writestr(apk_path, data)
                    added += 1
                    print(f"  ADDED: {apk_path}")
                elif replace_with == src_rel:
                    print(f"  REPLACED: {apk_path}")
    shutil.move(tmp_path, apk_path)
    print(f"Done: {replaced} replaced, {added} added")


if __name__ == "__main__":
    apk = sys.argv[1] if len(sys.argv) > 1 else "dist/SMARTEDTV-universal.apk"
    inject(apk)
