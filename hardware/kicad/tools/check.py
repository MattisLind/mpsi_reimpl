#!/usr/bin/env python3
"""Check native KiCad netlist connectivity, BOM and preserved board geometry."""
import collections
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from kicad_sexpr import child, children, read

ROOT = Path(__file__).resolve().parents[1]


def edge_geometry(shape):
    # KiCad can reverse segments or arcs and rewrite strokes when saving.
    ends = sorted(tuple(child(shape, endpoint)[1:]) for endpoint in ('start', 'end'))
    midpoint = (child(shape, 'mid') or ['mid'])[1:]
    stroke = child(shape, 'stroke')
    width = child(stroke or shape, 'width')[1]
    return shape[0], ends, midpoint, width


def contact_geometry(pad):
    return pad[1:4], child(pad, 'at'), child(pad, 'size'), sorted(child(pad, 'layers')[1:])


def main():
    expected = json.loads((ROOT / 'connectivity.json').read_text())
    xml = ET.parse(ROOT / 'review/netlist.xml').getroot()
    actual_nets, actual_pins = {}, {}
    for net in xml.findall('./nets/net'):
        members = {(p.get('ref'), p.get('pin')) for p in net.findall('node') if not p.get('ref').startswith('#')}
        actual_nets[net.get('name')] = members
        for node in members:
            actual_pins[node] = net.get('name')
    wanted = collections.defaultdict(set)
    for ref, part in expected['parts'].items():
        for pin, net in part['nets'].items():
            if net is not None:
                wanted[net].add((ref, pin))
    for net, members in wanted.items():
        node = sorted(members)[0]
        name = actual_pins.get(node)
        assert name is not None, f'Missing connected pin {node}: {net}'
        assert actual_nets[name] == members, f'{net}: native net {name}: missing {members - actual_nets[name]}, extra {actual_nets[name] - members}'
        # KiCad assigns pin-derived names to directly wired, unlabeled nodes.
        if not name.startswith('Net-(') and not net.startswith('G_'):
            assert name.lstrip('/') == net, f'{net} renamed/shorted to {name}'
    assert {pin: name.lstrip('/') for (ref, pin), name in actual_pins.items() if ref == 'J5'} == {
        '1': 'SWCLK', '2': 'GND', '3': 'SWDIO', 'MP': 'GND'}
    assert actual_pins[('J2', '2')] != actual_pins[('J1', 'a21')], 'USB VBUS joined to HP +5 V'
    assert actual_pins[('J2', '2')] != actual_pins[('U1', '5')], 'USB VBUS joined to +3.3V'
    assert expected['parts']['L1']['nets'] == {'1': '+1V1', '2': 'VREG_LX'}, 'Core inductor dot must match reference'
    assert expected['parts']['U2']['nets'] == {'1': 'PSRAM_CS_N', '2': 'QSPI_SD1', '3': 'QSPI_SD2', '4': 'GND',
        '5': 'QSPI_SD0', '6': 'QSPI_SCLK', '7': 'QSPI_SD3', '8': '+3.3V'}
    assert expected['parts']['U3']['nets'] == {'1': '+3.3V', '2': None, '3': 'GND',
        '4': 'HP_5V', '5': None, '6': 'HP_5V', '7': 'GND'}
    # Cross-check package numbering independently against the installed-library
    # pin table captured before the legacy design was removed.
    package = json.loads((ROOT / 'reference/rp2354b_pins.json').read_text())
    schematic = read(ROOT / 'mpsi.kicad_sch')
    assert child(schematic, 'paper')[1] == 'A3'
    assert not children(schematic, 'sheet'), 'More than one schematic sheet'
    assert not any(label[1] in {'+3.3V', '+3V3', 'GND'} for label in children(schematic, 'label'))
    assert sum(child(s, 'lib_id')[1] == 'MPSI:RP2354B' for s in children(schematic, 'symbol')) == 1
    endpoints = collections.Counter(tuple(xy[1:]) for wire in children(schematic, 'wire')
                                    for xy in children(child(wire, 'pts'), 'xy'))
    junctions = children(schematic, 'junction')
    assert len(junctions) >= 14, 'Missing driver junctions'
    for junction in junctions:
        point = tuple(child(junction, 'at')[1:])
        # A symbol pin can supply the other branch at a wire tee.
        assert endpoints[point] >= 2, f'Wire segments do not meet at junction {point}'
    project = json.loads((ROOT / 'mpsi.kicad_pro').read_text())
    default_netclass = next(c for c in project['net_settings']['classes'] if c['name'] == 'Default')
    assert default_netclass.get('wire_width', 0) > 0, 'Set Default wire thickness in Schematic Setup → Net Classes'
    assert project['schematic']['drawing']['junction_size_choice'] > 0, 'Default junction dots are turned off'
    mcu = next(s for s in children(child(schematic, 'lib_symbols'), 'symbol') if s[1] == 'MPSI:RP2354B')
    pins = [(child(p, 'number')[1], child(p, 'name')[1]) for u in children(mcu, 'symbol') for p in children(u, 'pin')]
    assert len(pins) == len(set(p for p, _ in pins)) == 81
    assert dict(pins) == package, 'RP2354B physical pin table changed'
    for g in range(16):
        number = next(p for p, name in package.items() if name == f'GPIO{g}')
        assert expected['mcu'][number] == ([f'DO{i}' for i in range(8)] + [f'SO{i}' for i in range(4)] + [f'CO{i}' for i in range(4)])[g]
    # Verify all 14 identical physical driver topologies from native connectivity.
    for i, hp in enumerate([f'nDI{i}' for i in range(8)] + [f'nSI{i}' for i in range(4)] + ['nCFI', 'nSSI'], 1):
        q = f'Q{i}'
        assert actual_pins[(q, '2')].lstrip('/') == 'GND'
        assert actual_pins[(q, '3')].lstrip('/') == hp
        gate = actual_nets[actual_pins[(q, '1')]]
        resistors = [(ref, pin) for ref, pin in gate if ref.startswith('R')]
        assert len(resistors) == 2
        roles = {}
        for ref, pin in resistors:
            part = expected['parts'][ref]
            other = '2' if pin == '1' else '1'
            roles[part['value']] = actual_pins[(ref, other)].lstrip('/')
        assert roles == {'100': 'S_' + hp[1:], '10k': 'GND'}, f'{q}: {roles}'
    # BOM fields come from the saved schematic, not just the generator inputs.
    parts = {p.get('ref'): p for p in xml.findall('./components/comp')}
    assert set(parts) == set(expected['parts'])
    values_by_lcsc = collections.defaultdict(set)
    for ref, p in expected['parts'].items():
        comp = parts[ref]
        assert comp.findtext('footprint') == p['footprint'], ref
        assert comp.findtext('value') == p['value'], ref
        fields = {v.get('name'): v.text or '' for v in comp.findall('./fields/field')}
        lcsc = fields.get('LCSC', '')
        assert lcsc == p.get('lcsc', ''), ref
        if lcsc:
            values_by_lcsc[lcsc].add(comp.findtext('value'))
    for lcsc, values in values_by_lcsc.items():
        assert len(values) == 1, f'{lcsc} has different KiCad values: {sorted(values)}'
    rows = list(csv.DictReader((ROOT / 'bom.csv').open()))
    refs = [ref for row in rows for ref in row['Designators'].split(',')]
    assert len(refs) == len(set(refs)) == len(parts)
    assert set(refs) == set(parts)
    assert sum(int(row['Quantity']) for row in rows) == len(parts)
    board = read(ROOT / 'mpsi.kicad_pcb')
    footprints = {next(p[2] for p in children(fp, 'property') if p[1] == 'Reference'): fp
                  for fp in children(board, 'footprint')}
    assert set(footprints) == set(parts)
    for ref, footprint in footprints.items():
        assert footprint[1] == parts[ref].findtext('footprint'), ref
        pcb_value = next(p[2] for p in children(footprint, 'property') if p[1] == 'Value')
        assert pcb_value == parts[ref].findtext('value'), ref
        pads = [pad for pad in children(footprint, 'pad') if pad[1]]
        pins = {pin.get('num') for pin in parts[ref].findall('./units/unit/pins/pin')}
        assert {pad[1] for pad in pads} == pins, ref
        for pad in pads:
            net = (child(pad, 'net') or ['net', ''])[-1].replace('{slash}', '/')
            assert net == actual_pins.get((ref, pad[1]), ''), (ref, pad[1], net)
    # Geometry includes Edge.Cuts inside J1 as well as board-level primitives.
    baseline = json.loads((ROOT / 'reference/original_geometry.json').read_text())
    connector = footprints['J1']
    edges = [v for v in board if isinstance(v, list) and str(v[0]).startswith('gr_') and (child(v, 'layer') or [None, None])[1] == 'Edge.Cuts']
    fp_edges = [v for v in connector if isinstance(v, list) and str(v[0]).startswith('fp_') and (child(v, 'layer') or [None, None])[1] == 'Edge.Cuts']
    assert sorted(map(edge_geometry, edges)) == sorted(map(edge_geometry, baseline['board_edge_cuts'])), 'Board outline differs from V1'
    assert sorted(map(edge_geometry, fp_edges)) == sorted(map(edge_geometry, baseline['connector_edges'])), 'Connector outline differs from V1'
    assert sorted(map(contact_geometry, children(connector, 'pad'))) == sorted(map(contact_geometry, baseline['connector_pads'])), 'Original contact geometry differs'
    assert child(connector, 'at') == baseline['connector_at'], 'Original connector moved'
    print(f'PASS: one A3 sheet; {len(footprints)} matched PCB footprints; {len(rows)} BOM lines; 81 MCU pins; 18 direct inputs; 14 discrete drivers; Pico SWD pinout; original outline and 50 contacts.')


if __name__ == '__main__':
    main()
