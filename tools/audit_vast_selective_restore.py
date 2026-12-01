#!/usr/bin/env python3
"""Read-only exact history comparison, including both explicitly rejected APKs."""
import ast,difflib,hashlib,json,sys,zipfile
from pathlib import Path
from apk_preservation import inventory
from patch_vast_restore_stability import compare,PREFIX
base,bad97,bad72,candidate,folder=map(Path,sys.argv[1:]);folder.mkdir(parents=True,exist_ok=True)
for p,digest in [(bad97,'95fe765af584c353efea064c4af90785c671eef76d9ec574c2c4e80e90bbc648'),(bad72,'edf5d56549df925912f1be8db96be72b756556587082b9f61c7541875888c2fd')]:
    if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise ValueError('Wrong historical binary '+str(p))
report={'candidate':compare(base,candidate),'history':{}}
with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as c:
    old,new=inventory(a),inventory(c)
    for label,path in [('97e16a6a070ad9c704c560ef084d8445023cdadd',bad97),('72d94d16a90164403603739899016350ed1a367e',bad72)]:
        with zipfile.ZipFile(path) as b:
            previous=inventory(b);changes=sorted(k for k in previous.keys()|new.keys() if previous.get(k)!=new.get(k));functions={}
            for n in ('smart_ads.py','ads_vast.py','vast_live.py'):
                before=b.read(PREFIX+n).decode();after=c.read(PREFIX+n).decode()
                definitions=lambda s:{n.name:ast.dump(n) for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef)}
                x,y=definitions(before),definitions(after);functions[n]=sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
                (folder/(label[:7]+'-'+n+'.diff')).write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile=label+'/'+n,tofile='restored/'+n)))
            report['history'][label]={'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'changed_entries_vs_candidate':changes,'changed_functions_vs_candidate':functions}
report['reference_limits']='b9cf4f1 is the recorded user-confirmed working-ad reference, not a retrospective claim of physical/native VOD+live certification. cd79319 live-only return retained with prior native return evidence. Actual validation of this restored candidate is separately reported.'
(folder/'history-comparison.json').write_text(json.dumps(report,indent=2)+'\n');print('::notice title=Selective rollback history audit::'+json.dumps(report))
