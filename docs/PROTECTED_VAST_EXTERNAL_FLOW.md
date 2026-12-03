# VAST cd79319 congelado — diagnóstico externo

## Referência escolhida pelo usuário

APK `smarted-restored-ads-live-46548440171-1`, código `cd79319d50581237db7629160b719a8317c3a9f8`, SHA-256 `d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c`. NÃO é o candidato b588034. Inspeção inicial nesta tarefa partiu de HEAD documental `b3fa52a66af4f054373a12ab04175cb073343c73`, sem trocar de branch nem aplicar seus patches ao APK.

Cópia integral do APK e cópias byte a byte dos sete módulos de anúncios guardadas antes de qualquer correção no artefato `protected-cd79319-reference-and-external-audit`, [run 46688013618](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46688013618), job `142787293836`. Retenção do artefato: 30 dias; hashes duráveis neste relatório/evidências. O sandbox não consegue seguir o host de assets de download; o runner baixou, verificou SHA, fez cópia e repetiu a comparação. Não se reconstruiu a base de fontes mais recentes.

Nenhum arquivo do aplicativo foi alterado até a reprodução causal abaixo. As únicas mudanças anteriores são ferramentas de leitura, workflow manual de auditoria e testes externos. Nenhum módulo de anúncios foi importado/executado por essa auditoria; zero solicitações VAST/pixels.

## Causa externa reproduzida ANTES da correção

Arquivo exato: `assets/addons/service.smarted.bootstrap/ao_vivo.py`, SHA-256 `a4bed2804d3d3b9e74462e5cb19aa23b6451b02200e87ab4aa5a09ac607d2a9c`.

`iniciar` cria um worker de observação de imagem para o canal capturado. `vigiar` verifica inicialmente se a URL parece live e, durante a espera, verifica apenas se QUALQUER vídeo está tocando e se há imagem. Não confirma que o player ainda corresponde ao canal capturado e não observa se o ciclo de anúncio já assumiu o player. Ao vencer a espera sem quadro, o worker altera a configuração Surface, persiste o marcador e reabre a URL ANTIGA.

Três reproduções controladas da função ORIGINAL, extraída do APK com SHA validado, produziram a sequência indevida:

1. canal A → troca para canal B → o vigia de A reabre A;
2. canal A → abre VOD → o vigia de A interrompe o VOD/reabre A;
3. canal A → começa anúncio → o vigia de A pode interromper o anúncio/reabrir A.

Nessas três reproduções, o resultado original foi `reaberto`, com mudança de Surface, gravação do marcador e uma abertura do canal A. A reprodução foi gravada em `.cache/vast-external-only/cause-before-edit.json` antes de criar o patch externo. **Isso demonstra um defeito causal do worker no código da referência; não identifica retroativamente a causa única das reclamações no aparelho.** Não há registro literal completo da frase “Agora está funcionando canais e VODs, mas aconteceu isso...” no histórico acessível; não se inventaram relatos ou detalhes ausentes.

## Correção estritamente externa

Somente `ao_vivo.py` pode diferir no APK. Alteram-se três funções externas (`vigiar`, `iniciar`, `_tocar_de_novo`) e acrescenta-se o controle local de propriedade do vigia. Nenhum módulo de anúncios nem helper congelado é alterado.

