# ESP32 Gesture-Controlled Drone — the circuit board *is* the airframe

<p align="center">
  <img src="docs/board_3d_iso.png" alt="3D render of the X-shaped drone PCB" width="700">
</p>

<p align="center">
  <b>90.6 × 90.6 mm · 2 layers · 47 components · 4 M2 mounting holes · 0 DRC errors · KiCad 9</b>
</p>

---

## What is this?

This is the design for a small quadcopter — a four-rotor drone about the size of
a coaster — built so that **the printed circuit board doubles as the frame**.

On a normal drone, the electronics are a small board bolted onto a separate
plastic or carbon-fibre X-shaped chassis. Here there is no separate chassis.
The board itself is cut into an X, each arm carries a motor at its tip, and the
copper that carries the electrical signals also carries the mechanical load.

That saves weight and parts, and it means the circuit layout and the mechanical
layout are the same problem.

> **New to PCBs?** A printed circuit board is a sheet of insulating fibreglass
> with thin copper paths ("tracks") printed on it. Components are soldered on
> top, and the copper tracks replace what would otherwise be a bundle of wires.
> This one has copper on **two** sides — a front and a back — joined by tiny
> plated holes called **vias**.

The "gesture-controlled" part: the drone is flown by tilting your hand rather
than using a joystick. A wristband sends tilt commands over Wi-Fi to the drone.
**This repository is the drone's board only** — the wristband is a separate
build and isn't here yet.

---

## How it works

```mermaid
flowchart TD
  BATT["1S LiPo battery<br/>3.0 – 4.2 V<br/>(J1, JST-PH)"] --> F1["F1 — 3 A polyfuse<br/>overcurrent protection"]
  F1 --> VBAT(["VBAT rail — raw battery voltage"])
  VBAT --> U3["U3 — MCP1826S<br/>3.3 V linear regulator"]
  U3 --> V33(["+3.3 V rail — logic supply"])

  V33 --> U1["U1 — ESP32-WROOM-32<br/>Wi-Fi radio + dual-core MCU<br/>the brain"]
  V33 --> U2["U2 — MPU-6050<br/>gyroscope + accelerometer<br/>senses tilt and rotation"]
  U1 <-->|"I2C bus"| U2

  U1 -->|"8 PWM control lines"| DRV["U4 · U5 · U6 · U7<br/>DRV8833 motor drivers<br/>one at each arm"]
  VBAT ==>|"motor current"| DRV
  DRV --> MOT(["4 x coreless motors<br/>J3 · J4 · J5 · J6"])

  U1 -.->|"tilt commands over Wi-Fi"| WRIST["Wristband controller<br/>(separate project)"]
```

In words:

1. A single lithium cell feeds everything through a resettable fuse.
2. A regulator drops that to a steady 3.3 V for the digital parts.
3. The ESP32 is the computer. It reads the motion sensor hundreds of times a
   second to work out how the drone is tilting.
4. It compares that to what the pilot asked for and adjusts each motor's speed.
5. The four driver chips do the actual switching — the ESP32's pins can't
   supply anywhere near enough current to spin a motor.

The motors run straight from the **battery**, not the 3.3 V rail. Only the
logic uses the regulator.

---

## What you are looking at

<p align="center">
  <img src="docs/board_3d_top.png" alt="Top view of the board with components labelled" width="620">
</p>

| On the board | What it is |
|---|---|
| **U1**, top centre | ESP32-WROOM-32. The blue zig-zag is its printed Wi-Fi aerial. |
| **U2**, centre | MPU-6050 motion sensor, deliberately near the middle of the board. |
| **U3**, right | 3.3 V regulator. |
| **U4 – U7**, one per arm | DRV8833 motor drivers, placed at the arms so motor current doesn't cross the middle. |
| **J1**, left | Battery connector. |
| **J2** | 4-pin header for programming and serial debug. |
| **J3 – J6**, arm tips | Solder pads for the motor wires. |
| **SW1 / SW2** | EN (reset) and BOOT buttons, needed to flash firmware. |
| **D1 – D3** | Status LEDs. |
| **F1** | The fuse. |
| **MH1 – MH4** | M2 mounting holes for a battery tray or canopy. |

