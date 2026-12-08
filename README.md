# HP 9830 MPSI

Fresh RP2354B hardware design, started 2026-12-07. The active project is entirely
in [hardware/kicad](hardware/kicad/README.md). Earlier hardware, firmware,
software and enclosure drafts have been removed from the working tree; their
committed versions remain in Git history.

- [Open the KiCad project](hardware/kicad/mpsi.kicad_pro)
- [Single A3 schematic](hardware/kicad/mpsi.kicad_sch) · [PDF](hardware/kicad/mpsi.pdf)
- [BOM with LCSC numbers and selection notes](hardware/kicad/bom.csv)
- [JLCPCB SMT BOM](hardware/kicad/bom_jlcpcb.csv)
- [Tentative PCB placement](hardware/kicad/mpsi.kicad_pcb)

The design uses an RP2354B with its internal flash, 8 MiB **3.3 V** PSRAM,
the paper-tape emulator's USB-C connector and full-size SD socket, a Molex
95501-2441 pendant jack, SWD, BOOTSEL and RESET. Eighteen HP inputs connect
directly to digital GPIOs. Fourteen 2N7002 open-drain drivers each have a 100 Ω
gate resistor and a 10 kΩ gate pull-down. A TLV75533PDRVR linear regulator supplies 3.3 V from the HP bus. The SD socket
has local bulk and bypass capacitors. USB VBUS serves presence detection and
USB protection.

The schematic passes ERC and matches the [PCB placement](hardware/kicad/mpsi.kicad_pcb).
The layout preserves the first board's outline and HP edge connector. Routing is pending.
See the [validation report](hardware/kicad/review/validation.md) for the current checks.
The enclosure will follow the example and measurements when supplied.

## TODO before ordering

- [ ] Verify the HP 9830 I/O edge connector (J1) against the actual machine
  and the first MPSI board. Fit-check the board in its upside-down installed
  orientation, and confirm the mating faces, contact numbering direction,
  pitch and insertion depth. Compare all 50 contacts against the schematic and
  PCB, especially +5 V on `a21`/`b21` and GND on `b1`/`a22`/`b22`. Record the
  verified mapping before placing the PCB order. [V1 contact map](hardware/kicad/reference/hp_contacts.json)
