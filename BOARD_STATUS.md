# GESTURE DRONE — board status

Living document. Last updated **2026-12-05**.
Supersedes `ROUTING_STATUS_2026-12-04.md` (kept in git history).

## Which files to open

Open **`DRONE_v2.kicad_pro`**. That is the working project.

| File | Role |
|---|---|
| `DRONE_v2.kicad_pro` / `.kicad_sch` / `.kicad_pcb` | **the live design** |
| `DRONE 1.kicad_sch`, `DRONE_backup.kicad_*` | **protected originals, never edited** |
| `PREVIEW/*.svg` | rendered copper and schematic |
| `docs/*.png` | 3D renders |

This folder is a **git repository**, pushed to
<https://github.com/Rish-736/esp32-gesture-drone-pcb>. `git log` is the history.

The dated `BACKUP_2026-*/` folders were removed once git took over that job.
They are still in history — to get one back:

```
git checkout 1915624 -- BACKUP_2026-12-05
```

(Any commit before the removal works; `git log --diff-filter=D --name-only`
lists what went.)

Two things that are not faults:

- The *"a new version is saved"* dialog is two KiCad installs disagreeing
  about file version. Open from the 9.0 install at
  `%LOCALAPPDATA%\Programs\KiCad\9.0` and it stops.
- `DRONE_backup.kicad_pro` is broken **as a project** — it points at
  `DRONE_backup.kicad_sch`, which never existed. That is why `DRONE_v2.*` exists.

If the PCB editor ever opens with the board looking **empty except the
outline**, the object visibility in `DRONE_v2.kicad_prl` has been turned off.
Fix it in Appearance → **Objects**, or close KiCad and delete the `.kicad_prl`
(it holds view state only). `.kicad_prl` is gitignored for this reason.

## Status

| Check | Result |
|---|---|
| Schematic ERC | **0 violations** |
| PCB DRC errors | **0** |
| Unconnected nets | **0** |
| Schematic ↔ PCB nets | **234/234 pads agree** |
| Component values | **0 mismatches** |
| DRC warnings | 5 (cosmetic, below) |
| Schematic parity | 10 (all pre-existing, below) |

### Board figures

- Outline 90.6 × 90.6 mm, 2 layers, **47 footprints**, 80 nets
- 726 tracks (530 F.Cu / 196 B.Cu), 1675 mm total
- 207 vias, of which 111 are GND plane ties
- Pour: 3383 mm² F.Cu, 4010 mm² B.Cu
- **C16–C19 are on B.Cu** — the only back-side parts. Everything else is top.

### Design rules (JLCPCB 2-layer, with margin)

| Rule | Value | JLCPCB min |
|---|---|---|
| Min track / clearance | 0.15 mm | 0.127 mm |
| Zone clearance | 0.15 mm | 0.127 mm |
| Min via | 0.6 mm pad / 0.3 mm drill | 0.3 mm hole |
| Min annular ring | 0.15 mm | 0.13 mm |

Net classes: `VBAT` 1.5 mm, `MOTOR` 1.0 mm, `GND` / `P3V3` 0.5 mm, `Default` 0.2 mm.

## What changed on 2026-12-05

### Value-only (no routing impact)

| Part | Was | Now | Why |
|---|---|---|---|
| F1 | 500 mA | **3 A** | four coreless motors open a 500 mA fuse on the first throttle step |
| C4–C7 | 100 nF | **10 µF** | VM bulk; see below |

C4–C7 sit on `/VBAT` at each DRV8833's VM pin. They were *correct* as HF
bypass — the real gap was bulk: `C1` (10 µF) was the only bulk capacitance
for all four drivers. 0805 takes 10 µF directly, so this cost no re-routing.

**F1 caveat:** 3 A is about the largest practical 1812 polyfuse. If you are
running 8520-class motors (~0.9 A each running, more on stall) it will
nuisance-trip; you then need a 2920 footprint for 4 A+, or fit a 0 Ω link and
rely on the pack's own protection. Sized as-is for 716/720-class motors.

### New parts

| Ref | Value | Net | Placement |
|---|---|---|---|
| C16 | 0.1 µF | `/REGOUT` ↔ GND | B.Cu, 1.7 mm from U2 pin 10 |
| C17 | 2.2 nF | `/CPOUT` ↔ GND | B.Cu, 4.2 mm from U2 pin 20 |
| C18 | 100 nF | +3.3V ↔ GND | B.Cu, 2.0 mm under U1 pin 2 |
| C19 | 100 nF | +3.3V ↔ GND | B.Cu, 3.6 mm from U2 pin 13 |

