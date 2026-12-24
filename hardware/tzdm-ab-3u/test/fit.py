#!/usr/bin/env python3
"""Mechanical fit of the committed 3U board and panel files. Standard library only.

    python3 hardware/tzdm-ab-3u/test/fit.py [--mutate] [--report]

Positions are read back from the .kicad_pcb files, not from layout.py. Every limit below is a calculation from drawings,
maximum part heights and project trial values; none of it is fit proof.
"""
from __future__ import annotations

import argparse
import copy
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

ORIGIN = 100.0          # board_tools.ORIGIN, which needs pcbnew to import
JACK, TOGGLE = G.P['jack'], G.P['toggle']
BODY_TOL, TOGGLE_TOL = JACK['tolerance'], TOGGLE['tolerance']
AXIS_ERR = 0.10         # jack or card placement error, as used for tzdm-ao
ROUTE_TOL = 0.20        # routed board edge
BORE_TOL = 0.10
CARD_MAX_H = 110.0
EDGE_COPPER = 0.30
HOLE_TO_HOLE = 0.45
SCREW_HEAD_D = 6.0      # trial M3 oval head
PLUG_D, PLUG_D_WIDE = 8.0, 10.0  # trial plug barrels; only the first is a limit
PLUG_ALLOW = 0.6        # combined barrel diameter and position allowance, as used for tzdm-ao
WEB_MIN = 1.0           # trial panel material beside a hole
SLOT_WEB_MIN = 0.5      # trial panel material between a screw slot and the panel side
PANEL_T_TOL = 0.10      # relative
NUT_TOL = 0.10
TOGGLE_BEHIND = G.FRONT_Z - TOGGLE['body_depth']  # the jack bodies set the panel distance
SPARE_THREAD_MIN = 0.3  # trial: the whole nut is on the thread, with some thread left
TOGGLE_SPARE_MIN = 0.4  # trial, for the toggles: the nut is fully on the thread
SLOT = L.HP * L.HP_PITCH
SLOT_SIDE = (SLOT - L.PANEL_W) / 2  # half of the gap to the next panel
SOCKET_TOL = 0.075      # half of the +/-0.15 on the socket width
SOLDER_GAP = 0.5        # trial room around the hand-soldered jack pads
PART_GAP = 0.3          # trial room between a rear part and the cable socket above it
DECOUPLING_MAX = 3.0    # brief: 100 nF within 3 mm of the supply pin
NEAR_MAX = 4.0          # trial: output resistor to its jack, compensation capacitor to the op amp
INPUT_MAX = 5.0         # trial: input resistors to their jack, 10 M and 4.7 k to the toggle
BUF_MAX = 45.0          # trial: tracks of one amplifier input; the op amp serves two toggles that stand 54.73 apart
LEVER_REACH = 3.8       # trial: lever edge from the toggle axis at 15 degrees
FINGER = 4.0            # trial finger room between a lever and a plug


def _rect(tree):
    xs, ys = [], []
    for s in children(tree, 'gr_line'):
        if child(s, 'layer')[1] == 'Edge.Cuts':
            for p in (child(s, 'start'), child(s, 'end')):
                xs.append(float(p[1]) - ORIGIN)
                ys.append(float(p[2]) - ORIGIN)
    return ('rect', min(xs), min(ys), max(xs), max(ys))


def _parts(tree):
    out = {}
    for fp in children(tree, 'footprint'):
        name = {p[1]: p[2] for p in children(fp, 'property')}
        at = [float(v) for v in child(fp, 'at')[1:]]
        ref = name['Reference']
        out[ref] = dict(ref=ref, x=at[0] - ORIGIN, y=at[1] - ORIGIN, rot=(at + [0.0])[2], value=name['Value'], mpn=name.get('MPN', ''),
                        rear=child(fp, 'layer')[1] == 'B.Cu', footprint=fp[1].split(':')[-1],
                        drill=[float(child(p, 'drill')[1]) for p in children(fp, 'pad') if child(p, 'drill') and child(p, 'drill')[1] != 'oval'],
                        slot=[tuple(map(float, child(p, 'drill')[2:4])) for p in children(fp, 'pad') if child(p, 'drill') and child(p, 'drill')[1] == 'oval'])
    return out


