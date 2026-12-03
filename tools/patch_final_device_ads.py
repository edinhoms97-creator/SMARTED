#!/usr/bin/env python3
"""Hash-pinned production -> only device-ad dispatch and VAST busy presentation.
Never touch profile seeds/provider migration, engine/tracking, native player/resources.
"""
import ast,difflib,hashlib,json,re,struct,zipfile
import patch_vip_stability as vip_guard
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
from patch_home_seed_delivery import seed_audit
from patch_vast_session_cleanup import strings

ROOT=Path(__file__).resolve().parent.parent
BASE_SHA='39b67dacdde8bab440ffae7e26d9a0a2007d25ae5140a5d0e012b4a129e9ae1a'
PREFIX='assets/addons/service.smarted.bootstrap/'
APP_ID='ca-app-pub-2066014755407744~5076693043'
OPEN_ID='ca-app-pub-2066014755407744/4214378379'
VIDEO_ID='ca-app-pub-2066014755407744/3572039686'
GATE='Lsmartedtv/full/DeviceAdGate;'

def sha(data):return hashlib.sha256(data).hexdigest()

def replace_once(source,old,new):
 if source.count(old)!=1:raise ValueError('Unexpected source contract: '+old[:100])
 return source.replace(old,new,1)

def smart(source):
 tree=ast.parse(source);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='motor_anuncio')
 lines=source.splitlines(True)
 new='''def motor_anuncio(agora=None):
    """One exclusive device route per Kodi run, shared by all interpreters."""
    import selection_vast
    with selection_vast._identity():
        window = selection_vast._window()
        key = 'smarted.ads.device.engine'
        cached = window.getProperty(key)
        if cached in (MOTOR_ADMOB, MOTOR_VAST):
            return (cached, 'dispositivo-fixo-sem-fallback')
        try:
            if _variante is not None and hasattr(_variante, 'classificar_dispositivo'):
                tipo = _variante.classificar_dispositivo()[0]
            else:
                tipo = _dispositivo_atual()
        except Exception:
            tipo = 'unknown'
        motor = MOTOR_ADMOB if tipo == 'mobile' else MOTOR_VAST
        window.setProperty(key, motor)
        return (motor, 'dispositivo-fixo-sem-fallback')
'''
 result=''.join(lines[:node.lineno-1])+new+''.join(lines[node.end_lineno:])
 # Enforce a one-function-only edit.
 def frozen(s):
  t=ast.parse(s);t.body=[n for n in t.body if not isinstance(n,ast.FunctionDef) or n.name!='motor_anuncio'];return ast.dump(t,include_attributes=False)
 assert frozen(result)==frozen(source)
 return result

def variant(source):
    """Only classification: Android hardware outranks generic Kodi UI labels."""
    early = '''        if marca_mob_nome and not _contem_marca(nome, ('realme tv', 'mi box', 'mibox', 'mi tv', 'mitv', 'mi stick', 'mistick')):
            return DISPOSITIVO_MOBILE, 'nome contem %r' % marca_mob_nome
'''
    result = replace_once(source, early, '')
    anchor = "    if not ignorar_kodi_ui and (_tela_proporcao_celular() or _condicao('System.HasTouchScreen')):\n"
    late = '''    # A generic Kodi label such as Tablet is not Android hardware evidence.
    # Inspect features, ROM characteristics and actual model/SoC BEFORE it.
    if not ignorar_kodi_ui:
'''+early+'\n'
    result = replace_once(result, anchor, late+anchor)
    # A box may literally have ro.product.model=Tablet. Generic form-factor
    # words must not cancel an independently recognized TV SoC/model token.
    result = replace_once(result,
        '        marca_mob = _contem_marca(resumo_hw, MARCAS_MOBILE)\n',
        "        marcas_mobile_hw = tuple(m for m in MARCAS_MOBILE if m not in ('tablet', 'phone', 'celular', 'smartphone'))\n        marca_mob = _contem_marca(resumo_hw, marcas_mobile_hw)\n")
    def frozen(text):
        tree=ast.parse(text)
        tree.body=[n for n in tree.body if not isinstance(n,ast.FunctionDef) or n.name!='classificar_dispositivo']
        return ast.dump(tree,include_attributes=False)
    assert frozen(source)==frozen(result), 'Unrelated classifier module code changed'
    compile(result,'<device-classification>','exec')
    return result