**C16 and C17 were the serious defect.** U2's REGOUT (pin 10) and CPOUT
(pin 20) were floating. InvenSense requires both as the internal regulator
and charge-pump reservoirs — without them the MPU-6050 is not guaranteed to
start or read correctly. On a gesture drone the IMU is the whole product.

C18/C19 are local HF decoupling. Before this the entire +3.3V rail had only
`C2` (22 µF) serving the ESP32, the IMU and four motor drivers.

C17 ended up 4.2 mm away rather than adjacent because GND stitching vias at
(133.00, 96.00) and (129.78, 97.42) occupy the space directly above U2. The
charge pump is a low-current node, so this is acceptable — but if you are
reworking that area anyway, moving one stitching via would let C17 come in
to ~2 mm.

### How REGOUT got routed

U2 pin 10 was **sealed**: 0.5 mm pitch with 0.2 mm inter-pad gaps on both
sides, a GND via at (131.44, 103.88) below-left, and a +3.3V track closing
the only exit. A 0.15 mm track — the board minimum — could reach a dead-end
pocket at (132.00, 103.75) and no further, and no 0.6 mm via fitted anywhere
inside it.

The fix was to rip the six +3.3V segments in the box
(130.4, 102.9)–(133.7, 105.1), route `/REGOUT` **first**, then `/CPOUT`, then
re-route +3.3V. Same "route the hard net first" pattern that unlocked the
driver GND pins earlier.

### Also fixed

C8–C15 carried a bare `C_0805_2012Metric` footprint link with no library
nickname, so "update footprints from library" would never have found them.
Set to `Capacitor_SMD:C_0805_2012Metric`. Metadata only — no geometry change.
This dropped schematic-parity issues from 18 to 10.

## Remaining DRC warnings (cosmetic, none block fabrication)

1. **4 × `track_dangling`** on fanout stubs whose ends meet another track's
   *middle* rather than its *end*. Electrically connected — unconnected count
   is 0 — but this check wants end-to-end joins.
   **Fix in the GUI:** Tools → Cleanup Tracks & Vias.
   (Three programmatic attempts either ate live routes or bent host tracks
   into clearance violations, so this was left to the GUI tool.)
2. **1 × `lib_footprint_mismatch`** on U1 (ESP32-WROOM-32).
   **Do not "update from library"** — the board's copy carries the antenna
   keepout (118, 35.4)–(166, 56.3) that the routing now respects.

## Remaining schematic-parity issues (all pre-existing, all benign)

Verified byte-identical in the baseline commit, so none of these were
introduced by recent work. They only became visible because DRC is now run
with `--schematic-parity`.

1. **4 × J3–J6 'Exclude from bill of materials' differ.** The footprint is
   `Connector_Wire:SolderWire-...` — bare solder pads for motor leads, with
   no purchasable part — so the board excluding them from the BOM is
   arguably right and the symbol is what disagrees. **Decide before you
   generate the BOM**, because as it stands the motor connections will not
   appear in it.
2. **6 × U1 pad net names** for the ESP32's internal flash pins
   (SD0–SD3, CLK, CMD). Pure escaping difference: `U1-SHD/SD2` on the board
   vs `U1-SHD{slash}SD2` from the schematic. Unconnected nets, no effect.

## Still NOT done

1. **Mounting holes** — there are none. Zero `MountingHole` footprints on the
   board. A drone frame needs them.
2. **Fabrication outputs** — Gerbers, drill, BOM, CPL for JLCPCB.
3. **Confirm the MCP1826S pinout** against Microchip's own package drawing in
   `DeviceDoc/22057B.pdf`. The current pinout (1 VI, 2 GND/tab, 3 VO) came
   from KiCad's symbol, not the manufacturer drawing. It is a JLCPCB
   *extended* part.
4. **U2 INT (pin 12) is unconnected.** You can poll the IMU over I²C, but
   wiring INT to a spare ESP32 GPIO gives proper sample timing. Worth doing
   for a gesture controller.
5. Motor-connector symmetry, firmware, wristband.

## Known limitation, by design

At 250 mV dropout the MCP1826S holds 3.3 V only while the cell is above
~3.55 V, then the rail droops with the battery. The ESP32 tolerates this; it
is the normal 1S compromise. A boost converter is the only way to hold 3.3 V
across the full 3.0–4.2 V range.
