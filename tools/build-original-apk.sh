#!/usr/bin/env bash
# Surgical repackaging only. The former skin/UI/manifest overlay stays blocked.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
OUT="$ROOT/dist"
WORK="$ROOT/.cache/smartedtv-original-build"
BASE="$ROOT/.cache/smartedtv-base/base.apk"
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
TOOLS="$ANDROID_HOME/build-tools/$(python3 -c 'from tools.apk_pipeline import CONFIG; print(CONFIG["build_tools_version"])')"
ANALYZER="$(find "$ANDROID_HOME/cmdline-tools" -type f -name apkanalyzer | sort -V | tail -1)"
REVISION="$(git rev-parse HEAD)"
mkdir -p "$OUT" "$WORK"
rm -f "$OUT/SMARTEDTV-universal.apk" "$OUT/SMARTEDTV-universal.apk.sha256"
trap 'rm -f "$OUT/SMARTEDTV-universal.apk" "$OUT/SMARTEDTV-universal.apk.sha256"' ERR
for tool in "$TOOLS/zipalign" "$TOOLS/apksigner" "$ANALYZER"; do
  [[ -x "$tool" ]] || { echo "Missing Android SDK tool: $tool" >&2; exit 1; }
done
command -v java >/dev/null
command -v keytool >/dev/null
# Provenance and exactly the pinned Dropbox base; never silently use another APK.
git diff --exit-code HEAD -- smartedtv kodi-addon skin tools android-build .github
unset INPUT_BASE_URL INPUT_BASE_SHA256
python3 tools/apk_pipeline.py download "$BASE" --report "$OUT/base-download.json"
python3 tools/apk_pipeline.py inspect "$BASE" --report "$OUT/base-inventory.json"
"$TOOLS/apksigner" verify --verbose --print-certs "$BASE" > "$OUT/base-signature.txt"
# Execute both test suites against the real extracted addon/DEX in memory.
ORIGINAL_APK="$BASE" python3 -m unittest discover -s tools -p test_original_ads_patch.py -v
ORIGINAL_APK="$BASE" python3 -m unittest discover -s tools -p test_patch_native_admob.py -v
python3 tools/repackage_original_apk.py "$BASE" "$WORK/unsigned.apk" --report "$OUT/native-patch.json"
"$TOOLS/zipalign" -P 16 -f -v 4 "$WORK/unsigned.apk" "$WORK/aligned.apk" > "$OUT/zipalign.txt"
KEYSTORE="${DEBUG_KEYSTORE:-$ROOT/.cache/smartedtv-signing/debug.keystore}"
mkdir -p "$(dirname "$KEYSTORE")"
if [[ ! -f "$KEYSTORE" ]]; then
  keytool -genkeypair -keystore "$KEYSTORE" -storepass android -keypass android \
    -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 \
    -dname 'CN=Android Debug,O=Android,C=US' -noprompt
fi
"$TOOLS/apksigner" sign --ks "$KEYSTORE" --ks-key-alias androiddebugkey \
  --ks-pass pass:android --key-pass pass:android \
  --v1-signing-enabled true --v2-signing-enabled true --v3-signing-enabled true --v4-signing-enabled false \
  --out "$OUT/SMARTEDTV-universal.apk" "$WORK/aligned.apk"
"$TOOLS/apksigner" verify --verbose --print-certs "$OUT/SMARTEDTV-universal.apk" > "$OUT/signature.txt"
"$TOOLS/zipalign" -P 16 -c -v 4 "$OUT/SMARTEDTV-universal.apk" >> "$OUT/zipalign.txt"
"$ANALYZER" manifest print "$OUT/SMARTEDTV-universal.apk" > "$OUT/AndroidManifest.xml"
python3 tools/compare_original_apk.py "$BASE" "$OUT/SMARTEDTV-universal.apk" \
  --verify-ads --report "$OUT/apk-validation.json"
python3 - "$REVISION" <<'PY'
import hashlib, json, sys, xml.etree.ElementTree as ET
from pathlib import Path
ns = '{http://schemas.android.com/apk/res/android}'
root = ET.parse('dist/AndroidManifest.xml').getroot()
sdk = root.find('uses-sdk')
manifest = {'package': root.get('package'), 'sdk': {} if sdk is None else
            {k.removeprefix(ns): v for k, v in sdk.attrib.items()},
            'unchanged_binary_from_base': True}
Path('dist/manifest-validation.json').write_text(json.dumps(manifest, indent=2) + '\n')
info = {'revision': sys.argv[1], 'base': 'Dropbox SMARTEDTV.apk',
        'vast_tag': 'https://vast.yomeno.xyz/vast?spot_id=1508180',
        'ad_code_id': '474056', 'ad_code_name': 'SMARTED',
        'mode': 'vast-only-validation-debug-signed', 'runtime_tested': False}
Path('dist/build-info.json').write_text(json.dumps(info, indent=2) + '\n')
PY
(cd "$OUT" && sha256sum SMARTEDTV-universal.apk > SMARTEDTV-universal.apk.sha256)
cat > "$OUT/INSTALLATION.txt" <<EOF
SMARTEDTV-universal.apk - TESTE VAST EXCLUSIVO, NAO PRODUCAO
Fonte: $REVISION
Base: SMARTEDTV.apk fixado do Dropbox. AndroidManifest, skin, telas, QR codes e
outros arquivos permanecem identicos como entradas ZIP; quatro arquivos de
anuncios foram alterados, alem da assinatura. Consulte apk-validation.json.
Assinatura de debug: nao atualiza APK com certificado diferente. Faca backup;
pode ser necessario desinstalar a versao anterior antes do sideload.
Este teste usa VAST em todos os dispositivos; nao e a regra de producao.
Nenhum teste de instalacao, ART, codecs, VAST real ou retomada em hardware foi
executado. Valide em aparelho de teste antes de distribuir. AdMob nativo foi
neutralizado por edicoes especificas de DEX validadas estaticamente; a ausencia
de chamadas em aparelho precisa de verificacao independente.
EOF
printf 'Verified APK: %s\nRevision: %s\n' "$OUT/SMARTEDTV-universal.apk" "$REVISION"
