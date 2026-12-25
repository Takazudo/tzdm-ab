#!/usr/bin/env python3
"""Simulate one A/B switch with its power entry, and write results.json.

    python3 hardware/shared/sim/run.py            # fetch the TI model if needed, run every gate, write results.json
    python3 hardware/shared/sim/run.py --check    # offline: the recorded results belong to the current circuit

The deck is built from gen/spec.py (the 1U variant). TI's licence does not allow redistribution, so the op amp model
stays in the git-ignored cache and only its URL and hashes are recorded here. Needs ngspice 42.
"""
from __future__ import annotations

import argparse
import cmath
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / 'gen'))
import spec  # noqa: E402
from verify import OPA, OPA_VM, OPA_VP, TOGGLE, TOGGLE_COMMON  # noqa: E402

VARIANT = 'tzdm-ab-1u'
RESULTS = HERE / 'results.json'
CACHE = ROOT / '.circuit-cache/models/SBOMA34'
MODEL = {'part': 'OPA2197IDR (the model covers OPAx197)', 'title': 'TI OPAx197 PSpice Model (Rev. D), Final 1.3',
         'url': 'https://www.ti.com/lit/zip/SBOMA34',
         'zip_sha256': '9e55fcaa23d54cee025dda3fa9872b11c41c531f82e0802c2b93d51e943666e5',
         'file': 'OPAx197.LIB', 'file_sha256': 'fc5b020e63346e511bd808bf41c856b0150b000bcf8a41fe00eeececb1f422a5'}
# The model's noise generators have zero DC, AC and transient output but stall ngspice's operating point search.
NOISE = re.compile(r'(?s)\.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0\.1 GLF=0\.1352 RNV=35\.8\n.*?\.ENDS  VNSE_OPAx197')
NOISELESS = '.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0.1 GLF=0.1352 RNV=35.8\nVNOISELESS 1 2 0\n.ENDS  VNSE_OPAx197'

VOS_MAX = 100e-6          # OPA2197 offset limit at 25 C (SBOS737)
FUSE_R = 4.5              # 1206L016 R1max, one hour after reflow or a trip
R_1206_W, R_0603_W = 0.25, 0.10     # RC1206 and RC0603 ratings at 70 C
CLAMP_A, OPA_IN_A = 0.160, 0.010    # BAV199 single-diode continuous current, OPA2197 input current limit
IQ_MAX = 2 * 1.5e-3       # two amplifiers, full temperature range
CONTACT_R, OPEN_R = 0.02, 1e9       # Dailywell 2M catalogue: 20 mohm maximum initially, 1000 Mohm minimum insulation
CONTACT_C = 3e-12         # assumed capacitance across an open contact: the catalogue gives none
SOURCE_R = 1e3            # usual output impedance of a module
CABLES = (0, 100e-12, 330e-12, 1e-9, 3.3e-9, 10e-9)
CANDIDATES = (470e-12, 1e-9, 2.2e-9)
SWITCH = spec.switches(VARIANT)['S1']
OUT = SWITCH['OUT']


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def circuit_digest() -> str:
    """Hash of everything the deck is built from: values, nets and this file's model constants."""
    parts = {r: p['value'] for r, p in spec.placed(VARIANT).items()}
    nets = sorted((r, p, n or '') for (r, p), n in spec.nets(VARIANT).items())
    return sha(json.dumps([parts, nets, FUSE_R, VOS_MAX, CONTACT_R, OPEN_R, CONTACT_C, SOURCE_R, MODEL['file_sha256'], sha((HERE / 'diodes.lib').read_bytes())]).encode())


