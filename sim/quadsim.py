"""6-DOF quadcopter simulator parameterised by this board's real geometry.

Needs only numpy. Run board_properties.json through extract_board_properties.py
first (that part needs KiCad) -- the JSON is committed, so normally you don't
have to.

Frames
------
World: NED. x north, y east, z DOWN. Gravity is +z.
Body:  origin at the centre of gravity, x forward, y right, z down.

"Forward" is the -y direction in KiCad board coordinates, i.e. the ESP32 end of
the board. That is a convention, not a constraint -- the airframe is square.

Why this exists
---------------
The point is the mixer. A quadcopter controller converts a desired roll, pitch
and yaw torque into four motor commands, and to do that it needs to know where
the motors are relative to the centre of gravity. Nearly every hobby flight
controller assumes they sit on a perfect square. On this board they do not: the
ESP32 module is 3.1 g sitting 14 mm off centre, which drags the CoG with it and
leaves the four arms at four different lengths. NaiveMixer assumes the square.
GeometryMixer uses the numbers out of the KiCad file. Running both is the
experiment.
"""
import json
import os

import numpy as np

G = 9.80665


# --------------------------------------------------------------------- maths
def quat_mul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    ])


def quat_to_matrix(q):
    """Body-to-world rotation matrix."""
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ])


def quat_to_euler(q):
    """roll, pitch, yaw in radians (ZYX convention)."""
    w, x, y, z = q / np.linalg.norm(q)
    roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y))
    s = np.clip(2 * (w * y - z * x), -1.0, 1.0)
    pitch = np.arcsin(s)
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    return np.array([roll, pitch, yaw])


def euler_to_quat(roll, pitch, yaw):
    cr, sr = np.cos(roll / 2), np.sin(roll / 2)
    cp, sp = np.cos(pitch / 2), np.sin(pitch / 2)
    cy, sy = np.cos(yaw / 2), np.sin(yaw / 2)
    return np.array([cr * cp * cy + sr * sp * sy,
                     sr * cp * cy - cr * sp * sy,
                     cr * sp * cy + sr * cp * sy,
                     cr * cp * sy - sr * sp * cy])


