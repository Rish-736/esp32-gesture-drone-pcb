# Flight simulator

A 6-DOF quadcopter simulator whose airframe numbers are read out of
`DRONE_v2.kicad_pcb` rather than made up. It exists to answer one question the
PCB alone cannot: **does this layout actually fly, and what does the layout do
to the control problem?**

```
python run_experiments.py
```

Needs `numpy` and `matplotlib`. Nothing else, and not KiCad — the extracted
mass properties are committed as `board_properties.json`.

---

## The airframe is not symmetric, and that turns out to matter

![airframe](plots/1_airframe.png)

`extract_board_properties.py` walks the KiCad file and builds a mass model: the
FR4 outline as a uniform plate with its second moments **integrated over the
real polygon**, the copper pour from the filled zone areas, and every component
as a point mass at its placed position.

That last detail is what makes the whole thing interesting. **U1 is 3.1 g — 14%
of the dry mass — sitting 14 mm off centre**, because the ESP32 module and its
antenna keepout have to live at one end of the board. It drags the centre of
gravity with it, and once the CoG moves, the four arms are no longer the same
length:

| | |
|---|---|
| Dry board mass | 21.84 g (14.87 g FR4, 2.30 g copper, 4.66 g parts) |
| All-up, 716 motors + 7.5 g battery | 36.14 g |
| CoG offset from the board centre | 1.25 mm loaded, 2.08 mm dry |
| Arms | 53.85, 54.52, 55.50, 56.16 mm |
| Spread | 2.31 mm — **4.2%** |
| Inertia about the CoG | Ixx 1.98e-5, Iyy 2.00e-5, Izz 3.95e-5 kg·m² |
| Thrust to weight | 1.77, hovering at 75% of maximum motor speed |

---

## Experiment 1: does the controller need to know that?

![mixer](plots/2_mixer.png)

A multirotor mixer turns a demanded roll, pitch and yaw torque into four motor
commands. To do that it needs the motor positions. Almost every hobby flight
controller assumes a perfect square.

Two mixers, identical in every other respect:

- **`NaiveMixer`** — takes the mean arm length and pretends all four motors sit
  on it at 45°, centred on the geometric middle of the board.
- **`GeometryMixer`** — uses the positions out of the KiCad file, relative to
  the real CoG.

Ask the naive one for **zero** torque, and work out what the motors it picks
actually produce:

```
roll   -0.166 mN·m      ->   -8.4 rad/s²
pitch  -0.413 mN·m      ->  -20.6 rad/s²
```

Twenty radians per second squared of pitch acceleration that nobody asked for,
on every control cycle. Commanded roll also comes out **17% short** and leaks
into pitch.

Flown, with both told to hold level for four seconds:

| | drift |
|---|---|
| geometry-aware | **0 mm** |
| naive | **898 mm** |

The integrator *does* trim the bias out, in about a second. But by then the
aircraft has been pitched 3.3° and has picked up lateral speed, and with
attitude-only control — no GPS, no optical flow — nothing ever gives it back.

**A 4% geometry error the controller did not know about became a metre of
drift.** Everything else here uses the geometry-aware mixer.

---

## Experiment 2: following a command

![step](plots/3_step.png)

A 20° roll step, with the MPU-6050 model in the loop:

- rise to 90%: **148 ms**
- overshoot: **0.8°**
- settles at **16.9°**, not the 20 commanded

That last line is not a tuning failure. The middle panel shows why: the
attitude *estimate* has walked 3° away from the truth, and the estimate is what
the controller closes the loop on. It holds 20° perfectly — of a number that is
wrong.

The accelerometer cannot save it, and the reason is worth stating plainly. An
accelerometer measures proper acceleration: every force except gravity. On a
free-flying quadcopter that is thrust, which points straight down the body z
axis **no matter how the aircraft is banked**. In a still hover the
accelerometer reads (0, 0, −g) whether you are level or at 20°. Only once drag
builds up does it carry any tilt information at all.

So real firmware levels against it very slowly, and `ComplementaryFilter`
does the same with a 10 s time constant. The gyro is in charge, and gyro
bias therefore goes uncorrected for a long time.

---

## Experiment 3: getting knocked

![disturbance](plots/4_disturbance.png)

