# MPSI RP2354B schematic draft, revision A2

Open **mpsi.kicad_pro** in KiCad 10. The entire schematic is on **one landscape
A3 sheet**, with a local drawing border. [mpsi.pdf](mpsi.pdf) is the same sheet.
U1 is drawn as a single 81-pin symbol. The 3.3 V and ground rails use standard
KiCad power symbols. Custom symbols and footprints are included locally. No other repository is
needed to open the saved design.

[bom.csv](bom.csv) contains quantities, exact manufacturers/MPNs, footprints,
LCSC numbers, Basic/Extended classifications, observed stock and the reason for
each selection. [bom_jlcpcb.csv](bom_jlcpcb.csv) contains the SMT assembly items.
J4, SW1, SW2 and D1–D3 are manual through-hole assembly. J1 is a PCB feature.

## Electrical design

U1 is **RP2354B / C39843328**, QFN80 with 2 MiB in-package flash. No external
boot flash is needed. U2 is **APS6404L-3SQN-SN / C3028887**, 64 Mbit / 8 MiB,
2.7–3.6 V SOP8 PSRAM. Its data/clock share QMI with the internal flash; GPIO47
supplies QMI CS1. The similarly named APS6404L-SQN is a 1.8 V part and must not
be substituted. The selected PSRAM has a 1 kΩ CS pull-up and shared 100 nF +
4.7 µF bypass parts. Its manufacturer recommends at least 1 µF local bypass;
check effective capacitance and startup/reset timing during layout and bring-up.

GPIO0–15 connect directly to DO0–7, SO0–3 and CO0–3. GPIO30/31 receive nCEO/nSIH.
There are **no HP receivers, level shifters or gate buffers**. All HP inputs use
digital FT pads, avoiding the ADC pads on GPIO40–47. The current RP2350 datasheet
allows 5.5 V on these FT pads with IOVDD at 3.3 V, but only 3.63 V when unpowered.
This direct connection therefore requires the 3.3 V rail to be valid when the HP
bus is active; confirm the common HP supply ramp and shutdown on the prototype.
Use A4 or later silicon. See the [manufacturer sources](reference/sources.md).

GPIO16–29 drive Q1–Q14, **Basic JSCJ 2N7002 / C8545**, through individual 100 Ω
resistors. Each gate has a 10 kΩ pull-down **after** the series resistor. Sources
are grounded; drains connect to DI0–7, SI0–3, CFI and SSI. Gate HIGH asserts the
corresponding active-low HP signal. Preload all gate outputs LOW before enabling
SIO/PIO. These pull-downs provide a reset default; a GPIO held HIGH continues
to sink. Measure VOL and rise/fall times at the actual HP load: the selected
2N7002's threshold voltage does not establish a guaranteed 3.3 V RDS(on).

GPIO32–35 provide SPI0 for the full-size **SHOU HAN SD-CARD 11P / C7529393**.
GPIO40/41 read card detect and write protect. DAT1/2 and CS/MISO use the common
10 kΩ pull-up part. The socket and land pattern match the current paper-tape
emulator CAD, including the two switches and grounded shell.

USB uses **HRO TYPE-C-31-M-12 / C165948**, the same connector and footprint as
the paper-tape emulator, with separate 5.1 kΩ CC resistors, ST USBLC6-2SC6
protection and the RP2350's required 27 Ω data resistors. GPIO39 reads VBUS
through Q15, reusing the Basic 2N7002. R49 is a 100 Ω gate resistor and the
100 kΩ gate pull-down discharges the detector after unplugging. Firmware should enable the internal USB pull-up only when
VBUS is present and enumerate as self-powered.

