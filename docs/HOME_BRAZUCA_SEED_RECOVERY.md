# Recuperação da entrega do perfil Brazuca — preservando o VAST atual

## Falha identificada

O relato adicional de que não aparecem o carregamento do Brazuca nem o aviso de conteúdo pronto levou à investigação do instalador anterior ao Kodi, não a uma alteração visual da Home.

O APK publicado `e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6` contém dois arquivos de perfil modificados pelos hooks VAST, mas mantém o manifesto original de instalação:

- `assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`;
- `assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip`.

A classe nativa **SeedBase** fixa o SHA-256 do próprio manifesto e valida **tamanho e SHA-256 de cada arquivo** durante a cópia para uma pasta temporária. Só instala o perfil quando todas as verificações terminam. Portanto, atualizar apenas esses dois arquivos, sem respeitar esse contrato, impede a instalação do perfil inteiro.

### Evidência anterior ao reparo

Android real em emulador API 30, APK publicado sem reconstrução, sem injeção de catálogo ou módulo:

- Run [46785571109](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46785571109).
- Log nativo: `SeedBase: falhou (IOException)` e `SeedBase: perfil NAO instalado; o Kodi abre do zero`.
- Bootstrap: seis tentativas sem encontrar o pacote Brazuca e suas dependências; termina com `perfil incompleto`.
- `Addons.GetAddonDetails`: erro; Brazuca não registrado.
- Diretórios reais de filmes, séries, novelas, animes, desenhos, TV e Favoritos: erro. Nenhum deles foi tratado como sucesso.
- O aviso `Conteudo pronto para usar` é condicionado pelo serviço ao preparo bem-sucedido. A correção não consiste em exibir esse aviso artificialmente.
- Run de leitura [46786804307](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46786804307): confirmou o contrato por disassembly da classe nativa e os hashes antigos nas duas linhas do manifesto.

[Evidência resumida, hashes e comparação histórica](evidence/home-seed-recovery/before-root-cause.json).

## Comparação histórica e limite da conclusão

Foram comparados os APKs VAST atual, Tracking-F e referência `9436b5e`. Os 20 arquivos selecionados de Home, widgets, navegação, Favoritos e bootstrap são idênticos nos três. A comparação de **todas as entradas** também foi recuperada: as diferenças estão nos arquivos de anúncios, assinatura/manifesto Android e nos dois seeds do provider, não em um novo desenho de Home.

A referência `9436b5e` fora confirmada para anúncios; não é correto chamá-la de última Home funcional sem prova de catálogo. O doador `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414` é a base exata anterior aos hooks de seleção, usada **somente para recuperar os dois seeds do contrato nativo**. Nenhum rollback do aplicativo inteiro é aplicado.

A linha de séries da Home busca feeds públicos independentemente do Brazuca. Por isso ela pode aparecer mesmo quando o addon está ausente. A barra superior também possui fallback para rotas reais; aparecerem botões não comprova que essas rotas carregaram.

## Correção cirúrgica

Implementação inicial: `6a7fb9c`. Preservação após atualização real: `413a760`.

1. Recuperar os dois seeds originais cujo conteúdo é exigido pelo manifesto nativo já existente.
2. Não alterar o manifesto de perfil, o manifesto Android, nenhum DEX, biblioteca, layout, ordem de categorias nem fonte Python dos addons de sistema, incluindo todo o controlador/motor VAST.
3. Manter a função **já existente** `selection_vast.install_provider()`. Ampliar somente seus dois arquivos de dados, `selection-providers.json` e `selection-providers.zip`, para reconhecer também a revisão do provider realmente observada após atualização no Android.
4. Preservar os mesmos nove handoffs VAST e todos os demais resolvedores. Apenas `SaveToFolder`, no provider migrado, reaplica essa mesma migração depois de a atualização original gravar `default.py`. Não há bloqueio nem substituição da atualização por uma versão antiga.
5. Não sobrescrever versões locais desconhecidas do addon. Não limpar dados nem instruir desinstalação.

Escopo final planejado do APK: **quatro entradas**, os dois seeds e os dois dados de migração. Os sources Python do bootstrap, inclusive `selection_vast.py`, `smart_ads.py`, `ads_vast.py`, tracking, live, VIP e checkout, continuam idênticos ao APK VAST anterior. Não foi introduzido outro controlador de anúncio, player, endpoint, transporte de rede ou catálogo.

## Validação e publicação

- Cinco testes controlados do contrato de instalação: passam localmente; não são testes de catálogo.
- Dezesseis regressões controladas de seleção VAST: passam localmente.
- `npm run verify`: passa localmente, com os skips já reportados pelas suítes.
- A validação sobre os bytes dos APKs exige que o APK antigo tenha exatamente as duas divergências e o candidato tenha **zero** divergências em todos os arquivos do manifesto.
- Também exige que as migrações preservem todas as funções dos providers VAST anteriores, alterando somente `SaveToFolder`, de forma idempotente, e preservem modificações locais desconhecidas. O teste executa a função real `SaveToFolder` com os bytes da atualização observada e exige os hooks reaplicados antes de retornar; não considera ACK como prova.

### Primeiro candidato — útil para diagnóstico, NÃO publicado

Run [46787359211](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46787359211), APK `fa7e7ef611995e7bb3828226d26a094ea015a2fdffe19d6078798d0960f938bd`:

- Instalação nativa: **2.136 arquivos**, sem divergências do manifesto.
- Brazuca 2.1.4 registrado e habilitado; bootstrap: **9 addons verificados, 0 faltando**.
- Log de prontidão: `pronto após 1 tentativa(s)`; o aviso original é atingido, não simulado.
- Home/filmes: **30 itens reais, todos com referência de imagem**, retornados pelo addon no Android. Isso não equivale a 30 imagens renderizadas ou reprodução aprovada.
- Menu de TV: **11 categorias reais**; Desenhos: 2 entradas de menu. Não representam canais ou episódios já reproduzidos.
- Favoritos: consulta nativa retornou vazia sem erro; inclusão/remoção ainda não verificadas nesse run.
- Filmes/menu inicial, Séries, Novelas e Animes: timeouts durante o diagnóstico; Desenhos/conteúdo também. Widget de séries: erro. **Não aprovados**.
- O arquivo instalado mudou para SHA `fb070528314c82622739a6bde1f0db4301cc1fd3df32158c57b7901a4cddb6d9`, exatamente os bytes da atualização pública **14.11.26**. Essa atualização retirou os hooks VAST. Por isso esse candidato não foi publicado como solução final.

[Evidência nativa do primeiro candidato](evidence/home-seed-recovery/first-candidate-native.json) e [preservação](evidence/home-seed-recovery/first-candidate-preservation.json).

A revisão `413a760` corrige essa persistência sem alterar os sources do controlador VAST. Usa o Gist original, revisão imutável `7f8d6553160dc84da3c93879be48e2d75045cc7c`, aceito somente se o SHA for exatamente o observado no Android. Nenhuma revisão remota arbitrária é executada no build.

O próximo diagnóstico repete as rotas reais após a atualização original terminar e testa inclusão/listagem/remoção por comandos originais do Brazuca, **somente no emulador descartável**, com um item real descoberto. Não modifica Favoritos de um usuário real nem injeta um arquivo de catálogo/favoritos para fabricar sucesso.

Ainda não se declara que todas as categorias, imagens, operações de Favoritos ou reprodução passaram. Os resultados nativos e a identidade de eventual nova release serão acrescentados após a conclusão. A mera instalação/abertura do APK não constitui aprovação do catálogo nem dos ciclos VAST.
