# VAST por seleção explícita — investigação e nova release de teste

## Escopo e estado da entrega

Investigação e implementação concluídas; **nova prerelease publicada**, sem sobrescrever release anterior. A correção não se limita a `_em_vast`.

- **[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-selection-flow-46738089934-1/SMARTEDTV-universal.apk)**
- [Página da release](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-selection-flow-46738089934-1).
- SHA-256: `e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6`.
- Tamanho: **263.452.477 bytes**; asset **819133934**, digest conferido na API após upload.
- Commit exato do APK: **`c2c585e508683dd9a46b89a681512168425dfa59`**.
- Build/testes/assinatura/boot: [46738089934](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46738089934). O run terminou com falha **somente na criação da release, HTTP 403**, após passar todos esses gates.
- Publicação recuperada do **mesmo APK**, sem rebuild/resign/substituição: [46739875881, success](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46739875881). Metadados da nova release foram criados com `gh` e o upload do artefato preservado foi concluído com validação de SHA e certificado.
- Artefato original **15536823811**, `selection-flow-test-release-evidence`, 271.231.919 bytes; digest do ZIP `0014cce5aa3d9361d5c7b72812c240f9cad216eb7adfe1f350d6927e2dfcc6fd`.

**Release de TESTE: instalação/boot executados, mas ciclos de anúncio/conteúdo reais não homologados.**

## Referências exatas

| Referência | Identidade |
|---|---|
| Original recuperado, versão 1.0.161/code 2103147 | `smarted-external-vigia-46691361022-1` |
| SHA-256 original | `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414` |
| Commit de origem original | `d2e11f12d2d15c5b1e8748146c0973813de345a7` |
| Último candidato anterior, também 1.0.161 | `smarted-vast-session-46730412689-1` |
| SHA-256 anterior | `88cc54c436385eefcfe673b9b72cb6df14b3bdc629fc87b8b02f3323f1002d3e` |
| Commit da implementação anterior | `4411c3788fa14a05d3e74db401b3d0ea4b60f166` |

A consulta da lista de releases confirmou o candidato anterior acima; não foi escolhido um APK apenas pelo número de versão. A comparação integral assinada anterior está em [preservation.json](evidence/vast-session-release/preservation.json): somente manifesto e `smart_ads.py` diferiam do original. Portanto, os participantes abaixo não sofreram substituição silenciosa nesse candidato.

## O fluxo encontrado

