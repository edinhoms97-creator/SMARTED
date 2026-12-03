# SMARTEDTV — por que `complete` não foi registrado

## Resultado executivo

Investigação a partir do commit **`48404f1`**, exclusivamente sobre os registros já existentes da execução **46492390103**. **Não houve nova reprodução, alteração de APK, VOD, VAST, Clickadilla, watchdog ou temporizador. Não foi gerado APK.**

**Causa imediata comprovada na coleta:** o observador original do anúncio não marcou `ended=true`; nenhum recibo recebeu `motivo='concluido'`. A única chamada de envio de `complete` está condicionada exatamente a esse motivo. Portanto, **o envio nem chegou a ser chamado**: não é um `complete` enviado e perdido no HTTP/painel.

**Mecanismo identificado no código:** `_AdEvents` é criado no worker `smarted-vast-preroll`, enquanto o loop usa `time.sleep`. O despachante de callbacks do Kodi é associado ao thread criador; a espera `xbmc.sleep` processa a fila do thread chamador, mas `time.sleep` não faz esse processamento. O observador principal do laboratório, criado no `MainThread`, é outra instância e não atualiza o observador do VAST. Essa separação explica por que há término capturado no laboratório e, ao mesmo tempo, `ended=false` no VAST.

Limite importante: os registros não inspecionam a fila C++ em memória nem contêm um teste A/B de correção. A ausência de entrega ao observador original está demonstrada; a explicação de despacho foi verificada no código público correspondente à revisão do Kodi, não por leitura da fila do binário `-dirty`. **Isso não comprova uma causa exclusiva dos canais do usuário nem uma correção já validada.**

## Procedência e verificações

