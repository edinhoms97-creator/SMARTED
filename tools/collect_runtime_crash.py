#!/usr/bin/env python3
"""Read-only ADB diagnostics for the affected device; never clears/stops/launches.
Review/redact local logs before sharing. No VIP, settings or credentials pulled.
"""
import argparse,json,subprocess,time
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--serial',help='already-authorized adb device serial')
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=False)
    adb=['adb']+(['-s',args.serial] if args.serial else [])
    commands={
        'devices':['devices','-l'],
        'android-version':['shell','getprop','ro.build.version.sdk'],
        'abis':['shell','getprop','ro.product.cpu.abilist'],
        'package':['shell','dumpsys','package','smartedtv.full'],
        'exit-info':['shell','dumpsys','activity','exit-info','smartedtv.full'],
        'crash':['logcat','-b','crash','-d','-t','2000','-v','threadtime'],
        'main':['logcat','-b','main','-d','-t','3000','-v','threadtime'],
        'process':['shell','pidof','smartedtv.full'],
    }
    results={}
    for name,command in commands.items():
        try:
            result=subprocess.run(adb+command,capture_output=True,text=True,errors='replace',timeout=25)
            (out/(name+'.txt')).write_text(result.stdout+'\nSTDERR\n'+result.stderr)
            results[name]={'exit_code':result.returncode}
        except (OSError,subprocess.TimeoutExpired) as error:results[name]={'error':type(error).__name__}
    # Fixed app-owned diagnostic paths only. Never enumerate/pull userdata wholesale.
    base='/sdcard/Android/data/smartedtv.full/files/.kodi/'
    for name,remote in [('kodi.log',base+'temp/kodi.log'),('kodi.old.log',base+'temp/kodi.old.log'),('runtime-session.json',base+'userdata/smarted-runtime/session.json')]:
        try:
            result=subprocess.run(adb+['pull',remote,str(out/name)],capture_output=True,text=True,timeout=25)
            results[name]={'exit_code':result.returncode,'message':result.stderr[-1000:]}
        except (OSError,subprocess.TimeoutExpired) as error:results[name]={'error':type(error).__name__}
    (out/'collection.json').write_text(json.dumps({'collected_at_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'read_only':True,'physical_device_diagnosis_confirmed':False,'results':results},indent=2))
    print('Read-only collection saved locally. Review/redact logs before sharing:',out)

if __name__=='__main__':main()
