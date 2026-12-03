#!/usr/bin/env python3
"""Only live AdMob return and three Welcome APK actions on published functional APK."""
import ast,difflib,hashlib,json,re,sys,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory

ROOT=Path(__file__).resolve().parent.parent
PREFIX='assets/addons/service.smarted.bootstrap/'
WELCOME='assets/addons/script.smartedtv.welcome/default.py'
BASE_SHA='6feba1adaa869cc6fc9696629d0bc3b5f97205f8f4d7e318164a416a52812e73'
BASE_TAG='smartedtv-final-device-ads-1'
NATIVE_METHODS={'AdTela':{'onCreate(Landroid/os/Bundle;)V','fechar(Ljava/lang/String;)V','onDestroy()V'},
 'PreRollActivity$1':{'onAdLoaded(Lcom/google/android/gms/ads/interstitial/InterstitialAd;)V','onAdFailedToLoad(Lcom/google/android/gms/ads/LoadAdError;)V'},
 'PreRollActivity$1$1':{'onAdShowedFullScreenContent()V','onAdDismissedFullScreenContent()V','onAdFailedToShowFullScreenContent(Lcom/google/android/gms/ads/AdError;)V'},
 'AtualizaActivity':{'onCreate(Landroid/os/Bundle;)V'}}


def sha(data):return hashlib.sha256(data).hexdigest()

def once(source,old,new):
 assert source.count(old)==1,old[:120]
 return source.replace(old,new,1)


def transform(name,source):
 if name=='smart_ads.py':
  source=once(source,'        disparou = abrir_anuncio(atividade, log)\n        if not disparou:', '''        if retomada and retomada.guardado() and retomada.guardado().get('ao_vivo'):
            return retomada.disparar_ao_vivo(self, atividade, log)
        disparou = abrir_anuncio(atividade, log)
        if not disparou:''')
  source=once(source,'    def onPlayBackStopped(self):\n        if self._em_vast:', '''    def onPlayBackStopped(self):
        if not usar_vast():
            retorno = self._retomada()
            if retorno and retorno.live_stop_owned():
                return
        if self._em_vast:''')
  source=once(source,'            retomada = self._retomada()\n            canal =','''            retomada = self._retomada()
            if retomada:
                pending = retomada.guardado()
                owner = pending if pending and pending.get('admob_live') else getattr(retomada, '_live_volta', None)
                if owner and owner['selection'] != retomada._live_identity():
                    # A real manual selection, even of the identical channel,
                    # starts the existing normal content/session lifecycle.
                    self._limpar_retomada()
                    retomada._live_volta = None
                    retomada.volta = None
                    pending = None
                if pending and pending.get('admob_live'):
                    return  # Never run image-recovery behind the native ad.
            canal =''')
  anchor="                if self.log:\n                    self.log('[SmartAds] volta do anuncio: sem novo pre-roll')"
  # Only this existing return branch, not VOD or VAST bookkeeping elsewhere.
  start=source.index('            if retomada and retomada.e_volta(caminho, canal):')
  end=source.index(anchor,start)
  block=source[start:end]
  block=once(block,'                    ads_regra.concluir_anuncio()','''                    # Live terminal bookkeeping belongs to its correlated worker
                    # under the existing selection lock, never a late AV callback.
                    if not getattr(retomada, '_live_volta', None):
                        ads_regra.concluir_anuncio()''')
  source=source[:start]+block+source[end:]
 elif name=='ad_return.py':
  anchor='        inicio = time.monotonic()\n        limite = inicio + getattr(self,'
  source=once(source,anchor,"        if estado.get('admob_live'):\n            return self._vigiar_ao_vivo(player, estado)\n"+anchor)
  source=once(source,'    def cancelar(self):\n        with self.lock:\n            self.pendente = None', '''    def cancelar(self):
        with self.lock:
            if self.pendente and self.pendente.get('admob_live'):
                self._live_receipt(self.pendente, 'cancelled')
            self.pendente = None''')
  anchor='        with self.lock:\n            volta = self.volta\n'
  source=once(source,anchor,"        live_return = getattr(self, '_live_volta', None)\n        if self.live_return_event():\n            return True\n        if live_return:\n            self.volta = None  # New manual selection, even the identical URL.\n"+anchor)
  source=source.rstrip()+'\n\n'+(ROOT/'android-build/live-admob-dropbox/retomada_methods.py.inc').read_text()+'\n'
 elif name=='welcome.py':
  tree=ast.parse(source);lines=source.splitlines(True);edits=[]
  for method,action in [('_compartilhar','compartilhar'),('_baixar_apk','baixar'),('_atualizar','atualizar')]:
   node=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==method)
   text=f'''    def {method}(self):
        from welcome_dropbox import {action}
        return {action}()
'''
   edits.append((node.lineno-1,node.end_lineno,text))
  for start,end,text in sorted(edits,reverse=True):lines[start:end]=[text]
  source=''.join(lines)
  source=once(source,'        elif control_id == 121:\n            self._abrir_dropbox()','        elif control_id == 121:\n            self._compartilhar()')
 else:raise ValueError(name)
 compile(source,name,'exec');return source