**The four mounting holes are the only symmetric pattern that fits.** They form
a 56.5 × 28.5 mm rectangle centred on the board. You might expect one hole per
arm instead, but the ESP32's keep-clear area covers the entire top half of the
middle, and the arms are already carrying the heavy motor and battery tracks —
so the left and right lobes were the only places left. Two tracks had to be
bent around the new holes to make even this work.

**U2 sits in the centre on purpose.** A gyroscope measures rotation, and if you
mount it out near an arm it also picks up the sideways acceleration of being
swung around. Putting it at the point the drone rotates about keeps the
measurement clean.

### The underside

<p align="center">
  <img src="docs/board_3d_bottom.png" alt="Bottom view showing the ground plane" width="560">
</p>

The back is mostly one large sheet of copper — a **ground plane**. Every circuit
needs a return path, and giving all of them one big shared sheet keeps that
path short. The small scattering of parts on the back are four capacitors that
had to go directly beneath the chips they serve, because the front was full.

---

## What's on it

| Ref | Part | Job |
|---|---|---|
| U1 | ESP32-WROOM-32 | Wi-Fi + dual-core microcontroller |
| U2 | MPU-6050 | 3-axis gyroscope + 3-axis accelerometer, I²C |
| U3 | MCP1826S-3302E/DB | 3.3 V / 1 A LDO, 250 mV dropout, SOT-223 |
| U4–U7 | DRV8833PW ×4 | Dual H-bridge motor drivers, TSSOP-16 |
| J1 | JST-PH 2-pin | 1S LiPo input |
| J2 | 1×04 header | UART programming |
| J3–J6 | Solder pads | Motor leads |
| F1 | 1812 polyfuse, 3 A | Overcurrent protection |
| SW1 / SW2 | Tactile | EN and BOOT |
| D1–D3 | 0805 LEDs | Status |
| C1–C19, R1–R10 | Passives | Decoupling, bulk, pull-ups, LED limiting |

Everything is surface-mount on the front except C16–C19, which are on the back.

---

## Design decisions worth explaining

These are the parts of the design that took actual thinking, rather than
following a reference schematic.

### Both H-bridges of every driver are wired in parallel

The DRV8833 contains two independent H-bridges, so one chip could drive two
motors. Instead each chip drives **one** motor with both bridges tied together.

Halving the on-resistance this way takes it from roughly 360 mΩ to 180 mΩ, which
means less heat and more voltage actually reaching the motor — on a 1S cell
there is very little headroom to waste.

The cost was routing difficulty: pads 2↔7, 4↔5, 9↔16 and 10↔15 all have to be
bridged *around* a 0.65 mm-pitch package, on top of escaping it. The autorouter
deadlocked on all four drivers.

### A 1S battery forced the regulator choice

The board originally used an AMS1117-3.3, a very common regulator. It needs its
input to be at least ~1.1 V above its output, so it wants 4.4 V to produce 3.3 V.

A single lithium cell runs 4.2 V down to 3.0 V. **It is never high enough.** The
rail would have been wrong from the first second.

It was replaced with an MCP1826S, which needs only 250 mV of headroom. There is
a lucky detail here: KiCad's two symbols place their pins at identical
coordinates and differ only in pin *numbering*, so no wiring changed — the swap
became a pad-to-net reassignment, and the big thermal tab went from being the
output to being ground, which is better anyway.

Honest limitation: even 250 mV means the 3.3 V rail only holds while the cell is
above ~3.55 V, then it sags with the battery. The ESP32 tolerates this. Holding
3.3 V across the whole range would need a boost converter.

### Routing the sensor's reservoir pins

Two pins on the MPU-6050 — REGOUT and CPOUT — feed its internal regulator and
charge pump. The datasheet requires a capacitor on each. Both were left floating
in the original design, which is the kind of fault that produces a part that
*sometimes* works.

Connecting them was the hardest routing on the board. The chip has 0.5 mm pin
pitch, leaving 0.2 mm between neighbouring pads — too narrow for any track to
pass between. The pin could only escape outward, where a ground via sat
below-left and a power track closed the gap. Mapping the free space cell by cell
showed a track at the board's 0.15 mm minimum could reach a dead end at
(132.00, 103.75) and no further, and no via would fit there either.

The fix was to delete the six power-rail segments in that area, route the
difficult net **first**, and put the power rail back afterwards. Ordering, not
cleverness.

### Two layers, and what it costs

