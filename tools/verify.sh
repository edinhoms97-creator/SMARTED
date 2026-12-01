#!/usr/bin/env bash
# Canonical fast verification. No APK download, emulator, network ads or UI boot.
set -euo pipefail
cd "$(dirname "$0")/.."
npm test
# Transport/gate tests only; never native playback approval.
python3 tools/test_kodi_lab_rpc.py
python3 tools/test_kodi_lab_http.py
python3 tools/test_kodi_lab_acceptance.py
python3 tools/test_analyze_native_complete.py
python3 tools/test_live_callbacks.py
python3 tools/test_live_reopen.py
python3 tools/test_live_orchestration.py
bash -n tools/build_live_orchestration.sh
python3 -m py_compile tools/patch_live_orchestration.py android-build/live-orchestration/live_return.py tools/native_live_orchestration_script.py
bash -n tools/build_live_reopen.sh
python3 -m py_compile tools/patch_live_reopen.py android-build/live-reopen/live_reopen.py tools/native_live_reopen_script.py
bash -n tools/build_live_callbacks.sh
python3 -m py_compile tools/patch_live_callbacks.py android-build/live-callback/vast_live.py
python3 tools/test_live_vast_completion.py
bash -n tools/build_live_vast_completion.sh
python3 -m py_compile tools/patch_live_vast_completion.py
python3 tools/test_vast_three_changes.py
bash -n tools/build_vast_three_changes.sh
python3 -m py_compile tools/patch_vast_three_changes.py android-build/vast-three-changes/tracking_helpers.py
python3 tools/test_content_network.py
python3 tools/test_content_patch.py
if python3 -c 'import requests' >/dev/null 2>&1; then
  python3 tools/test_brazuca_resolver.py
else
  echo 'SKIP new resolver HTTP tests: requests absent locally; required by candidate CI'
fi
bash -n tools/build_brazuca_resolver.sh
python3 -m py_compile tools/patch_brazuca_resolver.py tools/validate_brazuca_candidate.py android-build/brazuca-resolver/link_errors.py
bash -n tools/build_content_links.sh
python3 -m py_compile tools/patch_content_links.py tools/validate_content_links.py android-build/content-links/content_network.py
python3 -m unittest discover -s tools -p 'test_apk_pipeline.py' -v
python3 tools/test_minimal_clickadilla.py
python3 tools/test_delivery_probe.py
python3 tools/test_stabilized_openings.py
python3 tools/test_vast_single_function.py
python3 tools/test_history_recovery.py
bash -n tools/build_history_recovery.sh
bash -n tools/build_vast_single_function.sh
python3 tools/test_confirmed_tracking.py
python3 tools/test_ads_regressions.py
python3 tools/test_resolved_resume.py
python3 tools/test_vast_tracking.py
python3 tools/test_vast_transition_menus.py
node tools/test-vast-tracking.js
python3 tools/test_ad_openings.py
python3 tools/test_apk_links.py
node tools/test-apk-links.js
bash -n tools/build-universal-apk.sh
python3 -m py_compile tools/patch_original_ads.py tools/patch_minimal_clickadilla.py tools/probe_ad_delivery.py tools/restore_confirmed_tracking.py android-build/ads-patches/*.py android-build/clickadilla-minimal/*.py android-build/confirmed-tracking/*.py
git diff --check

python3 tools/test_vast_lifecycle.py
bash -n tools/build_vast_lifecycle.sh
python3 -m py_compile tools/patch_vast_lifecycle.py android-build/vast-lifecycle/vast_lifecycle.py tools/native_vast_lifecycle_script.py

# Pinned-binary selective restoration tests run with RESTORE_TEST_APK in CI.
bash -n tools/build_vast_restore_stability.sh
python3 -m py_compile tools/patch_vast_restore_stability.py tools/test_vast_restore_stability.py tools/audit_vast_selective_restore.py tools/native_vast_restore_script.py tools/vast_restore_results.py tools/vast_restore_notes.py
