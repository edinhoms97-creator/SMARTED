# Investigação VAST exclusiva — base recuperada 1.0.161

## Identidade e limites

- Base: release `smarted-external-vigia-46691361022-1`, `SMARTEDTV-universal.apk`.
- SHA-256: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Commit de origem do APK: `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- Nenhuma mudança no aplicativo, repacotamento, assinatura, publicação ou substituição do APK nesta etapa.
- AdMob deve permanecer suspenso em TODOS os dispositivos. O roteador Python original retorna VAST incondicionalmente; `ads_admob.ENABLED=False`. Isso não é, isoladamente, prova de ausência de chamadas nativas de inicialização/load.
- Tag original preservada: `https://vast.yomeno.xyz/vast?spot_id=1508180`.

## Defeitos internos documentados ANTES de qualquer proposta de alteração

Os testes abaixo executam métodos AST originais, conferidos por hash, com doubles explícitos de thread/player/regras. Não importam o aplicativo, não alteram o APK e não geram tráfego nem pixels. **Não demonstram que os erros injetados ocorram no Android nem identificam a causa do incidente real.**

| Caso controlado | Resultado observado | Limite da conclusão |
|---|---|---|
| `Thread.start()` lança `RuntimeError` | `_em_vast` fica `True`; seleção diferente seguinte retorna `False`; nenhum anúncio aberto; lock liberado | Lacuna de limpeza no disparo original; ocorrência nativa ainda não demonstrada |
| Normalização da chave de retorno lança `ValueError` no `finally` de `_ciclo_vast` | `_em_vast` fica `True`; seleção diferente seguinte retorna `False`; lock liberado | Lacuna na ordem de limpeza; erro artificial, não prova de falha normal de URL |
| Double de abertura retorna `False` normalmente | Flag liberada e cancelamento chamado | Não significa no-fill real; nenhuma resposta VAST foi consultada |
| Double de abertura retorna `True` normalmente | Flag liberada | Não significa anúncio reproduzido, impressão ou complete |

Hashes de fonte conferidos:

- `smart_ads.py`: `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36`.
- `ads_regra.py`: `9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563`.

A sequência das regras originais em memória, sem persistência/player, permite novos filmes A/B/C e canais A/B/C, suprime a repetição imediata do mesmo canal e permite outro conteúdo após cancelamento. `INTERVALO=0`. Portanto não há justificativa, com esses testes, para remover proteções de duplicidade ou alterar limites indiscriminadamente.

**Nenhuma correção dos métodos protegidos foi aplicada ou proposta para aprovação como solução comprovada.** Prioridade continua sendo identificar a integração externa e obter evidência nativa antes de decidir uma alteração mínima.

## Diagnóstico Android preparado

Modo exclusivo `vast-stability-diagnostic`: baixa e verifica o APK original; não executa os jobs de build/publicação. Inspeciona as classes nativas de integração de anúncios sem executar SDK e tenta o catálogo real via Kodi JSON-RPC, mantendo o serviço original ativo.

Duas fases: filmes A/B/C; canal A; observar retorno A SEM nova seleção; canais B/C; observação antes da transição; filme D; reinício real sem limpar perfil; repetir. As observações não são contadas como novas oportunidades. A transição só pode ser comprovada pela correlação com a seleção VOD seguinte.

A confirmação do botão gratuito depende de logs existentes. Se não confirmada, o modo de investigação pode usar UMA ação Back original para sair da entrada; isso é registrado como caminho alternativo, **não** como confirmação de opção gratuita ou elegibilidade. Nenhum estado VIP/anúncios é escrito para forçar o teste. Se os pré-requisitos/catálogo não forem estabelecidos, os ciclos ficam não executados.

Cada linha começa com request/HTTP/XML/mídia/start/impression/quartiles/complete/liberação/conteúdo desconhecidos. ACK de RPC e HTTP não aprovam reprodução. Tráfego/observações ausentes não são classificados como falta de inventário. Nenhum fixture ou pixel artificial é utilizado.

## Situação de validação

- Testes locais: 7 testes do probe/matriz e 6 testes do driver passaram.
- Ciclos nativos da nova investigação: ainda não executados ao preparar este documento.
- Estabilização e ausência global de AdMob: **não aprovadas**.
- APK final: **não gerado**. O hash acima identifica somente a base recuperada.
