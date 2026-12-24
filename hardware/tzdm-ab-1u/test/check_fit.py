#!/usr/bin/env python3
"""Mechanical checks of the committed 1U board and panel files (standard library only).

    python3 hardware/tzdm-ab-1u/test/check_fit.py [--write]

Reads the saved KiCad files, not layout.py, and compares each result with test/fit-report.md. --write updates the
report. Every check is then shown to fail on a faulty design. "Worst" subtracts the tolerances listed below. Nothing
here is fit proof: no jack, panel or nut has been measured.
"""
from __future__ import annotations

import copy
from itertools import combinations
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
CAD = HERE.parent / 'cad'
sys.path[:0] = [str(CAD), str(HERE.parents[1] / 'shared/gen')]
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402
import spec  # noqa: E402
from core import child, children, parse  # noqa: E402

REPORT = HERE / 'fit-report.md'
PAGE = HERE.parents[2] / f'doc/src/content/docs/project/{L.VARIANT}/index.mdx'
# Row label in the clearance and thread tables of the docs page: check it quotes.
PAGE_ROWS = {
    'Toggle body to the body of jack A': 'body to body', 'Jack pad to another jack body': 'jack pad to body',
    'Header solder pad to the body of the OUT jack, front': 'header copper to body', 'Jack or toggle body to board edge': 'body to board top',
    "Shroud to the next module's space, panel pushed sideways": 'shroud to neighbour',
    'Board to rail lip, jacks centred': 'board to rail', 'Toggle nut to the panel edge': 'nut to face',
    'Lever tip to a Ø8 mm plug, lever up': 'lever up to plug', 'Lever tip to a Ø8 mm plug, lever down': 'lever down to plug',
    'Lever tip to a Ø10 mm plug, lever down': 'lever down to wide plug', 'Plug to plug, Ø8 mm': 'plugs', 'Plug to plug, Ø10 mm': 'wide plugs',
    'Jack, 1.5 mm aluminium panel': 'thread 1.5 mm aluminium',
    'Toggle, 1.5 mm aluminium panel': 'toggle thread 1.5 mm aluminium',
}
ORIGIN = 100.0          # board_tools.ORIGIN
EPS = 1e-4
JACK, TOGGLE, SHROUD = G.P['jack'], G.P['toggle'], G.P['shrouded']
BODY_TOL = JACK['tolerance']
TOGGLE_TOL = TOGGLE['tolerance']
EDGE_TOL = 0.10         # JLCPCB regular routing +/-0.2 on a dimension, so 0.1 per edge; also assumed for the panel
BORE_TOL = 0.10         # trial, as on tzdm-ao
SHIFT = (L.JACK_BORE_D - JACK['thread_d'] + BORE_TOL + BODY_TOL) / 2  # farthest the jack threads can move in the bores
FIX_PLAY = (L.FIX_D - 3.0) / 2  # M3 screw, trial: the panel can sit this far off the rail centre. Sideways it is lined up by hand to the same 0.1
SCREW_HEAD_D = 5.5      # trial
PLUG_D, WIDE_PLUG_D = 8.0, 10.0  # trial
SWEEP = 0.6             # trial allowance on plug diameters and positions, as on tzdm-ao
LEVER_ANGLE, LEVER_REACH = 15.0, 3.8    # trial: swing to each side, and the lever tip's distance from the toggle axis there
FINGER = 4.0            # trial finger room between the lever and a plug
NUT_TOL = 0.10          # trial
TOGGLE_NUT_FLATS = 7.00  # Dailywell catalogue page 29
TOGGLE_SPARE = 0.0      # the nut is fully on the thread; a ring behind the panel carries the body
PANELS = {'1.5 mm aluminium': (1.5, 0.10)}  # aluminium tolerance is a trial
BOARD_T_TOL = 0.16
SHROUD_W_TOL, SHROUD_L_TOL, SHROUD_H_TOL = 0.075, 0.15, 0.15    # XUNPU drawing, per edge: 8.90 +/-0.15, 20.30 +/-0.3; height +/-0.15
SOCKET_TOL = 0.15       # Wurth drawing, on length and width
MATED_TOL = 0.9         # model_geometry CABLE
RAIL_TO_NEIGHBOUR = L.SLOT_W - L.PANEL_W  # the next module's panel starts one slot width from our left edge
SLOT_OVERLAP = 0.10     # accepted hold: moving the header left would take the same amount from its solder pads beside the OUT jack
HALF_GAP = RAIL_TO_NEIGHBOUR / 2  # a part may pass the panel edge by our half of the gap between two modules
SUPPLY_PINS = {'C3': ('1', '8'), 'C4': ('2', '4')}  # capacitor: (its rail pad, the op amp supply pin)
AT_JACK = {('R1', '1'): 'J1', ('R3', '1'): 'J1', ('R2', '1'): 'J2', ('R4', '1'): 'J2'}  # input resistor pad: its jack


