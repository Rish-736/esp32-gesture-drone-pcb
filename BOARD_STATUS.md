# GESTURE DRONE — board status

Living document. Last updated **2026-12-06**.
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
| Schematic parity | 6 (all pre-existing, below) |

### Board figures

- Outline 90.6 × 90.6 mm, 2 layers, **47 components + 4 mounting holes**, 80 nets
- 733 tracks (537 F.Cu / 196 B.Cu), 1676 mm total
- 207 vias, of which 111 are GND plane ties
- Pour: 3359 mm² F.Cu, 3987 mm² B.Cu (the holes take a bite out of both)
- **C16–C19 are on B.Cu** — the only back-side parts. Everything else is top.

### Design rules (JLCPCB 2-layer, with margin)

| Rule | Value | JLCPCB min |
|---|---|---|
| Min track / clearance | 0.15 mm | 0.127 mm |
| Zone clearance | 0.15 mm | 0.127 mm |
| Min via | 0.6 mm pad / 0.3 mm drill | 0.3 mm hole |
| Min annular ring | 0.15 mm | 0.13 mm |

Net classes: `VBAT` 1.5 mm, `MOTOR` 1.0 mm, `GND` / `P3V3` 0.5 mm, `Default` 0.2 mm.

## What changed on 2026-12-06

### Mounting holes (MH1-MH4)

Four **M2 holes, 2.2 mm non-plated**, `MountingHole:MountingHole_2.2mm_M2`,
in a 56.5 × 28.5 mm rectangle centred exactly on the board centre
(142.02, 80.38):

| Ref | Position | Hole wall to copper | Hole wall to board edge | Nearest component |
|---|---|---|---|---|
| MH1 | (113.77, 66.13) | 0.276 mm | 2.014 mm | J1, 2.77 mm |
| MH2 | (170.27, 66.13) | 0.380 mm | 2.014 mm | D2, 3.18 mm |
| MH3 | (113.77, 94.63) | 0.370 mm | 2.014 mm | J2, 6.46 mm |
| MH4 | (170.27, 94.63) | 0.468 mm | 2.014 mm | C7, 6.39 mm |

The hole-clearance rule is **0.25 mm**, so every hole passes with margin, and
each one keeps ~2 mm of FR4 between its wall and the board edge.

**Why that rectangle and not a square on the arm diagonals.** The obvious
X-frame pattern -- one hole per arm, on the 45° centreline -- is impossible.
U1's courtyard is a T: the module body plus the antenna keepout
(118, 35.4)-(166, 56.3), and together they cover the whole top half of the
central body. Every arm diagonal is also carrying the thick motor and VBAT
tracks. A sweep of all 4-fold-symmetric positions at 0.05 mm resolution found
exactly one family that clears every component courtyard *and* leaves a
sensible FR4 wall at the board edge: the left and right lobes, at
a = 28.25 mm, b = 14.25 mm from centre. Everything else either sat in the
antenna keepout, hung off the edge, or cleared a courtyard by under 0.05 mm.

**What had to move.** Two tracks ran through the chosen spots. Both were long
straight verticals with open space toward the nearest board edge, so each was
replaced by a 45° jog with **both endpoints unchanged** -- no connectivity
was touched, and the unconnected count stayed at 0.

| Net | Width | Was | Now |
|---|---|---|---|
| `+3.3V` | 0.50 mm | straight at x = 171.473 | bows to x = 172.000 for y 63.0-69.5, past MH2 |
| `/MOT3_A` | 0.20 mm | straight at x = 112.669 | bows to x = 112.200 for y 93.1-99.0, past MH3 |

MH1-MH4 were also added to **DRONE_v2.kicad_sch** as `Mechanical:MountingHole`
symbols. Without them the board carries four footprints the schematic has
never heard of, and DRC reports four *Extra footprint* parity issues. With
them, parity is back to the pre-existing 10.

**Hardware note.** Copper comes within 0.28 mm of MH1's wall under where a
screw head would sit, covered only by solder mask. Use **nylon** screws and
standoffs, or add a shoulder washer if you use metal.

### Flight simulator

`sim/` holds a 6-DOF simulator parameterised by this board: FR4 outline
integrated as a polygon for its second moments, copper from the filled zone
areas, components as point masses at their placed positions, motors at the arm
tips. `sim/README.md` has the experiments.

