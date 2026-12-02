    def _live_identity(self):
        import selection_vast
        return selection_vast.identity()

    def _live_receipt(self, estado, event=None):
        import os
        import xbmcvfs
        token = estado['admob_live']
        folder = xbmcvfs.translatePath('special://profile/addon_data/service.smarted.bootstrap')
        if not os.path.isabs(folder):
            raise ValueError('unresolved profile')
        path = os.path.join(folder, 'admob-live-result.json')
        if event:
            if event != 'waiting':
                try:
                    with open(path) as handle:
                        if json.load(handle).get('token') != token:
                            return None
                except (OSError, ValueError):
                    return None
            os.makedirs(folder, exist_ok=True)
            temporary = path + '.py.tmp'
            with open(temporary, 'w') as handle:
                json.dump({'token': token, 'event': event}, handle)
            os.replace(temporary, path)
            return event
        try:
            with open(path) as handle:
                data = json.loads(handle.read(4096))
            if data.get('token') == token:
                return data.get('event')
        except (OSError, ValueError):
            pass
        return None

    def _live_current(self, estado):
        with self.lock:
            return (self.pendente is estado
                    and self._live_identity() == estado['selection'])

    def live_stop_owned(self):
        with self.lock:
            state = self.pendente
        return bool(getattr(self, '_live_reopening', False) or
                    (state and state.get('admob_live') and self._live_current(state)
                     and not xbmc.getCondVisibility('System.HasFocus')))

    def live_return_event(self):
        saved = getattr(self, '_live_volta', None)
        if saved and saved['selection'] == self._live_identity():
            try:
                player = xbmc.Player()
                original = player.getPlayingItem().getProperty('original_listitem_url') or ''
                path = player.getPlayingFile() or ''
                channel = _canal()
                if ((original and original in (saved['route'], saved['play_route']))
                        or (path and _url_base(path) == _url_base(saved['path']))
                        or (channel and channel == saved['channel'])):
                    return saved['event']
            except Exception:
                pass
        self._live_volta = None
        return None

    def disparar_ao_vivo(self, player, atividade, log=None):
        """Extend the existing Retomada with a correlated native terminal signal.

        No new ad engine/frequency rule; same selected ListItem capture as live
        VAST, but NEVER invoke its VAST-only reopen/lifetime or change VOD.
        """
        import uuid
        import smart_ads
        from live_return import capture
        state = self.guardado()
        if not state or not state.get('ao_vivo'):
            return False
        state['selection'] = self._live_identity()
        if not state['selection']:
            self.cancelar()  # No exact selection ownership, no guessed return.
            return False
        state['live_saved'] = capture(state, log=log)
        state['admob_live'] = uuid.uuid4().hex
        self._live_receipt(state, 'waiting')
        uri = smart_ads.DATA_ANUNCIO + '?live_return=' + state['admob_live']
        if not smart_ads.tocar_anuncio(atividade, log, uri=uri):
            self.cancelar()
            return False
        threading.Thread(target=self.vigiar, args=(player, state),
                         name='volta-admob-live', daemon=True).start()
        return True

    def _vigiar_ao_vivo(self, player, state):
        """Dismissed != completed view. Failures/timeouts never count an ad."""
        monitor = xbmc.Monitor()
        deadline = time.monotonic() + 65.0
        event = None
        try:
            while not monitor.abortRequested() and self._live_current(state):
                event = self._live_receipt(state)
                if event == 'cancelled':
                    return
                terminal = event in ('dismissed', 'failed', 'closed')
                timed_out = time.monotonic() >= deadline
                # A timeout can recover content only once Kodi owns focus.
                # It is NEVER a synthetic SDK dismissal/completion signal.
                if (terminal or timed_out) and xbmc.getCondVisibility('System.HasFocus'):
                    event = event if terminal else 'timeout'
                    break
                if time.monotonic() >= deadline + 60.0:
                    self.cancelar()
                    return
                xbmc.sleep(100)
            if monitor.abortRequested() or not self._live_current(state):
                return
            saved = state['live_saved']
            route = saved.get('route') or state['caminho']
            if not route:
                self.cancelar()
                return
            current = ''
            try:
                current = player.getPlayingFile() or ''
            except Exception:
                pass
            if current and not self.mesmo_conteudo(current, _canal()):
                self.cancelar()
                return
            self._live_reopening = True
            try:
                player.stop()
                release = time.monotonic() + 6.0
                idle = 0
                while idle < 2 and time.monotonic() < release:
                    if not self._live_current(state) or monitor.abortRequested():
                        return
                    xbmc.sleep(100)
                    idle = 0 if player.isPlaying() else idle + 1
                if idle < 2 or not self._live_current(state):
                    return
                import selection_vast
                play_route = selection_vast.resume_route(route)
                # Consume BEFORE play, preserving existing anti-duplicate path.
                self.consumir(player)
                self._live_volta = {'selection': state['selection'],
                                    'event': event, 'route': route, 'play_route': play_route, 'path': state['caminho'],
                                    'channel': state.get('canal') or ''}
                self._live_receipt(state, 'cancelled')  # retire late SDK callbacks
                if self._live_identity() != state['selection'] or monitor.abortRequested():
                    return
                item = saved.get('item')
                if item is None:
                    import xbmcgui
                    item = xbmcgui.ListItem(path=route)
                for name in ('StartOffset', 'ResumeTime', 'TotalTime', 'StartPercent'):
                    item.setProperty(name, '0')
                # Same one-item fresh-open approach used by the existing live
                # return, retaining headers, resolver route and item properties.
                playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
                with selection_vast._identity():
                    if self._live_identity() != state['selection'] or monitor.abortRequested():
                        return
                    playlist.clear()
                    playlist.add(play_route, item)
                    player.play(playlist)
                    import ads_regra
                    if event == 'dismissed':
                        ads_regra.concluir_anuncio()  # real dismissal, NOT full-view proof
                    else:
                        ads_regra.cancelar_anuncio()
                self.log('[SmartAds] live AdMob terminal=%s; selected channel reopened' % event)
            finally:
                self._live_reopening = False
        except Exception as error:
            self.log('[SmartAds] live AdMob return failed: ' + type(error).__name__)
        finally:
            with self.lock:
                if self.pendente is state:
                    self.cancelar()
