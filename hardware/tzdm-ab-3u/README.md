# tzdm-ab-3u

Two independent A/B switches with buffered outputs for Eurorack 3U, 3HP. Switch 1: J1 is IN A, J2 is IN B, J3 is OUT, SW1 is the toggle. Switch 2: J4, J5, J6 and SW2 in the same order. Both switches share one dual op amp. The power header has no shroud. Digital work on physical hold.

- `cad/layout.py` is the only source of the board and panel geometry, including every track and via. After a change, run `/usr/bin/python3 cad/build.py` (KiCad 10.0.9, trimesh) and `python3 cad/width_study.py`, then commit every file they write. `--renders DIR` also writes pictures to look at.
- `cad/panel.py` holds the names on the panel and the signal path of its lines. Positions come from `layout.py`, the look from `hardware/shared/panel/`.
- `cad/tzdm-ab-3u.kicad_sch` and `.kicad_pro` come from `hardware/shared/gen/`.
- `cad/fab/` holds Gerbers, drill files, the parts list and the placement file for review only. `cad/assembly/` holds the 3D model.
- `test/check.sh` (needs KiCad) covers the rebuild, design rules, nets, copper isolation and copper spacing. `test/offline.sh` (Python standard library) covers the mechanical fit and the placement limits. Both include failing mutations. `python3 test/fit.py --report` prints every value.

See the [3U page](../../doc/src/content/docs/project/tzdm-ab-3u/index.mdx) for results and holds, and [shared hardware](../shared/README.md) for the board tools.
