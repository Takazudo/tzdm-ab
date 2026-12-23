#!/usr/bin/env python3
"""KiCad checks of the committed 1U board: DRC with parity, nets, reproducible files (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-ab-1u/test/check_board.py
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import pcbnew

sys.dont_write_bytecode = True
VARIANT = Path(__file__).resolve().parents[1]
ROOT = VARIANT.parents[1]
sys.path[:0] = [str(VARIANT / 'cad'), str(ROOT / 'hardware/shared/gen')]
import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402
import verify  # noqa: E402

SOURCES = {'layout.py', 'panel.py', 'build.py', 'width_study.py', 'width-study.md', 'fp-lib-table', 'sym-lib-table'}

MIN_POUR = 250  # mm2 of 644; an unfilled pour once went unnoticed until the unconnected-item check


def fail(*lines):
    raise SystemExit('FAIL ' + '\n  '.join(lines))


def outputs(root: Path) -> dict[str, bytes]:
    cad = root / 'hardware' / L.VARIANT / 'cad'
    files = [p for p in cad.rglob('*')
             if p.is_file() and p.name not in SOURCES and p.suffix not in ('.kicad_prl', '.lck')]
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in files}


def rebuild(work: Path, edit=lambda source: source, only_board=False) -> Path:
    """Fresh build in a copy of the hardware folder, with every generated file removed first."""
    shutil.copytree(ROOT / 'hardware', work / 'hardware')
    cad = work / 'hardware' / L.VARIANT / 'cad'
    for name in ('drawings', 'fab', 'assembly'):
        shutil.rmtree(cad / name, ignore_errors=True)
    for f in [*cad.glob('*.kicad_pcb'), *cad.glob('*.kicad_dru'), *cad.glob('*-panel.kicad_pro')]:
        f.unlink()
    layout = cad / 'layout.py'
    source = layout.read_text()
    layout.write_text(edit(source))
    command = ['-c', 'import sys; sys.path.insert(0, sys.argv[1]); import build; build.board()', str(cad)] if only_board else [str(cad / 'build.py')]
    subprocess.run([sys.executable, '-B', *command], check=True)
    return cad / f'{L.VARIANT}.kicad_pcb'


def findings(pcb: Path) -> list[str]:
    return T.drc(pcb) + verify.check_nets(L.VARIANT, T.pad_nets(pcb))


def swap(old: str, new: str):
    def edit(source):
        if source.count(old) != 1:
            fail(f'mutation target not found once: {old}')
        return source.replace(old, new)
    return edit


def drop(net: str, start: str):
    """Leave out the first track of a net."""
    def edit(source):
        line = next((n for n in source.splitlines(True) if n.strip().startswith(start)), None)
        if line is None:
            fail(f'no track of {net}')
        return source.replace(line, '', 1)
    return edit


# label: (edit of layout.py, text that a finding must contain)
FAULTS = {
    'an open feedback track': (drop('/FB1', "('/FB1'"), 'unconnected_items'),
    'an input track across the toggle common contact': (swap("TRACKS = [\n", "TRACKS = [\n    ('/S1/A_SEL', 'F', SIGNAL, [(4.00, 16.07), (4.00, 13.53)]),\n"), 'shorting_items'),
    'a reversed +12 V diode': (swap("'D1': (17.00, 10.90, 0.0)", "'D1': (17.00, 10.90, 180.0)"), 'shorting_items'),
    'a toggle turned upside down': (swap("'SW1': (4.00, 13.53, 90.0)", "'SW1': (4.00, 13.53, 270.0)"), 'shorting_items'),
    'two overlapping rear parts': (swap("'R8': (15.45, 24.75", "'R8': (15.45, 23.90"), 'courtyards_overlap'),
    'a ground pour that misses most of the board': (swap('POUR_INSET = 0.5', 'POUR_INSET = 9.0'), '[GND]'),
    'a board 0.8 narrower on the left': (swap('BOARD = (BOARD_X, ', 'BOARD = (BOARD_X + 0.8, '), 'copper_edge_clearance'),
}


def main() -> int:
    pcb = VARIANT / f'cad/{L.VARIANT}.kicad_pcb'
    found = findings(pcb) + T.drc(pcb.with_name(f'{L.VARIANT}-panel.kicad_pcb'), parity=False)
    if found:
        fail('board or panel', *found)
    print('PASS DRC: 0 violations, 0 unconnected, 0 parity on the board; 0 violations on the panel; nets match')
    board = pcbnew.LoadBoard(str(pcb))
    filled = {board.GetLayerName(z.GetFirstLayer()): round(z.GetFilledArea() / 1e12) for z in board.Zones()}
    if set(filled) != {'F.Cu', 'B.Cu'} or min(filled.values()) < MIN_POUR:
        fail(f'ground pour area {filled} mm2, expected at least {MIN_POUR} on each side')
    print(f'PASS ground pour: {filled} mm2')
    placed = {r: (round(j['x'] - T.ORIGIN[0], 4), round(j['y'] - T.ORIGIN[1], 4), j['rot'] % 360) for r, j in X.parts(pcb).items()}
    want = {r: (round(x, 4), round(y, 4), rot % 360) for r, (x, y, rot) in L.PARTS.items()}
    if placed != want:
        fail(f'parts at {placed}, layout.py gives {want}')
    with tempfile.TemporaryDirectory() as d:
        # Each job is its own process, so threads are enough to run them side by side.
        with ThreadPoolExecutor(4) as pool:
            same = pool.submit(rebuild, Path(d) / 'same')
            faults = {label: pool.submit(lambda i=i, edit=edit: T.drc(rebuild(Path(d) / str(i), edit, only_board=True)))
                      for i, (label, (edit, _)) in enumerate(FAULTS.items())}
        same.result()
        have, fresh = outputs(ROOT), outputs(Path(d) / 'same')
        differ = sorted(n for n in have.keys() | fresh.keys() if have.get(n) != fresh.get(n))
        if differ:
            fail('committed files differ from a fresh build:', *differ)
        print(f'PASS rebuild: {len(fresh)} files identical, including the assembly model, parts list and placement file')
        for label, (_, text) in FAULTS.items():
            if not any(text in f for f in faults[label].result()):
                fail(f'accepts {label}')
            print(f'PASS rejects {label}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