def numbers(node, *keys):
    return [tuple(float(v) for v in child(node, k)[1:3]) for k in keys]


def outline(tree):
    points = [p for g in children(tree, 'gr_line') if child(g, 'layer')[1] == 'Edge.Cuts' for p in numbers(g, 'start', 'end')]
    xs, ys = zip(*points)
    return tuple(round(v - ORIGIN, 4) for v in (min(xs), min(ys), max(xs), max(ys)))


def read() -> dict:
    board, panel = (parse((CAD / f'{L.VARIANT}{s}.kicad_pcb').read_text()) for s in ('', '-panel'))
    parts, holes = {}, {}
    for tree in (board, panel):
        for fp in children(tree, 'footprint'):
            field = {p[1]: p[2] for p in children(fp, 'property')}
            at = [float(v) for v in child(fp, 'at')[1:]]
            x, y, rot = round(at[0] - ORIGIN, 4), round(at[1] - ORIGIN, 4), (at + [0.0])[2] % 360
            if tree is board:
                parts[field['Reference']] = dict(ref=field['Reference'], mpn=field['MPN'], footprint=fp[1].split(':')[1],
                                                 x=x, y=y, rot=rot, rear=child(fp, 'layer')[1] == 'B.Cu')
            else:
                holes[field['Reference']] = (x, y, *map(float, drill[2:4] if (drill := child(children(fp, 'pad')[0], 'drill'))[1] == 'oval' else drill[1:2]))
    return dict(parts=parts, holes=holes, board=outline(board), panel=outline(panel),
                board_t=float(child(child(board, 'general'), 'thickness')[1]), panels=copy.deepcopy(PANELS))


def pads_of(part: dict) -> dict[str, tuple]:
    where = part['x'], part['y'], part['rot'], part['rear']
    return {n: G.place(G.pad_shape(n, part['footprint']), *where) for n in G.pads(part['footprint'])}


def middle(shape):
    return shape[1:3] if shape[0] == 'circle' else ((shape[1] + shape[3]) / 2, (shape[2] + shape[4]) / 2)


def edge_gap(shape, box):
    """Smallest distance (x, y) from a shape to the inside of a box."""
    if shape[0] == 'circle':
        _, x, y, d = shape
        shape = ('rect', x - d / 2, y - d / 2, x + d / 2, y + d / 2)
    return min(shape[1] - box[0], box[2] - shape[3]), min(shape[2] - box[1], box[3] - shape[4])


def lever_tips(toggle: dict) -> dict[str, tuple]:
    """The lever tip in the panel plane at both ends of its swing, which runs along the terminal row."""
    out = {}
    for name, sign in (('up', -1), ('down', 1)):
        x, y = G.xform(-sign * LEVER_REACH, 0, toggle['x'], toggle['y'], toggle['rot'])
        out[name] = ('circle', x, y, 0.0)
    return out


