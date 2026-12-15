from pathlib import Path
import subprocess,json
root=Path(__file__).resolve().parents[1];out=root/'socket-mcu-case';profiles=root/'folding-case/bambu-profiles'
exe=r'D:\Program Files\Bambu Studio\bambu-studio.exe'
args=[exe,'--debug','2','--load-settings',str(profiles/'machine.json')+';'+str(profiles/'process.json'),'--load-filaments',str(profiles/'filament.json'),'--curr-bed-type','Textured PEI Plate','--slice','0','--export-3mf',str(out/'SweepPluck_socket_MCU_P2S_project.3mf'),str(out/'SweepPluck_socket_MCU_P2S.3mf')]
r=subprocess.run(args,cwd=out,capture_output=True,text=True,encoding='utf-8',errors='replace');(out/'slicer.log').write_text(r.stdout+'\n'+r.stderr,encoding='utf-8');print('exit',r.returncode);print((r.stdout+'\n'+r.stderr)[-4000:])
