from pathlib import Path
import os,json,subprocess
root=Path.cwd()
profiles=[Path(os.environ['APPDATA'])/'BambuStudio/system/BBL',Path('D:/Program Files/Bambu Studio/resources/profiles/BBL')]
out=root/'folding-case/bambu-profiles';out.mkdir(exist_ok=True)
def resolve(kind,name,seen=None):
    p=next((r/kind/(name+'.json') for r in profiles if (r/kind/(name+'.json')).exists()),None)
    if p is None: raise FileNotFoundError((kind,name))
    data=json.loads(p.read_text(encoding='utf-8'))
    base=resolve(kind,data['inherits']) if data.get('inherits') else {}
    base.update(data);base.pop('inherits',None)
    return base
settings={}
for kind,name in [('machine','Bambu Lab P2S 0.4 nozzle'),('process','0.20mm Standard @BBL P2S'),('filament','Bambu PLA Basic @BBL P2S')]:
    data=resolve(kind,name)
    p=out/(kind+'.json');p.write_text(json.dumps(data,indent=2),encoding='utf-8');settings[kind]=p
args=[r'D:\Program Files\Bambu Studio\bambu-studio.exe','--debug','3','--load-settings',str(settings['machine'])+';'+str(settings['process']),'--load-filaments',str(settings['filament']),'--curr-bed-type','Textured PEI Plate','--export-3mf',str(root/'folding-case/SweepPluck_folding_case_P2S_project.3mf'),str(root/'folding-case/SweepPluck_folding_case_P2S.3mf')]
p=subprocess.run(args,capture_output=True,text=True)
print('exit:',p.returncode,'output:',p.stdout[-2000:],p.stderr[-1000:])
print('project_exists:',(root/'folding-case/SweepPluck_folding_case_P2S_project.3mf').exists())
