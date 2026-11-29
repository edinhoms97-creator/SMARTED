#!/usr/bin/env bash
# Best-effort, headless Android startup probe. NOT a playback or traffic proof.
# Run only on an ephemeral CI emulator; pm clear/uninstall destroy app data there.
set -u
APK="${1:?APK path required}"
OUT="${2:?report directory required}"
mkdir -p "$OUT"
STATE="$OUT/status.txt"
REPORT="$OUT/mobile-probe.json"
: > "$STATE"
emulator_pid=''
finish() {
  code=$?
  if [[ -n "$emulator_pid" ]]; then
    adb emu kill >/dev/null 2>&1 || true
    kill "$emulator_pid" >/dev/null 2>&1 || true
    wait "$emulator_pid" 2>/dev/null || true
  fi
  python3 - "$STATE" "$REPORT" "$code" <<'PY'
import json, sys
from pathlib import Path
entries = [line.split('=', 1) for line in Path(sys.argv[1]).read_text().splitlines() if '=' in line]
result = dict(entries)
result.update(exit_code=int(sys.argv[3]),
    qualification='INCONCLUSIVO: nao houve abertura de conteudo, verificacao de criativo, reproducao ou rastreamento.',
    no_admob_traffic_proven=False, vast_requests='nao mensuravel', creatives='nao mensuravel',
    playback='nao mensuravel', impressions='nao mensuravel', completion='nao mensuravel',
    content_resume='nao mensuravel', log_absence_is_not_proof=True)
Path(sys.argv[2]).write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print('::notice title=Android probe::' + json.dumps(result, ensure_ascii=True))
PY
  rm -f "$OUT"/*.raw "$OUT"/*.pcap "$OUT"/sdk.log "$OUT"/emulator.log
  exit "$code"
}
trap finish EXIT
: "${ANDROID_HOME:?ANDROID_HOME required}"
SDKMANAGER="$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"
AVDMANAGER="$ANDROID_HOME/cmdline-tools/latest/bin/avdmanager"
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
if [[ ! -x "$SDKMANAGER" || ! -x "$AVDMANAGER" ]]; then
  echo 'failure=sdkmanager ou avdmanager ausente' >> "$STATE"
  exit 1
fi
if [[ -c /dev/kvm && ! -w /dev/kvm && ${GITHUB_ACTIONS:-} == true ]]; then
  # GitHub-hosted ephemeral runners commonly expose KVM root-owned; follow
  # Android emulator CI guidance without touching any persistent machine.
  if sudo -n chmod a+rw /dev/kvm; then
    echo 'kvm_permissions=ajustadas no runner descartavel' >> "$STATE"
  else
    echo 'kvm_permissions=nao foi possivel ajustar no runner' >> "$STATE"
  fi
fi
if [[ -r /dev/kvm && -w /dev/kvm ]]; then
  accel=on
  echo 'kvm=disponivel' >> "$STATE"
else
  accel=off
  echo 'kvm=indisponivel, tentativa sem aceleracao' >> "$STATE"
fi
# Android x86_64 Google APIs may or may not provide an ARM native bridge;
# this actual base has ARM32/ARM64 only. Report incompatibility, never invent it.
set +o pipefail
yes | timeout 480 "$SDKMANAGER" 'platform-tools' 'emulator' 'system-images;android-30;google_apis;x86_64' > "$OUT/sdk.log" 2>&1
sdk_status=${PIPESTATUS[1]}
set -o pipefail
if [[ "$sdk_status" != 0 ]]; then
  echo "failure=sdkmanager saiu com status $sdk_status" >> "$STATE"
  exit 1
fi
export ANDROID_AVD_HOME="${RUNNER_TEMP:-$HOME}/smarted-avd"
mkdir -p "$ANDROID_AVD_HOME"
if ! echo no | "$AVDMANAGER" create avd --force -n smarted_vast -k 'system-images;android-30;google_apis;x86_64' --device pixel_2 >> "$OUT/sdk.log" 2>&1; then
  echo 'failure=nao foi possivel criar AVD' >> "$STATE"
  exit 1
fi
emulator -avd smarted_vast -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader_indirect \
  -accel "$accel" -memory 3072 -tcpdump "$OUT/network.pcap" > "$OUT/emulator.log" 2>&1 &
emulator_pid=$!
# Wait is bounded; report emulator termination immediately rather than
# waiting blindly for adb. Do not persist raw emulator logs (may contain data).
boot_device=false
for _ in $(seq 1 180); do
  if adb get-state 2>/dev/null | grep -qx device; then boot_device=true; break; fi
  if ! kill -0 "$emulator_pid" 2>/dev/null; then
    echo 'failure=processo do emulador terminou antes do ADB' >> "$STATE"
    # Only a fixed allowlist of diagnostic error categories; no raw paths/URLs.
    if grep -qi 'kvm\|hardware acceleration' "$OUT/emulator.log"; then echo 'emulator_error=aceleracao KVM indicada no log' >> "$STATE"; fi
    if grep -qi 'memory\|out of memory' "$OUT/emulator.log"; then echo 'emulator_memory_error=possivel' >> "$STATE"; fi
    exit 1
  fi
  sleep 2
done
if [[ "$boot_device" != true ]]; then
  echo 'failure=ADB nao detectou emulador em 360s' >> "$STATE"
  exit 1
fi
booted=false
for _ in $(seq 1 180); do
  if [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == 1 ]]; then booted=true; break; fi
  if ! kill -0 "$emulator_pid" 2>/dev/null; then break; fi
  sleep 2
done
if [[ "$booted" != true ]]; then
  echo 'failure=emulador nao concluiu boot' >> "$STATE"
  exit 1
fi
abi="$(adb shell getprop ro.product.cpu.abilist 2>/dev/null | tr -d '\r')"
bridge="$(adb shell getprop ro.dalvik.vm.native.bridge 2>/dev/null | tr -d '\r')"
echo "emulator_abis=$abi" >> "$STATE"
echo "native_bridge=${bridge:-indisponivel}" >> "$STATE"
echo 'emulator_audio=desabilitado no runner sem dispositivo de audio' >> "$STATE"
adb shell input keyevent 82 >/dev/null 2>&1 || true
for cycle in 1 2 3; do
  adb uninstall smartedtv.full >/dev/null 2>&1 || true
  if ! timeout 180 adb install "$APK" > "$OUT/install.raw" 2>&1; then
    reason=$(grep -Eo 'INSTALL_FAILED_[A-Z_]+|Failure \[[^]]+\]' "$OUT/install.raw" | head -1 || true)
    echo "cycle_${cycle}=instalacao falhou ${reason:-sem diagnostico publico}" >> "$STATE"
    echo 'failure=APK nao instalado; nenhum ciclo de reproducao executado' >> "$STATE"
    exit 1
  fi
  adb logcat -c >/dev/null 2>&1 || true
  if ! timeout 30 adb shell monkey -p smartedtv.full -c android.intent.category.LAUNCHER 1 > "$OUT/launch.raw" 2>&1; then
    echo "cycle_${cycle}=instalado, inicializacao falhou" >> "$STATE"
    exit 1
  fi
  sleep 45
  adb logcat -d -v brief > "$OUT/logcat.raw" 2>/dev/null || true
  ads_logs=$(grep -Eic 'MobileAds|SmartAds|Google Mobile Ads' "$OUT/logcat.raw" || true)
  crashes=$(grep -Eic 'FATAL EXCEPTION|Process: smartedtv\.full' "$OUT/logcat.raw" || true)
  echo "cycle_${cycle}=instalado e aberto; linhas potencialmente AdMob=$ads_logs; marcadores de crash=$crashes; reproducao nao exercitada" >> "$STATE"
done
if [[ -f "$OUT/network.pcap" ]]; then
  echo "network_capture_bytes=$(wc -c < "$OUT/network.pcap" | tr -d ' ')" >> "$STATE"
fi
echo 'failure=nao foi possivel provar reproduzir conteudo nem ausencia de trafego AdMob automaticamente' >> "$STATE"
exit 1
