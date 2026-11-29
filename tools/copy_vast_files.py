#!/usr/bin/env python3
"""Copy VAST implementation files from repo into decoded APK.

Auto-detects existing VAST file locations; falls back to standard
Kodi APK asset paths if not found.
"""
import os
import sys
import shutil

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
DECODED = sys.argv[1] if len(sys.argv) > 1 else ".cache/work/decoded"

FILES = [
    ("kodi-addon/script.smartedtv.welcome/vast.py",
     "assets/addons/script.smartedtv.welcome/vast.py",
     ["vast.py"]),
    ("kodi-addon/script.smartedtv.welcome/vast_player.py",
     "assets/addons/script.smartedtv.welcome/vast_player.py",
     ["vast_player.py"]),
    ("smartedtv/js/vast.js",
     "assets/smartedtv/js/vast.js",
     ["vast.js"]),
    ("smartedtv/js/config.js",
     "assets/smartedtv/js/config.js",
     ["config.js"]),
]


def find_existing(names, base_dir, subpath_hint=None):
    """Find existing files matching names in base_dir."""
    found = []
    for root, dirs, files in os.walk(base_dir):
        for f in files:
            if f in names:
                full = os.path.join(root, f)
                if subpath_hint is None or subpath_hint in full:
                    found.append(full)
    return found


def main():
    print("=== Searching for existing VAST files in decoded APK ===")
    copied = 0

    for src_rel, default_dst, fnames in FILES:
        src = os.path.join(REPO, src_rel)
        if not os.path.exists(src):
            print(f"  WARNING: Source missing: {src}")
            continue

        # Search for existing files to replace
        existing = find_existing(fnames, DECODED)

        # Also search in raw extracted assets
        raw = ".cache/work/raw_assets/assets"
        raw_existing = []
        if os.path.isdir(raw):
            raw_existing = find_existing(fnames, ".cache/work/raw_assets")

        target = None
        for p in existing:
            target = p
            break

        if not target:
            # Use default path
            target = os.path.join(DECODED, default_dst)
            print(f"  Using default path: {default_dst}")
        else:
            print(f"  Found existing: {os.path.relpath(target, DECODED)}")

        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(src, target)
        print(f"  COPIED: {src_rel} -> {os.path.relpath(target, DECODED)} ({os.path.getsize(target)} bytes)")
        copied += 1

    print(f"\nTotal VAST files copied: {copied}")
    if copied == 0:
        print("ERROR: No files copied!")
        sys.exit(1)


if __name__ == "__main__":
    main()
