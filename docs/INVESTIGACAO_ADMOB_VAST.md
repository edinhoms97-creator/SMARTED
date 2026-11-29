# Diagnóstico AdMob e VAST — validação ainda pendente

Base de trabalho: `55a0c901de84fe49698647c6a3f03788e2ce50dc`. Nesta
investigação não foi alterado o conteúdo do aplicativo: os novos commits alteram
ferramentas de análise e CI, não o patch DEX, as rotas VAST ou os recursos do
APK. Não se conhece ainda a causa específica da interferência relatada pelo
usuário nem se ela corresponde ao provider, a outro caminho ou a outro anúncio.

## Cadeias identificadas no APK original

* O manifesto declara `MobileAdsInitProvider` habilitado. O Android o instancia
  durante a criação do processo; o construtor cria o delegado `zzek`. No
  original, `attachInfo` chama `zzek.attachInfo`, que consulta metadados e
  pode chamar `zzbqx.zzb`, retornando uma thread. A presença desse caminho
  estático não prova que a thread rodou nem que houve requisição.
* `AtualizaActivity.onCreate` e `AdTela.onCreate` chamam `SmartAds.init` no
  original. Este chama `MobileAds.setRequestConfiguration` e
  `MobileAds.initialize`. `AdTela.onCreate` referencia `adsPermitidos` e
  `carregar`; as atividades AppOpen e PreRoll implementam `carregar`, chamando
  respectivamente `AppOpenAd.load` e `InterstitialAd.load`. Seus listeners
  `onAdLoaded` chamam `show`. A ordem/condições e execução em cada tela não
  foram demonstradas dinamicamente.
* A classe de mediação Google `AbstractAdViewAdapter` também contém chamadas
  estáticas de `InterstitialAd.load` e `show`. O manifesto mantém `AdService`
  habilitado e não exportado; seu `onHandleIntent` chama código interno do
  SDK. A auditoria não estabeleceu que esses caminhos foram acionados.
  `androidx.startup.InitializationProvider` registra `WorkManagerInitializer`;
  não foi demonstrada uma chamada dele ao AdMob.
* No Python original, `service.main` inicia o monitor de pré-roll e a rotina
  de abertura. `MonitorPreRoll._disparar` usa `usar_vast`, e encaminha o ciclo
  para `_ciclo_vast` ou para a rota antiga. No candidato atual,
  `motor_anuncio` retorna VAST incondicionalmente, e `tocar_anuncio` também
  despacha vídeo diretamente ao VAST; abertura retorna sem anúncio. A análise
  e os testes sobre a função não demonstram reprodução no Kodi.
* Foi feita varredura de referências DEX, scripts e alguns binários nativos,
  com 6.517 classes nas áreas do SDK GMA. A análise não resolve
  reflexão, JNI, bibliotecas dinâmicas, código baixado, WebView, despacho
  virtual ou todos os fluxos de processo. Não é um grafo completo de execução.

## O que o bloqueio anterior faz — e o que não faz

`classes.dex` substitui o corpo de `MobileAdsInitProvider.attachInfo` por
uma chamada a `ContentProvider.attachInfo`; **não remove nem desativa o
provider do manifesto, tampouco remove seu construtor ou o de `zzek`**.
`classes4.dex` retorna de `SmartAds.init` sem chamar o SDK, faz
`adsPermitidos` retornar falso e retorna dos dois métodos `carregar` antes dos
loads. Os callbacks `show`, o serviço e as classes SDK continuam no APK.
Essas alterações foram examinadas estaticamente; não são uma prova de que
nenhum caminho indireto inicializa ou acessa a rede.

Em três instalações/inicializações independentes, Frida instalou 27 hooks sem
erro declarado. Antes de 1,2 segundo após o spawn, em cada ciclo, observaram-se
uma chamada a cada um: `MobileAdsInitProvider.$init`, `zzek.$init`,
`MobileAdsInitProvider.attachInfo` e `MobileAdsInitProvider.onCreate`. Assim,
a afirmação de que nenhum componente GMA executa é **refutada** para esse
candidato. Isso não equivale a demonstrar que o SDK inicializou completamente
ou fez uma requisição. Não houve hits nos métodos instrumentados
`zzek.attachInfo`, `zzbqx.zzb`, `SmartAds.init`, `MobileAds.initialize`,
AppOpen/Interstitial `load`/`show` ou `AdService.onHandleIntent` nos períodos
observados. Esses valores só cobrem os hooks, processos e intervalos testados;
eles não excluem outros caminhos ou chamadas perdidas.

