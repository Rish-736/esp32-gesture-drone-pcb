# DRONE_v2 — routing complete + 1S regulator fitted (2026-12-04)

## Which files to open

Open **`DRONE_v2.kicad_pro`**. That is the working project; everything below lives in it.

- `DRONE_v2.kicad_pro` / `DRONE_v2.kicad_sch` / `DRONE_v2.kicad_pcb` — **the live design**
- `DRONE 1.kicad_sch`, `DRONE_backup.kicad_*` — **originals, untouched** (verified byte-identical to `BACKUP_2026-10-16/`)
- `BACKUP_2026-12-04/DRONE_v2_LDO_0err.*` — **current** snapshot (routed + MCP1826S fitted)
- `BACKUP_2026-12-04/DRONE_v2_routed_0err.*` — snapshot just before the regulator swap
- `BACKUP_2026-12-04/DRONE_v2_preLDO.kicad_sch` — schematic before the regulator swap
- `PREVIEW/DRONE_v2_top.svg`, `PREVIEW/DRONE_v2_bottom.svg` — rendered copper

About the "a new version is saved" dialog: that is two KiCad installs on this machine disagreeing about file
version, not file corruption. Open the project from the KiCad 9.0 install at
`%LOCALAPPDATA%\Programs\KiCad\9.0` and it goes away. `DRONE_backup.kicad_pro` is *broken as a project* —
it points at `DRONE_backup.kicad_sch`, which never existed (the schematic was always `DRONE 1.kicad_sch`).
That is why `DRONE_v2.*` was created.

## Status

| Check | Result |
|---|---|
| Schematic ERC | **0 violations** |
| PCB DRC errors | **0** |
| Unconnected nets | **0** |
| DRC warnings | 5 (cosmetic, listed below) |
| Ground plane | **one electrical node** (was 20+ separate puddles) |
| Schematic ↔ PCB | **226/226 pads agree; 0 value mismatches** |

### Board figures

- Outline 90.6 × 90.6 mm, 2 layers, 43 footprints, 79 nets
- 677 tracks (496 F.Cu / 181 B.Cu), 1634 mm total length
- 202 vias, of which **113 are GND stitching/plane-tie vias**
- Copper pour: 3371 mm² on F.Cu, 4024 mm² on B.Cu
- Track widths in use: 0.2 signal, 0.3–0.5 fanout/GND/3V3, 1.0–1.5 motor & VBAT

### Design rules (JLCPCB 2-layer, with margin)

| Rule | Value | JLCPCB min |
|---|---|---|
| Min track / clearance | 0.15 mm | 0.127 mm |
| Zone (pour) clearance | 0.15 mm | 0.127 mm |
| Min via | 0.6 mm pad / 0.3 mm drill | 0.3 mm hole |
| Min annular ring | 0.15 mm | 0.13 mm |

Net classes: `VBAT` 1.5 mm, `MOTOR` 1.0 mm, `GND` / `P3V3` 0.5 mm, `Default` 0.2 mm.

## Remaining DRC warnings (all cosmetic, none block fabrication)

1. **3 × `track_dangling`** on 2.4 mm fanout stubs (+3.3V at U2-13, /MOT1_B at U4-15,
   Net-(U6-VCP) at U6-11) and 1 × on a 0.1 mm /M2_OUT1 fragment.
   These stub ends meet another track's *middle* rather than its *end*. They are electrically
   connected — KiCad's unconnected count is 0 — but this particular check wants end-to-end joins.
   **Fix in the GUI:** Tools → Cleanup Tracks & Vias. KiCad does this correctly in one click.
   (I attempted it programmatically three times; each attempt either ate live routes or bent host
   tracks into clearance violations, so I reverted and left it to the GUI tool.)
2. **1 × `lib_footprint_mismatch`** on U1 (ESP32-WROOM-32). The board's copy differs from
   `RF_Module`'s. **Do not "update from library"** — the board copy carries the antenna keepout
   rectangle (118,35.4)–(166,56.3) that the routing now respects. Leave this warning.

