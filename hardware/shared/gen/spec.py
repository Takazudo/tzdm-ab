"""The circuit: a power sheet and an op amp sheet used once per board, and a switch sheet used once (1U) or twice (3U).

This is the only maintained electrical source. Every pin of every part is listed; None is a deliberate no-connect.
Orderable identities live here once; the evidence for them is in the component owner bundles.
"""
from __future__ import annotations

from core import Instance, Part, Sheet, designator

LIB = 'tzdm-ab'
JACK_FP = 'Jack_3.5mm_HOAUC_PJ301CM'
TOGGLE_FP = 'Toggle_Dailywell_2MS_T1B1M2'
HEADER_FP = 'PinHeader_2x05_P2.54mm_Vertical'
SHROUDED_FP = 'IDC-Header_2x05_XUNPU_Vertical'
HEADER_FPS = (HEADER_FP, SHROUDED_FP)
FRONT_FPS = (JACK_FP, TOGGLE_FP)        # every other part is on the rear
GND, VCC, VEE = 'GND', 'VCC', 'VEE'
GLOBAL = (GND, VCC, VEE)

# kind: (symbol, prefix, value, footprint, MPN, manufacturer, LCSC code; empty = none adopted)
LINES = {
    'jack': ('PJ301CM', 'J', 'PJ301CM', JACK_FP, 'HYCW-PJ301CM-146B', 'HOAUC', 'C56407603'),
    'toggle': ('Toggle_SPDT', 'SW', 'ON-ON', TOGGLE_FP, '2MS1T1B1M2QES-5', 'Dailywell', 'C908280'),
    'opamp': ('OPA2197IDR', 'U', 'OPA2197IDR', 'SOIC-8_3.9x4.9mm_P1.27mm', 'OPA2197IDR', 'Texas Instruments', 'C139363'),
    'clamp': ('BAV199-7-F', 'D', 'BAV199-7-F', 'SOT-23', 'BAV199-7-F', 'Diodes Incorporated', 'C155248'),
    'schottky': ('D_Schottky', 'D', 'SS14', 'D_SMA', 'SS14-E3/61T', 'Vishay', 'C47460'),
    'fuse': ('Polyfuse', 'F', '160mA 30V PTC', 'R_1206_3216Metric', '1206L016WR', 'Littelfuse', 'C151161'),
    'header': ('Conn_02x05_Odd_Even', 'P', 'PZ254V-12-10P', HEADER_FP, 'PZ254V-12-10P', 'XFCN', 'C492422'),
    'shrouded': ('Conn_02x05_Odd_Even', 'P', 'IDC2.54-01-05PZS', SHROUDED_FP, 'IDC2.54-01-05PZS', 'XUNPU', 'C7501626'),
    '470': ('R', 'R', '470 1%', 'R_0603_1608Metric', 'RC0603FR-07470RL', 'YAGEO', 'C114669'),
    '1M': ('R', 'R', '1M 1%', 'R_0603_1608Metric', 'RC0603FR-071ML', 'YAGEO', 'C105578'),
    '10M': ('R', 'R', '10M 1%', 'R_0603_1608Metric', 'RC0603FR-0710ML', 'YAGEO', 'C114606'),
    '4.7k': ('R', 'R', '4.7k 1%', 'R_0603_1608Metric', 'RC0603FR-074K7L', 'YAGEO', 'C99782'),
    '10k': ('R', 'R', '10k 1%', 'R_0603_1608Metric', 'RC0603FR-0710KL', 'YAGEO', 'C98220'),
    '1k': ('R', 'R', '1k 1%', 'R_1206_3216Metric', 'RC1206FR-071KL', 'YAGEO', 'C131398'),
    'comp': ('C', 'C', '1n 50V C0G', 'C_0603_1608Metric', 'CL10C102JB8NNNC', 'Samsung Electro-Mechanics', 'C163508'),
    '100n': ('C', 'C', '100n 50V X7R', 'C_0603_1608Metric', 'CC0603KRX7R9BB104', 'YAGEO', 'C14663'),
    '10u': ('C', 'C', '10u 50V X5R', 'C_1206_3216Metric', 'CL31A106KBHNNNE', 'Samsung Electro-Mechanics', 'C13585'),
}


