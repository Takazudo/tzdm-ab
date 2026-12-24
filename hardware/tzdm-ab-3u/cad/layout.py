"""Geometry of the 3U board and panel: the only maintained source. Standard library only.

Front-view panel millimetres, X right, Y down, origin at the top left corner of the panel. Rear parts and tracks are
therefore given as seen through the board. The two switches share the panel layout, but not the rear layout: the op amp
stands between them, so switch 1 runs down to it and switch 2 runs up to it.
"""
from __future__ import annotations

VARIANT = 'tzdm-ab-3u'
REVISION = 'r1'

# Panel height and slot Y: Doepfer A-100 construction details (https://doepfer.de/a100_man/a100m_e.htm).
# Its width table has no 3HP row, so 14.90 on the 15.24 pitch is a project choice (as studied for tzdm-ao).
HP = 3
HP_PITCH = 5.08
PANEL_W, PANEL_H = 14.90, 128.50
PANEL_T = 1.5                       # black anodised aluminium: https://tzdm.zudolab.dev/docs/architecture/panels/
FIX_L, FIX_D = 5.2, 3.2             # M3 slots, long side across the panel
FIX = {'H1': (11.395, 3.0), 'H2': (3.505, 125.5)}   # top right and bottom left; logo and name use the other two corners
JACK_BORE_D = 7.0                   # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/
TOGGLE_BORE_D = 5.8                 # thread 4.83, 0.5 of room like the jacks; its lock washer of 7.87 hides the rest

BOARD_T = 1.6
BOARD_W, BOARD_H = 14.5, 109.8      # 110 is the project height limit; 0.2 is left for the routed edge
BOARD_X = ((PANEL_W - BOARD_W) / 2, (PANEL_W + BOARD_W) / 2)
BOARD_Y = ((PANEL_H - BOARD_H) / 2, (PANEL_H + BOARD_H) / 2)

COLUMN_X = 4.80
SWITCH_PITCH = 54.73
COLUMN_Y = {'A': 17.07, 'SW': 30.06, 'B': 44.44, 'OUT': 58.12}  # switch 1
# Rotation 0 has the sleeve pad up; a toggle at 90 has pad 1 up, so the lever points up to A.
TURN = {'A': 0.0, 'SW': 90.0, 'B': 0.0, 'OUT': 0.0}
SWITCHES = {'S1': {'A': 'J1', 'SW': 'SW1', 'B': 'J2', 'OUT': 'J3'}, 'S2': {'A': 'J4', 'SW': 'SW2', 'B': 'J5', 'OUT': 'J6'}}
FRONT = {ref: (COLUMN_X, round(COLUMN_Y[role] + i * SWITCH_PITCH, 3), TURN[role])
         for i, refs in enumerate(SWITCHES.values()) for role, ref in refs.items()}
JACKS = {r: p for r, p in FRONT.items() if r[0] == 'J'}
TOGGLES = {r: p for r, p in FRONT.items() if r[0] == 'S'}

HEADER_X, HEADER_Y = 11.72, 99.4    # middle of the header; pins 1-2 (-12 V) at the bottom
U_X, U_Y = 10.9, 68.0               # section 1 along the top row, section 2 along the bottom row

F, B = 'F.Cu', 'B.Cu'
SIGNAL, RAIL, POWER = 0.25, 0.3, 0.8

REAR = {
    'U1': (U_X, U_Y, 270), 'C3': (7.1, 69.9, 270), 'C4': (13.2, 62.7, 270),
    # Switch 1: A on the left, B on the right
    'R1': (2.0, 23.8, 270), 'R3': (7.9, 21.99, 0),
    'R2': (8.9, 47.8, 90), 'R4': (2.0, 50.2, 270),
    'R6': (7.2, 31.1, 270), 'R5': (8.9, 31.1, 270),
    'D3': (12.0, 58.6, 270), 'C5': (9.63, 63.2, 0), 'R8': (9.63, 61.6, 0), 'R7': (1.5, 61.2, 270),
    # Switch 2: A on the right, B on the left
    'R9': (7.9, 78.4, 270), 'R11': (2.0, 77.55, 270),
    'R10': (2.0, 102.6, 90), 'R12': (2.0, 105.6, 270),
    'R14': (6.95, 83.7, 90), 'R13': (2.3, 85.5, 270),
    'D4': (12.8, 77.6, 90), 'C6': (10.9, 73.0, 0), 'R16': (10.9, 74.5, 0), 'R15': (1.5, 115.93, 270),
    # Power entry
    'P1': (HEADER_X - 1.27, HEADER_Y + 5.08, 0),
    'D1': (12.8, 86.9, 270), 'F1': (9.9, 83.4, 90), 'C1': (9.9, 88.05, 270),
    'D2': (12.8, 113.0, 270), 'F2': (9.9, 116.5, 270), 'C2': (9.9, 111.8, 270),
}

