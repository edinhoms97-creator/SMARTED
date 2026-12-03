#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
p=Path(sys.argv[1]);audit=json.loads((p/'preservation.json').read_text());native=json.loads((p/'native-results.json').read_text());tag='smarted-vast-restored-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
s=f'''# SMARTEDTV — restauração seletiva do motor VAST anterior

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

**Validação integral dos gates: {native['all_required_gates_passed']}. APK de validação; não confundir build/publicação com aprovação física.**

Base binária obrigatória: b9cf4f135ea1577553f7cc51d64329860192d9be, SHA-256 fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e. É a referência histórica relatada como funcional, não uma alegação retrospectiva de aprovação nativa/física de VOD+live. Não parte do motor 72d94d1. Comparações exatas dos APKs 97e16a6 e 72d94d1 em history-comparison.json e diffs anexos.

**Rollback:** nenhum vast_lifecycle.py ou live_reopen.py no APK. Restaura reproduzir VOD e live, observadores, tracking/sender Clickadilla, parser Wrapper/InLine, macros, endpoints, decisões/frequência e cinco callbacks do monitor a partir de b9cf4f1. Nenhum launch/run/guarded_exhibit do ciclo rejeitado. Sem registro novo, novo watchdog, nova política de retorno ou cooldown. AdMob desativado, SDK/init/roteamento intactos.

**Somente ajustes necessários:** falha Thread.start devolve False e limpa _em_vast para o cancelamento ORIGINAL; exceção do worker cancela e libera o lock original/flag em finally. VOD pausa temporariamente o mesmo conteúdo enquanto a solicitação original é resolvida; desfaz somente sua própria pausa no mesmo stream. No-fill/HTTP/erro/timeout não são complete e mantêm a recuperação ORIGINAL, sem fallback novo. Somente a retomada live protegida de cd79319 é mantida: há evidência anterior de uma nova abertura após liberação, original ListItem/URL/headers, sem anúncio duplicado. Código dessa retomada não é nova implementação e não altera o motor compartilhado.

Somente quatro entradas APK diferem da base: smart_ads.py, ads_vast.py, vast_live.py e novo live_return.py. {audit['preserved_entries']} entradas idênticas. Manifest, UI/skin, player nativo/DEX, VIP/pagamentos/QR, catálogo, ads_regra.py e ao_vivo.py intactos. Um anúncio por novo conteúdo, intervalo periódico de dois minutos NÃO reintroduzido. Universal ARM32/ARM64, mesmo certificado da base, v1/v2/v3, alinhamento 16KB; reempacotado/reassinado, não reconstruído do zero. Dropbox oficial não alterado; sem merge.

## Testes e limites

Oito regressões controladas de restauração e a suíte npm executadas antes do build do candidato. **Simulações não são prova de reprodução.** Para teste nativo é indispensável criar antes um APK interno instalável; ensaio real do candidato ocorre antes da publicação final, que usa exatamente esse binário, sem recompilar/reassinar após o teste.

Kodi nativo em emulador ARM traduzido, VAST/mídia/HTTP locais. Cinco VOD + cinco live consecutivos antes do reinício; após force-stop/start real sem clear-data, novas aberturas, player404, criativo longo de 55s para testar timeout ORIGINAL, no-fill e HTTP503, seguidos por novas solicitações. Não altera callbacks, flags, regras ou relógios do app para obter aprovação. Observadores e wrappers diagnósticos apenas registram/delegam chamadas originais. Nenhum pixel de produção.

Resultado coletado: {native['passed_attempts']}/{native['native_attempts']} gates; fases terminadas {native['phases_finished']}; cinco VOD e cinco live antes de reiniciar executados: {native['five_vod_and_five_live_before_restart_executed']}.

| Tentativa | Tipo/modo local | Motivo real | Impressão/complete HTTP 204 | Pausa VOD confirmada | Gate |
|---|---|---|---|---|---|
'''
for c in native['cases']:s+=f"| {c['case']} | {c['kind']}/{c['mode']} | {c.get('receipt',{}).get('motivo','sem recibo')} | {c['http_204'].get('impression',0)}/{c['http_204'].get('complete',0)} | {c['vod_request_held']} | {c['passed']} |\n"
s+=f'''
Falhas/cortes/bloqueios não são omitidos: native-results.json, eventos/logs HTTP/Kodi no artefato do run {os.environ['GITHUB_RUN_ID']}. Se gates não passarem, a restauração de código é comprovada separadamente, mas NÃO se declara estabilidade integral aprovada. TV física, catálogo real, inventário real e contabilização Clickadilla NÃO validados. HTTP204 local não prova contabilização do provedor.

Commit final do APK: {os.environ['GITHUB_SHA']}.
SHA-256: {audit['apk_sha256']}.
Bytes: {audit['apk_bytes']}.
'''
(p/'INSTALLATION.md').write_text(s)