def model() -> Path:
    zipped = CACHE / 'SBOMA34.zip'
    if not zipped.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(MODEL['url'], headers={'User-Agent': 'Mozilla/5.0'})
        zipped.write_bytes(urllib.request.urlopen(request, timeout=60).read())
    data = zipped.read_bytes()
    if sha(data) != MODEL['zip_sha256']:
        raise SystemExit('NOT RUN: the TI model archive differs from the recorded hash; review the new revision')
    text = zipfile.ZipFile(io.BytesIO(data)).read(MODEL['file'])
    if sha(text) != MODEL['file_sha256']:
        raise SystemExit('NOT RUN: the TI model file differs from the recorded hash')
    patched, count = NOISE.subn(NOISELESS, text.decode('latin-1').replace('\r\n', '\n'))
    if count != 1:
        raise SystemExit('NOT RUN: the noise generator patch does not apply')
    out = CACHE / 'patched.lib'
    out.write_text(patched, encoding='latin-1')
    return out


def value(text: str) -> float:
    number, unit = re.match(r'([\d.]+)([pnukM]?)', text).groups()
    return float(number) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'k': 1e3, 'M': 1e6, '': 1}[unit]


def node(net: str | None) -> str:
    return '0' if net == spec.GND else re.sub(r'\W+', '_', net or 'nc').strip('_').lower()


def net(ref: str, pin: str) -> str:
    return node(spec.nets(VARIANT)[ref, pin])


def deck(library: Path, control: str, a='DC 0', b='DC 0', lever='A', rail=12.0, vos=0.0, comp=None, load=(100e3, 0), source_r=1e-3,
         loop=False, off=False) -> str:
    """a, b: sources behind source_r at the two inputs. lever: closed side, or {side: PWL control} (1 is closed).
    load: (ohm, farad) at OUT. loop: put the loop-gain injection sources at the driver output."""
    placed = spec.placed(VARIANT)
    lines = [f'* {VARIANT}', f'.include "{library}"', f'.include "{HERE / "diodes.lib"}"',
             # Gear: trapezoidal integration collapses on the model's 1 F internal nodes (found in tzdm-ao).
             '.options method=gear abstol=1e-10', f'.model CONTACT SW(VT=0.5 VH=0 RON={CONTACT_R} ROFF={OPEN_R:g})']
    source = {'9': f'DC {0 if off else rail}', '1': f'DC {0 if off else -rail}'}
    for ref, p in placed.items():
        kind = p['MPN']
        if kind == 'HYCW-PJ301CM-146B':
            if ref == OUT:
                lines.append(f'RLOAD {net(ref, "T")} 0 {load[0]:g}')
                if load[1]:
                    lines.append(f'CLOAD {net(ref, "T")} 0 {load[1]:g}')
            else:
                side = 'A' if ref == SWITCH['A'] else 'B'
                lines += [f'VIN{side} src{side} 0 {a if side == "A" else b}', f'RS{side} src{side} {net(ref, "T")} {source_r:g}']
        elif ref == SWITCH['SW']:
            for side, pin in TOGGLE.items():
                x, y = net(ref, pin), net(ref, TOGGLE_COMMON)
                lines.append(f'CCONTACT{side} {x} {y} {CONTACT_C:g}')
                if isinstance(lever, dict):
                    lines += [f'VLEVER{side} lever{side} 0 {lever[side]}', f'SCONTACT{side} {x} {y} lever{side} 0 CONTACT']
                else:       # a resistor: ngspice's small-signal analysis treats a closed switch element as open
                    lines.append(f'RCONTACT{side} {x} {y} {CONTACT_R if side == lever else OPEN_R:g}')
        elif kind == 'IDC2.54-01-05PZS':
            # With the module off, the supply rails of the case are taken as shorted to ground.
            lines += [f'VRAIL{pin} {net(ref, pin)} 0 {dc}' for pin, dc in source.items()]
        elif kind == 'OPA2197IDR' and off:
            continue      # the model has no unpowered state; the source current bounds the input current instead
        elif kind == 'OPA2197IDR':
            for s, (o, i, q) in OPA.items():
                drive = net(ref, o)
                own = f'{drive}_amp' if loop and drive == DRIVE else None
                lines += [f'VOS{s} vp{s} {net(ref, q)} DC {vos:g}', f'VIM{s} vm{s} {net(ref, i)} DC 0',
                          f'X{s} vp{s} vm{s} {net(ref, OPA_VP)} {net(ref, OPA_VM)} {own or drive} OPAx197']
                if own:
                    lines += [f'VINJ {own} {drive} DC 0 AC 1', f'IINJ 0 {drive} DC 0 AC 0']
        elif kind == 'BAV199-7-F':
            lines += [f'VCLAMP {net(ref, "3")} mid DC 0', f'X{ref}L {net(ref, "1")} mid BAV199_LEAK', f'X{ref}H mid {net(ref, "2")} BAV199_LEAK']
        elif kind == 'SS14-E3/61T':
            lines.append(f'D{ref} {net(ref, "2")} {net(ref, "1")} D_SS14_TYP')
        elif kind == '1206L016WR':
            lines.append(f'R{ref} {net(ref, "1")} {net(ref, "2")} {FUSE_R}')
        elif ref[0] == 'R':
            lines.append(f'{ref} {net(ref, "1")} {net(ref, "2")} {value(p["value"]):g}')
        elif ref[0] == 'C':
            c = comp if comp and p['MPN'] == 'CL10C102JB8NNNC' else value(p['value'])
            lines.append(f'{ref} {net(ref, "1")} {net(ref, "2")} {c:g}')
        else:
            raise SystemExit(f'no model for {ref} {kind}')
    return '\n'.join([*lines, '.control', 'set numdgt=12', control, '.endc', '.end']) + '\n'


