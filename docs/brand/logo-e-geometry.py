"""Geometry for the Pyxis logo E options. All marks live in a 64x64 box. CC BY-SA 4.0."""
import math

INK, LIME, COPPER, COPPER_L, SEA, VERD = "#0B2A30", "#F2F4F3", "#A95A26", "#E39B67", "#86D8C7", "#1B6A60"


def f(v):
    s = f"{v:.2f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


def pt(p):
    return f"{f(p[0])} {f(p[1])}"


def poly(points):
    return "M" + " L".join(pt(p) for p in points) + "Z"


def rot(p, c, deg):
    a = math.radians(deg)
    x, y = p[0] - c[0], p[1] - c[1]
    return (c[0] + x * math.cos(a) - y * math.sin(a), c[1] + x * math.sin(a) + y * math.cos(a))


def star4(c, r, waist=0.36, angle=0.0, rx=None):
    """Four-point star (a tiny compass rose). angle in degrees, 0 = north up. rx = east/west radius."""
    rx = r if rx is None else rx
    w = r * waist
    d = w / math.sqrt(2)
    pts = [(0, -r), (d, -d), (rx, 0), (d, d), (0, r), (-d, d), (-rx, 0), (-d, -d)]
    pts = [rot((c[0] + x, c[1] + y), c, angle) for x, y in pts]
    return poly(pts)


# ---------------------------------------------------------------------------------------------
# Real star positions (Hipparcos, via en.wikipedia infoboxes), projected around alpha Pyxidis.
STARS = {
    "alpha": ((8 + 43 / 60 + 35.53756 / 3600) * 15, -(33 + 11 / 60 + 10.9898 / 3600), 3.67),
    "beta": ((8 + 40 / 60 + 6.14 / 3600) * 15, -(35 + 18 / 60 + 30.0 / 3600), 3.954),
    "gamma": ((8 + 50 / 60 + 31.92282 / 3600) * 15, -(27 + 42 / 60 + 35.4421 / 3600), 4.010),
}


def sky_xy():
    """Gnomonic projection around alpha; x grows west (to the right, as on a sky chart), y grows south (down)."""
    ra0, de0 = map(math.radians, STARS["alpha"][:2])
    out = {}
    for k, (ra, de, _) in STARS.items():
        ra, de = math.radians(ra), math.radians(de)
        cosc = math.sin(de0) * math.sin(de) + math.cos(de0) * math.cos(de) * math.cos(ra - ra0)
        xi = math.cos(de) * math.sin(ra - ra0) / cosc
        eta = (math.cos(de0) * math.sin(de) - math.sin(de0) * math.cos(de) * math.cos(ra - ra0)) / cosc
        out[k] = (-math.degrees(xi), -math.degrees(eta))  # east left, north up
    return out


SKY = sky_xy()
BG = (SKY["gamma"][0] - SKY["beta"][0], SKY["gamma"][1] - SKY["beta"][1])
SPAN_DEG = math.hypot(*BG)
TILT = math.degrees(math.atan2(BG[0], -BG[1]))  # degrees from north, negative = leans left


# ---------------------------------------------------------------------------------------------
# E1 · Lacaille's compass: the box (pyxis) with the needle drawn through the real alpha, beta, gamma.
def e1_geometry(centre=(32.0, 33.2), reach=20.0, hw=7.6):
    """A symmetric needle pivoting on alpha, pointing along the real alpha->gamma bearing (16.5 deg west of north).
    gamma sits on the north tip, beta on the south arm at its true distance from alpha (0.39 of alpha->gamma)."""
    ag = (SKY["gamma"][0] - SKY["alpha"][0], SKY["gamma"][1] - SKY["alpha"][1])
    dag = math.hypot(*ag)
    u = (ag[0] / dag, ag[1] / dag)
    ab = (SKY["beta"][0] - SKY["alpha"][0], SKY["beta"][1] - SKY["alpha"][1])
    s = reach / dag
    a = centre
    p = {
        "alpha": a,
        "gamma": (a[0] + u[0] * reach, a[1] + u[1] * reach),
        "beta": (a[0] + ab[0] * s, a[1] + ab[1] * s),
    }
    n = (-u[1], u[0])
    tail = (a[0] - u[0] * reach, a[1] - u[1] * reach)
    left, right = (a[0] - n[0] * hw, a[1] - n[1] * hw), (a[0] + n[0] * hw, a[1] + n[1] * hw)
    ang = math.degrees(math.atan2(u[0], -u[1]))
    return {
        "p": p,
        "angle": ang,
        "box": "M14 5.5 H50 A8.5 8.5 0 0 1 58.5 14 V50 A8.5 8.5 0 0 1 50 58.5 H14 A8.5 8.5 0 0 1 5.5 50 V14 A8.5 8.5 0 0 1 14 5.5Z",
        "north": poly([left, p["gamma"], right]),
        "south": poly([left, tail, right]),
        "gamma_star": star4(p["gamma"], 4.6, 0.36, ang),
        "cuts": star4(a, 4.6, 0.34, ang, rx=3.6) + " " + star4(p["beta"], 3.2, 0.34, ang, rx=2.2),
    }