def evaluate(d: dict) -> list[tuple]:
    """(key, text, nominal, worst, limit on worst); a limit of None only reports."""
    rows = []
    add = lambda key, text, nominal, loss, limit: rows.append((key, text, nominal, nominal - loss, limit))
    parts, holes = d['parts'], d['holes']
    kind = {r: G.KIND.get(p['footprint']) for r, p in parts.items()}
    jacks, front = [r for r in parts if kind[r] == 'jack'], [r for r in parts if kind[r] in ('jack', 'toggle')]
    fixing = [f'H{i}' for i in range(1, 3)]
    if set(parts) != set(spec.placed(L.VARIANT)) or set(holes) != {*fixing, *(f'B_{r}' for r in front)}:
        raise SystemExit(f'unexpected parts {sorted(parts)} or holes {sorted(holes)}')
    axis = {r: (parts[r]['x'], parts[r]['y']) for r in front}
    where = lambda r: (parts[r]['x'], parts[r]['y'], parts[r]['rot'], parts[r]['rear'])
    tol = {r: TOGGLE_TOL if r == 'SW1' else BODY_TOL for r in front}
    body = {r: G.place(G.outline(parts[r]['footprint']), *where(r)) for r in front}
    pad = {(r, n): s for r in front for n, s in pads_of(parts[r]).items()}
    net = spec.nets(L.VARIANT)
    tab = {r: G.place(next(f['shape'] for f in G.features(spec.JACK_FP) if f['name'] == 'sleeve-tab'), *where(r)) for r in jacks}
    pairs = list(combinations(sorted(front), 2))
    jack_pairs = list(combinations(sorted(jacks), 2))
    disc = lambda r, dia: ('circle', *axis[r], dia)
    nut = {r: G.P[kind[r]]['washer_d' if kind[r] == 'jack' else 'nut_d'] for r in front}
    thread = {'jack': JACK['thread_d'], 'toggle': TOGGLE['bushing_d']}
    screws = [('circle', x + slide, y, SCREW_HEAD_D) for x, y, length, _ in map(holes.get, fixing) for slide in ((3.0 - length) / 2, 0, (length - 3.0) / 2)]  # both ends of the slot too
    tips = lever_tips(parts['SW1'])
    # The smallest nominal gap is not always the smallest worst case when the tolerances differ.
    least = lambda gaps: min(gaps, key=lambda g: g[0] - g[1])

    pw, ph = d['panel'][2] - d['panel'][0], d['panel'][3] - d['panel'][1]
    add('panel size', f'Panel is {L.PANEL_W:.2f} x {L.PANEL_H:.2f}', -max(abs(pw - L.PANEL_W), abs(ph - L.PANEL_H)), 0, 0)
    slots = [holes['H1'], holes['H2']]
    off = max(abs(a - b) for slot, want in zip(slots, L.FIX) for a, b in zip(slot, (*want, L.FIX_L, L.FIX_D)))
    add('screw slots', f'Screw slots {L.FIX_L} x {L.FIX_D}, top right and bottom left, {L.FIX_X} from the side and 3.0 from the edge', -off, 0, -0.01)
    add('slot to side', 'Panel material beside a screw slot, at its round end', min(min(x, L.PANEL_W - x) - length / 2 for x, _, length, _ in slots), EDGE_TOL + BORE_TOL / 2, 0.5)
    apart = abs(slots[0][0] - slots[1][0])
    add('slot on strip', 'Play of an M3 screw in both slots on a threaded strip, holes every 5.08',
        (min(s[2] for s in slots) - 3.0 - abs(apart - L.HP * round(apart / L.HP))) / 2, 0, 0)
    add('bore axis', 'Panel bore to jack or toggle axis offset, limit 0.05', -max(math.dist(holes[f'B_{r}'][:2], axis[r]) for r in front), 0, -0.05)
    add('bore play', 'Radial play of the jack thread in its bore', min((holes[f'B_{r}'][2] - thread['jack']) / 2 for r in jacks), (BORE_TOL + BODY_TOL) / 2, 0)
    add('step', 'Step of the jack beyond the edge of its hole, at the corners', math.hypot(JACK['step_w'], JACK['step_l']) / 2 - max(holes[f'B_{r}'][2] for r in jacks) / 2, SHIFT + BODY_TOL / 2, 0.5)
    add('toggle bore play', 'Radial play of the toggle bushing in its bore',
        (holes['B_SW1'][2] - thread['toggle']) / 2, (BORE_TOL + TOGGLE_TOL) / 2, 0)
    add('bore under nut', 'Toggle nut (7.00 across flats) beyond its bore, on the radius', (TOGGLE_NUT_FLATS - holes['B_SW1'][2]) / 2,
        (BORE_TOL + NUT_TOL) / 2, 0.5)

    add('body to body', 'Jack or toggle body to another body', *least([(G.clearance(body[a], body[b]), tol[a] + tol[b]) for a, b in pairs]), 0)
    add('jack pad to body', 'Jack or toggle pad copper to another body', *least([(G.clearance(s, body[b]), tol[b]) for (a, n), s in pad.items() for b in front if a != b]), 0)
    add('sleeve tab to body', 'Sleeve tab to another body', *least([(G.clearance(tab[a], body[b]), BODY_TOL + tol[b]) for a in jacks for b in front if a != b]), 0)
    add('ground pads', 'Closest pads of different panel parts, both on GND',
        min((G.clearance(s, t) for (a, m), s in pad.items() for (b, n), t in pad.items() if a < b and net[a, m] == net[b, n] == spec.GND)), 0, 0.15)
    add('pads of different nets', 'Closest pads of different panel parts on different nets',
        min(G.clearance(s, t) for (a, m), s in pad.items() for (b, n), t in pad.items() if a < b and (net[a, m] is None or net[a, m] != net[b, n])), 0, 0.15)

    gaps = {r: edge_gap(s, d['board']) for r, s in body.items()}
    add('body to board side', 'Jack or toggle body to board edge, sides', *least([(g[0], tol[r] + EDGE_TOL) for r, g in gaps.items()]), 0)
    add('body to board top', 'Jack or toggle body to board edge, top and bottom', *least([(g[1], tol[r] + EDGE_TOL) for r, g in gaps.items()]), 0)
    add('pad to board edge', 'Pad copper to board edge (JLCPCB minimum 0.20)', min(min(edge_gap(s, d['board'])) for s in pad.values()), EDGE_TOL, 0.20)
    side, _ = edge_gap(('rect', *d['board']), d['panel'])
    add('board to face', 'Board to panel side edge, jacks centred (the 30.48 slot is 0.48 wider than the panel)', side, 2 * EDGE_TOL, -0.10)
    add('board to face, shifted', 'Same, jacks pushed fully sideways, reported only', side, 2 * EDGE_TOL + SHIFT, None)
    lip = (d['panel'][3] - L.RAIL_OPENING) / 2
    rails = (-math.inf, lip, math.inf, lip + L.RAIL_OPENING)
    add('board to rail', 'Board to rail lip, jacks centred', edge_gap(('rect', *d['board']), rails)[1], EDGE_TOL + FIX_PLAY, 0)
    add('board to rail, shifted', 'Same, jacks pushed fully up or down, reported only', edge_gap(('rect', *d['board']), rails)[1], EDGE_TOL + FIX_PLAY + SHIFT, None)
    # The larger bores let the board sit off centre; the body then meets the rail, so centre the threads before the nuts are tightened.
    add('body to rail', 'Jack or toggle body to rail lip, jacks centred', *least([(edge_gap(s, rails)[1], tol[r] + FIX_PLAY) for r, s in body.items()]), 0)
    add('body to rail, shifted', 'Same, jacks pushed fully up or down, reported only', *least([(edge_gap(s, rails)[1], tol[r] + FIX_PLAY + SHIFT) for r, s in body.items()]), None)

    add('nuts', f'Washer or nut to the next one (jack washer dia {JACK["washer_d"]:g}, toggle nut {TOGGLE["nut_d"]:g} across corners)',
        min(G.clearance(disc(a, nut[a]), disc(b, nut[b])) for a, b in pairs), 2 * NUT_TOL, 0.2)
    for key, dia, limits in (('plug', PLUG_D, 0), ('wide plug', WIDE_PLUG_D, None)):
        note = f'(dia {dia:g} trial)' if limits is not None else f'(dia {dia:g}), reported only'
        add(f'{key}s', f'Plug to plug {note}', min(G.clearance(disc(a, dia), disc(b, dia)) for a, b in jack_pairs), SWEEP, limits)
        add(f'screw to {key}', f'Screw head (dia {SCREW_HEAD_D} trial) to plug {note}', min(G.clearance(s, disc(r, dia)) for s in screws for r in jacks), SWEEP, limits)
        for name, tip in tips.items():
            add(f'lever {name} to {key}', f'Tip of the lever, {name}, to the nearest plug {note}', min(G.clearance(tip, disc(r, dia)) for r in jacks), 0,
                FINGER if limits is not None else None)
    add('nut to plug', f'Toggle nut to plug (dia {PLUG_D:g})', min(G.clearance(disc('SW1', nut['SW1']), disc(r, PLUG_D)) for r in jacks), SWEEP + NUT_TOL, 0)
    add('screw to lever', 'Screw head to the lever tip', min(G.clearance(s, t) for s in screws for t in tips.values()), 0, FINGER)
    add('plug to face', f'Plug (dia {PLUG_D:g}) inside the panel side edge', min(edge_gap(disc(r, PLUG_D), d['panel'])[0] for r in jacks), SWEEP + EDGE_TOL, 0)
    add('nut to face', 'Toggle nut (8.00 across corners) inside the panel side edge', edge_gap(disc('SW1', nut['SW1']), d['panel'])[0], NUT_TOL + EDGE_TOL, -HALF_GAP)

    # Shrouded header: soldered from the front beside the OUT jack body, its shroud on the rear.
    solid = {r: G.placed_features(p, d['board_t']) for r, p in parts.items()}
    named = lambda ref, start: [f for f in solid[ref] if f['name'].startswith(start)]
    hp = pads_of(parts['P1'])
    add('header copper to body', 'Header pad copper to a jack body, front', *least([(G.clearance(a, b), tol[r]) for a in hp.values() for r, b in body.items()]), 0.10)
    add('header copper to edge', 'Header pad copper to board edge (JLCPCB minimum 0.20)', min(min(edge_gap(s, d['board'])) for s in hp.values()), EDGE_TOL, 0.20)
    add('header pads to jack pads', 'Header pad to jack or toggle pad copper', min(G.clearance(a, b) for a in hp.values() for b in pad.values()), 0, 0.20)
    shroud = named('P1', 'insulator')[0]['shape']
    # A joint is made by hand, so its copper stays clear of the shroud too.
    add('shroud to joints', 'Shroud to jack or toggle pad copper, rear', min(G.clearance(shroud, t) for t in pad.values()), SHROUD_W_TOL, 0.20)
    side, top = edge_gap(shroud, d['panel'])[0], edge_gap(shroud, d['board'])[1]
    add('shroud to face', 'Shroud inside the panel side edge, jacks centred', side, SHROUD_W_TOL + EDGE_TOL, -HALF_GAP)
    add('shroud to board top', 'Shroud inside the board edge, top and bottom', top, SHROUD_L_TOL + EDGE_TOL, 0)
    neighbour = d['panel'][2] + RAIL_TO_NEIGHBOUR
    add('shroud to neighbour', "Shroud to the next module's space, panel pushed sideways, jacks centred", neighbour - shroud[3], SHROUD_W_TOL + FIX_PLAY, -SLOT_OVERLAP)
    add('shroud to neighbour, shifted', 'Same, jacks pushed fully sideways too, reported only', neighbour - shroud[3], SHROUD_W_TOL + FIX_PLAY + SHIFT, None)
    add('shroud to rail', 'Shroud to rail lip, jacks pushed fully up or down', edge_gap(shroud, rails)[1], SHROUD_L_TOL + FIX_PLAY + SHIFT, 0)
    socket = named('P1', 'idc-socket')[0]
    add('socket in shroud', 'Cable socket inside the outline of the shroud', min(edge_gap(socket['shape'], shroud[1:])), SOCKET_TOL + SHROUD_W_TOL, 0.5)

    # Rear parts. Their envelope is the courtyard at the maximum height.
    small = {r: f[0]['shape'] for r, f in solid.items() if f[0]['name'] == 'package'}
    chip = {(r, n): s for r in small for n, s in pads_of(parts[r]).items()}
    terminals = [f['shape'] for r in front for f in named(r, 'terminal')]
    add('parts to terminals', 'Rear part courtyard to jack or toggle terminal hole (the courtyard already adds 0.25 around the part)', min(G.clearance(a, t) for a in small.values() for t in terminals), 0, 0.10)
    add('part pads to jack pads', 'Rear part pad to jack, toggle or header pad copper (hand soldering)',
        min(G.clearance(a, b) for a in chip.values() for b in [*pad.values(), *hp.values()]), 0, 0.30)
    add('parts to parts', 'Rear part courtyard to rear part courtyard', min(G.clearance(small[a], small[b]) for a, b in combinations(sorted(small), 2)), 0, 0)
    add('parts to shroud', 'Rear part courtyard to the shroud', min(G.clearance(a, shroud) for a in small.values()), SHROUD_W_TOL, 0)
    add('parts to edge', 'Rear part courtyard to board edge', min(min(edge_gap(s, d['board'])) for s in small.values()), EDGE_TOL, 0)
    add('solids', 'Bodies of different parts that overlap (count)', -len(G.conflicts([f for fs in solid.values() for f in fs])), 0, 0)
    reach = lambda a, b: math.dist(middle(chip[a]), middle(b))
    add('decoupling', 'Margin to 3.0 between a 100 nF pad and its supply pin', 3.0 - max(reach((c, p), chip['U1', q]) for c, (p, q) in SUPPLY_PINS.items()), 0, 0)
    add('input resistors', 'Margin to 4.0 between a 470 Ohm or 1 MOhm input pad and its jack tip pad', 4.0 - max(reach(p, pad[j, 'T']) for p, j in AT_JACK.items()), 0, 0)
    add('output resistor', 'Margin to 5.0 between the 1 k output pad and the OUT tip pad', 5.0 - reach(('R7', '2'), pad['J3', 'T']), 0, 0)
    add('compensation', 'Margin to 3.0 between the 1 nF pads and the op amp pins', 3.0 - max(reach(('C5', '1'), chip['U1', '1']), reach(('C5', '2'), chip['U1', '2'])), 0, 0)

    recess = G.FRONT_Z - TOGGLE['body_depth']     # the toggle body ends this far behind the panel
    for name, (t, tol_t) in d['panels'].items():
        add(f'thread {name}', f'Jack thread left in front of the trial nut, {name} panel', JACK['bushing_h'] - JACK['collar_h'] - t - JACK['washer_h'] - JACK['nut_h'],
            BODY_TOL + tol_t + NUT_TOL, 0.3)
        add(f'toggle thread {name}', f'Toggle thread left in front of its nut and washer, {name} panel', TOGGLE['bushing_h'] - recess - t - TOGGLE['washer_h'] - TOGGLE['nut_h'],
            BODY_TOL + 2 * TOGGLE_TOL + tol_t + NUT_TOL, TOGGLE_SPARE)
    add('terminals', 'Terminal length past the board rear, jack and toggle', min(JACK['terminal_len'] - BODY_TOL, TOGGLE['terminal_len'] - TOGGLE_TOL) - d['board_t'], BOARD_T_TOL, 0.5)
    return rows


