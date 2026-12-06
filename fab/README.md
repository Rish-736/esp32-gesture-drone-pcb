# Fabrication package

Everything needed to have this board made. Generated from `DRONE_v2.kicad_pcb`
and `DRONE_v2.kicad_sch` with KiCad 9.0.2 — regenerate rather than hand-edit.

> **This has not been ordered yet.** Nobody has held one of these boards. The
> checks below are software checks.

## What to upload

| File | Use |
|---|---|
| **`DRONE_v2-gerbers.zip`** | **Upload this to JLCPCB.** Gerbers + both drill files. |
| `CPL-JLCPCB.csv` | Placement file, in JLCPCB's column layout. Only needed if you pay them to assemble it. |
| `BOM.csv` | Parts list. See the caveat below before using it for assembly. |
| `gerbers/` | The same files loose, if you want to inspect them in a viewer. |
| `CPL.csv` | KiCad's native position file, kept for reference. |

Order settings: **2 layers, 1.6 mm FR4, 1 oz copper, HASL or ENIG, 90.6 × 90.6 mm.**
Leave everything else at JLCPCB's defaults.

## Pre-flight against JLCPCB's 2-layer process

| Check | This board | Their limit | |
|---|---|---|---|
| Min track width | 0.200 mm | 0.127 mm | pass |
| Min clearance | 0.150 mm | 0.127 mm | pass |
| Min via drill | 0.300 mm | 0.300 mm | pass, exactly at limit |
| Min via annular ring | 0.150 mm | 0.130 mm | pass |
| Min PTH drill | 0.300 mm | 0.300 mm | pass, exactly at limit |
| Min PTH annular ring | 0.150 mm | 0.130 mm | pass |
| Min NPTH drill | 2.200 mm | 0.500 mm | pass |
| Board outline | 90.6 × 90.6 mm | ≤ 500 mm | pass |
| Copper layers | 2 | 2 | pass |
| Min silkscreen stroke | 0.120 mm | 0.150 mm | **deviation, accepted — see below** |

Design rules themselves: 0 DRC errors, 0 unconnected nets, 0 schematic parity
errors, ERC 0 violations. The remaining warnings are listed in
[`../BOARD_STATUS.md`](../BOARD_STATUS.md).

### The silkscreen deviation

Every component outline is drawn with a 0.12 mm stroke, because that is the
KiCad standard footprint library's default. JLCPCB specifies 0.15 mm minimum.

This is deliberately left alone. Fixing it would mean editing the graphics of
all 43 footprints so they no longer match their library definitions, which
trades one cosmetic issue for 43 `lib_footprint_mismatch` warnings. JLCPCB
prints 0.12 mm silk routinely — essentially every KiCad board does this. Worst
case the outlines come out slightly faint.

## Before you order — two things to settle

**1. F1 is sized at 3 A, which assumes 716/720-class motors.** If you are using
8520-class motors (~0.9 A each running, far more on stall) a 3 A polyfuse will
nuisance-trip on the first hard throttle, and 3 A is about the largest practical
1812 part. You would need a 2920 footprint for 4 A+, or fit a 0 Ω link and rely
on the battery's own protection. **This is a board change, so decide before
ordering, not after.**

**2. Confirm the MCP1826S pinout** against Microchip's own package drawing
(`DeviceDoc/22057B.pdf`). The current assignment — 1 VI, 2 GND/tab, 3 VO — came
from KiCad's symbol, not from the manufacturer's drawing. It is a JLCPCB
*extended* part, so it costs a setup fee regardless; getting the pinout wrong
costs a whole board spin.

## BOM caveat

`BOM.csv` is a **hand-assembly** parts list. It has values and footprints but no
LCSC part numbers, so JLCPCB's assembly service cannot use it as-is — you would
need to add an `LCSC Part #` column and pick a part for each line.

Deliberately excluded:

- **MH1–MH4** — mounting holes, nothing to buy.
- **J3–J6** — the motor connections are bare solder pads (`SolderWire`
  footprints), so there is no purchasable part. Solder the motor leads directly.

39 components across 22 lines. 4 of them (C16–C19) are on the **bottom** side,
which matters if you are quoting assembly — double-sided placement costs more.

## Assembly notes

- **Use nylon screws and standoffs in MH1–MH4.** Copper runs within 0.28 mm of
  MH1's hole wall under where a screw head sits, covered only by solder mask.
  Metal hardware there wants a shoulder washer.
- U1's antenna keepout is respected by the layout. Do not mount anything
  metallic over the top edge of the board.
- The board is the airframe. Handle the arms carefully before the motors are on
  — 1.6 mm FR4 is stiff but not unbreakable.
