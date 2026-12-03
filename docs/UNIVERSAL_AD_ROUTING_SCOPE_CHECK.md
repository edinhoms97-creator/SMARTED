# SMARTEDTV 1.0.161 — auditoria de separação AdMob Mobile / VAST TV

## Resultado: intervenção interrompida no limite protegido

**Não foi implementada a nova separação Mobile/TV. Nenhum arquivo do aplicativo foi alterado, nenhuma configuração/licença foi modificada e nenhum APK novo foi gerado.**

O motivo é um conflito comprovado entre o comportamento solicitado e o congelamento absoluto de módulos/chamadas de anúncios: o roteador protegido atual devolve VAST incondicionalmente. Criar apenas um detector externo ou inicializar AdMob por fora não faria o monitor original deixar de solicitar VAST no mobile.

## Base exata utilizada

- APK recuperado: `SMARTEDTV-universal.apk`, release `smarted-external-vigia-46691361022-1`.
- Build de origem: `46691361022`.
- Commit associado: `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- Pacote: `smartedtv.full`; versão `1.0.161`; versionCode `2103147`.
- Arquiteturas confirmadas no manifesto: `arm64-v8a` e `armeabi-v7a`.
- Tamanho: **263247355 bytes**.
- SHA-256 antes e depois da auditoria: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.

Não foi usado o `SMARTEDTV-TRACKING-F.apk` nem o HEAD como substituto desta base. Os rascunhos de otimização da tarefa anterior não foram aplicados nem empacotados.

## Execução concreta, somente leitura

[Auditoria 46712357931](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46712357931), ferramentas do commit `34f67bc`.

O runner baixou o binário exato, validou o SHA-256 esperado, fez e verificou backup integral, inventariou todas as entradas ZIP, leu AST sem importar/executar módulos do app, inspecionou marcadores DEX, extraiu o manifesto e executou `apksigner verify`. Recalculou o SHA integral ao final e confirmou que nada mudou. Não foi iniciado serviço/player do aplicativo nem enviada solicitação de anúncios ou validação de licença.

[Artefato de evidências e backup](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46712357931/artifacts/15521477195), retenção configurada de 14 dias, contém `audit.json`, inventário integral, manifesto, assinatura e cópia original. **Run verde significa auditoria executada, não aprovação da integração universal.** Os timestamps do runner são mantidos como capturados e não determinam a data local da sessão.

## Bloqueio comprovado

Arquivo `assets/addons/service.smarted.bootstrap/smart_ads.py`, linha 511:

```python
def motor_anuncio(agora=None):
    """VAST-only validation stage; no AdMob calls on any device class."""
    return (MOTOR_VAST, 'validacao-clickadilla-1508180-admob-desativado')