def _part(kind: str, ordinal: int, column: float, row: float, pins: dict[str, str | None], role: str, unit: int = 1) -> Part:
    symbol, prefix, value, fp, mpn, maker, lcsc = LINES[kind]
    return Part(symbol, prefix, ordinal, round(38.1 + 50.8 * column, 4), round(38.1 + 45.72 * row, 4), pins, value, f'{LIB}:{fp}',
                {'MPN': mpn, 'Manufacturer': maker, 'LCSC': lcsc, 'Role': role}, unit)


def _power(name: str, header: str) -> Sheet:
    pins = {'1': 'NEG_RAW', '2': 'NEG_RAW', **{str(n): GND for n in range(3, 9)}, '9': 'POS_RAW', '10': 'POS_RAW'}
    parts = [
        _part(header, 1, 0, 1, pins, 'Eurorack 10-pin: 1-2 -12 V (red stripe), 3-8 GND, 9-10 +12 V'),
        _part('schottky', 1, 1.5, 0, {'1': 'POS_D', '2': 'POS_RAW'}, '+12 V reverse polarity'),
        _part('fuse', 1, 2.5, 0, {'1': 'POS_D', '2': VCC}, '+12 V resettable fuse'),
        _part('10u', 1, 3.5, 0, {'1': VCC, '2': GND}, 'VCC bulk'),
        _part('schottky', 2, 1.5, 1.5, {'1': 'NEG_RAW', '2': 'NEG_D'}, '-12 V reverse polarity'),
        _part('fuse', 2, 2.5, 1.5, {'1': 'NEG_D', '2': VEE}, '-12 V resettable fuse'),
        _part('10u', 2, 3.5, 1.5, {'1': GND, '2': VEE}, 'VEE bulk'),
    ]
    parts += [Part('PWR_FLAG', '#FLG', n, round(38.1 + 50.8 * (n + 0.5), 4), 175.26, {'1': net}, 'PWR_FLAG', flag=True)
              for n, net in enumerate(GLOBAL, 1)]
    return Sheet(name, 'Power entry', tuple(parts))


def _switch() -> Sheet:
    parts = []
    # A closes on toggle pin 3 and B on pin 1; pin 2 is the common contact.
    for n, (side, contact) in enumerate((('A', '3'), ('B', '1'))):
        tip, sel = f'{side}_TIP', f'{side}_SEL'
        parts += [_part('jack', 1 + n, 0, 1.5 * n, {'T': tip, 'S': GND, 'TN': GND}, f'IN {side}, grounded when unpatched'),
                  _part('1M', 3 + n, 1, 1.5 * n, {'1': tip, '2': GND}, f'IN {side} load, on the jack side'),
                  _part('470', 1 + n, 2, 1.5 * n, {'1': tip, '2': sel}, f'IN {side} series: limits the current if both contacts touch')]
    parts += [
        _part('toggle', 1, 3, 0.75, {'3': 'A_SEL', '2': 'COM', '1': 'B_SEL'}, 'A or B'),
        _part('10M', 5, 4, 1.5, {'1': 'COM', '2': GND}, 'holds the common contact at 0 V while the lever moves'),
        _part('4.7k', 6, 4, 0, {'1': 'COM', '2': 'BUF'}, 'clamp and op amp series'),
        _part('clamp', 1, 5, 0, {'1': VEE, '2': VCC, '3': 'BUF'}, 'clamp to the rails'),
        _part('comp', 1, 1, 3, {'1': 'DRV', '2': 'FB'}, 'OUT loop compensation'),
        _part('1k', 7, 2, 3, {'1': 'DRV', '2': 'OUT'}, 'OUT short protection'),
        _part('10k', 8, 3, 3, {'1': 'OUT', '2': 'FB'}, 'OUT feedback from the jack'),
        _part('jack', 3, 4.5, 3, {'T': 'OUT', 'S': GND, 'TN': None}, 'OUT'),
    ]
    return Sheet('switch', 'One A/B switch', tuple(parts), PORTS)


