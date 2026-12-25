"""Single geometry source of the tzdm-ab-1u board and panel (standard library only).

Front view in millimetres: origin at the panel's top-left corner, X right, Y down. Rotations are KiCad's. The jacks and
the toggle sit on the front; every other part sits on the rear, where KiCad mirrors the local Y before it turns the part.
"""
VARIANT = 'tzdm-ab-1u'
REVISION = '0.1'

# Intellijel 1U technical specifications (as read for tzdm-ao): 39.65 face, screws 3.0 from the top and bottom edges,
# 22.5 between the rail lips.
PANEL_H = 39.65
RAIL_OPENING = 22.5
HP = 5.08
PANEL_W = 30.00           # 6HP in Doepfer's width table
SLOT_W = 6 * HP
# M3 slots, long side across the panel: https://tzdm.zudolab.dev/docs/architecture/panels/
# Top right and bottom left; logo and name use the other two corners.
FIX_L, FIX_D, FIX_X = 10.28, 3.2, 6.045
FIX = ((PANEL_W - FIX_X, 3.0), (FIX_X, PANEL_H - 3.0))

BOARD_W, BOARD_H = 29.80, 21.60
BOARD_X = (PANEL_W - BOARD_W) / 2
BOARD_Y = (PANEL_H - BOARD_H) / 2
BOARD = (BOARD_X, BOARD_Y, BOARD_X + BOARD_W, BOARD_Y + BOARD_H)

# The toggle nut (8.00 across corners) must not reach over the panel edge, which sets the X of the toggle and with it of A, OUT and P1.
# Toggle top left with A beside it and B below it, OUT to the right of B. This leaves the right strip of the rear
# free for the shrouded header. SW1 stands upright with pad 1 at the top, so that lever up closes A.
FRONT = {
    'J1': (12.90, 13.80, 270.0),
    'J2': (6.40, 25.23, 270.0),
    'J3': (18.80, 23.45, 0.0),
    'SW1': (4.00, 13.53, 90.0),
}
JACKS = {r: v for r, v in FRONT.items() if r[0] == 'J'}
JACK_BORE_D = 7.0         # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/
TOGGLE_BORE_D = 5.8                 # thread 4.83, 0.5 of room like the jacks; its lock washer of 7.87 hides the rest
BORES = {r: (x, y, JACK_BORE_D if r in JACKS else TOGGLE_BORE_D) for r, (x, y, _) in FRONT.items()}

# Shrouded header: centred on the board height, its solder pads between the OUT jack body and the board edge. Pin 1 is
# the lower left pin, so that -12 V is at the bottom.
HEADER_CX, HEADER_CY = 25.60, PANEL_H / 2
PARTS = {
    **FRONT,
    'P1': (HEADER_CX - 1.27, HEADER_CY + 5.08, 0.0),
    # power entry: +12 V along the top edge, -12 V along the lower left
    'D1': (17.00, 10.90, 0.0),
    'F1': (12.70, 13.85, 180.0),
    'C1': (13.30, 16.45, 0.0),
    'D2': (6.35, 24.65, 90.0),
    'F2': (1.50, 21.35, 90.0),
    'C2': (1.50, 16.65, 270.0),
    # op amp and its decoupling
    'U1': (13.55, 20.85, 0.0),
    'C3': (18.15, 23.50, 270.0),
    'C4': (9.05, 18.15, 270.0),
    # inputs
    'R1': (6.45, 15.80, 180.0),
    'R3': (9.42, 15.80, 0.0),
    'R2': (3.55, 22.85, 90.0),
    'R4': (1.40, 28.00, 270.0),
    # toggle common contact and clamp
    'R5': (5.95, 12.75, 90.0),
    'R6': (7.10, 19.25, 270.0),
    'D3': (4.50, 19.10, 270.0),
    # output
    'C5': (9.00, 22.25, 90.0),
    'R7': (14.25, 28.00, 0.0),
    'R8': (15.45, 24.75, 180.0),
}