3 mN·m for 50 ms — a gust, or a clipped doorframe. It peaks at **12.4°**,
hitting 250°/s on the way, and is back inside 1° **550 ms** later.

Ideal sensors here on purpose. This figure is about what the airframe does when
it is hit; gyro bias would walk the attitude away afterwards and make the
settling time meaningless, and that effect gets its own figure below.

---

## Experiment 4: the IMU is the limit, not the airframe

![sensors](plots/5_sensors.png)

Three runs, identical except for the IMU. Same mixer, same gains.

| | attitude error after 8 s | drift |
|---|---|---|
| Perfect sensors | 0.00° | **0 mm** |
| Calibrated, 0.2°/s gyro bias | +1.62° | **2.4 m** |
| Uncalibrated, 1.5°/s gyro bias | +9.20° | **8.3 m** |

The noise is almost irrelevant — it averages out. **Constant bias does not.**
It gets integrated, the estimate walks, and the aircraft flies away while
reporting that it is perfectly level.

The MPU-6050 datasheet specifies zero-rate output at **±20 °/s untrimmed**.
Even the "uncalibrated" row above is more than ten times better than worst
case. A power-on calibration — hold still, average the gyro for a second,
subtract — is worth more than any amount of controller tuning. It is the
single highest-value thing the firmware will do.

---

## Experiment 5: tuning, and where it stops helping

![gains](plots/6_gains.png)

This airframe has so much authority for its inertia that you cannot make it
ring by turning the gains up — the motors saturate first. What actually sets
the limit is sensor noise:

| gain | rise time | motor command jitter |
|---|---|---|
| 0.3× | 591 ms | 0.013% |
| 1.0× | 160 ms | 0.044% |
| 3.0× | 76 ms | 0.137% |
| 10× | 65 ms | 0.526% |

Past about 3× the response has stopped getting faster, but the controller is
pumping four times as much gyro noise into the motors. That is wasted authority
and — tying back to the board — extra switching in the DRV8833s, which are the
part of this design with the least thermal margin.

---

## What is modelled

- Rigid-body 6-DOF, quaternion attitude, RK4 at 1 kHz
- Control loop at 500 Hz, the inner loop demanding angular *acceleration* so
  the gains stay meaningful when the airframe changes
- Motors: first-order spin-up (35 ms), thrust and drag torque both ∝ ω²
- MPU-6050: datasheet noise densities (0.005 °/s/√Hz gyro, 400 µg/√Hz accel),
  configurable bias, complementary-filter attitude estimate
- Mixer solved from the real motor geometry, with thrust saturation

## What is not

Worth knowing before trusting any number above:

- **No battery sag.** The pack is assumed stiff. On 1S it is not — the rail
  droops as the cell empties, which is already flagged as a known limitation
  in [`../BOARD_STATUS.md`](../BOARD_STATUS.md). Thrust falls with it.
- **No frame flex.** The arms are rigid here. Whether a 1.6 mm FR4 arm with a
  motor on the end resonates inside the 500–750 Hz motor band is a separate
  question, and an important one, because the IMU would read the vibration as
  attitude.
- **Crude aerodynamics.** Quadratic drag only. No prop wash, ground effect or
  blade flapping.
- **Thrust constants are estimates**, not measured. 16 gf per motor for a
  716-class coreless on a 55 mm prop at 1S is plausible, not verified.
- **Component masses are estimates.** They are listed and sourced in
  `extract_board_properties.py`. U1 dominates, so that is the one worth
  weighing on a scale before believing the CoG figure.
- No control-loop latency, no PWM quantisation, no motor deadband.

The conclusions above are about *relative* effects — geometry-aware against
naive, calibrated against uncalibrated — which survive these approximations
much better than any absolute number does.

## Files

| | |
|---|---|
| `extract_board_properties.py` | Reads the KiCad board, writes the JSON. Needs KiCad's Python. |
| `board_properties.json` | Committed output, so the sim runs standalone. |
| `quadsim.py` | Dynamics, motors, sensors, mixers, controller. |
| `run_experiments.py` | The five experiments and the figures. |
| `plots/` | Generated figures. |

Re-extract after changing the board:

```
%LOCALAPPDATA%\Programs\KiCad\9.0\bin\python.exe extract_board_properties.py
```