# ----------------------------------------------------------------- airframe
class Airframe:
    """Mass, centre of gravity and inertia, derived from the KiCad board."""

    def __init__(self, props, motor_class="716", battery_g=7.5,
                 battery_offset_mm=(0.0, 0.0, 5.0), payload=None):
        self.props = props
        self.motor_class = motor_class
        self.motor_mass_g = props["motor_mass_options_g"][motor_class]

        bcx, bcy = props["outline_centroid_mm"]

        # --- gather every mass as (m_g, body x, y, z in mm, before CoG shift)
        # Provisional body axes are centred on the board centroid; the CoG
        # offset is applied once it is known.
        items = []

        plate_m = props["plate"]["mass_fr4_g"] + props["plate"]["mass_copper_g"]
        items.append(("PLATE", plate_m, 0.0, 0.0, 0.0))

        for c in props["components"]:
            items.append((c["ref"], c["mass_g"],
                          -(c["y_mm"] - bcy), (c["x_mm"] - bcx), 0.0))

        self.motor_body_mm = []
        for m in props["motor_positions_mm"]:
            bx = -(m["y_mm"] - bcy)
            by = (m["x_mm"] - bcx)
            items.append((m["ref"], self.motor_mass_g, bx, by, 0.0))
            self.motor_body_mm.append((m["ref"], bx, by))

        if battery_g > 0:
            items.append(("BATTERY", battery_g, battery_offset_mm[0],
                          battery_offset_mm[1], battery_offset_mm[2]))
        for p in (payload or []):
            items.append(p)

        total_g = sum(i[1] for i in items)
        cx = sum(i[1] * i[2] for i in items) / total_g
        cy = sum(i[1] * i[3] for i in items) / total_g
        cz = sum(i[1] * i[4] for i in items) / total_g

        self.mass = total_g / 1000.0                       # kg
        self.cog_body_mm = np.array([cx, cy, cz])
        # CoG offset expressed back in the board's own axes, for reporting
        self.cog_offset_board_mm = np.array([cy, -cx])     # (dx, dy) in KiCad axes

        # --- inertia tensor about the CoG, kg m^2
        I = np.zeros((3, 3))
        for ref, m_g, x, y, z in items:
            m = m_g / 1000.0
            dx, dy, dz = (x - cx) / 1000.0, (y - cy) / 1000.0, (z - cz) / 1000.0
            I[0, 0] += m * (dy * dy + dz * dz)
            I[1, 1] += m * (dx * dx + dz * dz)
            I[2, 2] += m * (dx * dx + dy * dy)
            I[0, 1] -= m * dx * dy
            I[0, 2] -= m * dx * dz
            I[1, 2] -= m * dy * dz
            if ref == "PLATE":
                # The plate is NOT a point mass. Add its own second moments,
                # converted from board axes: body x is -board y, body y is
                # +board x, so the two swap.
                p = props["plate"]
                I[0, 0] += p["Iyy_g_mm2"] * 1e-9
                I[1, 1] += p["Ixx_g_mm2"] * 1e-9
                I[2, 2] += (p["Ixx_g_mm2"] + p["Iyy_g_mm2"]) * 1e-9
        I[1, 0], I[2, 0], I[2, 1] = I[0, 1], I[0, 2], I[1, 2]
        self.I = I
        self.I_inv = np.linalg.inv(I)

        # --- motor geometry relative to the CoG, metres
        pos, spin = [], []
        # Diagonal pairs spin together. Ordering follows motor_body_mm, which
        # follows J3..J6 in the board file.
        for ref, bx, by in self.motor_body_mm:
            pos.append([(bx - cx) / 1000.0, (by - cy) / 1000.0, -cz / 1000.0])
            spin.append(1.0 if (bx > cx) == (by > cy) else -1.0)
        self.motor_pos = np.array(pos)
        self.motor_spin = np.array(spin)
        self.arm_len = np.linalg.norm(self.motor_pos[:, :2], axis=1)
        self.motor_names = [r for r, _, _ in self.motor_body_mm]

    def summary(self):
        dx, dy = self.cog_offset_board_mm
        L = ["mass            %.2f g  (%s motors)" %
             (self.mass * 1000.0, self.motor_class),
             "CoG offset      dx %+.2f  dy %+.2f mm from the board centre"
             % (dx, dy),
             "inertia         Ixx %.3e  Iyy %.3e  Izz %.3e kg.m2"
             % (self.I[0, 0], self.I[1, 1], self.I[2, 2]),
             "arm lengths     " + "  ".join(
                 "%s %.2f mm" % (n, L_ * 1000.0)
                 for n, L_ in zip(self.motor_names, self.arm_len)),
             "arm spread      %.2f mm between longest and shortest"
             % ((self.arm_len.max() - self.arm_len.min()) * 1000.0)]
        return "\n".join(L)


# -------------------------------------------------------------- propulsion
class Propulsion:
    """Four coreless motors with first-order spin-up and quadratic thrust.

    Defaults are for a 716-class coreless motor on a 55 mm prop at 1S: about
    13 gf of thrust each at full command, which on a ~32 g aircraft is a
    thrust-to-weight near 1.6.
    """

    def __init__(self, thrust_max_gf=16.0, omega_max=3600.0, tau=0.035,
                 torque_ratio=0.010):
        self.T_max = thrust_max_gf * G / 1000.0        # N
        self.omega_max = omega_max
        self.kT = self.T_max / omega_max ** 2
        self.kQ = self.kT * torque_ratio
        self.tau = tau

    def thrust(self, omega):
        return self.kT * omega ** 2

    def drag_torque(self, omega):
        return self.kQ * omega ** 2

    def omega_for_thrust(self, T):
        return np.sqrt(np.maximum(T, 0.0) / self.kT)

    def step(self, omega, cmd, dt):
        target = np.clip(cmd, 0.0, 1.0) * self.omega_max
        alpha = dt / (self.tau + dt)
        return omega + alpha * (target - omega)


