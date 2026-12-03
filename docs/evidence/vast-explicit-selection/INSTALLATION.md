# SMARTEDTV 1.0.161 — VAST por seleção explícita (TESTE)

**Testes controlados aprovados; não é homologação de reprodução Android.**

- Commit: `c2c585e508683dd9a46b89a681512168425dfa59`.
- APK: `SMARTEDTV-universal.apk`; SHA-256: `e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6`.
- Base única recuperada: `smarted-external-vigia-46691361022-1`.
- SHA-256 original: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Comparação com a última release anterior: `smarted-vast-session-46730412689-1`, SHA-256 `88cc54c436385eefcfe673b9b72cb6df14b3bdc629fc87b8b02f3323f1002d3e`.
- Pacote, versão/code, ARM64+ARMv7 e certificado original preservados. Certificado SHA-256: `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`.

## Evidência e mudança
O fluxo anterior disparava após AVStarted e usava identidade/bilhete do conteúdo, `_em_vast` e guard de retorno de 18 s. Corrigir somente a liberação da flag não implementa seleção antes do conteúdo. O INTERVALO efetivo do original é 0, embora comentários legados digam 2 min; não atribuímos a falha a um intervalo de 2 min inexistente.

Agora `player_normal` e `playlist` criam UUID por invocação. Os nove handoffs nativos passam pela tentativa VAST antes da chamada original. Mesmo filme/canal selecionado explicitamente recebe outro UUID; callback, reconexão e retorno não criam oportunidades. Lock entre intérpretes serializa o engine existente. Nova seleção invalida a anterior; download/waits/handoff conferem posse. Não há limpeza indiscriminada dos flags legados.

É usado `ads_vast.exibir`, não captura/restauração do conteúdo ANTERIOR: o item novo ainda não começou. O item/playlist/URL/query de mídia/headers/subtítulos/inputstream originais são entregues à chamada Kodi original após o terminal, inclusive no-fill/erro/timeout. O observador nativo já existente em `vast_live.reproduzir_live` é reutilizado para ambos os tipos de seleção, sem outro player ou parser. Impressão exige AVStarted associado ao criativo; complete exige Ended nativo. HTTP/XML não é impressão.

A reconexão interna de uma rota `plugin://` leva somente o parâmetro de proveniência `smarted_vast_resume`; parâmetros anteriores e bytes da query de mídia são preservados. Isso não é aplicado a URLs HTTP/mídia nem a seleções explícitas. Token antigo não pode retomar sobre seleção nova. O vigia externo também inclui a seleção no selo de posse. A instalação atualiza atomicamente o addon já semeado apenas quando seu hash é uma das duas variantes exatas do original (seed/pacote), preservando as diferenças preexistentes entre elas; versões locais desconhecidas não são sobrescritas. Reparo posterior reaplica o mesmo payload validado. Não se exige limpar dados/reinstalar.

## Preservação
- 9 entradas novas/alteradas; 8048 existentes idênticas.
- DEX, recursos/layout, VIP/checkout, engine request/XML/Wrapper/InLine/tracking/macros/cachebuster/tag ClickAdilla `https://vast.yomeno.xyz/vast?spot_id=1508180` preservados.
- `ads_vast.py`, `ads_regra.py`, `vast_live.py`, `ad_return.py` e `live_return.py` idênticos ao original.
- AdMob: roteador continua VAST-only; sete gates do manifesto desabilitados. SDK preservado para futura reativação, sem caminho novo de inicialização/request AdMob.
- Diferenças completas e inventário de hashes anexados/artefato; nenhuma mudança de navegação dos quatro rascunhos não rastreados foi incorporada.

## Validação
- Suíte `selection-regressions.txt`: VOD consecutivo, episódios, Live consecutivo/troca/reseleção, alternância, mesma sessão/retorno em outro intérprete, XML Wrapper/InLine, impressão/quartis/complete pelo código original com callbacks controlados, request failure/no-fill/player error/stop/no-start/timeout, próxima seleção, callbacks/resolver antigos, substituição durante download, erro de start, VIP e handoffs originais.
- Sem rede ou pixels reais. Eventos e tempo Kodi são doubles; o parser e o observador/tracking executados são os do original. Estes resultados NÃO são comprovação de anúncio real, inventário ou contabilização.
- Suítes anteriores de cleanup/probe/driver e `npm run verify` executadas antes do APK; skips legados declarados não equivalem a aprovação nativa.
- Após assinatura: `apksigner`, mesmo certificado, `zipalign`, `aapt2`, pacote/ABIs e comparação integral de payload.
- Android install/boot: `apk-launch-attempted-content-cycles-not-executed`; ver `native-boot-summary.json`. NÃO executados ciclos reais anúncio→conteúdo, inventário, tracking real, TV física ou reinício Android com conteúdo. A limitação anterior de catálogo/RPC não foi classificada como falha VAST.
- Linhas AdMob/measurement observadas no PID: 0; ausência nesse recorte NÃO prova zero chamadas globalmente. Os gates estáticos estão verificados.

## Conferência no aparelho
Selecionar filmes A/B, episódios 1/2, canais A/B/A e alternar VOD↔Live. Após stop/saída, selecionar o mesmo item; após retorno automático não deve haver novo request. Repetir após falha/timeout e reinício. Registrar Kodi/logcat e IDs `SmartedSelection`; não presumir fill ou complete.

Nova prerelease de teste, sem sobrescrever release anterior ou APK oficial. Não há alegação de reprodução nativa do defeito original nem aprovação de produção.
