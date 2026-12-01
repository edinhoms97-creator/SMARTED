# Estabilização do ciclo VAST — relatório de validação

## Base e limites do diagnóstico

Base binária obrigatória: última entrega `cd79319d50581237db7629160b719a8317c3a9f8`, release `smarted-restored-ads-live-46548440171-1`, SHA-256 `d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c`.

Implementação candidata: `6490a5c8b4094fd4e64eee4560efa466227a869d`. Build/ensaio: https://github.com/edinhoms97-creator/SMARTED/actions/runs/46557166338 . **Resultado nativo e APK final ainda aguardando coleta nesta revisão.**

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
- APK reempacotado/reassinado, não recompilado do zero; certificado, arquiteturas, alinhamento e diferenças ZIP sujeitos aos gates do build.

Arquivos de aplicação autorizados no APK: `assets/addons/service.smarted.bootstrap/{smart_ads.py,ads_vast.py,vast_live.py,vast_lifecycle.py}`. Os demais arquivos desta mudança são ferramentas de patch/build, teste, workflow e evidência. O patch exige o SHA exato da base, compara todas as entradas ZIP e protege via AST as definições fora da lista de ciclo VAST.

## Testes

### Controlados — executados localmente

`python3 tools/test_vast_lifecycle.py -v`: **10 testes aprovados**. Incluem 30 tentativas sequenciais em duas sessões simuladas, mais dez lançamentos com worker real e barreira controlada para confirmar que lançar não equivale a exibir; exceção ao criar thread; falha de persistência; duplicatas; restauração única; distinção de XML/rede/HTTP/no-fill/timeout; ended/error/stop/EOF sem fim fictício. Evidência: `evidence/vast-lifecycle/controlled-tests.txt`.

`npm run verify`: aprovado na implementação candidata, incluindo os nove testes então existentes. O décimo teste foi acrescentado depois ao código de teste, sem alterar o APK candidato.

### Nativos — em andamento

Kodi real em emulador Android, mídia/VAST/servidor HTTP locais. Dez tentativas por sessão: VOD, outro VOD, live, outro canal, VOD, erro de player HTTP 404, live sem inventário simulado, XML inválido, HTTP 503, novo VOD. Repetição após force-stop/start **real do aplicativo**, sem limpar dados; especial atenção às posições 1/2/3/10. A fase só avança após limpeza do worker. O relatório não transforma ack, EOF ou duração em evidência de playback.

**Não validados:** TV física, catálogo real, disponibilidade real de inventário, rede do usuário e contabilização Clickadilla. HTTP 204 local não prova contabilização do provedor. Nenhum pixel de produção é usado para simular aprovação. Timeout está coberto por teste controlado; só será chamado de resultado nativo se constar na coleta.
