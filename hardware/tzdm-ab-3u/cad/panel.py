"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

ROLE = {ref: role for refs in L.SWITCHES.values() for role, ref in refs.items()}
LANE = 12.6                                 # from the lever down to OUT, right of the parts
PANEL = A.Panel(
    'ab', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'out' if ROLE[r] == 'OUT' else 'in', x, y, 'OUT' if ROLE[r] == 'OUT' else f'IN {ROLE[r]}', L.JACK_BORE_D) for r, (x, y, _) in L.JACKS.items()]
    + [A.Part(r, 'toggle', x, y, bore=L.TOGGLE_BORE_D, ends=('A', 'B')) for r, (x, y, _) in L.TOGGLES.items()],
    [path for s in L.SWITCHES.values()
     for path in ([s['A'], s['SW']], [s['B'], s['SW']], [s['SW'], (LANE, L.FRONT[s['SW']][1]), (LANE, L.FRONT[s['OUT']][1]), s['OUT']])])
