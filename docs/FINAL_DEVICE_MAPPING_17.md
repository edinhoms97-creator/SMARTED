# Confirmação dos 17 cenários de identificação de dispositivos

## O que foi e o que não foi executado

Os 17 casos originais são testes **JVM controlados** de `DeviceAdGate.classifyMobile`: recebem um booleano agregado de TV, características da ROM e uma string de modelo/hardware. Não medem Android/Kodi em aparelhos reais, não executam `authorize(Context)` em um Android real e não inicializam nem solicitam anúncios. O run 46911563832 executou os 17 asserts nativos com sucesso. `false` nessa função significa **bloquear AdMob**, não executar o motor VAST.

Nesta confirmação foi executado um segundo cruzamento: **o código real do classificador Kodi da base e a função real `motor_anuncio` do candidato**, com propriedades/features/janela explicitamente controladas. Para testar a exigência de boxes declarados tablet, adicionou-se `System.FriendlyName=Tablet` aos cenários com `ro.build.characteristics=tablet`. Esse nome amigável **não existia como entrada no antigo teste JVM**. Nos dois casos com booleano TV=true, o novo fixture fornece `android.hardware.type.television`; essa associação é uma entrada de teste, não uma leitura histórica de Android físico.

## Falha descoberta e correção limitada

Antes da correção, os cenários **10, 11, 12, 13, 14 e 16** podiam selecionar AdMob no roteador Kodi por causa do nome amigável Tablet, antes de ler o hardware. As guardas nativas negavam AdMob nesses modelos; isso não selecionava VAST automaticamente e, portanto, **não atendia à política**.

Corrigiu-se somente `variante.classificar_dispositivo`:

- O retorno mobile baseado em nome amigável passa para depois dos sinais Android/modelo/hardware.
- Palavras genéricas como Tablet no modelo não anulam um sinal reconhecido de box/TV no hardware.
- Marcas/SoCs mobile, telefonia, features oficiais TV e o fallback de tablet convencional permanecem considerados.
- Nenhuma outra função do módulo muda: a transformação exige igualdade AST fora de `classificar_dispositivo`.

## Tabela após a correção, com fixtures controlados

A categoria real abaixo é a **categoria estipulada pelo cenário**, não uma categoria confirmada por inspeção de um aparelho. `tablet`, `phone`, `tv`, `tvbox` e `leanback` são valores de `ro.build.characteristics`. TV=true é o sinal agregado do teste JVM, explicitado como feature oficial no novo fixture. Em todos os casos a inicialização e as solicitações de **ambas** as redes são **não executadas**; somente a decisão de roteamento é executada.