# ------------------------------------------------------------------ mixers
class Mixer:
    """Maps desired [thrust, tau_x, tau_y, tau_z] to four motor thrusts."""

    def __init__(self, motor_pos, motor_spin, torque_ratio):
        self.build(motor_pos, motor_spin, torque_ratio)

    def build(self, pos, spin, c):
        n = len(pos)
        A = np.zeros((4, n))
        A[0, :] = 1.0                 # total thrust
        A[1, :] = -pos[:, 1]          # roll  = -sum(y_i * T_i)
        A[2, :] = pos[:, 0]           # pitch = +sum(x_i * T_i)
        A[3, :] = spin * c            # yaw from prop drag reaction
        self.A = A
        self.A_pinv = np.linalg.pinv(A)

    def __call__(self, thrust, torque):
        want = np.array([thrust, torque[0], torque[1], torque[2]])
        return self.A_pinv @ want


class NaiveMixer(Mixer):
    """What a stock flight controller assumes: a perfect square.

    Takes the mean arm length and pretends all four motors sit on it, at 45
    degrees, centred on the geometric middle of the board. This is the
    assumption almost every hobby firmware makes.
    """

    def __init__(self, motor_pos, motor_spin, torque_ratio):
        L = float(np.mean(np.linalg.norm(motor_pos[:, :2], axis=1)))
        ideal = []
        for p in motor_pos:
            sx = 1.0 if p[0] >= 0 else -1.0
            sy = 1.0 if p[1] >= 0 else -1.0
            ideal.append([sx * L / np.sqrt(2.0), sy * L / np.sqrt(2.0), 0.0])
        super().__init__(np.array(ideal), motor_spin, torque_ratio)


class GeometryMixer(Mixer):
    """Uses the actual motor positions relative to the actual CoG."""
    pass


# ------------------------------------------------------------------ sensors
class MPU6050:
    """Noise and bias model from the InvenSense MPU-6000/6050 datasheet.

    Gyro rate noise density 0.005 deg/s/sqrt(Hz); accelerometer noise density
    400 ug/sqrt(Hz). Zero-rate output is specified at +-20 deg/s untrimmed,
    which is enormous -- the default here assumes a crude power-on calibration
    has knocked it down to a couple of deg/s, which is what you actually live
    with.
    """

    def __init__(self, rate_hz=500.0, gyro_bias_dps=(1.5, -0.8, 0.6),
                 accel_bias_mg=(12.0, -8.0, 20.0), seed=0, enabled=True):
        self.rng = np.random.default_rng(seed)
        self.enabled = enabled
        bw = np.sqrt(rate_hz / 2.0)
        self.gyro_sigma = np.deg2rad(0.005 * bw)
        self.accel_sigma = 400e-6 * bw * G
        self.gyro_bias = np.deg2rad(np.array(gyro_bias_dps))
        self.accel_bias = np.array(accel_bias_mg) * 1e-3 * G

    def read_gyro(self, omega_true):
        if not self.enabled:
            return omega_true.copy()
        return (omega_true + self.gyro_bias
                + self.rng.normal(0.0, self.gyro_sigma, 3))

    def read_accel(self, specific_force_body):
        if not self.enabled:
            return specific_force_body.copy()
        return (specific_force_body + self.accel_bias
                + self.rng.normal(0.0, self.accel_sigma, 3))


