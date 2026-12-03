# Ciclo VAST — candidato entregue; validação integral pendente

**Não considero a estabilização encerrada:** a suíte nativa terminou os 20 ciclos com limpeza e conteúdo recuperado, mas houve dois timeouts de reprodução VOD. O candidato passou 18/20 gates de resultado esperado; isso não significa 18 anúncios concluídos.

[Baixar APK universal de validação](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-vast-lifecycle-46563427438-1/SMARTEDTV-universal.apk) · [Release/evidências](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-vast-lifecycle-46563427438-1)

- Commit exato do APK: `72d94d16a90164403603739899016350ed1a367e`.
- Implementação de aplicação: `6490a5c8b4094fd4e64eee4560efa466227a869d` (idêntica no APK final; commits posteriores até o build ajustaram somente ferramentas, laboratório e evidência).
- SHA-256: `edf5d56549df925912f1be8db96be72b756556587082b9f61c7541875888c2fd`.
- Tamanho: **263.259.746 bytes**. Digest conferido com o asset publicado na API GitHub, além do checksum gerado no CI.
- Universal **ARM32/ARM64**, assinatura v1/v2/v3, alinhamento 16KB e mesmo certificado da última base entregue. Reempacotado/reassinado; não reconstruído do zero.
- **8.051 entradas preservadas byte a byte**. No APK, somente `smart_ads.py`, `ads_vast.py`, `vast_live.py` e novo `vast_lifecycle.py`, todos em `assets/addons/service.smarted.bootstrap/`.

## Base e limites do diagnóstico

Base binária obrigatória: última entrega `cd79319d50581237db7629160b719a8317c3a9f8`, release `smarted-restored-ads-live-46548440171-1`, SHA-256 `d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c`.

Implementação de aplicação: `6490a5c8b4094fd4e64eee4560efa466227a869d`. Primeiro build/ensaio: https://github.com/edinhoms97-creator/SMARTED/actions/runs/46557166338 . Nove casos nativos inteiramente coletados passaram; a coleta do host terminou em 1200s durante o décimo anúncio, antes de seu terminal. Não houve fase após reinício. O teste não foi declarado integralmente aprovado. A publicação automática inicial falhou com HTTP 403 na criação da release; o APK ficou preservado no artefato do run.

Segunda coleta: https://github.com/edinhoms97-creator/SMARTED/actions/runs/46560884843 , commit `6eb48af214a7f7848fe29b09042f46764ba513ed`. Mesmas alterações de aplicação; somente coleta menos intrusiva, dez testes e ferramentas/relatório atualizados. Dois VODs inteiramente coletados passaram. A terceira tentativa (live) foi interrompida pela fixture após aproximadamente 41s de execução do anúncio, **antes** do limite original de 45s mais restauração; flag/lock ativos nessa leitura não comprovam travamento permanente. Não houve fase após reinício. Remover consultas nativas do observador diagnóstico não resolveu sozinho o problema do laboratório. APK dessa coleta: `66f850ba1f612d22dcb0cafd1d3866b6707c2e64ddf5d5565ebfe038473704ed`, publicado como candidato, não aprovação.

Inspeção forense dos artefatos confirmou um defeito **do servidor da fixture**: `GET /case/.../vod.mp4` era mapeado para a mídia local, mas `HEAD` na mesma URL devolvia `404`; Kodi registrava `CCurlFile::Stat ... Timeout was reached(28)` em consultas dessas URLs. Os registros estão em `evidence/vast-lifecycle/lab-head-alias-defect.json`. O log também contém `MediaCodec InstanceGuard locked`; isso não permite atribuir a causa da TV física nem separar isoladamente todos os efeitos de codec do servidor defeituoso. Posições aparentes maiores que a duração do criativo nessas coletas não são aceitas como certificação da precisão do tracking de progresso.