def spice(text: str) -> list[list[float]]:
    """Rows of numbers that the deck wrote to out.txt with wrdata."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / '.spiceinit').write_text('set ngbehavior=psa\nset num_threads=1\nset noaskquit\n')
        (Path(d) / 'deck.cir').write_text(text)
        r = subprocess.run(['ngspice', '-b', 'deck.cir'], cwd=d, capture_output=True, text=True, timeout=300, env=dict(os.environ, HOME=d))
        files = sorted(Path(d).glob('out*'))
        if not files or re.search(r'(?m)^Error|Timestep too small|aborted', r.stdout + r.stderr):
            raise RuntimeError('ngspice failed:\n' + (r.stdout + r.stderr)[-2500:])
        return [[[float(v) for v in line.split()] for line in f.read_text().splitlines() if line.strip()] for f in files]


DRIVE = net('U1', OPA['A'][0])
V_OUT, V_DRIVE = f'v({net(OUT, "T")})', f'v({DRIVE})'
V_IN = {side: f'v({net(SWITCH[side], "T")})' for side in 'AB'}
SERIES = {side: next(r for r, p in spec.placed(VARIANT).items() if p['MPN'] == 'RC0603FR-07470RL' and spec.nets(VARIANT)[r, '1'] == spec.nets(VARIANT)[SWITCH[side], 'T'])
          for side in 'AB'}
V_SERIES = {side: f'v({net(r, "1")},{net(r, "2")})' for side, r in SERIES.items()}


def transient(library, names, stop='5m', **kw) -> list[list[float]]:
    """Rows of (time, values) with supplies that rise in 1 ms."""
    for step in ('10u', '7u', '4u', '2u', '1u'):          # the model sometimes needs another time grid to converge
        text = deck(library, f'tran {step} {stop} uic\nwrdata out ' + ' '.join(names), **kw)
        text = re.sub(r'(?m)^(VRAIL.*) DC (\S+)$', r'\1 PWL(0 0 1m \2)', text)
        try:
            return [[row[0], *row[1::2]] for row in spice(text)[0]]          # wrdata repeats the time before every value
        except RuntimeError as problem:
            failure = problem
    raise failure


def dc(library, names, a=0.0, b=0.0, **kw) -> list[float]:
    """Settled values after the supplies rise in 1 ms and the inputs ramp to a and b from 2 to 3 ms.

    A direct operating point at 10 V can land on a second solution of the TI model with the output near 2 V. A real start
    does not reach it: this ramp and a start with the inputs already present both settle correctly."""
    ramp = lambda v: f'PWL(0 0 2m 0 3m {v:g})'
    return transient(library, names, a=ramp(a), b=ramp(b), **kw)[-1][1:]


def power_up(library, volts: float) -> float:
    """Output error after the supplies rise with the input already at volts."""
    row = transient(library, [V_IN['A'], V_OUT], a=f'DC {volts}', rail=11.4)[-1]
    return abs(row[2] - row[1])


def loop_gain(library, comp, cable):
    """(phase margin, crossover) by Middlebrook's double injection at the driver output."""
    # Voltage injection gives Tv from the two sides of VINJ, current injection gives Ti from the two currents.
    control = (f'ac dec 200 1k 100meg\nlet tv=-v({DRIVE}_amp)/v({DRIVE})\nwrdata out1 tv\n'
               f'alter vinj ac=0\nalter iinj ac=1\nac dec 200 1k 100meg\nlet ti=-i(vinj)/(i(vinj)+1)\nwrdata out2 ti')
    v, i = spice(deck(library, control, comp=comp, load=(100e3, cable), loop=True))
    points = []
    for (f, a, b), (_, c, d) in zip(v, i):
        tv, ti = complex(a, b), complex(c, d)
        points.append((f, (tv * ti - 1) / (tv + ti + 2)))
    phase, last = 0.0, None
    for n, (f, t) in enumerate(points):
        phase = cmath.phase(t) if last is None else phase + cmath.phase(t / last)
        last = t
        if abs(t) < 1:
            return math.degrees(phase) + 180, f
    raise RuntimeError('no crossover')


