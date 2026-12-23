"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

NAMES = {'J1': ('IN A', -5.6), 'J2': ('IN B', 5.6), 'J3': ('OUT', 5.6)}    # outside the jack rows, no room between the nuts
MID = L.PANEL_H / 2 - 0.675
PANEL = A.Panel(
    'ab', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'out' if r == 'J3' else 'in', x, y, NAMES[r][0], L.JACK_BORE_D, dy=NAMES[r][1]) for r, (x, y, _) in L.JACKS.items()]
    + [A.Part('SW1', 'toggle', *L.FRONT['SW1'][:2], bore=L.TOGGLE_BORE_D, ends=('A', 'B'))],
    [['J1', 'SW1'], ['SW1', (9.62, MID), (14.6, MID), 'J3']])
