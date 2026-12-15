"""Kailh socket geometry and KiCad fabrication export helpers."""

import json
from zipfile import ZIP_DEFLATED, ZipFile

import reversible as rev


VARIANTS = {
    "MX": {
        "holes": ((0, 0, 4.1, 4.1), (-5.08, 0, 1.9, 1.9), (5.08, 0, 1.9, 1.9),
                  (-2.54, -5.08, 3.05, 3.05), (3.81, -2.54, 3.05, 3.05)),
        "pads": (("1", 7.085, -2.54, 2.55, 2.5),
                 ("2", -5.842, -5.08, 2.55, 2.5)),
    },
    "Choc": {
        "holes": ((0, 0, 3.45, 3.45), (-5.5, 0, 1.9, 1.9), (5.5, 0, 1.9, 1.9),
                  (0, 5.9, 3, 3), (5, 3.7, 3, 3)),
        "pads": (("1", 8.1, 3.7, 2.3, 2.6), ("2", -3.1, 5.9, 2.3, 2.6)),
    },
}


def export():
    checked = json.loads((rev.V / "check-inputs.json").read_text(encoding="utf-8"))
    if checked != rev.fingerprints():
        raise RuntimeError("Run checks for the current board before exporting")
    report = json.loads((rev.V / ("drc-" + rev.NAME + ".json")).read_text(encoding="utf-8"))
    for key in ("violations", "unconnected_items", "schematic_parity"):
        if any(item["severity"] == "error" for item in report.get(key, [])):
            raise RuntimeError(f"Resolve {key} before exporting fabrication files")
    gerbers = rev.V / "gerbers"
    gerbers.mkdir(exist_ok=True)
    rev.run_cli("pcb", "export", "gerbers", "-l",
                "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts",
                "--use-drill-file-origin", "--subtract-soldermask",
                "-o", str(gerbers) + "/", rev.BOARD)
    rev.run_cli("pcb", "export", "drill", "--excellon-separate-th",
                "--drill-origin", "plot", "-o", str(gerbers) + "/", rev.BOARD)
    with ZipFile(rev.D / (rev.NAME + "-gerbers.zip"), "w", ZIP_DEFLATED) as archive:
        for file in sorted(gerbers.iterdir()):
            if file.is_file() and file.name.startswith(rev.NAME):
                archive.write(file, file.name)


def preview():
    for side, layers, options in (
        ("front", "F.Cu,F.Mask,F.Silkscreen,Edge.Cuts", ()),
        ("back", "B.Cu,B.Mask,B.Silkscreen,Edge.Cuts", ("--mirror",)),
    ):
        rev.run_cli("pcb", "export", "svg", "--layers", layers,
                    "--page-size-mode", "2", "--exclude-drawing-sheet",
                    "--mode-single", *options, "-o",
                    rev.D / f"{rev.NAME}-{side}.svg", rev.BOARD)
