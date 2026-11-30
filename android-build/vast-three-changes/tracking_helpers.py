# Tracking-only helpers embedded in the recovered ads_vast.py.
# No new endpoints, background services, player, watchdog or restoration logic.
def _vast_tracking_metadata(anuncio, documentos):
    import xml.etree.ElementTree as ET
    from urllib.parse import urljoin
    if not anuncio:
        return anuncio
    anuncio = dict(anuncio)
    impressao, errors, events, progress = [], [], {}, []
    for index, (origin, xml) in enumerate(documentos):
        try:
            root = ET.fromstring(sem_namespace(xml).strip())
        except Exception:
            continue
        next_url = documentos[index + 1][0] if index + 1 < len(documentos) else None
        scopes = []
        if next_url:
            for ad in root.iter('Ad'):
                wrapper = ad.find('Wrapper')
                if wrapper is None:
                    continue
                uri = wrapper.find('VASTAdTagURI')
                if uri is None:
                    uri = wrapper.find('VASTAdTagURL')
                if uri is not None and (uri.text or '').strip() == next_url:
                    scopes = [wrapper]
                    break
        else:
            for ad in root.iter('Ad'):
                inline = ad.find('InLine')
                if inline is not None and any((m.text or '').strip() == anuncio.get('url') for m in inline.iter('MediaFile')):
                    scopes = [inline]
                    break
        for scope in scopes:
            def resolved(text):
                text = (text or '').strip()
                return urljoin(origin, text) if text else ''
            impressao.extend(resolved(n.text) for n in scope.findall('Impression') if (n.text or '').strip())
            errors.extend(resolved(n.text) for n in scope.findall('Error') if (n.text or '').strip())
            for creative in scope.findall('Creatives/Creative'):
                linear = creative.find('Linear')
                if linear is None:
                    continue
                # Inline tracking belongs to the creative containing the selected
                # MediaFile. Wrapper Linear tracking is inherited along its path.
                if scope.tag == 'InLine' and not any((m.text or '').strip() == anuncio.get('url') for m in linear.iter('MediaFile')):
                    continue
                for node in linear.findall('TrackingEvents/Tracking'):
                    event, url = node.get('event'), resolved(node.text)
                    if not event or not url:
                        continue
                    if event == 'progress' and node.get('offset'):
                        progress.append((node.get('offset'), url))
                    else:
                        events.setdefault(event, []).append(url)
    # Preserve original parser output as fallback; dedup at dispatch, per event.
    anuncio['impressao'] = impressao + list(anuncio.get('impressao') or [])
    anuncio['errors'] = errors + list(anuncio.get('errors') or [])
    for event, urls in (anuncio.get('eventos') or {}).items():
        events.setdefault(event, []).extend(urls)
    anuncio['eventos'] = events
    anuncio['_vast_progress'] = progress
    anuncio['_vast_sent'] = set()
    return anuncio


def _vast_tracking_expand(url, anuncio, position=0, error_code=405):
    import random
    from urllib.parse import quote
    millis = max(0, int(float(position or 0) * 1000))
    seconds, ms = divmod(millis, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    playhead = '%02d:%02d:%02d.%03d' % (hours, minutes, seconds, ms)
    # The original disparar retains its CACHEBUSTER and TIMESTAMP handling.
    # Additional provided aliases/context are expanded without changing the tag.
    values = {'[ADPLAYHEAD]': quote(playhead, safe=''),
              '[ASSETURI]': quote(str(anuncio.get('url') or ''), safe=''),
              '[ERRORCODE]': str(error_code),
              '[CACHEBUSTING]': str(random.randint(10000000, 99999999)),
              '%%CACHEBUSTER%%': str(random.randint(10000000, 99999999))}
    for token, value in values.items():
        url = url.replace(token, value)
    return url


def _vast_tracking_send(anuncio, event, urls, position=0, error_code=405):
    import threading
    from urllib.parse import urlsplit
    lock = anuncio.setdefault('_vast_lock', threading.Lock())
    sent = anuncio.setdefault('_vast_sent', set())
    outgoing = []
    with lock:
        for url in urls or []:
            url = str(url).strip()
            # Dedupe BEFORE cachebuster expansion, per playback and event.
            key = (event, url)
            try:
                if urlsplit(url).scheme not in ('http', 'https'):
                    continue
            except ValueError:
                continue
            if key in sent:
                continue
            sent.add(key)
            outgoing.append(_vast_tracking_expand(url, anuncio, position, error_code))
    if outgoing:
        _disparar_eventos(outgoing)


def _vast_tracking_progress(anuncio, position, duration):
    for offset, url in anuncio.get('_vast_progress') or []:
        try:
            if offset.endswith('%'):
                if not duration:
                    continue
                at = float(offset[:-1]) * duration / 100.0
            elif ':' in offset:
                h, m, s = offset.split(':')
                at = int(h) * 3600 + int(m) * 60 + float(s)
            else:
                at = float(offset)
            if position >= at:
                _vast_tracking_send(anuncio, 'progress:' + offset, [url], position)
        except (ValueError, TypeError):
            continue
