#!/usr/bin/env python3
"""One correction over the latest published APK: real Android release/focus receipt."""
import difflib,json,re,sys,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
from patch_live_admob_dropbox import once,sha,smali_method

BASE_TAG='smartedtv-live-admob-dropbox-2'
BASE_SHA='3db6909e74d243c912633bbd9a29d2b0e43955c24d45603482ff5a4e60c1a6b0'
PREFIX='assets/addons/service.smarted.bootstrap/'
PATH=PREFIX+'ad_return.py'


def transform(source):
 source=once(source,"            if data.get('token') == token:\n                return data.get('event')", """            if data.get('token') == token:
                event = data.get('event')
                if event in ('dismissed', 'failed', 'closed') and not data.get('ready'):
                    return 'releasing'  # SDK terminal alone does not release the host.
                return event""")
 source=once(source,"(state and state.get('admob_live') and self._live_current(state)\n                     and not xbmc.getCondVisibility('System.HasFocus')))","(state and state.get('admob_live') and self._live_current(state)))")
 source=once(source,'        deadline = time.monotonic() + 65.0','        deadline = time.monotonic() + getattr(self, \'VIGIA_MAXIMO\', VIGIA_MAXIMO)')
 source=once(source,"""                timed_out = time.monotonic() >= deadline
                # A timeout can recover content only once Kodi owns focus.
                # It is NEVER a synthetic SDK dismissal/completion signal.
                if (terminal or timed_out) and xbmc.getCondVisibility('System.HasFocus'):
                    event = event if terminal else 'timeout'
                    break
                if time.monotonic() >= deadline + 60.0:
                    self.cancelar()
                    return""", """                # ready is emitted only after native host destruction AND
                # Main.onResume + Activity.hasWindowFocus. Never infer it from
                # System.HasFocus (unsupported by Kodi) or an elapsed duration.
                if terminal:
                    break
                if time.monotonic() >= deadline:
                    import selection_vast
                    with selection_vast._identity():
                        if self._live_current(state):
                            import ads_regra
                            ads_regra.cancelar_anuncio()
                            self.cancelar()
                    self.log('[SmartAds] live AdMob receipt timeout; no synthetic completion or unsafe play')
                    return""")
 compile(source,'ad_return.py','exec')
 return source


def patch_native(folder):
 p=Path(folder)/'smartedtv/full/AdTela.smali';before=p.read_text()
 def destroy(body):
  m=re.search(r'(?m)^    \.locals (\d+)\n',body);v='v'+m[1]
  body=body[:m.start(1)]+str(int(m[1])+1)+body[m.end(1):]
  anchor='    invoke-super {p0}, Landroid/app/Activity;->onDestroy()V\n'
  return once(body,anchor,anchor+f'\n    const-string {v}, "released"\n    invoke-static {{p0, {v}}}, Lsmartedtv/full/AdMobLiveResult;->emit(Landroid/app/Activity;Ljava/lang/String;)V\n')
 after=smali_method(before,'onDestroy()V',destroy);p.write_text(after)
 return {'AdTela.smali':(before,after)}


if __name__=='__main__':
 mode,base,work=sys.argv[1:];w=Path(work);w.mkdir(parents=True,exist_ok=True)
 assert sha(Path(base).read_bytes())==BASE_SHA
 with zipfile.ZipFile(base) as z:
  if mode=='prepare':
   before=z.read(PATH).decode();after=transform(before)
   p=w/'payload'/PATH;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(after)
   changes={'ad_return.py':(before,after),**patch_native(w/'smali')}
   for n,(a,b) in changes.items():(w/(n+'.diff')).write_text(''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='base/'+n,tofile='final/'+n)))
  elif mode=='package':
   payload={PATH:(w/'payload'/PATH).read_bytes(),(w/'native-dex-name.txt').read_text().strip():(w/'patched.dex').read_bytes()}
   with zipfile.ZipFile(w/'unsigned.apk','w') as out:
    out.comment=z.comment
    for info in z.infolist():
     if not SIGNATURE.match(info.filename):out.writestr(info,payload.pop(info.filename,z.read(info.filename)))
    assert not payload
  elif mode=='audit':
   with zipfile.ZipFile(w/'release/SMARTEDTV-universal.apk') as out:
    a,b=inventory(z),inventory(out);changed=sorted(p for p in a.keys()|b.keys() if a.get(p)!=b.get(p))
    assert changed==sorted([PATH,(w/'native-dex-name.txt').read_text().strip()]),changed
    assert out.read(PATH)==transform(z.read(PATH).decode()).encode()
    report={'base_sha256':BASE_SHA,'apk_sha256':sha((w/'release/SMARTEDTV-universal.apk').read_bytes()),'changed':changed,'removed':sorted(a.keys()-b.keys()),'preserved_entries':sum(a.get(p)==b.get(p) for p in a),'physical_device_tests':False}
    assert not report['removed']
    (w/'release/preservation.json').write_text(json.dumps(report,indent=2))
    print('::notice title=Live dismissal preservation::'+json.dumps(report))