- Última coleta nativa: [46492390103](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46492390103), cinco ciclos com módulos originais.
- Inspeção adicional **somente leitura**: [46519267333](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46519267333). Leu o `kodi.log` daquela mesma coleta e o APK original já publicado. Não iniciou emulador, playback ou pixels.
- APK original SHA-256: `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`.
- `ads_vast.py`: `25e9d4b35c8116635b59e7cbdbeff400364aacf58fac8b544a87d30fb4263776`.
- `smart_ads.py`: `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36`.
- Os dois hashes conferem com os módulos efetivamente usados na coleta.
- Kodi observado: 21.3, revisão `20251031-a3a448d-dirty`. Fontes públicas examinadas no commit exato de release [`a3a448d26b8d560a65655dab2cd122994dc4e146`](https://github.com/xbmc/xbmc/commit/a3a448d26b8d560a65655dab2cd122994dc4e146). As alterações locais indicadas por `-dirty` não estão disponíveis.

Evidências reproduzíveis em [`evidence/native-complete/`](evidence/native-complete/): `source-contract.json`, `native-close-log.json`, `kodi-callback-source.json` e `analysis.json`. O log conserva números de linha e hash do arquivo bruto; trechos alheios à análise foram omitidos.

## 1. O player chegou ao fim dos 24 segundos ou foi cortado antes?

O arquivo tem **24,000 s / 600 quadros de vídeo**, conforme o ffprobe daquela coleta. Isso descreve o arquivo, não prova apresentação de todos os quadros.

A leitura ampliada do mesmo `kodi.log` encontrou:

| Ciclo | EOF do anúncio antes da próxima abertura de mídia | `onPlayBackEnded` capturado no observador principal | Recibo original | `complete` |
|---|---|---|---|---|
| VOD antes | Sim, linha 911 | Não registrado | `interrompido`, loop 23,5 s | Não chamado |
| Live 1 | Sim, linha 1184 | Não registrado | `interrompido`, loop 40,2 s | Não chamado |
| Live 2 | **Não registrado** | Não registrado | `timeout-anuncio`, loop 45,2 s | Não chamado |
| Live 3 | Sim, linha 1571 | **Sim**, `at=290.560` | `interrompido`, loop 22,4 s | Não chamado |
| VOD depois | Sim, linha 1821 | **Sim**, `at=386.403` | `interrompido`, loop 22,3 s | Não chamado |

Nos quatro casos com EOF aparecem, nesta ordem, antes da abertura do conteúdo restaurado:

```text
Process - eof reading from demuxer
CVideoPlayer::OnExit()
VideoPlayer: eof, waiting for queues to empty
```

Isso demonstra que a entrada de mídia chegou ao fim e que o player entrou no caminho de EOF/drenagem — **não apenas que atingiu 75%**. Não há evidência de uma reabertura do canal que tenha precedido esse EOF nesses quatro casos.

**Não é possível certificar pelos registros que os 600 quadros foram efetivamente apresentados.** Faltam contadores de apresentação do último quadro/PTS final, há erros `CMediaCodecVideoBuffer::ReleaseOutputBuffer`, e alguns snapshots reportam posição maior que a duração. Não se usa tempo de parede, posição anômala ou EOF do demuxer como substituto de prova de renderização integral.

No live 2, o motivo observado é outro: o limite **já existente** de 45 s foi alcançado, com o player ainda identificado como anúncio. Ao retornar, informava `42.49/24 s`. O registro não estabelece término natural nesse ciclo e não permite inventar um `complete`. O timeout não foi alterado.

## 2. O Kodi encerra, mas o rastreador perde o evento?

É preciso separar **dois observadores**:

1. `NativeObserver`, do laboratório: criado no `MainThread`; seu `onPlayBackEnded` escreve `native-ended`.
2. `_AdEvents`, original do VAST: criado dentro de `reproduzir`, no worker; seu `onPlayBackEnded` deveria marcar `self.ended=True` quando ativo.

O segundo **não recebe a flag do primeiro**. Não existe uma ponte de eventos entre eles.

- Em live 3 e VOD depois, o rastreador **capturou** o término nativo. Logo, não é correto afirmar que o Kodi nunca emite término ou que o rastreador perde todos os eventos.
- Nos cinco ciclos, não foi registrada chamada de método de `_AdEvents`, e suas flags finais `ended/stopped/failed` permaneceram falsas.
- O perfil Python estava ativo no worker: registrou `_ciclo_vast`, retornos de `reproduzir` e outras funções desse mesmo módulo. Os callbacks de `_AdEvents` estavam entre os nomes observados.
- Nos dois casos com `native-ended`, a entrega ao observador principal aconteceu **depois** de o VAST já ter escolhido `interrompido` e solicitado restauração.
- Nos outros três ciclos, ausência de `native-ended` no JSONL não prova ausência de emissão no C++. Há EOF comprovado em dois deles, mas não há log da fila/outbound callback suficiente para afirmar onde a notificação foi descartada ou substituída.

### Despacho por thread no Kodi

Fontes e linhas preservadas em `kodi-callback-source.json`:

- `python/CallbackHandler.cpp:17–44`: guarda o `PyThreadState` criador; só considera válida a execução no mesmo thread.
- `legacy/CallbackHandler.cpp:37–45,64–77`: enfileira callbacks e só os executa quando o estado do thread é o correto.
- `legacy/ModuleXbmc.cpp:142–161`: `xbmc.sleep` chama `MakePendingCalls()` no thread chamador.
- `python/LanguageHook.cpp:100–116`: cria um handler por instância de objeto com callback.

Na aplicação original, `reproduzir` usa `dormir = dormir or time.sleep`. O chamador `tocar_anuncio_de_video` não fornece um adaptador `dormir`; o laboratório também não o substitui. Já o `MainThread` usa `xbmc.sleep(100)` para observar o ensaio. **Bombear callbacks no MainThread não atende a fila do objeto criado no worker.**

Além disso, ao sair de `reproduzir`, o original executa `observer.active=False`. Mesmo que uma notificação tardia chegasse a esse objeto depois, seu `onPlayBackEnded` só marca `ended` se `active` for verdadeiro; ela não pode corrigir o recibo já devolvido.

## 3. O `complete` VAST está associado corretamente ao anúncio?

**A associação XML → criativo → URL está correta para a fixture testada.** A inspeção carregou somente as funções de parser do APK original e passou o XML já usado pelo laboratório, sem tocar mídia nem invocar tracking:

```text
MediaFile selecionado: http://10.0.2.2:18765/ad.mp4?cycle=complete-contract
Duration: 24.0
Tracking complete: http://10.0.2.2:18765/pixel/complete?cycle=complete-contract
```

O parser agrega a mesma URL duas vezes; a deduplicação original por `(evento, URL)` evita duplicação de envio. Isso não explica zero chamadas de `complete`: a função de envio nunca foi alcançada nesse evento.

**A associação do observador nativo à sessão, porém, não é estrita.** `_AdEvents` herda `xbmc.Player` e observa eventos do player global, condicionado por `active`. Não guarda um token de sessão/URL do anúncio para validar cada evento. A espera de início chegou a aceitar `lab-live` como se o anúncio já tivesse iniciado em live 1 e 2. Isso é um problema de propriedade/ativação possível, distinto da URL de tracking; não prova por si só a causa de todos os términos não reconhecidos.

Importante: **`complete` não é o nome de um callback emitido pelo Kodi.** A aplicação traduz seu `onPlayBackEnded` para `reason='concluido'` e, só então, chama `_vast_tracking_send(...,'complete',...)`. Ter a URL no XML não faz esse envio acontecer automaticamente.

## 4. Quem chama `restaurar`, e em qual condição?

No APK original, `ads_vast.exibir_e_devolver`, linhas **1003–1020**:

```python
receipt = exibir(...)
if estado and (receipt.get('exibido') or receipt.get('precisa_restaurar')
               or not _player_tocando_video()):
    confirmed = restaurar(estado, ...)
```

Essa condição **não exige `motivo='concluido'` nem `complete` enviado**. Após o anúncio ser aceito, `reproduzir` devolve `exibido=True` e `precisa_restaurar=True` inclusive em interrupção e timeout. Por isso a restauração ocorre nos cinco recibos.

Nos lives, a pilha real confirma:

```text
MonitorPreRoll._ciclo_vast → tocar_anuncio_de_video
→ exibir_e_devolver → restaurar → _smarted_restaurar_original
→ ao_vivo._tocar_de_novo → PlayMedia
```

O vigia não aparece como solicitante independente antes desse retorno. A retomada é consequência da decisão terminal do loop, não prova da causa anterior dessa decisão.

## 5. Encerramento natural, interrupção, timeout e falha de callback

| Situação | Como distinguir sem inventar conclusão |
|---|---|
| Fim da entrada de mídia | EOF do demuxer + caminho de drenagem, dentro do segmento da abertura do anúncio. Não equivale a contador de todos os quadros apresentados. |
| Término natural notificado | `onPlayBackEnded` capturado e associado temporalmente ao anúncio. Há dois casos nesta coleta. |
| Interrupção explícita | `onPlayBackStopped`/comando externo de stop ou troca antes do EOF. Os stops tardios após `cycle-observed` são do encerramento de ciclo do laboratório, não causa do recibo anterior. |
| `motivo='interrompido'` | No código atual, também significa `isPlayingVideo=False` sem flag terminal reconhecida após a espera de 0,1 s. **Não prova ação do usuário nem corte antes do fim.** O helper também converte exceções em `False`. |
| Timeout | Limite já existente alcançado sem `ended/failed/stopped`: live 2, 45,2 s no loop. Não é conclusão. |
| Falha de entrega/consumo do callback | Há EOF/término nativo, mas o observador original não marca `ended`; então não existe `concluido`, e `complete` não é chamado. Acontece tanto em live quanto em VOD na fixture. |
| Falha HTTP de tracking | Exigiria chamada de `complete` seguida de tentativa HTTP malsucedida. **Não ocorreu nesta coleta:** zero dispatches e zero pixels locais de `complete`. |

Exemplo real do live 3:

```text
kodi.log:19:21:27.029  EOF do anúncio + OnExit + espera pelas filas
JSONL:290.362         reproduzir retorna interrompido; ended/stopped/failed=false
JSONL:290.368         exibir_e_devolver pede restaurar
JSONL:290.416         ao_vivo._tocar_de_novo posta PlayMedia(lab-live)
JSONL:290.560         NativeObserver recebe onPlayBackEnded no MainThread
```

Não se subtraem os relógios do `kodi.log` e do JSONL como se fossem o mesmo relógio. A correlação usa a sequência das mesmas aberturas de mídia e a ordem de eventos dentro de cada fonte.

## 6. Comparação VOD × TV ao vivo e menor proposta possível

A ausência de `complete`, o observador original sem flag de término e o caminho EOF → classificação `interrompido` **também aparecem no VOD antes e depois**. Portanto:

- A coleta demonstra uma falha de reconhecimento terminal no caminho compartilhado usado pelo laboratório.
- Não sustenta declarar defeito exclusivo de live nem defeito de Clickadilla.
- Não sustenta alterar o VOD aprovado pelo usuário. A experiência de VOD do usuário permanece distinta deste ensaio.
- Os erros de decoder e estados contraditórios da fixture impedem certificar reprodução visual integral por simples posição/duração.

### Proposta técnica, não aplicada e ainda não validada como solução

O menor ponto de intervenção a experimentar seria **somente a invocação do anúncio originado de TV ao vivo**, usando o parâmetro de espera já existente para que o worker processe callbacks Kodi (`xbmc.sleep`, com os mesmos intervalos, em vez de `time.sleep`). O caminho de VOD, parser, URLs e função de envio de tracking permaneceriam intactos; nenhum prazo seria aumentado.

**Não considero essa troca isolada uma correção pronta:** a ativação precisa corresponder ao arquivo/sessão real do anúncio, para não passar a consumir um callback atrasado do canal como término/stop do anúncio. O falso início live observado é uma razão concreta para não aplicar um one-liner sem validação.

Antes de qualquer patch, o teste decisivo deve demonstrar no mesmo worker/sessão: anúncio confirmado → callback natural do observador original → `motivo='concluido'` → um único `complete` local → uma única restauração. Stop, timeout e erro devem continuar sem `complete`; os dois VODs devem permanecer sem alteração. Esse A/B **não foi executado** nesta investigação.

**Decisão final:** causa imediata da ausência de `complete` localizada; mecanismo de entrega por thread identificado no código; correção exclusiva de live ainda não comprovada. A proposta acima é para validação prévia, não um patch aplicado. **Nenhum APK foi gerado.**

## Reproduzir a análise, sem playback

```sh
python3 tools/analyze_native_complete.py .
python3 tools/test_analyze_native_complete.py
```

Esses comandos só leem os arquivos versionados. Não reproduzem mídia, não emitem callbacks/pixels e não simulam aprovação nativa.