| Participante/etapa | Original recuperado → candidato anterior | Correção desta entrega |
|---|---|---|
| Catálogo `plugin.video.smarted` | Cria itens/rotas nativas do provedor; não contém `Player.play` nem `setResolvedUrl` próprios | Sem alteração de catálogo, busca, favoritos ou navegação |
| Brazuca `player_normal` | Resolve filmes, episódios e canais; seis handoffs `setResolvedUrl` | UUID na invocação; tentativa antes do handoff original, com os mesmos argumentos/ListItem |
| Brazuca `playlist` | Escolhe opção, monta playlist; três handoffs `Player.play` | Mesmo protocolo de seleção; playlist original preservada |
| Monitor `onPlayBackStarted`/`onAVStarted`/`onPlay` | O conteúdo já começou quando `_talvez_mostrar` decide se tenta anúncio | Eventos nativos não criam seleções VAST; preservam o vigia de imagem quando o conteúdo está liberado |
| `mostrar_preroll`/`ads_regra` | Identidade do conteúdo, bilhete de tentativa, marca de sessão e regras em disco | Mantidos para compatibilidade, mas não decidem a elegibilidade das novas seleções explícitas |
| Intervalo | **INTERVALO efetivo = 0**; comentários antigos dizem 2 minutos, mas não são a configuração executada | Não se atribui a falha a um intervalo de 2 minutos inexistente |
| `_em_vast`/worker | Original podia reter flag em duas exceções controladas; candidato anterior corrigiu limpeza/token | Melhorias anteriores retidas; seleção possui UUID próprio, separado da identidade do arquivo e do token legado |
| Guard de retorno | Janela de 18 s podia reconhecer o mesmo caminho como retorno; não distingue uma nova escolha explícita pelo mesmo item | Não é usado como filtro de novas seleções; proveniência explícita para reconexão interna |
| Endpoint/request | ClickAdilla `https://vast.yomeno.xyz/vast?spot_id=1508180`, TLS verificado, TIMEOUT_HTTP 8, limites originais | Engine/request original byte a byte; sem DNS/proxy/VPN/TLS bypass |
| XML | InLine, Wrapper/VMAP, MediaFile e metadados acumulados pelo engine existente | Mesmo parser, cadeia e escolha por altura de tela |
| Tracking | Macros/cachebuster, impressão/start/quartis/complete existentes | Mesmo sender/metadados; impressão exige início nativo do criativo, não HTTP/XML |
| Observador VOD legado | Aguarda player tocando, mas não vincula AVStarted ao criativo com o mesmo rigor do observador Live | Reutiliza o observador linear nativo já existente em `vast_live.reproduzir_live` também para VOD; não cria outro player/parser |
| Observador Live | Vincula AVStarted ao URL do criativo; exige Ended nativo para complete; finally desativa observer | Mantido byte a byte; espera e abertura envolvidas por verificação de posse da seleção |
| `exibir_e_devolver`, `ad_return`, `live_return` | Capturam conteúdo que já estava tocando e restauram/reabrem após anúncio | Fontes preservadas. O novo gate usa `exibir`: o conteúdo selecionado ainda não começou, então não deve restaurar o item anterior |
| `ao_vivo` | Vigia externo já possuía cancelamento/posse; não faz request VAST | Acrescenta identidade da seleção ao selo e protege ações automáticas contra seleção nova; preserva recuperação de imagem |
| `retomar.py` | `continuar` reproduz ponto salvo pelo menu VIP com StartOffset; `iniciar` apenas acompanha/salva o ponto | Sem alteração; isenção VIP e ponto do usuário preservados |
| `vast_lifecycle.py`/`live_reopen.py` | Ausentes no APK original recuperado; arquivos homônimos do repositório pertencem a outros experimentos | Não foram incorporados ao APK |
| AdMob | Python VAST-only no original, mas startup nativo anterior havia sido observado; candidato anterior desabilitou sete componentes | Mesmos sete gates e roteamento VAST-only; SDK/IDs/classes retidos, sem caminho novo de inicialização/load/request |

### O que pode bloquear uma nova tentativa no fluxo anterior

Não é correto concluir que toda ausência de anúncio veio de `_em_vast`. Antes do engine há: deduplicação de sessão/caminho, bilhete de uma tentativa por troca, identidade do mesmo conteúdo, reconhecimento de retorno e serialização do worker. Depois há disponibilidade de tag/rede, XML sem criativo, início recusado, callbacks e terminais. No-fill é diferente de nenhum request. O catálogo/RPC inacessível dos ensaios Android anteriores não comprova nenhuma dessas causas.

A limpeza anterior resolveu dois defeitos injetados e comprovados em testes, mas **não implementou a semântica solicitada de cada seleção antes do conteúdo**. Esta entrega muda o ponto de integração, sem reescrever o engine.

## Protocolo implementado

1. Cada invocação explícita dos dois resolvers recebe um UUID, inclusive reseleção do mesmo URL.
2. Ao chegar ao handoff reproduzível, um worker obtém lock `flock` compartilhado entre intérpretes Kodi. Não há request paralelo do novo fluxo.
3. Executa-se o request/parser original antes da chamada nativa do conteúdo. Não se captura o canal/filme anterior para restaurá-lo depois.
4. XML com inventário é entregue ao player Kodi pelo `_tocar` original. O observer existente associa AVStarted ao criativo. Somente isso libera impressão/start; quartis seguem posição; complete exige Ended nativo.
5. No-fill, erro, player recusado, ausência de início, interrupção ou timeout encerram a tentativa; o próximo item explicitamente selecionado possui outro UUID e pode tentar.
6. Nova seleção invalida worker anterior. Posse é conferida antes/depois do download, na reprodução, nas esperas e imediatamente antes do handoff. Um resolver obsoleto é encerrado sem entregar conteúdo nem executar instruções pós-play.
7. A entrega nativa conserva URL/query de mídia, headers, ListItem, subtítulos/inputstream e playlist do provedor. A opção RepeatOne/Off da seleção é reaplicada depois do anúncio onde necessário.
8. Callback de vídeo não cria UUID. Reconexão interna de rota `plugin://` recebe `smarted_vast_resume=<UUID>`; esse **novo parâmetro interno** não reescreve os valores já existentes nem é aplicado ao URL HTTP de mídia. Retomada velha não pode retomar sobre seleção nova.
9. O vigia Live conserva seu controle anterior e inclui o UUID no selo. Ações de fallback/reabertura são atômicas em relação à admissão de seleção nova, sem reset global de flags.
10. VIP continua isento. Erro de construção/start do worker libera o conteúdo atual; não é contabilizado como impressão, e a próxima seleção pode tentar novamente.