- Cada `iniciar` cria uma identidade de sessão externa. Substituir a sessão invalida permanentemente a anterior e sinaliza seu Event; a thread antiga acorda sem `join` no chamador.
- O token capturado pelo worker/callback nunca é substituído pelo atual. Ações atrasadas não podem adotar outra sessão, mesmo que a URL volte a ser A depois de A→B→A.
- Verifica-se o stream nativo, vídeo ativo e os indicadores originais `sessao`, `_em_vast`, `_ate_ignorar_volta_vast`, `_volta_vast_chave`. Esses atributos são somente LIDOS. Uma conclusão de anúncio entre duas amostragens muda o selo e também invalida o vigia anterior.
- Checagem sob lock EXTERNO antes de efeitos de recuperação e uma checagem final imediatamente no despacho de `PlayMedia`, depois da preparação de proxy original. A preparação de rede não segura o lock de despacho. Não há lock novo dentro do motor, alteração de callbacks, monkeypatch ou outro player.
- Compatibilidade obrigatória: `ads_vast._smarted_restaurar_original` e `ad_return` já chamam `ao_vivo._tocar_de_novo(rota)` SEM token. Essa chamada legada mantém exatamente os comandos/resultados da referência; o cercamento só vale para chamadas do vigia com `_vigia` explícito. Não se usa o token externo para autorizar/bloquear o motor. Os testes comparam esse caminho antes/depois, inclusive durante anúncio.
- Uma abertura por token: a permissão é consumida antes do comando nativo. Repetição do mesmo callback não emite outra abertura. Um `finally` antigo não apaga uma sessão nova. Falha ao iniciar thread revoga apenas a sessão externa.
- Classificação live/VOD, URL completa/parâmetros/headers, seleção de proxy, tempo de observação, política existente de Surface/marcador e rotina de retomada dos anúncios são preservados. Não se introduz política de fallback.

**Limite de atomicidade:** a proteção impede NOVOS despachos de uma sessão já invalidada. Não é possível retirar retroativamente um comando já entregue à fila nativa antes de uma seleção do usuário. Leituras do estado Kodi e decisões C++ não são uma transação global. Não se promete eliminar toda corrida nativa/física sem medi-la.

## Demonstração antes de gerar APK

27 testes aprovados em 0,147s localmente; relatório `tests-before-apk.txt`. Player e relógio são doubles; os ensaios de threads identificados abaixo usam threads Python reais, não Android.

| Exigência | Demonstração |
|---|---|
| A não reabre sobre B | Troca durante vigia e callback guardado antes de A→B→A: zero abertura antiga |
| Canal antigo não reaparece sobre VOD | VOD durante espera: vigia ignorado, zero efeitos/aberturas |
| Não interromper anúncio | `_em_vast` ativo invalida ação; após limpar flag, o mesmo token continua revogado; selo de retorno cobre ciclo entre amostragens |
| Retomada normal após anúncio | Nova sessão externa do canal devolvido continua apta; exatamente uma recuperação existente; helper original de retorno permanece idêntico |
| Trocas consecutivas não deixam vigias antigos | 20 gerações/closures atrasadas, mais 20 workers Python reais: antigos cancelados/encerrados, zero abertura antiga |

Testes adicionais: um callback não abre duas vezes; preparação de proxy invalida token antes do despacho final; callback sem token/aposentado não abre; finally velho não limpa o novo; falha de Thread.start não deixa propriedade externa presa; stop, imagem presente, VOD inicial, marcador já aplicado e recuperação posterior. As três reproduções contra a função original continuam no mesmo teste, mostrando o contraste antes/depois. `npm run verify` também passou (skips históricos explícitos).

Não se executaram callbacks sintéticos no motor congelado. Alterações de estado dos testes pertencem exclusivamente ao player falso, não ao VAST de produção.

## Leitura documental do VAST congelado (sem executar nem reimplementar)

A fonte exata dos sete módulos foi lida da cópia de referência, com hashes conferidos. As cópias de perícia ficam na pasta ignorada/artefato; nenhum corpo VAST é transplantado para arquivos novos do aplicativo. A inspeção automática só faz parse AST. O relatório `frozen-contract.json` registra imports, assinaturas, linhas e chamadas; não importa esses módulos.

### Caminho de acionamento e dependências