class ComplementaryFilter:
    """Gyro integration levelled by the accelerometer.

    This is what you would actually run on the ESP32 -- cheap, and good enough
    when the accelerometer is only trusted slowly.
    """

    def __init__(self, tau=10.0):
        # 10 s is deliberately slow. An accelerometer on a free-flying
        # quadcopter cannot tell a bank from a sideways acceleration -- both
        # read as specific force down the body z axis -- so levelling against
        # it hard actively corrupts the estimate during any manoeuvre. Real
        # firmware uses a correspondingly tiny correction gain. The price,
        # visible in the step response, is that the estimate reads a few
        # percent low while banked, so the aircraft really banks slightly
        # further than commanded.
        self.tau = tau
        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = 0.0

    def update(self, gyro, accel, dt):
        self.roll += gyro[0] * dt
        self.pitch += gyro[1] * dt
        self.yaw += gyro[2] * dt
        norm = np.linalg.norm(accel)
        if 0.5 * G < norm < 1.5 * G:
            # accelerometer measures specific force; in steady flight it points
            # along -z body, so tilt falls out of the x and y components
            a = accel / norm
            acc_roll = np.arctan2(-a[1], -a[2])
            acc_pitch = np.arctan2(a[0], np.hypot(a[1], a[2]))
            k = dt / (self.tau + dt)
            self.roll += k * (acc_roll - self.roll)
            self.pitch += k * (acc_pitch - self.pitch)
        return np.array([self.roll, self.pitch, self.yaw])


# --------------------------------------------------------------- controller
class AttitudeController:
    """Cascaded angle -> rate -> angular-acceleration PID.

    The inner loop outputs a demanded angular ACCELERATION in rad/s^2, not a
    torque. The vehicle multiplies by its own inertia tensor to get torque.
    That keeps the gains independent of how heavy the airframe happens to be,
    so the same numbers stay sane when you swap 716 motors for 8520s or add a
    bigger battery -- and it makes the units readable:

        kp_angle  [1/s]    rate demanded per radian of angle error
        kp_rate   [1/s]    angular accel demanded per rad/s of rate error
        ki_rate   [1/s^2]  integral term
        kd_rate   [-]      damping on rate error

    Defaults are tuned for this airframe. gain_scale multiplies the whole
    inner loop, which is how the detuning experiment is driven.
    """

    def __init__(self, kp_angle=(10.0, 10.0, 6.0),
                 kp_rate=(30.0, 30.0, 20.0),
                 ki_rate=(80.0, 80.0, 40.0),
                 kd_rate=(0.45, 0.45, 0.0),
                 rate_limit_dps=400.0, i_limit=8.0, gain_scale=1.0):
        # gain_scale moves BOTH loops together. Scaling only the inner
        # loop barely changes the closed-loop response, because the outer
        # angle loop is what sets the bandwidth.
        self.kp_angle = np.array(kp_angle, dtype=float) * gain_scale
        self.kp_rate = np.array(kp_rate, dtype=float) * gain_scale
        self.ki_rate = np.array(ki_rate, dtype=float) * gain_scale
        self.kd_rate = np.array(kd_rate, dtype=float) * gain_scale
        self.rate_limit = np.deg2rad(rate_limit_dps)
        self.i_limit = i_limit
        self.integral = np.zeros(3)
        self.prev_err = np.zeros(3)

    def reset(self):
        self.integral[:] = 0.0
        self.prev_err[:] = 0.0

    def __call__(self, att_est, rate_meas, att_sp, yaw_rate_sp, dt):
        err_ang = att_sp - att_est
        rate_sp = np.clip(self.kp_angle * err_ang,
                          -self.rate_limit, self.rate_limit)
        rate_sp[2] = yaw_rate_sp

        err = rate_sp - rate_meas
        self.integral = np.clip(self.integral + err * dt,
                                -self.i_limit, self.i_limit)
        deriv = (err - self.prev_err) / dt if dt > 0 else np.zeros(3)
        self.prev_err = err
        return (self.kp_rate * err + self.ki_rate * self.integral
                + self.kd_rate * deriv)


class AltitudeHold:
    """PID on height, so the aircraft actually stays up during an experiment.

    Returns total thrust in newtons. Compensates for tilt: when the airframe
    is banked, the vertical component of thrust is what has to balance weight.
    """

    def __init__(self, kp=6.0, ki=4.0, kd=3.0, i_limit=4.0):
        self.kp, self.ki, self.kd, self.i_limit = kp, ki, kd, i_limit
        self.integral = 0.0

    def __call__(self, quad, z_sp, dt):
        err = z_sp - quad.pos[2]          # NED: down is positive
        self.integral = float(np.clip(self.integral + err * dt,
                                      -self.i_limit, self.i_limit))
        a_cmd = self.kp * err + self.ki * self.integral - self.kd * quad.vel[2]
        R = quat_to_matrix(quad.q)
        tilt = max(R[2, 2], 0.3)          # cos of tilt from vertical
        return quad.af.mass * (G - a_cmd) / tilt