def response(library, side='A', **kw) -> tuple[float, float]:
    """(level at 20 kHz, peak up to 1 MHz) in dB of OUT for 1 V at one source, with the lever at A."""
    rows = spice(deck(library, f'ac dec 100 10 1meg\nwrdata out {V_OUT}', **{side.lower(): 'DC 0 AC 1'}, **kw))[0]
    gain = [(f, 20 * math.log10(abs(complex(x, y)))) for f, x, y in rows]
    return min(gain, key=lambda g: abs(math.log(g[0] / 20e3)))[1], max(g for _, g in gain)


def lever_move(library, volts: float, source_r: float) -> dict:
    """+volts at A and -volts at B. The lever leaves A at 5 ms, both contacts stay open for 5 ms, both close for 1 ms, then only B."""
    names = [V_OUT, V_IN['B'], V_DRIVE, *V_SERIES.values()]
    lever = {'A': 'PWL(0 1 5m 1 5.001m 0 10m 0 10.001m 1 11m 1 11.001m 0)', 'B': 'PWL(0 0 10m 0 10.001m 1)'}
    rows = transient(library, names, stop='16m', a=f'PWL(0 0 2m 0 3m {volts:g})', b=f'PWL(0 0 2m 0 3m {-volts:g})', lever=lever, source_r=source_r, rail=12.6)
    both = [r for r in rows if 10.1e-3 < r[0] < 10.9e-3]
    opened = [r for r in rows if 9e-3 < r[0] < 9.9e-3]
    return {'peak': max(abs(v) for r in rows for v in (r[1], r[3])), 'final': abs(rows[-1][1] - rows[-1][2]), 'open': max(abs(r[1]) for r in opened),
            'series': max(abs(v) for r in both for v in r[4:]) / value(spec.LINES['470'][2])}