# (net, layer, width, points)
TRACKS = [
    # Switch 1
    ('/S1/A_TIP', B, SIGNAL, [(4.8, 21.99), (2.99, 21.99), (2.0, 22.975)]),
    ('/S1/A_TIP', B, SIGNAL, [(4.8, 21.99), (7.075, 21.99)]),
    ('/S1/A_SEL', B, SIGNAL, [(2.0, 24.625), (1.1, 25.525), (1.1, 31.7), (2.0, 32.6), (4.8, 32.6)]),
    ('/S1/B_TIP', B, SIGNAL, [(4.8, 49.36), (2.0, 49.375)]),
    ('/S1/B_TIP', F, SIGNAL, [(4.8, 49.36), (8.36, 49.36), (8.9, 49.9)]),
    ('/S1/B_TIP', B, SIGNAL, [(8.9, 49.9), (8.9, 48.625)]),
    ('/S1/B_SEL', B, SIGNAL, [(8.9, 46.975), (11.0, 44.875), (11.0, 28.5), (10.02, 27.52), (4.8, 27.52)]),
    ('/S1/COM', B, SIGNAL, [(4.8, 30.06), (6.985, 30.06), (7.2, 30.275), (8.9, 30.275)]),
    ('/BUF1', B, SIGNAL, [(7.2, 31.925), (7.2, 59.8), (7.8, 60.4), (11.535, 60.4), (11.535, 65.525)]),
    ('/BUF1', B, SIGNAL, [(11.535, 60.4), (12.0, 59.5375)]),
    ('/FB1', B, SIGNAL, [(10.265, 65.525), (10.405, 63.2), (10.455, 61.6)]),
    ('/DRV1', B, SIGNAL, [(8.995, 65.525), (8.855, 63.2)]),
    ('/DRV1', B, SIGNAL, [(8.855, 63.2), (7.8, 63.2), (4.34, 59.74), (1.5, 59.74)]),
    ('/S1/OUT', B, RAIL, [(1.5, 62.66), (4.42, 62.66), (4.8, 63.04)]),
    ('/S1/OUT', F, SIGNAL, [(4.8, 63.04), (6.24, 61.6), (7.4, 61.6)]),
    ('/S1/OUT', B, SIGNAL, [(7.4, 61.6), (8.805, 61.6)]),
    # Switch 2
    ('/S2/A_TIP', B, SIGNAL, [(4.8, 76.72), (2.0, 76.725)]),
    ('/S2/A_TIP', F, SIGNAL, [(4.8, 76.72), (7.8, 76.72), (7.9, 76.6)]),
    ('/S2/A_TIP', B, SIGNAL, [(7.9, 76.6), (7.9, 77.575)]),
    ('/S2/A_SEL', B, SIGNAL, [(7.9, 79.225), (7.9, 86.4), (6.97, 87.33), (4.8, 87.33)]),
    ('/S2/B_TIP', B, SIGNAL, [(4.8, 104.09), (2.0, 104.09)]),
    ('/S2/B_TIP', B, SIGNAL, [(2.0, 103.425), (2.0, 104.775)]),
    ('/S2/B_SEL', B, SIGNAL, [(2.0, 101.775), (0.95, 100.725), (0.95, 83.2), (1.9, 82.25), (4.8, 82.25)]),
    ('/S2/COM', B, SIGNAL, [(2.3, 84.675), (2.415, 84.79), (4.8, 84.79), (6.685, 84.79), (6.95, 84.525)]),
    ('/BUF2', B, SIGNAL, [(6.95, 82.875), (6.95, 76.15), (7.6, 75.5), (12.8, 75.5)]),
    ('/BUF2', B, SIGNAL, [(12.805, 70.475), (12.8, 76.6625)]),
    ('/FB2', B, SIGNAL, [(11.535, 70.475), (11.675, 73.0), (11.725, 74.5)]),
    ('/DRV2', B, SIGNAL, [(10.265, 70.475), (10.125, 73.0), (8.5, 73.0)]),
    ('/DRV2', F, SIGNAL, [(8.5, 73.0), (3.3, 73.0), (2.2, 74.1), (2.2, 112.4), (1.5, 113.1)]),
    ('/DRV2', B, SIGNAL, [(1.5, 113.1), (1.5, 114.4675)]),
    ('/S2/OUT', B, RAIL, [(1.5, 117.39), (4.42, 117.39), (4.8, 117.77)]),
    ('/S2/OUT', B, SIGNAL, [(10.075, 74.5), (8.5, 74.5)]),
    ('/S2/OUT', F, SIGNAL, [(8.5, 74.5), (3.6, 74.5), (2.9, 75.2), (2.9, 115.87), (4.8, 117.77)]),
    # Power entry
    ('/PWR/POS_RAW', B, POWER, [(HEADER_X - 1.27, HEADER_Y - 5.08), (HEADER_X + 1.27, HEADER_Y - 5.08), (12.8, 91.0), (12.8, 88.9)]),
    ('/PWR/POS_D', B, POWER, [(12.8, 84.9), (9.9, 84.8625)]),
    ('/PWR/NEG_RAW', B, POWER, [(HEADER_X - 1.27, HEADER_Y + 5.08), (HEADER_X + 1.27, HEADER_Y + 5.08), (12.8, 108.0), (12.8, 111.0)]),
    ('/PWR/NEG_D', B, POWER, [(12.8, 115.0), (9.9, 115.0375)]),
    ('VCC', B, 0.4, [(9.9, 81.9375), (9.16, 81.9375), (8.6, 82.5), (8.6, 86.0), (9.19, 86.5875), (9.9, 86.5875)]),
    ('VEE', B, 0.5, [(9.9, 117.9625), (8.4, 117.9625), (8.4, 113.2625), (9.9, 113.2625)]),
    # Rails to the op amp and the clamps
    ('VCC', B, RAIL, [(9.9, 81.9375), (11.85, 80.0875), (11.85, 78.5375)]),
    ('VCC', F, RAIL, [(11.85, 80.0), (13.2, 78.65), (13.2, 56.7), (12.95, 56.45)]),
    ('VCC', B, RAIL, [(12.95, 56.45), (12.95, 57.6625)]),
    ('VCC', F, RAIL, [(13.2, 68.0), (8.995, 68.0)]),
    ('VCC', B, RAIL, [(8.995, 68.0), (8.995, 70.475)]),
    ('VCC', B, RAIL, [(8.995, 68.0), (7.87, 69.125), (7.1, 69.125)]),
    ('VEE', B, RAIL, [(8.4, 113.2625), (8.4, 109.0)]),
    ('VEE', F, RAIL, [(8.4, 109.0), (8.75, 108.65), (8.75, 92.2), (14.0, 86.95), (14.0, 55.9), (13.4, 55.3), (11.6, 55.3), (11.05, 55.85)]),
    ('VEE', B, RAIL, [(14.0, 79.8), (13.75, 79.55), (13.75, 78.5375)]),
    ('VEE', B, RAIL, [(14.0, 65.2), (13.67, 65.525), (12.805, 65.525)]),
    ('VEE', B, RAIL, [(14.0, 65.2), (13.2, 64.4), (13.2, 63.475)]),
    ('VEE', B, RAIL, [(11.05, 55.85), (11.05, 57.6625)]),
]
VIAS = [
    ('/S1/B_TIP', 8.9, 49.9), ('/S1/OUT', 7.4, 61.6), ('/S2/A_TIP', 7.9, 76.6), ('/DRV2', 8.5, 73.0), ('/DRV2', 1.5, 113.1),
    ('/S2/OUT', 8.5, 74.5), ('VCC', 11.85, 80.0), ('VCC', 12.95, 56.45), ('VCC', 8.995, 68.0), ('VEE', 8.4, 109.0),
    ('VEE', 14.0, 79.8), ('VEE', 14.0, 65.2), ('VEE', 11.05, 55.85),
]
# Extra ground vias, (x, y).
STITCH = [
    (0.9, 10.2), (6.6, 10.2), (10.2, 10.8), (13.8, 11.1), (2.7, 14.7), (11.7, 14.7), (7.5, 15.3), (13.8, 18.3),
    (9.9, 18.9), (0.9, 19.2), (6, 19.5), (8.7, 23.1), (13.5, 23.1), (3.6, 23.4), (10.2, 26.7), (13.8, 27.9),
    (1.8, 28.2), (6.9, 28.5), (9, 33), (13.8, 33.3), (3, 34.2), (6.3, 36.3), (10.2, 36.6), (13.8, 38.4),
    (8.1, 39.9), (0.9, 40.2), (11.7, 42.3), (3.9, 42.6), (0.9, 45.6), (6.3, 45.6), (13.8, 45.9), (3.6, 48),
    (10.2, 48.3), (6.3, 50.4), (0.9, 51), (13.8, 51), (9.6, 54), (3.9, 56.4), (12, 57.3), (8.4, 59.1),
    (4.8, 61.2), (0.9, 61.5), (12.3, 62.7), (3, 64.5), (6.6, 64.8), (0.9, 67.5), (10.8, 69), (6, 70.8),
    (0.9, 72.9), (6.3, 75.9), (0.9, 78.3), (10.8, 78.9), (5.7, 81), (0.9, 82.2), (11.1, 83.7), (7.2, 85.8),
    (3.6, 86.4), (9.9, 88.2), (3.6, 91.2), (13.8, 91.2), (7.8, 93.6), (12, 95.4), (3.6, 97.2), (11.7, 100.2),
    (6.9, 100.5), (0.9, 102), (13.8, 103.2), (7.8, 105.3), (1.5, 107.4), (13.8, 107.7), (10.2, 108), (6.6, 109.2),
    (0.9, 111), (9.9, 111.6), (4.2, 112.5), (13.8, 113.1), (7.5, 116.1), (3, 118.2), (13.8, 118.2),
]


def positions() -> dict[str, tuple[float, float, float]]:
    return FRONT | REAR


def copper():
    """(tracks, vias) of the whole board."""
    return TRACKS, VIAS + [('GND', x, y) for x, y in STITCH]


POUR_INSET = 0.4
