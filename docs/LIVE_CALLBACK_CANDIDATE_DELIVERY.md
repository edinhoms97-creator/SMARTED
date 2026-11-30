# Entrega: candidato VAST live com conclusão nativa

**[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-live-callback-46532120419-1/SMARTEDTV-universal.apk)**

- Commit do APK: `b9cf4f135ea1577553f7cc51d64329860192d9be`.
- SHA-256: `fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e` — confirmado também pelo digest do asset no servidor GitHub.
- Tamanho: 263.234.967 bytes; universal ARM32/ARM64; mesmo certificado da base; assinatura v1/v2/v3 e alinhamento 16 KB verificados.
- [Build/publicação 46532120419](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46532120419): aprovado. Isso NÃO significa aprovação integral dos testes nativos.

## Resultado real e limites — não é aprovação 3/3

Ensaio em Kodi nativo de emulador, com criativo local de 24 s e sem pixels de produção:

| Ciclo | Resultado | Ended no worker | Complete recebido HTTP 204 | Pedido de retomada |
|---|---|---:|---:|---:|
| Live 1 | concluído, 33,1 s no loop | 1 | 1 | 1, canal confirmado |
| Live 2 | timeout original de 45,0 s | 0 | 0 | 1; recuperação, não conclusão |
| Live 3 | concluído, 22,5 s no loop | 1 | 1 | 1, canal confirmado |
| VOD antes | travamento no fixture | — | 0 | 1 |
| VOD depois | não finalizado na janela do ensaio | — | 0 | 1 observado no rastreamento |

Os dois ciclos live aprovados passaram todos os critérios do gate existente: identidade e duração nativas do anúncio, start/quartis/complete em ordem uma vez, progresso ≥18 s, complete não prematuro e uma retomada confirmada após complete. O servidor local recebeu exatamente UM complete por ciclo aprovado. No live 2 não houve callback de término antes do timeout: não foi inventado complete. A confirmação assíncrona do helper observou a volta do canal, mas o gate estrito não aprovou esse ciclo. **2/3 live aprovados; 2/5 no gate integral, não 3/3 nem 5/5.**

Os segundos do loop não são duração de quadros apresentados e não autorizam conclusão. A prova é callback real + tracking recebido + retomada observada. Teste em TV física, catálogo real e painel do provedor NÃO executado. O ensaio VOD não foi aprovado; suas falhas no fixture não são diagnóstico do VOD perfeito relatado pelo usuário. Nenhuma tentativa de corrigir VOD foi incorporada.

Execução nativa: [46529591617](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46529591617), código `495226a363dcc13b17c60c3263c4fe0a86fdd2fb`. Leitura independente de callbacks e recibos HTTP existentes: [46531349496](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46531349496), sem nova reprodução. Evidência condensada em `docs/evidence/live-callback/native-cycles-and-http-receipts.json`.

### Proveniência do contêiner publicado

A primeira publicação do binário nativamente executado falhou HTTP 403 na criação da release, depois de build/testes. Para não repetir o emulador nem inventar novo ensaio, foi feito reempacotamento com exigência de **igualdade de TODOS os 8.053 hashes de entradas de aplicação** do APK executado. O certificado também foi preservado. O binário nativamente executado tinha SHA `da8780d10b8ec51b97fff32c55c8ba75dc1a05988517222987a50fc530a91491`; o SHA do contêiner entregue difere por metadados ZIP/assinatura. Não se afirma que esse contêiner foi novamente executado. Proveniência e comparação documentadas em `published-apk.json`, `native-lab-status.json` e `all-entries.json` da release.

## Comparação com a base e tentativa anterior

- Base recuperada: 8.051 entradas continuam byte a byte iguais; uma entrada Python alterada e uma nova, sem alterar DEX/player/Manifest/skin/recursos.
- Investigação nativa anterior 46492390103: nenhum complete, nenhum ciclo aprovado. Candidato atual: complete REAL recebido uma vez nos live 1 e 3; terceiro ciclo live ainda não aprovado.
- Primeiro candidato desta implementação 46525313599: 0/3 live reconhecidos. A leitura nativa 46527624616 demonstrou que `onAVStarted` já chegava no worker correto, mas `getPlayingFile()` omitira a query inteira (`ad.mp4?cycle=live-1` → `ad.mp4`). A correção posterior é APENAS de comparação de identidade: mantém URL de reprodução e tracking intactas e rejeita query não vazia divergente. Evidência em `query-identity-diagnostic.json`.
- Não se reincorporou o watchdog-only ineficaz 46471447379.


