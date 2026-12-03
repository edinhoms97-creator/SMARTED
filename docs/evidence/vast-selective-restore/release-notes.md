# SMARTEDTV — restauração seletiva: validação REPROVADA (8/20)

**NÃO É UMA CORREÇÃO FINAL APROVADA.** A restauração binária foi auditada, mas o laboratório não comprovou estabilidade: cinco anúncios live concluíram, nenhum dos oito VOD preenchidos concluiu; houve também timeouts live e três gates de pausa VOD não confirmados. Os 8 gates incluem cinco sucessos live e três recuperações esperadas de erro/timeout. Os 20 ciclos terminaram, liberaram o lock/flag e devolveram o conteúdo; isso não equivale a 20 anúncios concluídos. Sem certificação em TV física ou provedor.

[Baixar candidato NÃO APROVADO — SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-vast-restored-46582901521-1/SMARTEDTV-universal.apk)

**Validação integral dos gates: False. APK de validação; não confundir build/publicação com aprovação física.**

Base binária obrigatória: b9cf4f135ea1577553f7cc51d64329860192d9be, SHA-256 fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e. É a referência histórica relatada como funcional, não uma alegação retrospectiva de aprovação nativa/física de VOD+live. Não parte do motor 72d94d1. Comparações exatas dos APKs 97e16a6 e 72d94d1 em history-comparison.json e diffs anexos.

**Rollback:** nenhum vast_lifecycle.py ou live_reopen.py no APK. Restaura reproduzir VOD e live, observadores, tracking/sender Clickadilla, parser Wrapper/InLine, macros, endpoints, decisões/frequência e cinco callbacks do monitor a partir de b9cf4f1. Nenhum launch/run/guarded_exhibit do ciclo rejeitado. Sem registro novo, novo watchdog, nova política de retorno ou cooldown. AdMob desativado, SDK/init/roteamento intactos.

**Somente ajustes necessários:** falha Thread.start devolve False e limpa _em_vast para o cancelamento ORIGINAL; exceção do worker cancela e libera o lock original/flag em finally. VOD pausa temporariamente o mesmo conteúdo enquanto a solicitação original é resolvida; desfaz somente sua própria pausa no mesmo stream. No-fill/HTTP/erro/timeout não são complete e mantêm a recuperação ORIGINAL, sem fallback novo. Somente a retomada live protegida de cd79319 é mantida: há evidência anterior de uma nova abertura após liberação, original ListItem/URL/headers, sem anúncio duplicado. Código dessa retomada não é nova implementação e não altera o motor compartilhado.

Somente quatro entradas APK diferem da base: smart_ads.py, ads_vast.py, vast_live.py e novo live_return.py. 8050 entradas idênticas. Manifest, UI/skin, player nativo/DEX, VIP/pagamentos/QR, catálogo, ads_regra.py e ao_vivo.py intactos. Um anúncio por novo conteúdo, intervalo periódico de dois minutos NÃO reintroduzido. Universal ARM32/ARM64, mesmo certificado da base, v1/v2/v3, alinhamento 16KB; reempacotado/reassinado, não reconstruído do zero. Dropbox oficial não alterado; sem merge.

## Testes e limites

Oito regressões controladas de restauração e a suíte npm executadas antes do build do candidato. **Simulações não são prova de reprodução.** Para teste nativo é indispensável criar antes um APK interno instalável; ensaio real do candidato ocorre antes da publicação final, que usa exatamente esse binário, sem recompilar/reassinar após o teste.

Kodi nativo em emulador ARM traduzido, VAST/mídia/HTTP locais. Cinco VOD + cinco live consecutivos antes do reinício; após force-stop/start real sem clear-data, novas aberturas, player404, criativo longo de 55s para testar timeout ORIGINAL, no-fill e HTTP503, seguidos por novas solicitações. Não altera callbacks, flags, regras ou relógios do app para obter aprovação. Observadores e wrappers diagnósticos apenas registram/delegam chamadas originais. Nenhum pixel de produção.

Resultado coletado: 8/20 gates; fases terminadas [1, 2]; cinco VOD e cinco live antes de reiniciar executados: True.

| Tentativa | Tipo/modo local | Motivo real | Impressão/complete HTTP 204 | Pausa VOD confirmada | Gate |
|---|---|---|---|---|---|
| p1-01-ok | vod/ok | travamento | 1/0 | True | False |
| p1-02-ok | live/ok | concluido | 1/1 | True | True |
| p1-03-ok | vod/ok | interrompido | 1/0 | True | False |
| p1-04-ok | live/ok | concluido | 1/1 | True | True |
| p1-05-ok | vod/ok | interrompido | 1/0 | True | False |
| p1-06-ok | live/ok | concluido | 1/1 | True | True |
| p1-07-ok | vod/ok | timeout-anuncio | 1/0 | True | False |
| p1-08-ok | live/ok | timeout-anuncio | 1/0 | True | False |
| p1-09-ok | vod/ok | timeout-anuncio | 1/0 | False | False |
| p1-10-ok | live/ok | timeout-anuncio | 1/0 | True | False |
| p2-01-ok | vod/ok | interrompido | 1/0 | False | False |
| p2-02-ok | live/ok | concluido | 1/1 | True | True |
| p2-03-player404 | vod/player404 | nao-iniciou | 0/0 | True | True |
| p2-04-ok | vod/ok | interrompido | 1/0 | True | False |
| p2-05-timeout | live/timeout | timeout-anuncio | 1/0 | True | True |
| p2-06-ok | live/ok | concluido | 1/1 | True | True |
| p2-07-nofill | vod/nofill | vast-sem-criativo | 0/0 | False | False |
| p2-08-ok | vod/ok | timeout-anuncio | 1/0 | True | False |
| p2-09-http503 | live/http503 | tag-sem-resposta | 0/0 | True | True |
| p2-10-ok | live/ok | timeout-anuncio | 1/0 | True | False |

Falhas/cortes/bloqueios não são omitidos: native-results.json, eventos/logs HTTP/Kodi no artefato do run 46582901521. Se gates não passarem, a restauração de código é comprovada separadamente, mas NÃO se declara estabilidade integral aprovada. TV física, catálogo real, inventário real e contabilização Clickadilla NÃO validados. HTTP204 local não prova contabilização do provedor.

Commit final do APK: b588034f42bdaa542ad0e91d46b25de81bacd4d6.
SHA-256: ddf0d48dcb13865aef4dfb0892d6da7485880946159ee327fecc4aa965484483.
Bytes: 263247355.


**Temporização NÃO certificada:** os cinco completes vieram após ad-native-ended real, mas as posições enviadas foram 15,797 / 27,780 / 39,972 / 15,379 / 35,109s para criativo de 6s. Não houve clamp, complete artificial ou aumento de watchdog. Isso não valida precisão temporal nem contabilização do provedor.