### Seed, pacote e atualização de instalação existente

Foram encontrados dois `default.py` de origem distintos:

- Seed: `f938c3848f4d95e0a131faf7b22c5263604ec92ec363d86800da2bb6d5df9b42`.
- Pacote interno: `e59e2e774fd7a81f6b264e276903c6a91c6175202789c560a69c005ac7b9979e`.

O primeiro build foi corretamente bloqueado ao rejeitar a suposição de igualdade entre eles; **não publicou release**. Cada variante agora recebe apenas seus próprios hooks, preservando o restante do respectivo código. A comparação de AST protege todas as demais funções. Os outros membros do ZIP interno são idênticos.

Uma instalação atualizada pode continuar usando o addon já extraído no perfil, mesmo com o asset do APK atualizado. Por isso há migração atômica, idempotente e restrita aos dois hashes originais, com payload correspondente a cada variante. Revisão desconhecida/modificada localmente não é sobrescrita. O reparo de pacote reaplica essa verificação para não reintroduzir uma variante sem hook. Nenhum pedido de limpar dados ou desinstalar.

## Arquivos de implementação

- `android-build/selection-flow/selection_vast.py`: integração/posse; usa o engine/player existentes.
- `tools/patch_selection_flow.py`: transformações presas ao SHA do APK original, variantes e comparação integral assinada.
- `tools/test_selection_flow.py`: testes controlados com parser/observer/tracking originais.
- `tools/test_selection_flow_upgrade.py`: migração com bytes reais do APK e VFS controlado.
- `.github/workflows/release-selection-flow.yml`: testes antes da geração, assinatura com a chave existente, preservação e publicação única.
- `tools/selection_flow_release_notes.py`: evidências compactadas e limites nativos explícitos.
- Dispatcher e ferramentas de leitura somente para auditoria do fluxo.

Os quatro rascunhos não rastreados de navegação continuaram fora dos commits e do build.

## Testes e limites

**Local:** 16 testes novos passaram; 15 testes anteriores de cleanup passaram; `npm run verify` concluiu com código 0 e skips legados declarados; compilação Python, YAML e `git diff --check` aprovados.

Matriz nova: filmes consecutivos, episódios, canais consecutivos, troca/reseleção, VOD→Live e Live→VOD, mesma sessão, retorno em outro intérprete, request failure, no-fill, no-start, player refusal/error/stop, timeout, próxima seleção após cada terminal, callbacks/resolver antigos, substituição durante download, falha de Thread.start, altura de escolha, VIP e vigia antigo com mesmo caminho.

Os testes executam o parser e o observer/tracking do original com relógio, transporte e eventos Kodi controlados. **Não há rede nem pixels reais.** Um evento Ended controlado não equivale a Ended observado no Android. Outro intérprete controlado não é reinício Android.

O pipeline confere ainda a migração de ambas as variantes, idempotência, revisão desconhecida intocada, payload corrompido rejeitado, assinatura/certificado, alinhamento, pacote/versão/ABIs e todas as entradas assinadas. Instalação/boot Android é um teste separado e não comprova ciclo anúncio→conteúdo.

**Não homologados:** catálogo e seleção reais no Android nesta entrega, inventário real, impressão/quartis/complete recebidos pelo provedor, retorno de anúncio real em TV física, alternância e reinício com reprodução real. Os bloqueios RPC anteriores não foram repetidos indefinidamente nem classificados como no-fill.


## Resultado assinado e arquivos do APK

**8.048 entradas existentes idênticas, seis existentes alteradas e três adicionadas**. A comparação integral do APK assinado limitou as diferenças a:

1. `AndroidManifest.xml`: sete componentes AdMob desabilitados, sem reconstrução de DEX/resources.
2. `assets/addons/service.smarted.bootstrap/smart_ads.py`: limpeza anterior retida, instalação do hook e separação entre callbacks e seleção.
3. `assets/addons/service.smarted.bootstrap/ao_vivo.py`: selo de seleção, ações automáticas protegidas e proveniência de reabertura plugin.
4. `assets/addons/service.smarted.bootstrap/repair.py`: reaplicação restrita do hook após extrair o pacote original.
5. `assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`: hooks nos dois owners/nove handoffs.
6. `assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip`: hooks próprios da sua variante de default.py; demais membros idênticos.
7. `assets/addons/service.smarted.bootstrap/selection_vast.py`: integração nova, sem engine/player próprio.
8. `assets/addons/service.smarted.bootstrap/selection-providers.zip`: payloads de migração das duas variantes.
9. `assets/addons/service.smarted.bootstrap/selection-providers.json`: hashes de origem/destino da migração.

Todos os DEX e as fontes `ads_vast.py`, `ads_regra.py`, `vast_live.py`, `ad_return.py` e `live_return.py` são idênticos ao original. Pacote `smartedtv.full`, versão 1.0.161/code 2103147 e ARM64+ARMv7 mantidos. Certificado SHA-256 original **`ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`**, assinatura v1/v2/v3 e alinhamento conferidos; SDK/IDs AdMob retidos, gates desabilitados.

## Resultados efetivamente executados

| Grupo | Resultado | Limite |
|---|---|---|
| Seleção/engine controlados | **16 testes PASS** na CI, antes do APK | Transporte/tempo/eventos Kodi controlados; sem pixels reais |
| Migração com bytes reais do APK | **PASS**: ambas as variantes, idempotência, outros membros ZIP preservados, desconhecido intocado, corrupção rejeitada | VFS temporário, não upgrade real Android |
| Cleanup anterior | **15 PASS** | Não substitui a nova suíte de seleção |
| Probe anterior e driver | **7 + 10 PASS** | Probes/controlados, não reprodução nativa |
| `npm run verify` | **exit 0** | Skips legados declarados nos logs |
| Payload/assinatura/ABI/zipalign/aapt2 | **PASS** antes e após assinatura; certificado reconferido antes do upload | Não comprova conteúdo tocando |
| Android API 30 com tradução ARM | **Install Success; Splash Status ok/COLD, 3104 ms; PID 5351** | Não executado ciclo VOD/Live real |
| Triagem AdMob/measurement no PID | **0 linhas no recorte observado** | Não prova zero chamadas globalmente; sete gates estáticos verificados |
| Publicação | **PASS**, digest público igual ao artefato original | Recuperação sem rebuild após 403 na criação automática |

Não se reivindica reprodução nativa do defeito de produção, inventário garantido, contabilização do provedor, TV física ou reinício Android com novo ciclo de anúncio. Instalação/launch não foram apresentados como playback.

## Evidências

- [Identidade publicada e assets](evidence/vast-explicit-selection/release-identity.json).
- [Preservação assinada e gates](evidence/vast-explicit-selection/preservation.json).
- [Auditoria de participantes/owners/hashes original versus anterior](evidence/vast-explicit-selection/flow-audit.json).
- [16 testes](evidence/vast-explicit-selection/selection-regressions.txt), [migração](evidence/vast-explicit-selection/upgrade-regressions.txt).
- [Boot e limites](evidence/vast-explicit-selection/native-boot-summary.json), [assinatura](evidence/vast-explicit-selection/signature.txt).
- Diffs: [seed](evidence/vast-explicit-selection/provider.py.diff), [pacote](evidence/vast-explicit-selection/provider-package.py.diff), [monitor](evidence/vast-explicit-selection/smart_ads.py.diff), [vigia](evidence/vast-explicit-selection/ao_vivo.py.diff), [reparo](evidence/vast-explicit-selection/repair.py.diff).
- [Run de build](evidence/vast-explicit-selection/build-run.json), [run de publicação](evidence/vast-explicit-selection/publication-run.json).
- Inventário completo `all-entries.json`, testes anteriores, badging e assinatura de base também anexados à release e ao artefato da CI.