def payload(z):
 result={PREFIX+n:transform(n,z.read(PREFIX+n).decode()).encode() for n in ('smart_ads.py','ad_return.py')}
 result[WELCOME]=transform('welcome.py',z.read(WELCOME).decode()).encode()
 result[PREFIX+'welcome_dropbox.py']=(ROOT/'android-build/live-admob-dropbox/welcome_dropbox.py').read_bytes()
 return result


def smali_method(source,signature,fn):
 pattern=r'(?ms)^\.method [^\n]* '+re.escape(signature)+r'\n.*?^\.end method'
 match=re.search(pattern,source);assert match,signature
 return source[:match.start()]+fn(match[0])+source[match.end():]


def emit(source,signature,activity,event):
 def fn(body):
  # Add a scratch local without shifting parameter registers referenced as pN.
  m=re.search(r'(?m)^    \.locals (\d+)\n',body);assert m
  scratch='v'+m[1];body=body[:m.start(1)]+str(int(m[1])+1)+body[m.end(1):]
  # For callbacks, insert after the existing iget chain obtaining activity v0.
  if activity=='v0':
   a=re.search(r'(?m)^    iget-object v0, v0, Lsmartedtv/full/PreRollActivity\$1;->this\$0:Lsmartedtv/full/PreRollActivity;\n',body);assert a
   at=a.end()
  else:
   at=body.index('\n',body.index('.locals '))+1
  code=f'''\n    const-string {scratch}, "{event}"
    invoke-static {{{activity}, {scratch}}}, Lsmartedtv/full/AdMobLiveResult;->emit(Landroid/app/Activity;Ljava/lang/String;)V
'''
  return body[:at]+code+body[at:]
 return smali_method(source,signature,fn)