def selection(source):
 anchor='    _phase(token, \'request\')\n'
 return replace_once(source,anchor,"    if not smart_ads.usar_vast():\n        return  # Mobile uses the existing native AdMob monitor/return contract.\n"+anchor)

def live(source):
 anchor='def reproduzir_live(vast, anuncio, log=None, tempo_maximo=45, tocar=None, dormir=None):'
 result=replace_once(source,anchor,'from vast_ui import without_busy, busy_wait\n\n\n@without_busy()\n'+anchor)
 return replace_once(result,'    wait = dormir or _sleep\n','    wait = busy_wait(dormir or _sleep)\n')

def manifest(data):
 # Only enable SDK components required by EXPLICIT mobile activities. The
 # automatic MobileAdsInitProvider remains disabled on EVERY device.
 enabled={'smartedtv.full.AppOpenActivity','smartedtv.full.PreRollActivity','com.google.android.gms.ads.AdService','com.google.android.gms.ads.AdActivity'}
 output=bytearray(data);names=None;pos=struct.unpack_from('<H',data,2)[0];found=set()
 while pos<len(data):
  kind,header,size=struct.unpack_from('<HHI',data,pos)
  chunk=data[pos:pos+size]
  if kind==1:names=strings(chunk)
  if kind==0x102:
   start,step,count=struct.unpack_from('<HHH',chunk,24);start+=16
   attrs={}
   for i in range(count):
    off=start+i*step;ns,key,raw,sz,zero,typ,value=struct.unpack_from('<IIIHBBI',chunk,off)
    attrs[names[key]]=(off,typ,value)
   if 'name' in attrs:
    off,typ,value=attrs['name'];name=names[value] if typ==3 else ''
    if name in enabled:
     off,typ,value=attrs['enabled'];assert typ==0x12 and value==0
     struct.pack_into('<I',output,pos+off+16,0xffffffff);found.add(name)
    if name=='com.google.android.gms.ads.MobileAdsInitProvider':assert attrs['enabled'][2]==0
  pos+=size
 assert found==enabled
 assert APP_ID.encode() in data or APP_ID.encode('utf-16le') in data,'Shared application ID differs'
 return bytes(output)

def smali_preamble(source,method,instructions):
 pattern=r'(?m)(^\.method [^\n]* '+re.escape(method)+r'\n\s*\.locals (\d+)\n)'
 match=re.search(pattern,source);assert match,method
 assert int(match[2])>=1
 return source[:match.end()]+instructions+source[match.end():]

def patch_native(folder):
 folder=Path(folder)/'smartedtv/full';changes={}
 smartfile=folder/'SmartAds.smali';before=smartfile.read_text()
 assert OPEN_ID in before and VIDEO_ID in before,'Native unit IDs differ'
 result=smali_preamble(before,'init(Landroid/content/Context;)V','''
    invoke-static {}, Lsmartedtv/full/DeviceAdGate;->allowed()Z
    move-result v0
    if-nez v0, :smarted_mobile_init
    return-void
    :smarted_mobile_init
''')
 smartfile.write_text(result);changes['SmartAds.smali']=(before,result)
 adfile=folder/'AdTela.smali';before=adfile.read_text()
 anchor='    invoke-super {p0, p1}, Landroid/app/Activity;->onCreate(Landroid/os/Bundle;)V\n'
 after=anchor+'''
    invoke-static {p0}, Lsmartedtv/full/DeviceAdGate;->authorize(Landroid/content/Context;)Z
    move-result v0
    if-nez v0, :smarted_mobile_activity
    invoke-virtual {p0}, Landroid/app/Activity;->finish()V
    return-void
    :smarted_mobile_activity
'''
 result=replace_once(before,anchor,after);adfile.write_text(result);changes['AdTela.smali']=(before,result)
 for name in ('AppOpenActivity','PreRollActivity'):
  file=folder/(name+'.smali');before=file.read_text()
  result=smali_preamble(before,'carregar()V','''
    invoke-static {}, Lsmartedtv/full/DeviceAdGate;->allowed()Z
    move-result v0
    if-nez v0, :smarted_mobile_load
    return-void
    :smarted_mobile_load
''');file.write_text(result);changes[file.name]=(before,result)
 for name,(before,after) in vip_guard.native(folder.parent.parent).items():
  changes[name]=(changes[name][0] if name in changes else before,after)
 return changes

