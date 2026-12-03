# VAST ao vivo — rastreador nativo iniciado; correção ainda não comprovada

**Nenhum APK foi modificado, recompilado, reassinado ou publicado nesta investigação. Nenhuma correção de produção foi aplicada.**

## Auditoria posterior exclusiva de `complete`

A [auditoria do callback](NATIVE_COMPLETE_CALLBACK_AUDIT_46492390103.md), baseada no commit `48404f1` e nos mesmos registros da execução 46492390103, encontrou **EOF nativo em quatro ciclos** e um timeout. O observador original não reconheceu término em nenhum ciclo, deixando inacessível a condição de envio de `complete`. A associação XML/URL do criativo foi verificada no parser do APK original, sem playback nem pixels. O código de despacho por thread do Kodi explica a divergência entre o observador principal e o worker; falta validar funcionalmente uma correção. Não houve nova reprodução nem alteração de aplicação nessa auditoria. A reprodução integral de todos os quadros e uma causa exclusiva de live não foram comprovadas.

## Escopo preservado

Base aprovada para VOD: APK da execução 46466727859, SHA-256:

`93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`

O laboratório rejeita outro hash. Usa o Android descartável, um addon adicional, os módulos originais extraídos dessa base e um criativo local de **24,000 s**, H.264/AAC. Não usa anúncios/pixels de produção como teste. Não altera VOD, VAST, tracking, frequência, watchdogs, resolução de canais, proxy/DNS do aplicativo, VIP, AdMob, player, UI, skin ou Manifest. As regras de isolamento de rede são apenas do emulador de teste.

A tentativa rejeitada de alterar só o vigia (APK 46471447379) não foi reaplicada.

## 1. Bloqueio de registro/execução superado com evidência nativa

Execução [46484192470](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46484192470), commit `b82c40e`:

- Kodi **21.3**, revisão **20251031-a3a448d-dirty**, JSON-RPC **13.5.0**, consultados no processo em execução.
- `JSONRPC.Introspect` confirmou a assinatura real de `Addons.ExecuteAddon`: `addonid` string obrigatório; `params` opcional, objeto de strings, lista de strings ou string, padrão `""`; `wait` boolean opcional, padrão `false`.
- Portanto, omitir `params` nas tentativas anteriores não prova um erro de assinatura. O `-32602` também era compatível com falha de localização do addon.
- O novo addon temporário foi encontrado em `/data/user/0/smartedtv.full/cache/apk/assets/addons/script.smartedtv.vastlab/`. `GetAddonDetails` confirmou `enabled: true`.
- `ExecuteAddon` com `{"addonid":"script.smartedtv.vastlab","params":[],"wait":false}` respondeu `OK`.
- **Prova de execução além do ACK:** o Python do próprio Kodi escreveu:

```json
{"at":0.0,"cycle":"setup","event":"lab-start","thread":"MainThread","fixture":true,"production_requests":false}
```

A instalação foi deslocada para os assets extraídos, os arquivos novos receberam leitura/ownership/contexto compatíveis e o registro foi verificado antes da execução. Essas mudanças foram conjuntas; **não foi isolado qual detalhe impedia o registro antigo**. A leitura como UID do aplicativo já funcionava antes do ajuste de ownership nessa tentativa. Não se atribui a causa anterior a permissões sem prova. O antigo `special://home` estava correto; o erro anterior de keymap `Line 0` continua histórico, não é uma causa estabelecida.

O script então ficou retido após a chamada síncrona de laboratório `StopScript`. Na execução seguinte foi usado o caminho exato da extensão `service.py` e envio assíncrono, com eventos antes/depois. Não foi modificado o serviço original.

Evidência: `evidence/live-vast-forensics/fifth-attempt.json`.

## 2. Servidor local corrigido — não é correção do APK

Execução [46487054891](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46487054891), commit `3d792a4`: o rastreador avançou até os ciclos, mas o servidor local devolvia **404** aos pedidos MP4 em formato HTTP absoluto:

```text
HEAD http://10.0.2.2:18765/ad.mp4?cycle=live-2 HTTP/1.1 → 404
GET  http://10.0.2.2:18765/ad.mp4?cycle=live-2 HTTP/1.1 → 404
```

Um `start` chegou a ser emitido enquanto o snapshot ainda apontava para `lab-live`. Isso **não** foi contado como reprodução do anúncio.

O commit `54e61af` ajustou exclusivamente o servidor de mídia da infraestrutura: aceita o formato absoluto da autoridade local e pedidos de byte range para GET/HEAD. Não encaminha tráfego, não troca endpoint e não altera configuração de proxy. Testes locais cobrem o pedido exato que devolvia 404, HEAD, ranges e recusa de autoridade externa. São testes de transporte, não reprodução Kodi.

