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
- Log de prontidão: `pronto após 1 tentativa(s)`. O bootstrap chegou ao caminho original de prontidão; isso não comprova captura visual do aviso transitório.
- Home/filmes: **30 itens reais, todos com referência de imagem**, retornados pelo addon no Android. Isso não equivale a 30 imagens renderizadas ou reprodução aprovada.
- Menu de TV: **11 categorias reais**; Desenhos: 2 entradas de menu. Não representam canais ou episódios já reproduzidos.
- Favoritos: consulta nativa retornou vazia sem erro; inclusão/remoção ainda não verificadas nesse run.
- Filmes/menu inicial, Séries, Novelas e Animes: timeouts durante o diagnóstico; Desenhos/conteúdo também. Widget de séries: erro. **Não aprovados**.
- O arquivo instalado mudou para SHA `fb070528314c82622739a6bde1f0db4301cc1fd3df32158c57b7901a4cddb6d9`, exatamente os bytes da atualização pública **14.11.26**. Essa atualização retirou os hooks VAST. Por isso esse candidato não foi publicado como solução final.

[Evidência nativa do primeiro candidato](evidence/home-seed-recovery/first-candidate-native.json) e [preservação](evidence/home-seed-recovery/first-candidate-preservation.json).

A revisão `413a760` corrige essa persistência sem alterar os sources do controlador VAST. Usa o Gist original, revisão imutável `7f8d6553160dc84da3c93879be48e2d75045cc7c`, aceito somente se o SHA for exatamente o observado no Android. Nenhuma revisão remota arbitrária é executada no build.

### Segundo candidato — atualização e hooks confirmados, NÃO publicado

Run [46789951795](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46789951795), APK assinado `39b67dacdde8bab440ffae7e26d9a0a2007d25ae5140a5d0e012b4a129e9ae1a`:

- Build, assinatura, regressões sobre APK real e instalação nativa concluídos. Auditoria: exatamente **4 entradas alteradas**, 8.053 preservadas, nenhuma adicionada/removida e zero divergências do manifesto do perfil.
- Perfil com 2.136 arquivos instalado; bootstrap pronto, sem dependências faltando.
- Provider atualizado para **14.11.26**, hash migrado `fdbb02366769282daf862b52b95810107223bec4f9d9ac7192a84e1e2c91c124`; **9 handoffs VAST** e reaplicação no `SaveToFolder` presentes no arquivo nativo após as consultas reais.
- Home: **30 filmes e 30 séries**, todos com referências de imagem. Desenhos: **953 itens**. TV: **11 categorias e 683 entradas** na lista de canais; não equivale a playback.
- Todos os menus de categorias responderam na segunda passagem, depois do preparo inicial; as tentativas iniciais com timeout continuam registradas, não convertidas retroativamente em sucesso.
- Conteúdos completos de Filmes, Novelas e Animes: o cliente de diagnóstico falhou ao decodificar UTF-8 cortado entre leituras TCP (`0xc3` no byte 65.535). É falha da ferramenta de diagnóstico, não prova de defeito no catálogo. Séries/conteúdo: timeout de 120 s. Favoritos add/remove não executados porque não foi obtida amostra válida de Filmes; **não aprovados**.

[Evidência nativa do segundo candidato](evidence/home-seed-recovery/second-candidate-native.json) e [auditoria das quatro entradas](evidence/home-seed-recovery/second-candidate-preservation.json).

A revisão `5b6d7be` corrige somente o leitor de laboratório com decodificação UTF-8 incremental; cinco testes TCP passam, incluindo notificação anterior à resposta, erro de schema, EOF, acento partido entre pacotes e resposta de mais de 150 KB. Não muda um byte do APK. Run [46792348249](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46792348249) repetiu as consultas **sobre o mesmo APK assinado e SHA conferido**, sem reconstruir/reassinar; terminou com falha de execução. O ping inicial e a consulta do addon responderam, mas todas as consultas de diretório expiraram e, ao final, nem os comandos ADB para ler arquivos/logcat responderam. A causa da indisponibilidade nativa não foi determinada. Esse run **não aprova o catálogo nem demonstra regressão dos hooks**.

O diagnóstico antigo registrou incorretamente o SHA do texto literal `timeout` como se fosse o provider e contou zero hooks nesse texto. Esse campo é **inválido**, não evidência de perda do VAST. O leitor foi protegido para registrar estado **desconhecido/indisponível** e nenhum hash/contagem quando a leitura ADB falhar; dois testes controlados verificam isso. A prova positiva de nove hooks no segundo candidato continua vinculada exclusivamente ao run `46789951795`, sem extrapolar para este ensaio bloqueado.

[Evidência bruta do recheck com interpretação explícita do erro de telemetria](evidence/home-seed-recovery/exact-candidate-recheck-blocked.json). Permanecem pendentes uma execução nativa responsiva para listas grandes/Favoritos e a captura visual dos avisos transitórios de startup. Nenhum APK novo foi publicado.

O diagnóstico testa inclusão/listagem/remoção por comandos originais do Brazuca **somente no emulador descartável**, com um item real descoberto. Não modifica Favoritos de um usuário real nem injeta um arquivo de catálogo/favoritos para fabricar sucesso.

## Entrega autorizada publicada

Após autorização explícita do usuário, a publicação [46902574071](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46902574071) concluiu a entrega do artefato assinado exato, sem reconstruir/reassinar, na nova pré-release [smarted-home-brazuca-46789951795-1](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-home-brazuca-46789951795-1). O asset publicado tem SHA `39b67dacdde8bab440ffae7e26d9a0a2007d25ae5140a5d0e012b4a129e9ae1a`, conferido na API do GitHub. Versão interna 1.0.161/code 2103147 e certificado preservados. Nenhuma release anterior substituída.

[Entrega completa, download, arquivos alterados, testes e pendências](SMARTEDTV_HOME_BRAZUCA_DELIVERY.md). [Identidade da publicação](evidence/home-seed-recovery/published-release.json).

Não se declara que todas as categorias, imagens, operações de Favoritos ou reprodução passaram. A mera instalação/abertura do APK não constitui aprovação do catálogo nem dos ciclos VAST. A autorização permite entregar para teste no dispositivo real com esses limites documentados.
