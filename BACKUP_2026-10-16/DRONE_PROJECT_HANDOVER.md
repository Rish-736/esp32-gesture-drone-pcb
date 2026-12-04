# ESP32 Gesture-Controlled Drone — Project Handover

> Carry this file into your project folder (next to `DRONE.kicad_pro` /
> `.kicad_sch` / `.kicad_pcb`) before continuing in Claude Code, so Claude
> Code has full context of what's been decided and what's left.

---

## 1. Project Goal

Build a fully custom, gesture-controlled quadcopter drone — inspired by a
LinkedIn post (college IoT project, course UEC640) showing a drone flown by
tilting a wristband. Two ESP32 nodes:

- **Drone**: ESP32 + MPU-6050 (stabilization) + 4 custom motor drivers, all
  on one integrated PCB that doubles as the frame.
- **Wristband** (not yet built/designed): ESP32 + MPU-6050 (gesture tilt) +
  LDR (finger-over-sensor = throttle), sends UDP commands over Wi-Fi to the
  drone. Currently only conceptual — original reference project's wristband
  was a hand-soldered perfboard; ours has not been started.

**End goal:** a working, flyable quadcopter, fully custom-designed (not a
copy of the reference project — several deliberate engineering changes, see
§5), documented well enough to turn into a public GitHub repo afterward.

Skill level: intermediate (has built simple PCBs before). Goal is learning +
a working result, not speed.

---

## 2. Final Hardware Architecture

### Core components (drone board)
- **U1** ESP32-WROOM-32 — main MCU
- **U2** MPU-6050 — IMU, I2C address 0x68 (AD0→GND)
- **U3** AMS1117-3.3 — 3.3V regulator from VBAT
- **U4–U7** DRV8833PW ×4 — one per motor, **dual H-bridge wired in
  parallel** (both A and B bridges drive the same motor) → ~4A capacity per
  motor instead of 2A, runs cooler, more headroom. This is a deliberate
  upgrade over a standard single-bridge-per-motor design.
- **J1** 2-pin JST — battery input (2S/3S LiPo)
- **F1** 500mA polyfuse — in series with battery input
- **J2** 4-pin header — UART programming (TXD0/RXD0/+3.3V/GND, needs
  external USB-UART adapter — no onboard USB-UART chip)
- **J3–J6** motor connectors at each arm tip — **SolderWire-0.1sqmm_1x02_
  P3.6mm_D0.4mm_OD1mm** footprint (through-hole solder pads, changed from
  pin headers partway through for better vibration resistance)
- **SW1/SW2** tactile buttons — EN and BOOT, each with 10kΩ pullup to
  +3.3V; EN also has a 100nF debounce cap to GND
- **D1/D2/D3** status LEDs — Red=low battery, Green=Wi-Fi connected,
  Blue=armed, each with 330Ω resistor
- **R5/R6** battery voltage divider (100k/33k) → ESP32 ADC (IO34), scales
  8.4V down to ~2.08V

### Motors
- **Coreless brushed DC motors**, 8.5–10mm size, ~1A draw each
  (NOT brushless — deliberately chosen so the DRV8833 can drive them
  directly with no separate ESC stage)
- 55–65mm propellers
- Target frame size: small, ~110–130mm class (see §4 for exact PCB geometry)

### I2C
- SDA → IO21, SCL → IO22, both with 4.7kΩ pullups to +3.3V (R1, R2)

---

## 3. Full GPIO Pin Map (ESP32-WROOM-32)

