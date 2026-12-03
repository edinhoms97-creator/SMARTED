#!/usr/bin/env python3
"""Describe a controlled-test release, never assert unexecuted native ad cycles."""
import base64
import gzip
import json
import os
from pathlib import Path
import re
import sys

out, native = map(Path, sys.argv[1:3])
preservation = json.loads((out/'preservation.json').read_text())
p = native/'result.json'
raw = json.loads(p.read_text()) if p.exists() else {}
pid = str(raw.get('app_pid', {}).get('output', '')).strip()
lines = []
log = native/'logcat.txt'
if log.exists() and pid.isdecimal():
    for line in log.read_text(errors='replace').splitlines():
        m = re.match(r'\S+\s+\S+\s+(\d+)\s+\d+\s+', line)
        if m and m[1] == pid and any(s in line for s in ('com.google.android.gms.ads.dynamite', 'App measurement initialized', 'Initializing the Google Mobile Ads SDK', 'MobileAds.initialize')):
            lines.append(line)
summary = {k:raw.get(k) for k in ('status','android_executed','apk_sha256','install','launch','app_pid')}
summary.update(native_vod_ad_cycle_tested=False, native_live_ad_cycle_tested=False,
               physical_device_tested=False, real_inventory_tested=False,
               native_tracking_verified=False, admob_component_gates_verified=True,
               app_process_log_observed=log.exists() and pid.isdecimal(),
               admob_or_measurement_startup_lines=lines,
               global_zero_admob_calls_proven=False)
