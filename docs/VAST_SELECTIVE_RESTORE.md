# SMARTEDTV — restauração seletiva do VAST anterior

## Resultado — restauração auditada; estabilidade REPROVADA (8/20)

**A solicitação não está integralmente resolvida. Não há APK final aprovado.** O candidato restaura o motor anterior, mas falhou na validação de estabilidade. Nenhum novo patch especulativo foi adicionado para encobrir o resultado. Não é recomendado como atualização de produção.

[Baixar candidato NÃO APROVADO — SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-vast-restored-46582901521-1/SMARTEDTV-universal.apk)

- Base do motor: `b9cf4f135ea1577553f7cc51d64329860192d9be`.
- Commit de geração/teste do APK: `b588034f42bdaa542ad0e91d46b25de81bacd4d6`.
- SHA-256 do candidato: `ddf0d48dcb13865aef4dfb0892d6da7485880946159ee327fecc4aa965484483`.
- Tamanho: **263.247.355 bytes**. Digest do asset GitHub `816039532` coincide com o build.
- [Execução Android e artefato bruto](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46582901521), job `142421624439`, artefato `restored-vast-stability-candidate`.
- Somente quatro entradas APK alteradas, **8.050 preservadas**. Universal ARM32/ARM64, mesmo certificado da base, assinaturas v1/v2/v3 e alinhamento 16KB verificados. APK reempacotado e reassinado; não reconstruído do zero.

Foram executadas **20 tentativas nativas reais com VAST/mídia HTTP locais**, em duas sessões separadas por force-stop/start real, sem clear-data. Na primeira sessão: cinco VOD e cinco live consecutivos. Na segunda: novas aberturas, falha player404, timeout original, no-fill, HTTP503 e tentativas seguintes. Isso não é teste de catálogo/inventário real, TV física ou contabilização Clickadilla.

**8/20 gates passaram: cinco conclusões live e três recuperações esperadas (player404, timeout controlado e HTTP503). Não são oito anúncios concluídos.** Nenhum dos oito VOD preenchidos concluiu. Três live preenchidos de seis segundos também terminaram em timeout. A pausa VOD não foi confirmada durante a solicitação em três tentativas, inclusive no-fill. Todos os 20 ciclos terminaram, liberaram lock/flag, fizeram um único pedido e devolveram o conteúdo correto; isso NÃO aprova a execução de anúncios.

O ensaio comprova falhas neste laboratório, não sua causa no aparelho do usuário. Não autoriza atribuir o problema a rede/provedor, inventar conclusão por EOF/tempo, aumentar watchdog ou importar o ciclo rejeitado. A análise física/causal e a correção estável permanecem pendentes.

## Referência obrigatória e histórico analisado antes da alteração

- Referência de motor: `b9cf4f135ea1577553f7cc51d64329860192d9be`, release `smarted-live-callback-46532120419-1`, APK SHA-256 `fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e`.
- Essa é a última referência anterior a `97e16a6` registrada no histórico como confirmada pelo usuário para execução de anúncios. Não há registro suficiente para inventar certificação retrospectiva de cinco VOD e cinco live físicos nessa versão. A execução do candidato restaurado precisa ser testada separadamente.
- `cd79319d50581237db7629160b719a8317c3a9f8` preservou `smart_ads.py`, `ads_vast.py`, `ads_regra.py`, `ao_vivo.py` byte a byte dessa referência. Alterou somente retorno live protegido. Há evidência anterior de reabertura única/liberação/vídeo; por isso somente esse ajuste live é mantido.
- `97e16a6a070ad9c704c560ef084d8445023cdadd`: introduziu dependência/imports e guardas do helper live nos cinco callbacks compartilhados, mutação de sessão/token e captura antes do pedido sem isolamento. Não é usado como base nem importado.
- `72d94d16a90164403603739899016350ed1a367e`: APK continha a implementação de `6490a5c` (launch/run/guarded_exhibit, novos observadores/registro/flags e módulo vast_lifecycle.py). A comparação do histórico mostra que o commit 72d94d1 em si ajustou principalmente ferramentas/laboratório; a alteração de motor está em seu ancestral 6490a5c. **Todo esse ciclo novo é removido do APK restaurado.**