PORTS = ('BUF', 'DRV', 'FB')            # nets between a switch and its op amp section
# OPA2197 SOIC-8 sections: (output, inverting, non-inverting); unit 3 is the supply.
SECTIONS = {1: ('1', '2', '3'), 2: ('7', '6', '5')}


def _amp(name: str, title: str, used: int) -> Sheet:
    role, parts = 'output drivers', []
    for unit, (o, i, p) in SECTIONS.items():
        pins = {p: f'BUF{unit}', o: f'DRV{unit}', i: f'FB{unit}'} if unit <= used else {o: 'PARK', i: 'PARK', p: GND}
        parts.append(_part('opamp', 1, 0, 1.5 * (unit - 1), pins, role, unit))
    parts += [_part('opamp', 1, 1.5, 0, {'8': VCC, '4': VEE}, role, 3),
              _part('100n', 1, 2.5, 0, {'1': VCC, '2': GND}, 'VCC decoupling'),
              _part('100n', 2, 2.5, 1.5, {'1': GND, '2': VEE}, 'VEE decoupling')]
    return Sheet(name, title, tuple(parts), tuple(f'{port}{n}' for n in range(1, used + 1) for port in PORTS))


SHEETS = (_power('power', 'header'), _power('power-shrouded', 'shrouded'), _switch(),
          _amp('amp-single', 'Output driver, second section parked', 1), _amp('amp-dual', 'Output drivers', 2))
_COUNT = {'J': 3, 'SW': 1, 'R': 8, 'C': 1, 'D': 1}     # parts of one switch
_BEFORE = {'C': 4, 'D': 2}                              # numbers taken by the power and op amp sheets


def _instances(power: str, amp: str, switches: int) -> tuple[Instance, ...]:
    return (Instance(power, 'PWR', {}, {}),
            Instance(amp, 'AMP', {'C': 2}, {f'{port}{n}': f'{port}{n}' for n in range(1, switches + 1) for port in PORTS}),
            *(Instance('switch', f'S{n}', {k: _BEFORE.get(k, 0) + (n - 1) * count for k, count in _COUNT.items()},
                       {port: f'{port}{n}' for port in PORTS}) for n in range(1, switches + 1)))


VARIANTS = {
    'tzdm-ab-1u': ('tzdm-ab-1u: one A/B switch', _instances('power-shrouded', 'amp-single', 1)),
    'tzdm-ab-3u': ('tzdm-ab-3u: two A/B switches', _instances('power', 'amp-dual', 2)),
}


def placed(variant: str) -> dict[str, dict]:
    """{reference: {kind fields}} of every real part, for boards, parts lists and checks."""
    sheets, out = {s.name: s for s in SHEETS}, {}
    for inst in VARIANTS[variant][1]:
        for p in sheets[inst.sheet].parts:
            if not p.flag:
                out[designator(p, inst)] = dict(value=p.value, footprint=p.footprint.split(':')[1], group=inst.name, **p.attributes)
    return out


def switches(variant: str) -> dict[str, dict[str, str]]:
    """Switch name to the references of its panel parts."""
    return {i.name: {'A': f'J{i.first["J"] + 1}', 'B': f'J{i.first["J"] + 2}', 'OUT': f'J{i.first["J"] + 3}', 'SW': f'SW{i.first["SW"] + 1}'}
            for i in VARIANTS[variant][1] if i.sheet == 'switch'}


def nets(variant: str) -> dict[tuple[str, str], str | None]:
    """(reference, pin) to KiCad net name; None is unconnected."""
    sheets, out = {s.name: s for s in SHEETS}, {}
    for inst in VARIANTS[variant][1]:
        for p in sheets[inst.sheet].parts:
            if p.flag:
                continue
            for pin, net in p.pins.items():
                if net is not None and net not in GLOBAL:
                    net = f'/{inst.wiring[net]}' if net in inst.wiring else f'/{inst.name}/{net}'
                out[designator(p, inst), pin] = net
    return out