```

- `usar_vast()` usa o retorno dessa função.
- `tocar_anuncio()` consulta o mesmo roteador e segue para `tocar_anuncio_de_video()` quando recebe VAST.
- `MonitorPreRoll._disparar()` também decide pelo caminho VAST usando `usar_vast()`.
- `ads_admob.py` tem `ENABLED = False`. Isso é uma configuração isolada: inverter essa flag, além de proibido, não resolveria o retorno fixo do roteador.

Logo, alterar só um componente Android externo não suprime o caminho VAST original no mobile. Alterar apenas o classificador também não o faz: `motor_anuncio()` não consulta essa classificação. Não se modificou nem tentou contornar isso por monkeypatch, globals, import alternativo, falsa condição VIP ou interceptação de callbacks.

## O que já existe — sem ativar ou alterar

### Detecção

`variante.classificar_dispositivo()` já está no APK. A leitura registra sinais de Leanback/television e Fire TV, arquivos de permissões/features Android, propriedades de hardware, telefonia, HDMI e touchscreen; não depende apenas da resolução. A presença desse classificador não significa que todos os modelos foram corretamente classificados ou que o roteador fixo o utiliza.

### AdMob

Os DEX já contêm marcadores de `MobileAds`, `AdRequest`, `InterstitialAd`, `PreRollActivity` e `AppOpenActivity`. Isso indica infraestrutura a examinar/reaproveitar antes de propor injeção de SDK ou reconstrução. **Não prova** inicialização, formato correto dos blocos, carregamento, consentimento, exibição ou recebimento de eventos. Não se declarou que o SDK esteja ausente nem que esteja funcional apenas por conter classes.

### Código de acesso

A análise estática confirma:

- `mostrar_preroll()` consulta `vip_ativo()` antes da oportunidade de anúncio.
- `mostrar_abertura()` também consulta essa guarda.
- `vip_ativo()` delega a `vip.ativa()`.
- `vip.ativa()` exige estado `ativo`, verifica `expira_em`/`expira` e só retorna licença vigente; a rotina original sincroniza o estado expirado quando necessário.

`vip.py` tem SHA-256 `f219873a6557c75775a98c6a048242fc486427b61c6c09a6ca3322ae0af21d99`, preservado. Não há evidência de defeito que justifique alterá-lo. Ativação válida, persistência após reinício, comportamento Java e cessação real dos anúncios **não foram executados/validados** nesta auditoria. Não foi inventado código, resposta de servidor ou estado ativado.

## Resultados individuais exigidos

| Grupo | Verificação | Resultado efetivo |
|---|---|---|
| Mobile | Celular reconhecido em aparelho | Não executado; classificador apenas lido |
| Mobile | Tablet reconhecido em aparelho | Não executado; classificador apenas lido |
| Mobile | AdMob carregado e exibido | Não executado; só marcadores DEX encontrados |
| Mobile | Ausência de VAST | Não aprovada; roteador estático atual é VAST incondicional |
| Mobile | VOD / Live e retorno após anúncio | Não executado nesta tarefa |
| Mobile | Anúncios cessam após código válido | Não executado; guarda Python existe |
| TV/Box | Reconhecimento de TV e Box físicos | Não executado |
| TV/Box | VAST original reproduzido e retorno ao conteúdo | Não reexecutado; base considerada funcional pelo usuário, bytes intocados |
| TV/Box | Ausência de chamadas AdMob | Não certificada em runtime; análise estática mostra seleção VAST |
| TV/Box | VOD / Live | Não executado nesta tarefa |
| TV/Box | Cessação após código válido | Não executado |
| Código | Estado antes de ativar | Leitura da guarda, não teste de estado real |
| Código | Ativação válida | Não executado |
| Código | Publicidade interrompida após ativação | Não executado |
| Código | Navegação entre VOD e Live ativados | Não executado |
| Código | Reinício e persistência | Não executado |

Testes das ferramentas: **6/6 testes estáticos locais aprovados**. No CI: cinco aprovados e um ignorado por exigir cache local; a análise direta do APK exato foi executada em etapa separada. Esses testes verificam o detector de conflito/guardas e rejeição de binário errado, não simulam aprovação de dispositivos/anúncios/códigos.

## Arquivos protegidos — antes/depois

O conjunto conservador cobre todo o bootstrap e outros módulos de anúncios encontrados: **22 arquivos**. O SHA integral idêntico comprova também que as demais entradas não foram alteradas. Valores completos em [audit.json](evidence/universal-ad-routing/audit.json).

| Arquivo | SHA-256 antes = depois |
|---|---|
| `assets/addons/service.smarted.bootstrap/payload/cloudrequest-py3.zip` | `c718d0fce0c1e2e1c15b1cb194f8793dfdbd023dca76f7d3bad7a04964acbba5` |
| `assets/addons/service.smarted.bootstrap/repository.py` | `cee2d693b01da2d24ad9565850dc30d35cb4b8d0bf1ed99a1de0cf0d80523849` |
| `assets/addons/service.smarted.bootstrap/retomar.py` | `523c1218d5639a703f3a492c429c58b612525b526a829b3c091618e036d3be30` |
| `assets/addons/service.smarted.bootstrap/ad_return.py` | `e5e92999e9e200476e55ac9d4a6000fb9ad8afb2afd90a1650d79d52731ed112` |
| `assets/addons/service.smarted.bootstrap/addon.xml` | `de02c87d2dec9d5f47149fa021800666eecc144824771f7b547851ac11e1e681` |
| `assets/addons/service.smarted.bootstrap/ads_regra.py` | `9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563` |
| `assets/addons/service.smarted.bootstrap/ads_vast.py` | `5dedb2b91543801991254ced38ca40093943961d7ef31e7be350aaceb44dbc2a` |
| `assets/addons/service.smarted.bootstrap/ao_vivo.py` | `843feb2be24ec805da29f370346f5a7d46f37e22bdb638904f26fb03a2518c28` |
| `assets/addons/service.smarted.bootstrap/check.py` | `99357d4c09d85e587782963b06a6dc6cbd0791f4147555cf036272c5a814eaaa` |
| `assets/addons/service.smarted.bootstrap/favourites.py` | `4880877fdd7ca447a9e33fde1bb31b9026b469fb7692defff2649d1d188bd8e7` |
| `assets/addons/service.smarted.bootstrap/menu_smarted.py` | `8349c135dab8491e91a1445cb286063dcc28fca9bdccaa30c6b285d7b2bab787` |
| `assets/addons/service.smarted.bootstrap/performance.py` | `e79286e08a32086253822220f5064ec857de785622ceb8f3a75326680940ebd6` |
| `assets/addons/service.smarted.bootstrap/repair.py` | `2a387829819342c94dfae1bdd99a3f7b5ae6428fead403679508d9e92734fb78` |
| `assets/addons/service.smarted.bootstrap/service.py` | `d8784cc145e532ec6947c670a18e8edba0ad0da856180060f73c95cef4065233` |
| `assets/addons/service.smarted.bootstrap/skin_setup.py` | `686e00d32b41fccb9b49bd3991b8760ef18306b4de14a4f01c1fd14db0ce2412` |
| `assets/addons/service.smarted.bootstrap/smart_ads.py` | `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36` |
| `assets/addons/service.smarted.bootstrap/smarted_release.py` | `ef611b2e3bcc989cdbd8aceeb96b7532b34afc599c70701e115dbfecd629221a` |
| `assets/addons/service.smarted.bootstrap/variante.py` | `5e544594ce6a33e80208546013ab31080991636b682d2740714985216ee84fe5` |
| `assets/addons/service.smarted.bootstrap/vip.py` | `f219873a6557c75775a98c6a048242fc486427b61c6c09a6ca3322ae0af21d99` |
| `assets/addons/service.smarted.bootstrap/ads_admob.py` | `6a5281b10d12487f81f18045836506e6fe1851565d4cedf1baed5019f989a05a` |
| `assets/addons/service.smarted.bootstrap/vast_live.py` | `22aed0a4147f53732c8c98c4f116d77c35b55644c5fff4e1fa695092c4f6c9f2` |
| `assets/addons/service.smarted.bootstrap/live_return.py` | `a6f2e38ee0c08d0bd7c16f56f6a342e18c7a96966575b8082318fd3920cc62ec` |

## Alternativa e autorização necessária

A solução menos invasiva a investigar seria **reutilizar o classificador e a ponte AdMob existentes**, isolando eventual política adicional num módulo externo, e permitir uma ligação mínima no roteador: TV mantém o retorno VAST original; mobile seleciona a ponte AdMob original sem fallback para VAST. A mesma elegibilidade VIP existente precisaria ser mantida, sem reset ou nova validação de licença.

**Essa ligação muda `smart_ads.motor_anuncio()` e, portanto, muda o hash de `smart_ads.py`, que está expressamente protegido. Não foi realizada.** Não é honesto prometer separação exclusiva Mobile/TV com todos os módulos e chamadas do roteador byte a byte iguais. É necessária autorização pontual para essa fronteira de despacho, mantendo `ads_vast.py`, helpers, tracking, callbacks e fluxo TV congelados. Não há alternativa 100% externa comprovada que cumpra simultaneamente as restrições atuais.

Essa autorização não equivale a permitir refatoração de `smart_ads.py`, ativação cega de configuração, troca de SDK/player, mudanças de VIP/checkout ou nova implementação VAST. A necessidade real de qualquer configuração AdMob extra dependeria de inspeção específica antes de intervenção.

## Entrega desta etapa

- Aplicativo: **zero arquivos modificados; diff vazio** ([application.diff](evidence/universal-ad-routing/application.diff)).
- Repositório: ferramentas de auditoria/testes, workflow somente leitura e este relatório/evidências. Nenhum desses arquivos é incorporado ao APK.
- [Diff das ferramentas](evidence/universal-ad-routing/tooling.diff).
- Origem do APK: `d2e11f12d2d15c5b1e8748146c0973813de345a7`; implementação Mobile/TV não possui commit final porque foi interrompida no gate protegido. O commit de ferramentas executado é `34f67bc`.
- **Não existe novo APK universal Mobile/TV nem novo SHA-256 final a entregar.** O SHA citado é o da base original intocada, não de uma integração implementada.
- Nenhuma release publicada, nenhum arquivo oficial externo sobrescrito e nenhum merge realizado.
