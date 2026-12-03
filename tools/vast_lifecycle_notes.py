#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
p=Path(sys.argv[1]);audit=json.loads((p/'preservation.json').read_text());native=json.loads((p/'native-results.json').read_text())
tag='smarted-vast-lifecycle-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
s=f'''# SMARTEDTV — estabilização restrita ao ciclo VAST

[Download universal APK](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

**Candidato de validação, não certificação de estabilidade na TV física.**

Base exata: última entrega cd79319d50581237db7629160b719a8317c3a9f8, APK SHA-256 d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c.
Commit desta correção: {os.environ['GITHUB_SHA']}.
SHA-256 final: {audit['apk_sha256']}; {audit['apk_bytes']} bytes.

## Diagnóstico e alterações

Riscos demonstrados no código/controlados, não causa única comprovada do aparelho: _em_vast era marcado antes de Thread.start sem limpeza na falha; exceção no anúncio podia pular cancelamento/finalização; registro de anúncio ocorria ao lançar worker, antes do início nativo, concorrendo com cancelamento/no-fill. VOD criava observador no worker mas dormia com time.sleep, sem drenar a fila de callbacks do Kodi; teste controlado reproduz ausência de ended e mostra correção com xbmc.sleep. A causalidade na TV física não foi medida.

Correção: posse não bloqueante da tentativa, finally de locks/flags/reserva, registro somente com início nativo, inicialização sem reserva antiga, retorno correspondente consumido uma vez. Observador VOD exige AVStarted do criativo, usa leituras nativas de progresso (precisão de playhead não certificada), aceita complete apenas por ended real, mantém os limites existentes e sempre desativa o observador. Erros recebem resultado terminal e recuperação original uma vez, sem completar por relógio/EOF. Logs por tentativa separam rede/HTTP/XML/no-fill/player/timeout e liberação. A fixture longa não muda de caso com worker pendente.

APK: smart_ads.py, ads_vast.py, vast_live.py e novo vast_lifecycle.py; {audit['preserved_entries']} demais entradas idênticas. ads_regra.py e política de uma tentativa por novo conteúdo SEM intervalo periódico preservados; parser Wrapper/InLine, configuração, endpoints, macros e sender/tracking preservados. AdMob continua desativado; nenhum SDK/init/roteamento implementado. live_return.py, ao_vivo.py, player nativo/DEX, Manifest, UI/skin, VIP/pagamentos/QR e demais recursos intactos. Fonte/diffs/sha de todas as entradas nos anexos. Não recompilado do zero: APK reempacotado e reassinado com mesmo certificado da base, universal ARM32/ARM64, assinaturas v1/v2/v3, alinhamento 16KB.

## Evidência efetivamente obtida

Testes controlados: suíte de regressão + 11 testes novos, incluindo 30 tentativas em duas sessões simuladas, falha Thread.start, falha de persistência, duplicatas, rede/XML/no-fill/timeout, callbacks ended/error/stop/EOF e restauração única. Simulação NÃO é playback nativo.

Kodi nativo em emulador, servidor local, criativo de 6s, sequência de 10 tentativas por sessão com VOD/VOD/live/retorno/troca/mais conteúdos, falhas controladas; host tenta stop+restart real do app sem limpar dados e repetir. Resultado coletado: {native['passed_attempts']}/{native['native_attempts']} gates aprovados; aprovação integral dos gates das duas sessões: {native['twenty_attempts_two_actual_app_sessions_passed']}; fases terminadas: {native['phases_finished']}.

| Tentativa | Tipo | Modo local | Terminal | Impressão/complete HTTP 204 | Gate |
|---|---|---|---|---|---|
'''
for c in native['cases']:
    s+=f"| {c['case']} | {c['kind']} | {c['mode']} | {[t['state'] for t in c['terminal']]} | {c['http_204'].get('impression',0)}/{c['http_204'].get('complete',0)} | {c['passed']} |\n"
s+='\nResultados completos, inclusive falhas e fases interrompidas: native-results.json. **TV física, catálogo real, inventário real e contabilização Clickadilla NÃO validados.** Não se enviam pixels de produção; HTTP 204 é do servidor local. Não afirmar estabilidade física ou ausência total de falhas a partir destes testes. Dropbox oficial não alterado, sem merge.\n'
(p/'INSTALLATION.md').write_text(s)