def failures(rows):
    return [key for key, _, _, worst, limit in rows if limit is not None and worst < limit - EPS]


def report(d: dict, rows) -> str:
    front, t = G.FRONT_Z, d['board_t']
    box = d['board']
    f = lambda v: f'{v + 0.0:.3f}'.replace('-0.000', '0.000')
    high = {p['ref']: G.HEIGHTS[p['mpn']] for p in d['parts'].values() if p['mpn'] in G.HEIGHTS}
    tallest = max(high, key=high.get)
    seat = SHROUD['body_depth'] - SHROUD['cavity']
    stack = BODY_TOL + BOARD_T_TOL
    depth = [('Rear surface-mount parts', front + t + high[tallest], stack),
             ('Jack terminals', front + JACK['terminal_len'], 2 * BODY_TOL),
             ('Shrouded header, no cable', front + t + SHROUD['body_depth'], stack + SHROUD_H_TOL),
             ('Cable socket and strain relief', front + t + seat + SHROUD['socket_h'], stack + MATED_TOL),
             ('Same, plus trial cable bend', front + t + seat + SHROUD['socket_h'] + SHROUD['bend'], stack + MATED_TOL + 2.0)]
    lines = ['# 1U fit report', '', 'Generated by `check_fit.py --write` from the committed board and panel files. Millimetres.', '',
             f'Board {box[2] - box[0]:.2f} x {box[3] - box[1]:.2f} x {t}. Panel {d["panel"][2]:.2f} x {d["panel"][3]:.2f}. '
             f'Tallest rear surface-mount part: {tallest}, {high[tallest]:.2f}.', '',
             '| Depth behind the panel | Nominal | Worst |', '| --- | --- | --- |', *(f'| {k} | {n:.1f} | {n + more:.1f} |' for k, n, more in depth), '',
             '| Part | X | Y | Rotation |', '| --- | --- | --- | --- |',
             *(f'| {r} | {p["x"]:.2f} | {p["y"]:.3f} | {p["rot"]:g} |' for r, p in sorted(d['parts'].items()) if p['footprint'] in G.KIND), '',
             '| Check | Nominal | Worst | Limit on worst |', '| --- | --- | --- | --- |',
             *(f'| {text} | {f(n)} | {f(w)} | {"none" if lim is None else f"{lim:.2f}"} |' for _, text, n, w, lim in rows), '',
             'Offsets, size errors and counts are shown as negative numbers. The lever rows are nominal: the 4.0 of finger room is itself a trial value.', '',
             f'Tolerances: jack body {BODY_TOL} and toggle body {TOGGLE_TOL} per edge (drawings), board and panel outline {EDGE_TOL} per edge (JLCPCB regular routing, ±0.2 per '
             f'dimension, read 2026-12-22), bore {BORE_TOL} on diameter, largest jack shift in the bores {SHIFT:.3f}, panel shift on M3 screws {FIX_PLAY:.2f}, plugs {SWEEP}, nut '
             f'{NUT_TOL}, cable socket {SOCKET_TOL}, shroud {SHROUD_W_TOL} and {SHROUD_L_TOL} per edge (drawing), mated height {MATED_TOL}, cable bend 2.0 (trial). The lever swing of '
             f'{LEVER_ANGLE:g} degrees to each side, a reach of {LEVER_REACH}, and the jack nut, jack washer, screw head, plug and bore values are project trials without a supplier source.', '']
    return '\n'.join(lines)


