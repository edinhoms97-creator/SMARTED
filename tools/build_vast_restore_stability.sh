#!/usr/bin/env bash
# New live callback candidate, always from exact recovered perfect-VOD APK.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD/.cache/vast-restore-stability"
BASE="$ROOT/base/SMARTEDTV-universal.apk"
OUT="$ROOT/release"
TOOLS="${ANDROID_HOME:?}/build-tools/35.0.0"
KEY="$PWD/.cache/smartedtv-signing/debug.keystore"
mkdir -p "$OUT" "$ROOT/work"
test -f "$KEY"
python3 tools/patch_vast_restore_stability.py "$BASE" "$ROOT/work/unsigned.apk" --folder "$OUT"
"$TOOLS/zipalign" -P 16 -f 4 "$ROOT/work/unsigned.apk" "$ROOT/work/aligned.apk"
"$TOOLS/apksigner" sign --ks "$KEY" --ks-key-alias androiddebugkey --ks-pass pass:android --key-pass pass:android --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true --v4-signing-enabled false --out "$OUT/SMARTEDTV-universal.apk" "$ROOT/work/aligned.apk"
"$TOOLS/apksigner" verify --verbose --print-certs "$BASE" > "$OUT/base-signature.txt"
"$TOOLS/apksigner" verify --verbose --print-certs "$OUT/SMARTEDTV-universal.apk" > "$OUT/signature.txt"
diff <(grep 'Signer #1 certificate SHA-256 digest:' "$OUT/base-signature.txt") <(grep 'Signer #1 certificate SHA-256 digest:' "$OUT/signature.txt")
"$TOOLS/zipalign" -P 16 -c -v 4 "$OUT/SMARTEDTV-universal.apk" > "$OUT/zipalign.txt"
"$TOOLS/aapt2" dump badging "$OUT/SMARTEDTV-universal.apk" > "$OUT/badging.txt"
grep -q "'armeabi-v7a'" "$OUT/badging.txt";grep -q "'arm64-v8a'" "$OUT/badging.txt"
python3 - "$BASE" "$OUT/SMARTEDTV-universal.apk" "$OUT" <<'PY'
import sys,json
from pathlib import Path
sys.path.insert(0,'tools')
from patch_vast_restore_stability import compare
r=compare(sys.argv[1],sys.argv[2],sys.argv[3]);r['apk_bytes']=Path(sys.argv[2]).stat().st_size;r['same_signing_certificate']=True
Path(sys.argv[3],'preservation.json').write_text(json.dumps(r,indent=2)+'\n')
print('::notice title=Selective restore signed APK::'+json.dumps(r))
PY
(cd "$OUT" && sha256sum SMARTEDTV-universal.apk > SMARTEDTV-universal.apk.sha256)
