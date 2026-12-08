#!/usr/bin/env python3
"""Regenerate the single A3 schematic and BOM. Native KiCad files are editable.

Run only with --overwrite after reviewing any schematic edits. Uses installed
KiCad symbols on regeneration; saved files and local libraries are standalone.
Does not regenerate or modify the board.
"""
import argparse
import copy
import csv
import json
import math
from pathlib import Path
import uuid

from kicad_sexpr import Atom as A, child, children, read, write

DEST = Path(__file__).resolve().parents[1]
LIB = Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols')
NS = uuid.UUID('98302354-2026-4000-8000-000000000001')
POWER_SYMBOLS = {'+3.3V': 'power:+3.3V', 'GND': 'power:GND'}
SWD_SYMBOL = 'Connector_Generic_MountingPin:Conn_01x03_MountingPin'
SWD_PINS = {'1': 'SWCLK', '2': 'GND', '3': 'SWDIO', 'MP': 'GND'}
BUTTON_SYMBOL = 'MPSI:Wurth_431256083716'


def uid(name):
    return str(uuid.uuid5(NS, name))


def e(tag, *values):
    return [A(tag), *values]


def n(value):
    return A(f'{value:g}')


def pt(tag, x, y, angle=None):
    return e(tag, n(x), n(y), *([] if angle is None else [n(angle)]))


def fx(size=0.9, hide=False, justify=None):
    return e('effects', e('font', e('size', n(size), n(size))),
             *([e('justify', A(justify))] if justify else []),
             *([e('hide', A('yes'))] if hide else []))


def library_symbol(lib_id):
    library, name = lib_id.split(':')
    symbols = {s[1]: s for s in children(read(LIB / (library + '.kicad_sym')), 'symbol')}

    def resolve(name):
        result = copy.deepcopy(symbols[name])
        parent = child(result, 'extends')
        if parent:
            base = resolve(parent[1])
            for sub in children(base, 'symbol'):
                sub[1] = sub[1].replace(parent[1] + '_', name + '_', 1)
            for tag in ['property', 'symbol']:
                replaced = {v[1] for v in children(result, tag)}
                base[:] = [v for v in base if not (isinstance(v, list) and v[0] == tag and v[1] in replaced)]
            base[1] = name
            base.extend(v for v in result[2:] if v[0] != 'extends')
            result = base
        return result

    result = resolve(name)
    result[1] = lib_id
    return result


def wurth_button_symbol():
    symbol = library_symbol('Switch:SW_Push_Shielded')
    symbol[1] = BUTTON_SYMBOL
    name = BUTTON_SYMBOL.split(':')[1]
    props = {p[1]: p for p in children(symbol, 'property')}
    props['Value'][2] = '431256083716'
    props['Footprint'][2] = BUTTON_SYMBOL
    props['Datasheet'][2] = 'https://www.we-online.com/components/products/datasheet/431256083716.pdf'
    props['Description'][2] = 'Würth WS-TATU right-angle THT tactile switch with grounded case'
    for unit in children(symbol, 'symbol'):
        unit[1] = unit[1].replace('SW_Push_Shielded', name, 1)
        for pin in children(unit, 'pin'):
            number = child(pin, 'number')
            if number[1] == 'SH':
                number[1] = '1'
                child(pin, 'name')[1] = 'CASE'
                second_tab = copy.deepcopy(pin)
                child(second_tab, 'number')[1] = '4'
                second_tab.append(e('hide', A('yes')))
                unit.append(second_tab)
            else:
                number[1] = {'1': '2', '2': '3'}[number[1]]
                child(pin, 'name')[1] = number[1]
    return symbol


def draw_indicators(s):
    s.text('FRONT PANEL INDICATORS', 303.53, 200.66, 1.25)
    indicators = [
        ('D1', 'R50', 'LED_GREEN', 'POWER', '+3.3V', 213.36),
        ('D2', 'R51', 'LED_YELLOW', 'STATUS 1', 'LED_STAT1', 231.14),
        ('D3', 'R52', 'LED_RED', 'STATUS 2', 'LED_STAT2', 248.92),
    ]
    for led, resistor, part, function, supply, y in indicators:
        anode = f'{led}_A'
        s.add(resistor, 'Device:R', 'R1K', {1: supply, 2: anode}, 332.74, y, angle=90, wired=('1', '2'))
        s.add(led, 'Device:LED', part, {1: 'GND', 2: anode}, 353.06, y,
              mirror_y=True, wired=('1', '2'), function=function)
        source = (311.15, y)
        s.net(supply, source)
        s.wire(source, s.pins[resistor, '1'])
        s.wire(s.pins[resistor, '2'], s.pins[led, '2'])
        cathode = s.pins[led, '1']
        corner = (365.76, y)
        ground = (365.76, round(y + 2.54, 6))
        s.wire(cathode, corner)
        s.wire(corner, ground)
        s.net('GND', ground)