1. **Bootstrap:** o `addon.xml` declara `xbmc.service` com `library=service.py`. Kodi precisa extrair/registrar/habilitar o addon, executar seu serviço e manter o interpretador vivo. `service.main` chama `smart_ads.publicar_perfil`, a informação de TV, `smart_ads.iniciar_monitor(log)` e a thread de abertura. Chamadas/argumentos públicos existem na referência; 14 checagens AST passaram. Não foi comprovada falha de chamada do serviço que justifique alterá-lo.
2. **Entradas de reprodução:** `plugin.video.smarted/default.py` é de navegação; delega itens/rotas. O Brazuca possui rotas que abrem playlist/Player nativo e rotas que usam `xbmcplugin.setResolvedUrl`. O inventário estático registra ambas; elas não devem chamar VAST diretamente. A conexão normal com anúncios é o `xbmc.Player` observador registrado pelo serviço. Não acrescentei chamada direta de anúncio às rotas nem segunda inscrição do monitor. Selecionar/resolver um item ainda não prova AVStarted ou quadro real.
3. **Monitor protegido:** `iniciar_monitor` só cria o singleton no Android. Depende de `xbmc`, `xbmcvfs`, do perfil e de `ads_regra`; `variante` é opcional na importação. VIP e ramos de integração devem continuar disponíveis conforme o pacote. `onPlayBackStarted` atualiza sessão, `onAVStarted`/`onPlay` encaminham à decisão original. Enquanto `_em_vast` está ativo, os callbacks originais não iniciam outro ciclo. A janela de retorno existente é de 18s vinculada à chave; não foi alterada.
4. **Decisão:** `mostrar_preroll` aplica VIP, chave/sessão e a reserva de `ads_regra`; `_disparar` usa o worker original no Android. A corrente normal é `abrir_anuncio` → `tocar_anuncio` → `tocar_anuncio_de_video` → `ads_vast.exibir_e_devolver`. O serviço não precisa chamar `exibir` diretamente. `motor_anuncio` seleciona VAST; o ramo de abertura na Home não despacha vídeo. AdMob não é reativado.
5. **VOD protegido:** captura stream/rota/posição/pausa e resolve via `exibir`. A fonte consulta a tag, interpreta o XML, acompanha Wrapper/VMAP, seleciona criativo e envia ao player/observador originais. VOD usa `reproduzir`; a restauração original reabre/confirma seek e estado de pausa. Não se acrescentou pausa antecipada, player, watchdog, resumption ou fallback externo para alterar esse comportamento.
6. **Live protegido:** o dispatcher lê o snapshot/classificação e passa módulo, estado, tag, altura, limite e dependências opcionais ao `vast_live.exibir_e_devolver_live`. O wrapper requer worker, usa `_SESSION_LOCK` e o libera em finally. Chama `vast.exibir` com o reprodutor live original. A conclusão depende do fim nativo observado; EOF/tempo isolado não vira complete.
7. **Retomada existente:** `live_return.capture/reopen` já pertence ao binário escolhido e também fica congelado. Depende de `xbmc`, `xbmcgui`, playlist/ListItem, `vast_live._matches` e acesso de leitura ao monitor singleton. O wrapper chama o helper após conclusão/fim nativo confirmado. Há stop/liberação, uma playlist nova com o item/rota original e uma chamada `player.play`; exige `_em_vast` original ativo durante a operação. Não foi substituído por `ao_vivo`: o vigia de imagem só observa depois, e perde permissão quando não é dono do player.
8. **Rede/tracking protegidos:** `ads_vast` usa urllib/SSL/socket, XML ElementTree, threads e relógio; precisa de conectividade/TLS válidos para tag/criativo/pixels. Endpoint, parâmetros Clickadilla, Wrapper/InLine, macros, impressão/start/quartis/complete/error e sender são os originais. Nenhum endpoint alternativo, pixel de produção, proxy/DNS/TLS bypass ou teste de inventário é criado para a auditoria.
9. **Reinício:** o serviço precisa voltar a ser executado e criar seu monitor. `ads_regra` usa o profile/arquivo de estado e seus mecanismos originais de sessão/tentativa; a UI/Activity voltar à frente não equivale a reiniciar processo/interpreter. A sessão externa do vigia é apenas em memória e não escreve nos arquivos de anúncios. Ela nasce novamente ao iniciar o processo.