Terceira coleta: https://github.com/edinhoms97-creator/SMARTED/actions/runs/46563427438 , commit `72d94d16a90164403603739899016350ed1a367e`. Aplicação/patcher idênticos a `6490a5c`; corrigidos somente o servidor de teste (HEAD/GET/Range), ordem do RepeatOne da fixture para não concorrer com RepeatOff do anúncio, orçamento de observação do ciclo completo e execução da fase após reinício mesmo se a primeira fase terminar com erro explícito. **Nenhum timeout/watchdog do aplicativo foi aumentado.** Teste local HTTP real cobre os três métodos antes do ensaio Android. Resultado final: duas sequências completas, 20 ciclos coletados, 18 gates aprovados; dois timeouts reais tratados sem complete fictício. Detalhes abaixo.

Não há rastreamento da TV física que permita atribuir uma causa única às falhas intermitentes relatadas. A inspeção identificou falhas concretas de ciclo; testes controlados demonstram os mecanismos abaixo, não sua incidência no aparelho.

| Risco anterior demonstrável | Ajuste restrito |
|---|---|
| `_em_vast=True` antes de `Thread.start()`, sem desfazer na falha de criação | Aquisição não bloqueante, limpeza de flag/lock/reserva também se a thread não iniciar |
| Exceção dentro de `abrir_anuncio` podia pular cancelamento/finalização posteriores ao `finally` antigo | Finalização da tentativa em `finally`, mesmo com erro do anúncio, log ou persistência |
| `mostrar_preroll` registrava exibição ao receber apenas “worker iniciado”, concorrendo com cancelamento/no-fill | Worker registra somente após início nativo confirmado; não se registra no retorno assíncrono de lançamento |
| Observador VOD criado no worker usava `time.sleep`; callbacks pendentes do Kodi precisam ser drenados no criador | `xbmc.sleep`, posse por AVStarted do criativo, fim somente por ended genuíno, desativação do observador em finally |
| Janela de retorno correspondente podia aceitar callbacks repetidos e não registrava a chave usada pela deduplicação do início | Retorno correspondente consome a janela uma vez e atualiza a deduplicação existente |
| Tentativa manual duplicada no mesmo interpretador podia disputar o player | Guarda não bloqueante em `exibir_e_devolver`; não há alegação de lock global entre interpretadores Kodi diferentes |
| Fixture antiga avançava com worker ativo e classificava a recuperação anterior como próximo VOD | Fixture nova não avança sem liberar o worker anterior; se houver pendência, interrompe e relata erro |

A fila controlada de callbacks reproduz `interrompido` sem complete no contrato VOD anterior e `concluido` com um complete no candidato. Isso **não** é um callback nativo nem recibo HTTP: ver `evidence/vast-lifecycle/controlled-callback-comparison.json`.

## Política e preservação

- Uma tentativa por novo conteúdo; `ads_regra.py` e seu intervalo zero continuam intactos. Nenhuma inserção periódica de dois minutos.
- Impression/start somente após AVStarted do anúncio; complete somente no ended real. Falha/stop/EOF/timeout não geram complete. Sender, macros, URLs e parser Wrapper/InLine preservados.
- Locks de tentativa e de exibição não esperam no thread principal. Não há timer que abandone um worker vivo e permita dois anúncios simultâneos. Permanecem os limites originais de rede, início, execução e restauração.
- Falhas recebem estado terminal e usam a recuperação existente uma vez. Não sobrescrever conteúdo identificado como substituído pelo usuário. A rotina `restaurar` existente não foi reimplementada; seu corpo original foi renomeado e chamado por uma guarda de operação única.
- Em live, `live_return.py` permanece byte a byte: metadados completos do item, stop/liberação, uma nova abertura e confirmação nativa. O wrapper recebe apenas instrumentação e marcação da recuperação já iniciada.
- AdMob continua desativado; nenhum SDK, init ou roteamento novo. UI/skin, Manifest, player nativo/DEX, VIP/pagamentos/QR, catálogo, endpoints, DNS/TLS e Dropbox oficial não alterados. Nenhum merge.
- APK reempacotado/reassinado, não recompilado do zero; gates de certificado, arquiteturas, alinhamento e preservação ZIP aprovados no build final.