Evidência: `sixth-attempt.json`, `sixth-native-events.jsonl`, `sixth-fixture-mp4-http.jsonl` e `sixth-native-acceptance.json`, no diretório de evidências deste relatório.

## 3. Anúncio realmente tocou em três ciclos live; complete não foi confirmado

Execução [46489760301](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46489760301), commit `54e61af`:

- MP4 passou a responder **200** para HEAD e **206** para GET com range.
- O Kodi reportou arquivo `lab-ad`, duração **24 s** e posições de vídeo **6 s, 12 s e 18 s** nos três ciclos de TV ao vivo.
- Foram registrados `firstQuartile`, `midpoint` e `thirdQuartile` em todos os três. Os pixels são exclusivamente locais.
- **Nenhum `complete` foi registrado. Não há aprovação de três ciclos completos.**

| Ciclo | Resultado real observado |
|---|---|
| VOD antes | `travamento` após 6,3 s no loop. No retorno: `last_position=11.797` herdado da transição, mas o anúncio estava em `5.296/24 s`. Restauração não confirmada naquele retorno. Nenhuma alteração de VOD foi feita. |
| Live 1 | Anúncio observado até ≥18 s, três quartis; recibo `interrompido`, flags `ended/stopped/failed=false`. Retorno confirmado ao live. |
| Live 2 | Anúncio observado até ≥18 s; última posição do loop `22.999 s`, três quartis; recibo `interrompido`, flags falsas. Retorno confirmado ao live. |
| Live 3 | Anúncio observado até ≥18 s, três quartis; recibo `interrompido`, flags falsas. Retorno confirmado ao live. |
| VOD depois | Anúncio iniciou, mas a janela de coleta do host terminou antes do resultado final. Comparação incompleta. |

### Quem efetivamente chamou a volta no laboratório

Nos três ciclos live, a pilha registrada foi:

```text
MonitorPreRoll._ciclo_vast
  → smart_ads.abrir_anuncio / tocar_anuncio_de_video
  → ads_vast.exibir_e_devolver
  → ads_vast.restaurar
  → ads_vast._smarted_restaurar_original
  → ao_vivo._tocar_de_novo
  → xbmc.executebuiltin(PlayMedia(lab-live))
```

Não apareceu uma chamada independente do vigia reabrindo o canal antes dessa cadeia. Isso identifica o **solicitante observado da retomada**, mas ainda não demonstra um corte precoce do anúncio live no cenário do usuário.

Exemplo real, ciclo `live-2`, tempos monotônicos em segundos desde o início do laboratório:

```text
199.696  tracking start
206.612  firstQuartile, lab-ad em 6.173/24 s
211.669  midpoint, lab-ad em 12.129/24 s
217.623  thirdQuartile, lab-ad em 18.036/24 s
222.779  reproduzir retorna motivo=interrompido; last_position=22.999;
         ended=false, stopped=false, failed=false
222.787  restore-request, chamado por exibir_e_devolver
222.797  ao_vivo._tocar_de_novo
223.001  native-ended observado no MainThread
227.597  restore-return confirmado, arquivo lab-live
```

Nos três ciclos, `native-ended` foi entregue ao observador principal **0,222 a 0,298 s depois** do retorno da função do anúncio. Não foi registrada execução do callback `_AdEvents.onPlayBackEnded` do observador criado no worker antes desse retorno. Isso evidencia uma divergência entre a classificação do loop e o evento nativo de término; **não autoriza afirmar que o canal cortou o criativo antes de seu término real**.

A observação de VOD no laboratório também divergiu da experiência aprovada pelo usuário. Não se extrapola a falha da fixture para dizer que o VOD do usuário está quebrado, nem se altera seu funcionamento para acomodar o ensaio.

Evidência bruta: `seventh-native-events.jsonl`, `seventh-fixture-mp4-http.jsonl`; resumo `seventh-attempt.json`; avaliação conservadora `seventh-native-acceptance.json`.

## 4. Coleta complementar concluída — cinco ciclos registrados, zero aprovados

Execução [46492390103](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46492390103), commit `189f4e4`: os cinco ciclos chegaram a um recibo, o script escreveu `lab-finished` em **421,254 s** e o host recolheu o resultado nativo completo. O hash do APK continuou exatamente o da base aprovada.

Apenas a janela de **captura do host de teste** passou de 420 para 600 s. **Nenhum timer, watchdog ou espera de reprodução da aplicação mudou.** Foram adicionados registros de retorno de `_aguardar_anuncio_tocar` e do motivo/linha de saída.