def box(name, groups, width=12.7, top=(), bottom=()):
    """groups: units of (left, right) numbered/name/type pin lists."""
    result = e('symbol', 'MPSI:' + name, e('pin_names', e('offset', n(0.635))),
               e('in_bom', A('yes')), e('on_board', A('yes')),
               e('property', 'Reference', 'U', pt('at', 0, 0, 0), fx(hide=True)),
               e('property', 'Value', name, pt('at', 0, 0, 0), fx(hide=True)))
    for unit, (left, right) in enumerate(groups, 1):
        h = max(5.08, (max(len(left), len(right)) + 1) * 1.27)
        graphics = e('symbol', f'{name}_{unit}_1',
            e('rectangle', pt('start', -width, h), pt('end', width, -h),
              e('stroke', e('width', n(0.254)), e('type', A('default'))), e('fill', e('type', A('background')))))
        for side, pins in [(-1, left), (1, right)]:
            for index, (number, label, typ) in enumerate(pins):
                graphics.append(e('pin', A(typ), A('line'),
                    pt('at', side * (width + 2.54), h - 2.54 * (index + 1), 0 if side == -1 else 180),
                    e('length', n(2.54)), e('name', label, fx(0.8)), e('number', str(number), fx(0.8))))
        for side, pins in [(1, top), (-1, bottom)]:
            for index, (number, label, typ) in enumerate(pins):
                x = (2 * index - len(pins) + 1) * 1.27
                graphics.append(e('pin', A(typ), A('line'),
                    pt('at', x, side * (h + 2.54), 270 if side == 1 else 90),
                    e('length', n(2.54)), e('name', label, fx(0.8)), e('number', str(number), fx(0.8))))
        result.append(graphics)
    return result