| GPIO | Function |
|------|----------|
| IO21 | SDA — MPU-6050 |
| IO22 | SCL — MPU-6050 |
| IO25 | Motor 1 (FL) — AIN1/BIN1 |
| IO32 | Motor 1 (FL) — AIN2/BIN2 |
| IO26 | Motor 2 (FR) — AIN1/BIN1 |
| IO33 | Motor 2 (FR) — AIN2/BIN2 |
| IO27 | Motor 3 (RL) — AIN1/BIN1 |
| IO12 | Motor 3 (RL) — AIN2/BIN2 |
| IO14 | Motor 4 (RR) — AIN1/BIN1 |
| IO13 | Motor 4 (RR) — AIN2/BIN2 |
| IO34 | Battery voltage ADC (input only) — VBAT_MON |
| IO16 | LED Red — low battery |
| IO17 | LED Green — Wi-Fi connected |
| IO18 | LED Blue — armed/disarmed |
| IO0  | BOOT button |
| IO1  | TXD0 (UART programming) |
| IO3  | RXD0 (UART programming) |

Net names used in the schematic: `MOT1_A/B` … `MOT4_A/B` (driver inputs),
`M1_OUT1/2` … `M4_OUT1/2` (driver→motor outputs), `SDA`, `SCL`, `VBAT`
(actually named `Net-(J1-Pin_1)` in the PCB because it has no power symbol,
assigned to the POWER net class), `+3.3V`, `GND`, `VBAT_MON`, `EN`, `IO0`,
`TXD0`, `RXD0`, `LED_RED`, `LED_GRN`, `LED_BLU`.

---

## 4. PCB Geometry (X-frame, custom board-shape-as-frame)

- Tool: **KiCad 9.0.2**, Windows
- Board center (final working value): approx **(142.23, 80.38)** mm — this
  drifted slightly across sessions as components got nudged; verify against
  the actual Edge.Cuts in the live file before trusting it blindly.
- **Center body**: 50×50mm square
- **4 arms** at 45° diagonals (NE/SE/SW/NW), each:
  - reach from center: 55mm
  - width: 18mm (aw = 9mm half-width in the generator script)
- **Overall span**: ~127.8mm horizontal/vertical, **110mm** motor-to-motor
  on the diagonal
- Motor mount/connector position: 44mm from center along each arm diagonal
- DRV8833 placed ~30mm from center along each arm, rotated to match arm
  angle (45°/315°/135°/225°)
- Keep-out zone: ESP32-WROOM-32's built-in antenna keep-out — nothing may
  be placed in that hatched rectangle at the top of the module (bounds are
  part of the ESP32 footprint itself, auto-enforced by KiCad)

### Scripts generated during this project (saved to user's Desktop, not
### necessarily still present — recreate from this file's history if lost)
- `place_components.py` / `place_components_v2.py` — bulk-positioned all
  35 footprints by reference designator via the KiCad Python API
  (`pcbnew`)
- `fix_outline.py` / `fix_outline_v2.py` — draws the 16-segment closed
  X-frame polygon on Edge.Cuts programmatically (avoids manual line-by-line
  drawing errors / self-intersecting outline DRC errors)
- `setup_and_export.py` — combined outline redraw + GND copper pour
  (F.Cu + B.Cu, thermal-relief pad connection, 0.25mm clearance/min width)
  in one script
- `clear_tracks.py` — wipes all tracks/vias in one shot (used before a
  re-route attempt)

**Important:** these scripts live only in this chat's history (as
downloaded files on the user's Windows machine) — they are not guaranteed
to still exist on disk. If Claude Code needs to regenerate the outline or
placement, the exact math is preserved in this file (§4) and can be
re-derived.

---

## 5. Deliberate Differences from the Reference Project

Found and cross-checked against **Circuit-Digest/ESP-Drone**
(github.com/Circuit-Digest/ESP-Drone — now evolved into "LiteWing"),
a working open-source ESP32 drone with near-identical GPIO motor
assignments (their M1–M4 on GPIO32/26/25/27 vs our similar scheme).

**What we added/changed vs. their design (intentional, to make this our
own rather than a clone):**
1. **Dual H-bridge parallel per motor** (DRV8833) — they use a single
   SI2302 MOSFET per motor; we run both bridges of the DRV8833 in parallel
   for more current headroom / lower heat.
2. **Battery voltage monitor** (100k/33k divider → IO34) — not costly,
   added for low-battery warning logic.
