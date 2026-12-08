# Validation — 2026-12-08

KiCad 10.0.5 loaded and exported the native schematic successfully.

- One landscape A3 schematic, no child sheets; PDF exported and visually inspected.
- J5 matches the three-pin Pico Debug Probe cable and its documented pin order.
- Compared the rearranged sheet with the previous native netlist. Direct wiring accounts for the renamed nets. R49 is in series with the Q15 gate, and the GPIO39 USB presence connection was restored. The redundant wire stub on the pendant feed was removed without changing connectivity.
- The latest edits preserve all pin connections and component fields. U6's ILIM net now takes its name from the pin because the local label was removed.
- ERC reports zero violations with the project's 25 mil connection grid.
- Native XML netlist: 119 component positions and all 81 physical MCU pins in one symbol.
- 18 direct HP inputs; fourteen discrete stages each checked for 100 ohm series resistance, 10k gate-to-ground pull-down, grounded source and correct drain contact.
- USB VBUS remains separate from HP +5 V and +3.3 V. VBUS sense is through a MOSFET.
- The Default net class defines 6 mil for new wires. The PDF shows continuous wires and visible junction dots. Standard +3.3 V and GND symbols checked.
- LDO input, enable, output and exposed pad connections and the SD bypass network checked.
- PSRAM pin mapping and marked core-inductor connection checked.
- Grouped BOM has 29 lines. The 112 SMT positions have LCSC numbers. The full BOM lists manual switches and LEDs by manufacturer part number. Saved schematic BOM fields agree with the exports.
- Original board contour and all 50 edge contacts match the retained geometry baseline. The J1 schematic connections agree with the V1 PCB pad map. Physical orientation, mating and pinout on the HP 9830 are on the [pre-order TODO list](../../../README.md#todo-before-ordering).
- USB-C and full-size SD pad geometry matches the current paper-tape reference CAD.
- All 119 schematic positions resolve to 18 distinct footprints, and numbered pads match their symbols. All 119 are placed with schematic nets assigned.
- SW1 and SW2 use identical `431256083716` values and the four plated holes in the Würth drawing. Their bracket pins 1 and 4 are grounded. The JLCPCB plugin consistency check passes with both switches excluded from SMT assembly.
- D1 uses +3.3 V. D2 and D3 use GPIO43 and GPIO44. Each indicator has its own 1 kΩ resistor and grounded cathode. The 3 mm right-angle footprint has 2.54 mm lead spacing, and the exported drill file includes six 0.9 mm plated LED holes.
- PCB DRC reports zero new placement violations and 312 unrouted connections. J4's outline silk crosses the board edge and J1/J4 have PCB BOM exclusions that differ from their schematic settings.
- All local README/source links resolve; git diff --check passes.

Run the Makefile check target to repeat ERC, the native netlist check and the independent PCB pad-net and geometry comparison. Physical validation of the HP connector, HP timing, regulator transients, power sequencing, pendant cable continuity and enclosure fit is pending. Routing is pending.
