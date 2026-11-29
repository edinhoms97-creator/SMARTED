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
  if [[ -s "$OUT/network.pcap" ]]; then
    python3 tools/summarize_ad_pcap.py "$OUT/network.pcap" "$OUT/network-summary.json" || echo 'network_analysis=indisponivel' >> "$STATE"
  fi
  for events in "$OUT"/frida-cycle-*.json; do
    [[ -f "$events" ]] || continue
    python3 - "$events" <<'SUMMARY'
import json, sys
from collections import Counter
try:
    e = json.load(open(sys.argv[1]))
    hooked = [x['method'] for x in e if x.get('event') == 'hooked']
    errors = [x for x in e if x.get('event') in ('method_unavailable', 'class_unavailable', 'hook_error', 'script_error')]
    hits = Counter(x['method'] for x in e if x.get('event') == 'hit')
    hit_timing = [{'method': x['method'], 'seconds': x.get('seconds')} for x in e if x.get('event') == 'hit']
    sequence = [x for x in e if x.get('event') in ('spawned', 'script_loaded', 'resumed', 'hooks_ready', 'after_start', 'background_requested', 'foreground_requested', 'after_foreground', 'capture_finished')]
    print('::notice title=Frida ' + sys.argv[1].split('/')[-1] + '::' + json.dumps({'hooks': hooked, 'errors': errors, 'hits': dict(hits), 'hit_timing': hit_timing, 'sequence': sequence}))
except (ValueError, OSError):
    print('::warning::Relatorio da instrumentacao incompleto')
SUMMARY
  done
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
instrument=false
# Runs only on a freshly created Google APIs AVD. All packages and tools are
# installed on this disposable emulator, not on a user's device.
if python3 -m pip install --quiet 'frida==16.7.19' 'dpkt==1.9.8' && \
   curl --fail --location --retry 2 --max-time 180 'https://github.com/frida/frida/releases/download/16.7.19/frida-server-16.7.19-android-x86_64.xz' -o "$OUT/frida-server.xz" && \
   echo '4bc938db27cbe1fec859e28f6bd34d269995a719de2f10e97e28c1bdcd9416c7  '"$OUT/frida-server.xz" | sha256sum -c - && \
   xz -dc "$OUT/frida-server.xz" > "$OUT/frida-server" && \
   adb root > "$OUT/frida-setup.raw" 2>&1 && timeout 60 adb wait-for-device && \
   adb push "$OUT/frida-server" /data/local/tmp/frida-server >> "$OUT/frida-setup.raw" 2>&1 && \
   adb shell chmod 755 /data/local/tmp/frida-server && \
   adb shell '/data/local/tmp/frida-server >/dev/null 2>&1 &' ; then
  instrument=true
  echo 'instrumentacao=frida servidor iniciado; cobertura sujeita a instalacao dos hooks' >> "$STATE"
  sleep 3
else
  echo 'instrumentacao=indisponivel; abrindo sem hooks' >> "$STATE"