A base do novo builder é o binário b9cf4f1 pelo SHA obrigatório, não um rollback parcial sobre o APK comprometido. Os scripts rejeitados continuam apenas como histórico e regressões no repositório; não são empacotados nem executados no novo perfil.

## Alterações de aplicação — lista estrita

1. `assets/addons/service.smarted.bootstrap/smart_ads.py`: somente proteção da falha de `Thread.start()` (devolve False para o cancelamento original), cancelamento em exceção do worker e finally incondicional de `_em_vast`. Mantidos lock, decisão, frequência/registro, janela original e os cinco callbacks originais. Sem novo monitor, token, mutex global ou inicialização de SDK.
2. `assets/addons/service.smarted.bootstrap/ads_vast.py`: somente pausa temporária do VOD capturado enquanto `exibir_e_devolver` resolve o pedido original; finally desfaz só sua própria pausa no mesmo stream. `reproduzir`, observadores, parser, tracking Clickadilla/sender/macros, limites, URLs e `restaurar` permanecem originais. Em sucesso a recuperação é a existente; em no-fill/HTTP/parsing/erro/timeout é a política original, sem complete falso nem fallback inventado. Não interfere com a rota live original, que retorna antes da pausa VOD.
3. `assets/addons/service.smarted.bootstrap/vast_live.py`: mantém apenas as duas inserções protegidas de captura/retomada de cd79319; reprodução/callbacks/tracking/recuperação de erro intactos em relação a b9cf4f1.
4. `assets/addons/service.smarted.bootstrap/live_return.py`: helper live de cd79319 byte a byte; libera anúncio e faz uma abertura nova com o item original, uma vez, dentro do `_em_vast` original. Sem nova política global de isenção.

`vast_lifecycle.py` e `live_reopen.py` NÃO podem estar no APK. Um anúncio por novo conteúdo e intervalo periódico zero preservados. AdMob continua desativado e seus ramos/SDK/init não são modificados. UI, skin, Manifest, player nativo/DEX, VIP/pagamentos/QR, catálogo, DNS/proxy/TLS e Dropbox oficial intactos. Sem merge.

## Provas e testes executados

- Patcher rejeita base com SHA diferente; compara todas as entradas ZIP e AST das funções fora da lista estrita.
- Auditoria baixa separadamente os binários 97e16a6 e 72d94d1 pelos SHAs exatos, gera diferenças por função e por arquivo e compara com a base b9cf4f1.
- Oito testes controlados executados localmente: escopo; flag presa reproduzida no monitor anterior e limpa na correção; exceção cancela e libera lock; VOD retido até resposta; sucesso usa restauração original; erro desfaz sua própria pausa; stream novo e pausa prévia preservados; live não usa a pausa VOD. **Não são prova de playback.**
- `npm run verify` executado localmente, aprovado com skips históricos explícitos.
- Ensaio nativo executado: cinco VOD + cinco live consecutivos sem reiniciar; reinício real sem clear-data; novos pedidos, falha player404, criativo de 55s para atingir timeout original de 45s, no-fill e HTTP503; novas aberturas após falha/timeout. Cada ciclo só muda de rótulo/conteúdo depois de terminar seu worker real.
- Laboratório registra pedido/resposta, criativo, pausa VOD durante a solicitação, callbacks nativos, tracking dispatch e recibos HTTP locais, receipt original, liberação/retomada e estado final. Não forja eventos nem altera flags, regras, relógios ou funções de reprodução do APK.

## Ordem dos testes e geração

Testes controlados e checagens de fonte precedem a geração do candidato interno. Testar playback Android exige um APK instalável: o candidato interno é criado somente para o ensaio; o APK final publicado será exatamente o mesmo binário testado, sem reconstruir/reassinar depois. Portanto não se afirma que teste nativo foi executado antes de existir qualquer APK.

Emulador e servidor locais não provam TV física, catálogo, inventário real ou contabilização Clickadilla. Não se enviam pixels de produção. Qualquer limitação, bloqueio ou gate não aprovado será registrado antes da entrega, sem transformar build bem-sucedido ou simulação em aprovação.


