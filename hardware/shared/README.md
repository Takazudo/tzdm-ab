# Shared hardware

| Path | Purpose |
| --- | --- |
| `gen/spec.py` | Parts, sheets, switches and nets: the only circuit source |
| `gen/generate.py` | Writes the shared sheets and both variant schematics (`--check` compares) |
| `gen/library.py` | Symbols, footprints and package models (`--check` compares with the receipt; `--mult PATH --osc PATH` rebuilds from checkouts of tzdm-b-mult and tzdm-osc) |
| `gen/verify.py` | ERC and circuit rules for both variants (`--mutate` proves that faults are rejected) |
| `gen/board_tools.py` | Board building: part placement on both sides, tracks, vias, ground pour, silk, panel holes, stable save, DRC |
| `panel/` | Panel generator, an unchanged copy from [tzdm-central](https://github.com/Takazudo/tzdm-central/tree/main/panels). `python3 hardware/shared/panel/sync.py --check` compares it. Change it in central, not here |
| `gen/exports.py` | Review Gerbers, parts list, placement file, assembly drawing, layer SVG, render |
| `gen/model_geometry.py` | Jack, toggle, header and cable shapes from their drawings, part envelopes, clearance and conflict helpers, assembly GLB, CAD receipts |
| `sim/run.py` | ngspice simulation of one switch with its power entry; writes `sim/results.json` |
| `test/test_tools.py` | End-to-end trial of the tools on throwaway boards; also the shortest usage example |

Run with KiCad 10.0.9, `/usr/bin/python3` (for `pcbnew`), numpy 2.5.3 and trimesh 5.2.6. The simulation needs ngspice 42.

## Frame and sides

Front view, millimetres, X right, Y down. Board files are shifted by `board_tools.ORIGIN` (100, 100). Jacks and toggles are on the
front, every other part is on the rear. A jack at rotation 0 has its origin on the barrel axis, the sleeve pad above it
and the tip pad below. A toggle at rotation 90 stands upright, with pad 1 at the top and pad 3 at the bottom: pin 3, the
A contact, is then closed with the lever up, because the lever moves the contact at the opposite end. A rear part mirrors its local Y before it turns, as KiCad stores it: `model_geometry.xform()`.

`model_geometry.placed_features()` gives every body, terminal and cable envelope in board coordinates, with Z as the
height above the front face. `conflicts()` lists the ones that come too close.

## Simulation

`sim/run.py --check` runs offline and fails when the circuit has changed after the recorded run. The full run downloads
the TI OPAx197 model and checks its hash. TI does not allow the model to be redistributed, so never commit it. The
diodes are data-sheet fits copied from tzdm-ao. Noise is not simulated.

## Holds

The jack holes come from the maker's drawing; no real jack has been tried in them. The footprint is a copy of the
central one: change it in [tzdm-central](https://github.com/Takazudo/tzdm-central/tree/main/catalog), not here. Nut, washer, terminal and cable bend sizes are trial values.