# ---------------------------------------------------------------- the vehicle
class Quadcopter:
    def __init__(self, airframe, propulsion=None, mixer=None, imu=None,
                 estimator=None, controller=None, drag=0.02):
        self.af = airframe
        self.prop = propulsion or Propulsion()
        self.mixer = mixer or GeometryMixer(airframe.motor_pos,
                                            airframe.motor_spin,
                                            self.prop.kQ / self.prop.kT)
        self.imu = imu if imu is not None else MPU6050()
        self.est = estimator or ComplementaryFilter()
        self.ctrl = controller or AttitudeController()
        self.drag = drag
        self.reset()

    def reset(self, pos=(0.0, 0.0, -1.0), att=(0.0, 0.0, 0.0)):
        self.pos = np.array(pos, dtype=float)
        self.vel = np.zeros(3)
        self.q = euler_to_quat(*att)
        self.omega = np.zeros(3)
        # Start at whatever this mixer thinks a zero-torque hover looks like,
        # rather than four equal thrusts. Equal thrusts are NOT trimmed on
        # this airframe -- the arms are different lengths, so they produce a
        # real torque. Trimming through the mixer means a naive-vs-geometry
        # comparison differs only in the mixer, which is the point.
        T_each = self.mixer(self.af.mass * G, np.zeros(3))
        self.motor_omega = self.prop.omega_for_thrust(
            np.clip(T_each, 0.0, self.prop.T_max))
        self.ctrl.reset()
        self.est.roll = att[0]
        self.est.pitch = att[1]
        self.est.yaw = att[2]

    # ---- rigid body
    def derivatives(self, pos, vel, q, omega, motor_omega, ext_force,
                    ext_torque):
        T = self.prop.thrust(motor_omega)
        R = quat_to_matrix(q)

        f_body = np.array([0.0, 0.0, -np.sum(T)])
        f_world = R @ f_body + np.array([0.0, 0.0, self.af.mass * G])
        f_world -= self.drag * vel * np.linalg.norm(vel)
        f_world += ext_force
        acc = f_world / self.af.mass

        tau = np.zeros(3)
        tau[0] = -np.sum(self.af.motor_pos[:, 1] * T)
        tau[1] = np.sum(self.af.motor_pos[:, 0] * T)
        tau[2] = np.sum(self.af.motor_spin * self.prop.drag_torque(motor_omega))
        tau += ext_torque
        omega_dot = self.af.I_inv @ (tau - np.cross(omega, self.af.I @ omega))

        q_dot = 0.5 * quat_mul(q, np.array([0.0, *omega]))
        return vel, acc, q_dot, omega_dot

    def step_physics(self, dt, ext_force, ext_torque):
        s = (self.pos, self.vel, self.q, self.omega)

        def f(state):
            return self.derivatives(*state, self.motor_omega, ext_force,
                                    ext_torque)

        k1 = f(s)
        s2 = tuple(a + 0.5 * dt * b for a, b in zip(s, k1))
        k2 = f(s2)
        s3 = tuple(a + 0.5 * dt * b for a, b in zip(s, k2))
        k3 = f(s3)
        s4 = tuple(a + dt * b for a, b in zip(s, k3))
        k4 = f(s4)

        new = tuple(a + (dt / 6.0) * (b + 2 * c + 2 * d + e)
                    for a, b, c, d, e in zip(s, k1, k2, k3, k4))
        self.pos, self.vel, self.q, self.omega = new
        self.q /= np.linalg.norm(self.q)

    def specific_force_body(self, ext_force=None):
        """What the accelerometer actually feels, in body axes.

        An accelerometer measures proper acceleration -- every force EXCEPT
        gravity, divided by mass. On a free-flying quadcopter that is thrust
        plus aerodynamic drag, and thrust points straight down the body z axis.

        This has a consequence worth stating plainly, because it drives the
        gyro-bias experiment: in a still hover the accelerometer reads almost
        exactly (0, 0, -g) no matter how the aircraft is tilted, so it carries
        almost no tilt information. Only once the vehicle picks up speed does
        drag give the accelerometer a horizontal component it can level
        against. That is why gyro bias is able to walk the attitude estimate
        off before anything corrects it.
        """
        T = np.sum(self.prop.thrust(self.motor_omega))
        R = quat_to_matrix(self.q)
        f_world = R @ np.array([0.0, 0.0, -T])
        f_world -= self.drag * self.vel * np.linalg.norm(self.vel)
        if ext_force is not None:
            f_world = f_world + ext_force
        return R.T @ f_world / self.af.mass