def _buffer_lengths(tree) -> dict[str, float]:
    """Track length of each amplifier input."""
    total: dict[str, float] = {}
    for t in children(tree, 'segment'):
        net = child(t, 'net')[1]
        if net.startswith('/BUF'):
            a, b = ([float(v) for v in child(t, k)[1:]] for k in ('start', 'end'))
            total[net] = total.get(net, 0.0) + math.dist(a, b)
    return total


def read() -> dict:
    """Everything the checks need, from the two board files."""
    board, panel = (parse((CAD / f'{L.VARIANT}{s}.kicad_pcb').read_text()) for s in ('', '-panel'))
    thickness = lambda t: float(child(child(t, 'general'), 'thickness')[1])
    holes, parts = _parts(panel), _parts(board)
    return dict(card=_rect(board), face=_rect(panel), card_t=thickness(board), panel_t=thickness(panel), buf=_buffer_lengths(board),
                parts=parts,
                bores={p['value']: (p['x'], p['y'], p['drill'][0]) for r, p in holes.items() if r.startswith('B')},
                fix={r: (round(p['x'], 3), round(p['y'], 3), *p['slot'][0]) for r, p in holes.items() if r.startswith('H')})


def inside(shape, rect) -> float:
    """Smallest distance from a shape to the inside of a rectangle; negative when it sticks out."""
    if shape[0] == 'circle':
        r = shape[3] / 2
        shape = ('rect', shape[1] - r, shape[2] - r, shape[1] + r, shape[2] + r)
    return min(shape[1] - rect[1], shape[2] - rect[2], rect[3] - shape[3], rect[4] - shape[4])


def solids(d: dict) -> list[dict]:
    """Every body, terminal and cable envelope of the module in board coordinates."""
    return [f for p in d['parts'].values() for f in G.placed_features(p, d['card_t'], d['panel_t'])]


def pad(p: dict, name: str):
    return G.place(G.pad_shape(name, p['footprint']), p['x'], p['y'], p['rot'], p['rear'])


def middle(shape) -> tuple[float, float]:
    return (shape[1], shape[2]) if shape[0] == 'circle' else ((shape[1] + shape[3]) / 2, (shape[2] + shape[4]) / 2)


