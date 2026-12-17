"""Build the single reversible SweepPluck PCB for Kailh MX sockets."""

import argparse
from pathlib import Path
import re

import hotswap
import reversible as rev
import split_hotswap as split


p = rev.p
FOOTPRINT = "MX_HotSwap_Reversible"
GEOMETRY = hotswap.VARIANTS["MX"]
HOLES = sorted({(-x, sign * y, width, height)
                for x, y, width, height in GEOMETRY["holes"] for sign in (-1, 1)})
SOCKET_SIDES = ((p.B_Cu, 1), (p.F_Cu, -1))
ASSEMBLY = (
    "LEFT: keys on F, sockets on B, controller in L rows.\n"
    "RIGHT: keys on B, sockets on F, controller in R rows.\n"
    "Fit one Kailh CPG151101S11 socket per key, on the side opposite the keys.\n"
    "TRRS: R1=SERIAL (RX), R2=VCC, T/S=GND."
)


def add_switch(board, old):
    switch = rev.footprint(board, old.GetReference(), "SW_Push", FOOTPRINT,
                           rev.mm(old.GetPosition()))
    switch.SetAttributes(p.FP_SMD)
    for x, y, width, height in HOLES:
        rev.pad(switch, "", (x, y), (width, height), (width, height), npth=True)
    # Rotate the right-hand switch and socket 180 degrees in the flipped view.
    # With the same orientation on both key faces, the two sets of contact
    # holes overlap and cut into the opposite socket's solder pads.
    for layer, sign in SOCKET_SIDES:
        for number, x, y, width, height in GEOMETRY["pads"]:
            rev.pad(switch, number, (-x, sign * y), (width, height), layer=layer)
        key_silkscreen = p.F_SilkS if layer == p.B_Cu else p.B_SilkS
        rev.fp_line(switch, (-1.2, -8 * sign), (1.2, -8 * sign), key_silkscreen, .25)
    rev.fp_rect(switch, (-7, -7, 7, 7))
    rev.assign(board, switch, rev.pin_map(old))


def verify_layout(board, source):
    originals = {fp.GetReference(): fp for fp in source.GetFootprints()}
    assert len(originals) == len(list(board.GetFootprints()))
    for footprint in board.GetFootprints():
        reference = footprint.GetReference()
        original = originals[reference]
        assert footprint.GetPosition() == original.GetPosition(), reference
        assert rev.pin_map(footprint) == rev.pin_map(original), reference
        if not re.fullmatch(r"SW\d+", reference):
            continue
        holes = [(pad.GetPosition() - footprint.GetPosition(), pad.GetDrillSize())
                 for pad in footprint.Pads() if pad.GetAttribute() == p.PAD_ATTRIB_NPTH]
        expected_holes = [(rev.xy(x, y), rev.xy(width, height)) for x, y, width, height in HOLES]
        assert len(holes) == len(expected_holes), reference
        assert all(hole in holes for hole in expected_holes), reference
        for layer, sign in SOCKET_SIDES:
            solder_pads = [(pad.GetNumber(), pad.GetPosition() - footprint.GetPosition(),
                            pad.GetSize())
                           for pad in footprint.Pads() if pad.GetNumber() and pad.IsOnLayer(layer)]
            expected = [(number, rev.xy(-x, sign * y), rev.xy(width, height))
                        for number, x, y, width, height in GEOMETRY["pads"]]
            assert len(solder_pads) == len(expected), reference
            assert all(pad in solder_pads for pad in expected), reference


def finish(board, source):
    verify_layout(board, source)
    rev.finish(board, ASSEMBLY, keys_on_opposite_side=True, include_plate=False)


def build(source):
    board = p.BOARD()
    board.SetCopperLayerCount(2)
    board.GetDesignSettings().SetBoardThickness(p.FromMM(1.6))
    for old in source.GetFootprints():
        if re.fullmatch(r"SW\d+", old.GetReference()):
            add_switch(board, old)
        else:
            split.copy_footprint(board, old, old.GetReference(),
                                 str(old.GetFPID().GetLibItemName()), rev.pin_map(old),
                                 keep_silkscreen=True)
    for item in source.GetDrawings():
        if hasattr(item, "GetText") and item.GetText().startswith("SweepPluck v3"):
            hand = "LEFT" if item.GetLayer() == p.F_SilkS else "RIGHT"
            rev.label(board, f"SWEEPPLUCK MX {hand}", *rev.mm(item.GetPosition()),
                      item.GetLayer(), .8)
        else:
            board.Add(item.Duplicate())
    finish(board, source)
    dsn = rev.V / f"{rev.NAME}.dsn"
    assert p.ExportSpecctraDSN(board, str(dsn))
    content = re.sub(r"\(clearance (?:200|50)\b", "(clearance 270", dsn.read_text())
    dsn.write_text(content.replace("(width 200)", "(width 250)"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "complete", "export"))
    parser.add_argument("--jar", type=Path)
    args = parser.parse_args()
    rev.D = split.ROOT / "reversible-hotswap"
    rev.V = rev.D / "verification"
    rev.V.mkdir(parents=True, exist_ok=True)
    rev.NAME = "SweepPluck-MX-Reversible"
    rev.REVISION = "RH1"
    rev.BOARD = rev.D / f"{rev.NAME}.kicad_pcb"
    if args.command == "build":
        build(split.load_source())
    elif args.command == "complete":
        if args.jar:
            rev.route(args.jar.resolve())
        board = p.LoadBoard(str(rev.BOARD))
        assert p.ImportSpecctraSES(board, str(rev.V / f"{rev.NAME}.ses"))
        finish(board, split.load_source())
        split.check_and_trim_stubs()
    else:
        hotswap.export()
        hotswap.preview()


if __name__ == "__main__":
    main()
