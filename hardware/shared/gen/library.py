#!/usr/bin/env python3
"""Project symbol, footprint and 3D model library.

    python3 library.py --mult PATH --osc PATH --central PATH            # rebuild from checkouts of the source repositories
    python3 library.py --check [--mult PATH --osc PATH --central PATH]  # committed files match the receipt, and a rebuild when paths are given

Symbols, footprints and package models are copies from tzdm-b-mult and tzdm-osc with only the library name changed: pads
and drills are untouched. The jack comes from tzdm-central. The receipts of those repositories name the original sources. The OPA2197 symbol is drawn here,
and the models of the jack, the toggle and the headers come from model_geometry.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model_geometry  # noqa: E402
import spec  # noqa: E402
from core import block  # noqa: E402

LIBDIR = HERE.parent / 'lib'
SOURCES = {'mult': ('https://github.com/Takazudo/tzdm-b-mult', 'e7d4914c30ef4ec83ff154057a1d70f5aa7d3745', 'tzdm-b-mult'),
           'osc': ('https://github.com/Takazudo/tzdm-osc', '3aed1b98d102378028766a1818359b335164da22', 'tzdm-osc'),
           'central': ('https://github.com/Takazudo/tzdm-central', '70f7b1be24107650977f50a60f91b6d41b603843', 'tzdm-central')}
SYM, RECEIPT = f'{spec.LIB}.kicad_sym', 'library-receipts.json'
SYMBOLS = {**{n: 'mult' for n in ('BAV199-7-F', 'D_Schottky', 'Polyfuse', 'Conn_02x05_Odd_Even', 'R', 'C', 'PWR_FLAG')}, 'Toggle_SPDT': 'osc', 'PJ301CM': 'central'}
FOOTPRINTS = sorted({p.footprint.split(':')[1] for s in spec.SHEETS for p in s.parts if p.footprint})
OSC_FP = (spec.TOGGLE_FP, spec.SHROUDED_FP, 'SOIC-8_3.9x4.9mm_P1.27mm')
WRLS = {'IC_SOT-23': 'mult', 'IC_SOIC-8_3.9x4.9': 'osc'}
# KiCad 10.0.9 package models as merged meshes for the 3D views; the other parts are drawn by model_geometry.py.
MESHES = [f for f in FOOTPRINTS if f not in model_geometry.KIND]

_FONT = '(effects (font (size 1.27 1.27)){})'


def _opamp() -> str:
    """Dual op amp in KiCad's usual three units: two sections and the supply."""
    hide = _FONT.format(' (hide yes)')
    pin = lambda kind, x, y, angle, length, name, number: (
        f'(pin {kind} line (at {x} {y} {angle}) (length {length}) (name "{name}" {_FONT.format("")}) (number "{number}" {_FONT.format("")}))')
    units = [f'''(symbol "OPA2197IDR_{unit}_1"
      (polyline (pts (xy -5.08 5.08) (xy 5.08 0) (xy -5.08 -5.08) (xy -5.08 5.08)) (stroke (width 0.254) (type default)) (fill (type background)))
      {pin("output", 7.62, 0, 180, 2.54, "", o)}
      {pin("input", -7.62, -2.54, 0, 2.54, "-", i)}
      {pin("input", -7.62, 2.54, 0, 2.54, "+", p)}
    )''' for unit, (o, i, p) in spec.SECTIONS.items()]
    units.append(f'''(symbol "OPA2197IDR_3_1"
      {pin("power_in", -2.54, 7.62, 270, 3.81, "V+", 8)}
      {pin("power_in", -2.54, -7.62, 90, 3.81, "V-", 4)}
    )''')
    return f'''(symbol "OPA2197IDR"
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 3.81 0) {_FONT.format(' (justify left)')})
    (property "Value" "OPA2197IDR" (at 0 -3.81 0) {_FONT.format(' (justify left)')})
    (property "Footprint" "{spec.LIB}:SOIC-8_3.9x4.9mm_P1.27mm" (at 0 0 0) {hide})
    (property "Datasheet" "https://www.ti.com/lit/ds/symlink/opa2197.pdf" (at 0 0 0) {hide})
    (property "Description" "Dual 36 V precision rail-to-rail input/output op amp, SOIC-8" (at 0 0 0) {hide})
    (property "ki_locked" "" (at 0 0 0) {_FONT.format('')})
    {(chr(10) + '    ').join(units)}
  )'''


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def shape_file(fp: str) -> str:
    return f'{spec.LIB}.3dshapes/{fp}.wrl'