## Resultado por tentativa (não confundir recuperação com anúncio concluído)

| Tentativa | Rota / fixture | Motivo original | Impressão / complete (204 local) | Pausa VOD durante pedido/resposta | Gate |
|---|---|---|---|---|---|
| p1-01-ok | vod / ok | travamento | 1 / 0 | confirmada | REPROVADO |
| p1-02-ok | live / ok | concluido | 1 / 1 | não se aplica | passou |
| p1-03-ok | vod / ok | interrompido | 1 / 0 | confirmada | REPROVADO |
| p1-04-ok | live / ok | concluido | 1 / 1 | não se aplica | passou |
| p1-05-ok | vod / ok | interrompido | 1 / 0 | confirmada | REPROVADO |
| p1-06-ok | live / ok | concluido | 1 / 1 | não se aplica | passou |
| p1-07-ok | vod / ok | timeout-anuncio | 1 / 0 | confirmada | REPROVADO |
| p1-08-ok | live / ok | timeout-anuncio | 1 / 0 | não se aplica | REPROVADO |
| p1-09-ok | vod / ok | timeout-anuncio | 1 / 0 | NÃO confirmada | REPROVADO |
| p1-10-ok | live / ok | timeout-anuncio | 1 / 0 | não se aplica | REPROVADO |
| p2-01-ok | vod / ok | interrompido | 1 / 0 | NÃO confirmada | REPROVADO |
| p2-02-ok | live / ok | concluido | 1 / 1 | não se aplica | passou |
| p2-03-player404 | vod / player404 | nao-iniciou | 0 / 0 | confirmada | passou |
| p2-04-ok | vod / ok | interrompido | 1 / 0 | confirmada | REPROVADO |
| p2-05-timeout | live / timeout | timeout-anuncio | 1 / 0 | não se aplica | passou |
| p2-06-ok | live / ok | concluido | 1 / 1 | não se aplica | passou |
| p2-07-nofill | vod / nofill | vast-sem-criativo | 0 / 0 | NÃO confirmada | REPROVADO |
| p2-08-ok | vod / ok | timeout-anuncio | 1 / 0 | confirmada | REPROVADO |
| p2-09-http503 | live / http503 | tag-sem-resposta | 0 / 0 | não se aplica | passou |
| p2-10-ok | live / ok | timeout-anuncio | 1 / 0 | não se aplica | REPROVADO |

Oito anúncios VOD preenchidos falharam: um travamento, quatro interrompidos e três timeouts. Nos oito live com criativo curto houve cinco conclusões e três timeouts inesperados. O live com criativo de 55s atingiu o timeout original de 45s, sem complete, e uma seleção live seguinte pediu e concluiu novo anúncio sem reiniciar (`p2-06-ok`). Após o player404, no-fill e HTTP503, a próxima abertura também emitiu pedido novo; não se transforma o fato de emitir pedido em sucesso de reprodução.

### Tracking e temporização

Foram 20 pedidos/respostas, 18 criativos selecionados (inclui player404), 17 impressões HTTP204 e cinco completes HTTP204. Cada um dos cinco completes ocorreu **depois de `ad-native-ended` real**, seguido por liberação, uma única abertura nova e vídeo do canal confirmado. Ordem e horários brutos em `complete-release-order.json`. Os demais motivos não enviaram complete.

**Precisão temporal NÃO aprovada:** os cinco argumentos de posição enviados ao complete foram 15,797s, 27,780s, 39,972s, 15,379s e 35,109s para criativo de 6s. Não foram corrigidos/clampados para fabricar precisão; limites originais não foram inflados. O ensaio não isola se a causa é tradução ARM, codec/player, fila de callback ou outra condição. Esses números impedem certificar precisão de tracking/contabilização mesmo nos cinco gates live de sequência aprovados. HTTP204 local não prova aceitação Clickadilla.

### Comparação efetiva dos binários rejeitados

