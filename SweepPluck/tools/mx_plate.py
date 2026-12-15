from pathlib import Path
import re,json,hashlib,math
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'mx-plate'

def parse(text):
    tokens=re.findall(r'"(?:\\.|[^"\\])*"|[^\s()]+|[()]',text)
    stack=[]
    for t in tokens:
        if t=='(':
            a=[]
            if stack: stack[-1].append(a)
            stack.append(a)
        elif t==')':
            a=stack.pop()
            if not stack: return a
        else: stack[-1].append(t.strip('"'))

def nodes(a,key): return [n for n in a if isinstance(n,list) and n[0]==key]
def node(a,key): return nodes(a,key)[0]
def xy(a,key): return tuple(float(v) for v in node(a,key)[1:3])
def near(a,b): return math.dist(a,b)<0.00001

def main():
    source=ROOT/'SweepPluck.kicad_pcb'
    original=ROOT/'SweepPluck-plate.kicad_pcb'
    pcb=parse(source.read_text(encoding='utf-8'))
    plate=parse(original.read_text(encoding='utf-8'))
    switches=[]; mounts=[]
    for f in nodes(pcb,'footprint'):
        if f[1].endswith(':Universal_Reversible'):
            assert len(node(f,'at'))==3 or float(node(f,'at')[3])==0
            switches.append(xy(f,'at'))
        if f[1].endswith(':MountingHole_3.2mm'): mounts.append(xy(f,'at'))
    lines=[(xy(g,'start'),xy(g,'end')) for g in nodes(plate,'gr_line') if node(g,'layer')[1]=='Edge.Cuts']
    circles=[(xy(g,'center'), math.dist(xy(g,'center'),xy(g,'end'))) for g in nodes(plate,'gr_circle')]
    # Join every edge into a closed contour, accepting KiCad's 1 nm rounding.
    pending=lines[:]; loops=[]
    while pending:
        a,b=pending.pop(0); loop=[a,b]
        while not near(loop[-1],loop[0]):
            matches=[(i,q if near(p,loop[-1]) else p) for i,(p,q) in enumerate(pending) if near(p,loop[-1]) or near(q,loop[-1])]
            assert len(matches)==1, 'Open or branching outline'
            i,p=matches[0]; pending.pop(i); loop.append(p)
        loops.append(loop[:-1])
    cutouts=[]; outlines=[]
    for loop in loops:
        xs=[p[0] for p in loop]; ys=[p[1] for p in loop]
        if len(loop)==4 and abs(max(xs)-min(xs)-14)<1e-5 and abs(max(ys)-min(ys)-14)<1e-5:
            cutouts.append(((max(xs)+min(xs))/2,(max(ys)+min(ys))/2))
        else: outlines.append(loop)
    assert len(switches)==len(cutouts)==17
    assert all(sum(near(s,c) for c in cutouts)==1 for s in switches)
    assert len(outlines)==1 and len(mounts)==len(circles)==2
    assert all(sum(near(m,c) and abs(r-1.6)<1e-5 for c,r in circles)==1 for m in mounts)
    x0=min(p[0] for p in outlines[0]); y0=min(p[1] for p in outlines[0])
    width=max(p[0] for p in outlines[0])-x0; height=max(p[1] for p in outlines[0])-y0
    norm=lambda p:(round(p[0]-x0,6),round(p[1]-y0,6))
    OUT.mkdir(exist_ok=True)
    (OUT/'SweepPluck-MX-plate.kicad_pcb').write_text(original.read_text(encoding='utf-8').replace('(thickness 1.6)','(thickness 1.5)',1),encoding='utf-8')
    dxf=['0','SECTION','2','HEADER','9','$ACADVER','1','AC1015','9','$INSUNITS','70','4','0','ENDSEC','0','SECTION','2','ENTITIES']
    paths=[]
    for loop in loops:
        pts=[norm(p) for p in loop]
        dxf+=['0','LWPOLYLINE','100','AcDbEntity','8','CUT','100','AcDbPolyline','90',str(len(pts)),'70','1']
        for x,y in pts: dxf+=['10',str(x),'20',str(-y)]
        paths.append('<path d="M '+' L '.join(f'{x},{y}' for x,y in pts)+' Z"/>')
    for c,r in circles:
        x,y=norm(c)
        dxf+=['0','CIRCLE','100','AcDbEntity','8','CUT','100','AcDbCircle','10',str(x),'20',str(-y),'30','0','40',str(round(r,6))]
        paths.append(f'<circle cx="{x}" cy="{y}" r="{r:.6f}"/>')
    dxf+=['0','ENDSEC','0','EOF']
    (OUT/'SweepPluck-MX-plate.dxf').write_text('\n'.join(dxf)+'\n',encoding='ascii')
    (OUT/'SweepPluck-MX-plate.svg').write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}mm" height="{height}mm" viewBox="0 0 {width} {height}"><g fill="none" stroke="black" stroke-width="0.05">'+''.join(paths)+'</g></svg>',encoding='utf-8')
    report={'source_pcb_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'plate_thickness_mm':1.5,'bounds_mm':[width,height],'switch_holes':len(cutouts),'switch_hole_mm':[14,14],'mount_holes':len(circles),'mount_diameter_mm':3.2,'closed_contours':len(loops)+len(circles),'switch_centers_match_pcb':True,'mount_centers_match_pcb':True,'physical_fit_tested':False,'kicad_drc_run':False}
    (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))

if __name__=='__main__': main()
