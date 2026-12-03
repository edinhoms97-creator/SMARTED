# SMARTEDTV — candidato de correção local do resolvedor Brazuca

## APK desta execução

- **[Download direto — SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-content-46325913943-1/SMARTEDTV-universal.apk)**.
- [Release e relatórios](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-content-46325913943-1).
- [Build 46325913943](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46325913943), concluído com sucesso.
- Fonte do candidato: **`af9178a2665c16e85734fc000358cfd314a4427b`**.
- SHA-256 do APK final: **`d0a125de070630310f53007ca0fe297283537905e39d3d1aa64d0136bece9948`**.
- Tamanho: **263.226.677 bytes**, universal ARM32 + ARM64.

**Candidato, não versão funcionalmente validada.** A correção local foi aplicada e testada; a fonte remota ainda apresentou timeout. Não foi possível obter um link real de filme/episódio nesta rodada nem demonstrar reprodução física. Também não se comprovou migração automática do resolvedor em um perfil Kodi já existente. Não desinstale nem apague seus dados para tentar aplicar a atualização.

## 1. Referência exclusiva, novamente conferida

O pipeline baixou o **binário já assinado** restaurado do build `45996397116`, não reconstruiu o app a partir do checkout atual:

- Release: `smarted-original-ads-45996397116-1`.
- Fonte histórica: `9436b5ef63fe1e4d569328990c92ab1514ce9b0b`.
- SHA-256: **`33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67`**.
- Tamanho: 263.222.581 bytes.
- `sha256sum -c` obrigatório antes de qualquer alteração.
- Cópia intocada: **`reference-original.apk`**, somente-leitura, incluída no artefato `SMARTED-Brazuca-resolver-candidate` da execução. Hash reconferido após o empacotamento e igual à referência.
- Original do Dropbox não foi sobrescrito. Nenhuma operação de escrita no Dropbox foi usada.

O estado inicial do repositório foi registrado em [baseline.json](evidence/content-resolver-candidate/baseline.json), incluindo `fca8b34`, árvore limpa e a identidade binária correta. O uso de utilitários novos de build/teste não importa patches históricos no APK; o patcher é independente dos overlays posteriores e só lê e transforma os dois resolvedores existentes no binário fixado.

## 2. Causa técnica e limites

A mensagem enganosa pertence ao `default.py` do addon Brazuca. O código original:

1. retornava `''` em determinadas exceções de `getMovieData`;
2. descartava falhas no wrapper `resolver_api`;
3. podia encaminhar resposta HTTP de erro ou vazia para os parsers como se fosse conteúdo normal;
4. repetia a requisição após `SSLError` com `verify=False`;
5. usava literalmente avisos de operadora/WARP para falhas distintas;
6. passava o redirecionamento JSON diretamente ao Requests, sem resolver URL relativa;
7. concatenava o link do servidor sem validar sua estrutura HTTP(S).

Esses são defeitos locais demonstrados no código e nos testes, não uma conclusão de bloqueio de operadora.

O diagnóstico anterior `fca8b34` demonstrou resolução DNS nativa, TCP e TLS 1.3 verificado funcionando no runner, seguidos de ausência de resposta HTTP antes do timeout. Nesta rodada, o **código extraído do candidato final** consultou `https://www.overflix.download/` e recebeu novamente timeout de leitura em **10,045 s**. A falha foi classificada como `read_timeout`, não ocultada por uma string vazia nem identificada como bloqueio da operadora.

Mensagem produzida pelo candidato:

> Não foi possível obter o link. O servidor não respondeu dentro do prazo de leitura.

O teste não distingue indisponibilidade da fonte de filtragem/WAF ou de uma restrição no caminho específico do runner. Não demonstra a causa na rede do celular, nem disponibilidade global do serviço. Não se trocou DNS, serviço, endpoint ou provedor para tentar obter acesso.

## 3. Correção implementada

- Exceções de obtenção de links são propagadas com classificação segura, sem expor tokens, cookies, corpo de resposta ou URLs assinadas.
- Diferencia DNS, conexão TCP, timeout de conexão/leitura, TLS, HTTP (com código), redirecionamento, resposta vazia e resposta fora do formato esperado.
- Remove a repetição insegura e exige validação TLS no transporte corrigido.
- Verifica status HTTP antes de entregar a resposta ao parser, inclusive no caminho HEAD.
- Não aceita corpo/cache vazio como sucesso de obtenção de links.
- Resolve redirecionamento JSON relativo em relação ao endpoint original, sem trocar sua configuração.
- Valida o link retornado como URL HTTP(S), rejeitando credenciais na URL, caracteres de controle, espaços e porta inválida.
- Detecta ausência de servidores sem transformá-la em falsa acusação à operadora.
- Substitui somente os literais de aviso enganosos nos demais pontos de falha do resolvedor. Em `player_normal`/`playlist`, muda apenas o texto da falha: os comandos de reprodução e de navegação não foram alterados.

Não houve novo DNS alternativo, proxy, VPN, monkeypatch de sockets, bypass TLS ou mecanismo de contorno de acesso. O mecanismo de DNS preexistente do addon não foi substituído. Endpoints, servidores de mídia, catálogo, cabeçalhos AJAX/Referer, timeouts originais `(5,10)` e política original de retry HTTP foram preservados; a exceção deliberadamente removida é a recursão insegura após falha TLS.

## 4. Todos os arquivos modificados no APK

Exatamente **duas entradas** (além dos metadados/bloco de assinatura necessários à reassinatura):

1. `assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`
2. `assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip`
   - Dentro do ZIP, **somente** `plugin.video.BrazucaPlay.Matrix/default.py` difere; todos os outros membros são idênticos.

