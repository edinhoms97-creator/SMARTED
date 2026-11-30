# SMARTEDTV — três ajustes VAST sobre a versão recuperada

## Entrega para teste físico

- **[Baixar SMARTEDTV-universal.apk diretamente](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-original-ads-46466727859-1/SMARTEDTV-universal.apk)**.
- [Release, inventário individual e diffs](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-original-ads-46466727859-1).
- [Build 46466727859 aprovado](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46466727859).
- Commit do APK: **`5cac6e38b81d5379ceeea594a700e1c3346addfa`**.
- SHA-256: **`93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`**.
- Tamanho: **263.226.677 bytes**. Universal ARM32 + ARM64.

**Não é aprovação de reprodução física nem de contabilização no painel Clickadilla.** As regras e o envio de tracking foram verificados com módulos recuperados, doubles e servidor HTTP local real. Não foram simuladas impressões de produção nem declaradas como receita/fill real.

## Referência exclusiva e preservação do binário original

- Build recuperado usado: **45992589750**, a versão imediatamente anterior ao 45996397116.
- Fonte histórica: `6b45630cf007191c22f8c74305c3321647527949`.
- SHA-256 da base reconferido antes de modificar:
  `f6ecfb6059bd1afbfadb9bd81065f45887781c1223e2d85b3bf19f748c7f44c6`.
- Cópia intocada `reference-original.apk`, somente-leitura, preservada no artefato `SMARTED-VAST-three-authorized-changes` do build. Hash conferido novamente após a geração.
- [Estado prévio do repositório](evidence/vast-three-changes/baseline.json): HEAD `a7d42550290c13785e2086993141bd8e5177c333`, árvore limpa.

O pipeline abre e transforma o APK assinado recuperado. Não recompila Kodi/DEX/recursos nem reconstrói uma versão posterior. Nenhum overlay de versões posteriores é importado. O original do Dropbox não foi sobrescrito.

## 1. Uma oportunidade por novo conteúdo, sem 2 minutos

No `ads_regra.py`, removidos exclusivamente os dois bloqueios por tempo de `pode_anunciar`, com `INTERVALO=0`. Permanecem as verificações originais de conteúdo atual, tentativa feita e anúncio da sessão.

Uma tentativa é reservada sob o lock de oportunidade já existente **antes** de despachar a chamada. Assim, callbacks duplicados, ausência de anúncio e falha não geram novas tentativas naquela abertura. Não há timer de repetição durante a reprodução. Uma nova troca de conteúdo pode consultar a tag novamente, mesmo que o provedor ofereça o mesmo criativo.

A reserva de tentativa não é uma impressão nem uma confirmação de exibição. Impressões continuam dependentes do início de reprodução confirmado pelo VAST original. O sistema não inventa fill ou bloqueia conteúdo aguardando anúncio indisponível.

VIP preservado. Nenhum novo limite de sessão, atraso, cooldown, cache de no-fill ou barreira de elegibilidade foi criado.

## 2. TV ao vivo pela mesma rota VAST

A classe `MonitorPreRoll` recuperada já monitora **qualquer stream de vídeo**, incluindo canais, filmes e episódios. Foi preservada integralmente, com seus callbacks e tratamento de retomada.

A elegibilidade em `mostrar_preroll` deixa de vetar uma nova chave de conteúdo apenas porque Kodi manteve o mesmo número de sessão. Isso, junto à remoção dos 120 segundos, libera cada canal novo pela **mesma rota VAST existente**, sem criar outro player, serviço, anúncio ou mecanismo de retomada.

Pause/seek/reconexão com a mesma chave continuam bloqueados pela tentativa já registrada. Os guardas originais de retorno do anúncio, inclusive a janela original de retorno, permanecem intactos; não se removeu essa proteção como se fosse um intervalo de monetização.

## 3. Tracking fornecido pela plataforma, sem duplicar impressão

- Coleta os URLs de Impression/Error/Tracking somente dos documentos Wrapper/InLine do caminho que o resolvedor original efetivamente percorreu e do MediaFile selecionado.
- Não altera a escolha da tag, do Wrapper, do InLine, da VMAP, do criativo ou do MediaFile.
- Impression é despachada no ponto original **após** `_aguardar_anuncio_tocar`; nunca só porque houve agendamento ou download do XML.
- Deduplicação por evento, URL e reprodução, **antes** de expandir cachebuster. Impression repetida no Wrapper e InLine com o mesmo URL é enviada uma vez nessa reprodução.
- Uma nova reprodução tem estado de deduplicação novo, sem impedir repetição legítima de criativo.
- Mantidos os pontos originais de start, quartis observados, complete, skip e error. CreativeView e progress com offset usam os URLs fornecidos no XML.
- A conclusão não fabrica quartis que não foram observados. Isso é correção de contabilização, não mudança de decisão de conclusão/reprodução.
- O transporte `disparar` original permanece idêntico, incluindo seu tratamento existente de CACHEBUSTER/TIMESTAMP. Contexto ADPLAYHEAD/ASSETURI/ERRORCODE e aliases de cachebuster são aplicados somente aos pixels, não à tag.
- O helper não interpreta resposta HTTP de pixel como aprovação financeira da plataforma. Não há retry artificial para produzir impressões adicionais.

**Não houve teste de receita/impressão no painel Clickadilla.** Não há prova de contabilização do lado do provedor nesta execução. Um servidor HTTP local confirmar um único recebimento não equivale ao painel da plataforma.

## Arquivos efetivamente modificados no APK

Apenas:

1. `assets/addons/service.smarted.bootstrap/ads_regra.py`
   - Dois bloqueios temporais removidos; constante 120 → 0; reserva da tentativa por conteúdo.
2. `assets/addons/service.smarted.bootstrap/smart_ads.py`
   - Somente `mostrar_preroll`: diferencia nova chave da duplicidade na mesma sessão e reserva a tentativa antes de despachar.
3. `assets/addons/service.smarted.bootstrap/ads_vast.py`
   - `exibir`: captura exclusivamente metadados de tracking da cadeia já seguida.
   - `reproduzir`: somente chamadas de tracking/contabilização; não muda decisões de playback, relógios, sleeps, watchdogs ou retorno.
   - Helpers `_vast_tracking_*` embutidos no mesmo módulo; nenhum novo addon/serviço/dependência.

Os metadados/bloco de assinatura são renovados por necessidade de reassinatura e são a exceção explicitamente separada da comparação de conteúdo.

## Comparação individual e verificações de escopo

- Todas as entradas não relacionadas à assinatura foram comparadas com a referência assinada.
- **8.049 entradas idênticas**; somente as três entradas autorizadas diferem.
- [Inventário individual completo](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-original-ads-46466727859-1/all-entries.json).
- [Resumo do APK assinado](evidence/vast-three-changes/signed-preservation.json).
- [Resumo das fontes e cópia original](evidence/vast-three-changes/source-preservation.json).
- Comparação AST do controle de `reproduzir`, normalizando somente operações de tracking e o bloco original de quartis sintéticos na conclusão.
- Classe `MonitorPreRoll` inteira e demais funções/constantes não autorizadas comparadas por AST.

Preservados: URL original **`https://vast.yomeno.xyz/vast?spot_id=1508180`**, configuração e transporte da tag, seleção Wrapper/InLine/VMAP, macros preexistentes, watchdogs, reprodução, retomada e player nativo. AdMob e seu estado, VIP, skin, interface, Manifest, QR Codes, Cakto, identidade, DEX, bibliotecas ARM32/ARM64, downloads, atualizações, navegação, catálogo e todos os arquivos Brazuca/DNS também permaneceram idênticos.

Não foi incorporada a tentativa anterior de correção do Brazuca. Não se aplicaram os patches VAST dos builds posteriores ao recuperado.

## Assinatura e integridade

Houve reempacotamento ZIP, alinhamento 16 KB e reassinatura com a chave existente do pipeline. O certificado do APK final foi comparado ao certificado da referência e é **o mesmo**. `apksigner verify --verbose --print-certs`, `zipalign`, inspeção ARM32/ARM64 e checksum passaram.

Manifest/versionCode não foram alterados. Nenhuma compilação/reconstrução de DEX, bibliotecas nativas, Kodi ou recursos Android.

## Testes executados

`npm run verify` aprovado e **12 testes específicos aprovados contra os módulos completos extraídos do APK recuperado**:

1. Filmes, episódios e canais novos em sequência, sem esperar 120 segundos, e ausência de anúncio periódico no mesmo conteúdo.
2. Troca de canal com o mesmo número de sessão do player.
3. No-fill, tentativa única, VIP e reset controlado da abertura.
4. Callbacks concorrentes para o mesmo início, com uma tentativa.
5. Impression Wrapper/InLine após início confirmado em double; nova abertura com novo tracking.
6. Duplicidade entre Wrapper/InLine e chamadas concorrentes de tracking.
7. Player não iniciado e VAST sem criativo: nenhuma impressão.
8. Fim antecipado sem inventar quartis; skip/erro sem complete indevido.
9. Envio **HTTP local real**, com um recebimento e cachebuster expandido — não um pixel de produção.
10. Callbacks da classe original cobrindo filme, episódio e canal, inclusive troca de canal na mesma sessão. É execução do código com doubles, não instância nativa de `xbmc.Player`.
11. Macros de contexto e pixels relativos.
12. Comparação das funções/constantes não autorizadas e do controle original de playback.

Os testes verificam tentativas e eventos observados em ambiente controlado. Não podem prometer que haverá inventário de anúncio a cada abertura real.

## Validação Android e pendências

[Execução Android 46467156825](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46467156825), com o **APK final exato** (SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`):

- Emulador Android 30 x86_64 com bridge ARM; não um aparelho físico.
- Instalação: `Success`.
- Lançamento: `Status: ok`, cold start de 2.554 ms. Isso não aprova todas as telas ou ciclos de reprodução.
- Os três módulos novos foram encontrados no cache de assets do APK instalado com hashes **idênticos** aos arquivos assinados. O segundo caminho do perfil Kodi não continha esses arquivos, o que foi registrado, não ocultado; a evidência positiva é do caminho de assets extraído.
- O log contém acionamento do vigia original da entrada antes da Home e carregamento posterior da tela de entrada. Nenhum workaround ou mudança de startup foi aplicado; a interface física não é declarada aprovada a partir desse log.
- Status literal: `apk-launch-attempted-content-cycles-not-executed`.
- [Resultado sanitizado e hashes por caminho](evidence/vast-three-changes/android-exact-apk.json).

A prova de instalação e presença de código no cache não prova execução de um anúncio, retomada de filme/canal ou contabilização no painel. Não foram executados ciclos de conteúdo no emulador nem enviadas impressões reais para fingir essa aprovação.

**Não comprovados:** reprodução de filme/série/canal do catálogo no aparelho físico, exibição de anúncio real e contabilização no painel Clickadilla. Nenhuma impressão de produção foi fabricada para substituir esses testes.
