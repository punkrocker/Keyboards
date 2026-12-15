"""Stand-free SweepPluck trays and side-by-side travel case, in millimetres."""
import argparse
import hashlib
import json

import numpy as np
import trimesh as tm
from shapely.affinity import translate
from shapely.geometry import Polygon, box

from folding_case import (
    ROOT, CLEAR, WALL, FLOOR, SEAT, HEIGHT,
    axis_x, cyl, extrude, intersection, node, nodes, norm, parse, subtract, union, xy,
)
from travel_case import rounded

OUT = ROOT / 'portable-case'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assembly-height', type=float, default=25,
                        help='maximum height from tray bottom to tallest installed part')
    args = parser.parse_args()
    if not np.isfinite(args.assembly_height) or args.assembly_height < 16:
        parser.error('assembly height must be finite and at least 16 mm')

    src = ROOT / 'SweepPluck.kicad_pcb'
    pcb = parse(src.read_text(encoding='utf-8'))
    edges = [edge for edge in nodes(pcb, 'gr_line') if node(edge, 'layer')[1] == 'Edge.Cuts']
    points = np.array([xy(edge, key) for edge in edges for key in ('start', 'end')])
    origin = points.min(axis=0)
    width, height = np.ptp(points, axis=0)

    def position(footprint):
        x, y = np.array(xy(footprint, 'at')) - origin
        return x, height - y

    footprints = nodes(pcb, 'footprint')
    holes = [position(f) for f in footprints if f[1].endswith(':MountingHole_3.2mm')]
    assert len(holes) == 2
    jack_x, _ = position(next(f for f in footprints if node(f, 'property')[2] == 'J1'))
    rim = CLEAR + WALL
    tray_outer = translate(rounded(width + 2 * rim, height + 2 * rim, 3.2), -rim, -rim)
    tray_inner = box(-CLEAR, -CLEAR, width + CLEAR, height + CLEAR)
    tray_parts = [extrude(tray_outer, FLOOR),
                  extrude(tray_outer.difference(tray_inner), HEIGHT - FLOOR + .1, FLOOR - .1)]
    tray_parts.extend(cyl(x, y, 3.2, FLOOR - .1, SEAT - FLOOR + .1) for x, y in holes)
    cuts = [extrude(box(-8, -3, 1, 26), 20, 3.5),
            extrude(box(jack_x - 8, -8, jack_x + 8, 1), 20, 3.5)]
    cuts.extend(cyl(x, y, 1.3, 2.5, 10) for x, y in holes)
    left = subtract(union(tray_parts), cuts)
    right = left.copy()
    right.apply_transform(np.diag([-1, 1, 1, 1]))
    left, right = norm(left), norm(right)

    tray_w, tray_h = left.extents[:2]
    case_wall = 2.4
    border, gap = 5., 12.
    foam_space, headroom = 3., 2.
    inner_w = 2 * tray_w + 2 * border + gap
    inner_h = tray_h + 2 * border
    w, h = inner_w + 2 * case_wall, inner_h + 2 * case_wall
    tray_bottom_z = case_wall + foam_space + args.assembly_height
    support_z = tray_bottom_z - HEIGHT
    base_height = support_z + 2.5
    closed_height = tray_bottom_z + headroom + case_wall
    lid_height = closed_height - base_height
    outer = rounded(w, h, 5)
    inner = translate(rounded(inner_w, inner_h, 2.6), case_wall, case_wall)
    base = subtract(extrude(outer, base_height),
                    [extrude(inner, base_height, case_wall)])

    placements = [case_wall + border, case_wall + border + tray_w + gap]
    tray_y = case_wall + border
    supports = []
    for x in placements:
        for y in (tray_y + 9, tray_y + tray_h - 19):
            for outer_x, ledge_x, guide_x in (
                (x - 3.2, x + 1.2, x - .35),
                (x + tray_w + 3.2, x + tray_w - 1.2, x + tray_w + .35),
            ):
                ledge = box(min(outer_x, ledge_x), y, max(outer_x, ledge_x), y + 10)
                guide = box(min(outer_x, guide_x), y, max(outer_x, guide_x), y + 10)
                supports.append(extrude(ledge, support_z - case_wall + .1, case_wall - .1))
                supports.append(extrude(guide, .9, support_z - .1))
    base = union([base, *supports])

    # The lid seats on the rim. Integral cantilevers snap into the base walls.
    lip_outer = inner.buffer(-.3)
    lip_inner = inner.buffer(-1.5)
    lid_shell = subtract(extrude(outer, lid_height), [extrude(inner, lid_height, case_wall)])
    lid_parts = [lid_shell,
                 extrude(inner.buffer(.6).difference(lip_inner), .9, lid_height - .9),
                 extrude(lip_outer.difference(lip_inner), 1.8, lid_height - .1)]
    pockets = []
    for x in (w * .28, w * .72):
        for side in (0, 1):
            # Cross-section in (outward distance, lid print Z). The sloped
            # tooth deflects the arm during closing; lift it outward to release.
            arm = Polygon([(-.35, 0), (.35, 0), (2.4, 2.05), (2.4, lid_height + 6),
                           (1.0, lid_height + 6), (-.65, lid_height + 4.3),
                           (-.65, lid_height + 3.1), (1.0, lid_height + 3.1),
                           (1.0, 3.5), (-.35, 3.5)])
            tab = axis_x(arm, x - 5, 10)
            if side == 0:
                tab.apply_transform(np.diag([1., -1., 1., 1.]))
                pocket = box(x - 5.4, h - .95, x + 5.4, h + .1)
            else:
                tab.apply_translation([0, h, 0])
                pocket = box(x - 5.4, -.1, x + 5.4, .95)
            lid_parts.append(tab)
            pockets.append(extrude(pocket, 2.6, base_height - 5.3))
    base = subtract(base, pockets)
    lid = union(lid_parts)
    closed_lid = lid.copy()
    flip = np.diag([1., -1., -1., 1.])
    flip[:3, 3] = [0, h, closed_height]
    closed_lid.apply_transform(flip)
    closed_overlap = intersection(base, closed_lid)
    # Coincident rim faces can leave a sub-micron Boolean sliver.
    assert closed_overlap < .005

    for tray, x in zip((left, right), placements):
        installed = tray.copy()
        flip[:3, 3] = [x, tray_y + tray_h, tray_bottom_z]
        installed.apply_transform(flip)
        assert intersection(installed, base) < .001
        assert intersection(installed, closed_lid) < .001
        # The support posts sit under the tray's outer side walls. The
        # component envelope is inset at those posts to the PCB width.
        envelope = box(x + rim, tray_y - 2, x + tray_w - rim, tray_y + tray_h + 2)
        assert lip_inner.contains(envelope)
        mockup = extrude(envelope, args.assembly_height, case_wall + foam_space)
        assert intersection(mockup, base) < .001
        assert intersection(mockup, closed_lid) < .001

    OUT.mkdir(exist_ok=True)
    models = {'left_tray': left, 'right_tray': right, 'case_base': base, 'case_lid': lid}
    report = {
        'pcb_sha256': hashlib.sha256(src.read_bytes()).hexdigest(),
        'closed_core_size_mm': [w, h, closed_height],
        'overall_width_including_clips_mm': h + 4.8,
        'maximum_assembly_height_mm': args.assembly_height,
        'tray_origin_xy_mm': [[x, tray_y] for x in placements],
        'foam_space_mm': foam_space,
        'closed_shell_overlap_mm3': closed_overlap,
        'tray_support_top_z_mm': support_z,
        'pcb_side_support_clearance_mm': rim - 1.2,
        'minimum_roof_clearance_mm': headroom,
        'physical_fit_tested': False,
        'models': {},
    }
    for name, mesh in models.items():
        path = OUT / f'{name}.stl'
        mesh.export(path)
        loaded = tm.load_mesh(path)
        assert loaded.is_volume and len(loaded.split()) == 1, name
        report['models'][name] = {'size_mm': loaded.extents.tolist(), 'watertight': True}
    (OUT / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    fig, (top, section) = plt.subplots(2, 1, figsize=(9, 7), layout='constrained')
    for ax in (top, section):
        ax.set_aspect('equal')
        ax.set_xlabel('mm')
        ax.set_ylabel('mm')
    top.plot(*outer.exterior.xy, color='#263746')
    top.plot(*lip_inner.exterior.xy, color='#617a8a', linestyle='--')
    for x, label in zip(placements, ('Left', 'Right')):
        top.add_patch(Rectangle((x, tray_y), tray_w, tray_h, color='#cce1eb'))
        top.text(x + tray_w / 2, h / 2, label, ha='center', va='center')
    for support in supports:
        (x0, y0, _), (x1, y1, _) = support.bounds
        top.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, color='#304e60'))
    top.set_title('Top view | trays face down on rim supports')
    section.add_patch(Rectangle((0, 0), w, closed_height, fill=False, color='#263746'))
    for x in placements:
        section.add_patch(Rectangle((x, case_wall + foam_space), tray_w,
                                    args.assembly_height, color='#cce1eb'))
    section.axhline(closed_height - case_wall, color='#617a8a', linestyle='--')
    section.set_title(f'Closed envelope | {w:.1f} x {h:.1f} x {closed_height:.1f} mm')
    section.autoscale_view()
    fig.savefig(OUT / 'preview.png', dpi=150)
    plt.close(fig)


if __name__ == '__main__':
    main()

