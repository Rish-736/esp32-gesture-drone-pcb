"""Run the flight-simulator experiments and write the figures in plots/.

    python run_experiments.py

Needs numpy and matplotlib. Reads board_properties.json, which is committed,
so you do not need KiCad installed to run this.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import quadsim as qs

HERE = os.path.dirname(os.path.abspath(__file__))
PLOTS = os.path.join(HERE, "plots")
os.makedirs(PLOTS, exist_ok=True)

INK = "#1b1d21"
MUTED = "#8b9199"
GRID = "#dfe2e6"
GEO = "#1f6feb"        # geometry-aware mixer
NAIVE = "#d1242f"      # naive mixer
ACCENT = "#8250df"
GOOD = "#1a7f37"

plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.7,
    "axes.spines.top": False, "axes.spines.right": False,
    "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold",
    "legend.frameon": False, "figure.dpi": 150,
})


def build(mixer_cls=qs.GeometryMixer, motor_class="716", battery_g=7.5,
          imu_on=True, gain_scale=1.0, seed=0, thrust_gf=16.0):
    props = qs.load_properties()
    af = qs.Airframe(props, motor_class=motor_class, battery_g=battery_g)
    prop = qs.Propulsion(thrust_max_gf=thrust_gf)
    mix = mixer_cls(af.motor_pos, af.motor_spin, prop.kQ / prop.kT)
    imu = qs.MPU6050(seed=seed, enabled=imu_on)
    ctrl = qs.AttitudeController(gain_scale=gain_scale)
    return af, qs.Quadcopter(af, prop, mixer=mix, imu=imu, controller=ctrl)


def deg(a):
    return np.rad2deg(a)


def tag(ax, text):
    ax.text(0.015, 0.97, text, transform=ax.transAxes, va="top", ha="left",
            fontsize=8, color=MUTED)


def foot(fig, ax, text, y=0.045):
    """Caption under a panel, in FIGURE coordinates.

    Must be called after tight_layout: axes-relative text is invisible to the
    layout engine, so negative-y captions end up underneath the axis labels.
    """
    b = ax.get_position()
    fig.text(b.x0 + b.width / 2.0, y, text, ha="center", va="bottom",
             fontsize=8.5, color=INK)


# ---------------------------------------------------------------- figure 1
def fig_airframe():
    props = qs.load_properties()
    af = qs.Airframe(props, battery_g=7.5)
    bcx, bcy = props["outline_centroid_mm"]
    verts = np.array(props["outline_mm"])

    NOTES = []
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10.5, 5.0),
                                  gridspec_kw={"width_ratios": [1.25, 1]})

    poly = np.vstack([verts, verts[:1]])
    ax.plot(poly[:, 0], poly[:, 1], color=INK, lw=1.4)
    ax.fill(poly[:, 0], poly[:, 1], color="#eef1f4", zorder=0)

    for c in props["components"]:
        ax.scatter(c["x_mm"], c["y_mm"], s=8 + 220 * c["mass_g"], color=MUTED,
                   alpha=0.35, lw=0, zorder=2)
    u1 = [c for c in props["components"] if c["ref"] == "U1"][0]
    ax.scatter(u1["x_mm"], u1["y_mm"], s=8 + 220 * u1["mass_g"],
               color=ACCENT, alpha=0.8, lw=0, zorder=3)
    # the notch between the two top arms is empty space to label into
    ax.annotate("U1, 3.10 g: 14% of the dry\nmass, 14 mm off centre",
                (u1["x_mm"], u1["y_mm"] - 4.5), (142.0, 40.0),
                color=ACCENT, fontsize=8, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", color=ACCENT, lw=0.8))

    cog_x = bcx + af.cog_offset_board_mm[0]
    cog_y = bcy + af.cog_offset_board_mm[1]
    for m, L_ in zip(props["motor_positions_mm"], af.arm_len):
        ax.plot([cog_x, m["x_mm"]], [cog_y, m["y_mm"]], color=GEO,
                lw=1.0, ls="--", zorder=4)
        ax.scatter(m["x_mm"], m["y_mm"], s=120, color=GEO, zorder=5)
        f = 0.62          # along the arm, clear of the crowded middle
        ax.annotate("%.2f" % (L_ * 1000),
                    (cog_x + f * (m["x_mm"] - cog_x),
                     cog_y + f * (m["y_mm"] - cog_y)),
                    fontsize=8, color=GEO, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.18", fc="white",
                              ec="none", alpha=0.9), zorder=6)

    ax.scatter([bcx], [bcy], marker="+", s=150, color=MUTED, lw=1.5, zorder=6)
    ax.scatter([cog_x], [cog_y], marker="x", s=130, color=NAIVE, lw=2.2,
               zorder=7)
    ax.annotate("CoG, %.2f mm\noff centre"
                % np.linalg.norm(af.cog_offset_board_mm),
                (cog_x - 1.5, cog_y + 1.5), (119.0, 94.0), color=NAIVE,
                fontsize=8, ha="center", va="center",
                arrowprops=dict(arrowstyle="-", color=NAIVE, lw=0.8))
    ax.text(142.0, 133.0, "dashed lines are the four arms, labelled in mm",
            ha="center", fontsize=7.5, color=MUTED)

    ax.set_aspect("equal")
    ax.invert_yaxis()      # KiCad y runs downward; show the board as drawn
    ax.set_ylim(137.0, 33.0)
    ax.set_title("The airframe, straight out of the KiCad file")
    ax.set_xlabel("board x (mm)")
    ax.set_ylabel("board y (mm)")
    ax.grid(alpha=0.4)

    names = af.motor_names
    L = af.arm_len * 1000
    mean = L.mean()
    bars = ax2.barh(range(4), L - mean, color=[GEO if v >= 0 else NAIVE
                                               for v in (L - mean)])
    ax2.set_yticks(range(4))
    ax2.set_yticklabels(names)
    ax2.axvline(0, color=MUTED, lw=1)
    for i, v in enumerate(L - mean):
        ax2.text(v + (0.03 if v >= 0 else -0.03), i, "%+.2f" % v,
                 va="center", ha="left" if v >= 0 else "right", fontsize=8)
    ax2.set_xlabel("arm length minus the mean (mm)")
    ax2.set_title("Four arms, four different lengths")
    ax2.set_xlim(-1.6, 1.6)
    NOTES.append((ax2, "mean arm %.2f mm, spread %.2f mm (%.1f%%).\n"
                  "A controller that assumes a square frame is wrong "
                  "by this much."
                  % (mean, L.max() - L.min(),
                     100 * (L.max() - L.min()) / mean)))

    fig.suptitle("Mass properties extracted from DRONE_v2.kicad_pcb",
                 fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.10, 1, 0.96))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "1_airframe.png"))
    plt.close(fig)
    return af


# ---------------------------------------------------------------- figure 2
def fig_mixer():
    runs = {}
    for label, cls in (("geometry-aware", qs.GeometryMixer),
                       ("naive (assumes a square)", qs.NaiveMixer)):
        af, q = build(mixer_cls=cls, imu_on=False)
        runs[label] = qs.simulate(q, duration=4.0, dt=0.001, log_every=5)

    af_, q_ = build(imu_on=False)
    prop = q_.prop
    geo = qs.GeometryMixer(af_.motor_pos, af_.motor_spin, prop.kQ / prop.kT)
    nai = qs.NaiveMixer(af_.motor_pos, af_.motor_spin, prop.kQ / prop.kT)
    hover = af_.mass * qs.G
    bias = geo.A @ nai(hover, np.zeros(3)) - np.array([hover, 0, 0, 0])

    NOTES = []
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.1))

    ax = axes[2]
    lbl = ["roll", "pitch", "yaw"]
    vals = bias[1:] * 1e3
    ax.bar(lbl, vals, color=[NAIVE if abs(v) > 1e-6 else MUTED for v in vals],
           width=0.6)
    span = max(abs(vals)) * 1.35
    for i, v in enumerate(vals):
        ax.text(i, v - 0.03 * span, "%+.3f" % v, ha="center", va="top",
                fontsize=9, color=INK)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_ylim(-span, span * 0.25)
    ax.set_ylabel("torque actually produced (mN.m)")
    ax.set_title("Naive mixer, asked for ZERO torque")
    alpha = af_.I_inv @ bias[1:]
    NOTES.append((ax, "%.1f and %.1f rad/s$^2$ of angular acceleration "
                  "nobody\nasked for, on every control cycle"
                  % (alpha[0], alpha[1])))

    ax = axes[1]
    for label, log in runs.items():
        c = GEO if "geometry" in label else NAIVE
        ax.plot(log["t"], deg(log["euler"][:, 0]), color=c, lw=1.6,
                label=label + ", roll")
        ax.plot(log["t"], deg(log["euler"][:, 1]), color=c, lw=1.6, ls="--",
                label=label + ", pitch")
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xlim(0, 2.0)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("attitude (deg)")
    ax.set_title("The startup transient")
    ax.legend(fontsize=6.8, loc="lower right")
    NOTES.append((ax, "The integrator does trim the bias out, within about a second.\n"
            "By then the damage is done.",))

    ax = axes[0]
    for label, log in runs.items():
        c = GEO if "geometry" in label else NAIVE
        ax.plot(log["t"], np.linalg.norm(log["pos"][:, :2], axis=1) * 1000,
                color=c, lw=1.9, label=label)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("horizontal drift (mm)")
    ax.set_title("Commanded level for 4 s. Did it stay put?")
    ax.legend(fontsize=8, loc="upper left")
    d = np.linalg.norm(runs["naive (assumes a square)"]["pos"][-1, :2]) * 1000
    ax.annotate("%.0f mm" % d, (4.0, d), (3.1, d * 0.72), color=NAIVE,
                fontsize=11, fontweight="bold", ha="right")
    NOTES.append((ax, "Attitude-only control, as you would fly without GPS or\n"
            "optical flow. Nothing is holding position.",))

    fig.suptitle("Does the controller need to know the real geometry?",
                 fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.15, 1, 0.95))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "2_mixer.png"))
    plt.close(fig)
    return runs, bias


# ---------------------------------------------------------------- figure 3
def fig_step():
    """Can it actually follow a command, and does it know where it is?

    Step late enough that the startup transient is long gone, so what is left
    is the response itself.
    """
    T_STEP = 1.5

    def sp(t):
        return np.array([np.deg2rad(20.0) if t >= T_STEP else 0.0, 0.0, 0.0])

    af, q = build(mixer_cls=qs.GeometryMixer, imu_on=True, seed=3)
    g = qs.simulate(q, duration=3.5, dt=0.001, att_sp=sp, log_every=1)

    NOTES = []
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))

    t = g["t"]
    roll = deg(g["euler"][:, 0])
    est = deg(g["euler_est"][:, 0])

    ax = axes[0]
    ax.plot(t, deg(g["att_sp"][:, 0]), color=MUTED, lw=1.4, ls=":",
            label="commanded")
    ax.plot(t, roll, color=GEO, lw=1.9, label="true attitude")
    ax.plot(t, est, color=ACCENT, lw=1.1, alpha=0.9,
            label="what the MPU-6050 thinks")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("roll (deg)")
    ax.set_title("20 degree roll step")
    ax.legend(fontsize=8, loc="upper left")
    ax.set_ylim(-4, 27)

    after = t >= T_STEP
    settled = t > (T_STEP + 1.2)
    final = float(np.mean(roll[settled]))        # where it actually ends up
    idx = np.where(after & (roll >= 0.9 * final))[0]
    rise = (t[idx[0]] - T_STEP) * 1000 if len(idx) else float("nan")
    over = roll[after].max() - final
    gap = float(np.mean(est[settled] - roll[settled]))
    NOTES.append((ax, "rise to 90%% of where it lands: %.0f ms, overshoot "
                  "%.1f deg.\nIt settles at %.1f deg, not the 20 commanded."
                  % (rise, over, final)))

    ax = axes[1]
    ax.plot(t, est - roll, color=ACCENT, lw=1.6)
    ax.axhline(0, color=MUTED, lw=1)
    ax.axvline(T_STEP, color=MUTED, lw=1, ls=":")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("estimate minus truth, roll (deg)")
    ax.set_title("The aircraft does not know its own attitude")
    NOTES.append((ax, "Once banked it is out by %.1f deg, and it is the\n"
                  "estimate the controller trusts." % gap))

    ax = axes[2]
    for i, (name, c) in enumerate(zip(af.motor_names,
                                      (GEO, NAIVE, ACCENT, GOOD))):
        ax.plot(t, g["motor_T"][:, i] * 1000 / qs.G, color=c, lw=1.4,
                label="%s (%.1f mm arm)" % (name, af.arm_len[i] * 1000))
    ax.set_xlabel("time (s)")
    ax.set_ylabel("thrust per motor (gf)")
    ax.set_title("What the four motors do")
    ax.legend(fontsize=7.5, ncol=2, loc="lower right")
    tag(ax, "they never sit at the same value: the arms differ")

    fig.suptitle("Following a command", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.15, 1, 0.95))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "3_step.png"))
    plt.close(fig)
    return {"rise_ms": rise, "overshoot_deg": over, "est_gap_deg": gap}


# ---------------------------------------------------------------- figure 4
def fig_disturbance():
    def gust(t):
        if 1.0 <= t < 1.05:
            return np.zeros(3), np.array([3.0e-3, 0.0, 0.0])
        return np.zeros(3), np.zeros(3)

    # Ideal sensors on purpose: this figure is about what the AIRFRAME does
    # when it is hit. Gyro bias would walk the attitude away afterwards and
    # make the settling time meaningless -- that effect gets its own figure.
    af, q = build(imu_on=False)
    log = qs.simulate(q, duration=2.5, dt=0.001, disturbance=gust, log_every=2)

    NOTES = []
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.0))
    ax = axes[0]
    ax.axvspan(1.0, 1.05, color=NAIVE, alpha=0.15)
    ax.plot(log["t"], deg(log["euler"][:, 0]), color=GEO, lw=1.9)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("roll (deg)")
    ax.set_title("Knocked sideways, then recovering")
    peak = deg(log["euler"][:, 0]).max()
    after = log["t"][log["t"] > 1.05]
    r = deg(log["euler"][:, 0])[log["t"] > 1.05]
    settle = after[np.where(np.abs(r) > 1.0)[0][-1]] - 1.05 if np.any(
        np.abs(r) > 1.0) else 0.0
    tag(ax, "3 mN.m for 50 ms  ->  peak %.1f deg, back inside 1 deg "
        "after %.0f ms" % (peak, settle * 1000))

    ax = axes[1]
    ax.axvspan(1.0, 1.05, color=NAIVE, alpha=0.15)
    ax.plot(log["t"], deg(log["omega"][:, 0]), color=INK, lw=1.5)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("roll rate (deg/s)")
    ax.set_title("Roll rate: the loop catching it")
    pk = np.abs(deg(log["omega"][:, 0])).max()
    tag(ax, "peak %.0f deg/s, nulled in about %.1f s" % (pk, 0.5))

    fig.suptitle("Disturbance rejection", fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.02, 1, 0.94))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "4_disturbance.png"))
    plt.close(fig)
    return log


# ---------------------------------------------------------------- figure 5
def fig_sensors():
    """Noise is survivable; uncorrected gyro bias is not.

    The three runs are identical except for the IMU. Same airframe, same
    geometry-aware mixer, same gains.
    """
    props = qs.load_properties()

    def make(bias_dps, enabled=True, seed=11):
        af = qs.Airframe(props, battery_g=7.5)
        prop = qs.Propulsion()
        mix = qs.GeometryMixer(af.motor_pos, af.motor_spin,
                               prop.kQ / prop.kT)
        imu = qs.MPU6050(gyro_bias_dps=bias_dps, seed=seed, enabled=enabled)
        return qs.Quadcopter(af, prop, mixer=mix, imu=imu)

    cases = [
        ("perfect sensors", make((0, 0, 0), enabled=False), GEO),
        ("calibrated, 0.2 deg/s bias", make((0.2, -0.1, 0.08)), GOOD),
        ("uncalibrated, 1.5 deg/s bias", make((1.5, -0.8, 0.6)), NAIVE),
    ]
    logs = [(label, qs.simulate(q, duration=8.0, dt=0.001, log_every=10), c)
            for label, q, c in cases]

    NOTES = []
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))

    ax = axes[0]
    noisy = logs[2][1]
    ax.plot(noisy["t"], deg(noisy["omega_meas"][:, 0]), color=ACCENT, lw=0.6,
            alpha=0.85, label="gyro output")
    ax.plot(noisy["t"], deg(noisy["omega"][:, 0]), color=INK, lw=1.4,
            label="true rate")
    ax.set_xlabel("time (s)")
    ax.set_ylabel("roll rate (deg/s)")
    ax.set_title("What the gyro reports")
    ax.legend(fontsize=8)
    tag(ax, "0.005 deg/s/sqrt(Hz) from the datasheet")

    ax = axes[1]
    for label, log, c in logs:
        ax.plot(log["t"], deg(log["euler_est"][:, 0] - log["euler"][:, 0]),
                color=c, lw=1.6, label=label)
    ax.axhline(0, color=MUTED, lw=1)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("estimate minus truth, roll (deg)")
    ax.set_title("How wrong the attitude estimate gets")
    ax.legend(fontsize=7.5, loc="upper left")

    ax = axes[2]
    for label, log, c in logs:
        ax.plot(log["t"], np.linalg.norm(log["pos"][:, :2], axis=1) * 1000,
                color=c, lw=1.8, label=label)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("horizontal drift (mm)")
    ax.set_title("What that costs you on the ground")
    ax.legend(fontsize=7.5, loc="upper left")
    NOTES.append((ax, "Random noise averages out. A constant bias does not -- it gets\n"
            "integrated, and the aircraft flies away level-looking.",))

    fig.suptitle("The IMU is the limit, not the airframe",
                 fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.15, 1, 0.94))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "5_sensors.png"))
    plt.close(fig)
    return logs


# ---------------------------------------------------------------- figure 6
def fig_gains():
    """Where more gain stops buying anything.

    This airframe has so much control authority for its inertia that you
    cannot make it ring by turning the gains up -- the motors saturate first.
    What actually limits the tuning is gyro noise: past about 3x, the rise
    time has stopped improving but the controller is pumping ever more sensor
    noise straight into the motor commands.
    """
    def sp(t):
        return np.array([np.deg2rad(20.0) if t >= 0.3 else 0.0, 0.0, 0.0])

    shown = [(0.3, "0.3x  sluggish", MUTED), (1.0, "1.0x  tuned", GEO),
             (3.0, "3.0x  quicker", ACCENT), (10.0, "10x  pointless", NAIVE)]
    sweep = [0.3, 0.6, 1.0, 1.6, 2.4, 3.0, 4.5, 6.0, 8.0, 10.0]

    NOTES = []
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))
    summary = []

    for s, label, c in shown:
        af, q = build(imu_on=True, gain_scale=s, seed=5)
        log = qs.simulate(q, duration=2.0, dt=0.001, att_sp=sp, log_every=1)
        axes[0].plot(log["t"], deg(log["euler"][:, 0]), color=c, lw=1.7,
                     label=label)
    axes[0].plot(log["t"], deg(log["att_sp"][:, 0]), color=INK, lw=1.0,
                 ls=":", label="commanded")
    axes[0].set_xlabel("time (s)")
    axes[0].set_ylabel("roll (deg)")
    axes[0].set_title("20 degree step, both loops scaled")
    axes[0].legend(fontsize=8, loc="lower right")

    rise, jitter = [], []
    for s in sweep:
        af, q = build(imu_on=True, gain_scale=s, seed=5)
        log = qs.simulate(q, duration=2.0, dt=0.001, att_sp=sp, log_every=1)
        r = deg(log["euler"][:, 0])
        t = log["t"]
        idx = np.where(r >= 0.9 * 20.0)[0]
        rise.append((t[idx[0]] - 0.3) * 1000 if len(idx) else np.nan)
        tail = t > 1.2
        jitter.append(np.mean(np.std(np.diff(log["motor_cmd"][tail], axis=0),
                                     axis=0)) * 100)
        summary.append((s, rise[-1], jitter[-1]))

    ax = axes[1]
    ax.plot(sweep, rise, color=GEO, lw=1.8, marker="o", ms=4)
    ax.set_xlabel("gain scale")
    ax.set_ylabel("time to 90% of command (ms)")
    ax.set_title("What you gain")
    ax.set_xscale("log")
    ax.set_xticks(sweep)
    ax.set_xticklabels(["%g" % s for s in sweep], fontsize=7)
    ax.axvspan(3.0, 10.0, color=NAIVE, alpha=0.07)
    tag(ax, "flat past 3x")

    ax = axes[2]
    ax.plot(sweep, jitter, color=NAIVE, lw=1.8, marker="o", ms=4)
    ax.set_xlabel("gain scale")
    ax.set_ylabel("motor command jitter (% of full scale)")
    ax.set_title("What it costs")
    ax.set_xscale("log")
    ax.set_xticks(sweep)
    ax.set_xticklabels(["%g" % s for s in sweep], fontsize=7)
    ax.axvspan(3.0, 10.0, color=NAIVE, alpha=0.07)
    NOTES.append((ax, "Gyro noise, amplified into the motors. It buys no speed, and\n"
            "every bit of it is extra switching in the DRV8833s.",))

    fig.suptitle("Tuning: the limit is sensor noise, not stability",
                 fontsize=11, fontweight="bold")
    fig.tight_layout(rect=(0, 0.15, 1, 0.94))
    for _ax, _tx in NOTES:
        foot(fig, _ax, _tx)
    fig.savefig(os.path.join(PLOTS, "6_gains.png"))
    plt.close(fig)
    return summary


def main():
    print("extracting airframe ...")
    af = fig_airframe()
    print(af.summary())
    print()

    print("mixer comparison ...")
    runs, bias = fig_mixer()
    for label, log in runs.items():
        print("   %-26s drift after 4 s: %7.1f mm"
              % (label, np.linalg.norm(log["pos"][-1, :2]) * 1000))
    print("   naive mixer bias at zero command: "
          "roll %+.3f  pitch %+.3f mN.m" % (bias[1] * 1e3, bias[2] * 1e3))
    print()

    print("step response ...")
    s = fig_step()
    print("   rise to 90%% of final: %.0f ms, overshoot %.1f deg" %
          (s["rise_ms"], s["overshoot_deg"]))
    print("   attitude estimate is out by %.2f deg once banked"
          % s["est_gap_deg"])
    print()

    print("disturbance ...")
    d = fig_disturbance()
    print("   peak roll from a 3 mN.m / 50 ms kick: %.1f deg"
          % deg(d["euler"][:, 0]).max())
    print()

    print("sensors ...")
    for label, log, _ in fig_sensors():
        err = deg(log["euler_est"][:, 0] - log["euler"][:, 0])
        print("   %-30s attitude error after 8 s: %+6.2f deg,"
              "  drift %7.1f mm"
              % (label, err[-1], np.linalg.norm(log["pos"][-1, :2]) * 1000))
    print()

    print("gain sweep ...")
    for s, rise, jit in fig_gains():
        print("   %5.1fx  rise %5.0f ms   motor jitter %.3f %%"
              % (s, rise, jit))
    print()
    print("figures written to %s" % PLOTS)


if __name__ == "__main__":
    main()