Arquivos de aplicação autorizados no APK: `assets/addons/service.smarted.bootstrap/{smart_ads.py,ads_vast.py,vast_live.py,vast_lifecycle.py}`. Os demais arquivos desta mudança são ferramentas de patch/build, teste, workflow e evidência. O patch exige o SHA exato da base, compara todas as entradas ZIP e protege via AST as definições fora da lista de ciclo VAST.

## Testes

### Controlados — executados localmente

`python3 tools/test_vast_lifecycle.py -v`: **11 testes aprovados**. Incluem 30 tentativas sequenciais em duas sessões simuladas, mais dez lançamentos com worker real e barreira controlada para confirmar que lançar não equivale a exibir; exceção ao criar thread; falha de persistência; duplicatas; restauração única; distinção de XML/rede/HTTP/no-fill/timeout; ended/error/stop/EOF sem fim fictício e HEAD/GET/Range equivalentes na fixture. O teste de falha Thread.start executa também o monitor anterior e reproduz a flag presa antes da correção. Evidência: `evidence/vast-lifecycle/controlled-tests.txt`.

`npm run verify`: aprovado localmente e no CI final, incluindo os 11 testes de ciclo. A simulação de 30 tentativas e os dez lançamentos com barreira são modelos controlados, não sessões reais Android.

### Nativos — coleta concluída; aprovação parcial

Kodi real em emulador Android 11/API 30, host x86_64 com tradução ARM; mídia/VAST/servidor HTTP locais. Isso não é execução em TV ARM física. Dez tentativas por sessão: VOD, outro VOD, live, outro canal, VOD, erro de player HTTP 404, live sem inventário simulado, XML inválido, HTTP 503, novo VOD. Repetição após force-stop/start **real do aplicativo**, sem limpar dados; especial atenção às posições 1/2/3/10. A fase só avança após limpeza do worker. O relatório não transforma ack, EOF ou duração em evidência de playback.

Resultado revisto, baseado nos eventos brutos e nos recibos HTTP do servidor local:

| Resultado dos 20 ciclos | Quantidade |
|---|---:|
| Anúncio com ended nativo e um complete | 10 |
| Anúncio iniciado com timeout, sem complete; conteúdo recuperado | 2 |
| Sem criativo, controlado/local | 2 |
| Falha controlada anterior ao início (player404/XML/HTTP503) | 6 |
| Estado terminal + flag/lock liberados + conteúdo correto observado | **20/20** |
| Gates de resultado esperado aprovados | **18/20** |

Foram observadas **12 impressões**, uma por início nativo, e **10 completes**, todos posteriores ao callback ended real do respectivo worker. Os oito casos sem início não tiveram impressão. As quatro retomadas live preenchidas tiveram uma liberação, uma abertura nova e confirmação de vídeo/progresso cada. A fase após reinício usou force-stop/start real, retorno `Status: ok` / `LaunchState: COLD`, execução do addon confirmada e **sem clear-data**.

| Sessão/tentativa | Tipo | Resultado | Impressão/complete HTTP 204 | Gate |
|---|---|---|---|---|
| p1-01-ok | vod | completed / concluido | 1/1 | PASS |
| p1-02-ok | vod | completed / concluido | 1/1 | PASS |
| p1-03-ok | live | completed / concluido | 1/1 | PASS |
| p1-04-ok | live | completed / concluido | 1/1 | PASS |
| p1-05-ok | vod | completed / concluido | 1/1 | PASS |
| p1-06-player404 | vod | failed / nao-iniciou | 0/0 | PASS |
| p1-07-nofill | live | no-fill / vast-sem-criativo | 0/0 | PASS |
| p1-08-badxml | vod | failed / vast-sem-criativo | 0/0 | PASS |
| p1-09-http503 | live | failed / tag-sem-resposta | 0/0 | PASS |
| p1-10-ok | vod | timeout / timeout-anuncio | 1/0 | NÃO APROVADO |
| p2-01-ok | vod | completed / concluido | 1/1 | PASS |
| p2-02-ok | vod | completed / concluido | 1/1 | PASS |
| p2-03-ok | live | completed / concluido | 1/1 | PASS |
| p2-04-ok | live | completed / concluido | 1/1 | PASS |
| p2-05-ok | vod | timeout / timeout-anuncio | 1/0 | NÃO APROVADO |
| p2-06-player404 | vod | failed / nao-iniciou | 0/0 | PASS |
| p2-07-nofill | live | no-fill / vast-sem-criativo | 0/0 | PASS |
| p2-08-badxml | vod | failed / vast-sem-criativo | 0/0 | PASS |
| p2-09-http503 | live | failed / tag-sem-resposta | 0/0 | PASS |
| p2-10-ok | vod | completed / concluido | 1/1 | PASS |

