#!/usr/bin/env python3
"""Copy ONLY the essential VAST implementation files from repo into decoded APK.

This replaces the VAST client code with the robust implementation that has:
- TLS 1.2, wrapper chain resolution (5 hops)
- MP4 progressive media selection (Kodi compatible)
- VPAID filtering
- Tracking beacons (impression/start/quartiles/complete/error/skip)
- Fallback without black screen on error/nofill/timeout
- Exact resume of content after pre-roll

Files REPLACED (VAST logic only):
  assets/addons/script.smartedtv.welcome/vast.py        <- kodi-addon/.../vast.py
  assets/addons/script.smartedtv.welcome/vast_player.py  <- kodi-addon/.../vast_player.py
  assets/smartedtv/js/vast.js                            <- smartedtv/js/vast.js
  assets/smartedtv/js/config.js                          <- smartedtv/js/config.js

Files PRESERVED (not touched):
  - Skin (skin.estilo.personalizado/)
  - Service startup (service.smartedtv.startup/)
  - Web UI (index.html, app.js, services.js, CSS, assets/)
  - addon.xml files, default.py (already correct)
  - All other APK files
"""
import os
import sys
import shutil

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))

# Source (repo) -> Destination (in decoded APK)
FILES_TO_COPY = [
    # Kodi Python VAST client
    ("kodi-addon/script.smartedtv.welcome/vast.py",
     "assets/addons/script.smartedtv.welcome/vast.py"),
    ("kodi-addon/script.smartedtv.welcome/vast_player.py",
     "assets/addons/script.smartedtv.welcome/vast_player.py"),
    # Web JS VAST client
    ("smartedtv/js/vast.js", "assets/smartedtv/js/vast.js"),
    ("smartedtv/js/config.js", "assets/smartedtv/js/config.js"),
]


def main():
    if len(sys.argv) < 2:
        print("Usage: copy_vast_files.py <decoded_apk_dir>")
        sys.exit(1)

    decoded_dir = sys.argv[1]
    copied = 0

    for src_rel, dst_rel in FILES_TO_COPY:
        src = os.path.join(REPO_ROOT, src_rel)
        dst = os.path.join(decoded_dir, dst_rel)

        if not os.path.exists(src):
            print(f"ERROR: Source not found: {src}")
            sys.exit(1)

        dst_dir = os.path.dirname(dst)
        os.makedirs(dst_dir, exist_ok=True)
        shutil.copy2(src, dst)
        size = os.path.getsize(dst)
        print(f"  Copied: {src_rel} -> {dst_rel} ({size} bytes)")
        copied += 1

    print(f"\nTotal VAST files copied: {copied}")
    print("Skin, UI, VIP, checkout, QR, navigation: PRESERVED")


if __name__ == "__main__":
    main()
