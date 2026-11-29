"""Replacement functions for the original service.smarted.bootstrap ads_vast.

This is source for the patcher, not an independently importable Kodi addon.
"""


def tag_configurada(padrao=''):
    return 'https://vast.yomeno.xyz/vast?spot_id=1508180'


def disparar(urls):
    import random
    enviados = 0
    for url in urls or []:
        cb = str(random.randint(10000000, 99999999))
        url = url.replace('[CACHEBUSTER]', cb).replace('[CACHEBUSTING]', cb)
        try:
            if baixar(url, timeout=6) is not None:
                enviados += 1
        except Exception:
            pass
    return enviados


def reproduzir(anuncio, log=None, tempo_maximo=TEMPO_MAXIMO_ANUNCIO,
               tocar=None, dormir=None, anterior=''):
    if not anuncio or not anuncio.get('url'):
        return {'exibido': False, 'motivo': 'sem-midia'}
    tocar = tocar or _tocar
    dormir = dormir or time.sleep
    anterior = anterior or _arquivo_atual()
    url = anuncio['url']
    if not tocar(url, log) or not _aguardar_anuncio_tocar(log, dormir=dormir, anterior=anterior):
        return {'exibido': False, 'motivo': 'inicio-falhou', 'precisa_restaurar': True, 'url_anuncio': url}
    inicio = _agora()
    _disparar_eventos(anuncio.get('impressao') or [])
    eventos = anuncio.get('eventos') or {}
    _disparar_eventos(eventos.get('start') or [])
    disparados = {'start'}
    ultima_posicao = -1.0
    ultimo_avanco = inicio
    posicao = 0.0
    duracao = float(anuncio.get('duracao') or 0)
    motivo = 'interrompido'
    while True:
        agora_atual = _agora()
        if not _player_tocando_video():
            if duracao > 0 and posicao >= max(0.0, duracao - 0.5):
                motivo = 'concluido'
            break
        _garantir_tela_cheia()
        posicao, duracao_player = _posicao_e_duracao()
        duracao = duracao or duracao_player or 0.0
        if posicao > ultima_posicao:
            ultima_posicao, ultimo_avanco = posicao, agora_atual
        if agora_atual - ultimo_avanco >= 3:
            motivo = 'sem-avanco'
            break
        if agora_atual - inicio >= ((duracao if duracao > 0 else tempo_maximo) + 5):
            motivo = 'duracao-excedida'
            break
        if duracao > 0:
            for nome, quarto in QUARTIS:
                if posicao / duracao >= quarto and nome not in disparados:
                    disparados.add(nome)
                    _disparar_eventos(eventos.get(nome) or [])
        dormir(0.1)
    if motivo == 'concluido':
        _disparar_eventos(eventos.get('complete') or [])
        disparados.add('complete')
    elif _player_tocando_video():
        try:
            xbmc.Player().stop()
        except Exception:
            pass
    return {'exibido': True, 'motivo': motivo, 'segundos': round(_agora() - inicio, 1),
            'eventos': sorted(disparados), 'precisa_restaurar': True, 'url_anuncio': url}


def exibir(log=None, tag='', altura_tela=0, tempo_maximo=TEMPO_MAXIMO_ANUNCIO,
           baixar_tag=None, tocar=None, dormir=None):
    import xml.etree.ElementTree as ET
    from urllib.parse import urljoin, urlparse
    baixar_tag = baixar_tag or baixar
    atual = tag_configurada()
    visitados, impressoes, eventos_wrapper = set(), [], {}
    for nivel in range(PROFUNDIDADE_WRAPPER + 1):
        if urlparse(atual).scheme not in ('http', 'https') or atual in visitados:
            return {'exibido': False, 'motivo': 'wrapper-invalido'}
        visitados.add(atual)
        try:
            dados = baixar_tag(atual)
        except Exception:
            return {'exibido': False, 'motivo': 'erro-rede'}
        if not dados:
            return {'exibido': False, 'motivo': 'sem-resposta'}
        anuncio = escolher_anuncio(dados, altura_tela)
        if anuncio:
            anuncio['impressao'] = impressoes + (anuncio.get('impressao') or [])
            for evento, urls in eventos_wrapper.items():
                anuncio.setdefault('eventos', {})[evento] = urls + (anuncio.get('eventos', {}).get(evento) or [])
            recibo = reproduzir(anuncio, log=log, tempo_maximo=tempo_maximo, tocar=tocar, dormir=dormir)
            recibo['anuncio'] = anuncio.get('id') or anuncio.get('url')
            return recibo
        try:
            raiz = ET.fromstring(sem_namespace(dados))
            wrapper = raiz.find('.//Ad/Wrapper')
            if wrapper is not None:
                impressoes.extend((item.text or '').strip() for item in wrapper.iter('Impression') if (item.text or '').strip())
                for item in wrapper.iter('Tracking'):
                    evento, url = item.get('event'), (item.text or '').strip()
                    if evento and url:
                        eventos_wrapper.setdefault(evento, []).append(url)
        except (ET.ParseError, TypeError, ValueError):
            return {'exibido': False, 'motivo': 'xml-invalido'}
        alvo = tag_do_wrapper(dados) or tag_do_vmap(dados)
        if not alvo:
            return {'exibido': False, 'motivo': 'sem-anuncio'}
        if nivel == PROFUNDIDADE_WRAPPER:
            return {'exibido': False, 'motivo': 'limite-wrapper'}
        atual = urljoin(atual, alvo)
    return {'exibido': False, 'motivo': 'limite-wrapper'}
