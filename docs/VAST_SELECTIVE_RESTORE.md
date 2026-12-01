# SMARTEDTV — restauração seletiva do VAST anterior

## Estado desta revisão

Implementação e testes controlados preparados; auditoria binária, ensaio Android e APK publicado **ainda pendentes**. Não há aprovação nativa/física nesta revisão.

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

## Provas e testes preparados

- Patcher rejeita base com SHA diferente; compara todas as entradas ZIP e AST das funções fora da lista estrita.
- Auditoria baixa separadamente os binários 97e16a6 e 72d94d1 pelos SHAs exatos, gera diferenças por função e por arquivo e compara com a base b9cf4f1.
- Oito testes controlados executados localmente: escopo; flag presa reproduzida no monitor anterior e limpa na correção; exceção cancela e libera lock; VOD retido até resposta; sucesso usa restauração original; erro desfaz sua própria pausa; stream novo e pausa prévia preservados; live não usa a pausa VOD. **Não são prova de playback.**
- `npm run verify` executado localmente, aprovado com skips históricos explícitos.
- Plano nativo: cinco VOD + cinco live consecutivos sem reiniciar; reinício real sem clear-data; novos pedidos, falha player404, criativo de 55s para atingir timeout original de 45s, no-fill e HTTP503; novas aberturas após falha/timeout. Cada ciclo só muda de rótulo/conteúdo depois de terminar seu worker real.
- Laboratório registra pedido/resposta, criativo, pausa VOD durante a solicitação, callbacks nativos, tracking dispatch e recibos HTTP locais, receipt original, liberação/retomada e estado final. Não forja eventos nem altera flags, regras, relógios ou funções de reprodução do APK.

## Ordem dos testes e geração

Testes controlados e checagens de fonte precedem a geração do candidato interno. Testar playback Android exige um APK instalável: o candidato interno é criado somente para o ensaio; o APK final publicado será exatamente o mesmo binário testado, sem reconstruir/reassinar depois. Portanto não se afirma que teste nativo foi executado antes de existir qualquer APK.

Emulador e servidor locais não provam TV física, catálogo, inventário real ou contabilização Clickadilla. Não se enviam pixels de produção. Qualquer limitação, bloqueio ou gate não aprovado será registrado antes da entrega, sem transformar build bem-sucedido ou simulação em aprovação.