def measure(d: dict) -> list[tuple[str, float, float, str]]:
    """(check, nominal, what is left after the allowance, meaning of the allowance). Left over below 0 fails."""
    rows = []

    def row(name, nominal, allowance, why):
        rows.append((name, round(nominal, 3) + 0.0, round(nominal - allowance, 3) + 0.0, why))

    parts, every = d['parts'], solids(d)
    front = {r: p for r, p in parts.items() if p['footprint'] in spec.FRONT_FPS}
    jacks, toggles = ({r: p for r, p in front.items() if p['footprint'] == f} for f in (spec.JACK_FP, spec.TOGGLE_FP))
    part = {r: {f['name']: f['shape'] for f in every if f['ref'] == r} for r in front}
    copper = {r: {n: pad(p, n) for n in G.pads(p['footprint'])} for r, p in front.items()}
    holes = lambda r: [s for n, s in part[r].items() if n.startswith('terminal')]
    tol = lambda r: TOGGLE_TOL if r in toggles else BODY_TOL

    def near(first, second, gap):
        return min(gap(a, b) for a in first for b in second if a != b)

    bodies = lambda a, b: G.clearance(part[a]['body'], part[b]['body'])
    to_copper = lambda a, b: min(G.clearance(part[a]['body'], c) for c in copper[b].values())
    row('jack body to the next jack body', near(jacks, jacks, bodies), 2 * BODY_TOL + 2 * AXIS_ERR, 'body 0.15 and position 0.10, both jacks')
    row('jack body to the next jack pad copper', near(jacks, jacks, to_copper), BODY_TOL + AXIS_ERR, 'body 0.15, position 0.10')
    row('toggle body to a jack body', near(toggles, jacks, bodies), TOGGLE_TOL + BODY_TOL + 2 * AXIS_ERR, 'bodies 0.25 and 0.15, position 0.10 each')
    row('toggle body to a jack pad copper', near(toggles, jacks, to_copper), TOGGLE_TOL + AXIS_ERR, 'body 0.25, position 0.10')
    row('jack body to a toggle pad copper', near(jacks, toggles, to_copper), BODY_TOL + AXIS_ERR, 'body 0.15, position 0.10')
    row('terminal hole to the next part\'s terminal hole', near(front, front, lambda a, b: min(G.clearance(s, t) for s in holes(a) for t in holes(b))),
        HOLE_TO_HOLE, 'hole to hole 0.45')
    row('jack body to the next sleeve tab', near(jacks, jacks, lambda a, b: G.clearance(part[a]['body'], part[b]['sleeve-tab'])),
        2 * BODY_TOL + 2 * AXIS_ERR, 'body 0.15 and position 0.10, both jacks')

    card, face = d['card'], d['face']
    row('pad copper to the card edge', min(inside(c, card) for pads in copper.values() for c in pads.values()), EDGE_COPPER, 'copper to edge 0.30')
    row('jack body to the card end', min(min(part[r]['body'][2] - card[2], card[4] - part[r]['body'][4]) for r in jacks),
        BODY_TOL, 'body 0.15')
    row('card height below 110', CARD_MAX_H - (card[4] - card[2]), ROUTE_TOL, 'routed edge 0.20')
    sides = lambda s: min(s[1] - face[1], face[3] - s[3])
    row('card inside the 15.24 slot', sides(card) + SLOT_SIDE, ROUTE_TOL + AXIS_ERR, 'routed edge 0.20, position 0.10')
    row('jack body inside the panel sides', min(sides(part[r]['body']) for r in jacks), BODY_TOL + AXIS_ERR, 'body 0.15, position 0.10')
    row('panel width inside 3HP', SLOT - (face[3] - face[1]), 0.0, 'none')

    if set(d['bores']) != set(front) or {r: h[2:] for r, h in d['fix'].items()} != dict.fromkeys(L.FIX, (L.FIX_L, L.FIX_D)):
        raise SystemExit('FAIL panel holes do not match the jacks, the toggles and two screw slots')
    axes = {r: (p['x'], p['y']) for r, p in front.items()}
    off = max(max(abs(d['bores'][r][0] - x), abs(d['bores'][r][1] - y)) for r, (x, y) in axes.items())
    row('panel hole centre to jack or toggle axis (0.01 limit)', 0.01 - off, 0.0, 'none')
    row('jack thread in its panel hole, radial', min(d['bores'][r][2] for r in jacks) / 2 - JACK['thread_d'] / 2 - off,
        (BORE_TOL + BODY_TOL) / 2 + AXIS_ERR, 'hole 0.10 and thread 0.15 on diameter, position 0.10')
    row('jack step beyond the edge of its panel hole, at the corners', math.hypot(JACK['step_w'], JACK['step_l']) / 2 - max(d['bores'][r][2] for r in d['bores'] if r.startswith('J')) / 2,
        (L.JACK_BORE_D - JACK['thread_d'] + BORE_TOL) / 2 + BODY_TOL + 0.5, 'thread at the side of its hole 0.55, step 0.15, trial 0.5')
    row('toggle bushing in its panel hole, radial', min(d['bores'][r][2] for r in toggles) / 2 - TOGGLE['bushing_d'] / 2 - off,
        (BORE_TOL + TOGGLE_TOL) / 2 + AXIS_ERR, 'hole 0.10 and bushing 0.25 on diameter, position 0.10')
    circle = lambda x, y, dia: ('circle', x, y, dia)
    bores = [circle(*h) for h in d['bores'].values()]
    slots = [('rect', x - length / 2, y - width / 2, x + length / 2, y + width / 2) for x, y, length, width in d['fix'].values()]
    row('panel material beside a hole', min(inside(h, face) for h in bores), WEB_MIN, 'trial minimum 1.0')
    row('screw slots where the layout has them (0.01 limit)', 0.01 - max(math.dist(d['fix'][r][:2], at) for r, at in L.FIX.items()), 0.0, 'none')
    row('panel material beside a screw slot', min(inside(s, face) for s in slots), SLOT_WEB_MIN + BORE_TOL / 2, 'trial minimum 0.5 at the round end of the slot')
    row('panel material between holes', min(G.clearance(a, b) for i, a in enumerate(bores + slots) for b in (bores + slots)[:i]), WEB_MIN, 'trial minimum 1.0')

    heads = [circle(x, y, SCREW_HEAD_D) for x, y, *_ in d['fix'].values()]
    slid = [circle(x + k, y, SCREW_HEAD_D) for x, y, length, _ in d['fix'].values() for k in ((3.0 - length) / 2, 0, (length - 3.0) / 2)]  # both ends of the slot too
    nuts = {r: circle(*axes[r], JACK['washer_d'] if r in jacks else TOGGLE['nut_d']) for r in front}
    plugs = {w: [circle(*axes[r], w) for r in jacks] for w in (PLUG_D, PLUG_D_WIDE)}
    row('screw head inside the panel sides', min(min(s[1] - 3 - face[1], face[3] - s[1] - 3) for s in heads), AXIS_ERR, 'position 0.10')
    row('washer inside the panel sides', min(inside(n, face) for n in nuts.values()), AXIS_ERR, 'position 0.10')
    row('screw head to a washer or 8 mm plug', min(G.clearance(a, b) for a in slid for b in [*nuts.values(), *plugs[PLUG_D]]), PLUG_ALLOW, 'trial 0.6')
    row('nut or washer to the next one', near(nuts, nuts, lambda a, b: G.clearance(nuts[a], nuts[b])), 2 * AXIS_ERR, 'position 0.10 each')
    row('toggle nut to an 8 mm plug', min(G.clearance(nuts[r], b) for r in toggles for b in plugs[PLUG_D]), PLUG_ALLOW, 'trial 0.6')
    column = lambda w: min(G.clearance(a, b) for i, a in enumerate(plugs[w]) for b in plugs[w][:i])
    beside = lambda w: SLOT - w  # the same jacks in a second module next to this one
    row('8 mm plug to the next plug in the column', column(PLUG_D), PLUG_ALLOW, 'trial 0.6')
    row('8 mm plug to a plug in the same module next door', beside(PLUG_D), PLUG_ALLOW, 'trial 0.6')

    for end, sign in (('up', -1), ('down', 1)):
        row(f'lever {end} to an 8 mm plug', min(lever_gaps(d, sign, PLUG_D)), PLUG_ALLOW + FINGER, 'trial 0.6 and 4.0 finger room')

    # Rear parts, header and cable
    header = next(p for p in parts.values() if p['footprint'] == spec.HEADER_FP)
    named = {f['name']: f for f in every if f['ref'] == header['ref']}
    pins = [pad(header, n) for n in G.pads(spec.HEADER_FP)]
    row('header pad copper to a jack or toggle body (front solder joints)', min(G.clearance(c, b['body']) - (tol(r) - BODY_TOL) for c in pins for r, b in part.items()),
        BODY_TOL + AXIS_ERR, 'body 0.15, position 0.10')
    row('header pad copper to the card edge', min(inside(c, card) for c in pins), EDGE_COPPER, 'copper to edge 0.30')
    row('header copper to jack and toggle pad copper', min(G.clearance(a, b) for a in pins for c in copper.values() for b in c.values()), SOLDER_GAP, 'trial 0.5')
    row('rear part to a jack or toggle pad (soldered by hand)', min(
        G.clearance(f['shape'], c) for f in every if f['name'] in ('package', 'insulator') for j in copper.values() for c in j.values()), SOLDER_GAP, 'trial 0.5')
    row('part bodies inside the card', min(inside(f['shape'], card) for f in every if f['name'] in ('package', 'insulator')), 0.0, 'courtyards, none')
    hit = G.conflicts(every)
    row('colliding bodies, terminals and cable in this module' + (f' ({hit[0]})' if hit else ''), -float(len(hit)), 0.0, 'none')
    beside_us = [dict(f, ref='next ' + f['ref'], shape=(f['shape'][0], f['shape'][1] + SLOT, f['shape'][2], f['shape'][3] + SLOT, f['shape'][4])
                      if f['shape'][0] == 'rect' else ('circle', f['shape'][1] + SLOT, *f['shape'][2:])) for f in every]
    hit = [c for c in G.conflicts(every + beside_us) if c.count('next ') == 1]
    row('collisions with the same module next door' + (f' ({hit[0]})' if hit else ''), -float(len(hit)), 0.0, 'none; both key sides')
    cable = [f for n, f in named.items() if n.startswith('idc')]
    below = [f['z'][0] - s['z'][1] for f in every if f['ref'] != header['ref'] and f['group'] != 'hardware' for s in cable
             if G.clearance(f['shape'], s['shape']) < PART_GAP]
    row('rear part to the socket or key above it', min(below, default=9.9), PART_GAP, 'trial 0.3')
    row('cable socket inside the 15.24 slot', sides(named['idc-socket']['shape']) + SLOT_SIDE, SOCKET_TOL + AXIS_ERR, 'socket 0.075, position 0.10')
    tall = max(-f['z'][0] - d['card_t'] for f in every if f['name'] == 'package')
    row('tallest rear part below the header insulator', G.P['header']['insulator'] - tall, 0.0, 'maximum part height')

    # Electrical placement
    span = lambda a, b: math.dist(middle(a), middle(b))
    at = lambda ref, name: pad(parts[ref], name)
    far = lambda *pairs: max(span(at(*a), at(*b)) for a, b in pairs)
    one, two = (('J1', 'J2', 'J3', 'SW1', 0), ('J4', 'J5', 'J6', 'SW2', 8))
    row('100 nF within 3 mm of its supply pin', DECOUPLING_MAX - far((('U1', '8'), ('C3', '1')), (('U1', '4'), ('C4', '2'))), 0.0, 'pad centres')
    row('compensation capacitor within 4 mm of its op amp pins', NEAR_MAX - far(
        (('U1', '1'), ('C5', '1')), (('U1', '2'), ('C5', '2')), (('U1', '7'), ('C6', '1')), (('U1', '6'), ('C6', '2'))), 0.0, 'pad centres')
    row('output resistor within 4 mm of its jack tip', NEAR_MAX - far(*(((f'R{7 + n}', '2'), (out, 'T')) for _, _, out, _, n in (one, two))), 0.0, 'pad centres')
    row('1 M and 470 R within 5 mm of their jack tip', INPUT_MAX - far(*(((f'R{r + n}', '1'), (j, 'T')) for a, b, _, _, n in (one, two)
                                                                      for r, j in ((1, a), (3, a), (2, b), (4, b)))), 0.0, 'pad centres')
    row('10 M and 4.7 k within 5 mm of the toggle common', INPUT_MAX - far(*(((f'R{r + n}', '1'), (sw, '2')) for *_, sw, n in (one, two) for r in (5, 6))),
        0.0, 'pad centres')
    row('amplifier input shorter than 45 mm', BUF_MAX - max(d['buf'].values()), 0.0, 'all its tracks')

    row('drawn panel thickness', 0.001 - abs(d['panel_t'] - L.PANEL_T), 0.0, 'none')
    row('drawn card thickness', 0.001 - abs(d['card_t'] - L.BOARD_T), 0.0, 'none')
    row('jack terminal beyond the card rear', JACK['terminal_len'] - d['card_t'], BODY_TOL + d['card_t'] * 0.1 + 0.5,
        'terminal 0.15, card 10 %, trial 0.5 solder length')
    row('toggle terminal beyond the card rear', TOGGLE['terminal_len'] - d['card_t'],
        TOGGLE_TOL + d['card_t'] * 0.1 + 0.5, 'terminal 0.25, card 10 %, trial 0.5 solder length')
    for t in (L.PANEL_T,):
        row(f'spare jack thread in front of the nut, {t} panel', JACK['bushing_h'] - JACK['collar_h'] - t - JACK['washer_h'] - JACK['nut_h'],
            BODY_TOL + t * PANEL_T_TOL + NUT_TOL + SPARE_THREAD_MIN, 'thread 0.15, panel 10 %, nut 0.10, trial 0.3 left')
        row(f'spare toggle thread in front of the nut, {t} panel', TOGGLE['bushing_h'] - TOGGLE_BEHIND - t - TOGGLE['washer_h'] - TOGGLE['nut_h'],
            TOGGLE_TOL + BODY_TOL + t * PANEL_T_TOL + NUT_TOL + TOGGLE_SPARE_MIN, 'bushing 0.25, jack body 0.15, panel 10 %, nut 0.10, trial 0.4 left')
    return rows


