"""Generate dedicated hot-swap halves without moving the SweepPluck keys."""

import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import hotswap
import reversible as rev


p = rev.p
ROOT = rev.D
SOURCE = rev.BOARD
GAP = 3.0
MIRROR_SUM = 2 * rev.R + GAP
TAB_STARTS = (68.0, 105.0)
TAB_HEIGHT = 5.1
ASSEMBLY = (
    "Fit switches on F, Kailh sockets on B and the controller on F, face down.\n"
    "Connect the inner jacks with a straight-through TRRS cable, with power off.\n"
    "TRRS: R1=SERIAL (RX), R2=VCC, T/S=GND."
)


def load_source():
    # Read the saved board even when KiCad has the original project open.
    with TemporaryDirectory(prefix="sweeppluck-source-") as directory:
        snapshot = Path(directory) / SOURCE.name
        snapshot.write_bytes(SOURCE.read_bytes())
        return p.LoadBoard(str(snapshot))


def copy_footprint(board, old, reference, library, mapping, *, keep_silkscreen=False):
    new = p.Cast_to_FOOTPRINT(old.Duplicate(False))
    new.SetParent(board)
    new.SetReference(reference)
    new.SetFPID(p.LIB_ID(rev.NAME, library))
    new.Reference().SetVisible(False)
    new.Value().SetVisible(False)
    if not keep_silkscreen:
        for graphic in new.GraphicalItems():
            if graphic.GetLayer() == p.F_SilkS:
                graphic.SetLayer(p.F_Fab)
            elif graphic.GetLayer() == p.B_SilkS:
                graphic.SetLayer(p.B_Fab)
    board.Add(new)
    rev.assign(board, new, mapping)
    return new


def add_switch(board, old, variant, right):
    reference = old.GetReference()
    switch = rev.footprint(board, reference, "SW_Push", f"{variant}_HotSwap",
                           position(old.GetPosition(), right))
    switch.SetAttributes(p.FP_SMD)
    geometry = hotswap.VARIANTS[variant]
    # The source dimensions are viewed from the socket side of the PCB.
    for x, y, width, height in geometry["holes"]:
        rev.pad(switch, "", (-x, y), (width, height), (width, height), npth=True)
    for number_str, x, y, width, height in geometry["pads"]:
        rev.pad(switch, number_str, (-x, y), (width, height), layer=p.B_Cu)
    rev.fp_rect(switch, (-7, -7, 7, 7))
    if variant == "Choc":
        switch.SetOrientationDegrees(180)
    rev.assign(board, switch, rev.pin_map(old))


def add_line(board, start, end):
    edge = p.PCB_SHAPE(board)
    edge.SetShape(p.SHAPE_T_SEGMENT)
    edge.SetStart(start)
    edge.SetEnd(end)
    edge.SetLayer(p.Edge_Cuts)
    edge.SetWidth(p.FromMM(.05))
    board.Add(edge)


def verify_layout(board, source, right):
    originals = {fp.GetReference(): fp for fp in source.GetFootprints()
                 if re.fullmatch(r"SW\d+", fp.GetReference())}
    keys = {fp.GetReference(): fp for fp in board.GetFootprints()
            if re.fullmatch(r"SW\d+", fp.GetReference())}
    assert len(keys) == 17 and keys.keys() == originals.keys()
    for ref, key in keys.items():
        old = originals[ref]
        expected = rev.xy(*position(old.GetPosition(), right))
        assert (key.GetPosition() - expected).EuclideanNorm() <= 1, f"{ref} moved"
        assert rev.pin_map(key) == rev.pin_map(old), f"{ref} changed GPIO"
        solder_pads = [pad for pad in key.Pads() if pad.GetNumber()]
        assert len(solder_pads) == 2 and all(pad.IsOnLayer(p.B_Cu) for pad in solder_pads)


def position(point, right):
    x, y = rev.mm(point)
    return (MIRROR_SUM - x if right else x, y)


def outline(board, right):
    ys = [rev.TOP]
    for start in TAB_STARTS:
        ys.extend((start, start + TAB_HEIGHT))
    ys.append(rev.BOTTOM)
    points = [(rev.L, rev.TOP), *((rev.R, y) for y in ys), (rev.L, rev.BOTTOM)]
    for i, pt in enumerate(points):
        a = rev.xy(*position(rev.xy(*pt), right))
        b = rev.xy(*position(rev.xy(*points[(i + 1) % len(points)]), right))
        add_line(board, a, b)