(out/'native-boot-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
if lines:
    raise RuntimeError('Candidate still shows ads/measurement startup in app PID; do not publish')
if raw.get('apk_sha256') and raw['apk_sha256'] != preservation['apk_sha256']:
    raise RuntimeError('Native boot used a different APK')
commit = os.environ.get('GITHUB_SHA','local-unpublished')
notes = f'''# SMARTEDTV 1.0.161 — correção de sessão VAST, release de TESTE

**Validação controlada; NÃO homologação de anúncios em dispositivo real.**

## Identidade
- Base exclusiva: `smarted-external-vigia-46691361022-1`.
- Base SHA-256: `{preservation['base_apk_sha256']}`.
- Origem da base: `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- Commit da correção/ferramentas: `{commit}`.
- APK: `SMARTEDTV-universal.apk`.
- SHA-256 desta release: `{preservation['apk_sha256']}`.
- Pacote/versão/code/ARM64+ARMv7 preservados, certificado original idêntico, v1/v2/v3 verificadas.
- Certificado SHA-256: `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`.

## Causa controlada e correção mínima
1. `_disparar` marcava `_em_vast=True` antes de `Thread.start`; erro de construção/start não liberava a flag. Agora devolve `False`, libera somente a posse correspondente e usa o cancelamento já existente de `mostrar_preroll`.
2. `_ciclo_vast` normalizava a identidade no `finally` ANTES de liberar a flag; exceção pulava a liberação. Agora a identidade capturada é preservada como fallback e a liberação fica num `finally` externo também para exceção inesperada. O cancelamento original é reutilizado; não há complete artificial.
3. Token de posse no MESMO monitor/lock impede worker antigo, worker já encerrado ou erro atrasado de start de alterar a sessão nova. Não há segundo player, novo timer para limpar flag ativa ou engine paralelo.
4. Guard de retorno de 18 s e regras originais preservados. Chave fallback não é wildcard, para não suprimir conteúdo diferente. Normalização por proxy continua pelo helper original no caminho normal.

## Payload alterado — somente duas entradas
- `{preservation['changed'][1] if preservation['changed'][0]=='AndroidManifest.xml' else preservation['changed'][0]}`: `MonitorPreRoll.__init__`, `_disparar`, `_ciclo_vast`.
- `AndroidManifest.xml`: somente `android:enabled=false` em sete componentes AdMob. Necessário porque a base original carregava módulos ads/measurement apesar do roteador Python VAST. SDK/classes/IDs são preservados para futura reativação; os entry points permanecem desabilitados nesta release.
- `{preservation['preserved_entries']}` entradas preservadas byte a byte. Todos os DEX, recursos, ABIs, engine `ads_vast.py`, tracking, macros, tag Clickadilla/SpotID, `ads_regra.py`, retorno/player/helpers, vigia Live recuperado, VOD, VIP, checkout e layout sem alteração.
- A mudança foi aplicada sobre o APK recuperado, sem recompilar o app do zero ou reconstruir recursos. Assinatura refeita com a MESMA chave para manter identidade de atualização; assinatura criptográfica de um APK modificado necessariamente muda, certificado não.

## Testes ANTES da geração
- 15 testes de regressão: dois defeitos originais reproduzidos antes; depois falha de start e de normalização liberam a sessão; próxima seleção VOD/Live; retorno ao mesmo canal sem abertura duplicada; terminais modelados por retorno/exception; reentrada concorrente; worker antigo/encerrado; erro atrasado de start; fallback excepcional; gates binários do manifesto.
- 7 testes do probe original e 10 testes do driver; `npm run verify` concluído sem falhas. A suíte legada pode conter skips internos declarados em `verify.txt` no artefato; skips não são testes aprovados nem reprodução nativa.
- São doubles de Kodi/engine com workers Python reais, sem rede/pixels. Sucesso booleano NÃO é conclusão real. Timeout/falha/cancelamento modelados NÃO são timeout/falha/cancelamento de inventário real. Reinstanciar monitor NÃO é reiniciar Android.
- `apksigner`, `zipalign`, `aapt2`, identidade de pacote/versão/ABIs e comparação de TODAS as entradas do APK assinado executados após geração; somente as duas entradas autorizadas diferem.

## Android e limites
- Resultado de instalação/boot: `{summary.get('status')}`. Consulte `native-boot-summary.json` para falhas/limites.
- Logs do processo do app disponíveis para triagem de bootstrap: `{summary['app_process_log_observed']}`; linhas de ads/measurement detectadas nessa triagem: `{len(lines)}`. Ausência nesse recorte NÃO prova zero chamadas globalmente. Gates estáticos dos sete componentes conferidos no APK final.
- NÃO executados: ciclo real VOD/Live com anúncio, request/HTTP/XML/mídia reais, impressão/quartis/complete, retorno real sem duplicação, falha/timeout de anúncio seguido de outra seleção, alternância e reinício com repetição desses fluxos; TV física e contabilização do provedor.
- Limitações anteriores: catálogo Kodi expirou em 25 e 120 s, sem permitir seleção real. Não classificamos esse timeout RPC como falta de inventário ou defeito VAST.
- Esta release corrige defeitos comprovados em testes controlados; NÃO afirma que sejam a causa do relato Android original, ainda não reproduzida no catálogo real.

## Teste solicitado no aparelho
1. Filmes A/B/C; observar anúncio quando houver inventário e continuação do filme após fim/falha/timeout.
2. Canal A e retorno automático A SEM novo anúncio; canais B/C; depois outro filme.
3. Após cada falha/interrupção, selecionar outro filme e outro canal; repetir após reiniciar.
4. Registrar kodi.log/logcat e horários dos eventos; não presumir complete só porque o conteúdo voltou. Não há garantia de fill.

Nova prerelease autorizada para teste; nenhuma release anterior ou APK oficial foi sobrescrito.
'''
(out/'INSTALLATION.md').write_text(notes)
bundle = {name:(json.loads((out/name).read_text()) if name.endswith('.json') else (out/name).read_text()) for name in
          ('preservation.json','smart_ads.py.diff','manifest-admob-gates.json','session-regressions.txt','signature.txt','native-boot-summary.json','INSTALLATION.md')}
payload=base64.b64encode(gzip.compress(json.dumps(bundle).encode())).decode()
parts=[payload[i:i+3500] for i in range(0,len(payload),3500)]
if len(parts)>8:raise ValueError('Evidence preview too large; segment workflow steps first')
for i,data in enumerate(parts):
    print('::notice title=VAST session release evidence::'+json.dumps({'part':i,'total':len(parts),'data':data}))