### Constantes lidas do código (não de comentários legados)

- `ads_regra.INTERVALO = 0`: não há política de dois minutos reintroduzida, apesar de comentários antigos mencionarem isso.
- `ads_vast.TEMPO_MAXIMO_ANUNCIO = 45`, `ESPERA_INICIO = 10`, `TIMEOUT_HTTP = 8`, `PROFUNDIDADE_WRAPPER = 2`.
- Tag original: `https://vast.yomeno.xyz/vast?spot_id=1508180`.

Nada disso foi alterado, recalibrado ou reproduzido no vigia.

### Achados internos — documentados, NÃO corrigidos

- `_disparar` põe `_em_vast=True` antes de `Thread.start` sem guard local para falha de criação. O caminho de exceção pode deixar a flag presa. Pertence a `smart_ads.py`: intocado.
- No finally de `_ciclo_vast`, normalização/chave e gravação da janela antecedem a limpeza da flag. Uma exceção nessa região pode impedir a linha posterior de limpeza. Intocado; não foi atribuída essa exceção ao aparelho.
- O VOD usa `time.sleep` por padrão e observador criado no worker; a entrega de callbacks depende do runtime Kodi/owner thread. A leitura não prova perda de callback no dispositivo. Não se trocou sleep nem callback.
- O snapshot/request VOD não introduz a retenção antecipada que foi tentada no candidato posterior. Essa lógica está dentro de `ads_vast.py` e fica exatamente como na referência.
- `ads_vast` depende de classificação externa live/VOD; `.m3u8` pode representar VOD e existem as guardas originais por duração/metadados. `eh_ao_vivo` não é modificado nesta correção para não mudar a seleção do motor indiretamente.
- O helper de retorno confirma o canal por callbacks/rota/progresso e contém seus próprios limites. A auditoria estática confirma o encadeamento e a identidade de arquivo, não prova que todo provedor recria corretamente sua sessão nativa. Nenhuma mudança no helper.

Esses achados não são “corrigidos por fora” alterando globals, substituindo métodos ou introduzindo outro fluxo de anúncios.

## Causas por reclamação e limites

| Problema | Causa estabelecida nesta tarefa | Ação |
|---|---|---|
| Canal antigo reaparece sobre B/VOD/anúncio | Vigia externo sem propriedade/sessão, reproduzido contra fonte exata | Corrigir somente vigia |
| Pedido/conclusão VAST ausente, callback interno, locks internos | Sem causa física estabelecida; riscos internos acima apenas lidos | Não alterar VAST |
| Falha geral após reinício | Registro/importação/ciclo de vida são pré-condições; não foi provada falha externa específica nesta base | Não alterar serviço por suposição |
| Duplicação por callbacks antigos do vigia | A tarefa original não tinha identidade irrevogável/one-shot; contraste testado | Revogar tokens e cercar despacho externo |
| Retorno normal live | Chamadas e helper original conferidos; evidência nativa histórica de 3 ciclos existe, mas não é teste novo | Preservar helper; validação atual tem limites explícitos |

## Estado da entrega

27 testes externos, 14 contratos estáticos e `npm run verify` aprovados antes da geração. Build 46691361022 concluído: APK SHA-256 `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`; somente `ao_vivo.py` mudou, 8053 entradas e os sete módulos protegidos preservados após assinatura; mesmo certificado. Android instalou e abriu a Activity Splash. Ciclos nativos VOD/Live/anúncios, reinícios reais, aparelho físico e contabilização do provedor NÃO foram homologados. [Entrega, diff e hashes completos](evidence/protected-vast-external/RESULTADO.md).
