"""PCB-derived open trays with bolt-clamped folding rear feet; millimetres."""
from pathlib import Path
import hashlib, json, math, zipfile
import xml.etree.ElementTree as ET
import numpy as np
import trimesh as tm
from shapely.geometry import box, Point, Polygon, LineString
from mx_plate import parse, nodes, node, xy

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'folding-case'
CLEAR,WALL,FLOOR,SEAT,HEIGHT=.30,2.4,2.,8.,9.2
HINGE_Z,LEG_LENGTH,LEG_THICKNESS=5.,24.,4.
DEPLOY_DEG=125.

def extrude(p,h,z=0):
    m=tm.creation.extrude_polygon(p,h,engine='earcut'); m.apply_translation([0,0,z]); return m

def cyl(x,y,r,z,h): return extrude(Point(x,y).buffer(r,quad_segs=24),h,z)
def union(parts): return tm.boolean.union(parts,engine='manifold')
def subtract(a,parts): return tm.boolean.difference([a]+parts,engine='manifold')
def intersection(a,b):
    c=tm.boolean.intersection([a,b],engine='manifold')
    return abs(float(c.volume)) if len(c.faces) else 0.
def norm(m):
    m=m.copy(); m.apply_translation(-m.bounds[0]); return m

def axis_x(poly,x,length):
    m=extrude(poly,length)
    # Local U,V,Z map to world Y,Z,X; cyclic mapping preserves normals.
    mat=np.array([[0,0,1,x],[1,0,0,0],[0,1,0,0],[0,0,0,1]],float)
    m.apply_transform(mat); return m

def write3mf(path,parts):
    ns='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
    ET.register_namespace('',ns)
    root=ET.Element('{'+ns+'}model',unit='millimeter',attrib={'xml:lang':'en-US'})
    res=ET.SubElement(root,'resources'); build=ET.SubElement(root,'build')
    footprints=[]
    for i,(name,m,x,y) in enumerate(parts,1):
        m=norm(m)
        assert x>=0 and y>=0 and x+m.extents[0]<=246 and y+m.extents[1]<=246
        footprint=box(x,y,x+m.extents[0],y+m.extents[1])
        assert all(not footprint.intersects(p) for p in footprints)
        footprints.append(footprint)
        obj=ET.SubElement(res,'object',id=str(i),type='model',name=name)
        mesh=ET.SubElement(obj,'mesh'); vs=ET.SubElement(mesh,'vertices'); ts=ET.SubElement(mesh,'triangles')
        for v in m.vertices: ET.SubElement(vs,'vertex',**dict(zip(('x','y','z'),(f'{a:.6f}' for a in v))))
        for f in m.faces: ET.SubElement(ts,'triangle',**dict(zip(('v1','v2','v3'),map(str,f))))
        ET.SubElement(build,'item',objectid=str(i),transform=f'1 0 0 0 1 0 0 0 1 {x} {y} 0')
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',ET.tostring(root,encoding='utf-8',xml_declaration=True))
    loaded=tm.load(path,force='scene')
    assert len(loaded.geometry)==len(parts)
    assert np.all(loaded.bounds[0]>=-1e-6) and np.all(loaded.bounds[1]<256)
    assert all(m.is_watertight for m in loaded.geometry.values())