A four-layer board would give a solid uninterrupted ground plane. This one has
two layers, because two-layer boards are several times cheaper.

The honest consequence: 196 signal tracks totalling 639 mm cut through the
bottom ground plane, breaking it into 5 regions. They are all electrically
joined, but return currents have to detour around the gaps. For a board carrying
both a Wi-Fi radio and a sensitive sensor that is a real compromise, and the
right call on a respin would be four layers.

---

## Does it fly?

There is a 6-DOF flight simulator in [`sim/`](sim/) whose airframe numbers are
read straight out of the KiCad file — mass, centre of gravity and inertia,
with the FR4 outline integrated as a real polygon rather than guessed at.

<p align="center">
  <img src="sim/plots/1_airframe.png" alt="Mass properties extracted from the board" width="820">
</p>

It turned up something the layout alone does not show. **U1 is 3.1 g, 14% of
the dry mass, and it sits 14 mm off centre** — it has to, because the module
and its antenna keepout need one end of the board. That drags the centre of
gravity with it, and once the CoG moves the four arms are no longer the same
length: 53.85, 54.52, 55.50 and 56.16 mm, a spread of 4.2%.

A flight controller that assumes a square frame — which is what almost all of
them assume — gets the torque wrong by 20 rad/s² every control cycle. Told to
hold level for four seconds, it ends up **898 mm** away. Told the real
geometry, it does not move.

<p align="center">
  <img src="sim/plots/2_mixer.png" alt="Naive versus geometry-aware mixer" width="900">
</p>

The simulator also models the MPU-6050 from its datasheet noise figures, and
says the single most valuable thing the firmware will do is a power-on gyro
calibration — worth more than any amount of controller tuning.
[`sim/README.md`](sim/README.md) has all five experiments, the numbers, and an
honest list of what the model leaves out.

---

## Current state

| Check | Result |
|---|---|
| Schematic electrical rules (ERC) | **0 violations** |
| Board design rules (DRC) | **0 errors** |
| Unconnected nets | **0** |
| Schematic vs board | **234 / 234 pads agree** |
| Component values | **0 mismatches** |

**This board has not been manufactured yet.** Everything above is verification
in software.

The fabrication package is ready though — [`fab/`](fab/) has Gerbers, drill
files, a BOM and a placement file, plus a pre-flight check against JLCPCB's
2-layer process. One thing still has to be settled before ordering: F1 is sized
at 3 A, which assumes 716/720-class motors. See [`fab/README.md`](fab/README.md).

Five cosmetic DRC warnings remain and are explained in
[`BOARD_STATUS.md`](BOARD_STATUS.md), along with the things still to do —
test points, fiducials, fabrication outputs, and confirming the regulator
pinout against the manufacturer's own drawing before ordering.

---

## Repository layout

```
DRONE_v2.kicad_pro      <- open this one
DRONE_v2.kicad_sch         the schematic: what connects to what
DRONE_v2.kicad_pcb         the layout: where everything physically sits
BOARD_STATUS.md            detailed engineering status and open items
sim/                       flight simulator built from the board's own numbers
fab/                       everything needed to order the board
docs/                      3D renders
PREVIEW/                   copper and schematic exports (SVG)
DRONE 1.kicad_sch       \  the untouched originals, kept read-only
DRONE_backup.kicad_*    /
```

### Opening it

Install [KiCad 9](https://www.kicad.org/download/), then open
`DRONE_v2.kicad_pro`. Everything is standard KiCad libraries — nothing to
install separately.

If the board editor opens showing only an outline and no copper, the view
settings have been switched off rather than anything being broken. Appearance →
**Objects** turns them back on; `BOARD_STATUS.md` explains why.

---

## Design rules

Set for [JLCPCB](https://jlcpcb.com)'s standard 2-layer process, with margin:

| Rule | This board | Process minimum |
|---|---|---|
| Track width / clearance | 0.15 mm | 0.127 mm |
| Via | 0.6 mm pad / 0.3 mm drill | 0.3 mm drill |
| Annular ring | 0.15 mm | 0.13 mm |

Track widths scale with current: 0.2 mm for signals, 0.5 mm for the 3.3 V rail
and ground, 1.0 mm to the motors, 1.5 mm for the raw battery rail.

---

## Status

Active. Layout complete and verified; not yet fabricated.
