#!/usr/bin/env python3
"""Republish the preserved APK immediately before 45996397116. Read-only audit."""
import ast
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from restore_requested_cycle import constant

RUN = '45992589750'
SOURCE = '6b45630cf007191c22f8c74305c3321647527949'
SHA = 'f6ecfb6059bd1afbfadb9bd81065f45887781c1223e2d85b3bf19f748c7f44c6'
PREFIX = 'assets/addons/service.smarted.bootstrap/'
TAG = 'https://vast.yomeno.xyz/vast?spot_id=1508180'


def main(folder):
    apk = folder/'SMARTEDTV-universal.apk'
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    assert digest == SHA, 'Not the exact historical APK recorded in commit 748f79f'
    assert (folder/'SMARTEDTV-universal.apk.sha256').read_text().split() == [digest, 'SMARTEDTV-universal.apk']
    assert SOURCE in (folder/'INSTALLATION.txt').read_text(), 'Wrong artifact source'
    preservation = json.loads((folder/'preservation.json').read_text())
    assert set(preservation['changed']) == {PREFIX+n for n in ('ads_vast.py', 'smart_ads.py', 'ads_admob.py')}
    assert preservation['preserved_entries'] == 8049
    with zipfile.ZipFile(apk) as z:
        assert constant(z.read(PREFIX+'ads_vast.py').decode(), 'VAST_TAG_PADRAO') == TAG
        assert constant(z.read(PREFIX+'ads_admob.py').decode(), 'ENABLED') is False
        interval = constant(z.read(PREFIX+'ads_regra.py').decode(), 'INTERVALO')
        smart = ast.parse(z.read(PREFIX+'smart_ads.py').decode())
        motor = next(n for n in smart.body if isinstance(n, ast.FunctionDef) and n.name == 'motor_anuncio')
        returns = [node for node in motor.body if isinstance(node, ast.Return)]
        assert len(returns) == 1
        assert returns[0].value.elts[0].id == 'MOTOR_VAST'
        assert {'lib/armeabi-v7a/libkodi.so', 'lib/arm64-v8a/libkodi.so'}.issubset(z.namelist())
    assert hashlib.sha256(apk.read_bytes()).hexdigest() == SHA
    report = dict(original_run=int(RUN), original_source=SOURCE, apk_sha256=SHA, apk_bytes=apk.stat().st_size,
                  previous_to_build=45996397116, original_binary_unchanged=True, rebuilt=False, resigned=False,
                  vast_selected=True, vast_tag=TAG, admob_enabled=False, interval_seconds=interval,
                  original_preservation=preservation, no_physical_playback_or_link_fix_claim=True)
    (folder/'restored-previous-audit.json').write_text(json.dumps(report, indent=2)+'\n')
    notes = f'''# Versão anterior à recuperada — build {RUN}

APK ORIGINAL do build imediatamente anterior ao 45996397116, restaurado por solicitação explícita. Sem recompilar, reempacotar ou reassinar. Sem correções posteriores do Brazuca, VAST, tracking, retomada ou inicialização.

Fonte histórica: `{SOURCE}`.
SHA-256: `{SHA}`.
Tamanho: {apk.stat().st_size} bytes. Universal ARM32/ARM64.

VAST original selecionado: `{TAG}`. AdMob desativado. Intervalo original: **{interval} segundos**; a regra posterior sem intervalo do build 45996397116 NÃO foi importada.

A auditoria histórica registra apenas três módulos de anúncios diferentes do APK bruto original e 8.049 entradas preservadas. Nesta restauração, NENHUM byte do APK histórico foi alterado. Assinatura original de teste preservada e verificada pelo pipeline.

Não se afirma que esta versão corrige a obtenção de links ou que foi validada fisicamente nesta execução. A escolha restaura a versão anterior solicitada; não comprova que a causa do erro surgiu no build seguinte. Não desinstale nem limpe seus dados como procedimento automático de restauração; se houver conflito de assinatura/versão, interrompa a instalação e preserve seus dados.

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-original-ads-{RUN}-1/SMARTEDTV-universal.apk)
[Build histórico](https://github.com/edinhoms97-creator/SMARTED/actions/runs/{RUN})
'''
    (folder/'RESTORED-PREVIOUS.md').write_text(notes)
    print('::notice title=Previous original restored audit::'+json.dumps(report))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
