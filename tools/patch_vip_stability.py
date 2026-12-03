"""Narrow guards around the existing VIP store/validator; no second license system."""
import ast,re


def once(source,old,new):
    assert source.count(old)==1,old[:100]
    return source.replace(old,new,1)


def selection(source):
    imports='    import ads_vast as vast\n    from vast_live import reproduzir_live, _matches\n'
    source=once(source,imports,'')
    source=once(source,'        return  # Existing VIP exemption remains authoritative.\n','        return  # Existing VIP exemption remains authoritative.\n'+imports)
    source=once(source,'class Superseded(Exception):\n    pass\n','class Superseded(Exception):\n    pass\n\n\nclass VipActivated(Exception):\n    pass\n')
    anchor='        raise Superseded()\n\n\ndef _phase'
    source=once(source,anchor,"        raise Superseded()\n    import smart_ads\n    if smart_ads.vip_ativo():\n        raise VipActivated()\n\n\ndef _phase")
    anchor='        except Superseded:\n            pass\n'
    source=once(source,anchor,"        except VipActivated:\n            if current(token):\n                result.append(True)  # Release selected content, never an ad.\n"+anchor)
    return source


def smart(source):
    # Entry points are rechecked even if the opportunity was claimed pre-VIP.
    tree=ast.parse(source);lines=source.splitlines(True);edits=[]
    for name in ('tocar_anuncio','tocar_anuncio_de_video'):
        n=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)
        first=n.body[1] if isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str) else n.body[0]
        edits.append((first.lineno-1,"    if vip_ativo():\n        return False\n"))
    for at,text in sorted(edits,reverse=True):lines.insert(at,text)
    return ''.join(lines)


def method(source,signature,transform):
    pattern=r'(?ms)^\.method [^\n]* '+re.escape(signature)+r'\n.*?^\.end method'
    match=re.search(pattern,source);assert match,signature
    return source[:match.start()]+transform(match[0])+source[match.end():]


def vip_preamble(source,signature,context='p0'):
    def add(body):
        match=re.search(r'(?m)^    \.locals (\d+)\n',body);assert match and int(match[1])>=1
        code=f'''\n    invoke-static {{{context}}}, Lsmartedtv/full/SmartAds;->adsPermitidos(Landroid/content/Context;)Z
    move-result v0
    if-nez v0, :smarted_vip_entry_allowed
    return-void
    :smarted_vip_entry_allowed
'''
        return body[:match.end()]+code+body[match.end():]
    return method(source,signature,add)


def native(folder):
    from pathlib import Path
    folder=Path(folder)/'smartedtv/full';changes={}
    def edit(name,fn):
        file=folder/(name+'.smali');before=file.read_text();after=fn(before);assert after!=before
        file.write_text(after);changes[file.name]=(before,after)
    edit('SmartAds',lambda s:vip_preamble(s,'init(Landroid/content/Context;)V'))
    # Check license BEFORE initializing the mobile SDK, not only afterwards.
    def activity(s):
        anchor='    invoke-static {p0}, Lsmartedtv/full/DeviceAdGate;->authorize(Landroid/content/Context;)Z\n'
        return once(s,anchor,'''    invoke-static {p0}, Lsmartedtv/full/SmartAds;->adsPermitidos(Landroid/content/Context;)Z
    move-result v0
    if-nez v0, :smarted_vip_activity_allowed
    invoke-virtual {p0}, Landroid/app/Activity;->finish()V
    return-void
    :smarted_vip_activity_allowed
'''+anchor)
    edit('AdTela',activity)
    for name,sdk in (('AppOpenActivity','appopen/AppOpenAd'),('PreRollActivity','interstitial/InterstitialAd')):
        edit(name,lambda s:vip_preamble(s,'carregar()V'))
        def callback(s,name=name,sdk=sdk):
            def guard(body):
                m=re.search(r'(?m)^    \.locals (\d+)',body);assert m
                scratch='v'+m[1];body=body[:m.start(1)]+str(int(m[1])+1)+body[m.end(1):]
                call=re.search(r'(?m)^    invoke-virtual \{([^}]+)\}, Lcom/google/android/gms/ads/'+re.escape(sdk)+r';->show\(Landroid/app/Activity;\)V',body);assert call
                context=call[1].split(',')[-1].strip()
                code=f'''    invoke-static {{{context}}}, Lsmartedtv/full/SmartAds;->adsPermitidos(Landroid/content/Context;)Z
    move-result {scratch}
    if-nez {scratch}, :smarted_vip_show_allowed
    invoke-virtual {{{context}}}, Landroid/app/Activity;->finish()V
    return-void
    :smarted_vip_show_allowed
'''
                return body[:call.start()]+code+body[call.start():]
            return method(s,'onAdLoaded(Lcom/google/android/gms/ads/'+sdk+';)V',guard)
        edit(name+'$1',callback)
    def expiry(s):
        def exact(body):
            old='''    const-string v2, "expira"

    invoke-static {v3, v2}, Lsmartedtv/full/Licenca;->valor(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;

    move-result-object v2'''
            new='''    const-string v2, "expira_em"
    invoke-static {v3, v2}, Lsmartedtv/full/Licenca;->valor(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/String;->trim()Ljava/lang/String;
    move-result-object v2
    invoke-virtual {v2}, Ljava/lang/String;->length()I
    move-result v5
    if-nez v5, :smarted_exact_expiry
    const-string v2, "expira"
    invoke-static {v3, v2}, Lsmartedtv/full/Licenca;->valor(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2
    :smarted_exact_expiry
    const-string v5, "\\\\.\\\\d+Z$"
    const-string v6, "Z"
    invoke-virtual {v2, v5, v6}, Ljava/lang/String;->replaceAll(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v2'''
            return once(body,old,new)
        return method(s,'ativa(Landroid/content/Context;)Z',exact)
    edit('Licenca',expiry)
    return changes


def welcome(source):
    # Existing success path already stores the license and closes toward Home;
    # do not require the extra status-dialog OK after successful validation.
    anchor='            marcar_entrada_vista()\n        else:\n'
    return once(source,anchor,"            marcar_entrada_vista()\n            self._fechar_dialogo()\n            self._sair()\n            return\n        else:\n")