- Contra `97e16a6`: diferem cinco entradas (as quatro do candidato mais remoção de `live_reopen.py`). No monitor, voltam os cinco callbacks originais; somente `_disparar` e `_ciclo_vast` mantêm as guardas estreitas descritas acima. `ads_vast.exibir_e_devolver` recebe exclusivamente a retenção VOD; `vast_live.exibir_e_devolver_live`, o retorno live anteriormente evidenciado.
- Contra `72d94d1`: diferem quatro entradas — `smart_ads.py`, `ads_vast.py`, `vast_live.py` e remoção de `vast_lifecycle.py`; o helper `live_return.py` já era igual. São restaurados `mostrar_preroll`, `_talvez_mostrar`, `iniciar_monitor`, reprodução, observadores, baixar/exibir/restaurar e os wrappers originais em vez dos aliases e chamadas de ciclo novo. A lista completa por função está em `history-comparison.json`.
- Contra b9cf4f1: quatro entradas alteradas e 8.050 idênticas. Funções fora das três wrappers/duas guardas autorizadas são preservadas por AST; o `_disparar` teve formatação/comentários normalizados pelo renderizador AST dentro da função, mas seu ramo AdMob não teve mudança semântica. `ads_regra.py`, `ao_vivo.py` e `service.py` têm hashes idênticos; `default.py` não existe nessa pasta da base nem no candidato. Não se afirma que um arquivo inexistente foi validado como presente.

## Evidências reproduzíveis

Pasta [`evidence/vast-selective-restore`](evidence/vast-selective-restore/):

- `native-results.json`: avaliação completa CI; reavaliada localmente a partir de todos os eventos e recibos HTTP com resultado idêntico.
- `native-lab-events.jsonl` e `native-lab-http.jsonl`: 438 eventos e 794 registros HTTP locais, com fases, pedidos/respostas, seleção de criativo, pausas, callbacks, tracking e estados finais de cada tentativa.
- `independent-audit.json` e `complete-release-order.json`: contagens independentes, gates recusados e ordem dos cinco retornos live.
- `preservation.json`, `history-comparison.json` e os três diffs: escopo da restauração; inventário ZIP completo e diffs das versões rejeitadas no artefato bruto do run.
- `controlled-tests.txt`: oito testes contra o **APK base exato** no runner (não apenas cache local).
- `signature.txt`, `base-signature.txt`, `badging-package-and-abis.json`: certificado, esquemas e ABIs. Certificado SHA-256 `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84` (Android Debug), igual ao binário base, não alegado como certificado oficial de loja.
- `source.json`: commits/run/job/exportador somente leitura e asset com digest verificado.
- `repository-files.txt`: lista exata de arquivos do repositório alterados nesta tarefa, distinta da lista de quatro entradas APK.
- `release-notes.md`: aviso explícito de reprovação, também aplicado ao título/notas da prerelease.

## Incidentes do processo (não contam como playback)

1. Run `46582499081` / commit `4da8513`: teste contra o APK fixado recusou um anchor de formatação diferente do cache; nenhum APK foi gerado. Corrigida a seleção estrutural do statement Thread.start, sem mudança de motor/política.
2. Run `46582724791` / commit `7adc20d`: oito regressões passaram contra a base exata, mas o relatório presumiu `default.py` inexistente. Interrupção antes de assinatura e de playback. Ajustada somente a indicação de presença/ausência no relatório.
3. Run `46582901521` / commit `b588034`: build, auditoria dos três binários, assinaturas e ensaio de 20 ciclos executados; estabilidade reprovada. O sucesso do job/publicação não representa aprovação desses gates.
4. O primeiro exportador somente leitura excedeu o limite de notices por etapa e retornou 9/11 partes. Segundo exportador `46588311146` / job `142439570236` devolveu 9/9 partes, permitindo recuperar e reavaliar **todos** os eventos/resultados/HTTP, sem recompilar ou executar anúncios novamente.

## Pendências reais

A retenção VOD e a conclusão de anúncios ainda precisam de correção causal mínima e nova validação nativa/física. Não se considera este candidato solução final. O rollback de implementação e os testes exigidos foram executados; o resultado desses testes impede afirmar estabilidade restaurada. Não houve merge, alteração do Dropbox oficial, bypass de rede/TLS, ativação AdMob ou mudança de UI/VIP.