## Base e escopo

Implementação iniciada em `03dd215`. Base binária exclusiva: `SMARTEDTV-universal.apk` da release `smarted-original-ads-46466727859-1`, SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`. Não reaplica o patch watchdog-only ineficaz 46471447379. Sem merge, sem sobrescrever a distribuição oficial.

## Alterações dentro do APK

- `assets/addons/service.smarted.bootstrap/ads_vast.py`: apenas seleção opcional do executor live em `exibir` e desvio em `exibir_e_devolver` quando o estado original informa `ao_vivo`. O caminho VOD original continua sendo executado.
- Novo `assets/addons/service.smarted.bootstrap/vast_live.py`: observer criado no worker, callbacks entregues por `xbmc.sleep` no mesmo worker, vínculo por URL/onAVStarted (incluindo omissão completa da query por Kodi, sem mudar a URL solicitada), complete autorizado somente por `onPlayBackEnded`. Retomada uma vez; erro/timeout recuperam sem fabricar complete. Troca para outro conteúdo não é sobrescrita.

Não há modificação de `smart_ads.py`, `ao_vivo.py`, watchdog do canal, código original de VOD/reproduzir/restaurar, parser/sender de tracking, URLs VAST/Wrapper/InLine/macros/frequência, AdMob, player nativo, UI/skin/Manifest/recursos. A auditoria compara todas as entradas ZIP e exige apenas os dois caminhos acima. Além disso, remove apenas o desvio live da AST candidata e exige igualdade integral com a AST original.

## Por que a espera de fim mudou somente no live

O teardown nativo pode tornar `isPlayingVideo()` falso antes de entregar `onPlayBackEnded`. A espera antiga de 0,1 s sem bombeamento encerrava o loop com `interrompido`. Agora o worker bombeia callbacks e, se o player desaparece, usa o limite de travamento já existente (6 s), sem transformar essa espera em sucesso. O timeout máximo original (45 s), proteção de progresso e proteção de tela preta permanecem. Nenhuma espera desse caminho é permitida na mainthread; uma chamada live indevida na mainthread é recusada antes de iniciar anúncio.

## Testes disponíveis

- `npm run verify`: aprovado localmente e no CI; inclui testes anteriores e testes novos.
- `tools/test_live_callbacks.py`: 9 testes aprovados; 3 ciclos live modelados com complete único/retorno único, eventos estranhos, EOF/75% sem aprovação, erro/stop/timeout, conteúdo substituído, concorrência/recusa na mainthread, preservação AST e VOD pareado antes/depois para 5 resultados.
- Testes com fonte completa do APK exato, não apenas o contrato selecionado: aprovados no CI.
- Assinatura, alinhamento, universal ARM32/ARM64 e preservação individual de entradas: aprovados no CI.

Os testes controlados não demonstram reprodução nativa nem contabilização no provedor. O ensaio nativo separado usa apenas fixture local. Não há teste em TV física, catálogo real ou painel do provedor; não foram enviados pixels de produção para simular aprovação.

## Ferramentas alteradas no repositório

`.github/workflows/build-universal-apk.yml`, `android-build/live-callback/vast_live.py`, `tools/{patch_live_callbacks.py,build_live_callbacks.sh,test_live_callbacks.py,live_callback_native_status.py,live_callback_notes.py,native_live_vast_probe.py,native_live_vast_script.py,verify.sh}`. As alterações nos dois helpers nativos apenas permitem e rastreiam o candidato auditado; não alteram outros builds.

Ferramentas adicionais: `tools/read_live_callback_evidence.py`, `tools/verify_live_callback_repack.py`. A confirmação live de retomada observa a chamada original por até seus 20 s originais, sem repetir PlayMedia, porque o rastreamento demonstrou que a função original podia retornar com o anúncio ainda atual. Todos esses waits ficam no worker.
