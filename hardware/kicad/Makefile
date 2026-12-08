KICAD_CLI ?= kicad-cli
PYTHON ?= python3

.PHONY: check export

check:
	"$(KICAD_CLI)" sch erc --format json --exit-code-violations -o review/erc.json mpsi.kicad_sch
	"$(KICAD_CLI)" sch export netlist --format kicadxml -o review/netlist.xml mpsi.kicad_sch
	$(PYTHON) tools/check.py

export:
	"$(KICAD_CLI)" sch export pdf --drawing-sheet mpsi.kicad_wks -o mpsi.pdf mpsi.kicad_sch