# ---------------------------------------------------------------------------------------------
# E2 · Ingot compass: the Uluburun oxhide ingot traced from the photo (symmetrised), with a cut-out
# compass rose after the Catalan Atlas (1375).
# Trace in photo pixels (1280px-wide Commons thumbnail): centre (642, 360), half-width 592 px.
# Normalised quadrant: top-edge mid (0, -0.415), leg tip (0.985, -0.52), side mid (0.73, 0).
INGOT_TRACE = {
    "top_mid": (0.0, -0.415),
    "top_c1": (0.45, -0.415),
    "top_c2": (0.80, -0.465),
    "tip_a": (0.925, -0.545),
    "tip_ctrl": (1.005, -0.575),
    "tip_b": (0.985, -0.49),
    "side_c1": (0.80, -0.38),
    "side_c2": (0.73, -0.20),
    "side_mid": (0.73, 0.0),
}


def ingot_path(cx=32.0, cy=32.0, s=28.0):
    T = INGOT_TRACE

    def P(key, sx=1, sy=1):
        x, y = T[key]
        return pt((cx + sx * x * s, cy + sy * y * s))

    d = f"M{P('top_mid')} "
    d += f"C{P('top_c1')} {P('top_c2')} {P('tip_a')} Q{P('tip_ctrl')} {P('tip_b')} "
    d += f"C{P('side_c1')} {P('side_c2')} {P('side_mid')} "
    # lower right quadrant (mirror in y), walking back up the list
    d += f"C{P('side_c2', 1, -1)} {P('side_c1', 1, -1)} {P('tip_b', 1, -1)} Q{P('tip_ctrl', 1, -1)} {P('tip_a', 1, -1)} "
    d += f"C{P('top_c2', 1, -1)} {P('top_c1', 1, -1)} {P('top_mid', 1, -1)} "
    d += f"C{P('top_c1', -1, -1)} {P('top_c2', -1, -1)} {P('tip_a', -1, -1)} Q{P('tip_ctrl', -1, -1)} {P('tip_b', -1, -1)} "
    d += f"C{P('side_c1', -1, -1)} {P('side_c2', -1, -1)} {P('side_mid', -1)} "
    d += f"C{P('side_c2', -1)} {P('side_c1', -1)} {P('tip_b', -1)} Q{P('tip_ctrl', -1)} {P('tip_a', -1)} "
    d += f"C{P('top_c2', -1)} {P('top_c1', -1)} {P('top_mid')}Z"
    return d


def e2_geometry():
    c = (32.0, 32.0)
    # Catalan rose: long cardinal points, north the longest (the pointer), short diagonals.
    card = [(0, -10.0), (1.8, -1.8), (8.4, 0), (1.8, 1.8), (0, 8.0), (-1.8, 1.8), (-8.4, 0), (-1.8, -1.8)]
    rose = poly([(c[0] + x, c[1] + y) for x, y in card])
    diags = []
    for ang in (45, 135, 225, 315):
        tip = rot((c[0], c[1] - 6.4), c, ang)
        l = rot((c[0] - 1.5, c[1] - 1.5), c, ang)
        r = rot((c[0] + 1.5, c[1] - 1.5), c, ang)
        diags.append(poly([c, l, tip, r]))
    return {"ingot": ingot_path(), "rose": rose, "diags": " ".join(diags)}


# ---------------------------------------------------------------------------------------------
# E3 · Compass rose of stars: the Catalan Atlas rose; its north point is the three stars of Pyxis.
def kite(c, ang, length, w):
    tip = rot((c[0], c[1] - length), c, ang)
    l = rot((c[0] - w / math.sqrt(2), c[1] - w / math.sqrt(2)), c, ang)
    r = rot((c[0] + w / math.sqrt(2), c[1] - w / math.sqrt(2)), c, ang)
    return poly([c, l, tip, r])


def e3_geometry(c=(32.0, 35.0)):
    """The Catalan Atlas rose with its north point made of the three stars of Pyxis, in their true order
    (beta, alpha, gamma outward) and brightness (alpha largest). Spacing is evened out so the stars stay apart
    at small sizes; E1 carries the true spacing. beta sits on the ring, like a jewel on the compass card."""
    ring = 13.5
    pos = {"beta": (c[0], c[1] - ring), "alpha": (c[0], c[1] - 20.6), "gamma": (c[0], c[1] - 27.6)}
    stars = " ".join([star4(pos["gamma"], 3.9, 0.42), star4(pos["alpha"], 4.4, 0.42), star4(pos["beta"], 3.4, 0.42)])
    cardinals = " ".join(kite(c, a, 25.0, 5.8) for a in (90, 180, 270))
    diagonals = " ".join(kite(c, a, 14.5, 4.4) for a in (45, 135, 225, 315))
    return {"c": c, "pos": pos, "stars": stars, "cardinals": cardinals, "diagonals": diagonals, "ring_r": ring}


E1, E2, E3 = e1_geometry(), e2_geometry(), e3_geometry()

if __name__ == "__main__":
    print("tilt", TILT, "span", SPAN_DEG)
    print("sky", SKY)
    print("E1 points", E1["p"], E1["angle"])
    print("E3 pos", E3["pos"])
