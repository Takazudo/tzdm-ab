#!/usr/bin/env python3
"""3U board checks with KiCad: rebuild, design rules, nets, copper isolation and failing mutations.

    /usr/bin/python3 hardware/tzdm-ab-3u/test/board.py
"""
from __future__ import annotations

import filecmp
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[3]
VARIANT = 'tzdm-ab-3u'
# Trial minimum copper distances, mm. Ground is poured between.
SWITCH_MIN, SELECT_MIN, SENSE_MIN = 2.0, 2.0, 0.6
SOURCES = {'layout.py', 'panel.py', 'build.py', 'width_study.py', 'width-study.md', 'fp-lib-table', 'sym-lib-table',
           f'{VARIANT}.kicad_pro', f'{VARIANT}.kicad_sch'}


def tree(cad: Path) -> set[str]:
    return {f.relative_to(cad).as_posix() for f in cad.rglob('*') if f.is_file() and f.suffix not in ('.pyc', '.kicad_prl', '.lck')}


def nearest(items, a: str, b: str) -> float:
    """Smallest copper distance between two groups of nets on the same layer, in mm. Net names must start with a or b."""
    pick = lambda prefix: [(layer, s) for net, layer, s in items if net.startswith(prefix)]
    pairs = [(s, t) for la, s in pick(a) for lb, t in pick(b) if la == lb]
    lo, hi = 0, 100_000_000
    while hi - lo > 1000:
        middle = (lo + hi) // 2
        if any(s.Collide(t, middle) for s, t in pairs):
            hi = middle
        else:
            lo = middle
    return hi / 1e6


def spacing(B, T) -> None:
    """Copper distances that decide the coupling between the switches and between A and B."""
    pcb, items = B.pcbnew.LoadBoard(str(B.PCB)), []
    names = {'/BUF': 'BUF', '/DRV': 'DRV', '/FB': 'FB'}
    for item in [*pcb.GetTracks(), *(p for fp in pcb.GetFootprints() for p in fp.Pads())]:
        net = item.GetNetname()
        for prefix, short in names.items():     # /BUF1 belongs to switch 1
            if net.startswith(prefix):
                net = f'/S{net[-1]}/{short}'
        items += [(net, layer, item.GetEffectiveShape(layer)) for layer in B.LAYERS.values() if item.IsOnLayer(layer)]
    rows = [('switch 1 to switch 2', '/S1/', '/S2/', SWITCH_MIN), *(row for n in '12' for row in (
        (f'A to B at the toggle of switch {n}', f'/S{n}/A_SEL', f'/S{n}/B_SEL', SELECT_MIN),
        (f'amplifier input {n} to amplifier output {n}', f'/S{n}/BUF', f'/S{n}/DRV', SENSE_MIN)))]
    for label, a, b, limit in rows:
        have = nearest(items, a, b)
        if have < limit:
            raise SystemExit(f'FAIL copper distance {label}: {have:.2f} mm, needs {limit:.2f}')
        print(f'PASS copper distance {label}: {have:.2f} mm (trial minimum {limit:.2f})')


def main() -> int:
    committed = REPO / 'hardware' / VARIANT / 'cad'
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(REPO / 'hardware', Path(d) / 'hardware')
        cad = Path(d) / 'hardware' / VARIANT / 'cad'
        for name in tree(cad) - SOURCES:
            (cad / name).unlink()
        sys.path[:0] = [str(cad), str(cad.parent / 'test')]
        import build as B
        import copper
        T, L = B.T, B.L

        B.build()
        B.export()
        if tree(cad) != tree(committed):
            raise SystemExit(f'FAIL generated files differ: {sorted(tree(cad) ^ tree(committed))}')
        _, changed, errors = filecmp.cmpfiles(cad, committed, sorted(tree(cad)), shallow=False)
        if changed or errors:
            raise SystemExit(f'FAIL rebuild differs from the committed files: {changed + errors}')
        print(f'PASS rebuild: {len(tree(cad) - SOURCES)} generated files are identical, with the assembly model and part lists')

        assert L.SWITCHES == T.spec.switches(VARIANT), 'layout switches differ from the specification'
        import verify
        nets = T.spec.nets(VARIANT)
        findings = (T.drc(B.PCB) + T.drc(B.PANEL, parity=False) + verify.check_nets(VARIANT, T.pad_nets(B.PCB))
                    + copper.check(B.PCB, nets))
        if findings:
            raise SystemExit('FAIL\n  ' + '\n  '.join(findings))
        print('PASS design rules with schematic parity: 0 violations, 0 unconnected; pad nets pass the circuit rules')
        print(f'PASS copper traced without net names: {len(set(nets.values()) - {None})} separate nets, every open pin alone, ground poured on both sides')
        spacing(B, T)

        front, rear = B.LAYERS[L.F], B.LAYERS[L.B]
        pad_y = lambda ref, pad: L.JACKS[ref][1] + B.G.pads(T.spec.JACK_FP)[pad]['at'][1]

        def bridge(pcb):  # drawn on one net, so only its copper tells
            T.track(pcb, '/S1/OUT', [(L.COLUMN_X, pad_y('J3', 'T')), (2.2, pad_y('J3', 'T') + 2.6), (2.2, pad_y('J4', 'T') - 2.6),
                                     (L.COLUMN_X, pad_y('J4', 'T'))], front)

        def swap(pcb):  # A and B of switch 1 joined at the toggle
            T.track(pcb, '/S1/A_SEL', [(L.COLUMN_X, L.FRONT['SW1'][1] + 2.54), (3.0, L.FRONT['SW1'][1]), (L.COLUMN_X, L.FRONT['SW1'][1] - 2.54)], front)

        def cut(pcb):
            for t in list(pcb.GetTracks()):
                if t.GetNetname() == '/BUF2' and t.GetLayer() == rear and t.GetLength() > T.mm(4):
                    pcb.Delete(t)

        def no_ground(pcb):
            for z in list(pcb.Zones()):
                pcb.Delete(z)

        def open_switch(pcb):
            T.track(pcb, '/S2/OUT', [(L.COLUMN_X, pad_y('J6', 'TN')), (6.6, pad_y('J6', 'TN') + 2), (6.6, pad_y('J6', 'T') - 2), (L.COLUMN_X, pad_y('J6', 'T'))], rear)

        def loose_input(pcb):
            for t in list(pcb.GetTracks()):
                if t.GetNetname() == '/S1/B_TIP' and t.GetLayer() == front:
                    pcb.Delete(t)

        faults = {'a bridge from OUT of switch 1 to IN A of switch 2': (bridge, '/S1/OUT'), 'A joined to B at the toggle': (swap, '/S1/A_SEL'),
                  'a cut amplifier input': (cut, '/BUF2'), 'missing ground copper': (no_ground, 'ground pour on F.Cu'),
                  'a connected output switch pad': (open_switch, 'J6.TN'), 'a B input without its resistor': (loose_input, '/S1/B_TIP')}
        for label, (change, want) in faults.items():
            pcb = B.draw_board()
            change(pcb)
            B.write(pcb)
            seen, rules = [f for f in copper.check(B.PCB, nets) if want in f], T.drc(B.PCB)
            if not seen or not rules:
                raise SystemExit(f'FAIL accepts {label}: copper {seen}, design rules {rules}')
            print(f'PASS rejects {label}: {seen[0]}; design rules report {len(rules)}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
