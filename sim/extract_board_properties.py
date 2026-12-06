"""Extract mass properties from DRONE_v2.kicad_pcb for the flight simulator.

Run this with KiCad's bundled Python, not a normal one:

    %LOCALAPPDATA%\\Programs\\KiCad\\9.0\\bin\\python.exe extract_board_properties.py

It writes board_properties.json, which the simulator reads. That indirection is
deliberate: the sim then needs nothing but numpy, so anyone can run it without
installing KiCad.

What it actually computes
-------------------------
The FR4 outline is treated as a uniform thin plate and its second moments of
area are integrated over the real polygon -- NOT lumped at the centroid, which
would wrongly give 17 g of the 22 g airframe zero rotational inertia.
Components are point masses at their placed positions. Motors are point masses
at the arm tips.

The component masses are estimates. Every one is tagged below with how it was
arrived at, because the centre-of-gravity result is only as good as these are,
and U1 dominates: it is 14% of the dry mass and sits 14 mm off centre.
"""
import json
import math
import os

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOARD = os.path.join(ROOT, "DRONE_v2.kicad_pcb")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "board_properties.json")

# --------------------------------------------------------------- assumptions
FR4_THICKNESS_MM = 1.6
FR4_DENSITY = 1.85e-3          # g/mm^3, typical FR4
COPPER_THICKNESS_MM = 0.035    # 1 oz
COPPER_DENSITY = 8.96e-3       # g/mm^3

# Component masses in grams. Sources:
#   U1   weighed class: ESP32-WROOM-32 module, PCB + shield + parts
#   U2-7 package mass from body volume x ~1.9 g/cm3 moulding compound
#   J1/J2 connector datasheet / typical vendor figures
#   passives 0805 ceramic ~4 mg, 0805 thick-film resistor ~3 mg
COMPONENT_MASS_G = {
    "U1": 3.10,    # ESP32-WROOM-32 -- by far the heaviest single part
    "U2": 0.03,    # MPU-6050, QFN-24 4x4
    "U3": 0.08,    # MCP1826S, SOT-223
    "U4": 0.06, "U5": 0.06, "U6": 0.06, "U7": 0.06,   # DRV8833PW, TSSOP-16
    "J1": 0.35,    # JST-PH 2-pin
    "J2": 0.55,    # 1x04 2.54 mm header
    "SW1": 0.09, "SW2": 0.09,                          # tactile
    "F1": 0.02,    # 1812 polyfuse
}
DEFAULT_MASS_G = {"C": 0.004, "R": 0.003, "D": 0.004}
FALLBACK_MASS_G = 0.02

# Motor + propeller mass at each arm tip. 716-class coreless is the design
# intent; 8520 is the heavier alternative that also forces an F1 change.
MOTOR_OPTIONS_G = {"716": 1.7, "8520": 2.5}

# Reference designator prefixes that carry no mass of their own.
SKIP_PREFIXES = ("MH",)        # mounting holes
MOTOR_PADS = ("J3", "J4", "J5", "J6")


def polygon_area_and_moments(verts):
    """Area, centroid and second moments of area of a simple polygon.

    Returns (area, cx, cy, Ixx, Iyy, Ixy) with the second moments taken about
    the centroid. Standard shoelace-derived formulas.
    """
    a = cx = cy = 0.0
    for i in range(len(verts)):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % len(verts)]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    cx /= (6.0 * a)
    cy /= (6.0 * a)

    ixx = iyy = ixy = 0.0
    for i in range(len(verts)):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % len(verts)]
        cross = x0 * y1 - x1 * y0
        ixx += cross * (y0 * y0 + y0 * y1 + y1 * y1)
        iyy += cross * (x0 * x0 + x0 * x1 + x1 * x1)
        ixy += cross * (x0 * y1 + 2.0 * x0 * y0 + 2.0 * x1 * y1 + x1 * y0)
    ixx /= 12.0
    iyy /= 12.0
    ixy /= 24.0

    # parallel axis, back to the centroid
    ixx -= a * cy * cy
    iyy -= a * cx * cx
    ixy -= a * cx * cy
    return abs(a), cx, cy, abs(ixx), abs(iyy), ixy


def board_outline(board):
    """Ordered vertex list of the Edge.Cuts outline.

    The segments are stored unordered, so walk them endpoint to endpoint.
    """
    segs = []
    for d in board.GetDrawings():
        if d.GetLayer() != pcbnew.Edge_Cuts:
            continue
        s, e = d.GetStart(), d.GetEnd()
        segs.append(((round(pcbnew.ToMM(s.x), 4), round(pcbnew.ToMM(s.y), 4)),
                     (round(pcbnew.ToMM(e.x), 4), round(pcbnew.ToMM(e.y), 4))))
    if not segs:
        raise SystemExit("no Edge.Cuts segments found")

    verts = [segs[0][0], segs[0][1]]
    used = {0}
    while len(used) < len(segs):
        tail = verts[-1]
        for i, (a, b) in enumerate(segs):
            if i in used:
                continue
            if a == tail:
                verts.append(b)
                used.add(i)
                break
            if b == tail:
                verts.append(a)
                used.add(i)
                break
        else:
            raise SystemExit("outline is not a closed chain near %s" % (tail,))
    if verts[0] == verts[-1]:
        verts.pop()
    return verts


