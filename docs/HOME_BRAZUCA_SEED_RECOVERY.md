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

Commit de implementação: `6a7fb9c`.

1. Recuperar apenas os dois seeds originais cujo conteúdo é exigido pelo manifesto nativo já existente.
2. Não alterar o manifesto de perfil, o manifesto Android, nenhum DEX, biblioteca, layout, ordem de categorias ou módulo de anúncio.
3. Manter a migração **já existente** `selection_vast.install_provider()` e seus dois payloads hash-pinned.
4. Depois da instalação do perfil, essa mesma migração aplica os hooks ao provider instalado. O resultado deve ser byte a byte igual ao runtime VAST que já estava no APK anterior, inclusive a variante própria do pacote de reparo.
5. Não sobrescrever versões locais desconhecidas do addon. Não limpar dados nem instruir desinstalação.

A migração continua sendo chamada pelo monitor original no boot e pelo reparo quando instala o pacote. Não foi introduzido outro controlador de anúncio, player, endpoint, transporte de rede ou catálogo.

## Validação e publicação

- Cinco testes controlados do contrato de instalação: passam localmente; não são testes de catálogo.
- Dezesseis regressões controladas de seleção VAST: passam localmente.
- `npm run verify`: passa localmente, com os skips já reportados pelas suítes.
- A validação sobre os bytes dos APKs exige que o APK antigo tenha exatamente as duas divergências e o candidato tenha **zero** divergências em todos os arquivos do manifesto.
- Também exige que as duas migrações produzam os mesmos providers VAST do APK anterior, de forma idempotente, preservando modificações locais desconhecidas.
- Build/assinatura/Android e consultas reais do candidato: run [46787359211](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46787359211), **em validação no momento deste registro**.

Ainda não se declara que todas as categorias, imagens, operações de Favoritos ou reprodução passaram. Os resultados nativos e a identidade de eventual nova release serão acrescentados após a conclusão. A mera instalação/abertura do APK não constitui aprovação do catálogo nem dos ciclos VAST.