def simulate(quad, duration=4.0, dt=0.001, control_hz=500.0,
             att_sp=None, yaw_rate_sp=None, thrust_cmd=None,
             disturbance=None, log_every=1):
    """Run the loop. Returns a dict of time histories."""
    n = int(round(duration / dt))
    ctrl_every = max(1, int(round((1.0 / control_hz) / dt)))
    ctrl_dt = ctrl_every * dt

    att_sp = att_sp or (lambda t: np.zeros(3))
    yaw_rate_sp = yaw_rate_sp or (lambda t: 0.0)
    disturbance = disturbance or (lambda t: (np.zeros(3), np.zeros(3)))
    if thrust_cmd is None:
        alt = AltitudeHold()
        z_hold = quad.pos[2]

        def thrust_cmd(t, q, _alt=alt, _z=z_hold, _dt=ctrl_dt):
            return _alt(q, _z, _dt)

    log = {k: [] for k in ("t", "pos", "vel", "euler", "euler_est", "omega",
                           "omega_meas", "motor_T", "motor_cmd", "att_sp")}
    cmd = np.full(4, 0.5)
    last_gyro = last_est = np.zeros(3)
    last_sp = np.zeros(3)

    for i in range(n):
        t = i * dt
        fext, text = disturbance(t)
        if i % ctrl_every == 0:
            gyro = quad.imu.read_gyro(quad.omega)
            accel = quad.imu.read_accel(quad.specific_force_body(fext))
            est = quad.est.update(gyro, accel, ctrl_dt)
            sp = att_sp(t)
            # the inner loop asks for an angular acceleration; inertia turns
            # that into the torque the mixer has to produce
            alpha_cmd = quad.ctrl(est, gyro, sp, yaw_rate_sp(t), ctrl_dt)
            torque = quad.af.I @ alpha_cmd
            T_each = quad.mixer(thrust_cmd(t, quad), torque)
            T_each = np.clip(T_each, 0.0, quad.prop.T_max)
            cmd = np.clip(quad.prop.omega_for_thrust(T_each)
                          / quad.prop.omega_max, 0.0, 1.0)
            last_gyro, last_est, last_sp = gyro, est, sp

        quad.motor_omega = quad.prop.step(quad.motor_omega, cmd, dt)
        quad.step_physics(dt, fext, text)

        if i % log_every == 0:
            log["t"].append(t)
            log["pos"].append(quad.pos.copy())
            log["vel"].append(quad.vel.copy())
            log["euler"].append(quat_to_euler(quad.q))
            log["euler_est"].append(last_est.copy())
            log["omega"].append(quad.omega.copy())
            log["omega_meas"].append(last_gyro.copy())
            log["motor_T"].append(quad.prop.thrust(quad.motor_omega))
            log["motor_cmd"].append(cmd.copy())
            log["att_sp"].append(np.array(last_sp))

    return {k: np.array(v) for k, v in log.items()}


def load_properties(path=None):
    path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "board_properties.json")
    with open(path) as f:
        return json.load(f)