def java_source(variant):
 tree=ast.parse(variant)
 markers=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='MARCAS_TV' for t in n.targets))
 template=(ROOT/'android-build/device-final/DeviceAdGate.java').read_text()
 return template.replace('/* TV_MARKERS */',','.join(json.dumps(x) for x in markers))

BUSY_PATHS=tuple('assets/addons/'+skin+'/xml/DialogBusy.xml' for skin in ('skin.estuary','skin.smartedtv.classic','skin.novatv'))
BUSY_EMPTY='String.IsEmpty(Window(Home).Property(smarted.vast.busy.hidden))'

def busy_xml(source):
 anchor='<visible>!Window.IsActive(startup) + !Player.Caching</visible>'
 replacement='<visible>!Window.IsActive(startup) + !Player.Caching + '+BUSY_EMPTY+'</visible>'
 # Instant zero opacity during the ad overrides the existing normal fade-out;
 # when the property clears, all original spinner/fade behavior is restored.
 replacement+='\n\t\t\t<animation effect="fade" start="100" end="0" time="0" condition="!'+BUSY_EMPTY+'">Conditional</animation>'
 return replace_once(source,anchor,replacement)


def python_payload(z):
 payload={PREFIX+'smart_ads.py':smart(z.read(PREFIX+'smart_ads.py').decode()).encode(),PREFIX+'selection_vast.py':selection(z.read(PREFIX+'selection_vast.py').decode()).encode(),PREFIX+'vast_live.py':live(z.read(PREFIX+'vast_live.py').decode()).encode(),PREFIX+'vast_ui.py':(ROOT/'android-build/device-final/vast_ui.py').read_bytes(),PREFIX+'ads_admob.py':replace_once(z.read(PREFIX+'ads_admob.py').decode(),'ENABLED = False','ENABLED = True').replace('Only activate in a later,\nseparate validation stage after VAST approval and ad-format verification.', 'Enabled only for phones/tablets through the existing native bridge.\nThe SDK auto-init provider stays disabled; TV routes never call this bridge.').encode(),'AndroidManifest.xml':manifest(z.read('AndroidManifest.xml'))}
 payload[PREFIX+'smart_ads.py']=vip_guard.smart(payload[PREFIX+'smart_ads.py'].decode()).encode()
 payload[PREFIX+'selection_vast.py']=vip_guard.selection(payload[PREFIX+'selection_vast.py'].decode()).encode()
 welcome='assets/addons/script.smartedtv.welcome/default.py'
 payload[welcome]=vip_guard.welcome(z.read(welcome).decode()).encode()
 service='assets/addons/service.smarted.bootstrap/service.py'
 src=z.read(service).decode()
 src=replace_once(src,'def main():\n    monitor = xbmc.Monitor()\n','def _main(monitor):\n')
 src=replace_once(src,"if __name__ == '__main__':\n    main()","def main():\n    from runtime_hygiene import run\n    run(_main, xbmc.Monitor(), xbmcvfs.translatePath('special://profile'),\n        xbmcvfs.translatePath('special://temp'), log)\n\n\nif __name__ == '__main__':\n    main()")
 payload[service]=src.encode()
 payload[PREFIX+'runtime_hygiene.py']=(ROOT/'android-build/device-final/runtime_hygiene.py').read_bytes()
 payload[PREFIX+'variante.py']=variant(z.read(PREFIX+'variante.py').decode()).encode()
 payload.update({p:busy_xml(z.read(p).decode()).encode() for p in BUSY_PATHS})
 for p,data in payload.items():
  if p.endswith('.py'):compile(data,p,'exec')
 return payload

