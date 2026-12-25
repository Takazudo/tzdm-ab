#!/usr/bin/env python3
"""Schematic gate for both variants, from KiCad's own ERC and netlist exports.

    python3 verify.py [--mutate]

check_nets() traces the circuit from the jacks and the header with the data sheet pin numbers below, without reading
the specification: it also runs on a board's pad nets. The netlist is then compared with the specification, and every
part with the component inventory. --mutate breaks a copy once per rule and requires the matching finding.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402

REPO = HERE.parents[2]
KICAD = '10.0.9'
INVENTORY = REPO / '.claude/skills/component-spec-audit/references/inventory.json'

# Data sheet pins. OPA2197 D package (TI SBOS737): out, in-, in+ per section; V+ 8, V- 4.
OPA = {'A': ('1', '2', '3'), 'B': ('7', '6', '5')}
OPA_VP, OPA_VM = '8', '4'
TOGGLE = {'A': '3', 'B': '1'}                       # Dailywell 2MS1: common 2; this design closes A on 3 and B on 1
TOGGLE_COMMON = '2'
CLAMP_A1, CLAMP_K2, CLAMP_MID = '1', '2', '3'       # BAV199 (Diodes DS30232): anode 1, cathode 2, series midpoint 3
CATHODE, ANODE = '1', '2'                           # D_SMA footprint: pad 1 is the cathode band
HEADER = {'-12': ('1', '2'), 'gnd': ('3', '4', '5', '6', '7', '8'), '+12': ('9', '10')}  # Doepfer A-100 10-pin bus
HEADER_OF = {'tzdm-ab-1u': 'shrouded', 'tzdm-ab-3u': 'header'}      # the 3U board is too narrow for a shroud at 3HP
SWITCHES = {'tzdm-ab-1u': 1, 'tzdm-ab-3u': 2}
KINDS = {'HYCW-PJ301CM-146B': 'jack', '2MS1T1B1M2QES-5': 'toggle', 'OPA2197IDR': 'opamp', 'BAV199-7-F': 'clamp', 'SS14-E3/61T': 'schottky',
         '1206L016WR': 'fuse', 'PZ254V-12-10P': 'header', 'IDC2.54-01-05PZS': 'shrouded', 'RC0603FR-07470RL': '470', 'RC0603FR-071ML': '1M',
         'RC0603FR-0710ML': '10M', 'RC0603FR-0710KL': '10k', 'RC0603FR-074K7L': '4.7k', 'RC1206FR-071KL': '1k',
         'CL10C102JB8NNNC': 'comp', 'CC0603KRX7R9BB104': '100n', 'CL31A106KBHNNNE': '10u'}
FIELDS = ('MPN', 'Manufacturer', 'LCSC')


def kicad(*args) -> str:
    r = subprocess.run(['kicad-cli', *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'kicad-cli {" ".join(map(str, args))} failed: {r.stdout}{r.stderr}')
    return r.stdout.strip()


def read_netlist(path: Path):
    """({net name: set of (ref, pin)}, {ref: (MPN, manufacturer, LCSC code, footprint)})."""
    root = ET.parse(path).getroot()
    nets = {n.get('name'): {(x.get('ref'), x.get('pin')) for x in n.iter('node')} for n in root.iter('net')}
    parts = {c.get('ref'): (*(c.findtext(f'fields/field[@name="{f}"]') or '' for f in FIELDS), c.findtext('footprint').split(':')[-1])
             for c in root.iter('comp')}
    return nets, parts


class Trace:
    """Follows nets through parts, and collects findings instead of stopping."""

    def __init__(self, nets, kinds):
        self.nets, self.kinds, self.errors = nets, kinds, []
        self.at = {node: name for name, nodes in nets.items() for node in nodes}

    def need(self, ok, message):
        if not ok:
            self.errors.append(message)
        return ok

    def on(self, net, kind):
        """Pins of one kind of part on a net."""
        return sorted(n for n in self.nets.get(net, ()) if self.kinds.get(n[0]) == kind)

    def through(self, net, kind, label):
        """(reference, net on the other side) of the only two-pin part of this kind on a net."""
        found = self.on(net, kind)
        if not self.need(len(found) == 1, f'{label}: expected one {kind} on {net}, found {[r for r, _ in found]}'):
            return None, None
        ref, pin = found[0]
        return ref, self.at.get((ref, '2' if pin == '1' else '1'))

    def members(self, net, want, label):
        self.need(self.nets.get(net, set()) == set(want),
                  f'{label}: {net} holds {sorted(self.nets.get(net, set()) ^ set(want))} more or less than expected')


def check_nets(variant: str, nets: dict[str, set], kinds: dict[str, str] | None = None) -> list[str]:
    """Findings of the circuit rules on {net name: {(ref, pin)}}, from a schematic or from board pads."""
    kinds = kinds or {ref: KINDS[p['MPN']] for ref, p in spec.placed(variant).items()}
    t = Trace(nets, kinds)
    gnd, vcc, vee = spec.GLOBAL
    header = [r for r, k in kinds.items() if k == HEADER_OF[variant]]
    if not t.need(len(header) == 1, f'expected one header of the kind {HEADER_OF[variant]!r}, found {header}'):
        return [f'{variant}: {e}' for e in t.errors]
    rail = {name: {t.at.get((header[0], p)) for p in pins} for name, pins in HEADER.items()}
    t.need(rail['gnd'] == {gnd}, f'header ground pins are on {rail["gnd"]}')
    for name, supply, first, second in (('+12', vcc, ANODE, CATHODE), ('-12', vee, CATHODE, ANODE)):
        if not t.need(len(rail[name]) == 1, f'header {name} V pins are on {rail[name]}'):
            continue
        raw = next(iter(rail[name]))
        ref, middle = t.through(raw, 'schottky', f'{name} V entry')
        if ref is None:
            continue
        t.need(t.at.get((ref, first)) == raw and t.at.get((ref, second)) == middle, f'{name} V entry: {ref} is reversed')
        t.members(raw, [(header[0], p) for p in HEADER[name]] + [(ref, first)], f'{name} V entry')
        fuse, end = t.through(middle, 'fuse', f'{name} V entry')
        t.need(end == supply, f'{name} V entry: the fuse feeds {end}, not {supply}')
        t.members(middle, [(ref, second), (fuse, '1')], f'{name} V entry')
        bulk = [r for r, _ in t.on(supply, '10u') if {t.at.get((r, '1')), t.at.get((r, '2'))} == {supply, gnd}]
        t.need(len(bulk) == 1, f'{supply} has bulk capacitors {bulk}')

    owner, sections = {}, {}
    t.need(len(spec.switches(variant)) == SWITCHES[variant], f'expected {SWITCHES[variant]} switches')
    for name, panel in spec.switches(variant).items():
        out_jack, toggle = panel['OUT'], panel['SW']
        mine = set(panel.values())
        for side in 'AB':
            jack, label = panel[side], f'{name} IN {side}'
            tip = t.at.get((jack, 'T'))
            load, end = t.through(tip, '1M', f'{label}, jack side')
            t.need(end == gnd, f'{label}: the 1M load ends on {end}')
            series, sel = t.through(tip, '470', label)
            t.members(tip, [(jack, 'T'), *(n for n in nets.get(tip, ()) if n[0] in (load, series))], f'{label} tip')
            t.need(t.at.get((toggle, TOGGLE[side])) == sel, f'{label}: {toggle} pin {TOGGLE[side]} is on {t.at.get((toggle, TOGGLE[side]))}, not {sel}')
            t.members(sel, [(toggle, TOGGLE[side]), *(n for n in nets.get(sel, ()) if n[0] == series)], f'{label} contact')
            t.need(t.at.get((jack, 'TN')) == gnd, f'{jack}: switch contact is on {t.at.get((jack, "TN"))}, expected {gnd}')
            mine |= {load, series}
        com = t.at.get((toggle, TOGGLE_COMMON))
        hold, end = t.through(com, '10M', f'{name} common')
        t.need(end == gnd, f'{name}: the 10M ends on {end}')
        series, bus = t.through(com, '4.7k', f'{name} common')
        t.members(com, [(toggle, TOGGLE_COMMON), *(n for n in nets.get(com, ()) if n[0] in (hold, series))], f'{name} common')
        clamps = t.on(bus, 'clamp')
        t.need([p for _, p in clamps] == [CLAMP_MID], f'{name}: clamp pins {clamps} on the op amp input')
        for d, _ in clamps:
            t.need(t.at.get((d, CLAMP_A1)) == vee and t.at.get((d, CLAMP_K2)) == vcc, f'{name}: clamp {d} is not between the rails')
        mine |= {hold, series, *(d for d, _ in clamps)}

        out = t.at.get((out_jack, 'T'))
        r_out, drive = t.through(out, '1k', f'{name} OUT')
        r_fb, sense = t.through(out, '10k', f'{name} OUT feedback')
        section = [(u, s) for u, k in kinds.items() if k == 'opamp' for s, pins in OPA.items() if t.at.get((u, pins[0])) == drive]
        if t.need(len(section) == 1, f'{name} OUT: {drive} is not one op amp output'):
            u, s = section[0]
            o, i, p = OPA[s]
            t.need(sections.setdefault((u, s), name) == name, f'{u} section {s} drives two switches')
            t.need(t.at.get((u, OPA_VP)) == vcc and t.at.get((u, OPA_VM)) == vee, f'{name}: {u} supply pins are wrong')
            t.need(t.at.get((u, i)) == sense, f'{name} OUT: feedback does not return to {u} pin {i}')
            t.need(t.at.get((u, p)) == bus, f'{name} OUT: {u} pin {p} is not on the switched input')
            cap, end = t.through(drive, 'comp', f'{name} OUT compensation')
            t.need(end == sense, f'{name} OUT: compensation ends on {end}')
            t.members(bus, [(u, p), *clamps, *(n for n in nets.get(bus, ()) if n[0] == series)], f'{name} op amp input')
            t.members(drive, [(u, o), *(n for n in nets.get(drive, ()) if n[0] in (r_out, cap))], f'{name} OUT drive')
            t.members(sense, [(u, i), *(n for n in nets.get(sense, ()) if n[0] in (r_fb, cap))], f'{name} OUT feedback')
            mine |= {cap}
        t.members(out, [(out_jack, 'T'), *(n for n in nets.get(out, ()) if n[0] in (r_out, r_fb))], f'{name} OUT tip')
        contact = t.at.get((out_jack, 'TN'))
        t.need(contact is None or (len(nets[contact]) == 1 and contact.startswith('unconnected-')), f'{out_jack}: switch contact is on {contact}')
        for jack in (panel['A'], panel['B'], out_jack):
            t.need(t.at.get((jack, 'S')) == gnd, f'{jack}: sleeve is on {t.at.get((jack, "S"))}')
        for ref in (mine | {r_out, r_fb}) - {None}:
            t.need(owner.setdefault(ref, name) == name, f'{ref} is shared by {owner[ref]} and {name}')
    amps = [r for r, k in kinds.items() if k == 'opamp']
    for u in amps:
        for s, (o, i, p) in OPA.items():
            if (u, s) not in sections:
                t.need(t.at.get((u, p)) == gnd and t.at.get((u, o)) == t.at.get((u, i)), f'spare section {s} of {u} is not parked on ground')
                t.members(t.at.get((u, o)), [(u, o), (u, i)], f'spare section {s} of {u}')
    for net, nodes in nets.items():
        shared = {owner[r] for r, _ in nodes if r in owner}
        t.need(len(shared) < 2 or net in spec.GLOBAL, f'{net} joins switches {sorted(shared)}')
    for supply in (vcc, vee):
        n = sum(1 for r, _ in t.on(supply, '100n') if gnd in (t.at.get((r, '1')), t.at.get((r, '2'))))
        t.need(n == len(amps), f'{supply} has {n} decoupling capacitors for {len(amps)} op amps')
    return [f'{variant}: {e}' for e in t.errors]


def inventory(variant: str) -> dict[str, tuple]:
    out = {}
    for line in json.loads(INVENTORY.read_text())['lines']:
        out |= {p['refdes']: (line['mpn'], line['manufacturer'], line['lcsc']) for p in line['placements'] if p['board'] == variant and not p['dnp']}
    return out


def check(root: Path, variant: str, erc=True) -> list[str]:
    sch = root / 'hardware' / variant / 'cad' / f'{variant}.kicad_sch'
    errors = []
    with tempfile.TemporaryDirectory() as d:
        if erc:
            kicad('sch', 'erc', '--severity-all', '--format', 'json', '-o', f'{d}/erc.json', sch)
            report = json.loads(Path(f'{d}/erc.json').read_text())
            errors += [f'{variant}: ERC {v["type"]}: {v["description"]}' for s in report['sheets'] for v in s['violations']]
        kicad('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', f'{d}/net.xml', sch)
        nets, parts = read_netlist(Path(f'{d}/net.xml'))
    unknown = {r: p[0] for r, p in parts.items() if p[0] not in KINDS}
    if unknown:
        return errors + [f'{variant}: unknown parts {unknown}']
    errors += check_nets(variant, nets, {r: KINDS[p[0]] for r, p in parts.items()})
    at = {node: name for name, nodes in nets.items() for node in nodes}
    for pin, want in spec.nets(variant).items():
        have = at.pop(pin, None)
        if have != want and not (want is None and (have or '').startswith('unconnected-')):
            errors.append(f'{variant}: {pin} is on {have}, the specification says {want}')
    errors += [f'{variant}: unexpected pin {pin}' for pin in at]
    if (want := {r: (p['MPN'], p['Manufacturer'], p['LCSC'], p['footprint']) for r, p in spec.placed(variant).items()}) != parts:
        errors.append(f'{variant}: parts differ from the specification: {sorted(set(parts.items()) ^ set(want.items()))}')
    if (listed := inventory(variant)) != (have := {r: p[:3] for r, p in parts.items()}):
        errors.append(f'{variant}: parts differ from the inventory: {sorted(set(have.items()) ^ set(listed.items()))}')
    return errors


def move(node, net):
    """Mutation: put one pin on another net. Nets are named by one of their pins."""
    def change(nets):
        target = next(k for k, v in nets.items() if net in v or k == net)
        for nodes in nets.values():
            nodes.discard(node)
        nets[target].add(node)
    return change


def swap_pins(a, b):
    """Mutation: exchange the nets of two pins."""
    def change(nets):
        x, y = (next(k for k, v in nets.items() if n in v) for n in (a, b))
        nets[x].remove(a), nets[y].remove(b), nets[x].add(b), nets[y].add(a)
    return change


def swap(ref):
    return swap_pins((ref, '1'), (ref, '2'))


def join(a, b):
    def change(nets):
        x, y = (next(k for k, v in nets.items() if n in v) for n in (a, b))
        nets[x] |= nets.pop(y)
    return change


# variant: rule: (expected finding, change to its netlist)
MUTATIONS = {'tzdm-ab-3u': {
    'the 1M behind the 470': (r'S1 IN A, jack side: expected one 1M', move(('R3', '1'), ('R1', '2'))),
    'A and B exchanged at the toggle': (r'S1 IN A: SW1 pin 3 is on', swap_pins(('SW1', '3'), ('SW1', '1'))),
    'common and throw exchanged': (r'S1 IN A: SW1 pin 3 is on', swap_pins(('SW1', '3'), ('SW1', '2'))),
    'IN A without its own 470': (r'S1 IN A: expected one 470', join(('J1', 'T'), ('SW1', '3'))),
    'the 10M on the op amp input': (r'S1 common: expected one 10M', move(('R5', '1'), ('R6', '2'))),
    'the 10M to a rail': (r'the 10M ends on VCC', move(('R5', '2'), 'VCC')),
    'IN B normalled to IN A': (r'J2: switch contact is on', move(('J2', 'TN'), ('J1', 'T'))),
    'IN A of switch 2 normalled to switch 1': (r'J4: switch contact is on', move(('J4', 'TN'), ('J1', 'T'))),
    'a connected OUT contact': (r'J6: switch contact is on', move(('J6', 'TN'), ('J3', 'T'))),
    'a sleeve off ground': (r'J3: sleeve is on', move(('J3', 'S'), ('J2', 'T'))),
    'both outputs joined': (r'S1 OUT: expected one 1k', join(('J3', 'T'), ('J6', 'T'))),
    'both common contacts joined': (r'S1 common: expected one 10M', join(('SW1', '2'), ('SW2', '2'))),
    'both op amp inputs joined': (r"clamp pins .*'D3'.*'D4'", join(('D3', '3'), ('D4', '3'))),
    'feedback from the wrong side of the 1k': (r'S1 OUT feedback: expected one 10k', move(('R8', '1'), ('U1', '1'))),
    'feedback to the other section': (r'S1 OUT: feedback does not return', swap_pins(('R8', '2'), ('R16', '2'))),
    'a compensation capacitor on the other section': (r'S1 OUT: compensation ends on', move(('C5', '2'), ('U1', '6'))),
    'swapped op amp inputs': (r'S1 OUT: feedback does not return', swap_pins(('U1', '2'), ('U1', '3'))),
    'swapped op amp supplies': (r'U1 supply pins are wrong', swap_pins(('U1', '8'), ('U1', '4'))),
    'a reversed clamp': (r'clamp D3 is not between the rails', swap('D3')),
    'a reversed Schottky on +12 V': (r'\+12 V entry: D1 is reversed', swap('D1')),
    'a reversed Schottky on -12 V': (r'-12 V entry: D2 is reversed', swap('D2')),
    'swapped header rails': (r'entry: D[12] is reversed', lambda n: [swap_pins(('P1', a), ('P1', b))(n) for a, b in (('1', '9'), ('2', '10'))]),
    'a header ground pin on a rail': (r'header ground pins', move(('P1', '3'), ('P1', '1'))),
    'a missing decoupling capacitor': (r'VEE has 0 decoupling', move(('C4', '2'), 'GND')),
}, 'tzdm-ab-1u': {
    'a floating spare section': (r'spare section B of U1 is not parked', move(('U1', '5'), ('U1', '7'))),
    'a spare section on the switched input': (r'spare section B of U1 is not parked', move(('U1', '5'), ('U1', '3'))),
}}


def netlist_of(variant: str) -> dict[str, set]:
    clean: dict[str, set] = {}
    for pin, net in spec.nets(variant).items():
        clean.setdefault(net or f'unconnected-({pin[0]}-{pin[1]})', set()).add(pin)
    return clean


def mutate() -> int:
    for variant, rules in MUTATIONS.items():
        clean = netlist_of(variant)
        assert not check_nets(variant, clean), check_nets(variant, clean)
        for label, (pattern, change) in rules.items():
            nets = {k: set(v) for k, v in clean.items()}
            change(nets)
            found = [e for e in check_nets(variant, nets) if re.search(pattern, e)]
            if not found:
                print(f'FAIL accepts {label}: {check_nets(variant, nets)}')
                return 1
            print(f'PASS rejects {label}: {found[0]}')
    for variant in MUTATIONS:       # the header kinds exchanged between the variants
        other = {'header': 'shrouded', 'shrouded': 'header'}
        kinds = {ref: other.get(KINDS[p['MPN']], KINDS[p['MPN']]) for ref, p in spec.placed(variant).items()}
        if not any('expected one header' in e for e in check_nets(variant, netlist_of(variant), kinds)):
            print(f'FAIL accepts the wrong header on {variant}')
            return 1
        print(f'PASS rejects the wrong header on {variant}')
    # The same rules on edited schematic files, to prove that the KiCad export path reaches them.
    files = {
        'a schematic with an open contact': (r'SW1 pin 3 is on|expected one 470', 'switch', '(label "A_SEL"', '(label "OPEN"', 1),
        'a schematic with another resistor': (r'differ from the inventory', 'switch', '"RC1206FR-071KL"', '"RC0603FR-0710KL"', 0),
    }
    for label, (pattern, sheet, old, new, nth) in files.items():
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(REPO / 'hardware', Path(d) / 'hardware', ignore=shutil.ignore_patterns('fab', 'assembly', 'drawings', '*.glb'))
            path = Path(d) / f'hardware/shared/{sheet}.kicad_sch'
            pieces = path.read_text().split(old)
            assert len(pieces) > nth + 1, f'{label}: {old} is not in the sheet'
            path.write_text(old.join(pieces[:nth + 1]) + new + old.join(pieces[nth + 1:]))
            found = [e for e in check(Path(d), 'tzdm-ab-3u', erc=False) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}')
            return 1
        print(f'PASS rejects {label}: {found[0][:160]}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--mutate', action='store_true')
    a = ap.parse_args()
    if (v := kicad('version')) != KICAD:
        raise SystemExit(f'requires KiCad {KICAD}, found {v}')
    with ThreadPoolExecutor() as pool:
        errors = [e for found in pool.map(lambda v: check(REPO, v), spec.VARIANTS) for e in found]
    for e in errors:
        print('FAIL', e)
    if errors:
        return 1
    print(f'PASS schematics: {len(spec.VARIANTS)} variants, ERC empty, circuit rules, specification and inventory agree')
    return mutate() if a.mutate else 0


if __name__ == '__main__':
    raise SystemExit(main())