| # | Categoria estipulada | Modelo/categoria do fixture | Sinais Android/Kodi fornecidos | Regra efetivamente aplicada no Kodi após correção | Rede escolhida pelo roteador | Inicialização / solicitação |
|---|---|---|---|---|---|---|
| 1 | Celular | Google Pixel 8 shiba tensor | chars=phone → mobile | hardware contem 'pixel' | **AdMob** | Não executadas / não executadas |
| 2 | Tablet convencional | Samsung SM-X610 Exynos | chars=tablet; nome Kodi=Tablet → mobile | hardware contem 'samsung' | **AdMob** | Não executadas / não executadas |
| 3 | Tablet convencional | Lenovo TB128FU Mediatek | chars=tablet; nome Kodi=Tablet → mobile | hardware contem 'lenovo' | **AdMob** | Não executadas / não executadas |
| 4 | Celular | Sony Xperia Qualcomm | chars=phone → mobile | hardware contem 'sony' | **AdMob** | Não executadas / não executadas |
| 5 | Celular | TCL 50 NXTPAPER Mediatek | chars=phone → mobile | padrao mobile (sem caracteristica de TV) | **AdMob** | Não executadas / não executadas |
| 6 | Tablet convencional genérico | unknown tablet | chars=tablet; nome Kodi=Tablet → mobile | nome contem 'tablet' | **AdMob** | Não executadas / não executadas |
| 7 | Smart TV com touchscreen | touchscreen television | chars=tablet; TV=true / feature television; nome Kodi=Tablet; feature touchscreen → android_tv | feature leanback/television | **VAST** | Não executadas / não executadas |
| 8 | Smart TV sem sinal de touchscreen | unknown brand | chars=tv → android_tv | characteristics=tv | **VAST** | Não executadas / não executadas |
| 9 | TV Box com touchscreen/GMS | touchscreen GMS WebView box | chars=tvbox; feature touchscreen → box_stick | characteristics=tvbox | **VAST** | Não executadas / não executadas |
| 10 | Fire TV Stick | Amazon AFTSSS Fire TV Stick | chars=tablet; nome Kodi=Tablet → android_tv | hardware contem 'fire tv' | **VAST** | Não executadas / não executadas |
| 11 | TV Box | X96Q H313 Allwinner | chars=tablet; nome Kodi=Tablet → box_stick | hardware contem 'h313' | **VAST** | Não executadas / não executadas |
| 12 | TV Box | Amlogic S905X4 | chars=tablet; nome Kodi=Tablet → box_stick | hardware contem 'amlogic' | **VAST** | Não executadas / não executadas |
| 13 | Projetor/TV Android | HY300 H713 projector | chars=tablet; nome Kodi=Tablet → projetor | hardware contem 'projector' | **VAST** | Não executadas / não executadas |
| 14 | Android TV/Shield | NVIDIA SHIELD Android TV | chars=tablet; nome Kodi=Tablet → android_tv | hardware contem 'android tv' | **VAST** | Não executadas / não executadas |
| 15 | TV/Stick Leanback | unknown touch device | chars=leanback; feature touchscreen → android_tv | characteristics=leanback | **VAST** | Não executadas / não executadas |
| 16 | TV Box | Mecool KM2 Plus | chars=tablet; nome Kodi=Tablet → box_stick | hardware contem 'mecool' | **VAST** | Não executadas / não executadas |
| 17 | Smart TV com ROM declarada phone | misdeclared TV ROM | chars=phone; TV=true / feature television → android_tv | feature leanback/television | **VAST** | Não executadas / não executadas |

## Resultados

- Novo cruzamento completo: **17/17 decisões corretas** para as categorias estipuladas, após a correção.
- Caso adicional: `ro.product.model=Tablet`, características `tablet`, hardware `Amlogic S905X4` → **VAST**. Antes: AdMob.
- Caso adicional de controle: tablet Wi-Fi genérico, sem telefonia nem sinal de TV/box → **AdMob**. Não foi tratado como box só por ausência de telefonia.
- Três testes de regressão passaram localmente; o primeiro percorre todos os 17 cenários.
- Os oito testes anteriores de roteamento/UI foram reexecutados localmente: sete passaram e um depende do APK exato em CI; não foi declarado como executado localmente.
- O pipeline de publicação passa a exigir também o cruzamento dos 17 casos e os controles adicionais.

## Limites e publicação

Nenhuma chamada de anúncio/SDK, reprodução física ou leitura de aparelho real foi executada por esses testes. Não se pode inferir ausência de tráfego em TV real a partir de um harness sem SDK. A inspeção estática anterior tem guardas nativas e provider automático desativado, mas isso é uma evidência distinta.

Os 17 casos não comprovam identificação universal de qualquer ROM. Um dispositivo que esconda todos os sinais distintivos de TV/box e imite integralmente um tablet convencional continua indistinguível por esses dados; não se promete detectar informação que o sistema não expõe. O resultado aprovado é a matriz controlada explicitada acima, incluindo boxes com rótulo Tablet **e sinais de hardware reconhecíveis**.

A release `smartedtv-final-device-ads-1` continua em rascunho e sem assets. A correção desta confirmação está no patch do código-fonte e ainda precisa integrar um APK assinado e passar sua auditoria antes da publicação. Nenhuma nova release foi publicada nesta etapa. Os binários de tentativas anteriores não contêm esta correção posterior e não estão aprovados como release final.

[Evidência estruturada com entradas completas, antes/depois e hashes das fontes](evidence/final-device-ads/device-mapping-17.json). Teste reproduzível: `python3 tools/test_final_device_mapping.py` (base exata via `FINAL_BASE_APK`; neste sandbox, fonte exata recuperada pela inspeção anterior).