def controller(board, old, right):
    x, _ = position(old.GetPosition(), right)
    y = rev.MCU_B_Y if right else rev.MCU_F_Y
    new = rev.footprint(board, "U1", "ProMicro", "ProMicro", (x, y))
    for pad in old.Pads():
        number = int(pad.GetNumber())
        px, py = position(pad.GetPosition(), right)
        top = (number <= 12) != right
        if abs(py - (y + (-7.6114 if top else 7.6086))) < .01:
            rev.pad(new, pad.GetNumber(), (px - x, py - y), rev.mm(pad.GetSize()), (1, 1))
    assert len(list(new.Pads())) == 24
    rev.assign(board, new, rev.pin_map(old))
    rev.fp_rect(new, (-17.5, -8.9, 17.5, 8.9), (p.F_Fab,))
    rev.label(board, "FACE DOWN", x, y, size=.85)


def one_sided(board, old, right, library):
    new = copy_footprint(board, old, old.GetReference(), library, rev.pin_map(old))
    for pad in list(new.Pads()):
        if pad.GetAttribute() == p.PAD_ATTRIB_SMD and pad.IsOnLayer(p.B_Cu):
            new.DeleteNative(pad)
    new.SetPosition(rev.xy(*position(old.GetPosition(), right)))
    return new


def build(variant, side):
    right = side == "Right"
    source = load_source()
    board = p.BOARD()
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().SetBoardThickness(p.FromMM(1.6))
    outline(board, right)
    for old in source.GetFootprints():
        ref = old.GetReference()
        library = str(old.GetFPID().GetLibItemName())
        if re.fullmatch(r"SW\d+", ref):
            add_switch(board, old, variant, right)
        elif ref == "U1":
            controller(board, old, right)
        elif ref == "J1":
            jack = copy_footprint(board, old, ref, "TRRS_PJ320A", rev.pin_map(old))
            jack.SetOrientationDegrees(90 if right else 270)
            jack.SetPosition(rev.xy(*position(rev.xy(rev.R - 1.5, 126.8), right)))
        else:
            one_sided(board, old, right, library.removesuffix("_Reversible"))
    verify_layout(board, source, right)
    rev.label(board, f"SWEEPPLUCK {variant.upper()} {side.upper()}",
              *position(rev.xy(103, 129), right), size=.85)
    rev.label(board, "TRRS / POWER OFF", *position(rev.xy(103, 125.8), right), size=.85)
    finish(board, side)
    dsn = rev.V / (rev.NAME + ".dsn")
    assert p.ExportSpecctraDSN(board, str(dsn))
    text = re.sub(r"\(clearance (?:200|50)\b", "(clearance 270", dsn.read_text())
    dsn.write_text(text.replace("(width 200)", "(width 250)"))


def finish(board, side):
    rev.finish(board, ASSEMBLY, include_plate=False, dedicated_side=side)


def check_and_trim_stubs():
    rev.checks()
    report = rev.V / ("drc-" + rev.NAME + ".json")
    while True:
        violations = json.loads(report.read_text(encoding="utf-8"))["violations"]
        stubs = {v["items"][0]["uuid"] for v in violations
                 if v["type"] in ("track_dangling", "via_dangling")}
        if not stubs:
            return
        board = p.LoadBoard(str(rev.BOARD))
        tracks = [track for track in board.GetTracks() if track.m_Uuid.AsString() in stubs]
        if not tracks:
            raise RuntimeError("Dangling routing items were not found in the PCB")
        for track in tracks:
            board.DeleteNative(track)
        assert p.SaveBoard(str(rev.BOARD), board)
        rev.save_project()
        rev.run_cli("pcb", "drc", "--schematic-parity", "--format", "json", "-o", report, rev.BOARD)
        rev.record_checked_inputs()


def add_panel_half(panel, variant, side):
    name = f"SweepPluck-{variant}-{side}"
    source = p.LoadBoard(str(rev.D / side.lower() / (name + ".kicad_pcb")))
    tab_edges = []
    for item in source.GetDrawings():
        if item.GetLayer() == p.Edge_Cuts and item.GetShape() == p.SHAPE_T_SEGMENT:
            start, end = sorted((item.GetStart(), item.GetEnd()), key=lambda pt: pt.y)
            if any(abs(p.ToMM(start.y) - y) < .02 for y in TAB_STARTS) and (
                    abs(p.ToMM(end.y - start.y) - TAB_HEIGHT) < .02):
                tab_edges.append((start, end))
                continue
        panel.Add(item.Duplicate())
    for old in source.GetFootprints():
        new = p.Cast_to_FOOTPRINT(old.Duplicate(False))
        new.SetParent(panel)
        new.SetReference(old.GetReference() + "_" + side[0])
        panel.Add(new)
        mapping = {pad.GetNumber(): side[0] + "/" + pad.GetNetname()
                   for pad in old.Pads() if pad.GetNetname()}
        rev.assign(panel, new, mapping)
    for old in source.GetTracks():
        new = old.Duplicate()
        if isinstance(old, p.PCB_VIA):
            new = p.Cast_to_PCB_VIA(new)
        else:
            new = p.Cast_to_PCB_TRACK(new)
        panel.Add(new)
        new.SetNet(rev.net(panel, side[0] + "/" + old.GetNetname()))
    assert len(tab_edges) == 2
    return sorted(tab_edges, key=lambda edge: edge[0].y)