Após pedido de ir ao fundo e voltar, o processo permanecia ativo, mas a tela
superior indicada era `.Splash` cerca de 62 segundos após o spawn. A navegação
para Kodi, troca de telas de conteúdo, AdTela, AtualizaActivity e reprodução
não foram exercitadas. Uma tentativa separada de desabilitar o provider com o
gerenciador de pacotes do AVD não foi confirmada; não é uma solução validada.

Para impedir a própria instanciação automática é necessário controlar o
registro/habilitação do componente antes da criação do processo, além de
investigar caminhos indiretos. Alterar o manifesto está proibido, e a possível
alternativa de configuração de componente por dispositivo antes da primeira
abertura ainda não foi comprovada nem atende automaticamente a todos os
aparelhos. Não foi aplicado nenhum bypass arriscado ou alteração de recurso
protegido. Uma solução precisa ser definida e validada com o usuário antes de
qualquer alteração que atravesse essas restrições.

## Captura de rede

No AVD Google APIs Android 30 x86_64 com KVM e ponte ARM, a captura da execução
`46319683105` registrou 195 pacotes, 102 UDP, 15 pacotes TCP com payload e 5
não analisados. Nenhuma correspondência DNS/HTTP Host/TLS SNI aos domínios da
lista limitada de AdMob ou à tag VAST foi categorizada pelo analisador. O
PCAP cobre **todos os processos do emulador**, não o UID do aplicativo; não
houve descriptografia TLS, remontagem TCP, nem cobertura garantida de QUIC,
DoH ou ECH. Algumas requisições podem ser invisíveis ou não classificáveis.
Portanto **não é possível confirmar ausência de tráfego AdMob**. Por
privacidade a captura bruta é apagada e o artefato contém somente contagens.

## VAST

A configuração fixada continua sendo `https://vast.yomeno.xyz/vast?spot_id=1508180`,
ID `474056`, nome `SMARTED`. Os patches anteriores de Wrapper/InLine,
cachebuster, tracking, watchdogs e retomada continuam sem alteração nesta
investigação. Testes unitários com fixtures não substituem execução real.

Uma consulta HTTP real isolada feita **no host do CI**, não pelo APK, retornou
HTTP 200, 7 bytes de XML VAST, 0 anúncios, 0 wrappers, 0 InLine, 0 MediaFile e
0 impressões: **sem anúncio nessa resposta**. Não houve reprodução nem tracking;
isso não comprova o comportamento do aplicativo nem resultados futuros.

| Ciclo | Requisição/resposta VAST pelo APK | Criativo/reprodução | Impressão/conclusão | Retomada | Ausência AdMob |
|---|---|---|---|---|---|
| 1 | não medido | não exercitado | não exercitado | não exercitada | não comprovada |
| 2 | não medido | não exercitado | não exercitado | não exercitada | não comprovada |
| 3 | não medido | não exercitado | não exercitado | não exercitada | não comprovada |

Os três ciclos acima são de **inicialização instrumentada**, não de anúncio
VAST. O AVD usou `-no-audio`, portanto não podia validar áudio.

## Integridade e evidências

A compilação reempacotou a base fixada do Dropbox; comparou 8.051 entradas e
confirmou as únicas diferenças esperadas em `ads_vast.py`, `smart_ads.py`,
`classes.dex`, `classes4.dex`, mais a assinatura. O manifesto binário e as
entradas protegidas permaneceram iguais. Esse candidato mantém os mesmos DEX
anteriores; não é uma correção nova para a interferência e não é validado.

* [Logs e resumo do diagnóstico Android](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46319683105/artifacts/15333228454)
* [Auditoria estática e consulta VAST no CI](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46317932328/artifacts/15333020660)

Os artefatos do Actions expiram e podem exigir autenticação. O workflow foi
marcado como falho de propósito pelo gate de validação, e não publicou release.
A política definitiva celular/TV continua não implementada.
