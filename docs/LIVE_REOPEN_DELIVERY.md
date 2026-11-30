# Entrega: somente reabertura nova do canal após VAST

**[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-live-reopen-46536562175-1/SMARTEDTV-universal.apk)**

- Commit do APK: `97e16a6a070ad9c704c560ef084d8445023cdadd`.
- SHA-256: `95fe765af584c353efea064c4af90785c671eef76d9ec574c2c4e80e90bbc648` (confirmado também pelo digest do asset no servidor GitHub).
- 263.247.355 bytes; universal ARM32/ARM64; mesmo certificado da base; assinatura v1/v2/v3 e alinhamento 16 KB verificados.
- [Build/teste/publicação 46536562175](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46536562175): aprovado. O binário publicado é o mesmo ensaiado nesse run, não um reempacotamento posterior com evidência reaproveitada.

## Três ciclos nativos e troca posterior

No Kodi real do emulador Android, usando exclusivamente servidor e mídia locais:

| Ciclo | Fim VAST | Complete recebido HTTP 204 | Liberação do anúncio | Novas aberturas do canal | Canal com AVStarted/largura/progresso |
|---|---|---:|---|---:|---|
| Live 1 | nativo, concluído | 1 | confirmada antes da abertura | 1 | sim, 320 px e +1,545 s |
| Live 2 | nativo, concluído | 1 | confirmada antes da abertura | 1 | sim, 320 px e +0,543 s |
| Live 3 | nativo, concluído | 1 | confirmada antes da abertura | 1 | sim, 320 px e +0,714 s |

Em cada ciclo houve UMA entrada de VAST, sem repetir anúncio na reabertura. A ordem rastreada foi complete → ad-released → new-play-request → channel-video-confirmed. Os hashes da URL capturada correspondem exatamente às URLs originais do fixture INCLUINDO query, que `getPlayingFile` poderia omitir. As confirmações não foram baseadas em desaparecer uma tela de loading.

**Troca posterior para outro canal:** a operação de isenção anterior foi encerrada; houve nova entrada VAST e impressão/start/quartis recebidos no servidor local, uma vez. Esse QUARTO anúncio atingiu o timeout original de 45,3 s no emulador e NÃO teve complete fabricado. Portanto: três ciclos solicitados de reabertura aprovados e regra normal de anúncios observada na troca posterior; NÃO se afirma que quatro anúncios terminaram normalmente. O VAST e seu timeout não foram alterados para fazer o teste passar.

Limite dos metadados: `Player.Process(videocodec)` retornou o texto literal do infolabel nesse runtime, não um nome real de codec. Não usamos esse campo como prova de codec. A evidência documentada é callback AVStarted, largura numérica de vídeo 320 e relógio nativo avançando. Não é medição visual de quadros em uma TV física.

**TV física, catálogo real e painel do provedor NÃO testados.** Nenhum pixel de produção foi enviado para simular aprovação. VOD não foi reexecutado nesse ensaio nativo; o caminho VOD foi preservado e verificado estruturalmente, além da suíte de regressão existente.

Evidência condensada: `docs/evidence/live-reopen/native-results.json` e `published-apk.json`. Logs/eventos HTTP e nativos completos estão no artefato `live-reopen-candidate` do run.


## Escopo preservado

Base binária exata: `smarted-live-callback-46532120419-1/SMARTEDTV-universal.apk`, SHA-256 `fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e`, confirmada pelo usuário como reproduzindo o anúncio até o final.

O patch NÃO reconstrói a implementação VAST. `ads_vast.py` permanece byte a byte idêntico; `vast_live.reproduzir_live`, suas classes/callbacks, impressões, quartis, complete, tracking, URLs, macros, tags, Wrapper/InLine e watchdogs permanecem textualmente idênticos. O caminho de VOD, seek, AdMob, Manifest, DEX/player nativo, UI/skin e recursos não foi alterado. A auditoria de build rejeita qualquer mudança de entrada APK fora dos três caminhos abaixo e remove apenas os guardas novos para comprovar igualdade da AST original do monitor.

## Alterações dentro do APK

1. `assets/addons/service.smarted.bootstrap/vast_live.py`: somente wrapper `exibir_e_devolver_live`; antes do anúncio captura o canal; depois do receipt `concluido` + `live_native_end_confirmed` chama a abertura nova. Não chama a antiga restauração para conclusão normal. Erro/timeout/no-fill preservam seu caminho anterior.
2. `assets/addons/service.smarted.bootstrap/smart_ads.py`: guardas leves de callbacks para a operação de abertura nova; a janela antiga de 18 s não é armada nessa operação. Sem token, os callbacks executam o código original. Início posterior, inclusive do mesmo canal, aposenta o token e obedece à regra normal de anúncios.
3. Novo `assets/addons/service.smarted.bootstrap/live_reopen.py`: captura em memória do ListItem selecionado (não do item seguinte), preservando URL completa com query/headers e propriedades inputstream. Usa rota original do provedor se efetivamente capturada, sem criar rotas nem substituir hosts. Após complete, encerra o player do anúncio e confirma inatividade, esvazia a playlist anterior e cria uma nova playlist de UM item com UMA chamada `Player.play`. Não usa seek, retries, restauração de posição ou uma sessão nativa anterior.

Os offsets de retomada são zerados SOMENTE no item live reaberto. Uma nova fachada `xbmc.Player` em conjunto com stop/conclusão nativa + nova chamada play exige abertura nativa nova; não se afirma que criar uma fachada Python isoladamente libere um decoder.

## Confirmação e segurança

Sucesso exige callback nativo `onAVStarted` do canal, player de vídeo ativo, largura de vídeo presente e avanço do relógio (o campo codec é registrado, mas não é prova independente neste runtime). Desaparecer o loading não é sucesso. O monitor da reabertura é desativado no finally. Callbacks atrasados do anúncio não limpam o canal já ativo. Uma nova seleção não herda a isenção.

Todos os waits ficam no worker: no máximo 6 s na liberação e o limite original de 20 s na confirmação do canal. Não são mudanças de duração ou watchdog do anúncio. Falhas/timeout são registradas como falha, sem fallback em loop ou complete fabricado. `onPlayBackError` não fornece mensagem detalhada pela API Python; o log marca o callback/etapa e o erro real de transporte/demux permanece no log nativo Kodi. Exceções Python têm classe e mensagem registradas, com URL/token privado redigido.

## Testes controlados

`npm run verify` e `tools/test_live_reopen.py -v`: aprovados; 10 testes novos. Incluem três ciclos de reabertura, preservação de URL/query/headers/inputstream, stop antes de uma única abertura, vídeo e progresso, loading sem sucesso, erro nativo/exceção, liberação falha sem nova abertura, callbacks atrasados, isenção por operação e início posterior do mesmo/outro canal sem isenção. Não equivalem a TV física.

## Arquivos de implementação e validação no repositório

- `.github/workflows/build-universal-apk.yml`
- `android-build/live-reopen/live_reopen.py`
- `tools/patch_live_reopen.py`, `tools/build_live_reopen.sh`
- `tools/test_live_reopen.py`
- `tools/native_live_vast_probe.py` (opção explícita de ensaio do novo candidato, sem mudar os ensaios anteriores)
- `tools/native_live_reopen_script.py`
- `tools/live_reopen_results.py`, `tools/live_reopen_notes.py`
- `tools/verify.sh`

Sem merge e sem sobrescrever a distribuição oficial. APK reempacotado e reassinado com o certificado da base; não se recompilou Kodi/DEX/recursos.