def component_mass(ref):
    if ref in COMPONENT_MASS_G:
        return COMPONENT_MASS_G[ref]
    return DEFAULT_MASS_G.get(ref[0], FALLBACK_MASS_G)


def main():
    bd = pcbnew.LoadBoard(BOARD)
    mm = pcbnew.ToMM

    verts = board_outline(bd)
    area, gx, gy, ixx_a, iyy_a, ixy_a = polygon_area_and_moments(verts)

    # copper area comes from the filled zones, which is where nearly all of it is
    copper_area = 0.0
    for z in bd.Zones():
        if z.GetIsRuleArea():
            continue
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            if z.IsOnLayer(layer):
                # Area() is in internal units squared; 1 mm = 1e6 nm
                copper_area += z.GetFilledPolysList(layer).Area() / 1e12  # mm^2

    m_fr4 = area * FR4_THICKNESS_MM * FR4_DENSITY
    m_copper = copper_area * COPPER_THICKNESS_MM * COPPER_DENSITY
    m_plate = m_fr4 + m_copper

    # The plate's own rotational inertia. Copper is spread roughly like the
    # outline, so scale the FR4 moments by total plate mass over area.
    plate_scale = m_plate / area                       # g/mm^2
    plate_ixx = ixx_a * plate_scale                    # g.mm^2 about centroid
    plate_iyy = iyy_a * plate_scale
    plate_ixy = ixy_a * plate_scale

    parts = []
    for fp in bd.GetFootprints():
        ref = fp.GetReference()
        if ref.startswith(SKIP_PREFIXES) or ref in MOTOR_PADS:
            continue
        p = fp.GetPosition()
        parts.append({"ref": ref, "mass_g": component_mass(ref),
                      "x_mm": round(mm(p.x), 4), "y_mm": round(mm(p.y), 4)})

    # Where the motors actually sit. There is no motor-mount footprint on the
    # board -- J3..J6 are only the solder pads the motor leads land on, a few
    # mm inboard. The motor itself goes on the flat at the end of each arm, so
    # take the midpoint of the four outermost outline edges (the arm-tip
    # chamfers) and attribute the motor mass there.
    edge_mid = []
    for i in range(len(verts)):
        x0, y0 = verts[i]
        x1, y1 = verts[(i + 1) % len(verts)]
        mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        edge_mid.append((math.hypot(mx - gx, my - gy), mx, my))
    edge_mid.sort(reverse=True)
    tips = sorted(edge_mid[:4], key=lambda e: (e[2], e[1]))  # stable ordering

    pad_xy = {}
    for ref in MOTOR_PADS:
        fp = bd.FindFootprintByReference(ref)
        if fp is not None:
            p = fp.GetPosition()
            pad_xy[ref] = (mm(p.x), mm(p.y))

    motor_xy = []
    for _, mx, my in tips:
        # name each tip after the nearest motor solder pad
        ref = min(pad_xy, key=lambda r: math.hypot(pad_xy[r][0] - mx,
                                                   pad_xy[r][1] - my)) \
            if pad_xy else "M%d" % (len(motor_xy) + 1)
        motor_xy.append({"ref": ref, "x_mm": round(mx, 4), "y_mm": round(my, 4),
                         "pad_x_mm": round(pad_xy.get(ref, (mx, my))[0], 4),
                         "pad_y_mm": round(pad_xy.get(ref, (mx, my))[1], 4)})

    data = {
        "source": "DRONE_v2.kicad_pcb",
        "generated_by": "sim/extract_board_properties.py",
        "assumptions": {
            "fr4_thickness_mm": FR4_THICKNESS_MM,
            "fr4_density_g_per_mm3": FR4_DENSITY,
            "copper_thickness_mm": COPPER_THICKNESS_MM,
            "copper_density_g_per_mm3": COPPER_DENSITY,
            "note": ("Component masses are estimates, listed in "
                     "extract_board_properties.py. U1 dominates the result."),
        },
        "outline_mm": verts,
        "outline_area_mm2": round(area, 3),
        "outline_centroid_mm": [round(gx, 4), round(gy, 4)],
        "copper_area_mm2": round(copper_area, 1),
        "plate": {
            "mass_fr4_g": round(m_fr4, 4),
            "mass_copper_g": round(m_copper, 4),
            "Ixx_g_mm2": round(plate_ixx, 3),
            "Iyy_g_mm2": round(plate_iyy, 3),
            "Ixy_g_mm2": round(plate_ixy, 3),
        },
        "components": parts,
        "motor_positions_mm": motor_xy,
        "motor_mass_options_g": MOTOR_OPTIONS_G,
    }

    with open(OUT, "w") as f:
        json.dump(data, f, indent=2)

    m_parts = sum(p["mass_g"] for p in parts)
    print("outline area      %.1f mm2   centroid (%.3f, %.3f)" % (area, gx, gy))
    print("FR4 %.2f g + copper %.2f g + parts %.2f g = %.2f g dry"
          % (m_fr4, m_copper, m_parts, m_plate + m_parts))
    print("plate Ixx %.0f  Iyy %.0f  g.mm2 (about centroid)" % (plate_ixx, plate_iyy))
    print("wrote %s" % OUT)


if __name__ == "__main__":
    main()