def page_errors(text: str, rows) -> list[str]:
    """Clearance and thread values on the docs page that differ from the computed ones at the precision they are printed with."""
    table = {c[0].strip(): [v.strip().replace('−', '-') for v in c[1:3]] for c in (line.strip('|').split('|') for line in text.splitlines() if line.startswith('|'))}
    value, out = {r[0]: r[2:4] for r in rows}, []
    for label, key in PAGE_ROWS.items():
        for shown, real in zip(table.get(label, ['missing'] * 2), value[key]):
            if shown == '–':        # no worst case is given
                continue
            digits = len(shown.partition('.')[2])
            if not shown.lstrip('-').replace('.', '').isdigit() or abs(float(shown) - real) > 0.5 * 10 ** -digits + EPS:
                out.append(f'{label}: the page says {shown}, the check gives {real:.3f}')
    return out


def change(d, **kw):
    out = copy.deepcopy(d)
    for path, value in kw.items():
        out[path] = value
    return out


def mutations(d):
    parts, holes, (x0, y0, x1, y1) = d['parts'], d['holes'], d['board']
    move = lambda ref, dx=0.0, dy=0.0, turn=0: change(d, parts={**parts, ref: {**parts[ref], 'x': parts[ref]['x'] + dx, 'y': parts[ref]['y'] + dy, 'rot': (parts[ref]['rot'] + turn) % 360}})
    drill = lambda **kw: change(d, holes={**holes, **kw})
    bx, by, bd = holes['B_J1']
    tx, ty, td = holes['B_SW1']
    yield 'panel 0.5 too wide', 'panel size', change(d, panel=(0.0, 0.0, L.PANEL_W + 0.5, L.PANEL_H))
    yield 'slot shifted 0.5', 'screw slots', drill(H1=(holes['H1'][0] - 0.5, *holes['H1'][1:]))
    yield 'slot 0.4 nearer to the side', 'slot to side', drill(H2=(holes['H2'][0] - 0.4, *holes['H2'][1:]))
    yield 'round hole in place of a slot', 'slot on strip', drill(H1=(*holes['H1'][:2], L.FIX_D, L.FIX_D))
    yield 'toggle bore shifted 0.2', 'bore axis', drill(B_SW1=(tx + 0.2, ty, td))
    yield 'bore too small', 'bore play', drill(B_J1=(bx, by, 6.2))
    yield 'bore too wide for the step', 'step', drill(B_J1=(bx, by, 9.0))
    yield 'toggle bore 5.0', 'toggle bore play', drill(B_SW1=(tx, ty, 5.0))
    yield 'toggle bore 6.6', 'bore under nut', drill(B_SW1=(tx, ty, 6.6))
    yield 'SW1 moved 0.1 toward J1', 'body to body', move('SW1', dx=0.1)
    yield 'J3 moved 0.1 toward J2', 'jack pad to body', move('J3', dx=-0.1)
    yield 'J3 raised 2.0', 'sleeve tab to body', move('J3', dx=-1.5, dy=-2.0)
    yield 'J1 lowered 1.0', 'ground pads', move('J1', dy=1.0)
    yield 'J1 moved 2.2 toward the toggle', 'pads of different nets', move('J1', dx=-2.2, dy=2.0)
    yield 'J2 moved 0.1 outward', 'body to board side', move('J2', dx=-0.1)
    yield 'SW1 raised 0.2', 'body to board top', move('SW1', dy=-0.2)
    yield 'board 0.1 shorter on the left', 'pad to board edge', change(d, board=(x0 + 0.1, y0, x1, y1))
    yield 'board 30.2 wide', 'board to face', change(d, board=(x0 - 0.2, y0, x1 + 0.2, y1))
    yield 'board 22.2 high', 'board to rail', change(d, board=(x0, y0 - 0.3, x1, y1 + 0.3))
    yield 'SW1 raised 0.6', 'body to rail', move('SW1', dy=-0.6)
    yield 'J1 moved 0.5 toward the toggle', 'nuts', move('J1', dx=-0.5)
    yield 'J3 raised 2.9', 'plugs', move('J3', dx=-1.0, dy=-2.9)
    yield 'slot 9.0 higher', 'screw to plug', drill(H2=(9.0, holes['H2'][1] - 9.0, L.FIX_L, L.FIX_D))
    yield 'toggle moved 2.2 toward J1', 'lever up to plug', move('SW1', dx=2.2)
    yield 'toggle 0.5 lower', 'lever down to plug', move('SW1', dy=0.5)
    yield 'J1 moved 0.5 toward the toggle', 'nut to plug', move('J1', dx=-0.5)
    yield 'slot 19.0 higher', 'screw to lever', drill(H2=(holes['H2'][0], holes['H2'][1] - 19.0, L.FIX_L, L.FIX_D))
    yield 'J2 moved 2.0 outward', 'plug to face', move('J2', dx=-2.0)
    yield 'SW1 moved 0.4 outward', 'nut to face', move('SW1', dx=-0.4)
    yield 'header moved 0.1 toward the jacks', 'header copper to body', move('P1', dx=-0.1)
    yield 'header moved 2.2 outward', 'header copper to edge', move('P1', dx=2.2)
    yield 'header moved 3.2 toward the jacks', 'header pads to jack pads', move('P1', dx=-3.2)
    yield 'header moved 1.1 toward the jacks', 'shroud to joints', move('P1', dx=-1.1)
    yield 'header moved 0.2 outward', 'shroud to face', move('P1', dx=0.2)
    yield 'header moved 0.5 up', 'shroud to board top', move('P1', dy=-0.5)
    yield 'header moved 0.6 outward', 'shroud to neighbour', move('P1', dx=0.6)
    yield 'header moved 0.7 up', 'shroud to rail', move('P1', dy=-0.7)
    yield 'unshrouded header', 'socket in shroud', change(d, parts={**parts, 'P1': {**parts['P1'], 'footprint': spec.HEADER_FP}})
    yield 'R1 raised 0.5', 'parts to terminals', move('R1', dx=1.0, dy=-0.6)
    yield 'R1 moved 0.2 toward the toggle', 'part pads to jack pads', move('R1', dx=-0.2)
    yield 'R3 lowered 0.5', 'parts to parts', move('R3', dy=0.5)
    yield 'D1 moved 0.5 toward the header', 'parts to shroud', move('D1', dx=0.5)
    yield 'D1 raised 0.1', 'parts to edge', move('D1', dy=-0.1)
    yield 'R7 under the OUT tip terminal', 'solids', move('R7', dx=3.0)
    yield 'C4 moved 3.0 away', 'decoupling', move('C4', dy=-3.0)
    yield 'R2 beside the toggle', 'input resistors', move('R2', dy=-9.0)
    yield 'R7 moved 3.0 away', 'output resistor', move('R7', dx=-3.0)
    yield 'C5 moved 2.0 away', 'compensation', move('C5', dx=-2.0)
    for name, thick in (('1.5 mm aluminium', 0.1),):
        yield 'panel 3.0 thick', f'thread {name}', change(d, panels={**d['panels'], name: (3.0, thick)})
        yield 'panel 3.0 thick', f'toggle thread {name}', change(d, panels={**d['panels'], name: (3.0, thick)})
    yield 'board 3.0 thick', 'terminals', change(d, board_t=3.0)