### O que ainda não foi resolvido/certificado

1. **Timeouts nativos em `p1-10-ok` e `p2-05-ok`**, ambos VOD com criativo local conhecido. Não foram convertidos em sucesso. Os dois recuperaram o conteúdo e liberaram a tentativa. Depois de `p2-05-ok`, os ciclos 6–10 prosseguiram **sem outro reinício**, e `p2-10-ok` concluiu seu anúncio. Isso comprova recuperação dessa falha no laboratório, não ausência total de falhas de reprodução.
2. O argumento de playhead dos dez eventos complete excedeu a duração declarada de 6s no relógio nativo observado. Todos tiveram ended genuíno; os quartis coletados não excederam a duração declarada. **Precisão do playhead, comportamento de reprodução/codec e sua contabilização não estão certificados.** Não substituí relógio nativo por tempo fabricado, não forcei complete e não aumentei timeouts para esconder o resultado.
3. **Causa única na TV física permanece não comprovada.** Riscos de limpeza/registro/callbacks foram corrigidos e testados; não se atribui automaticamente todo timeout ao servidor, isenção de retorno, aparelho, rede ou provedor. O defeito HEAD da fixture foi demonstrado e corrigido separadamente; ele não explica por si só os dois timeouts restantes.
4. **Não validados:** TV física, catálogo real, inventário real, rede do usuário e painel Clickadilla; também não há certificação de todas as trocas rápidas com resolução de conteúdo em voo ou concorrência entre interpretadores Kodi diferentes. Não se afirma eliminação universal de races fora do cenário observado.
5. HTTP 204 é do servidor local; **nenhum pixel de produção** foi enviado para simular aprovação. O APK é candidato de validação, não promoção automática da versão oficial. Dropbox oficial e PRs não foram alterados/mesclados.

## Evidência e rastreabilidade

Em `docs/evidence/vast-lifecycle/`:

- `published-apk.json`: SHA/digest servidor, bytes, base/commit do APK e preservação.
- `preservation.json`, `signatures-and-abis.json`: auditoria do binário publicado e assinatura/universalidade.
- `native-results.json`: relatório integral do CI, **incluindo os dois gates não aprovados**.
- `native-results-reviewed.json`: revisão de terminal/liberação/conteúdo, callbacks anteriores ao complete e anomalias de relógio; não transforma contagem de dispatch em recibo do provedor.
- `native-events.jsonl`: trilha nativa completa das duas fases (VAST request/response, criativo, callbacks, tracking dispatch, restauração, liberação e conteúdo).
- `controlled-tests.txt`, `controlled-callback-comparison.json`: testes e comparação controlada antes/depois.
- `first-native-collection.json`, `second-native-collection-reviewed.json`, `lab-head-alias-defect.json`: tentativas anteriores, cortes do coletor e defeito demonstrado do laboratório, sem ocultar insucessos.

Os assets da release incluem também diferenças fonte por módulo, inventário SHA de todas as entradas, assinatura, badging e checksum. Logs HTTP e Kodi completos ficam no artefato `vast-lifecycle-candidate` do run 46563427438. A publicação terminou com sucesso; isso não equivale à aprovação de todos os gates.

Lista integral dos arquivos desta tarefa no repositório: `evidence/vast-lifecycle/modified-files.txt` (inclui ferramentas/documentação, diferentemente dos quatro arquivos de aplicação no APK).