3. **3 status LEDs** (Red/Green/Blue) tied to specific GPIOs — similar
   concept to theirs but independently designed.
4. **Gesture wristband control** — entirely our addition; their project
   is phone-app controlled only.

**What they have that we deliberately skipped (noted, not yet added):**
- CP2102N USB-UART chip + 2N7002DW auto-reset circuit (we rely on an
  external USB-UART adapter via J2 instead)
- TP4056 Li-ion charge controller (we charge off-board with a separate
  balance charger)
- MIC5219-3.3 LDO (lower dropout than our AMS1117-3.3 — could be a future
  upgrade)
- USB power-path controller (run from USB + charge simultaneously)
- SD card slot for logging

**Firmware recommendation (not yet started):** use their open-source
firmware as the base — it's a fork of **Espressif's ESP-Drone firmware**,
written in **ESP-IDF 4.4.5**, with working PID stabilization and Wi-Fi UDP
control already implemented. Repo: `github.com/Circuit-Digest/ESP-Drone`
(Firmware/esp-drone folder). Our GPIO pin assignments are close enough to
theirs that the main change needed is remapping motor PWM GPIOs to match
§3 above. Writing a PID controller from scratch was explicitly avoided in
favor of reusing this.

---

## 6. Current Build Status (as of handover)