## How the routing was done

1. **FreeRouting 2.2.4** (needs **Java 25**, not Java 21 — the old handover note is wrong; also needs
   `-Xss128m`) routed 83 of 89 connections from a wiped board.
2. A **grid maze router** built on KiCad's own geometry engine closed the remaining 6, plus every
   connection that later rip-ups opened. Approach: route thin (0.2–0.3 mm) so escapes fit between
   0.65 mm-pitch pads, then a per-segment widening pass fattens each track as far as DRC allows.
3. **Staggered pin fanout** was the key to the DRV8833s. Each driver parallels both H-bridges, so
   pads 2↔7, 4↔5, 9↔16 and 10↔15 must be bridged *around* the package on top of escaping it.
   Giving every pin a radial stub — odd pins 2.4 mm, even pins 1.3 mm, so escape vias never collide —
   removed the ordering deadlocks that had the autorouter stuck.
4. **GND routed first** at each driver. Pins 3/6/13 kept ending up on 0.5 mm² copper slivers walled
   off by wide motor traces. Each now has its own via down to the 4024 mm² B.Cu plane.
5. Pour clearance tightened 0.25 → 0.15 mm so the plane reaches into tight pockets.

## Regulator swap — DONE

U3 is now **MCP1826S-3302E/DB** (SOT-223-3, 1 A, 250 mV dropout) in place of the AMS1117-3.3,
which could not regulate on a 1S pack.

Why this was the cheap path: KiCad's two symbols place VI / GND / VO at *identical* coordinates
(-7.62,0 / 0,-7.62 / 7.62,0) and differ only in pin **numbering** — AMS1117 is VI=3, GND=1, VO=2;
MCP1826S is VI=1, GND=2, VO=3. So the schematic wiring needed no change whatsoever, and the
footprint (`SOT-223-3_TabPin2`) stayed put. On the PCB it reduced to a pad re-net plus a local
re-route.

Pad assignment now (verified against the exported netlist):

| Pad | Net | Note |
|---|---|---|
| 1 | /VBAT | VI |
| 2 | GND | GND — this is the large 2.0 × 3.8 mm tab, so it now sits on the ground plane (better thermally than before, when the tab was the output) |
| 3 | +3.3V | VO |

Caveat worth knowing: at 250 mV dropout the 3.3 V rail holds only while the cell is above ~3.55 V
and then droops with the battery. The ESP32 tolerates that; it is the normal 1S compromise. A boost
converter is the only way to hold 3.3 V across the full 3.0–4.2 V range.

**Before ordering:** confirm the pin order against Microchip's own package drawing in
`DeviceDoc/22057B.pdf`. The pinout above comes from KiCad's `Regulator_Linear:MCP1826S` symbol
(whose `ki_fp_filters` is `SOT?223*TabPin2*`, matching the fitted footprint) — a good source, but
not the manufacturer drawing itself. Also note it is a JLCPCB *extended* part.

## Still deliberately NOT done

You chose to stop here rather than take another re-route round. These four remain open:

1. **F1 is a 500 mA fuse.** Four coreless motors plus the ESP32 will blow it instantly. Needs ~6 A
   or removal. Same 1812 footprint, so this is a **value change only — no routing impact**. Cheapest
   remaining fix by far.
2. **C4–C7 are 100 nF.** The DRV8833 datasheet wants ≥ 10 µF bulk on VM; 100 nF is far too small for
   motor current transients. Likely a package-size change, so some local re-route.
3. **Missing decoupling.** U1 (ESP32) has none at pin 2 — wants 10 µF + 100 nF. U2 (MPU-6050) wants
   100 nF on VDD, 0.1 µF on REGOUT, 2.2 nF on CPOUT. ~5 new parts to place and route.
4. Mounting holes, motor-connector symmetry, Gerber export, firmware, wristband.

Items 1–3 each need a schematic edit and then local rip-up and re-route. The board is congested, so
budget a re-routing round for each.