def patch_native(folder):
 root=Path(folder)/'smartedtv/full';changes={}
 def edit(name,fn):
  p=root/(name+'.smali');a=p.read_text();b=fn(a);assert a!=b; p.write_text(b);changes[p.name]=(a,b)
 def base(s):
  s=emit(s,'onDestroy()V','p0','closed')
  s=emit(s,'fechar(Ljava/lang/String;)V','p0','closed')
  def create(body):
   anchor='    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V\n'
   return once(body,anchor,anchor+'''\n    const-string v0, "started"
    invoke-static {p0, v0}, Lsmartedtv/full/AdMobLiveResult;->emit(Landroid/app/Activity;Ljava/lang/String;)V
''')
  return smali_method(s,'onCreate(Landroid/os/Bundle;)V',create)
 edit('AdTela',base)
 def loaded(s):
  # onAdFailedToLoad already owns activity v0 immediately before diagnostic.
  def fail(body):
   m=re.search(r'(?m)^    iget-object (v\d+), p0, Lsmartedtv/full/PreRollActivity\$1;->this\$0:Lsmartedtv/full/PreRollActivity;\n',body);assert m
   local=re.search(r'\.locals (\d+)',body);scratch='v'+local[1];body=body[:local.start(1)]+str(int(local[1])+1)+body[local.end(1):]
   m=re.search(r'(?m)^    iget-object (v\d+), p0, Lsmartedtv/full/PreRollActivity\$1;->this\$0:Lsmartedtv/full/PreRollActivity;\n',body)
   return body[:m.end()]+f'\n    const-string {scratch}, "failed"\n    invoke-static {{{m[1]}, {scratch}}}, Lsmartedtv/full/AdMobLiveResult;->emit(Landroid/app/Activity;Ljava/lang/String;)V\n'+body[m.end():]
  s=smali_method(s,'onAdFailedToLoad(Lcom/google/android/gms/ads/LoadAdError;)V',fail)
  def show(body):
   m=re.search(r'(?m)^    \.locals (\d+)\n',body);scratch='v'+m[1];body=body[:m.start(1)]+str(int(m[1])+1)+body[m.end(1):]
   m=re.search(r'(?m)^    invoke-virtual \{([^}]+)\}, Lcom/google/android/gms/ads/interstitial/InterstitialAd;->show\(Landroid/app/Activity;\)V',body);assert m
   ctx=m[1].split(',')[-1].strip()
   code=f'''    invoke-static {{{ctx}}}, Lsmartedtv/full/AdMobLiveResult;->allowShow(Landroid/app/Activity;)Z
    move-result {scratch}
    if-nez {scratch}, :smarted_live_show_allowed
    invoke-virtual {{{ctx}}}, Landroid/app/Activity;->finish()V
    return-void
    :smarted_live_show_allowed
'''
   return body[:m.start()]+code+body[m.start():]
  return smali_method(s,'onAdLoaded(Lcom/google/android/gms/ads/interstitial/InterstitialAd;)V',show)
 edit('PreRollActivity$1',loaded)
 def callback(s):
  for signature,event in [('onAdShowedFullScreenContent()V','shown'),('onAdDismissedFullScreenContent()V','dismissed'),('onAdFailedToShowFullScreenContent(Lcom/google/android/gms/ads/AdError;)V','failed')]:s=emit(s,signature,'v0',event)
  return s
 edit('PreRollActivity$1$1',callback)
 def updater(s):
  def create(body):
   body=re.sub(r'(?m)^(    \.locals )0$',r'\g<1>1',body)
   anchor='    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V\n'
   return once(body,anchor,anchor+'''\n    invoke-static {p0}, Lsmartedtv/full/DropboxUpdate;->handle(Landroid/app/Activity;)Z
    move-result v0
    if-eqz v0, :smarted_original_update
    return-void
    :smarted_original_update
''')
  return smali_method(s,'onCreate(Landroid/os/Bundle;)V',create)
 edit('AtualizaActivity',updater)
 return changes


if __name__=='__main__':
 mode,base,work=sys.argv[1:];w=Path(work);w.mkdir(parents=True,exist_ok=True)
 assert sha(Path(base).read_bytes())==BASE_SHA
 with zipfile.ZipFile(base) as z:
  if mode=='prepare':
   for path,data in payload(z).items():
    p=w/'payload'/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
    if path in z.namelist():(w/(Path(path).name+'.diff')).write_text(''.join(difflib.unified_diff(z.read(path).decode().splitlines(True),data.decode().splitlines(True))))
   for name,(before,after) in patch_native(w/'smali').items():(w/(name+'.diff')).write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True))))
  elif mode=='package':
   p={str(f.relative_to(w/'payload')):f.read_bytes() for f in (w/'payload').rglob('*') if f.is_file()}
   p[(w/'native-dex-name.txt').read_text().strip()]=(w/'patched.dex').read_bytes()
   with zipfile.ZipFile(w/'unsigned.apk','w') as out:
    out.comment=z.comment
    for info in z.infolist():
     if not SIGNATURE.match(info.filename):out.writestr(info,p.pop(info.filename,z.read(info.filename)))
    for name,data in p.items():out.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED)
  elif mode=='audit':
   with zipfile.ZipFile(w/'release/SMARTEDTV-universal.apk') as out:
    a,b=inventory(z),inventory(out);changed=sorted(p for p in a.keys()|b.keys() if a.get(p)!=b.get(p));expected=set(payload(z))|{(w/'native-dex-name.txt').read_text().strip()}
    assert set(changed)==expected,changed
    assert all(out.read(p)==d for p,d in payload(z).items())
    report={'base_sha256':BASE_SHA,'apk_sha256':sha((w/'release/SMARTEDTV-universal.apk').read_bytes()),'changed':changed,'removed':sorted(a.keys()-b.keys()),'preserved_entries':sum(a.get(p)==b.get(p) for p in a),'physical_device_tests':False}
    assert not report['removed']
    (w/'release/preservation.json').write_text(json.dumps(report,indent=2))
    print('::notice title=Live AdMob Dropbox preservation::'+json.dumps(report))