- ✅ **Schematic**: complete. All 35 components placed, wired, ERC clean
  (only expected/ignorable warnings: dual-H-bridge "power output tied to
  power output" ×4, and PWR_FLAG duplicate warnings — both intentional).
- ✅ **Footprint assignment**: complete, all 35 components (full table was
  given to the user — all 0805 passives, TSSOP-16 for DRV8833, QFN-24 for
  MPU-6050, SOT-223 for AMS1117, RF_Module:ESP32-WROOM-32, etc.)
- ✅ **Component placement on PCB**: complete, X-frame layout, nothing in
  the ESP32 antenna keep-out zone, DRV8833s + motor connectors on the 4
  arms, passives/regulator/battery/UART/LEDs in the center body.
- ✅ **Board outline (Edge.Cuts)**: X-frame polygon drawn via script,
  verified non-self-intersecting (should show 0 "malformed outline" DRC
  errors — confirm this is still true in the live file).
- 🟡 **Motor connector footprints**: changed from pin headers to
  through-hole solder-wire pads on J3–J6 — confirm this stuck in the
  current file (there was back-and-forth on whether the footprint change
  completed cleanly).
- 🟡 **GND copper pour**: added on F.Cu and B.Cu via script, but the user
  was still iterating on this near the end of the session (zone net
  assigned to GND, thermal reliefs, 0.25mm clearance/min width). **Verify
  both zones exist, are filled (press `B`), and DRC is clean before
  routing further.**
- 🔴 **Routing**: NOT complete. Attempted both manual routing and
  FreeRouting (external autorouter via Specctra DSN/SES exchange).
  FreeRouting kept crashing with `java.lang.StackOverflowError` — root
  cause was **Java 25 incompatibility** (FreeRouting 2.2.4 needs Java 21
  LTS). User was in the process of uninstalling Java 25 and installing
  Java 21 at the very end of this session. **This is the most likely
  immediate next blocker to resolve.**
- 🔴 **DRC**: last known full run showed only "malformed outline" (now
  believed fixed) and a transient "minimum hole size" error (ESP32 pad
  39/GND, 0.2mm vs 0.3mm constraint — fixed by lowering the board's min
  through-hole constraint to 0.2mm in Board Setup). Needs a fresh full DRC
  pass once routing is attempted again.
- ⬜ **Gerber export**: not started.
- ⬜ **JLCPCB order**: not started.
- ⬜ **Wristband PCB/circuit**: not designed — only the drone board got
  full schematic+PCB treatment this session.
- ⬜ **Firmware**: not started — plan is to adapt Circuit-Digest's
  ESP-Drone (ESP-IDF) firmware, remapping GPIOs per §3.

---

## 7. Known Issues / Gotchas Hit This Session (so they aren't re-debugged)

- **KiCad 9.0.2 2D rendering bug**: components were invisible in the 2D PCB
  editor view on this Windows machine (but visible fine in 3D view and in
  the Preferences→Colors theme preview) for an extended period. Root cause
  was never fully confirmed — restarting KiCad, changing color theme to
  "KiCad Default", and simply re-opening the file eventually resolved it.
  If it recurs: check color theme first, then try File→Save As to a fresh
  file and reopen.
- **FreeRouting + Java 25**: crashes with StackOverflowError on
  `Open Your Own Design`. Fix = run FreeRouting with **Java 21**
  specifically (`java -Xss50m -Xmx2g -jar freerouting-2.2.4.jar` using the
  JDK 21 java.exe path, or uninstall Java 25 entirely and install 21 so it
  becomes default).
- **No KiCad "Freerouting" plugin** available via Plugin & Content Manager
  on this install — had to use the standalone jar / DSN-SES exchange
  instead.
- A valid, non-empty Edge.Cuts board outline is **required** before
  exporting a usable Specctra DSN — an empty or self-intersecting outline
  was the likely original cause of the FreeRouting crash before the Java
  version issue was even identified.

---

## 8. Immediate Next Steps (in order)

1. Confirm Java 21 install completed; verify `java -version` shows 21.x.
2. Re-open the KiCad project, confirm: Edge.Cuts outline present + closed,
   GND pour present and filled on F.Cu + B.Cu, DRC clean except expected
   ignorable warnings.
3. Route VBAT and +3.3V power traces manually first (1.0mm width — set up
   as a `POWER` net class in Board Setup → Net Classes, assigned to `GND`
   and the VBAT net, which shows up as `Net-(J1-Pin_1)` since it has no
   power symbol).
4. Export Specctra DSN (`File → Export → Specctra DSN`), run through
   FreeRouting (now on Java 21) for the remaining ~100+ signal nets
   (GPIO/I2C/LED/UART/button/VBAT_MON), import the `.ses` session back into
   KiCad.
5. Full DRC pass, fix any remaining clearance/unconnected errors.
6. Export Gerbers + drill files, order from JLCPCB (2-layer, 2oz copper,
   black soldermask suggested).
7. Once PCB is ordered/arrives: adapt Circuit-Digest's ESP-Drone firmware
   (ESP-IDF 4.4.5) to this board's GPIO map (§3) and flash.
8. Design and build the wristband (ESP32 + MPU-6050 + LDR, breadboard or
   simple perfboard is fine — doesn't need the same PCB treatment as the
   drone) and its firmware (reads tilt + LDR, sends UDP to drone).
9. Integrate, test tethered first, then tune PID, then free flight.
10. Write up the GitHub repo (user wants this project documented well
    enough to publish afterward).

---

## 9. Reference Links

- Original inspiration (LinkedIn post): DIY drone + ESP32 wristband,
  course UEC640, by Mridul Mahajan
- Reference project analyzed: `github.com/Circuit-Digest/ESP-Drone`
- Full build article (schematics, PCB photos, firmware flashing methods):
  `circuitdigest.com/microcontroller-projects/DIY-wifi-controlled-drone`
- Evolved/successor project: **LiteWing** — `circuitdigest.com/litewing`
  (same team, more features — height hold, position hold, Python API)
- LiteWing also has a published gesture-control tutorial using the same
  wristband concept as ours:
  `circuitdigest.com/microcontroller-projects/diy-gesture-controlled-drone-using-esp32-and-python-with-litewing`
  — worth comparing once our wristband firmware is written.

---

## 10. File Note for Claude Code

This handover document does **not** include the actual `.kicad_pro` /
`.kicad_sch` / `.kicad_pcb` files — those live on the user's Windows
machine and were only ever shared into this chat as periodic snapshot
uploads, not kept continuously in sync. **Before continuing work, copy the
live project folder into the Claude Code working directory** so Claude
Code is operating on the actual current state, not a stale snapshot.
