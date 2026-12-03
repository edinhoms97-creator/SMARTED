#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);audit=json.loads((folder/'preservation.json').read_text());native=json.loads((folder/'native-results.json').read_text())
tag=f"smarted-live-reopen-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
text=f'''# SMARTEDTV — somente reabertura nova do canal após complete

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

Base: APK cujo VAST o usuário confirmou chegar ao fim, release smarted-live-callback-46532120419-1, SHA-256 fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e.

Não refaz VAST: reproduzir_live e seus callbacks, tracking Clickadilla/impression/complete, duração, watchdogs, URL/tag/Wrapper/InLine/macros permanecem exatamente iguais. ads_vast.py inteiro idêntico à base. Erros/timeout/no-fill conservam a recuperação anterior. VOD e AdMob mantêm o código original. Manifest, player nativo, UI, skin e demais recursos preservados.

Somente após receipt concluido + native-ended: captura prévia do ListItem/rota ORIGINAL do canal, stop do anúncio, espera limitada de liberação nativa no worker, NOVA playlist de um item e UMA chamada Player.play. Mantém URL completa, parâmetros, headers e propriedades inputstream; usa rota original do provedor se ela estiver de fato disponível, nunca inventa endpoints. Sem seek nem reuso da sessão anterior. Confirma onAVStarted, vídeo com largura/codec e progresso de tempo antes de declarar sucesso. Falha real do player é registrada, sem retry ou sucesso fictício.

Exceção de anúncio é de UMA operação, por Started/AVStarted do mesmo canal, não uma janela global: um início posterior, inclusive do mesmo URL, aposenta o token e volta às regras normais. Callbacks terminais atrasados do anúncio não limpam o novo canal ativo. A janela antiga de 18s deixa de ser usada somente nessa reabertura nova; demais caminhos/frequência continuam originais.

APK: vast_live.py muda apenas wrapper de retomada; smart_ads.py ganha guardas estritamente condicionados ao token; novo live_reopen.py. {audit['preserved_entries']} entradas da base idênticas, inventário individual em all-entries.json. Comprovação automática de preservação do corpo de reprodução VAST e AST original do monitor após remover somente as guardas.

Testes controlados: 3 ciclos completos de reabertura, URL/params/headers preservados, stop antes de uma única abertura, confirmação de vídeo/progresso (loading não basta), troca posterior e mesma URL sem nova isenção, callbacks atrasados, erros/falhas sem mascarar e nenhum play se o player não liberar. Não equivalem a TV física.

Resultado nativo Kodi/emulador: `{native['native_status']}`; três ciclos live aprovados: `{native['three_live_cycles_passed']}`; anúncio normal observado ao abrir outro canal depois: `{native['later_different_channel_normal_ad_observed']}`. Detalhes de TODOS os ciclos em native-results.json. Publicação do candidato não é aprovação de ensaio que falhar. TV física, catálogo do usuário e painel do provedor NÃO testados; zero pixels de produção para simular aprovação.

Universal ARM32/ARM64, alinhamento 16KB, assinatura v1/v2/v3 com MESMO certificado da base. Reempacotado/reassinado, sem recompilar Kodi/DEX/Manifest. Não altera a distribuição oficial.

Commit do APK: `{os.environ['GITHUB_SHA']}`.
SHA-256: `{audit['apk_sha256']}`.
Tamanho: {audit['apk_bytes']} bytes.
'''
(folder/'INSTALLATION.md').write_text(text)