def main() -> int:
    d = read()
    rows = evaluate(d)
    for key in (bad := failures(rows)):
        print(f'FAIL {key}: {next(r[2:] for r in rows if r[0] == key)}')
    if bad:
        return 1
    text = report(d, rows)
    if '--write' in sys.argv[1:]:
        REPORT.write_text(text)
    if not REPORT.exists() or REPORT.read_text() != text:
        print('FAIL test/fit-report.md is stale; run check_fit.py --write')
        return 1
    page = PAGE.read_text()
    if wrong := page_errors(page, rows):
        print('\n'.join(f'FAIL docs page, {w}' for w in wrong))
        return 1
    if not page_errors(page.replace('| 4.3 |', '| 4.4 |'), rows):
        print('FAIL the docs page check accepts a wrong value')
        return 1
    print(f'PASS docs page: {len(PAGE_ROWS)} quoted rows match, and a wrong value is rejected')
    limited = {r[0] for r in rows if r[4] is not None}
    print(f'PASS fit: {len(limited)} checks, report current')
    seen = set()
    for label, key, broken in mutations(d):
        if key not in failures(evaluate(broken)):
            print(f'FAIL {key} accepts: {label}')
            return 1
        seen.add(key)
    if seen != limited:
        print(f'FAIL checks without a failing case: {sorted(limited - seen)}')
        return 1
    print(f'PASS every fit check rejects a faulty design ({len(limited)} of {len(limited)})')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
