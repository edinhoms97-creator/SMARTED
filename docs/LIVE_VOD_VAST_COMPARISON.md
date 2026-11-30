# Comparação: VAST de TV ao vivo versus VOD

## Resultado do retorno do usuário

O usuário informou que o APK 46471447379 **não resolveu** a interrupção prematura de VAST na TV ao vivo. Os testes controlados anteriores não demonstravam a causa no aparelho. A hipótese do vigia não deve ser apresentada como diagnóstico confirmado nem a versão como correção concluída.

Pedido atual: usar o mesmo funcionamento VAST de filmes/séries, sem novas alterações nos canais e preservando o VOD que já funciona.

## Inspeção realizada

Foi examinada novamente a base 46466727859, SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`, que contém o VOD aprovado pelo usuário. A tentativa 46471447379 alterava apenas `ao_vivo.vigiar`; seus módulos `smart_ads.py` e `ads_vast.py` são idênticos aos dessa base.

[Inspeção somente leitura concluída](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46474810357). Nenhuma reprodução, chamada de anúncio ou tracking de produção foi executada nessa inspeção.

### Caminho efetivamente compartilhado

Para VAST selecionado, tanto TV ao vivo quanto filmes/séries passam por:

`MonitorPreRoll._disparar` → `_ciclo_vast` → `abrir_anuncio` → `tocar_anuncio` → `tocar_anuncio_de_video` → `ads_vast.exibir_e_devolver` → `exibir` → `reproduzir`.

- Não existe um segundo reprodutor VAST exclusivo dos canais para substituir pelo de VOD.
- `tocar_anuncio_de_video`, `exibir` e `reproduzir` não têm uma ramificação por `ao_vivo`.
- Tag, seleção Wrapper/InLine, MediaFile, tracking e observador de callbacks são compartilhados.
- `exibir_e_devolver` registra o estado antes e restaura o conteúdo depois do retorno de `exibir`. Não escolhe um outro motor de anúncio para canal.
- A restauração distingue canal (sem seek) de filme/série (retoma posição). Remover essa distinção não equivale a igualar o VAST; pode tentar seek inválido no fluxo ao vivo e não impede a saída antecipada de `reproduzir`.
- O monitor tem verificações específicas de canal no vigia de imagem e no tratamento de término do conteúdo. Não foi demonstrado que sejam a causa do problema relatado no aparelho.

## O que ainda não está demonstrado

O reprodutor comum pode devolver `concluido`, `pulado`, `erro-player`, `interrompido`, `tela-preta-sem-quadro`, `travamento` ou `timeout-anuncio`. A seleção de uma dessas saídas no caso real não foi observada. Callbacks de uma troca anterior de stream são uma possibilidade a investigar, não um diagnóstico confirmado. Não foi demonstrado se quem inicia o retorno é o ciclo de anúncio ou outro componente.

Copiar a mesma função, retirar recuperação por erro ou ignorar callbacks às cegas não constitui uma correção comprovada. Os testes anteriores também não autorizam afirmar que um novo APK resolveria o problema.

## Estado das alterações

**Nenhum novo APK foi gerado e nenhum comportamento de VOD, canal, VAST, tracking ou frequência foi alterado neste acompanhamento.** Apenas ferramentas de inspeção e documentação/evidência foram adicionadas/ajustadas. A alteração anterior do vigia não foi reaplicada em outra base, nem foi produzido pacote de rollback apresentado como solução.

Evidência com hashes dos módulos e funções selecionadas, com literais de rede sensíveis redigidos: `docs/evidence/live-vast-completion/shared-vod-live-paths.json`. O SHA dos módulos se refere aos bytes originais do APK; os hashes AST referem-se à representação redigida, não aos bytes originais.
