#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);audit=json.loads((folder/'preservation.json').read_text());native=json.loads((folder/'native-results.json').read_text())
tag=f"smarted-restored-ads-live-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
text=f'''# SMARTEDTV — motor de anúncios restaurado; orquestração somente live

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

Base funcional anterior: commit b9cf4f135ea1577553f7cc51d64329860192d9be, release smarted-live-callback-46532120419-1, SHA-256 fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e. Não construir em cima das guardas de 97e16a6 nem importar outras versões.

**Restaurados integralmente, BYTE A BYTE, da base funcional:** smart_ads.py, ads_vast.py, ads_regra.py, ao_vivo.py. Removidos os imports/guardas live_reopen dos cinco callbacks compartilhados e a substituição da janela original de retorno. O módulo live_reopen.py anterior não existe neste APK. Solicitação/decisão/frequência, VOD/AdMob e monitor compartilhado não recebem patches. Comparação exata com a versão 97e16a6 em ad-behavior-comparison.json e rejected-*.diff. As alterações identificam riscos reproduzíveis e diferenças exatas, não fingem provar uma causa única no aparelho sem rastreamento físico.

**Somente live:** vast_live.py muda apenas o wrapper para guardar o canal antes do anúncio e, após receipt concluido + fim nativo + complete original, chamar novo live_return.py. reproduzir_live inteiro/callbacks/watchdogs, seleção, Wrapper/InLine, URLs/macros, impression/start/complete e sender Clickadilla ficam idênticos. Falha de import/captura do canal não pode impedir a chamada original de anúncios.

Retomada: stop/liberação do anúncio, nova playlist com o item/URL original completo e UMA chamada Player.play, sem seek nem retry. Sucesso exige AVStarted, largura nativa de vídeo e avanço do tempo. Exceção de anúncio usa SOMENTE o ciclo _em_vast JÁ EXISTENTE enquanto a operação está em andamento. Não há novos tokens, hooks/monkeypatches de callbacks, atribuições ao estado global do motor ou janelas novas. A janela original de retorno de 18s, com chave do canal, foi preservada EXATAMENTE como na base: a troca para outro canal segue a decisão original. Erros/no-fill/timeouts do anúncio usam o código original de recuperação.

{audit['preserved_entries']} entradas da base preservadas; únicas alterações APK: vast_live.py (wrapper live) + novo live_return.py. Manifest, player/DEX, skin/UI e demais recursos idênticos. Universal ARM32/ARM64, alinhamento 16KB, assinatura v1/v2/v3, MESMO certificado da base. Reempacotado/reassinado, não recompilado do zero.

## Testes efetivamente executados

Suíte local e CI + 9 regressões novas: isolamento de captura com falha, regras ORIGINAIS de decisão em live e VOD, nenhum hook/token novo, três reaberturas controladas/URL/parâmetros preservados e falhas sem sucesso fictício. Modelos não são validação física.

Kodi/emulador com fixture local: status {native['native_status']}; 3 live aprovados: {native['three_live_cycles_passed']}; novo anúncio na troca posterior: {native['later_different_channel_normal_ad_observed']}; VOD antes/depois ambos aprovados: {native['vod_before_after_native_passed']}; impressões únicas em todos os ciclos coletados: {native['all_observed_impressions_once']}.

| Ciclo | Resultado | Impressões HTTP 204 | Complete HTTP 204 | Gate aprovado |
|---|---|---:|---:|---|
'''
for c in native['cycles']:
    text+='| '+c['cycle']+' | '+str(c['receipt'].get('motivo','não coletado'))+' | '+str(c['http_204_receipts'].get('impression',0))+' | '+str(c['http_204_receipts'].get('complete',0))+' | '+str(c['passed'])+' |\n'
text+=f'''
Resultados completos em native-results.json, inclusive falhas. Sucesso do build/publicação não significa aprovação dos gates de playback. **TV física, catálogo real e contabilização no painel Clickadilla NÃO validados.** Recibos de teste são do servidor HTTP local; não se afirma contabilização de produção, nem se enviam pixels de produção para simular aprovação.

Commit da correção/APK: `{os.environ['GITHUB_SHA']}`.
SHA-256: `{audit['apk_sha256']}`.
Tamanho: {audit['apk_bytes']} bytes.
'''
(folder/'INSTALLATION.md').write_text(text)