O código auxiliar de erros é inserido no próprio `default.py`; não há novo addon, dependência ou serviço. As camadas originais de compressão são reempacotadas mantendo cabeçalhos e sufixos. Não se adicionou chamada de instalação ao bootstrap.

Funções alteradas no resolvedor do perfil embutido: `getMovieData`, `resolver_api`, `overflix_resolver`. Os pontos `player_normal` e `resolver1_episodes` até `resolver5_episodes` recebem apenas substituição de literal de erro. No pacote legado embutido, `getMovieData` recebe o tratamento de transporte; `player_normal`/`playlist`, somente literais de falha. Não se substituiu uma versão de addon por outra.

Ferramentas/documentação do repositório foram adicionadas para construir, testar, auditar e relatar a alteração; elas não são novos componentes instalados no app. Os overlays VAST de revisões posteriores não são utilizados.

## 5. Comparação individual e preservação

O APK final assinado foi reaberto e comparado com a referência:

- **8.052 entradas não relacionadas à assinatura examinadas individualmente**.
- **8.050 entradas idênticas**.
- Exatamente as duas entradas autorizadas diferem.
- O ZIP interno do Brazuca também foi comparado membro a membro.
- Verificação AST das demais funções do addon e transformações textuais delimitadas impedem alteração fora das funções/literais de erro autorizados.

Foram preservados byte a byte: **DEX, bibliotecas nativas, VAST completo, configuração de anúncios, AdMob, Manifest, identidade do pacote, recursos Android, skin, telas, QR Codes, bootstrap/inicialização e demais entradas**. VIP, Cakto, navegação, validação, downloads, atualizações e código nativo do player não receberam alterações.

VAST da referência mantido exatamente: **`https://vast.yomeno.xyz/vast?spot_id=1508180`**. AdMob permanece no estado original. Não foram feitas novas consultas de anúncios para tentar comprovar fill, nem mudanças de comportamento intencionais no sistema de anúncios. A comparação binária preserva sua implementação; não é uma nova comprovação física de anúncios.

- [Inventário de todas as entradas, hashes antes/depois](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-content-46325913943-1/all-entries.json).
- [Resumo da comparação assinada](evidence/content-resolver-candidate/signed-preservation.json).
- [Comparação das fontes e hash da cópia intocada](evidence/content-resolver-candidate/source-preservation.json).

## 6. Assinatura e integridade

**Houve reempacotamento, realinhamento 16 KB e reassinatura** com a chave de teste existente no pipeline. Não se compilou Kodi, código nativo, DEX, recursos ou Manifest.

`apksigner verify --verbose --print-certs` passou. O SHA-256 do certificado do candidato foi comparado com o certificado do APK-base e é **igual**. Não houve troca de identidade de assinatura em relação à referência restaurada. `zipalign` e a inspeção ARM32/ARM64 também passaram. Manifest/versionCode foram preservados; a identificação desta entrega é o run/release, não uma versão inventada no Manifest.

## 7. Testes efetivamente executados

- `npm run verify`: aprovado no CI.
- **10 testes do novo resolvedor: aprovados no CI**, incluindo transformação das fontes completas extraídas do APK-base, sem importar o addon inteiro.
- Sucesso HTTP local real com redirecionamento 302 relativo.
- Corpo válido, preservação de URL, cabeçalhos AJAX/Referer e timeout original.
- Falhas DNS, TCP, conexão/leitura, HTTP 403/429/503, TLS e ciclos de redirecionamento injetadas de forma controlada.
- Exigência de validação TLS e ausência de repetição `verify=False`, mesmo quando solicitada pelo chamador.
- Resposta vazia, JSON inválido, ausência de servidores e URL final inválida.
- Propagação de falha do wrapper da API e casos de indentação do pacote legado.
- Resolução de redirecionamento JSON relativo e retorno do link esperado para o chamador em teste controlado. **Contrato de retorno, não execução do player Kodi.**
- Consulta real com as funções do candidato final: timeout de leitura classificado corretamente, sem atribuição à operadora. Nenhum link de mídia real foi obtido nesta rodada.

Um emulador Android foi usado para inspecionar o **candidato intermediário** `46325617452`, não o APK final: instalação e lançamento tiveram sucesso, mas a inspeção do resolvedor no perfil retornou `SyntaxError` e **não comprovou entrega ao perfil**. Isso não prova que o app inteiro falhou com erro de sintaxe: foi a etapa de decodificação/inspeção que não conseguiu confirmar o código. O resultado está separado em [android-earlier-candidate-probe.json](evidence/content-resolver-candidate/android-earlier-candidate-probe.json) e não é apresentado como aprovação do APK final. Nenhum ciclo nativo de conteúdo foi executado.

**Não executados:** reprodução física, obtenção de links em Wi-Fi físico, segunda rede independente, móvel, Android TV/TV Box físico, execução de filme/episódio pelo Kodi ou confirmação nova de VAST em aparelho.

## 8. Limite importante de instalação em perfil existente

Este candidato altera somente as cópias do resolvedor **embutidas no APK**, conforme a autorização de não tocar bootstrap, atualizações ou recursos protegidos. O processo original de reparo instala addons ausentes, mas não garante substituição de código já existente em um perfil Kodi.

**Instalar o APK por cima não comprova que o addon já instalado recebeu a alteração.** A migração automática não foi implementada por exigir um ponto de entrega fora dos arquivos autorizados. Não será escondida essa limitação, nem recomendado limpar dados ou instalar um pacote legado completo sobre um addon diferente.

Portanto, a entrega contém a correção local e o APK candidato solicitado, com VAST e demais recursos preservados, **mas não pode ser anunciada como solução funcionalmente validada para uma instalação existente**. A disponibilidade da fonte e a aplicação do resolvedor no perfil permanecem pendências distintas.