def main():
    OUT.mkdir(exist_ok=True)
    src=ROOT/'SweepPluck.kicad_pcb'; pcb=parse(src.read_text(encoding='utf-8'))
    edges=[g for g in nodes(pcb,'gr_line') if node(g,'layer')[1]=='Edge.Cuts']
    coords=np.array([xy(e,k) for e in edges for k in ('start','end')])
    origin=coords.min(axis=0); W,H=coords.max(axis=0)-origin
    assert np.allclose([W,H],[95.25,80])
    def pos(f):
        x,y=np.array(xy(f,'at'))-origin
        return x,H-y
    fps={node(f,'property')[2]:f for f in nodes(pcb,'footprint')}
    holes=[pos(f) for f in nodes(pcb,'footprint') if f[1].endswith(':MountingHole_3.2mm')]
    assert len(holes)==2
    keys=[pos(f) for f in nodes(pcb,'footprint') if f[1].endswith(':Universal_Reversible')]
    inner=box(-CLEAR,-CLEAR,W+CLEAR,H+CLEAR)
    outer=box(-2.7+3.2,-2.7+3.2,W+2.7-3.2,H+2.7-3.2).buffer(3.2,quad_segs=24)
    parts=[extrude(outer,FLOOR),extrude(outer.difference(inner),HEIGHT-FLOOR,FLOOR)]
    parts += [cyl(x,y,3.2,FLOOR-.1,SEAT-FLOOR+.1) for x,y in holes]
    hy=H-10
    # Two circular external bosses merge into the existing walls and floor.
    disc=Point(hy,HINGE_Z).buffer(5,quad_segs=32).union(box(hy-5,0,hy+5,HINGE_Z))
    parts += [axis_x(disc,-7.7,7.6),axis_x(disc,W+.1,7.6)]
    shell=union(parts)
    jackx=pos(fps['J1'])[0]
    cuts=[extrude(box(-8,-3,1,26),20,3.5),extrude(box(jackx-8,-8,jackx+8,1),20,3.5)]
    cuts += [cyl(x,y,1.3,2.5,10) for x,y in holes]
    bore=Point(hy,HINGE_Z).buffer(1.7,quad_segs=24)
    cuts += [axis_x(bore,-13,17),axis_x(bore,W-4,17)]
    shell=subtract(shell,cuts)
    reflect=np.eye(4); reflect[0,0]=-1; reflect[0,3]=W
    right=shell.copy(); right.apply_transform(reflect)
    # Both feet use the same part, printed flat with its bolt bore vertical.
    legpoly=LineString([(0,0),(LEG_LENGTH,0)]).buffer(3.5,quad_segs=24).union(Point(0,0).buffer(5,quad_segs=32))
    legpoly=legpoly.difference(Point(0,0).buffer(1.7,quad_segs=24))
    legprint=extrude(legpoly,LEG_THICKNESS)
    def placed_leg(side,angle):
        m=legprint.copy()
        # u along forward direction (-Y), v along +Z, thickness along +/-X.
        mat=np.array([[0,0,-side, -8.1 if side==1 else W+8.1],[-1,0,0,hy],[0,1,0,HINGE_Z],[0,0,0,1]],float)
        m.apply_transform(mat)
        # Positive rotation about X deploys a forward-pointing foot downward.
        m.apply_transform(tm.transformations.rotation_matrix(math.radians(angle),[1,0,0],point=[0,hy,HINGE_Z]))
        return m
    max_collision=0.
    for angle in np.linspace(0,135,28):
        for side in (1,-1): max_collision=max(max_collision,intersection(shell,placed_leg(side,angle)))
    assert max_collision<.001
    # With a 1 mm front pad, solve the tangent contact for the rounded foot end.
    a=math.radians(DEPLOY_DEG)
    tip_y=hy-LEG_LENGTH*math.cos(a); tip_z=HINGE_Z-LEG_LENGTH*math.sin(a)
    lo,hi=0.,math.radians(35)
    for _ in range(60):
        mid=(lo+hi)/2
        v=(tip_y+2.7)*math.sin(mid)+(tip_z+1)*math.cos(mid)-3.5
        if v<0: lo=mid
        else: hi=mid
    tilt=(lo+hi)/2
    # Check PCB clearance: horizontal hinge bore stays below PCB underside.
    assert HINGE_Z+1.7 < SEAT
    # Flat-top 5.5 mm AF nut envelope: floor <= nut <= PCB underside.
    assert FLOOR < HINGE_Z-2.75 and HINGE_Z+2.75 < SEAT
    models={'left_tray':shell,'right_tray':right,'folding_foot_print_4':legprint}
    coupon=union([extrude(box(-9,-9,9,9),2),cyl(0,0,3.2,1.9,6.1)])
    coupon=subtract(coupon,[cyl(0,0,1.3,2.5,10)])
    models['pcb_screw_coupon']=coupon
    report={'source_pcb_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'units':'mm',
            'pcb_mm':[W,H,1.6],'pcb_mount_centers_left_mm':holes,
            'parameters_mm':{'wall':WALL,'floor':FLOOR,'pcb_underside_z':SEAT,'pcb_clearance_each_side':CLEAR,
                             'pcb_pilot_diameter':2.6,'hinge_bore_diameter':3.4,'hinge_axis_y':hy,'hinge_axis_z':HINGE_Z,
                             'foot_length_axis_to_tip_center':LEG_LENGTH,'foot_thickness':LEG_THICKNESS,'hinge_gap':.4},
            'support':{'type':'bolt_clamped_friction_hinge','reference_deployment_deg':DEPLOY_DEG,
                       'estimated_keyboard_pitch_deg':math.degrees(tilt),'front_pad_assumption_mm':1,
                       'angle_lock':'M3 screw clamping; no automatic latch or positive stop',
                       'tested_swing_deg':[0,135],'max_tray_foot_intersection_mm3':max_collision},
            'checks':{'pcb_holes_from_current_pcb':True,'hinge_bore_below_pcb':True,'physical_print_tested':False,
                      'load_tested':False,'slicer_tested':False},'models':{}}
    for name,m in models.items():
        n=norm(m); path=OUT/(name+'.stl'); n.export(path)
        check=tm.load_mesh(path)
        assert check.is_watertight and check.is_winding_consistent and check.volume>0 and len(check.split())==1,name
        report['models'][name]={'bounds_mm':check.extents.tolist(),'watertight':True,'connected_parts':1,
                               'volume_mm3':float(check.volume),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    layout=[('LEFT_TRAY',shell,12,12),('RIGHT_TRAY',right,132,12)]
    layout += [(f'FOOT_{i+1}',legprint,15+i*45,115) for i in range(4)]
    write3mf(OUT/'SweepPluck_folding_case_P2S.3mf',layout)
    write3mf(OUT/'hinge_fit_test.3mf',[('FOOT',legprint,20,20)])
    # A side-wall hinge coupon tests bore, clamping and folding before full shells.
    coupon_hinge=union([extrude(box(-2.7,hy-8,-.3,hy+8),9.2),axis_x(disc,-7.7,7.6)])
    coupon_hinge=subtract(coupon_hinge,[axis_x(bore,-13,17)])
    test=norm(coupon_hinge); test.export(OUT/'hinge_wall_coupon.stl')
    assert test.is_watertight and len(test.split())==1
    write3mf(OUT/'hinge_fit_test.3mf',[('HINGE_WALL',test,15,15),('FOOT',legprint,45,15),('PCB_PILOT',coupon,95,15)])
    render(shell,right,placed_leg,keys,W,H,tilt,OUT)
    (OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report,indent=2))

