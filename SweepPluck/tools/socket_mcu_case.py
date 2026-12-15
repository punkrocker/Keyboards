"""Socketed front MCU cover; run python tools/socket_mcu_case.py."""
from pathlib import Path
import json, hashlib, shutil, zipfile
import numpy as np
import trimesh as tm
from shapely.geometry import box, Point, Polygon
from folding_case import extrude, cyl, union, subtract, norm, write3mf, intersection, raster_preview
from mx_plate import parse, nodes, node, xy
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'socket-mcu-case'; OUT.mkdir(exist_ok=True)
W,H=95.25,80.
PCB_TOP=9.6
PIN_HEIGHT=16.0 # measured from upper surface of PCB; change to measured hardware
GAP=2.0
ROOF_Z=PCB_TOP+PIN_HEIGHT+GAP
POSTS=[(5.,-6.),(32.,-6.)]
board=parse((ROOT/'SweepPluck.kicad_pcb').read_text(encoding='utf-8'))
coords=np.array([xy(g,k) for g in nodes(board,'gr_line') if node(g,'layer')[1]=='Edge.Cuts' for k in ('start','end')]); origin=coords.min(axis=0)
fps={node(f,'property')[2]:f for f in nodes(board,'footprint')}
def pos(ref):
 x,y=np.array(xy(fps[ref],'at'))-origin; return x,H-y
# Reuse current flat tray, restoring PCB coordinates from normalized STL.
base=tm.load_mesh(ROOT/'case/left_tray.stl'); base.apply_translation([-2.7,-2.7,0])
# Restore the outer wall removed by the donor tray's below-PCB USB notch.
# The wall cross-section immediately below the notch preserves the donor profile.
wall_section=base.section(plane_origin=[0,0,3],plane_normal=[0,0,1])
outlines=sorted((Polygon(loop[:,:2]) for loop in wall_section.discrete),key=lambda p:p.area)
usb_wall=outlines[-1].difference(outlines[-2]).intersection(box(-8,-3,1,26.1))
base=union([base,extrude(usb_wall,9.2-3,3)])
base=union([base,*[extrude(box(x-3.2,y,x+3.2,-.5),2) for x,y in POSTS],*[cyl(x,y,3.2,0,ROOF_Z) for x,y in POSTS]])
base=subtract(base,[cyl(x,y,1.3,ROOF_Z-9,10) for x,y in POSTS])
# Rear is open: roof covers all pins without a wall occupying the tight key gap.
roof=box(-3.,-9.2,38.,23.65)
cap=union([extrude(roof,2,ROOF_Z),extrude(box(-3,-2.5,38,-.5),ROOF_Z-10,10),extrude(box(36,-2,38,23.65),ROOF_Z-10,10)])
cap=subtract(cap,[cyl(x,y,1.7,ROOF_Z-.1,2.2) for x,y in POSTS])
T=np.eye(4); T[0,0]=-1; T[0,3]=W
right=base.copy();right.apply_transform(T)
rightcap=cap.copy();rightcap.apply_transform(T)
# Pins extracted from all four rows (both left and right assembly positions).
u=fps['U1']; ux,uy=xy(u,'at'); pads=[]
for p in nodes(u,'pad'):
 dx,dy=xy(p,'at'); pads.append((ux+dx-origin[0],H-(uy+dy-origin[1])))
assert all(roof.covers(Point(x,y).buffer(.6)) for x,y in pads)
# 17 mm keycap reference envelope, full travel down to PCB surface: deliberately conservative.
keyenv=[extrude(box(x-8.5,y-8.5,x+8.5,y+8.5),35,PCB_TOP) for x,y in [pos('SW'+str(i)) for i in range(1,18)]]
assert max(intersection(cap,k) for k in keyenv)<.001
assert intersection(base,cap)<.001
pcb=extrude(box(0,0,W,H),1.6,8)
assert intersection(cap,pcb)<.001
# Lid is printed roof-down: rotate around X, then normalize.
def flip(m):
 n=m.copy();n.apply_transform(tm.transformations.rotation_matrix(np.pi,[1,0,0]));return norm(n)
parts={'left_base':norm(base),'right_base':norm(right),'left_mcu_cover':flip(cap),'right_mcu_cover':flip(rightcap)}
report={'source_pcb_sha256':hashlib.sha256((ROOT/'SweepPluck.kicad_pcb').read_bytes()).hexdigest(),'source_tray_sha256':hashlib.sha256((ROOT/'case/left_tray.stl').read_bytes()).hexdigest(),'units':'mm','assumptions':{'pcb_top_z':PCB_TOP,'max_pin_height_above_pcb':PIN_HEIGHT,'pin_to_roof_gap':GAP,'roof_underside_z':ROOF_Z,'keycap_reference_width':17,'lid_screws':'2 x M3x8 per half, 2.6 mm plastic pilots','rear_open_for_socket_and_key_clearance':True},'checks':{'all_48_pad_centers_plus_0_6_radius_covered':True,'reference_17mm_keycap_intersection_mm3':max(intersection(cap,k) for k in keyenv),'lid_base_intersection_mm3':intersection(base,cap),'physical_fit_tested':False},'parts':{}}
for name,m in parts.items():
 p=OUT/(name+'.stl');m.export(p);check=tm.load_mesh(p)
 assert check.is_watertight and check.is_winding_consistent and len(check.split())==1 and check.volume>0
 report['parts'][name]={'size_mm':check.extents.tolist(),'watertight':True,'components':1,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
layout=[('LEFT_BASE',parts['left_base'],10,12),('RIGHT_BASE',parts['right_base'],130,12),('LEFT_COVER',parts['left_mcu_cover'],15,110),('RIGHT_COVER',parts['right_mcu_cover'],70,110)]
write3mf(OUT/'SweepPluck_socket_MCU_P2S.3mf',layout)
# Cheap screw-fit coupon (matches new lid and post).
coupon=subtract(union([extrude(box(0,0,18,18),2),cyl(9,9,3.2,0,12)]),[cyl(9,9,1.3,3,10)])
coupon.export(OUT/'M3_pilot_coupon.stl')
(OUT/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig=plt.figure(figsize=(13,7),facecolor='#f2f5f7')
for i,explode in enumerate((0,15),1):
 ax=fig.add_subplot(1,2,i,projection='3d');ax.set_title('ASSEMBLED' if not explode else 'REMOVABLE COVER')
 cover=cap.copy();cover.apply_translation([0,0,explode])
 scene=[(base,'#426581'),(pcb,'#258d76'),(cover,'#e2a448')]
 for x,y in [pos('SW'+str(j)) for j in range(1,18)]:scene.append((extrude(box(x-8.5,y-8.5,x+8.5,y+8.5),5,20),'#e1e6e9'))
 scene.append((extrude(box(.5,5,34,22.9),1.6,21),'#45515c'))
 raster_preview(fig,ax,scene)
fig.suptitle('SweepPluck | socketed front MCU + two-screw cover',fontsize=17)
fig.text(.06,.05,'Amber: removable pin guard | Blue: flat base with closed USB-side wall\nUSB access is above the PCB. Max pin height: 16 mm above PCB. Physical fit pending.',fontsize=10)
fig.savefig(OUT/'preview.png',dpi=160);plt.close(fig)
print(json.dumps(report,indent=2))

