"""Extrude the verified MX plate into millimetre STL models for slicing."""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point
from shapely.affinity import scale, translate
import mx_plate

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'mx-plate'

def main():
    mx_plate.main()
    svg = ET.parse(OUT / 'SweepPluck-MX-plate.svg').getroot()
    polygons = []
    circles = []
    for e in svg.iter():
        if e.tag.endswith('path'):
            numbers = [float(n) for n in re.findall(r'-?\d+(?:\.\d+)?', e.attrib['d'])]
            polygons.append(Polygon(list(zip(numbers[::2], numbers[1::2]))))
        elif e.tag.endswith('circle'):
            circles.append(Point(float(e.attrib['cx']), float(e.attrib['cy'])).buffer(float(e.attrib['r']), quad_segs=32))
    outer = max(polygons, key=lambda p: p.area)
    shape = outer
    for hole in polygons + circles:
        if hole is not outer:
            shape = shape.difference(hole)
    assert shape.is_valid and shape.geom_type == 'Polygon'
    assert len(shape.interiors) == 19
    # SVG y runs down. Flip it for a conventional CAD top view.
    shape = translate(scale(shape, xfact=1, yfact=-1, origin=(0, 0)), yoff=80)
    right_shape = translate(scale(shape, xfact=-1, yfact=1, origin=(0, 0)), xoff=95.25)
    left = trimesh.creation.extrude_polygon(shape, height=1.5, engine='earcut')
    right = trimesh.creation.extrude_polygon(right_shape, height=1.5, engine='earcut')
    shifted = right.copy()
    shifted.apply_translation([105.25, 0, 0])
    pair = trimesh.util.concatenate([left, shifted])
    models = {'left': left, 'right': right, 'pair': pair}
    report = {'units': 'mm', 'thickness_mm': 1.5, 'switch_cutout_mm': [14,14], 'mount_holes_mm': 3.2,
              'print_orientation': 'Flat, Z=0 on build plate', 'physical_fit_tested': False, 'sliced': False, 'models': {}}
    for name, mesh in models.items():
        path = OUT / f'SweepPluck-MX-plate-{name}.stl'
        mesh.export(path)
        loaded = trimesh.load_mesh(path)
        assert loaded.is_watertight and loaded.is_winding_consistent and loaded.volume > 0
        assert len(loaded.split()) == (2 if name == 'pair' else 1)
        assert np.allclose(loaded.extents, [200.5 if name == 'pair' else 95.25, 80, 1.5], atol=0.00002)
        assert np.isclose(loaded.volume, shape.area * 1.5 * (2 if name == 'pair' else 1), rtol=1e-6)
        report['models'][name] = {'file': path.name, 'bounds_mm': loaded.extents.tolist(), 'watertight': True,
                                 'consistent_winding': True, 'parts': len(loaded.split()),
                                 'volume_mm3': loaded.volume, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    (OUT / 'print-verification.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
