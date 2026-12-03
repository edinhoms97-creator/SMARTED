# Investigação VAST exclusiva — base recuperada 1.0.161

## Identidade e limites

- Base: release `smarted-external-vigia-46691361022-1`, `SMARTEDTV-universal.apk`.
- SHA-256: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Commit de origem do APK: `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- Identidade: pacote `smartedtv.full`, versão `1.0.161`, code `2103147`, ARM64 + ARMv7, 263247355 bytes.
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

## Reprodução adicional pelos callbacks originais

`tools/probe_vast_callback_cycles.py` executa `onPlayBackStarted`, `onAVStarted`, `_talvez_mostrar`, `mostrar_preroll`, `_disparar` e `_ciclo_vast` originais, com regras originais em memória. Usa workers Python reais, mas Kodi/engine são doubles: **não é teste Android, XML, HTTP ou mídia**.

- Falha de start: filme A abre zero anúncios; novos filme B, canal A e canal B continuam abrindo zero. `_em_vast=True`, lock livre em todas as observações. A exceção é capturada por `_talvez_mostrar`; callbacks posteriores retornam cedo pela flag.
- Falha da chave de retorno: o worker executa uma abertura-double, lança `ValueError` no `finally`, termina e libera o lock, mas mantém `_em_vast=True`. Novos filme B, canal A e canal B não abrem outra tentativa.
- Controle sem esses erros: duas fases com filmes A/B/C, canal A, retorno A, canais B/C e filme D; 16 linhas, 14 aberturas-double e zero abertura adicional nos dois retornos A. Retornos booleanos/exceção modelam sucesso/falha/timeout, **não são conclusão ou timeout real de anúncio**. Reinstituir o objeto monitor no harness NÃO é reiniciar Android.
- A normalização original trata exceções da extração do proxy. A injeção de `ValueError` não demonstra falha com uma URL string normal fornecida pelo Kodi.

Evidências: [faults](evidence/vast-stability/controlled-session-failures.json), [callbacks e resultados individuais](evidence/vast-stability/original-callback-cycles.json).

## Resultados Android — sem modificar o aplicativo

Ambiente: emulador Android x86_64 com `libndk_translation.so` para o APK ARM; não é TV física nem teste ARM nativo em aparelho.

### Execução 46720051409

[Run](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46720051409) / [artefato](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46720051409/artifacts/15525473932).

Instalação/Activity/RPC funcionaram, mas a automação parou após uma única ação Back porque ainda observou `Sistema`, id 13000. Na captura final, o próprio Kodi já reportava `Home`, id 10000; nenhum player ativo. Portanto a confirmação de readiness da ferramenta era prematura, não evidência de sessão VAST presa nem de tela de entrada permanentemente bloqueada.

### Execução 46722810250 — Home confirmada, catálogo sem resposta no orçamento do teste

[Run](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46722810250) / [artefato](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46722810250/artifacts/15529360653).

Foi ajustada SOMENTE a automação: aguardar observação do id 10000, sem ativar Home por comando, escrever configurações/flags ou substituir o serviço. A Home foi confirmada; a escolha gratuita continua NÃO confirmada como clique. Os guards originais de licença/anúncio permaneceram ativos.

A chamada original `Files.GetDirectory` ao catálogo expirou em 25 segundos (`TimeoutError: timed out`). Pools VOD/Live vazios significam **não descobertos pela ferramenta**, não catálogo realmente vazio nem falta de inventário. Nenhum `Player.Open` foi emitido. As 20 linhas do plano, inclusive retorno e reinício, ficaram `not-run`; request/HTTP/XML/mídia/start/tracking/liberação continuam desconhecidos.

O log também contém `uname -rs` terminado por SIGSEGV no addon `service.xbmc.versioncheck`. Isso é um erro nativo observado no ambiente de tradução, mas não foi demonstrado como causa do timeout do catálogo ou de bloqueio VAST.

Evidências: [relatório](evidence/vast-stability/android-run-46722810250-report.json), [catálogo](evidence/vast-stability/android-run-46722810250-catalog.json), [RPC](evidence/vast-stability/android-run-46722810250-rpc.json), [logs filtrados](evidence/vast-stability/android-run-46722810250-monitor.txt).

### Execução 46724431159 — não chegou a usar a maior espera do catálogo

[Run](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46724431159) / [artefato](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46724431159/artifacts/15530190958), tooling `3f951abb511bf67b6a9e183b6f479d1077a8c478`.

O cliente diagnóstico passou a oferecer orçamento de 120 segundos ao catálogo e ler `Addons.GetAddonDetails`, sem mudar timeouts do aplicativo/VAST. Porém esta execução parou ANTES dessas chamadas: a Home já estava aberta pelo vigia original, sem os cartões da entrada; a ferramenta ainda exigia a visibilidade do botão gratuito. Não houve tap especulativo, seleção nem request VAST. As 20 linhas ficaram não executadas. **Não foi realizado um teste de catálogo de 120 segundos neste run.** [Resultado individual](evidence/vast-stability/android-run-46724431159-report.json).

### Execução 46725685284 — catálogo expirou mesmo com espera de 120 segundos

[Run](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46725685284) / [artefato](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46725685284/artifacts/15531925030), tooling final dos testes `c9c0a0bbcb249678e741dc392d7dd895da0972ef`.

A ferramenta passou a reconhecer Home já aberta e sem cartões, sem tap/Back nesse caso. Nesta execução, o caminho utilizado efetivamente foi Back original, seguido de Home observada id 10000; a escolha gratuita continua NÃO comprovada. Os guards originais não foram alterados.

`Addons.GetAddonDetails` confirmou `plugin.video.BrazucaPlay.Matrix`, versão `2.1.4`, `enabled=true`, instalado no profile original. A consulta real `Files.GetDirectory` ao catálogo não retornou no orçamento do cliente diagnóstico de **120 segundos**. O erro foi classificado explicitamente como transporte RPC do catálogo, NÃO como timeout VAST, resposta HTTP/XML de anúncio ou falta de inventário.

Nenhuma seleção `Player.Open` foi emitida; as 20 linhas continuaram `not-run`. Não houve ciclo de anúncio para verificar impressão, quartis, complete, liberação ou retorno. Na captura final, outras consultas RPC (inclusive `Player.GetActivePlayers`) também expiraram; portanto nem o estado final do player pode ser afirmado por essa interface. Isso não prova, sozinho, travamento do aplicativo ou sessão VAST ativa. [Resultados individuais e detalhes do addon](evidence/vast-stability/android-run-46725685284-report.json), [catálogo](evidence/vast-stability/android-run-46725685284-catalog.json), [RPC](evidence/vast-stability/android-run-46725685284-rpc.json), [trecho final do log, não o log completo](evidence/vast-stability/android-run-46725685284-monitor.txt). Os logs completos desta execução permanecem no artefato CI.

**Conclusão nativa:** o avanço da entrada até Home foi observado. O impedimento seguinte é a ausência de resposta do catálogo pela interface utilizada, inclusive com maior espera; sua causa interna/rede não foi determinada. Não existe evidência para atribuí-lo às duas exceções artificiais do monitor VAST.

## Matriz obrigatória — resultado individual nesta etapa

| Cenário | Teste controlado original | Android com catálogo real | Pós-correção |
|---|---|---|---|
| VOD: conclusão e depois outro filme | Booleano `True` e nova seleção; NÃO é complete real | Não executado: catálogo sem resposta | Não executado; nenhum patch |
| VOD: falha e depois outro filme | Booleano `False`, nova seleção permitida | Não executado | Não executado |
| VOD: timeout e depois outro filme | Double retorna `False`; NÃO é timeout real | Não executado | Não executado |
| Live: conclusão e depois outro canal | Booleano `True` e troca; NÃO é complete real | Não executado | Não executado |
| Live: falha e depois outro canal | Exceção-double; worker termina, flag liberada, próxima seleção permitida | Não executado | Não executado |
| Live: timeout e depois outro canal | Somente contrato de retorno `False`; timeout nativo não testado | Não executado | Não executado |
| Retorno ao mesmo canal sem duplicado | Dois retornos A no harness, zero abertura adicional | Não executado | Não executado |
| VOD → Live → VOD | Sequência de callbacks-double sem os dois erros libera novas seleções | Não executado | Não executado |
| Reiniciar aplicativo e repetir | Reinstanciar monitor em memória NÃO equivale a restart Android | Quatro inicializações independentes; nenhuma repetição dos ciclos após restart | Não executado |
| Start de worker falha; novos VOD/Live | Bloqueio reproduzido, flag `True` e lock livre | Não observado no Android | Não executado |
| Normalização no `finally` falha; novos VOD/Live | Bloqueio reproduzido, worker terminado, flag `True` e lock livre | Não observado no Android | Não executado |
| Impressão/quartis/complete reais | Não executados, nenhum pixel artificial | Não observados | Não executado |
| Ausência total de inicialização AdMob | Fora do harness | Não certificável: módulos ads/measurement carregados na própria base | Não executado |

Os quatro runs terem conclusão CI `success` significa somente que a coleta de diagnóstico terminou. **Não significa aprovação desses cenários.** Nenhum dos bloqueios de catálogo/GUI foi contabilizado como request VAST ou falha de inventário.

## O que falta para continuar com evidência causal

1. Uma sessão Android acessível em que o catálogo original devolva filmes e canais selecionáveis, via navegação real ou a interface original de catálogo. Neste sandbox, o Android só existe nos runners temporários; cada execução encerra seu AVD ao terminar. Não há aparelho físico conectado para continuar interativamente aquela sessão.
2. Selecionar filmes/canais reais, guardar `kodi.log`, logcat do PID correto e estados do player antes/depois de cada tentativa, inclusive seleção seguinte após erro. O estado privado `_em_vast` não é exposto pelo RPC atual; não foi limpo nem substituído para forçar resultado.
3. Correlacionar um erro/terminal real com os callbacks do monitor. Sem isso, não é possível afirmar que `_disparar`/`_ciclo_vast` sejam a causa nativa — são apenas as localizações dos defeitos controlados já demonstrados.
4. Tratar a pendência nativa de inicialização AdMob da base antes de homologar suspensão total. Sua correção não deve alterar o motor VAST e não foi disfarçada como parte de uma correção causal de sessão ainda não identificada.

Não foi aplicada correção preventiva, monkeypatch, troca de endpoint/DNS/proxy/TLS, limpeza artificial de flag/perfil, criação de player ou reconstrução do app. A autorização para correção mínima condicionada à causa nativa identificada foi registrada; essa condição ainda não ocorreu, portanto não há diff corretivo de aplicativo nem APK final a apresentar.

## AdMob: configuração Python não equivale à suspensão nativa completa

A inspeção do APK exato identificou:

- Roteamento Python incondicional VAST e `ads_admob.ENABLED=False` preservados.
- Manifesto com `MobileAdsInitProvider` declarado sem `enabled=false`, `AdService` habilitado e activities AppOpen/PreRoll exportadas.
- DEX mantém `SmartAds.ligado=True` na inicialização da classe; `SmartAds.init` contém `MobileAds.initialize`; `AdTela.onCreate` chama `SmartAds.init` ANTES de `adsPermitidos`. Isso é inspeção estática de caminhos presentes, não execução deliberada dessas activities.
- No processo efetivo do app na segunda execução, PID 5444: carregamento de `com.google.android.gms.ads.dynamite` e `com.google.android.gms.measurement.dynamite`, e `FA-Ads: App measurement initialized`. Não confundir linhas de outros PIDs do Google Play Services com chamadas do app.
- Essas linhas comprovam atividade nativa de módulos de anúncios/measurement na base sem patch. **Não comprovam chamada explícita de `SmartAds.init`/`MobileAds.initialize`, pedido, preenchimento ou exibição de um anúncio AdMob.** Não foi solicitado anúncio AdMob deliberadamente nem alterada sua configuração para ativá-lo.

Assim, o critério de suspensão total/zero inicialização nativa **não pode ser certificado para esta base**. Não foi reativado AdMob por esta investigação; também não se esconde a atividade nativa já existente. Nenhum método VAST foi alterado para acomodá-la.

Evidências: [manifesto](evidence/vast-stability/native-admob-manifest-excerpt.txt), [DEX com literais redigidos](evidence/vast-stability/native-admob-projection.txt), [identidade da leitura DEX](evidence/vast-stability/native-admob-read.json), [logs restritos ao PID do app](evidence/vast-stability/native-admob-app-process-observations.json).

## Preservação, assinatura e alterações

- Aplicativo/APK: nenhuma alteração, nova assinatura ou geração. [Diff de aplicativo vazio](evidence/vast-stability/application.diff).
- Base SHA-256 completo: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Assinatura original verificada por `apksigner`: v1/v2/v3 válidas, um signer; DN `CN=Android Debug, O=Android, C=US`.
- Certificado SHA-256: `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`. [Saída integral](evidence/vast-stability/base-signature.txt).
- [Inventário conferido nesta investigação](evidence/vast-stability/android-run-46722810250-input-inventory.json): sete módulos protegidos e `ao_vivo.py` originais. O hash integral do APK é o mesmo da auditoria de 22 arquivos protegidos; nenhuma entrada do payload foi substituída. [Comparação dos 22 protegidos por identidade do mesmo APK, sem novo build](evidence/vast-stability/protected-comparison.json).
- URL/SpotID/XML/macros/tracking/helpers/player/VIP/checkout/layout/identidade/configurações: nenhum patch aplicado. Isso é preservação de bytes, NÃO validação funcional desses componentes.
- Mudanças apenas nas ferramentas/workflows de diagnóstico e documentos. [Diff completo de tooling](evidence/vast-stability/tooling.diff).
- Nenhuma publicação, merge, atualização de release ou sobrescrita oficial/Dropbox.

## Situação de validação

- Testes locais: 7 testes do probe/matriz e 10 testes do driver passaram; resultados controlados não são inventário ou reprodução. [Probe](evidence/vast-stability/controlled-tests-local.txt), [driver](evidence/vast-stability/driver-tests-local.txt).
- Defeito reproduzido em teste controlado: **SIM, nos dois erros injetados**.
- Mesmos erros e sessão presa confirmados no Android: **NÃO**.
- Ciclos nativos VOD/Live, pós-falha/timeout/conclusão, retorno sem duplicação, alternância e reinício: **NÃO VALIDADOS**.
- Estabilização e ausência global de AdMob: **NÃO APROVADAS**.
- Correção de aplicativo: não aplicada, pois a condição de identificar/reproduzir a causa real no Android ainda não foi satisfeita. Não se escolheu uma das falhas artificiais como causa de produção sem evidência.
- APK final: **NÃO GERADO**. O hash/certificado acima identificam somente a base recuperada, não um novo APK corrigido.