def raster_preview(fig,ax,parts):
    import matplotlib.colors as colors
    basis=np.array([[.8,-.3,.519615],[.6,.4,-.69282],[0,.866025,.5]])
    projected=np.concatenate([m.vertices@basis for m,c in parts])
    low=projected[:,:2].min(axis=0); high=projected[:,:2].max(axis=0)
    width,height=1000,800
    factor=min((width-80)/(high[0]-low[0]),(height-80)/(high[1]-low[1]))
    center=(high+low)/2
    rgb=np.full((height,width,3),[242,245,247],dtype=np.uint8)
    zb=np.full((height,width),-np.inf)
    light=np.array([-.4,-.5,.77]); light/=np.linalg.norm(light)
    for mesh,color in parts:
        v=mesh.vertices@basis; v[:,:2]=(v[:,:2]-center)*factor+[width/2,height/2]
        base=np.array(colors.to_rgb(color))
        shade=.5+.5*np.maximum(0,mesh.face_normals@light)
        for idx,f in enumerate(mesh.faces):
            a,b,c=v[f]
            xmin=max(0,int(np.floor(min(a[0],b[0],c[0])))); xmax=min(width-1,int(np.ceil(max(a[0],b[0],c[0]))))
            ymin=max(0,int(np.floor(min(a[1],b[1],c[1])))); ymax=min(height-1,int(np.ceil(max(a[1],b[1],c[1]))))
            den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-9 or xmax<xmin or ymax<ymin: continue
            yy,xx=np.mgrid[ymin:ymax+1,xmin:xmax+1]; xx=xx+.5; yy=yy+.5
            u=((b[1]-c[1])*(xx-c[0])+(c[0]-b[0])*(yy-c[1]))/den
            vv=((c[1]-a[1])*(xx-c[0])+(a[0]-c[0])*(yy-c[1]))/den
            w=1-u-vv; z=u*a[2]+vv*b[2]+w*c[2]
            sub=zb[ymin:ymax+1,xmin:xmax+1]
            mask=(u>=-1e-7)&(vv>=-1e-7)&(w>=-1e-7)&(z>sub)
            sub[mask]=z[mask]; rgb[ymin:ymax+1,xmin:xmax+1][mask]=np.clip(base*shade[idx]*255,0,255).astype(np.uint8)
    bounds=ax.get_position(); title=ax.get_title(); ax.remove()
    ax2=fig.add_axes(bounds); ax2.imshow(rgb,origin='lower'); ax2.axis('off'); ax2.set_title(title,fontsize=13)

