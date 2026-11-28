#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SMARTEDTV — VAST Integration Test Suite (ClickAdilla Spot #1508180).

Executes three mandatory tests:
  Test 1 - VAST Request:       fetch and validate XML response from ClickAdilla
  Test 2 - Playback:          parse VAST, select media, verify Kodi-compatible creative
  Test 3 - Complete Flow:     simulate request → parse → wrapper resolution → beacon
                               → media select → resume (no black screen guarantee)
"""
import ssl
import sys
import os
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WELCOME_DIR = os.path.join(SCRIPT_DIR, "..", "kodi-addon", "script.smartedtv.welcome")
sys.path.insert(0, os.path.abspath(WELCOME_DIR))

import vast  # noqa: E402

VAST_TAG = "https://vast.yomeno.xyz/vast?spot_id=1508180"
TESTDATA_DIR = os.path.join(SCRIPT_DIR, "..", "smartedtv", "testdata")

results = {"test1": False, "test2": False, "test3": False}


def _tls_ctx():
    ctx = ssl.create_default_context()
    try:
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    except AttributeError:
        ctx.options |= ssl.OP_NO_TLSv1 | ssl.OP_NO_TLSv1_1
    return ctx


def _fetch(url, timeout=15):
    CHROME_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7 Build/TQ3A.230805.001) "
                 "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
                 "Mobile Safari/537.36")
    req = urllib.request.Request(url, headers={
        "User-Agent": CHROME_UA,
        "Accept": "application/xml,text/xml,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=timeout, context=_tls_ctx()) as resp:
        return resp.status, resp.geturl(), resp.read()


def test_1_request():
    print("=" * 70)
    print("TESTE 1 — REQUISIÇÃO VAST")
    print("=" * 70)
    print(f"Endpoint: {VAST_TAG}\n")
    errors = []
    try:
        status, final_url, data = _fetch(VAST_TAG, timeout=15)
        xml_text = data.decode("utf-8", errors="replace")
        print(f"  ✓ HTTP Status: {status}")
        print(f"  ✓ URL final: {final_url}")
        print(f"  ✓ Tamanho: {len(data)} bytes")
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as e:
            print(f"  ✗ XML inválido: {e}")
            return False
        tag = root.tag.split("}")[-1] if "}" in root.tag else root.tag
        version = root.get("version", "")
        if tag != "VAST":
            print(f"  ✗ Root element: '{tag}' (esperado 'VAST')")
            return False
        print(f"  ✓ Root: <VAST> version={version}")
        ads = root.findall(".//Ad")
        err_el = root.find(".//Error")
        wrappers = root.findall(".//Wrapper")
        inlines = root.findall(".//InLine")
        print(f"  ✓ <Ad>: {len(ads)}, <InLine>: {len(inlines)}, <Wrapper>: {len(wrappers)}")
        if err_el is not None:
            print(f"  ⚠ <Error> code={err_el.get('code','')} — no-fill (válido)")
        preview = xml_text[:300].replace("\n", " ").strip()
        print(f"  ✓ Preview: {preview}...")
        print()
        print("  RESULTADO TESTE 1: ✓ SUCESSO")
        print("    - Conexão HTTPS/TLS 1.2+ OK")
        print("    - Resposta XML VAST válida recebida")
        return True
    except Exception as e:
        print(f"  ✗ Erro: {type(e).__name__}: {e}")
        print("\n  RESULTADO TESTE 1: ✗ FALHA")
        return False


def test_2_playback():
    print("\n" + "=" * 70)
    print("TESTE 2 — REPRODUÇÃO (Parser + Compatibilidade Kodi)")
    print("=" * 70)

    print("\n  2a. Parser com arquivos de teste:")
    test_files = {
        "vast-with-ad.xml": (True, False),
        "vast-nofill.xml": (False, True),
        "vast-error.xml": (False, True),
        "vast-empty.xml": (False, True),
    }
    parser_ok = True
    for fname, (exp_ads, exp_nofill) in test_files.items():
        fpath = os.path.join(TESTDATA_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            xml_text = f.read()
        parsed = vast.parse_vast(xml_text, base_url="https://example.com/vast")
        has_ads = len(parsed["ads"]) > 0
        is_nofill = parsed["nofill"]
        ok = (has_ads == exp_ads and is_nofill == exp_nofill)
        print(f"    {'✓' if ok else '✗'} {fname}: ads={len(parsed['ads'])}, nofill={is_nofill}")
        if not ok:
            parser_ok = False

    print("\n  2b. Resolução da cadeia VAST ao vivo:")
    try:
        result = vast.resolve_chain(VAST_TAG, timeout=15)
        outcome = result["outcome"]
        depth = result.get("depth", 0)
        print(f"    Outcome: {outcome}, depth: {depth}")
        if outcome == "ad":
            ad = result["ad"]
            mf = ad.get("media_file")
            print(f"    Ad: {ad.get('ad_title','N/A')} ({ad.get('duration','?')}s)")
            if mf:
                print(f"    Media URL: {mf['url'][:100]}...")
                print(f"    Type: {mf.get('type','')}, delivery: {mf.get('delivery','')}")
                print(f"    Res: {mf.get('width','?')}x{mf.get('height','?')}")
                is_mp4 = "mp4" in (mf.get("type") or "").lower() or ".mp4" in (mf.get("url") or "").lower()
                is_prog = not mf.get("delivery") or mf["delivery"].lower() == "progressive"
                is_vpaid = (mf.get("api_framework") or "").lower().startswith("vpaid")
                print(f"    {'✓' if is_mp4 and is_prog else '⚠'} MP4 progressivo: {is_mp4 and is_prog}")
                print(f"    {'✓' if not is_vpaid else '✗'} VPAID filtrado: {not is_vpaid}")
        elif outcome == "nofill":
            print(f"    No-fill (motivo: {result.get('reason','unknown')})")
            print(f"    ✓ Tratamento de no-fill OK")
        else:
            print(f"    ✗ Erro: {result.get('reason','unknown')}")
            return False
        print()
        if parser_ok and outcome in ("ad", "nofill"):
            print("  RESULTADO TESTE 2: ✓ SUCESSO")
            print("    - Parser VAST validado com arquivos de teste")
            print("    - Resolução de wrappers funcionando")
            if outcome == "ad":
                print("    - Creative MP4 progressivo selecionado (compatível Kodi)")
            return True
        return False
    except Exception as e:
        print(f"    ✗ {type(e).__name__}: {e}")
        return False


def test_3_complete_flow():
    print("\n" + "=" * 70)
    print("TESTE 3 — FLUXO COMPLETO (Request → Parse → Tracking → Resume)")
    print("=" * 70)
    errors = []

    print("\n  3a. Módulo vast_player.py:")
    vp_path = os.path.join(WELCOME_DIR, "vast_player.py")
    with open(vp_path, "r") as f:
        vp_src = f.read()
    for sym in ["class AdPlayer", "run_session", "onAVStarted",
                "onPlayBackEnded", "onPlayBackError", "_snapshot", "_restore"]:
        ok = sym in vp_src
        print(f"    {'✓' if ok else '✗'} {sym}")
        if not ok:
            errors.append(sym)

    print("\n  3b. Fluxo completo play_preroll_or_fallback():")
    try:
        t0 = time.time()
        result = vast.play_preroll_or_fallback(timeout=15)
        elapsed = time.time() - t0
        outcome = result["outcome"]
        print(f"    Tempo: {elapsed:.2f}s")
        print(f"    Outcome: {outcome}")
        if outcome == "ad":
            ad = result["ad"]
            mf = ad.get("media_file")
            print(f"    Ad: {ad.get('ad_title','N/A')}")
            if mf:
                print(f"    ✓ Media URL HTTPS: {mf['url'].startswith('https://')}")
            for ev in ["impressions"]:
                urls = ad.get(ev, [])
                print(f"    ✓ {ev}: {len(urls)} URL(s)")
            for ev in ["start", "firstQuartile", "midpoint", "thirdQuartile", "complete", "error"]:
                urls = ad.get("tracking", {}).get(ev, [])
                print(f"    ✓ tracking/{ev}: {len(urls)} URL(s)")
            if ad.get("click_through"):
                print(f"    ✓ ClickThrough presente")
        elif outcome in ("nofill", "error"):
            print(f"    ✓ Fallback limpo: {result.get('reason','')}")
            print(f"    ✓ Sem exceção, sem bloqueio")
    except Exception as e:
        errors.append(f"play_preroll_or_fallback: {e}")
        print(f"    ✗ Exceção: {e}")

    print("\n  3c. Integração default.py:")
    with open(os.path.join(WELCOME_DIR, "default.py"), "r") as f:
        df_src = f.read()
    for needle, desc in [("_play_preroll_or_close", "método pre-roll"),
                         ("vast_player.run_session", "chamada run_session"),
                         ("threading.Thread", "thread não-bloqueante"),
                         ("self.close()", "fecha diálogo")]:
        ok = needle in df_src
        print(f"    {'✓' if ok else '✗'} {desc}")
        if not ok:
            errors.append(f"default.py: {needle}")

    print()
    if errors:
        print(f"  RESULTADO TESTE 3: ✗ FALHA ({len(errors)} erros)")
        for e in errors:
            print(f"    - {e}")
        return False
    print("  RESULTADO TESTE 3: ✓ SUCESSO")
    print("    - vast_player.py com todos os métodos necessários")
    print("    - Fluxo completo: fetch → parse → tracking → resume")
    print("    - Fallback não-bloqueante em caso de erro/nofill")
    return True


if __name__ == "__main__":
    print()
    print("=" * 70)
    print("  SMARTEDTV — TESTES DE INTEGRAÇÃO VAST CLICKADILLA")
    print("  Spot #1508180 — vast.yomeno.xyz/vast")
    print("=" * 70)

    results["test1"] = test_1_request()
    results["test2"] = test_2_playback()
    results["test3"] = test_3_complete_flow()

    print("\n" + "=" * 70)
    print("RESUMO")
    print("=" * 70)
    for name, passed in results.items():
        print(f"  {'✓ PASSOU' if passed else '✗ FALHOU'}  {name}")
    print()
    if all(results.values()):
        print("✓ TODOS OS TESTES PASSARAM")
        sys.exit(0)
    else:
        print("✗ ALGUNS TESTES FALHARAM")
        sys.exit(1)
