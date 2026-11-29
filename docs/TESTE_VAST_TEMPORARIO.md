# Teste temporário VAST — sem certificação em dispositivo

O modo temporário força `motor_anuncio` e o despacho de pré-roll ao VAST
em qualquer perfil Android; a atividade de abertura retorna sem anúncio.
Nenhuma regra definitiva mobile/TV é aplicada. Não há fallback ao AdMob nesse
caminho, mesmo quando o VAST retorna sem anúncio. Os testes automatizados
executam a função modificada, não um dispositivo ou reprodução real.

O patch DEX anterior desvia `MobileAdsInitProvider.attachInfo` para
`ContentProvider.attachInfo`, retorna imediatamente de `SmartAds.init`,
retorna falso de `SmartAds.adsPermitidos` e interrompe as funções `carregar`
das atividades AppOpen e PreRoll. Ele ainda **não** prova que o SDK não tenha
outros caminhos indiretos: classes e componentes do SDK permanecem no APK,
incluindo `AdService`, para preservar o manifesto. Análise estática e chamadas
identificadas não são prova de ausência de inicialização ou tráfego. O relato de
interferência do usuário é relevante e a origem não foi estabelecida.

A tentativa em CI de emulador registra instalação, abertura, marcadores de log
e tamanho da captura de rede; não automatiza acesso ao conteúdo nem comprova
imagem, áudio, eventos ou ausência de tráfego. Ela necessariamente resulta em
falha até existir validação completa; por isso a publicação está bloqueada.
O artefato de build é apenas candidato não certificado, assinado com chave de
debug. Nunca usar a ausência de logs como evidência de ausência de requests.
São necessários testes em celular ARM de teste com captura de rede compatível
com TLS, instrumentação do SDK, três reproduções reais e relatório de cada fase.
Não manipular dados de produção ao desinstalar ou limpar aplicativo; assinatura
de debug provavelmente é incompatível com instalação anterior.

As comparações exigem igualdade byte a byte das entradas não autorizadas,
incluindo manifesto, recursos e demais arquivos, e recalculam os patches de
anúncios a partir do APK original. Isso protege conteúdo do arquivo, não garante
o comportamento de execução. O APK base é fixado pelo hash e tamanho do Dropbox.