def render(shell,right,placed_leg,keys,W,H,tilt,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection
    fig=plt.figure(figsize=(14,8),facecolor='#f2f5f7')
    def draw(ax,m,color):
        light=np.array([-.35,-.4,.84]); light/=np.linalg.norm(light)
        shade=.45+.55*np.maximum(0,m.face_normals@light)
        colors=np.tile(matplotlib.colors.to_rgba(color),(len(m.faces),1)); colors[:,:3]*=shade[:,None]
        ax.add_collection3d(Poly3DCollection(m.triangles,facecolors=colors,edgecolors='none',zsort='average'))
    for idx,deployed in enumerate((False,True),1):
        ax=fig.add_subplot(1,2,idx,projection='3d')
        components=[(shell.copy(),'#496b83')]
        components += [(placed_leg(s,DEPLOY_DEG if deployed else 0),'#e4a34b') for s in (1,-1)]
        pcb=extrude(box(0,0,W,H),1.6,8); components.append((pcb,'#218e79'))
        for x,y in keys:
            components.append((extrude(box(x-6.8,y-6.8,x+6.8,y+6.8),6,9.6),'#414c55'))
            components.append((extrude(box(x-8.5,y-8.5,x+8.5,y+8.5),5,15.6),'#dfe5ea'))
        if deployed:
            mat=tm.transformations.rotation_matrix(tilt,[1,0,0],point=[0,-2.7,-1])
            for m,c in components: m.apply_transform(mat)
        for m,c in components: draw(ax,m,c)
        ax.set(xlim=(-17,W+17),ylim=(-10,H+10),zlim=(-2,52),title='DEPLOYED ~'+str(round(math.degrees(tilt)))+' deg' if deployed else 'FOLDED / FLAT')
        ax.set_box_aspect((W+34,H+20,54)); ax.view_init(24,-53); ax.set_axis_off()
        raster_preview(fig,ax,components)
    fig.suptitle('SweepPluck MX | folding-foot bottom case',fontsize=19,color='#23384a')
    fig.text(.08,.06,'Blue: printed tray   Orange: 4 identical folding feet   Green / grey: reference PCB and keys\nM3 bolt-clamped hinges; loosen, unfold, then tighten. Reference components are not print files.',fontsize=11,color='#23384a')
    fig.savefig(out/'preview.png',dpi=160,bbox_inches='tight'); plt.close(fig)
    # Orthographic side diagram communicates actual pivot and foot motion.
    fig,ax=plt.subplots(figsize=(10,5),facecolor='white')
    from matplotlib.patches import Polygon as Patch
    for deployed,color,label in ((False,'#68879a','Folded'),(True,'#d99c37','Deployed')):
        pts=np.array([[0,-2.7,-1],[0,H+2.7,-1],[0,H+2.7,9.2],[0,-2.7,9.2]])
        foot=placed_leg(1,DEPLOY_DEG if deployed else 0)
        if deployed:
            mat=tm.transformations.rotation_matrix(tilt,[1,0,0],point=[0,-2.7,-1])
            pts=tm.transform_points(pts,mat); foot.apply_transform(mat)
        ax.add_patch(Patch(pts[:,1:3],closed=True,facecolor=color,alpha=.22,edgecolor=color))
        from shapely.geometry import MultiPoint
        poly=MultiPoint(foot.vertices[:,1:3]).convex_hull
        pp=np.array(poly.exterior.coords)
        ax.plot(pp[:,0],pp[:,1],color=color,label=label,lw=2)
    ax.axhline(-1,color='#444444',lw=1); ax.set_aspect('equal'); ax.set(xlabel='Front to rear (mm)',ylabel='Height (mm)',title='Side view | friction hinges, reference 125 deg opening'); ax.legend(); ax.grid(alpha=.15)
    fig.savefig(out/'side_view.png',dpi=150,bbox_inches='tight'); plt.close(fig)

if __name__=='__main__': main()
