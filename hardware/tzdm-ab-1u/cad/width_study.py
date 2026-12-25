#!/usr/bin/env python3
"""Does one A/B switch with a power header fit a 5HP face for Intellijel 1U?

    python3 hardware/tzdm-ab-1u/cad/width_study.py            # standard library: is the recorded study still current?
    python3 hardware/tzdm-ab-1u/cad/width_study.py --solve    # needs ortools: search again, write width-study.md

The search looks for the narrowest board of the drawn height that holds three jacks, the toggle and the header in any
position and in every quarter turn. Sizes are rounded down to 0.05, and room for the rear parts is left out, so a width
that it calls impossible under a rule is impossible; a width that it finds is not a layout.
Without --solve the search is not repeated: the script compares the geometry digest of the record and requires that
the drawn 6HP layout obeys the same rules.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import combinations, combinations_with_replacement
import json
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402
import spec  # noqa: E402

RECORD = CAD / 'width-study.md'
FACES = {5: 25.00, 6: 30.00}    # panel widths in Doepfer's table
FACE_MARGIN = 0.10              # board to panel side edge
HALF_GAP = (L.SLOT_W - L.PANEL_W) / 2   # the drawn shroud may use our half of the gap to the next module, as in check_fit.py
HEADERS = {'shrouded': spec.SHROUDED_FP, 'unshrouded': spec.HEADER_FP}
# rule: (gap between parts, copper to board edge, distance of jack axes, lever tip to jack axis)
RULES = {'parts may touch': (0.0, 0.0, 0.0, 0.0), 'drawn clearances': (0.25, 0.30, 10.0, 8.0)}
REACH = 3.8                     # lever tip from the toggle axis at both ends of its swing, trial (check_fit.py)
UNIT, WIDEST = 20, 45           # grid steps per mm; upper bound of the search


def as_rect(s):
    return s if s[0] == 'rect' else ('rect', s[1] - s[3] / 2, s[2] - s[3] / 2, s[1] + s[3] / 2, s[2] + s[3] / 2)


def solids(footprint: str) -> list[tuple[str, tuple]]:
    """(side, rectangle) in the footprint frame. Through pads block both sides: 'both'."""
    out = [('both', as_rect(G.pad_shape(n, footprint))) for n in G.pads(footprint)]
    body = G.outline(footprint)
    if footprint == spec.JACK_FP:
        out.append(('front', G.features(footprint)[3]['shape']))     # sleeve tab
    if footprint in spec.FRONT_FPS:
        return [('front', body), *out]
    if footprint == spec.SHROUDED_FP:
        return [('rear', body), *out]
    return out      # the plain header lets parts stand below its cable


def digest() -> str:
    shapes = [solids(fp) for fp in (spec.JACK_FP, spec.TOGGLE_FP, *HEADERS.values())]
    return hashlib.sha256(json.dumps([shapes, L.BOARD_H, FACES, RULES, REACH]).encode()).hexdigest()[:16]


def solve(footprint: str, rule: tuple, turns: tuple) -> float | None:
    """Narrowest board in mm for one set of quarter turns (three jacks, toggle, header); None if WIDEST is not enough."""
    from ortools.sat.python import cp_model
    gap, edge, axis, finger = rule
    m, whole = cp_model.CpModel(), lambda v: math.trunc(v * UNIT + math.copysign(1e-6, v))
    height, width = whole(L.BOARD_H), m.NewIntVar(0, WIDEST * UNIT, '')
    parts, g = [], whole(gap)
    for fp, turn in zip((spec.JACK_FP,) * 3 + (spec.TOGGLE_FP, footprint), turns):
        x, y = m.NewIntVar(-600, 1500, ''), m.NewIntVar(-600, 1500, '')
        # Mirrored rear parts are the same rectangles here, so every part is turned as a front part.
        rects = [(side, [whole(v) for v in G.place(s, 0, 0, 90 * turn)[1:]]) for side, s in solids(fp)]
        for side, (x0, y0, x1, y1) in rects:
            # The shroud may pass the board edge as far as the panel edge.
            e = whole(edge if side == 'both' else -FACE_MARGIN if side == 'rear' else 0)
            m.Add(x + x0 >= e)
            m.Add(y + y0 >= e)
            m.Add(x + x1 <= width - e)
            m.Add(y + y1 <= height - e)
        parts.append((x, y, rects))
    for (xa, ya, ra), (xb, yb, rb) in combinations(parts, 2):
        for sa, a in ra:
            for sb, b in rb:
                if {sa, sb} == {'front', 'rear'}:
                    continue
                side = [m.NewBoolVar('') for _ in range(4)]
                m.Add(xa + a[2] + g <= xb + b[0]).OnlyEnforceIf(side[0])
                m.Add(xb + b[2] + g <= xa + a[0]).OnlyEnforceIf(side[1])
                m.Add(ya + a[3] + g <= yb + b[1]).OnlyEnforceIf(side[2])
                m.Add(yb + b[3] + g <= ya + a[1]).OnlyEnforceIf(side[3])
                m.AddBoolOr(side)
    def apart(xa, ya, xb, yb, radius):
        # Steps inside the circle, so that no allowed pair is lost.
        steps, choice = [math.radians(10 * i) for i in range(10)], []
        for t0, t1 in zip(steps, steps[1:]):
            for sx in (1, -1):
                for sy in (1, -1):
                    c = m.NewBoolVar('')
                    m.Add(sx * (xb - xa) >= whole(radius * math.cos(t1))).OnlyEnforceIf(c)
                    m.Add(sy * (yb - ya) >= whole(radius * math.sin(t0))).OnlyEnforceIf(c)
                    choice.append(c)
        m.AddBoolOr(choice)
    if axis:
        for (xa, ya, _), (xb, yb, _) in combinations(parts[:3], 2):
            apart(xa, ya, xb, yb, axis)
        (sx, sy, _), upright = parts[3], turns[3] % 2
        for x, y, _ in parts[:3]:
            for tip in (-whole(REACH), whole(REACH)):
                apart(sx + (0 if upright else tip), sy + (tip if upright else 0), x, y, finger)
    m.Minimize(width)
    s = cp_model.CpSolver()
    s.parameters.num_workers, s.parameters.max_time_in_seconds = 1, 120
    status = s.Solve(m)
    if status == cp_model.INFEASIBLE:
        return None
    if status != cp_model.OPTIMAL:
        raise SystemExit(f'the search did not finish for {footprint}, {rule}, {turns}')
    return s.Value(width) / UNIT


def record(results: dict) -> str:
    board = lambda hp: FACES[hp] - 2 * FACE_MARGIN
    rows = [f'| {header} | {rule} | {w:.2f} | {"yes" if w <= board(5) else "no"} | '
            f'{"yes" if w <= board(6) else "no"} |' for (header, rule), w in results.items()]
    return '\n'.join([
        '# Width study', '', 'Generated by `width_study.py --solve`. Millimetres.', '',
        f'Narrowest possible board of {L.BOARD_H:.2f} height for three jacks, the toggle and the 2x5 header, over all positions and quarter '
        'turns. **Room for the rear parts and tolerances is not included.** "Drawn clearances" means 0.25 between parts, 0.30 from copper to '
        'the board edge, 10 between jack axes and 4 from the lever to a plug of 8.', '',
        f'A 5HP panel carries a {board(5):.2f} board, a 6HP panel {board(6):.2f}.', '',
        '| Header | Rule | Narrowest board | Fits 5HP | Fits 6HP |', '| --- | --- | --- | --- | --- |', *rows, '',
        '**The shrouded header rules out 5HP**, even when the parts touch. With the unshrouded header the panel parts and the header alone '
        'would fit 5HP. Whether the 19 surface-mount parts then still find room was not studied, because the shrouded header is the request for this board.', '',
        f'Geometry digest: `{digest()}`', ''])


def drawn() -> list[str]:
    """The committed layout against the same rules."""
    parts = {r: [(side, G.place(s, *L.PARTS[r], r == 'P1')) for side, s in solids(spec.placed(L.VARIANT)[r]['footprint'])] for r in (*L.FRONT, 'P1')}
    found = [f'{a} and {b} overlap' for a, b in combinations(parts, 2) for sa, x in parts[a] for sb, y in parts[b]
             if {sa, sb} != {'front', 'rear'} and G.clearance(x, y) < 0]
    for r, ss in parts.items():
        for side, s in ss:
            x0, y0, x1, y1 = G.grow(('rect', *L.BOARD), FACE_MARGIN + HALF_GAP if side == 'rear' else 0)[1:]
            if s[1] < x0 or s[2] < y0 or s[3] > x1 or s[4] > y1:
                found.append(f'{r} leaves the board')
    return found + [f'{a} and {b} are too close' for a, b in combinations(L.JACKS, 2) if math.dist(L.JACKS[a][:2], L.JACKS[b][:2]) < 10]


def main() -> int:
    if '--solve' in sys.argv[1:]:
        turns = [(*j, t, h) for j in combinations_with_replacement(range(4), 3) for t in (0, 1) for h in (0, 1)]
        results = {}
        for header, fp in HEADERS.items():
            for name, rule in RULES.items():
                with ThreadPoolExecutor(4) as pool:
                    widths = list(pool.map(lambda t: solve(fp, rule, t), turns))
                results[header, name] = min(w for w in widths if w is not None)
        RECORD.write_text(record(results))
    bad = drawn()
    if L.PANEL_W != FACES[6]:
        bad.append(f'layout.py uses a {L.PANEL_W} panel, not 6HP')
    if not RECORD.exists() or f'`{digest()}`' not in RECORD.read_text():
        bad.append('width-study.md was made from other geometry; run width_study.py --solve')
    for line in bad:
        print(f'FAIL {line}')
    if not bad:
        print('PASS width study: record matches the geometry; the drawn layout fits 6HP (the search itself is not repeated here)')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
