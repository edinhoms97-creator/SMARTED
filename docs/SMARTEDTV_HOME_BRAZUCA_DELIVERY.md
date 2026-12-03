# SMARTEDTV — entrega universal Brazuca/VAST

## Download publicado

- [SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-home-brazuca-46789951795-1/SMARTEDTV-universal.apk)
- [Nova pré-release identificada](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-home-brazuca-46789951795-1)
- Identificador: `smarted-home-brazuca-46789951795-1`.
- Versão interna Android: **1.0.161**, versionCode **2103147**, mantidos para reutilizar o APK sem reconstruir/alterar manifesto.
- Pacote: `smartedtv.full`; arquiteturas ARMv7 e ARM64.
- Tamanho: **263.735.101 bytes**.
- SHA-256: `39b67dacdde8bab440ffae7e26d9a0a2007d25ae5140a5d0e012b4a129e9ae1a`.
- Commit exato usado para gerar o APK: `72c20b13e2348a6e695ecd651dfc8e6014580f19`.
- Build e Android: [46789951795](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46789951795).
- Publicação concluída: [46902574071](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46902574071), commit do fluxo de entrega `6b9230837463fc179a3b10e117f35e12df95b659` (não é outro build do APK).
- Certificado SHA-256 preservado: `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`.

O fluxo de publicação baixou o artefato assinado já validado, conferiu SHA, manifesto de 2.136 arquivos, auditoria das alterações, identidade/arquiteturas e evidência nativa positiva de hooks. Executou novamente as regressões controladas com o APK doador fixado por hash e publicou sem reconstruir/reassinar. O digest do asset na API do GitHub foi conferido após o upload. Nenhuma release anterior foi substituída.

## Arquivos modificados no APK

Em relação ao APK VAST publicado de SHA `e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6`, **exatamente quatro entradas de conteúdo** mudaram:

1. `assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`
2. `assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip`
3. `assets/addons/service.smarted.bootstrap/selection-providers.json`
4. `assets/addons/service.smarted.bootstrap/selection-providers.zip`

As duas primeiras restauram os bytes exigidos pelo instalador nativo. As outras ampliam os dados da migração já existente para preservar os nove handoffs e reaplicar os hooks após a atualização conhecida do Brazuca. **8.053 entradas preservadas**, nenhuma adicionada/removida na auditoria de conteúdo. A assinatura do contêiner foi gerada no build original do candidato usando o mesmo certificado; não foi refeita na publicação.

Todos os DEX, manifesto Android, bibliotecas, recursos, layout/Home/categorias/Favoritos e fontes dos addons de sistema, incluindo o motor VAST e tracking ClickAdilla, permanecem idênticos à base VAST. AdMob continua desativado: os sete componentes desabilitados do manifesto não foram alterados. Preservação estática não equivale a provar ausência de tráfego em todo aparelho.

## Testes efetivamente aprovados

- Cinco testes controlados do contrato de instalação/hash; auditoria dos bytes do APK com **zero divergências nos 2.136 arquivos** do perfil.
- Migração sobre APKs reais: variantes anteriores, idempotência, preservação de versão local desconhecida e reaplicação após os bytes reais da atualização observada passarem por `SaveToFolder`.
- Dezesseis regressões controladas VAST.
- Cinco testes controlados JSON-RPC, incluindo UTF-8 fragmentado em TCP e resposta maior que 150 KB.
- Dois testes controlados para não interpretar falha/timeout ADB como bytes de provider ou ausência de hooks.
- `npm run verify` concluído localmente; mantém os skips informados pelas suítes. Não se trata de aprovação de playback no Android.
- Build: alinhamento, assinatura v1/v2/v3, certificado, pacote, versão e arquiteturas conferidos.
- Android no run 46789951795: instalação dos **2.136 arquivos**, Brazuca habilitado e bootstrap **pronto**.
- Android após atualização para Brazuca **14.11.26**: provider migrado de SHA `fdbb02366769282daf862b52b95810107223bec4f9d9ac7192a84e1e2c91c124`, **nove handoffs** e persistência do updater presentes.
- Consultas nativas: Home com **30 filmes e 30 séries**; Desenhos com **953 itens**; TV com **11 categorias e 683 entradas** na lista de canais. Todos os menus de categorias responderam na passagem após o preparo. Quantidades são de itens/listas, não prova de reprodução ou imagens renderizadas.
- Publicação 46902574071: todos os passos concluídos; SHA do asset publicado igual ao do build, sem reconstrução.

## Testes pendentes, bloqueados ou não executados

- Listas completas de Filmes, Novelas e Animes: erro UTF-8 do cliente de diagnóstico na primeira validação; não aprovado. A ferramenta foi corrigida, sem mudar o APK.
- Lista completa de Séries: timeout, não aprovada.
- Favoritos: consulta vazia sem erro no primeiro ensaio; **adicionar/listar/remover item não foi executado com confirmação**. Não houve alteração do código de Favoritos para fabricar sucesso.
- Recheck 46792348249: ping inicial e addon responderam, mas consultas e leituras ADB posteriores expiraram. Falha de execução; não prova regressão nem aprovação. A contagem de hooks calculada sobre o marcador textual `timeout` nesse relatório bruto é inválida e está identificada nas evidências anexas.
- Captura visual dos avisos transitórios de carregamento/pronto, imagens efetivamente renderizadas, playback VOD/Live, ciclos reais de anúncios/pixels e painel ClickAdilla: não aprovados.
- Atualização sobre perfil de usuário existente, aparelho físico e futuras revisões Brazuca desconhecidas: não validados. A migração reconhece hashes específicos; não se promete persistência dos hooks em atualizações arbitrárias futuras.

## Instalação e evidências

Baixe o APK e tente instalar como atualização, preservando os dados. Não é necessário desinstalar nem limpar dados como parte desta entrega. A recuperação de um perfil já danificado no aparelho físico ainda depende do comportamento do instalador nativo original e não foi aprovada neste ensaio.

A release contém `preservation.json`, `all-entries.json`, `signature.txt`, `badging.txt`, `seed-migration-tests.txt`, `final-controlled-tests.txt`, `vast-regressions.txt`, evidências nativas e o recheck bloqueado. A tabela detalhada na página da release distingue timeout de falha UTF-8 do cliente; o primeiro `INSTALLATION.md` anexado agrupou ambos como timeout. Este documento e as notas da release esclarecem a classificação correta, sem alterar o APK.

**Entrega autorizada para instalar e testar em dispositivo real; não é declaração de aprovação integral do catálogo ou de reprodução.**