def lever_gaps(d: dict, sign: int, plug: float) -> list[float]:
    """From each lever leaning up (-1) or down (1) to the plugs in the column."""
    ys = {r: p['y'] for r, p in d['parts'].items()}
    return [(y - ys[sw]) * sign - LEVER_REACH - plug / 2 for sw in ys if sw.startswith('SW') for r, y in ys.items() if r[0] == 'J' and (y - ys[sw]) * sign > 0]


def reported(d: dict) -> list[str]:
    """Values without a pass limit."""
    ys = sorted(p['y'] for r, p in d['parts'].items() if r[0] == 'J')
    pitch = min(b - a for a, b in zip(ys, ys[1:]))
    x, h = d['fix']['H1'][0], G.P['header']
    f = {f['name']: f for f in solids(d) if f['ref'] == 'P1'}
    right = lambda n: f[n]['shape'][3]
    behind = lambda extra: G.FRONT_Z + d['card_t'] + extra
    mated = h['insulator'] + h['socket_h']
    return [f'depth behind the panel: {behind(mated):.1f} to the top of the mated cable socket, {behind(mated + h["bend"]):.1f} with '
            f'the {h["bend"]:.0f} mm trial cable bend; {behind(h["insulator"] + h["pin_above"]):.1f} without a cable',
            f'cable socket right side X {right("idc-socket"):.2f}: {d["face"][3] - right("idc-socket"):.2f} inside the panel edge',
            f'cable key toward the jacks (pin 1 side): inside the panel, X {f["idc-key-odd"]["shape"][1]:.2f}',
            f'cable key away from the jacks: X {right("idc-key-even"):.2f}, {right("idc-key-even") - d["face"][3]:.2f} past the panel edge and '
            f'{right("idc-key-even") - SLOT:.2f} behind the next panel',
            f'card overhang from the jack column: {d["card"][3] - L.COLUMN_X:.2f} to the right edge, {middle(f["idc-socket"]["shape"])[0] - L.COLUMN_X:.2f} to the header middle',
            'amplifier inputs: ' + ', '.join(f'{n} {v:.1f}' for n, v in sorted(d['buf'].items())) + ' of track',
            f'toggle body behind the panel: {TOGGLE_BEHIND:.2f}; {TOGGLE_BEHIND - BODY_TOL - TOGGLE_TOL:+.2f} with the tallest toggle and the lowest jack body',
            *(f'lever to the Ø{w:.0f} mm plugs: {min(lever_gaps(d, -1, w)):.2f} leaning up, {min(lever_gaps(d, 1, w)):.2f} leaning down' for w in (PLUG_D, PLUG_D_WIDE)),
            f'10 mm plugs: {pitch - PLUG_D_WIDE:.2f} between plugs in the column, {SLOT - PLUG_D_WIDE:.2f} to the same module next door',
            f'fixing hole X {x:.2f}: on the 5.08 grid that starts at 7.50, {x - (d["face"][1] + d["face"][3]) / 2:+.2f} from the panel middle']