Two results that bear on the hardware:

- **The arms are not equal.** U1 at 3.1 g sits 14 mm off centre, which puts the
  CoG 1.25 mm off the board centre (2.08 mm on the bare board) and leaves the
  four arms at 53.85 / 54.52 / 55.50 / 56.16 mm — a 4.2% spread. Firmware that
  assumes a square frame produces 20 rad/s² of unwanted pitch acceleration and
  drifts 898 mm in four seconds. **The mixer must use the real geometry**, and
  those four numbers are what it needs.
- **Gyro calibration dominates everything.** An uncalibrated 1.5 deg/s bias
  walks the attitude estimate 9 deg off in eight seconds. Calibrated to
  0.2 deg/s it is 1.6 deg. Nothing in the controller matters as much. This is
  also the argument for wiring U2's INT pin — see item 3 below.

### Fabrication package

`fab/` now holds everything needed to order the board: Gerbers and both drill
files zipped for upload, a JLCPCB-format placement file, a BOM, and
`fab/README.md` with the order settings and the pre-flight results.

Every JLCPCB 2-layer process limit passes. Two sit exactly on the line — via
drill and PTH drill are both 0.300 mm against a 0.300 mm minimum — and one is
a deliberate deviation: component silkscreen is drawn at 0.12 mm where JLCPCB
specifies 0.15 mm. That 0.12 mm is the KiCad standard library's own default, so
"fixing" it would mean editing the graphics of all 43 footprints and trading one
cosmetic note for 43 `lib_footprint_mismatch` warnings. Left as-is, documented.

**The package is complete but the board is not ready to order.** F1 at 3 A
assumes 716/720-class motors; with 8520s it will nuisance-trip and needs a 2920
footprint. That is a board change, so it has to be settled first.

### J3–J6 excluded from the BOM

The long-standing parity mismatch on the four motor pads is resolved. The board
had them excluded from the BOM, the symbols did not. The footprints are
`Connector_Wire:SolderWire-...` — bare pads with no purchasable part — so the
board was right and the symbols were changed to match. Schematic parity drops
from 10 issues to 6, and the generated BOM no longer implies there is a motor
connector to buy.

### Removed

`DRONE_PROJECT_HANDOVER.md` was deleted. It was the October note and three of
its claims had gone stale -- it still described U3 as an AMS1117-3.3, said
FreeRouting 2.2.4 needs Java 21 (it needs Java 25), and pointed at a
`DRONE.kicad_pro` that does not exist. This file and `README.md` cover what it
was for. It is still in git history (`git show b38cc34:DRONE_PROJECT_HANDOVER.md`).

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

1. **6 × U1 pad net names** for the ESP32's internal flash pins
   (SD0–SD3, CLK, CMD). Pure escaping difference: `U1-SHD/SD2` on the board
   vs `U1-SHD{slash}SD2` from the schematic. Unconnected nets, no effect.

The J3–J6 BOM mismatch that used to sit here was **resolved on 2026-12-06**
— see below.

## Still NOT done

1. **Test points and fiducials** — still none. Test points on VBAT, 3V3, SDA,
   SCL and the four motor pairs would make the board bring-up-able; fiducials
   matter if you have it assembled rather than hand-soldering.
2. **Confirm the MCP1826S pinout** against Microchip's own package drawing in
   `DeviceDoc/22057B.pdf`. The current pinout (1 VI, 2 GND/tab, 3 VO) came
   from KiCad's symbol, not the manufacturer drawing. It is a JLCPCB
   *extended* part.
3. **U2 INT (pin 12) is unconnected.** You can poll the IMU over I²C, but
   wiring INT to a spare ESP32 GPIO gives proper sample timing. Worth doing
   for a gesture controller.
4. **Order the board.** The fabrication package is ready in `fab/`, but F1's
   rating depends on the motor choice — settle that first (see below).
5. Motor-connector symmetry, firmware, wristband.

## Known limitation, by design

At 250 mV dropout the MCP1826S holds 3.3 V only while the cell is above
~3.55 V, then the rail droops with the battery. The ESP32 tolerates this; it
is the normal 1S compromise. A boost converter is the only way to hold 3.3 V
across the full 3.0–4.2 V range.