fi
rm -f "$OUT/frida-server.xz" "$OUT/frida-server"
for cycle in 1 2 3; do
  adb uninstall smartedtv.full >/dev/null 2>&1 || true
  if ! timeout 180 adb install "$APK" > "$OUT/install.raw" 2>&1; then
    reason=$(grep -Eo 'INSTALL_FAILED_[A-Z_]+|Failure \[[^]]+\]' "$OUT/install.raw" | head -1 || true)
    echo "cycle_${cycle}=instalacao falhou ${reason:-sem diagnostico publico}" >> "$STATE"
    echo 'failure=APK nao instalado; nenhum ciclo de reproducao executado' >> "$STATE"
    exit 1
  fi
  adb logcat -c >/dev/null 2>&1 || true
  if [[ "$instrument" == true ]]; then
    if timeout 110 python3 tools/frida_admob_probe.py --output "$OUT/frida-cycle-$cycle.json" > "$OUT/frida-run.raw" 2>&1; then
      echo "cycle_${cycle}_instrumentacao=processo instrumentado; consulte eventos e cobertura" >> "$STATE"
    else
      echo "cycle_${cycle}_instrumentacao=falhou ou incompleta; nao interpretar como ausencia" >> "$STATE"
    fi
  else
    if ! timeout 30 adb shell monkey -p smartedtv.full -c android.intent.category.LAUNCHER 1 > "$OUT/launch.raw" 2>&1; then
      echo "cycle_${cycle}=instalado, inicializacao falhou" >> "$STATE"
      exit 1
    fi
    sleep 45
  fi
  adb logcat -d -v brief > "$OUT/logcat.raw" 2>/dev/null || true
  ads_logs=$(grep -Eic 'MobileAds|SmartAds|Google Mobile Ads' "$OUT/logcat.raw" || true)
  crashes=$(grep -Eic 'FATAL EXCEPTION|Process: smartedtv\.full' "$OUT/logcat.raw" || true)
  echo "cycle_${cycle}=instalado; linhas potencialmente AdMob=$ads_logs; marcadores de crash=$crashes; reproducao nao exercitada" >> "$STATE"
done
# Separate experiment, NOT a modified APK: Android package-manager state on
# this disposable emulator only. Disable before first process launch, compare
# provider hits, and never infer SDK-wide inactivity from a negative hook.
if [[ "$instrument" == true ]]; then
  adb uninstall smartedtv.full >/dev/null 2>&1 || true
  if timeout 180 adb install "$APK" > "$OUT/install.raw" 2>&1 && \
     adb shell am force-stop smartedtv.full && \
     adb shell pm disable-user --user 0 smartedtv.full/com.google.android.gms.ads.MobileAdsInitProvider > "$OUT/disable.raw" 2>&1 && \
     grep -Eqi 'new state: disabled(-user)?' "$OUT/disable.raw"; then
    adb shell am force-stop smartedtv.full >/dev/null 2>&1 || true
    echo 'provider_experiment=pm relatou desativacao do componente no AVD descartavel' >> "$STATE"
    # Package manager stdout and return code are not sufficient: record only
    # whether the provider appears under disabledComponents for user 0.
    adb shell dumpsys package smartedtv.full > "$OUT/package-state.raw" 2>&1 || true
    python3 - "$OUT/package-state.raw" "$STATE" <<'PROVIDER_STATE'
from pathlib import Path
import re, sys
text = Path(sys.argv[1]).read_text(errors='replace')
user = re.search(r'User 0:.*?(?=\n\s*User [0-9]+:|\Z)', text, re.S)
section = re.search(r'disabledComponents:\s*\n((?:[ \t]+[^\n]+\n)*)', user.group(0)) if user else None
provider = 'com.google.android.gms.ads.MobileAdsInitProvider'
verified = bool(section and provider in section.group(1))
with open(sys.argv[2], 'a') as out:
    out.write('provider_disabled_state_verified=' + str(verified).lower() + '\n')
PROVIDER_STATE
    if timeout 210 python3 tools/frida_admob_probe.py --startup-wait 120 --output "$OUT/frida-cycle-provider-disabled.json" > "$OUT/frida-run.raw" 2>&1; then
      echo 'provider_experiment_result=instrumentacao terminou; ver eventos' >> "$STATE"
    else
      echo 'provider_experiment_result=instrumentacao incompleta' >> "$STATE"
    fi
  else
    echo 'provider_experiment=pm nao confirmou desativacao; teste nao executado' >> "$STATE"
  fi
fi
if [[ -f "$OUT/network.pcap" ]]; then
  echo "network_capture_bytes=$(wc -c < "$OUT/network.pcap" | tr -d ' ')" >> "$STATE"
fi
echo 'failure=nao foi possivel provar reproduzir conteudo nem ausencia de trafego AdMob automaticamente' >> "$STATE"
exit 1