class Drawing:
    def __init__(self, symbols, catalog):
        self.symbols, self.catalog = symbols, catalog
        self.parts, self.pins = {}, {}
        self.power_instances = {}
        self.root = e('kicad_sch', e('version', A('20250114')), e('generator', A('eeschema')),
            e('generator_version', '10.0'), e('uuid', uid('sheet')), e('paper', 'A3'),
            e('title_block', e('title', 'HP 9830 MPSI - RP2354B'), e('date', '2026-12-07'),
              e('rev', 'A2 draft'), e('company', 'Mattis Lind'),
              e('comment', A('1'), 'Direct HP inputs; discrete open-drain outputs; HP-powered; straight pendant cable')),
            e('lib_symbols', *copy.deepcopy(list(symbols.values()))),
            e('sheet_instances', e('path', '/', e('page', '1'))))

    def text(self, value, x, y, size=1):
        self.root.append(e('text', value, pt('at', x, y, 0), fx(size, justify='left'), e('uuid', uid('text/' + value))))

    def wire(self, a, b):
        if a == b:
            return
        # Show 6 mil explicitly in wire properties as well as on the sheet.
        self.root.append(e('wire', e('pts', pt('xy', *a), pt('xy', *b)),
            e('stroke', e('width', n(0.1524)), e('type', A('default'))), e('uuid', uid(f'wire/{a}/{b}'))))

    def label(self, net, x, y, right=False):
        self.root.append(e('label', net, pt('at', x, y, 0),
            fx(0.8, justify='left' if right else 'right'), e('uuid', uid(f'label/{net}/{x}/{y}'))))

    def junction(self, x, y):
        # Native default diameter and unspecified color inherit project and theme.
        self.root.append(e('junction', pt('at', x, y), e('diameter', n(0)),
            e('color', n(0), n(0), n(0), n(0)), e('uuid', uid(f'junction/{x}/{y}'))))

    def net(self, name, at, direction=None):
        """Place stock power symbols on supply nets and labels on signal nets."""
        if name not in POWER_SYMBOLS:
            self.label(name, *at, right=direction == 180)
            return
        if (name, at) in self.power_instances:
            return
        x, y = at
        ground = name == 'GND'
        if direction in (0, 180):
            angle = (270 if direction == 0 else 90) if ground else (90 if direction == 0 else 270)
            dx = -5.08 if direction == 0 else 5.08
            dy = 0
        else:
            angle, dx, dy = 0, 0, 3.81 if ground else -3.81
        ref = f'#PWR{len(self.power_instances) + 1:03}'
        self.power_instances[name, at] = ref
        self.root.append(e('symbol', e('lib_id', POWER_SYMBOLS[name]), pt('at', x, y, angle),
            e('unit', n(1)), e('in_bom', A('no')), e('on_board', A('yes')), e('dnp', A('no')),
            e('uuid', uid(f'power/{name}/{at}')),
            e('property', 'Reference', ref, pt('at', x, y, angle), fx(hide=True)),
            e('property', 'Value', name, pt('at', x + dx, y + dy, angle), fx(0.8, hide=ground)),
            e('pin', '1', e('uuid', uid(f'power-pin/{name}/{at}'))),
            e('instances', e('project', 'mpsi', e('path', '/' + uid('sheet'),
                e('reference', ref), e('unit', n(1)))))))

    def add(self, ref, lib, key, nets, x, y, unit=1, angle=0, wired=(), value=None, mirror_y=False, function=None):
        x, y = round(x / 1.27) * 1.27, round(y / 1.27) * 1.27
        data, symbol = self.catalog[key], self.symbols[lib]
        nets = {str(k): v for k, v in nets.items()}
        value = value or data['value']
        manual = data.get('assembly') == 'Manual THT'
        ins = e('symbol', e('lib_id', lib), pt('at', x, y, angle), e('unit', n(unit)),
                *([e('mirror', A('y'))] if mirror_y else []),
                e('in_bom', A('no' if ref.startswith('#') or manual else 'yes')),
                *([e('in_pos_files', A('no'))] if manual else []),
                e('on_board', A('no' if ref.startswith('#') else 'yes')), e('dnp', A('no')),
                e('uuid', uid(f'part/{ref}/{unit}')),
                e('instances', e('project', 'mpsi', e('path', '/' + uid('sheet'),
                    e('reference', ref), e('unit', n(unit))))))
        min_y = y
        for sub in children(symbol, 'symbol'):
            if int(sub[1].rsplit('_', 2)[1]) not in (0, unit):
                continue
            for pin in children(sub, 'pin'):
                number = child(pin, 'number')[1]
                px, py, pa = map(float, child(pin, 'at')[1:])
                a = math.radians(angle)
                px, py = round(x + px * math.cos(a) - py * math.sin(a), 6), round(y - px * math.sin(a) - py * math.cos(a), 6)
                pa = (pa + angle) % 360
                if mirror_y:
                    px = round(2 * x - px, 6)
                    pa = (180 - pa) % 360
                self.pins[(ref, number)] = (px, py)
                min_y = min(min_y, py)
                ins.append(e('pin', number, e('uuid', uid(f'pin/{ref}/{number}'))))
                if number in wired:
                    continue
                net = nets.get(number)
                if net is None:
                    self.root.append(e('no_connect', pt('at', px, py), e('uuid', uid(f'nc/{ref}/{number}'))))
                else:
                    dx, dy = {0: (-2.54, 0), 180: (2.54, 0), 90: (0, 2.54), 270: (0, -2.54)}[int(pa)]
                    end = round(px + dx, 6), round(py + dy, 6)
                    self.wire((px, py), end)
                    self.net(net, end, pa)
        if lib in ['Device:R', 'Device:C', 'Device:L']:
            rx, ry, vx, vy = (x + 2.54, y - 1.27, x + 2.54, y + 1.27) if angle == 0 else (x, y - 3.81, x, y + 2.54)
        elif lib == 'Transistor_FET:2N7002':
            rx, ry, vx, vy = x + 7.62, y - 2.54, x + 7.62, y
        elif lib == 'MPSI:RP2354B':
            rx, ry, vx, vy = x, y - 1.27, x, y + 1.27
        elif lib == 'power:PWR_FLAG':
            rx, ry, vx, vy = x, y, x, y - 3.81
        else:
            rx, ry, vx, vy = x, min_y - 6.985, x, min_y - 4.445
        for name, val, px, py, hidden in [
            ('Reference', ref, rx, ry, ref.startswith('#')), ('Value', value, vx, vy, function is not None),
            ('Footprint', data.get('footprint', ''), x, y, True),
            ('Datasheet', data.get('datasheet', ''), x, y, True),
            ('MPN', data.get('mpn', ''), x, y, True),
            ('Manufacturer', data.get('manufacturer', ''), x, y, True),
            ('LCSC', data.get('lcsc', ''), x, y, True),
            ('JLCPCB class', data.get('category', ''), x, y, True)]:
            ins.append(e('property', name, val, pt('at', px, py, angle), fx(hide=hidden)))
        if function is not None:
            ins.append(e('property', 'Function', function, pt('at', vx, vy, angle), fx()))
        self.root.append(ins)
        if ref not in self.parts and not ref.startswith('#'):
            self.parts[ref] = dict(data, reference=ref, value=value, nets=nets)
        elif ref in self.parts:
            self.parts[ref]['nets'].update(nets)

    def fanout(self, name, pins, y):
        """Connect vertical pin stubs to a horizontal rail, split at every tee."""
        points = [(x, y) for x, _ in pins]
        for pin, point in zip(pins, points):
            self.wire(pin, point)
        points.sort()
        for first, second in zip(points, points[1:]):
            self.wire(first, second)
        for point in points[1:-1]:
            self.junction(*point)
        center = points[len(points) // 2]
        direction = -1 if y < pins[0][1] else 1
        end = center[0], round(y + direction * 2.54, 6)
        self.wire(center, end)
        if len(points) > 1 and center in (points[0], points[-1]):
            self.junction(*center)
        self.net(name, end)

    def ground_pair(self, first, second):
        """Join adjacent right-facing ground pins at a visible tee."""
        x = round(first[0] + 2.54, 6)
        tee = x, second[1]
        self.wire(first, (x, first[1]))
        self.wire((x, first[1]), tee)
        self.wire(second, tee)
        end = round(x + 2.54, 6), second[1]
        self.wire(tee, end)
        self.junction(*tee)
        self.net('GND', end, 180)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    if (DEST / 'mpsi.kicad_sch').exists() and not args.overwrite:
        parser.error('schematic exists; review GUI edits before using --overwrite')
    catalog = json.loads((DEST / 'parts.json').read_text())
    standard = ['Device:R', 'Device:C', 'Device:L', 'Device:Crystal_GND24', 'Device:LED',
                'Transistor_FET:2N7002', SWD_SYMBOL,
                'power:PWR_FLAG', *POWER_SYMBOLS.values(), 'Regulator_Linear:TLV75533PDRV',
                'Power_Protection:USBLC6-2SC6']
    symbols = {s: library_symbol(s) for s in standard}
    symbols[BUTTON_SYMBOL] = wurth_button_symbol()
    for s in children(read(DEST / 'reference/connector_symbols.kicad_sym'), 'symbol'):
        symbols[s[1]] = s
    # One physical MCU symbol, with bus inputs on the left and sink outputs on the right.
    original = library_symbol('MCU_RaspberryPi:RP2354B')
    all_pins = [p for sub in children(original, 'symbol') for p in children(sub, 'pin')]
    pins = {child(p, 'name')[1]: (child(p, 'number')[1], child(p, 'name')[1], str(p[1])) for p in all_pins}
    gp = {int(name.split('/')[0][4:]): value for name, value in pins.items() if name.startswith('GPIO')}
    hp_in = list(range(16)) + [30, 31]
    hp_out = list(range(16, 30))
    peri = [pins[v] for v in ['QSPI_SCLK', 'QSPI_SD0', 'QSPI_SD1', 'QSPI_SD2', 'QSPI_SD3', '~{QSPI_SS}',
                             'XIN', 'XOUT', 'USB_DM', 'USB_DP', 'SWCLK', 'SWDIO', 'RUN']]
    supplies = [(child(p, 'number')[1], child(p, 'name')[1], str(p[1])) for p in all_pins
                if not child(p, 'name')[1].startswith('GPIO') and child(p, 'name')[1] not in {v[1] for v in peri}]
    left = [gp[i] for i in hp_in] + peri
    right = [gp[i] for i in hp_out] + [gp[i] for i in range(32, 48)]
    supply_names = {'IOVDD', 'ADC_AVDD', 'USB_OTP_VDD', 'QSPI_IOVDD', 'VREG_VIN'}
    top = sorted((p for p in supplies if p[1] in supply_names), key=lambda p: (p[1] != 'IOVDD', int(p[0])))
    bottom = [p for name in ('VREG_AVDD', 'VREG_LX', 'VREG_FB', 'DVDD', 'GND', 'VREG_PGND')
              for p in supplies if p[1] == name]
    symbols['MPSI:RP2354B'] = box('RP2354B', [(left, right)], width=27.94, top=top, bottom=bottom)
    assert len({p[0] for p in left + right + top + bottom}) == 81
    symbols['MPSI:PSRAM'] = box('PSRAM', [([(1, 'CE#', 'input'), (6, 'CLK', 'input'), (5, 'DQ0', 'bidirectional'),
        (2, 'DQ1', 'bidirectional'), (3, 'DQ2', 'bidirectional'), (7, 'DQ3', 'bidirectional')],
        [(8, 'VDD', 'power_in'), (4, 'VSS', 'power_in')])], width=6.35)
    symbols['MPSI:SD'] = box('SD', [([(1, 'DAT3/CS', 'passive'), (2, 'CMD/MOSI', 'passive'), (5, 'CLK', 'passive'),
        (7, 'DAT0/MISO', 'passive'), (8, 'DAT1', 'passive'), (9, 'DAT2', 'passive')],
        [(4, 'VDD', 'power_in'), (3, 'VSS1', 'power_in'), (6, 'VSS2', 'power_in'),
         (10, 'DETECT', 'passive'), (11, 'WP', 'passive'), ('SH', 'SHELL', 'passive')])], width=10.16)
    symbols['MPSI:SP3232'] = box('SP3232', [([(11, 'T1IN', 'input'), (12, 'R1OUT', 'output'), (10, 'T2IN', 'input'),
        (9, 'R2OUT', 'output'), (16, 'VCC', 'power_in'), (15, 'GND', 'power_in'), (1, 'C1+', 'passive'), (3, 'C1-', 'passive')],
        [(14, 'T1OUT', 'output'), (13, 'R1IN', 'input'), (7, 'T2OUT', 'output'), (8, 'R2IN', 'input'),
         (2, 'V+', 'passive'), (6, 'V-', 'passive'), (4, 'C2+', 'passive'), (5, 'C2-', 'passive')])], width=7.62)
    symbols['MPSI:TPS2553'] = box('TPS2553', [([(1, 'IN', 'power_in'), (3, 'EN', 'input'), (5, 'ILIM', 'passive')],
        [(6, 'OUT', 'power_out'), (4, 'FAULT#', 'open_collector'), (2, 'GND', 'power_in')])], width=7.62)
    symbols['MPSI:RJ9'] = box('RJ9', [([(1, '1', 'passive'), (2, '2', 'passive'), (3, '3', 'passive'), (4, '4', 'passive')], [])], width=2.54)
    # Save custom symbols alongside the embedded copy; avoid library mismatch warnings.
    custom = []
    for key, value in symbols.items():
        if key.startswith('MPSI:'):
            sym = copy.deepcopy(value)
            sym[1] = key.split(':')[1]
            custom.append(sym)
    write(DEST / 'MPSI.kicad_sym', e('kicad_symbol_lib', e('version', A('20241209')),
        e('generator', A('kicad_symbol_editor')), *custom))
    s = Drawing(symbols, catalog)
    counts = {}

    def auto(prefix, lib, key, nets, x, y, **kwargs):
        counts[prefix] = counts.get(prefix, 0) + 1
        ref = prefix + str(counts[prefix])
        s.add(ref, lib, key, nets, x, y, **kwargs)
        return ref

    def resistor(key, first, second, x, y, **kwargs):
        return auto('R', 'Device:R', key, {1: first, 2: second}, x, y, **kwargs)

    def cap(key, first, second, x, y, **kwargs):
        return auto('C', 'Device:C', key, {1: first, 2: second}, x, y, **kwargs)

    contacts = json.loads((DEST / 'reference/hp_contacts.json').read_text())
    s.add('J1', 'Connector_Generic:Conn_02x25_Row_Letter_First', 'HP', contacts, 36.83, 60.96)
    inputs = [f'DO{i}' for i in range(8)] + [f'SO{i}' for i in range(4)] + [f'CO{i}' for i in range(4)]
    outputs = [f'nDI{i}' for i in range(8)] + [f'nSI{i}' for i in range(4)] + ['nCFI', 'nSSI']
    gpio = {i: net for i, net in enumerate(inputs)}
    gpio.update({16 + i: 'S_' + net[1:] for i, net in enumerate(outputs)})
    gpio.update({30: 'nCEO', 31: 'nSIH', 32: 'SD_MISO', 33: 'SD_CS_N', 34: 'SD_SCK', 35: 'SD_MOSI',
        36: 'UART_TX', 37: 'UART_RX', 38: 'PEND_EN', 39: 'USB_PRESENT_N', 40: 'SD_DETECT_N', 41: 'SD_WP',
        42: 'PEND_FAULT_N', 43: 'LED_STAT1', 44: 'LED_STAT2', 45: None, 46: None, 47: 'PSRAM_CS_N'})
    mcu = {gp[i][0]: net for i, net in gpio.items()}
    for p in peri + supplies:
        pin, name, typ = p
        mcu[pin] = '+1V1' if name in ['DVDD', 'VREG_FB'] else '+3.3V' if name in ['IOVDD', 'ADC_AVDD', 'USB_OTP_VDD', 'QSPI_IOVDD', 'VREG_VIN'] else 'GND' if name in ['GND', 'VREG_PGND'] else {'VREG_AVDD': 'VREG_AVDD', 'VREG_LX': 'VREG_LX', '~{QSPI_SS}': 'FLASH_CS_N'}.get(name, name)
    s.add('U1', 'MPSI:RP2354B', 'MCU', mcu, 128.27, 62.23, wired=tuple(p[0] for p in top + bottom))
    s.fanout('+3.3V', [s.pins['U1', p[0]] for p in top], 15.24)
    for net, rail_y in [('VREG_AVDD', 106.68), ('VREG_LX', 110.49), ('+1V1', 107.95), ('GND', 107.95)]:
        s.fanout(net, [s.pins['U1', p[0]] for p in bottom if mcu[p[0]] == net], rail_y)
    s.text('HP CONNECTOR', 15, 16, 1.4)
    s.text('a = B.Cu / b = F.Cu', 16, 20, 0.9)
    s.text('HP INPUTS AND PERIPHERALS', 70, 18, 1.2)
    s.text('SINK DRIVERS AND GPIO', 164, 18, 1.2)
    s.text('HP inputs use the powered digital FT pads.', 177, 69, 0.95)
    s.text('3.3 V must be valid while the HP bus is active.', 177, 73, 0.95)
    # Storage.
    s.add('U2', 'MPSI:PSRAM', 'PSRAM', {1: 'PSRAM_CS_N', 2: 'QSPI_SD1', 3: 'QSPI_SD2', 4: 'GND',
        5: 'QSPI_SD0', 6: 'QSPI_SCLK', 7: 'QSPI_SD3', 8: '+3.3V'}, 275.59, 41.91)
    resistor('R1K', '+3.3V', 'PSRAM_CS_N', 248.92, 63.5)
    cap('C100N', '+3.3V', 'GND', 275.59, 64.77)
    cap('C4U7', '+3.3V', 'GND', 299.72, 64.77)
    s.text('8 MiB PSRAM / 3.3 V', 245, 20, 1.4)
    s.text('CS1 = GPIO47 (QMI F9)', 246, 78, 0.9)
    s.text('Shared clock/data with in-package flash.', 246, 82, 0.9)
    s.add('J3', 'MPSI:SD', 'SD', {1: 'SD_CS_N', 2: 'SD_MOSI', 3: 'GND', 4: '+3.3V', 5: 'SD_SCK', 6: 'GND',
        7: 'SD_MISO', 8: 'SD_DAT1', 9: 'SD_DAT2', 10: 'SD_DETECT_N', 11: 'SD_WP', 'SH': 'GND'},
        365.76, 41.91, wired=('3', '6'))
    s.ground_pair(s.pins['J3', '3'], s.pins['J3', '6'])
    for i, net in enumerate(['SD_CS_N', 'SD_MISO', 'SD_DAT1', 'SD_DAT2', 'SD_DETECT_N', 'SD_WP']):
        resistor('R10K', '+3.3V', net, 325.12 + i * 13.97, 71.12)
    sd_caps = [cap(key, '+3.3V', 'GND', x, 95.25, wired=('1', '2')) for key, x in
               [('C100N', 342.9), ('C22U', 370.84), ('C22U', 397.51)]]
    s.fanout('+3.3V', [s.pins[ref, '1'] for ref in sd_caps], 86.36)
    s.fanout('GND', [s.pins[ref, '2'] for ref in sd_caps], 102.87)
    s.text('FULL-SIZE SD / SPI0', 331, 20, 1.4)
    # All fourteen driver stages are drawn with physical gate connections.
    s.text('HP OPEN-DRAIN DRIVERS: GPIO HIGH SINKS THE HP LINE', 15, 109, 1.4)
    for i, hp in enumerate(outputs):
        x, y = 16.51 + 55.88 * (i % 7), 124.46 + 29.21 * (i // 7)
        ref = f'Q{i+1}'
        gate = 'G_' + hp[1:]
        s.add(ref, 'Transistor_FET:2N7002', 'FET', {1: gate, 2: 'GND', 3: hp}, x + 21.59, y, wired=('1', '2'))
        sr = resistor('R100', 'S_' + hp[1:], gate, x + 5.08, y, angle=90, wired=('2',))
        pd = resistor('R10K', gate, 'GND', x + 12.7, y + 7.62, wired=('1', '2'))
        # R rotated 90: pin1 left (MCU), pin2 right (gate).
        top = s.pins[(pd, '1')]
        fet_gate = s.pins[(ref, '1')]
        node = top[0], fet_gate[1]
        s.wire(s.pins[(sr, '2')], node)
        s.wire(node, fet_gate)
        s.wire(top, node)
        s.junction(*node)
        source, bottom = s.pins[(ref, '2')], s.pins[(pd, '2')]
        s.wire(source, (source[0], bottom[1]))
        s.wire(bottom, (source[0], bottom[1]))
        s.net('GND', (source[0], bottom[1]))
    s.text('All sources to GND; drains to HP. Each gate: 100R series + 10k pull-down. Firmware preloads gates LOW.', 15, 174, 1)
    # Board 3V3 power: HP only, no USB power OR circuit.
    s.text('HP +5 V TO 3.3 V LINEAR REGULATOR', 15, 184, 1.25)
    s.add('U3', 'Regulator_Linear:TLV75533PDRV', 'LDO', {1: '+3.3V', 2: None, 3: 'GND', 4: 'HP_5V',
        5: None, 6: 'HP_5V', 7: 'GND'}, 48.26, 210.82, wired=('1', '3', '4', '6', '7'))
    cin = cap('C22U', 'HP_5V', 'GND', 20.32, 227.33, wired=('1', '2'))
    cout = cap('C22U', '+3.3V', 'GND', 76.2, 227.33, wired=('1', '2'))
    vin, en, vout = [s.pins['U3', pin] for pin in ('6', '4', '1')]
    cin_top, cout_top = s.pins[cin, '1'], s.pins[cout, '1']
    vin_corner = cin_top[0], vin[1]
    en_tee = 33.02, vin[1]
    s.wire(vin, en_tee)
    s.wire(en_tee, vin_corner)
    s.wire(vin_corner, cin_top)
    vin_label = round(vin_corner[0] - 2.54, 6), vin_corner[1]
    s.wire(vin_label, vin_corner)
    s.label('HP_5V', *vin_label)
    s.junction(*vin_corner)
    s.wire(en, (en_tee[0], en[1]))
    s.wire((en_tee[0], en[1]), en_tee)
    s.junction(*en_tee)
    vout_tee = cout_top[0], vout[1]
    s.wire(vout, vout_tee)
    s.wire(vout_tee, cout_top)
    s.wire(vout_tee, (vout_tee[0], 203.2))
    s.junction(*vout_tee)
    s.net('+3.3V', (vout_tee[0], 203.2))
    s.fanout('GND', [s.pins[cin, '2'], s.pins['U3', '3'], s.pins[cout, '2']], 238.76)
    s.text('Solder exposed pad to GND copper for heat spreading.', 15, 250, 0.95)
    s.text('MCU, PSRAM and SD use 3.3 V. Pendant uses HP +5 V.', 15, 254, 0.95)
    s.text('Check SD current peaks and regulator temperature.', 15, 258, 0.95)
    # Core supply loop and all fourteen separate package bypass positions.
    s.text('MCU CORE SUPPLY / LOCAL BYPASS', 108, 184, 1.25)
    s.add('L1', 'Device:L', 'CORE_L', {1: '+1V1', 2: 'VREG_LX'}, 187.96, 193.04, angle=270)
    resistor('R33', '+3.3V', 'VREG_AVDD', 187.96, 205.74, angle=90)
    for x, net in [(163.83, '+3.3V'), (185.42, '+1V1'), (207.01, 'VREG_AVDD')]:
        cap('C4U7', net, 'GND', x, 223.52)
    for i, pad in enumerate([5, 15, 24, 29, 41, 50, 60, 76, 59, 68, 69, 10, 32, 51]):
        cap('C100N', mcu[str(pad)], 'GND', 111.76 + (i % 7) * 15.24, 243.84 + (i // 7) * 21.59)
    s.text('L1 dot and core LC placement: copy Raspberry Pi reference.', 108, 281, 0.9)
    # USB plus crystal, boot/reset and SWD in a compact block.
    s.text('USB-C / RECOVERY / DEBUG', 229, 184, 1.25)
    s.add('J2', 'MPSI:USB_C_HRO_12', 'USB', {1: 'GND', 2: 'USB_VBUS', 3: None, 4: 'CC1', 5: 'USB_DM_CONN',
        6: 'USB_DP_CONN', 7: 'USB_DM_CONN', 8: 'USB_DP_CONN', 9: None, 10: 'CC2', 11: 'USB_VBUS', 12: 'GND', 13: 'GND'},
        247.65, 209.55, wired=('12', '13'))
    s.ground_pair(s.pins['J2', '12'], s.pins['J2', '13'])
    resistor('R5K1', 'CC1', 'GND', 234.95, 240.03)
    resistor('R5K1', 'CC2', 'GND', 256.54, 240.03)
    s.add('U5', 'Power_Protection:USBLC6-2SC6', 'USB_ESD', {1: 'USB_DP_CONN', 2: 'GND', 3: 'USB_DM_CONN',
        4: 'USB_DM_CONN', 5: 'USB_VBUS', 6: 'USB_DP_CONN'}, 292.1, 202.0)
    resistor('R27', 'USB_DP_CONN', 'USB_DP', 289.56, 222.25, angle=90)
    resistor('R27', 'USB_DM_CONN', 'USB_DM', 289.56, 233.68, angle=90)
    cap('C100N', 'USB_VBUS', 'GND', 316.23, 223.52)
    # VBUS sense via the same Basic MOSFET; no unpowered GPIO divider injection.
    s.add('Q15', 'Transistor_FET:2N7002', 'FET', {1: 'USB_VBUS_GATE', 2: 'GND', 3: 'USB_PRESENT_N'}, 308.61, 253.0)
    resistor('R100K', 'USB_VBUS_GATE', 'GND', 320.04, 245.11)
    resistor('R10K', '+3.3V', 'USB_PRESENT_N', 287.02, 254.0)
    s.add('SW1', BUTTON_SYMBOL, 'BUTTON', {1: 'GND', 2: 'BOOT_SW', 3: 'GND', 4: 'GND'},
          237.49, 264.16, wired=('4',), function='BOOTSEL')
    resistor('R1K', 'FLASH_CS_N', 'BOOT_SW', 269.24, 263.0, angle=90)
    s.add('SW2', BUTTON_SYMBOL, 'BUTTON', {1: 'GND', 2: 'RUN', 3: 'GND', 4: 'GND'},
          237.49, 280.67, wired=('4',), function='RESET')
    resistor('R10K', '+3.3V', 'RUN', 269.24, 279.4, angle=90)
    s.add('J5', SWD_SYMBOL, 'SWD', SWD_PINS, 307.34, 278.13)
    # Crystal next to QMI block, separated from dense USB area.
    s.add('Y1', 'Device:Crystal_GND24', 'XTAL', {1: 'XIN', 2: 'GND', 3: 'XTAL_OUT', 4: 'GND'}, 195.58, 97.79)
    resistor('R1K', 'XOUT', 'XTAL_OUT', 224.79, 97.79, angle=90)
    cap('C15P', 'XIN', 'GND', 179.07, 97.79)
    cap('C15P', 'XTAL_OUT', 'GND', 247.65, 97.79)
    # True RS232, matching the pendant's selected transceiver and pump caps.
    s.text('PENDANT: TRUE RS-232 / STRAIGHT CORD', 329, 184, 1.15)
    s.add('U4', 'MPSI:SP3232', 'RS232', {1: 'CP1P', 2: 'RS_VP', 3: 'CP1N', 4: 'CP2P', 5: 'CP2N', 6: 'RS_VM',
        7: None, 8: 'GND', 9: None, 10: 'GND', 11: 'UART_TX', 12: 'UART_RX',
        13: 'RS232_RX', 14: 'RS232_TX', 15: 'GND', 16: '+3.3V'}, 365.76, 202.0)
    for i, (a, b) in enumerate([('CP1P', 'CP1N'), ('CP2P', 'CP2N'), ('RS_VP', 'GND'), ('RS_VM', 'GND'), ('+3.3V', 'GND')]):
        cap('C100N', a, b, 331.47 + i * 15.24, 230.0)
    s.add('U6', 'MPSI:TPS2553', 'PEND_SW', {1: 'HP_5V', 2: 'GND', 3: 'PEND_EN', 4: 'PEND_FAULT_N',
        5: 'PEND_ILIM', 6: 'PEND_5V'}, 349.25, 252.73)
    resistor('R100K', 'PEND_ILIM', 'GND', 332.74, 272.0)
    resistor('R10K', 'PEND_EN', 'GND', 354.33, 272.0)
    resistor('R10K', '+3.3V', 'PEND_FAULT_N', 375.92, 272.0)
    cap('C100N', 'HP_5V', 'GND', 388.62, 280.67)
    cap('C4U7', 'PEND_5V', 'GND', 405.13, 280.67)
    s.add('J4', 'MPSI:RJ9', 'RJ9', {1: 'RS232_RX', 2: 'GND', 3: 'RS232_TX', 4: 'PEND_5V'}, 396.24, 254.0)
    s.text('J4->pendant: 1->4 RX<-TX; 2->3 GND', 330, 173, 0.9)
    s.text('3->2 TX->RX; 4->1 +5 V. See README.', 330, 177, 0.9)
    resistor('R100', 'USB_VBUS', 'USB_VBUS_GATE', 287.02, 245.11, angle=90)
    draw_indicators(s)
    # Flags describe the real external source and the passive core LC rails.
    for i, net in enumerate(['HP_5V', 'GND', '+1V1', 'VREG_AVDD']):
        s.add(f'#FLG{i+1}', 'power:PWR_FLAG', 'FLAG', {1: net}, 23 + i * 23, 280)
    # Deduplicate stacked pins / labels, while retaining every physical pin.
    seen, out = set(), []
    for item in s.root:
        key = None
        if isinstance(item, list) and item[0] in ['wire', 'label', 'no_connect', 'junction']:
            key = json.dumps(item[:-1])
        if key is not None and key in seen:
            continue
        if key is not None:
            seen.add(key)
        out.append(item)
    write(DEST / 'mpsi.kicad_sch', out)
    for kind, location in [('fp', 'MPSI.pretty'), ('sym', 'MPSI.kicad_sym')]:
        write(DEST / (kind + '-lib-table'), e(kind + '_lib_table', e('version', n(7)),
            e('lib', e('name', 'MPSI'), e('type', 'KiCad'), e('uri', '${KIPRJMOD}/' + location),
              e('options', ''), e('descr', 'MPSI local library'))))
    with (DEST / 'bom.csv').open('w') as f:
        fields = ['Designators', 'Quantity', 'Value', 'MPN', 'Manufacturer', 'Footprint', 'LCSC', 'JLCPCB class',
                  'Assembly', 'Stock observed', 'Checked date', 'Source', 'Selection reason']
        writer = csv.writer(f)
        writer.writerow(fields)
        groups = {}
        for ref, part in s.parts.items():
            groups.setdefault((part.get('lcsc', ''), part['mpn'], part['footprint']), []).append(ref)
        for refs in groups.values():
            p = s.parts[refs[0]]
            writer.writerow([','.join(refs), len(refs), p['value'], p['mpn'], p['manufacturer'], p['footprint'],
                p.get('lcsc', ''), p['category'], p['assembly'], p.get('stock', ''), p.get('checked_date', ''),
                p.get('source', ''), p.get('reason', '')])
    with (DEST / 'bom_jlcpcb.csv').open('w') as f:
        writer = csv.writer(f)
        writer.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
        for refs in groups.values():
            p = s.parts[refs[0]]
            if p['assembly'] == 'JLCPCB SMT':
                writer.writerow([p['mpn'], ','.join(refs), p['footprint'], p['lcsc']])
    (DEST / 'connectivity.json').write_text(json.dumps({
        'gpio': gpio, 'mcu': mcu, 'hp_contacts': contacts, 'parts': s.parts,
        'pendant_cable': {'host_to_pendant': {'1': '4', '2': '3', '3': '2', '4': '1'},
                          'host_contacts': {'1': 'RS232_RX', '2': 'GND', '3': 'RS232_TX', '4': 'PEND_5V'}}}, indent=2) + '\n')
    # Give J1 its schematic identity without changing geometry.
    board = read(DEST / 'mpsi.kicad_pcb')
    connector = next(fp for fp in children(board, 'footprint') if fp[1] == 'MPSI:HP9830_EDAC_2x25')
    connector[:] = [v for v in connector if not (isinstance(v, list) and v[0] in ['path', 'sheetfile', 'sheetname'])]
    connector.append(e('path', '/' + uid('sheet') + '/' + uid('part/J1/1')))
    write(DEST / 'mpsi.kicad_pcb', board)
    print(f'Generated one A3 sheet: {len(s.parts)} positions, {len(groups)} BOM lines.')


if __name__ == '__main__':
    main()