| Ciclo | Anúncio local 24 s, com posição ≥18 s | Quartis 25/50/75% | Recibo real | Complete |
|---|---|---|---|---|
| VOD antes | Sim | Registrados | `interrompido`, 23,5 s no loop | Ausente |
| Live 1 | Sim | Registrados | `interrompido`, 40,2 s no loop | Ausente |
| Live 2 | Sim | Registrados | `timeout-anuncio`, 45,2 s no loop | Ausente |
| Live 3 | Sim | Registrados | `interrompido`, 22,4 s no loop | Ausente |
| VOD depois | Sim | Registrados | `interrompido`, 22,3 s no loop | Ausente |

Os segundos do recibo medem o **loop**, não a duração efetiva do criativo. Há anomalias de temporização/estado na execução ARM traduzida do emulador: por exemplo, no live 2 o player ainda informava `lab-ad`, posição `42.49` e duração `24` ao sair por timeout. Não se interpreta isso como duração real do arquivo, corte precoce nem prova de funcionamento no dispositivo do usuário.

Constatações diretamente verificáveis:

- A função original `_aguardar_anuncio_tocar` aceitou o início enquanto o arquivo ainda era `lab-live` nos ciclos live 1 e 2. O observador principal depois confirmou a entrada em `lab-ad` com duração 24 s.
- Na saída de todos os cinco ciclos, as flags do observador original `ended`, `stopped` e `failed` continuavam falsas. Não houve `complete` em nenhum deles.
- No live 3, a sequência foi: retorno `interrompido` em **290.362**, pedido de restauração em **290.368**, `PlayMedia(lab-live)` por `_tocar_de_novo` em **290.416**, e entrega de `native-ended` em **290.560**.
- No VOD final ocorreu sequência semelhante: retorno `interrompido` em **386.176** e entrega de `native-ended` em **386.403**. Isso não é uma assinatura exclusiva de live.
- No live 2, `restaurar` devolveu `true`, mas seu snapshot ainda mostrava `lab-ad`. A avaliação independente **rejeitou** esse recibo como confirmação da volta.
- A pilha que solicita o retorno live permaneceu a de `exibir_e_devolver → restaurar → _smarted_restaurar_original → ao_vivo._tocar_de_novo → PlayMedia`. Não foi observada outra rotina independente tomando o player antes dessa decisão.

**Resultado de aceitação: 0/5 ciclos aprovados; 0/3 lives com complete legítimo e volta única comprovada.** O workflow falhou na trava de aceitação, apesar de a coleta ter terminado. O job de leitura [46494851116](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46494851116) apenas extraiu esses artefatos, sem repetir playback ou modificar o aplicativo.

Evidências: `eighth-attempt.json`, `eighth-native-events.jsonl`, `eighth-fixture-mp4-http.jsonl` e `eighth-native-acceptance.json`.

**Decisão:** não há base para entregar uma alteração exclusiva de TV ao vivo como solução do corte relatado. A coleta identifica quem solicita a retomada e problemas de classificação de término no laboratório, mas não prova um componente exclusivo de live interrompendo o criativo antes da conclusão real. Não foi aplicado patch de produção, nem alterado o VOD para fazer o ensaio passar.

## Critérios e limites

- Registro do addon, contrato JSON-RPC real e início do rastreador: **confirmados**.
- Três anúncios live reproduzidos nativamente até pelo menos 75%: **observados**.
- Três ciclos live com `complete` legítimo e uma única volta após complete: **0 aprovados**.
- Coleta de VOD antes/depois: **executada**, porém **não aprovada**; ambos sem `complete` no laboratório. Isso não altera nem substitui a experiência de VOD aprovada pelo usuário.
- Causa do corte precoce específico nos canais/dispositivo do usuário: **ainda não comprovada**.
- Correção mínima exclusiva de live: **não aplicada nem apresentada como solução**.
- TV física, catálogo do usuário e painel Clickadilla: **não validados**.

A trava `tools/kodi_lab_acceptance.py` exige identidade real do anúncio, quartis em ordem, conclusão legítima e retorno único. Cinco funções terem retornado, um RPC `OK` ou um workflow verde não bastam. Mesmo uma fixture aprovada manteria `correction_validated=false` e `user_catalog_or_provider_validation=false`.

## Histórico anterior e preservação

As quatro tentativas anteriores continuam em `first-attempt.json` a `fourth-attempt.json`: [46476411687](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46476411687), [46477661054](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46477661054), [46478612483](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46478612483), [46481164268](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46481164268). Nenhuma executou os ciclos. A leitura [46483411961](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46483411961) só inspecionou artefatos anteriores.

O inventário estático de possíveis donos do player está em `playback-owner-inventory.json`. Ele não substitui a pilha observada acima.

As alterações são ferramentas de laboratório, workflow de coleta, testes e evidências/documentação. **Nenhuma entrada do APK foi alterada. Não há novo APK corretivo nem novo SHA/link de distribuição.**
