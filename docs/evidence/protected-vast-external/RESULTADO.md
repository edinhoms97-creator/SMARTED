# Entrega — vigia externo, motor cd79319 preservado

## APK candidato

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-external-vigia-46691361022-1/SMARTEDTV-universal.apk)

- Build: [46691361022](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46691361022), fonte/ferramentas `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- SHA-256 final: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Tamanho: 263247355 bytes. Certificado de assinatura igual à referência.
- Referência: `cd79319`, SHA-256 `d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c`.
- Comparação após assinatura: **somente `assets/addons/service.smarted.bootstrap/ao_vivo.py` mudou**, além das estruturas de assinatura; 8053 entradas preservadas.
- [Diff completo do aplicativo](ao_vivo.py.diff). Ferramentas, testes, workflows e documentação do repositório não são alterações adicionais do payload do aplicativo.

## Causa e intervenção

O vigia original podia reabrir a URL capturada sem conferir se ainda possuía a reprodução. O defeito foi reproduzido na fonte exata ANTES do patch sobre outro canal, VOD e anúncio.

A correção usa identidade irrevogável do vigia, Event de cancelamento, leitura da sessão/retorno do monitor e gate final de despacho one-shot. Callbacks antigos não podem adquirir o token novo. As chamadas legadas SEM token de `ads_vast` e `ad_return` continuam com o comportamento original, inclusive durante anúncio. Não se alterou o motor nem suas regras/helpers/URLs/tracking/callbacks.

## Demonstrações anteriores à geração

27/27 testes controlados, 14/14 contratos estáticos e `npm run verify` aprovados antes da geração do APK. Evidências: `tests-local-before-apk.txt`, `tests-before-apk.txt` (CI), `frozen-contract.json`, `cause-before-edit.json`.

| Exigência | Resultado controlado |
|---|---|
| A não reabre após B | PASS, inclusive callback atrasado em A→B→A |
| Canal antigo não reabre sobre VOD | PASS |
| Vigia antigo não interrompe anúncio | PASS, inclusive selo de anúncio concluído entre observações |
| Retorno normal pós-anúncio preservado | PASS de compatibilidade das chamadas legadas; não é reprodução nativa de um anúncio |
| Trocas consecutivas não deixam vigias antigos ativos | PASS com 20 workers Python reais encerrados e callbacks antigos rejeitados |

## Hashes protegidos antes/depois

Todos abaixo são SHA-256 completos. O comparador do APK assinado confirmou igualdade byte a byte.

| Arquivo | Antes | Depois |
|---|---|---|
| `ad_return.py` | `e5e92999e9e200476e55ac9d4a6000fb9ad8afb2afd90a1650d79d52731ed112` | `e5e92999e9e200476e55ac9d4a6000fb9ad8afb2afd90a1650d79d52731ed112` |
| `ads_regra.py` | `9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563` | `9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563` |
| `ads_vast.py` | `5dedb2b91543801991254ced38ca40093943961d7ef31e7be350aaceb44dbc2a` | `5dedb2b91543801991254ced38ca40093943961d7ef31e7be350aaceb44dbc2a` |
| `smart_ads.py` | `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36` | `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36` |
| `ads_admob.py` | `6a5281b10d12487f81f18045836506e6fe1851565d4cedf1baed5019f989a05a` | `6a5281b10d12487f81f18045836506e6fe1851565d4cedf1baed5019f989a05a` |
| `vast_live.py` | `22aed0a4147f53732c8c98c4f116d77c35b55644c5fff4e1fa695092c4f6c9f2` | `22aed0a4147f53732c8c98c4f116d77c35b55644c5fff4e1fa695092c4f6c9f2` |
| `live_return.py` | `a6f2e38ee0c08d0bd7c16f56f6a342e18c7a96966575b8082318fd3920cc62ec` | `a6f2e38ee0c08d0bd7c16f56f6a342e18c7a96966575b8082318fd3920cc62ec` |

## O que foi efetivamente executado no Android

O emulador instalou este APK (`Success`) e `am start -W` abriu `smartedtv.full/.Splash` (`Status: ok`, cold launch, 2772 ms). Isso prova instalação e abertura da Activity, **não** funcionamento completo do Kodi/serviço nem reprodução VOD/Live. O resumo publicado não fornece `boot_completed` nem análise de erros de logcat (campos null). Ver `native-boot-summary.json`.

A leitura posterior dos artefatos registrou o log original do serviço “gancho de intersticial ligado” e processo do app ainda presente. Os hashes em runtime de `smart_ads.py`, `ads_vast.py` e `ads_regra.py` no cache de assets coincidem com o APK; a pasta alternativa do profile não existia. Evidências: `android-read-only-runtime.json` e `service-boot-observations.json`. Isso comprova observações do bootstrap/monitor, não um ciclo de anúncio.

O boot **não foi livre de erros**: log filtrado contém `PythonToCppException` em `version_check`, com subprocesso `uname -rs` encerrado por SIGSEGV; também há aviso do vigia da tela de entrada e erro de tradução da janela `tv`. Não há atribuição desses erros ao patch externo nem correção especulativa. Os timestamps do runner/emulador são preservados como capturados e não usados para determinar a data local da sessão.

**Não executados nesta validação:** ciclos nativos de anúncios VOD/Live, teste físico, confirmação de impressão/complete pelo provedor, estabilidade em reinícios/retries reais e ausência geral de travamento/duplicação. Portanto, candidato com validação limitada, NÃO homologação funcional desses cenários. Resultados históricos não são aprovação deste APK.

Limite: não se retira comando já entregue à fila nativa antes da troca; o token impede novo despacho de vigia invalidado, sem transação global entre Python e C++.

A primeira tentativa de build (46690401807) falhou antes de gerar APK porque o checkout raso não continha commits históricos usados pelos testes existentes. Foi corrigido `fetch-depth: 0`, sem suprimir testes. Este APK pertence à segunda execução bem-sucedida.

Dropbox oficial não foi sobrescrito. Nenhum PR foi mesclado. Análise detalhada de dependências, entradas e riscos internos apenas documentados: [relatório técnico](../../PROTECTED_VAST_EXTERNAL_FLOW.md).