def gates(library: Path) -> dict:
    chosen, r470 = value(spec.LINES['comp'][2]), value(spec.LINES['470'][2])
    jobs, pool = {}, ThreadPoolExecutor(os.cpu_count())
    for rail in (11.4, 12.0, 12.6):
        for v in (-5, -2.5, 0, 2.5, 5):
            for vos in (-VOS_MAX, VOS_MAX):
                for side in 'AB':       # the other input carries the opposite voltage
                    inputs = {'a': v, 'b': -v} if side == 'A' else {'a': -v, 'b': v}
                    jobs['dc', rail, v, vos, side] = pool.submit(dc, library, [V_IN[side], V_OUT], rail=rail, vos=vos, lever=side, **inputs)
    for v in (-10, 10):
        jobs['range', v] = pool.submit(dc, library, [V_IN['A'], V_OUT], a=v, rail=11.4)
        jobs['power-up', v] = pool.submit(power_up, library, v)
    for comp in CANDIDATES:
        jobs['response', comp] = pool.submit(response, library, comp=comp, load=(100e3, 1e-9))
        for cable in CABLES:
            jobs['loop', comp, cable] = pool.submit(loop_gain, library, comp, cable)
    jobs['isolation',] = pool.submit(response, library, 'B', source_r=SOURCE_R)
    for ohm in (SOURCE_R, 1e-3):
        jobs['lever', ohm] = pool.submit(lever_move, library, 10, ohm)
    supply = ['i(vrail9)', 'i(vrail1)']
    jobs['quiescent',] = pool.submit(dc, library, supply)
    for v in (-10, 10):
        jobs['short', v] = pool.submit(dc, library, [V_OUT, V_DRIVE, *supply], a=v, rail=12.6, load=(1e-3, 0))
    for v in (-12, 12):
        for side in 'AB':
            jobs['off', v, side] = pool.submit(dc, library, ['i(vclamp)', f'i(vin{side.lower()})'], off=True, lever=side, **{side.lower(): v})
    r = {k: j.result() for k, j in jobs.items()}

    table = {}
    def gate(name, limit, result, passed, **detail):
        table[name] = {'limit': limit, 'result': result, 'status': 'PASS' if passed else 'FAIL', **detail}
    pick = lambda name: {k[1:]: v for k, v in r.items() if k[0] == name}
    where, (vin, vout) = max(pick('dc').items(), key=lambda kv: abs(kv[1][1] - kv[1][0]))
    err = abs(vout - vin)
    gate('DC error, selected IN jack to OUT jack, both lever positions, +/-5 V, 100 k load, 11.4 to 12.6 V rails',
         '0.5 mV or less, offset limit included, the opposite voltage at the other input', f'{err * 1e3:.3f} mV', err <= 0.5e-3,
         worst=f'lever {where[3]}, rails {where[0]} V, input {where[1]} V, offset {where[2] * 1e6:.0f} uV')
    err = max(abs(o - i) for i, o in pick('range').values())
    gate('Range, +/-10 V into 100 k at 11.4 V rails', 'no clipping (error 1 mV or less)', f'{err * 1e3:.3f} mV', err <= 1e-3)
    cable, (pm, fc) = min(((k[1], v) for k, v in pick('loop').items() if k[0] == chosen), key=lambda kv: kv[1][0])
    gate('Loop phase margin, 0 to 10 nF', '45 degrees or more', f'{pm:.1f} degrees', pm >= 45, worst=f'{cable * 1e9:g} nF, crossover {fc / 1e6:.2f} MHz')
    level, peak = r['response', chosen]
    gate('Response at 20 kHz with 1 nF', 'within 0.5 dB', f'{level:+.3f} dB', abs(level) <= 0.5, peak=f'{peak:+.2f} dB up to 1 MHz')
    level = r['isolation',][0]
    gate('Unselected input at OUT, 20 kHz, 1 k sources', '-60 dB or less', f'{level:.1f} dB', level <= -60,
         note=f'{CONTACT_C * 1e12:.0f} pF across the open contact is an assumption: the catalogue gives no value. Wiring and board coupling are not included.')
    usual, stiff = r['lever', SOURCE_R], r['lever', 1e-3]
    gate('Lever moved with +10 V at A and -10 V at B, 1 k sources: both contacts open, then both closed', 'output within the rails and settled to 1 mV on the new input',
         f'peak {usual["peak"]:.2f} V, final error {usual["final"] * 1e3:.3f} mV', usual['peak'] <= 12.6 and usual['final'] <= 1e-3,
         note='Whether the contacts of the toggle ever touch at the same time is not in its catalogue. '
              f'With both contacts open the output is within {usual["open"] * 1e3:.2f} mV of 0 V after 4 ms.')
    amp = max(abs(d - o) / 1e3 for o, d, *_ in pick('short').values())
    gate('OUT shorted to GND, +/-10 V input, 12.6 V rails', f'1 k below {R_1206_W} W', f'{amp ** 2 * 1e3:.3f} W', amp ** 2 * 1e3 <= R_1206_W, current=f'{amp * 1e3:.1f} mA')
    clamp, total = (max(abs(row[n]) for row in pick('off').values()) for n in (0, 1))
    gate('+/-12 V into either IN with the module off', f'clamp {CLAMP_A * 1e3:.0f} mA; op amp input {OPA_IN_A * 1e3:.0f} mA or less',
         f'clamp {clamp * 1e3:.2f} mA; source {total * 1e3:.2f} mA in total', clamp <= CLAMP_A and total <= OPA_IN_A,
         note='The unpowered op amp has no model. The current from the source flows through 470 R and 4.7 k and bounds the op amp input current.')
    report = {
        'compensation': {f'{c * 1e12:.0f} pF': {'phase margin (degrees) by cable': {f'{cl * 1e9:g} nF': round(r['loop', c, cl][0], 1) for cl in CABLES},
                                                'response at 20 kHz (dB)': round(r['response', c][0], 3), 'peak (dB)': round(r['response', c][1], 2)}
                         for c in CANDIDATES},
        'both contacts closed for 1 ms with +10 V at A and -10 V at B': {
            f'{name}: current (mA), power in each 470 R (W)': [round(m['series'] * 1e3, 1), round(m['series'] ** 2 * r470, 3)]
            for name, m in (('1 k sources', usual), ('sources without resistance', stiff))} | {
            'peak output, sources without resistance (V)': round(stiff['peak'], 2), '470 R continuous rating (W)': R_0603_W},
        'power-up with +/-10 V already at the input, 11.4 V rails: final error (mV)': round(max(pick('power-up').values()) * 1e3, 3),
        'supply current, one switch': {
            'no load, model typical (mA per rail)': round(max(map(abs, r['quiescent',])) * 1e3, 2),
            'no load, data sheet maximum (mA per rail)': IQ_MAX * 1e3,
            'OUT shorted at 10 V input, 12.6 V rails (mA)': round(max(abs(i) for row in pick('short').values() for i in row[2:]) * 1e3, 1)},
    }
    return {'gates': table, 'report': report}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        data = json.loads(RESULTS.read_text())
        if data['circuit_sha256'] != circuit_digest():
            print('FAIL the circuit changed after the simulation: run hardware/shared/sim/run.py')
            return 1
        bad = {k: g['status'] for k, g in data['gates'].items() if g['status'] != 'PASS'}
        print(f'FAIL simulation gates {bad}' if bad else f'PASS {len(data["gates"])} recorded simulation gates belong to this circuit')
        return 1 if bad else 0
    version = re.search(r'ngspice-(\d+)', subprocess.run(['ngspice', '--version'], capture_output=True, text=True).stdout)[1]
    out = {'circuit_sha256': circuit_digest(), 'variant': VARIANT, 'ngspice': version, 'model': MODEL,
           'model_note': 'Noise generators removed for convergence: noise is not simulated. Diodes are data-sheet fits. 25 C, typical op amp except the offset.',
           **gates(model())}
    RESULTS.write_text(json.dumps(out, indent=2) + '\n')
    for name, g in out['gates'].items():
        print(g['status'], name + ':', g['result'], g.get('worst', ''))
    return 0 if all(g['status'] == 'PASS' for g in out['gates'].values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