def failures(d: dict) -> list[str]:
    return [f'{name}: {left:+.3f} left' for name, _, left, _ in measure(d) if left < -1e-6]


def _shift(d, ref, dx=0.0, dy=0.0, **fields):
    p = d['parts'][ref]
    d['parts'][ref] = dict(p, x=p['x'] + dx, y=p['y'] + dy, **fields)


def _move(d, ref, dx=0.0, dy=0.0, **fields):
    """A panel part together with its panel hole."""
    _shift(d, ref, dx, dy, **fields)
    x, y, size = d['bores'][ref]
    d['bores'][ref] = (x + dx, y + dy, size)


def _set(d, key, **fields):
    names = ('_', 'x0', 'y0', 'x1', 'y1')
    d[key] = tuple(fields.get(n, v) for n, v in zip(names, d[key]))


def _slot(d, ref, dx=0.0, dy=0.0):
    x, y, *size = d['fix'][ref]
    d['fix'][ref] = (x + dx, y + dy, *size)


MUTATIONS = {
    'two jacks 0.1 closer': ('next jack pad copper', lambda d: _move(d, 'J3', dy=-0.1)),
    'overlapping jacks': ('next jack body', lambda d: _move(d, 'J3', dy=-3.0)),
    'a jack turned around': ('terminal hole to the next', lambda d: _move(d, 'J3', rot=180.0)),
    'a toggle near its A jack': ('toggle body to a jack body', lambda d: _move(d, 'SW1', dy=-2.5)),
    'a toggle near its B jack': ('toggle body to a jack pad copper', lambda d: _move(d, 'SW1', dy=2.7)),
    'a jack over a toggle pad': ('jack body to a toggle pad', lambda d: _move(d, 'J1', dy=4.0)),
    'a lever without finger room': ('lever up to an 8 mm plug', lambda d: _move(d, 'SW2', dy=-0.7)),
    'a lever close to the B plug': ('lever down to an 8 mm plug', lambda d: _move(d, 'SW1', dy=2.1)),
    'a column moved sideways': ('jack body inside the panel sides', lambda d: [_move(d, r, dx=-0.1) for r in L.FRONT]),
    'a column moved up': ('pad copper to the card edge', lambda d: [_move(d, r, dy=-0.1) for r in L.FRONT]),
    'a card that is too tall': ('card height', lambda d: _set(d, 'card', y1=d['card'][4] + 0.2)),
    'a card that is too wide': ('card inside the 15.24 slot', lambda d: _set(d, 'card', x1=d['card'][3] + 0.3)),
    'a panel wider than 3HP': ('panel width', lambda d: _set(d, 'face', x1=15.3)),
    'a shifted jack hole': ('panel hole centre', lambda d: d['bores'].update(J6=(4.85, *d['bores']['J6'][1:]))),
    'a shifted toggle hole': ('panel hole centre', lambda d: d['bores'].update(SW2=(4.85, *d['bores']['SW2'][1:]))),
    'a small jack hole': ('jack thread', lambda d: d['bores'].update(J6=(*d['bores']['J6'][:2], 6.2))),
    'a wide jack hole': ('jack step', lambda d: d['bores'].update(J6=(*d['bores']['J6'][:2], 9.0))),
    'a small toggle hole': ('toggle bushing', lambda d: d['bores'].update(SW1=(*d['bores']['SW1'][:2], 5.2))),
    'a shifted screw slot': ('screw slots where', lambda d: _slot(d, 'H1', dx=-0.1)),
    'a screw slot at the side': ('beside a screw slot', lambda d: _slot(d, 'H2', dx=-0.4)),
    'a screw slot near a front part': ('screw head to a washer', lambda d: _slot(d, 'H1', dy=12.0)),
    'plugs that touch in the column': ('8 mm plug to the next plug', lambda d: _move(d, 'J3', dy=-5.5)),
    'a header closer to the jacks': ('header pad copper to a jack or toggle body', lambda d: _shift(d, 'P1', dx=-0.1)),
    'a header near the edge': ('header pad copper to the card edge', lambda d: _shift(d, 'P1', dx=0.6)),
    'a socket in the next slot': ('cable socket inside', lambda d: _shift(d, 'P1', dx=0.2)),
    'a diode under the cable socket': ('rear part to the socket or key', lambda d: _shift(d, 'D1', dy=3.0)),
    'a tall part beside the header': ('colliding bodies', lambda d: _shift(d, 'D2', dy=-9.0)),
    'a part on a jack terminal': ('rear part to a jack or toggle pad', lambda d: _shift(d, 'R3', dx=-0.5)),
    'a part on a toggle terminal': ('rear part to a jack or toggle pad', lambda d: _shift(d, 'R14', dx=-0.5)),
    'a module that reaches next door': ('next door', lambda d: _shift(d, 'P1', dx=7.0)),
    'a distant 100 nF capacitor': ('100 nF within', lambda d: _shift(d, 'C4', dy=-2.0)),
    'a distant compensation capacitor': ('compensation capacitor', lambda d: _shift(d, 'C6', dy=3.0)),
    'a distant output resistor': ('output resistor', lambda d: _shift(d, 'R15', dy=-2.0)),
    'a distant input resistor': ('1 M and 470 R', lambda d: _shift(d, 'R9', dy=6.0)),
    'a distant 10 M': ('10 M and 4.7 k', lambda d: _shift(d, 'R13', dy=5.0)),
    'a long amplifier input': ('amplifier input shorter', lambda d: d['buf'].update({'/BUF2': 50.0})),
    'a thick panel': ('drawn panel thickness', lambda d: d.update(panel_t=3.0)),
    'a thick card': ('terminal beyond the card', lambda d: d.update(card_t=3.0)),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--mutate', action='store_true')
    ap.add_argument('--report', action='store_true', help='print every value as a Markdown table')
    a = ap.parse_args()
    good = read()
    rows = measure(good)
    if a.report:
        print('| Check | Nominal | Left after allowance | Allowance |\n| --- | --- | --- | --- |')
        for name, nominal, left, why in rows:
            print(f'| {name[0].upper() + name[1:]} | {nominal:.3f} | {left:.3f} | {why} |')
    for line in reported(good):
        print('REPORT', line)
    if bad := failures(good):
        print('\n'.join(f'FAIL {b}' for b in bad))
        return 1
    print(f'PASS 3U fit: {len(rows)} checks on the committed board and panel')
    for label, (want, change) in MUTATIONS.items() if a.mutate else ():
        d = copy.deepcopy(good)
        change(d)
        hit = [f for f in failures(d) if want in f]
        if not hit:
            print(f'FAIL accepts {label}: {failures(d)}')
            return 1
        print(f'PASS rejects {label}: {hit[0]}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