def build_panel(variant):
    panel = p.BOARD()
    panel.SetCopperLayerCount(2)
    panel.GetDesignSettings().SetBoardThickness(p.FromMM(1.6))
    left = add_panel_half(panel, variant, "Left")
    right = add_panel_half(panel, variant, "Right")
    for index, (left_edge, right_edge) in enumerate(zip(left, right), start=1):
        for left_end, right_end in zip(left_edge, right_edge):
            add_line(panel, left_end, right_end)
        for side, edge, dx in (("L", left_edge, .15), ("R", right_edge, -.15)):
            x = p.ToMM(edge[0].x + edge[1].x) / 2 + dx
            y = p.ToMM(edge[0].y + edge[1].y) / 2
            tab = rev.footprint(panel, f"MB{index}{side}", "Mouse Bite", "MouseBite",
                                (x, y), board_only=True)
            for offset in (-1.875, -1.125, -.375, .375, 1.125, 1.875):
                rev.pad(tab, "", (0, offset), (.5, .5), (.5, .5), npth=True)
    rev.limits(panel)
    panel.GetDesignSettings().SetAuxOrigin(rev.xy(rev.L, rev.BOTTOM))
    panel.GetTitleBlock().SetTitle(f"SweepPluck {variant} left and right breakaway panel")
    panel.GetTitleBlock().SetRevision(rev.REVISION)
    assert p.SaveBoard(str(rev.BOARD), panel)
    rev.save_project()
    local_lib = rev.D / (rev.NAME + ".pretty")
    local_lib.mkdir(exist_ok=True)
    plugin = p.PCB_IO_MGR.FindPlugin(p.PCB_IO_MGR.KICAD_SEXP)
    plugin.FootprintSave(str(local_lib), tab)
    entries = [(rev.NAME, f"{rev.NAME}.pretty")]
    for side in ("Left", "Right"):
        name = f"SweepPluck-{variant}-{side}"
        entries.append((name, f"{side.lower()}/{name}.pretty"))
    table = ["(fp_lib_table (version 7)"]
    for name, path in entries:
        table.append(f'  (lib (name "{name}") (type "KiCad") '
                     f'(uri "${{KIPRJMOD}}/{path}") (options "") (descr ""))')
    (rev.D / "fp-lib-table").write_text("\n".join(table + [")", ""]), encoding="utf-8")
    rev.run_cli("pcb", "drc", "--format", "json", "-o", rev.V / ("drc-" + rev.NAME + ".json"), rev.BOARD)
    rev.record_checked_inputs()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant", choices=hotswap.VARIANTS)
    parser.add_argument("side", choices=("Left", "Right", "Panel"))
    parser.add_argument("command", choices=("build", "complete", "export"))
    parser.add_argument("--jar", type=Path)
    args = parser.parse_args()
    rev.D = ROOT / "split-hotswap" / args.variant.lower()
    if args.side != "Panel":
        rev.D /= args.side.lower()
    rev.V = rev.D / "verification"
    rev.V.mkdir(parents=True, exist_ok=True)
    rev.NAME = f"SweepPluck-{args.variant}-{args.side}"
    rev.REVISION = "SH1"
    rev.BOARD = rev.D / (rev.NAME + ".kicad_pcb")
    if args.command == "build":
        if args.side == "Panel":
            build_panel(args.variant)
        else:
            build(args.variant, args.side)
    elif args.command == "complete":
        if args.side == "Panel":
            parser.error("Route both individual halves before building the panel")
        if args.jar:
            rev.route(args.jar)
        board = p.LoadBoard(str(rev.BOARD))
        assert p.ImportSpecctraSES(board, str(rev.V / (rev.NAME + ".ses")))
        verify_layout(board, load_source(), args.side == "Right")
        finish(board, args.side)
        check_and_trim_stubs()
    else:
        hotswap.export()
        hotswap.preview()


if __name__ == "__main__":
    main()