def build(paths: dict[str, Path]) -> dict[str, bytes]:
    def show(repo, path):
        return subprocess.run(['git', '-C', str(paths[repo]), 'show', f'{SOURCES[repo][1]}:{path}'], check=True, capture_output=True).stdout
    lib = {repo: f'hardware/shared/lib/{name}' for repo, (_, _, name) in SOURCES.items()}
    library = {repo: f'{path}.kicad_sym' for repo, path in lib.items()} | {'central': 'catalog/symbols/PJ301CM.kicad_sym'}
    rename = lambda repo, data: data.replace(SOURCES[repo][2].encode(), spec.LIB.encode())
    receipts = {repo: json.loads(show(repo, 'hardware/shared/lib/library-receipts.json'))['files'] for repo in ('mult', 'osc')}
    out, origin = {}, {}
    texts = {repo: show(repo, library[repo]) for repo in SOURCES}
    symbols = [rename(repo, block(texts[repo].decode(), f'(symbol "{name}"').encode()).decode() for name, repo in SYMBOLS.items()] + [_opamp()]
    # The copied names say left and right for a horizontal toggle; here it stands upright, so only the numbers are shown.
    symbols = [t.replace('(pin_names (offset 0.508))', '(pin_names (offset 0.508) (hide yes))') if 'Toggle_SPDT' in t else t for t in symbols]
    out[SYM] = ('(kicad_symbol_lib\n  (version 20241209)\n  (generator "tzdm_ab_library")\n  (generator_version "10.0")\n  '
                + '\n  '.join(symbols) + '\n)\n').encode()
    origin[SYM] = {'from': 'symbols of the source repositories (toggle pin names hidden) and the OPA2197IDR symbol drawn by hardware/shared/gen/library.py',
                   'source_sha256': {library[repo]: sha(texts[repo]) for repo in SOURCES}}
    files = {f'{spec.LIB}.pretty/{f}.kicad_mod': (repo, f'{lib[repo]}.pretty/{f}.kicad_mod')
             for f in FOOTPRINTS for repo in ('osc' if f in OSC_FP else 'mult',)}
    files[f'{spec.LIB}.pretty/{spec.JACK_FP}.kicad_mod'] = ('central', f'catalog/footprints/{spec.JACK_FP}.kicad_mod')
    files |= {shape_file(f): (repo, f'{lib[repo]}.3dshapes/{f}.wrl') for f, repo in WRLS.items()}
    files |= {f'packages/{f}.glb': ('osc' if f in OSC_FP else 'mult', f'hardware/shared/lib/packages/{f}.glb') for f in MESHES}
    for key, (repo, path) in files.items():
        raw = show(repo, path)
        out[key] = rename(repo, raw) if key.endswith('.kicad_mod') else raw
        origin[key] = {'repository': repo, 'from': path, 'source_sha256': sha(raw), 'change': 'library name only' if out[key] != raw else 'none'}
        if key.startswith('packages/'):
            origin[key] |= {k: receipts[repo][key][k] for k in ('fidelity', 'licence', 'step', 'step_sha256')}
    for fp in sorted(model_geometry.WRL_FPS):
        out[shape_file(fp)] = model_geometry.wrl(fp).encode()
        origin[shape_file(fp)] = {'generated_by': 'hardware/shared/gen/model_geometry.py'}
    receipt = {'sources': {k: {'repository': url, 'commit': commit} for k, (url, commit, _) in SOURCES.items()},
               'files': {k: {'sha256': sha(v)} | origin[k] for k, v in sorted(out.items())}}
    return out | {RECEIPT: (json.dumps(receipt, indent=2) + '\n').encode()}


def check() -> list[str]:
    receipt = json.loads((LIBDIR / RECEIPT).read_text())
    problems = [f'{k}: differs from the receipt' for k, v in receipt['files'].items() if sha((LIBDIR / k).read_bytes()) != v['sha256']]
    present = {str(p.relative_to(LIBDIR)) for p in LIBDIR.rglob('*') if p.is_file()}
    problems += [f'{k}: not in the receipt' for k in sorted(present - set(receipt['files']) - {RECEIPT})]
    problems += [f'{shape_file(fp)}: differs from model_geometry.py' for fp in model_geometry.WRL_FPS
                 if (LIBDIR / shape_file(fp)).read_bytes() != model_geometry.wrl(fp).encode()]
    if _opamp() not in (LIBDIR / SYM).read_text():
        problems.append(f'{SYM}: the OPA2197IDR symbol differs from library.py')
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--mult', type=Path)
    ap.add_argument('--osc', type=Path)
    ap.add_argument('--central', type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    paths = {'mult': a.mult, 'osc': a.osc, 'central': a.central}
    if not a.check and not all(paths.values()):
        ap.error('--mult PATH, --osc PATH and --central PATH are required to rebuild')
    files = build(paths) if all(paths.values()) else {}
    if a.check:
        problems = check() + [f'{k}: differs from a rebuild' for k, v in files.items() if (LIBDIR / k).read_bytes() != v]
        for p in problems:
            print('FAIL', p)
        if not problems:
            print('PASS library matches its receipt' + (' and a rebuild from its sources' if files else ''))
        return 1 if problems else 0
    for k, v in files.items():
        (LIBDIR / k).parent.mkdir(parents=True, exist_ok=True)
        (LIBDIR / k).write_bytes(v)
    print(f'{len(files)} files written')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