SW1 is BOOTSEL through 1 kΩ to the internal flash CS. SW2 pulls RUN low. Both
use the **Würth Elektronik 431256083716**, a right-angle through-hole tactile
switch. Pins 2 and 3 are the normally open contact. Pins 1 and 4 ground the
metal bracket and provide two additional solder joints for mechanical support.
BOOTSEL and RESET appear in the schematic's `Function` field. The full BOM
lists one manual-assembly line for both switches. [Würth drawing](https://www.we-online.com/components/products/datasheet/431256083716.pdf) · [DigiKey](https://www.digikey.com/en/products/detail/w%C3%BCrth-elektronik/431256083716/5209066)

The three front-panel indicators are standard 3 mm Kingbright through-hole LEDs.
Bend the straight leads 90° for edge mounting, with at least 3 mm between the
base of the lens and the first bend. The footprint has 2.54 mm lead pitch and
a nominal lens centerline 2 mm above the PCB. Each LED uses the existing Basic
1 kΩ resistor (C11702) and a grounded cathode. The status LEDs light when their
GPIO is driven high. The power LED draws from the HP-powered +3.3 V rail and
lights independently of firmware. [Kingbright lead forming](https://www.kingbrightusa.com/images/catalog/SPEC/WP710A10LGD.pdf#page=4)

| LED | Panel label | Color | Source | Part |
| --- | --- | --- | --- | --- |
| D1 | POWER | Green | +3.3 V | WP710A10LGD |
| D2 | STATUS 1 | Yellow | GPIO43 (U1 pin 54) | WP710A10LYD |
| D3 | STATUS 2 | Red | GPIO44 (U1 pin 55) | WP710A10LID |

J5 uses the same keyed,
side-entry 1 mm JST-SH header as 68008ice, **SM03B-SRSS-TB(LF)(SN) / C160403**.
Its pin order is **1 SWCLK, 2 GND, 3 SWDIO**. Use the Raspberry Pi Debug Probe's
JST-SH cable and power the target through the HP bus. The mounting tabs connect
to ground. The core supply uses the marked Abracon 3.3 µH reference inductor,
33 Ω / 4.7 µF analogue filter, 4.7 µF input/output capacitors and individual
100 nF supply bypass positions. L1's marked pad 1 connects to +1V1, matching
the reference. Copy the reference core-regulator placement and orientation.

## Pendant connection

The source is stm32pendant at `fd9af2a814a7842c89b95f8a403d7bded5a9bce0`.
It uses true RS-232, with pendant contacts **1 = +5 V, 2 = RX, 3 = GND, 4 = TX**.
U4 reuses its **Basic MaxLinear SP3232EEY-L/TR / C13482** and four 100 nF pump
capacitors. The unused transmitter input and receiver input are grounded;
their outputs are NC. GPIO36/37 use UART1 TX/RX.

For the owner's straight cord with mirrored jack contact order, the MPSI end is:

| MPSI J4 contact | MPSI signal | Pendant contact | Pendant signal |
| --- | --- | --- | --- |
| 1 | RS-232 RX input | 4 | RS-232 TX output |
| 2 | GND | 3 | GND |
| 3 | RS-232 TX output | 2 | RS-232 RX input |
| 4 | +5 V output | 1 | +5 V input |

The crossover is already in this table and wiring. Do not add a second TX/RX
swap. The local Molex footprint follows the manufacturer's numbered
component-side land pattern. The pendant currently uses a different jack,
Adam Tech MTJ-445X1, whose README calls its tail numbering provisional.
Continuity-check the actual cord and both jack samples against this numbered
table before applying pendant power; the word “straight” alone is not a
physical contact-number measurement.

J4 is **Molex 95501-2441 / C293727**, TME **MX-95501-2441**. JLC listed only
three on 2026-12-07, so it is designated manual assembly. U6 limits its raw HP
5 V feed using **TPS2553DBVR / C55266**. The existing 100 kΩ resistor is reused
for about 0.27 A nominal limit, covering the pendant's documented 100 mA design
allocation. GPIO38 enables power, default OFF; GPIO42 reads the fault output.
Confirm guaranteed limit corners, actual pendant current and cable voltage drop.

## Power and part reuse

HP +5 V enters on contacts a21/b21. U3 is the **TLV75533PDRVR / C2861750**,
the same fixed 3.3 V, 500 mA WSON regulator used in the paper-tape reader.
EN is tied to VIN and the exposed pad is grounded. USB VBUS serves USB
protection and presence detection. The pendant takes power from HP +5 V via U6.

U3 has a 22 µF ceramic capacitor at each side. The SD socket has its own
100 nF and two 22 µF ceramics. Place them near the socket power and ground
pins, with short return paths. The two bulk positions reuse the existing
Basic 22 µF part. Check effective capacitance with DC bias and the 3.3 V
rail during card insertion, initialization and writes.

Allow up to 500 mA for initial peak-load planning: MCU/core 150 mA, PSRAM
40 mA, SD 300 mA and about 10 mA for RS-232 and bias. The regulator dissipates
about 0.85 W if 500 mA is sustained at 5 V input. TI gives about 100 °C/W for
the WSON package on its JEDEC test board, which implies an 85 °C rise on
that board at 0.85 W. Spread heat from the exposed pad into ground copper
with thermal vias. Measure average load and regulator temperature with the
selected SD card in the enclosure. Confirm HP supply current and voltage with
the pendant enabled as well. See the [TI datasheet](https://www.ti.com/lit/ds/symlink/tlv755p.pdf).

All 100 nF capacitors share C1525, all 4.7 µF positions share C23733, and all
22 µF positions share C45783. The 1 kΩ, 10 kΩ and 100 kΩ types serve multiple
blocks. Each Extended line has a selection reason in the BOM. Both USB
series resistors use the same 27 Ω SKU. The 33 Ω part serves the separate
analogue filter for the MCU's 1.1 V core regulator.

The BOM has **119 positions / 29 grouped lines**. There are 100 Basic SMT
positions, 12 Extended SMT positions using 11 SKUs, six manual THT positions
and one PCB edge-contact feature. The SMT parts have LCSC numbers. Order the
Würth switches and Kingbright LEDs by manufacturer part number.
[Procurement records](review/procurement.json) contain the observed stock,
source links, and dates for the selected parts.

## PCB and enclosure

[mpsi.kicad_pcb](mpsi.kicad_pcb) contains the **tentative placement** of all 119
footprints, with pad nets imported from the schematic. The first board's complete
Edge.Cuts and all 50 contacts retain their positions, dimensions, orientation
and copper sides. The main body is about 138.357 × 97.200 mm, with extensions
at the HP connector.
The [geometry baseline](reference/original_geometry.json) records the source
at commit `54910b5`, path `MPSIBOARD/MPSIBOARD.kicad_pcb`.
The [pre-order TODO list](../../README.md#todo-before-ordering) tracks physical
verification of J1 against the HP 9830.

The 14 HP driver MOSFETs and their gate resistors sit along J1, with each
drain facing its assigned contact. On the opposite edge, the ports are 4P4C,
SWD, USB-C and SD from top to bottom in the KiCad front view. U1 is rotated
90° clockwise, with USB on the connector-facing side and the SD signals on
the adjacent side toward the SD socket. The crystal, core regulator parts and
decoupling sit around U1. The PSRAM sits beside the QMI pins. BOOTSEL and RESET
flank SWD with their plungers nominally flush with the connector edge. D1–D3
sit below the SD socket at 5.09 mm pitch, with the nominal lens tips just
inside the board edge. The USB-C, SWD, 4P4C and switch positions match the
placement before the 5 mm indicators were added. The SD socket is 4.5 mm
closer to its original position. The local
switch footprint uses four 1.0 mm plated holes on the Würth pattern, with 7.0 mm
between the bracket pins, 4.5 mm between the contact pins and 2.5 mm between
rows.

Routing and enclosure fit remain open. The connector positions use the paper-tape
board's USB-C and SD edge offsets and provisional offsets for SWD and 4P4C.
Confirm the openings, card access, mounting and clearances against the enclosure
example when available.

## Check and export

From the repository root:

```sh
make -C hardware/kicad check KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
make -C hardware/kicad export KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
```

KiCad 10.0.5 reports zero ERC violations with the project's 25 mil connection
grid. See [validation.md](review/validation.md). The native netlist checker verifies
all connections, complete MCU pin numbering, fourteen physical gate networks,
USB power separation, PSRAM mapping, saved schematic BOM fields, PCB footprint
and pad-net assignments, and the original outline and contact geometry. The
JLCPCB SMT export leaves the manual-assembly switches and LEDs out of the assembly
BOM and placement file. The production files are for export testing while the
board still has 312 unrouted connections. See
[validation.md](review/validation.md) for the remaining DRC warnings.

`tools/generate.py --overwrite` rebuilds the schematic/BOM from `parts.json`
using installed KiCad libraries. Preserve manual schematic edits before using
it. The generator updates J1's schematic identity but preserves PCB geometry.
To refresh procurement, retrieve each selected JLC page and parse it with
`tools/catalog.py`; review identities and categories before updating parts.json.
Opening or checking the project does not access the network.

The earlier working tree, including uncommitted redesign material, was saved
outside the repository at
`/tmp/mpsi-reset-20261207/worktree-before-reset.tar.gz` before removal. This is
a local recovery convenience; committed history remains the durable reference.
