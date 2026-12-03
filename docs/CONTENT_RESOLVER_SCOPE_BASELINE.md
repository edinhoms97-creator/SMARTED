# Registro prévio — investigação cirúrgica do resolvedor

## Estado antes das novas alterações

- Branch: `arena/16384c6f-smarted`.
- HEAD registrado antes de qualquer edição desta etapa: `9036fc1f4d7602d8684650a8ee02e04e2a19b4c3`.
- `git status --porcelain=v1`: vazio (árvore limpa).
- Base de aplicativo solicitada e restaurada: build `45996397116`, fonte `9436b5ef63fe1e4d569328990c92ab1514ce9b0b`.
- SHA-256 do APK-base: `33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67` (263.222.581 bytes).
- VAST da base: `https://vast.yomeno.xyz/vast?spot_id=1508180`. Não modificar nem consultar anúncio nesta investigação.

## Cancelamento da abordagem anterior

O run `46323247734` recebeu solicitação de cancelamento após a especificação atual. A release correspondente foi marcada **NÃO INSTALAR**; não foi aprovada. A abordagem de DNS HTTPS alternativo e entrega via bootstrap não atende ao novo escopo e não será entregue. O run `46322715803` também não foi aprovado; não publicou APK.

A configuração de build anterior à tentativa é restaurada antes de continuar; nenhum novo APK é publicado nesta fase. O APK original restaurado permanece intocado, sem troca de arquivo no Dropbox.

## Gates obrigatórios

1. Diagnóstico somente-leitura sobre o APK-base exato: localizar mensagem, funções, DNS nativo, TLS verificado, HTTP e redirecionamentos do serviço configurado.
2. Não inferir bloqueio de operadora a partir da mensagem genérica.
3. Não trocar serviço/endpoint nem usar DNS alternativo, proxy ou VPN para contornar restrições.
4. Qualquer correção futura deve se limitar a arquivos do resolvedor. Não editar bootstrap ou outro arquivo protegido como mecanismo de instalação.
5. Wi-Fi, segunda rede, móvel e Android TV físico: não disponíveis neste ambiente; não aprovados nem simulados como testes físicos.
6. Se não houver causa local corrigível demonstrada, entregar o diagnóstico e o bloqueio real, não um APK rotulado como corrigido.