if __name__=='__main__':
 import sys
 mode,base,work=sys.argv[1:];work=Path(work);work.mkdir(parents=True,exist_ok=True)
 assert sha(Path(base).read_bytes())==BASE_SHA
 with zipfile.ZipFile(base) as z:
  if mode=='prepare':
   payload=python_payload(z)
   for p,data in payload.items():
    f=work/'payload'/p;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(data)
    if p in z.namelist() and p.endswith('.py'):(work/(Path(p).name+'.diff')).write_text(''.join(difflib.unified_diff(z.read(p).decode().splitlines(True),data.decode().splitlines(True))))
   (work/'DeviceAdGate.java').write_text(java_source(z.read(PREFIX+'variante.py').decode()))
   for name,(before,after) in patch_native(work/'smali').items():(work/(name+'.diff')).write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True))))
  elif mode=='package':
   payload={str(p.relative_to(work/'payload')):p.read_bytes() for p in (work/'payload').rglob('*') if p.is_file()}
   dex_name=(work/'native-dex-name.txt').read_text().strip()
   payload[dex_name]=(work/'patched.dex').read_bytes()
   with zipfile.ZipFile(work/'unsigned.apk','w') as out:
    out.comment=z.comment
    for info in z.infolist():
     if not SIGNATURE.match(info.filename):out.writestr(info,payload.pop(info.filename,z.read(info.filename)))
    for p,data in payload.items():out.writestr(p,data,compress_type=zipfile.ZIP_DEFLATED)
  elif mode=='audit':
   apk=work/'release/SMARTEDTV-universal.apk'
   with zipfile.ZipFile(apk) as out:
    a,b=inventory(z),inventory(out);changed=sorted(p for p in a.keys()|b.keys() if a.get(p)!=b.get(p))
    dex_name=(work/'native-dex-name.txt').read_text().strip()
    expected=set(python_payload(z))|{dex_name}
    # Busy XML visibility edits are added only after exact source inspection.
    expected|=set(json.loads((work/'busy-paths.json').read_text())) if (work/'busy-paths.json').exists() else set()
    assert set(changed)==expected,changed
    assert all(out.read(p)==data for p,data in python_payload(z).items())
    assert not seed_audit(out)['mismatches']
    report={'base_sha256':BASE_SHA,'apk_sha256':sha(apk.read_bytes()),'changed':changed,'added':sorted(b.keys()-a.keys()),'removed':sorted(a.keys()-b.keys()),'preserved_entries':sum(a.get(p)==b.get(p) for p in a),'profile_seed_files':2136,'seed_mismatches':0,'physical_device_tests':False,'engine_tracking_identical':all(a[PREFIX+p]==b[PREFIX+p] for p in ('ads_vast.py','ads_regra.py','ad_return.py','live_return.py')),'provider_migration_identical':all(a[PREFIX+p]==b[PREFIX+p] for p in ('selection-providers.json','selection-providers.zip')),'sdk_dex_identical':all(a[p]==b[p] for p in a if re.fullmatch(r'classes\d*\.dex',p) and p!=dex_name),'native_player_libraries_identical':all(a[p]==b[p] for p in a if p.startswith('lib/'))}
    assert all(report[k] for k in ('engine_tracking_identical','provider_migration_identical','sdk_dex_identical','native_player_libraries_identical'))
    (work/'release/preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('::notice title=Final device APK preservation::'+json.dumps(report))