# Copper: (net, layer, width, points). The feedback track to R8 starts at the OUT jack tip pad itself, apart from the
# track that carries the output current.
SIGNAL, RAIL, RAW = 0.25, 0.40, 0.60
TRACKS = [
    ('/PWR/POS_RAW', 'F', RAW, [(26.50, 14.60), (24.50, 14.60)]),
    ('/PWR/POS_RAW', 'B', RAW, [(23.90, 14.70), (20.40, 11.20), (19.70, 11.20)]),
    ('/PWR/POS_D', 'B', RAW, [(14.30, 11.20), (14.30, 13.40)]),
    ('/PWR/NEG_RAW', 'F', RAW, [(26.50, 24.70), (24.50, 24.70)]),
    ('/PWR/NEG_RAW', 'F', RAW, [(23.90, 25.20), (22.95, 26.15), (14.55, 26.15), (13.90, 26.80), (7.70, 26.80)]),
    ('/PWR/NEG_RAW', 'B', RAW, [(7.70, 26.80), (6.70, 26.80)]),
    ('/PWR/NEG_D', 'B', RAW, [(6.00, 22.00), (4.60, 22.00)]),
    ('/PWR/NEG_D', 'F', RAW, [(4.60, 22.00), (2.60, 22.00), (2.50, 21.90)]),
    ('/PWR/NEG_D', 'B', RAW, [(2.50, 21.90), (2.50, 22.10), (2.00, 22.60)]),
    ('VCC', 'B', RAIL, [(11.40, 14.30), (11.40, 15.70), (11.60, 15.90)]),
    ('VCC', 'B', RAIL, [(12.00, 17.00), (14.60, 19.60), (14.60, 21.90), (15.30, 22.60), (18.00, 22.60)]),
    ('VCC', 'B', RAIL, [(11.60, 16.90), (10.40, 16.90)]),
    ('VCC', 'F', RAIL, [(10.40, 16.90), (6.00, 16.90), (5.90, 17.00)]),
    ('VCC', 'B', RAIL, [(5.90, 17.00), (5.50, 17.40), (5.50, 17.70)]),
    ('VCC', 'B', SIGNAL, [(15.70, 22.60), (15.70, 22.70)]),
    ('VEE', 'B', RAIL, [(1.00, 19.70), (1.00, 18.30)]),
    ('VEE', 'B', RAIL, [(2.00, 18.00), (3.50, 18.00)]),
    ('VEE', 'B', RAIL, [(3.60, 18.70), (4.60, 18.70)]),
    ('VEE', 'F', RAIL, [(4.60, 18.70), (8.20, 18.70)]),
    ('VEE', 'B', RAIL, [(8.20, 18.70), (8.80, 18.70), (8.90, 18.80)]),
    ('VEE', 'B', SIGNAL, [(9.20, 19.00), (10.30, 19.00)]),
    ('/S1/A_TIP', 'B', SIGNAL, [(7.90, 14.20), (7.90, 15.10), (7.40, 15.60)]),
    ('/S1/A_TIP', 'B', SIGNAL, [(7.90, 15.10), (8.00, 15.10), (8.50, 15.60)]),
    ('/S1/A_SEL', 'B', SIGNAL, [(5.50, 15.90), (4.30, 15.90)]),
    ('/S1/B_TIP', 'B', SIGNAL, [(1.90, 25.20), (3.30, 23.80), (3.40, 23.80)]),
    ('/S1/B_TIP', 'B', SIGNAL, [(1.30, 25.60), (1.30, 27.10)]),
    ('/S1/B_SEL', 'B', SIGNAL, [(3.40, 21.90), (3.40, 19.40)]),
    ('/S1/B_SEL', 'F', SIGNAL, [(3.40, 19.40), (3.40, 17.30), (2.70, 16.60), (2.70, 12.50), (3.90, 11.30)]),
    ('/S1/COM', 'B', SIGNAL, [(4.30, 13.50), (5.80, 13.50)]),
    ('/S1/COM', 'B', SIGNAL, [(6.10, 13.70), (6.10, 14.90), (6.50, 15.30), (6.50, 17.90), (6.90, 18.30)]),
    ('/BUF1', 'B', SIGNAL, [(10.30, 20.10), (7.30, 20.10)]),
    ('/BUF1', 'B', SIGNAL, [(6.90, 20.00), (4.60, 20.00)]),
    ('/DRV1', 'B', SIGNAL, [(10.30, 22.80), (9.30, 22.80), (9.20, 22.90)]),
    ('/DRV1', 'B', SIGNAL, [(11.45, 22.80), (11.45, 26.35), (12.60, 27.50)]),
    ('/FB1', 'B', SIGNAL, [(10.30, 21.40), (9.20, 21.40)]),
    ('/FB1', 'B', SIGNAL, [(11.80, 21.60), (14.50, 24.30), (14.50, 24.60)]),
    ('/AMP/PARK', 'B', SIGNAL, [(15.70, 20.30), (15.70, 21.40)]),
    ('/S1/OUT', 'B', RAIL, [(15.90, 28.00), (18.20, 28.00)]),
    ('/S1/OUT', 'B', SIGNAL, [(16.40, 24.90), (18.40, 26.90), (18.40, 27.70)]),
    ('GND', 'B', SIGNAL, [(9.20, 17.20), (10.10, 16.30), (10.10, 16.00)]),
    ('GND', 'B', SIGNAL, [(9.20, 17.50), (9.80, 18.10), (9.90, 18.10)]),
    ('GND', 'F', SIGNAL, [(9.90, 18.10), (9.90, 24.90)]),
]
VIAS = [
    ('/PWR/NEG_RAW', 7.70, 26.80), ('/PWR/NEG_D', 4.60, 22.00), ('/PWR/NEG_D', 2.50, 21.90),
    ('VCC', 10.40, 16.90), ('VCC', 5.90, 17.00), ('VEE', 4.60, 18.70),
    ('VEE', 8.20, 18.70), ('/S1/B_SEL', 3.40, 19.40),
]
GND_VIAS = [
    (9.90, 18.10), (8.10, 17.70), (12.90, 23.60), (0.90, 9.80), (4.90, 9.80), (8.30, 9.80),
    (11.70, 9.80), (16.90, 9.80), (20.90, 9.80), (24.50, 9.80), (27.90, 9.80), (9.90, 12.80),
    (15.30, 12.80), (26.10, 12.80), (2.10, 13.00), (20.90, 13.20), (29.10, 14.40), (5.10, 14.60),
    (12.50, 15.00), (17.90, 15.00), (23.10, 15.80), (0.90, 16.20), (15.70, 17.60), (20.10, 17.60),
    (27.90, 17.80), (12.70, 19.40), (22.90, 19.60), (5.30, 20.60), (0.90, 21.00), (17.50, 21.00),
    (26.10, 21.00), (20.70, 22.20), (29.10, 22.60), (7.90, 22.80), (4.70, 24.00), (17.30, 24.40),
    (22.70, 25.00), (27.90, 25.80), (2.50, 26.60), (14.50, 27.40), (20.30, 27.50), (7.90, 27.60),
    (24.90, 27.60), (11.30, 28.60), (29.10, 29.00), (4.70, 29.20), (17.30, 29.40), (0.90, 29.60),
    (22.30, 30.00), (6.30, 10.60), (5.10, 12.00), (7.10, 12.00), (0.90, 14.20), (9.95, 14.60),
    (3.30, 14.80), (15.30, 14.80), (13.70, 16.20), (13.90, 17.80), (17.30, 17.80), (19.30, 23.20),
    (19.10, 24.80), (2.30, 28.20), (2.50, 29.80),
]
POUR_INSET = 0.5

# Rear silkscreen: (text, x, y, angle)
SILK = [
    ('tzdm-ab', 9.70, 9.95, 0), (f'1U r{REVISION}', 9.70, 11.45, 0), ('UP=A', 1.40, 11.90, 90),
    ('A', 10.15, 13.60, 0), ('B', 3.55, 25.30, 0), ('OUT', 19.95, 22.80, 90),
    ('+12V', 20.55, 16.82, 90), ('1', 20.20, 26.20, 0), ('-12 V RED STRIPE', 13.30, 29.90, 0),
]
# The shroud ends 0.15 outside the board edge and 0.05 outside the panel edge, in our half of the gap to the next module, so the fab house clips its silkscreen outline there.
RULES = ('(rule "header outline clipped at the board edge" (condition "A.memberOfFootprint(\'P1\') || B.memberOfFootprint(\'P1\')")'
         ' (constraint silk_clearance) (severity ignore))\n')

BOARD_T = 1.6
PANEL_T = 1.5             # black anodised aluminium
