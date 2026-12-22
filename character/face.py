"""Stylised likeness: reshapes the CC0 base head, paints skin and beard, and grows hair from locks.

Model units: chin at z=0, eyes at z=0.431. x is across (+x = viewer's right), the face looks along -Y.
All proportions were measured by eye from portrait photos, which are not part of the repository.
"""
import math
from concurrent.futures import ThreadPoolExecutor
import bpy, bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

# ---- Colours (sRGB) --------------------------------------------------------
SKIN, BLUSH, LIPS = "#e6b698", "#d9806c", "#c1706a"
HAIR_DARK, HAIR_MID, HAIR_LIGHT = "#2a1d15", "#5b432f", "#98785a"
BROW = "#3a2a20"
IRIS_IN, IRIS_OUT = "#cdb08c", "#a3805d"

# ---- Eyes --------------------------------------------------------------------
EYE_SRC = Vector((0.1062, -0.0268, 0.4311))   # in the base mesh
EYE = Vector((0.111, -0.037, 0.431))          # after sculpting
EYE_SCALE, EYE_R = 0.98, 0.0955 * 0.98
UPPER_LID, LOWER_LID = 11.6, 10.4              # degrees the lids close: more = narrower eyes
LIP_UPPER, LIP_LOWER = 0.029, 0.026            # height of each lip
REST_YAW = 8.5                                # turns each eye outwards so the iris is centred between the lids

HAIR_STYLE = "chunky"                         # "chunky" = animated-film tufts, "strands" = combed natural hair
HEAD_C = Vector((0, 0.13, 0.50))              # centre used for hair directions
EAR_SHRINK, NOSE_THIN = 0.30, 0.37     # 0 = as in the base mesh
PORE_SIZE, PORE_DEPTH = 0.0056, 0.0005   # skin texture: spacing of the pores, and depth (0 = smooth)
# Half the width of the face at each height, chin to cheekbones
FACE_OUTLINE = [(0.03, 0.090), (0.06, 0.120), (0.09, 0.146), (0.12, 0.168), (0.15, 0.185), (0.18, 0.198), (0.21, 0.210), (0.24, 0.221), (0.27, 0.231), (0.30, 0.238)]
FACE_WIDER = 0.055                     # extra width at the cheekbones
AGE = 0.35                             # strength of the lines on the forehead, around the eyes and beside the nose; 0 = none
SKULL_HALF = 0.235
AXIS_Y, TEX, Z0, Z1 = 0.12, 2048, -0.22, 0.80
FRONT = 0.65                                  # 0 = same texture resolution all around the head


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def lin(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# 1. Shape -----------------------------------------------------------------------
def sculpt(P):
    """P: (n, 3) array of base mesh positions -> reshaped positions."""
    x0, y0, z0 = P.T
    ax, f = np.abs(x0), -y0
    sgn = np.where(x0 < 0, -1.0, 1.0)
    head = smooth(-0.06, 0.10, z0)
    x, y, z = x0 * (1 - 0.045 * head), y0.copy(), z0.copy()

    # Cartoon proportions: wide skull, lower crown (hair adds the height back)
    x *= 1 + 0.085 * smooth(0.36, 0.60, z0)
    up = z > 0.52
    z[up] = 0.52 + (z[up] - 0.52) * 0.88
    # Small ears, close to the head
    side = np.abs(x)
    ear = smooth(0.205, 0.245, side) * smooth(0.05, 0.09, y0) * smooth(0.40, 0.34, y0) * smooth(0.19, 0.23, z0) * smooth(0.60, 0.55, z0)
    x = np.where(side > 0.225, np.sign(x) * (0.225 + (side - 0.225) * (1 - 0.45 * ear)), x)
    y += (0.14 - y) * EAR_SHRINK * ear
    z += (0.40 - z) * EAR_SHRINK * ear

    # Lower face: shorter lips, longer upper lip area, wider mouth with a slight smile
    w = smooth(0.21, 0.11, ax) * smooth(0.04, 0.12, f) * smooth(-0.04, 0.0, z0)
    knots = [0.0, 0.06, 0.10, 0.145, 0.170, 0.195, 0.220, 0.242, 0.268, 0.314, 0.37, 0.45]
    to = [0.020, 0.071, 0.113, 0.171, 0.184, 0.195, 0.195 + 0.52 * LIP_UPPER, 0.194 + LIP_UPPER, 0.282, 0.321, 0.37, 0.45]
    z = np.where(z0 < 0.45, z * (1 - w) + np.interp(z0, knots, to) * w, z)
    mouth = smooth(0.125, 0.155, z0) * smooth(0.262, 0.245, z0) * smooth(0.13, 0.07, ax) * smooth(0.08, 0.14, f)
    x *= 1 + 0.34 * mouth
    y += 0.017 * mouth
    z += 0.012 * mouth * np.clip(ax / 0.06, 0, 1.3) ** 2
    full = np.exp(-((z - lip_shape(np.abs(x))[0] - 0.5 * LIP_UPPER) / 0.011) ** 2) * smooth(0.080, 0.045, np.abs(x)) * smooth(0.08, 0.14, f)
    y -= 0.007 * full                              # rounder upper lip

    # Triangular lower face: the sides run almost straight from the cheekbones to a narrow chin
    heights, wanted = np.array(FACE_OUTLINE).T
    side = np.abs(x)
    actual = np.array([side[(np.abs(z - h) < 0.014) & (y0 < 0.08)].max() for h in heights])
    now = np.interp(z, heights, actual)
    squeeze = (1 - np.interp(z, heights, wanted) / now) * smooth(-0.03, 0.03, z) * smooth(heights[-1] + 0.02, heights[-1] - 0.02, z)
    x *= 1 - squeeze * smooth(0.35, 0.95, side / now) * smooth(0.28, 0.12, y0) * (1 - ear)

    # A little wider at the cheekbones and temples
    x *= 1 + FACE_WIDER * smooth(0.11, 0.21, np.abs(x)) * smooth(0.66, 0.46, z) * smooth(0.02, 0.10, z)

    # Leaner cheeks between cheekbone and jaw
    x *= 1 - 0.018 * np.exp(-((z - 0.235) / 0.045) ** 2) * smooth(0.12, 0.17, np.abs(x)) * smooth(-0.10, 0.0, f) * (1 - ear)

    # Thin nose: straight narrow bridge, small rounded tip
    nose = smooth(0.125, 0.06, ax) * smooth(0.250, 0.275, z0) * smooth(0.47, 0.40, z0) * smooth(0.12, 0.17, f)
    wings = smooth(0.155, 0.085, ax) * smooth(0.240, 0.268, z0) * smooth(0.390, 0.345, z0) * smooth(0.08, 0.13, f)
    x *= 1 - NOSE_THIN * np.maximum(nose, wings)
    bridge = np.exp(-(x0 / 0.024) ** 2) * smooth(0.33, 0.38, z0) * smooth(0.50, 0.43, z0) * smooth(0.12, 0.16, f)
    y -= 0.014 * bridge
    tip = np.exp(-((x0 / 0.075) ** 2 + ((z0 - 0.310) / 0.050) ** 2) ** 1.5) * smooth(0.13, 0.19, f)
    y -= 0.010 * tip
    z += 0.006 * tip

    # Slim neck
    h = z0 + 0.02 - 0.40 * (y0 - 0.05)
    neck = smooth(0.15, 0.0, h) * smooth(-0.03, 0.08, y0)
    x *= 1 - 0.25 * neck
    y = y + (0.19 - y) * 0.20 * neck

    # Eyes: further apart and smaller; lids slide over the eyeball
    d = np.stack([ax - EYE_SRC.x, y0 - EYE_SRC.y, z0 - EYE_SRC.z], 1)
    dist = np.linalg.norm(d, axis=1)
    we = smooth(0.20, 0.115, dist) * (f > -0.05)
    el, az = np.degrees(np.arctan2(d[:, 2], -d[:, 1])), np.degrees(np.arctan2(d[:, 0], -d[:, 1]))
    corner = np.clip(1 - (az / 46) ** 4, 0, 1)
    turn = np.where(el > 0, -UPPER_LID * smooth(62, 26, el), LOWER_LID * smooth(-55, -26, el)) * corner * (np.abs(el) > 4)
    turn = np.radians(turn * smooth(1.45, 1.15, dist / 0.0955))
    c, s = np.cos(turn), np.sin(turn)
    fy, fz = -d[:, 1], d[:, 2]
    d = np.stack([d[:, 0], -(fy * c - fz * s), fy * s + fz * c], 1) * EYE_SCALE
    tx = sgn * (EYE.x + d[:, 0])
    x, y, z = x * (1 - we) + tx * we, y * (1 - we) + (EYE.y + d[:, 1]) * we, z * (1 - we) + (EYE.z + d[:, 2]) * we
    return np.stack([x, y, z], 1)


def tache_edge(ax):
    """Lower edge of the moustache: just above the upper lip, then down past the corners of the mouth."""
    return lip_shape(ax)[1] - 0.26 * np.clip(ax - 0.083, 0, 1)


def beard_density(x, y, z):
    """0..1 coverage of the short beard, moustache, soul patch and sideburns. Ends at the jawline."""
    ax, f = np.abs(x), -y
    cheek_line = np.interp(ax, [0.0, 0.085, 0.115, 0.15, 0.19, 0.215, 0.24], [0.12, 0.152, 0.212, 0.243, 0.264, 0.274, 0.276])
    cheek_line = np.maximum(cheek_line, np.interp(y, [-0.06, 0.0, 0.03, 0.055, 0.080], [0.12, 0.250, 0.290, 0.36, 0.45]))   # joins the sideburns
    d = smooth(0.040, -0.040, z - cheek_line) * smooth(0.30, 0.20, -f + 0.12)
    d *= 0.60 + 0.40 * smooth(0.23, 0.12, z)                      # fuller on jaw and chin
    d *= jaw_mask(y, z)
    lip_gap = smooth(0.074, 0.050, ax) * smooth(0.112, 0.136, z)  # bare skin around the lips
    d *= 1 - lip_gap
    soul = smooth(0.026, 0.010, ax) * smooth(0.156, 0.146, z) * smooth(0.08, 0.10, z) * (f > 0.1)
    top = 0.258 - 0.50 * np.clip(ax - 0.035, 0, 1)
    tache = smooth(top + 0.008, top - 0.010, z) * smooth(0.000, 0.007, z - tache_edge(ax)) * smooth(0.106, 0.078, ax) * (f > 0.1)
    tache *= 0.55 + 0.45 * smooth(0.004, 0.020, ax)
    corner = np.exp(-(((ax - 0.096) / 0.013) ** 2 + ((z - 0.176) / 0.040) ** 2)) * (f > 0.08)
    burn = smooth(0.016, -0.006, np.abs(y - 0.085) - 0.020) * smooth(0.27, 0.32, z) * smooth(0.56, 0.50, z) * (ax > 0.15)
    return np.clip(np.maximum.reduce([d, 0.85 * soul, 0.92 * tache, 0.65 * corner, 0.60 * burn]), 0, 1)


def jaw_mask(y, z):
    """1 on the face, 0 below the jawline: no beard on the neck."""
    return smooth(-0.002, 0.018, z - jaw_line(y))


def jaw_line(y):
    """Height of the lower edge of the jaw, from the chin back to the ear."""
    return np.interp(y, [-0.20, -0.12, -0.04, 0.04, 0.10, 0.16], [-0.006, 0.008, 0.030, 0.064, 0.110, 0.190])


def brow_centre(s):
    """Height of the brow from its inner (s=0) to its outer end (s=1): nearly straight, dropping at the tail."""
    return 0.500 + 0.009 * np.sin(np.pi * np.minimum(1, s * 0.95) ** 1.2) - 0.010 * smooth(0.70, 1.0, s)


def brow_raise(x):
    """One brow sits slightly higher, for some expression."""
    return 0.007 * smooth(0.03, 0.10, x)


def hairline(x, y, z):
    """0..1: skin covered by the scalp hair."""
    ax = np.abs(x)
    edge = [0.750, 0.740, 0.700, 0.630, 0.565] if HAIR_STYLE == "chunky" else [0.735, 0.720, 0.655, 0.560, 0.50]
    front = np.interp(ax, [0, 0.10, 0.16, 0.20, 0.23], edge)
    line = np.where(y < 0.10, front, np.interp(y, [0.10, 0.13, 0.30, 0.36, 0.5], [0.50, 0.545, 0.50, 0.24, 0.17]))
    return smooth(-0.012, 0.012, z - line)


# 2. Skin and beard texture ----------------------------------------------------------
def unwrap(me):
    """Cylindrical UVs around the head axis (the seam runs down the back, under the hair). The face gets most of the texture."""
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    turn = np.arctan2(co[:, 0], AXIS_Y - co[:, 1])
    u = (turn + FRONT * np.sin(turn)) / (2 * math.pi) + 0.5
    v = np.clip((co[:, 2] - Z0) / (Z1 - Z0), 0.001, 0.999)
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    lay = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        us = [u[i] for i in poly.vertices]
        wrap = max(us) - min(us) > 0.5
        for li, vi in zip(poly.loop_indices, poly.vertices):
            lay.data[li].uv = (u[vi] + (1 if wrap and u[vi] < 0.5 else 0), v[vi])
    return co, u, v


def position_map(me, co, u, v):
    """3D position of the outermost surface at every texel."""
    pos = np.zeros((TEX, TEX, 3), np.float32)
    best = np.full((TEX, TEX), -1.0, np.float32)
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        i = list(t.vertices)
        uu, vv = u[i].copy(), v[i]
        if vv.max() < 0 or vv.min() > 1:
            continue
        if uu.max() - uu.min() > 0.5:
            uu[uu < 0.5] += 1
        px, py = uu * TEX, vv * TEX
        x0, x1 = int(px.min()) - 1, int(px.max()) + 2
        y0, y1 = max(0, int(py.min()) - 1), min(TEX, int(py.max()) + 2)
        den = (py[1] - py[2]) * (px[0] - px[2]) + (px[2] - px[1]) * (py[0] - py[2])
        if abs(den) < 1e-9 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        a = ((py[1] - py[2]) * (gx - px[2]) + (px[2] - px[1]) * (gy - py[2])) / den
        b = ((py[2] - py[0]) * (gx - px[2]) + (px[0] - px[2]) * (gy - py[2])) / den
        c = 1 - a - b
        inside = (a > -0.02) & (b > -0.02) & (c > -0.02)
        p = a[..., None] * co[i[0]] + b[..., None] * co[i[1]] + c[..., None] * co[i[2]]
        r = np.hypot(p[..., 0], p[..., 1] - AXIS_Y)
        ix, iy = np.arange(x0, x1) % TEX, np.arange(y0, y1)
        sub = np.ix_(iy, ix)
        win = inside & (r > best[sub])
        q = pos[sub]
        q[win] = p[win]
        pos[sub] = q
        bs = best[sub]
        bs[win] = r[win]
        best[sub] = bs
    return pos


def blur(a, n):
    """Cheap wrap-around box blur, applied twice."""
    for _ in range(2):
        for axis in (0, 1):
            c = np.cumsum(np.concatenate([a.take(range(-n - 1, 0), axis), a, a.take(range(0, n), axis)], axis), axis)
            a = (c.take(range(2 * n + 1, c.shape[axis]), axis) - c.take(range(0, c.shape[axis] - 2 * n - 1), axis)) / (2 * n + 1)
    return a


def noise(rng, size, stretch=1.0):
    """Smooth noise with features of about `size` model units (stretch > 1 = taller than wide), unit variance."""
    sx, sy = size * TEX * (1 + FRONT) / (2 * math.pi * 0.40), size * stretch * TEX / (Z1 - Z0)
    kx, ky = np.fft.rfftfreq(TEX)[None] * sx, np.fft.fftfreq(TEX)[:, None] * sy
    n = np.fft.irfft2(np.fft.rfft2(rng.normal(0, 1, (TEX, TEX))) * np.exp(-(kx ** 2 + ky ** 2) * 3.2), s=(TEX, TEX))
    return (n - n.mean()) / n.std()


def lip_shape(ax):
    """Height of the line where the lips meet, of the upper lip's border (with the dip in the middle) and of the lower lip's."""
    curve = 0.195 + 0.012 * np.clip(ax / 0.078, 0, 1.2) ** 2
    span = np.clip(1 - (ax / 0.083) ** 2, 0, 1) ** 0.5
    bow = 1 - 0.13 * np.exp(-(ax / 0.009) ** 2) + 0.05 * np.exp(-((ax - 0.021) / 0.012) ** 2)
    return curve, curve + LIP_UPPER * span ** 1.6 * bow, curve - LIP_LOWER * span      # the upper one tapers more


def lip_mask(ax, z, f):
    curve, high, low = lip_shape(ax)
    return smooth(low - 0.002, low + 0.005, z) * smooth(high + 0.002, high - 0.006, z) * (ax < 0.083) * (f > 0.12)


def cells(pos, size, rng):
    """Cellular pattern in 3D, so UV stretching doesn't show -> distances to the nearest and second nearest point."""
    points = rng.random((4096, 3)).astype(np.float32)

    def rows(start):
        q = (pos[start:start + 64] / size).astype(np.float32)
        base = np.floor(q).astype(np.int64)
        near, second = np.full(q.shape[:2], 9, np.float32), np.full(q.shape[:2], 9, np.float32)
        for step in np.ndindex(3, 3, 3):
            c = base + np.array(step) - 1
            pick = ((c[..., 0] * 73856093) ^ (c[..., 1] * 19349663) ^ (c[..., 2] * 83492791)) & 4095
            d = ((c + points[pick] - q) ** 2).sum(-1)
            second = np.minimum(second, np.maximum(near, d))
            near = np.minimum(near, d)
        return np.sqrt(near), np.sqrt(second)

    with ThreadPoolExecutor(4) as pool:
        near, second = zip(*pool.map(rows, range(0, len(pos), 64)))
    return np.concatenate(near), np.concatenate(second)


def skin_relief(pos, rng, lids):
    """Pores, the fine creases between them and lip lines -> (normal map, pore mask, roughness)."""
    x, y, z = (pos[..., i].astype(float) for i in range(3))
    ax, f = np.abs(x), -y
    lips = lip_mask(ax, z, f)
    spot = lambda cx, cz, rx, rz: np.exp(-(((ax - cx) / rx) ** 2 + ((z - cz) / rz) ** 2)) * smooth(0.02, 0.10, f)
    oily = np.clip(spot(0, 0.33, 0.07, 0.09) + 0.8 * spot(0, 0.60, 0.16, 0.09) + 0.5 * spot(0, 0.09, 0.07, 0.05), 0, 1)     # nose, forehead, chin
    amount = np.clip(0.60 + 0.45 * oily + 0.45 * spot(0.12, 0.30, 0.08, 0.07), 0, 1.2) * (1 - lips) * (1 - 0.6 * spot(0.112, 0.431, 0.075, 0.055))
    near, second = cells(pos, PORE_SIZE, rng)
    uneven = np.clip(0.85 + 0.35 * noise(rng, 0.030), 0.25, 1.5)          # some patches have larger pores than others
    pores = smooth(0.46, 0.05, near) * amount * uneven
    creases = smooth(0.30, 0.0, second - near) * amount
    height = -PORE_DEPTH * (pores + 0.45 * creases) + 0.00010 * noise(rng, 0.014) * (1 - lips)
    height += 0.00055 * noise(rng, 0.0050, 7) * lips
    crease, under, _ = lid_lines(ax, z, f, lids)
    height -= 0.0016 * crease + 0.0007 * under + 0.0015 * age_lines(ax, z, f, lids)
    slope = []
    for axis in (1, 0):
        span = np.linalg.norm(np.roll(pos, -1, axis) - np.roll(pos, 1, axis), axis=-1)       # model units across two texels
        slope.append((np.roll(height, -1, axis) - np.roll(height, 1, axis)) / np.clip(span, 0.0008, 0.006))
    n = np.stack([-slope[0], -slope[1], np.ones_like(height)], -1)
    rough = np.clip(0.62 - 0.16 * oily + 0.30 * lips + 0.25 * pores, 0.4, 1)[::2, ::2]
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5, np.clip(pores + 0.30 * creases, 0, 1), np.repeat(rough[..., None], 3, -1)


def paint(pos, rng, pores, lids):
    x, y, z = (pos[..., i].astype(float) for i in range(3))
    ax, f = np.abs(x), -y
    img = np.ones((TEX, TEX, 3)) * rgb(SKIN)

    def tint(mask, colour, amount):
        nonlocal img
        m = np.clip(mask * amount, 0, 1)[..., None]
        img = img * (1 - m) + rgb(colour) * m

    def blob(cx, cz, rx, rz):
        return np.exp(-(((ax - cx) / rx) ** 2 + ((z - cz) / rz) ** 2)) * (f > 0.0)

    # Uneven skin tone: warm and pale patches of different sizes
    tint(np.clip(noise(rng, 0.045), 0, 2) / 2, "#d58f78", 0.22)
    tint(np.clip(noise(rng, 0.060), 0, 2) / 2, "#f0cbae", 0.30)
    img *= (1 + 0.018 * noise(rng, 0.010) + 0.012 * noise(rng, 0.004))[..., None]
    tint(blob(0.140, 0.300, 0.070, 0.055), BLUSH, 0.40)                   # cheeks
    tint(blob(0.0, 0.312, 0.045, 0.035) * (f > 0.17), BLUSH, 0.46)        # nose tip
    tint(blob(0.0, 0.62, 0.20, 0.07), "#ecc7ad", 0.35)                    # forehead
    tint(blob(0.113, 0.388, 0.05, 0.014), "#c08a80", 0.38)                # under the eyes
    tint(blob(0.113, 0.468, 0.055, 0.014), "#b9806f", 0.35)               # upper lids
    tint(((y > 0.10) & (y < 0.33) & (ax > 0.205) & (z > 0.22) & (z < 0.52)).astype(float), BLUSH, 0.55)  # ears
    for mx, mz, r in ((0.128, 0.360, 0.0032), (0.050, 0.352, 0.0024), (-0.118, 0.361, 0.0026), (0.155, 0.300, 0.0024), (-0.146, 0.318, 0.0020)):
        tint(np.exp(-(((x - mx) / r) ** 2 + ((z - mz) / r) ** 2) ** 2) * (f > 0), "#6b4030", 0.75)       # moles

    crease, under, edge = lid_lines(ax, z, f, lids)
    tint(crease, "#7d4636", 0.62)
    tint(under, "#a8685a", 0.33)
    tint(age_lines(ax, z, f, lids), "#9c604c", 0.42)
    tint(np.exp(-np.clip(jaw_line(y) - z, 0, 1) / 0.035) * (z < jaw_line(y)) * smooth(0.17, 0.10, y), "#a87257", 0.22)      # shadow under the jaw
    tint(blob(0.190, 0.245, 0.035, 0.045), "#b57f68", 0.18)               # leaner cheeks
    tint(edge, "#c4766a", 0.55)

    # Light freckles across the nose and cheeks, and slightly darker pores
    for _ in range(55):
        fx, fz, fr = rng.normal(0, 0.085), rng.normal(0.335, 0.030), rng.uniform(0.0014, 0.0028)
        i0, i1 = (int((fz + q * 0.008 - Z0) / (Z1 - Z0) * TEX) for q in (-1, 1))
        near = np.exp(-(((x[i0:i1] - fx) / fr) ** 2 + ((z[i0:i1] - fz) / fr) ** 2)) * (f[i0:i1] > 0.05)
        m = (near * rng.uniform(0.15, 0.40))[..., None]
        img[i0:i1] = img[i0:i1] * (1 - m) + rgb("#a8694c") * m
    tint(pores, "#a05f49", 0.20)

    # Lips: painted to the sculpted outline, darker where they meet
    curve = lip_shape(ax)[0]
    tint(lip_mask(ax, z, f), LIPS, 0.74)
    tint(np.exp(-((z - curve) / 0.0035) ** 2) * (ax < 0.083) * (f > 0.1), "#7c4038", 0.75)

    # Soft shadow under the brow hairs
    s_ = np.clip((ax - 0.042) / 0.140, 0, 1)
    under = np.exp(-(((z - brow_centre(s_) - brow_raise(x)) / (0.0150 * (1 - 0.55 * s_ ** 1.6))) ** 4)) * smooth(0.034, 0.050, ax) * smooth(0.192, 0.176, ax) * (f > 0)
    tint(under, BROW, 0.72)

    d = beard_density(x, y, z)
    scalp = hairline(x, y, z) * (z > 0)
    shade = blur(rng.normal(0, 1, (TEX, TEX)), 5)
    tint(np.clip(d * (1 + 0.2 * shade / shade.std()), 0, 1), "#6e4c3a", 0.74)        # shadow under the beard hairs
    tint(scalp, HAIR_DARK, 0.95)
    return np.clip(img, 0, 1)


def to_image(name, arr):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=arr.shape[2] == 4)
    out = np.ones((h, w, 4), np.float32)
    out[..., :arr.shape[2]] = arr
    im.pixels.foreach_set(out.ravel())
    im.pack()
    return im


# 3. Hair --------------------------------------------------------------------------------
def strand_maps(rng, w=1024, h=512):
    """Colour and normal map of combed hair: u runs across the strands, v from root to tip."""
    height = np.zeros((h, w))
    for across, amount in ((22, 0.50), (7, 0.32), (2, 0.20)):
        n = rng.normal(0, 1, (h, w))
        k = np.fft.fftfreq(w)[None] * across, np.fft.fftfreq(h)[:, None] * 260
        n = np.real(np.fft.ifft2(np.fft.fft2(n) * np.exp(-(k[0] ** 2 + k[1] ** 2) * 4)))
        height += amount * n / n.std()
    v = np.linspace(0, 1, h)[:, None]
    soft = 0.55 if HAIR_STYLE == "chunky" else 1.0        # sculpted tufts need quieter strands
    height *= soft
    g = np.clip(0.40 + 0.17 * height + 0.24 * (v - 0.4) - 0.30 * smooth(0.18, 0.0, v), 0, 1)[..., None]
    lo, md, hi = rgb(HAIR_DARK), rgb(HAIR_MID), rgb(HAIR_LIGHT)
    col = np.where(g < 0.5, lo + (md - lo) * g * 2, md + (hi - md) * (g * 2 - 1))
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.55
    nrm = np.stack([-dx, np.zeros_like(dx), np.ones_like(dx)], -1)
    return col, nrm / np.linalg.norm(nrm, axis=-1, keepdims=True) * 0.5 + 0.5


class Locks:
    """Collects tapered tufts of hair into one mesh, textured with strand_maps."""

    def __init__(self, bvh, rng):
        self.bvh, self.rng = bvh, rng
        self.v, self.f, self.uv = [], [], []

    def surface(self, az, el, lift):
        a, e = math.radians(az), math.radians(el)
        d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
        hit = self.bvh.ray_cast(HEAD_C + d * 1.2, -d)[0]
        p = hit if hit else HEAD_C + d * 0.25
        p.x = max(-SKULL_HALF, min(SKULL_HALF, p.x))      # ignore the ears, so hair lies flat over them
        return p + d * lift

    def add(self, keys, width, thick, segs=20, sides=14, taper=0.75, rough=0.13, root=0.6):
        rng = self.rng
        if width < 0.03:                       # thin locks need fewer polygons
            segs, sides = 14, 3 if width < 0.003 else 8
        k = np.array([tuple(self.surface(*q)) for q in keys], float)
        k = np.vstack([2 * k[0] - k[1], k, 2 * k[-1] - k[-2]])
        t = np.linspace(0, len(k) - 3 - 1e-6, segs)
        i, r = t.astype(int), (t % 1)[:, None]
        p0, p1, p2, p3 = k[i], k[i + 1], k[i + 2], k[i + 3]
        path = 0.5 * (2 * p1 + (p2 - p0) * r + (2 * p0 - 5 * p1 + 4 * p2 - p3) * r ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * r ** 3)
        tan = np.gradient(path, axis=0)
        tan /= np.linalg.norm(tan, axis=1)[:, None]
        out = path - np.array(HEAD_C)
        out -= (out * tan).sum(1)[:, None] * tan
        out /= np.linalg.norm(out, axis=1)[:, None]
        side = np.cross(tan, out)
        s = np.linspace(0, 1, segs)
        prof = np.minimum(1, root + s * 2.0) * np.clip(1 - s ** 3.0, 0, 1) ** taper
        base, u0, du = len(self.v), rng.random(), 0.10 + width * 2.6
        waves = [(n, rng.uniform(0, 6.28), rng.normal(0, 1.2)) for n in (2, 3, 5)]
        for a in range(segs):
            for b in range(sides + 1):
                ang = -math.pi / 2 + 2 * math.pi * b / sides       # the seam is on the underside
                rid = 1 + rough * sum(math.cos(n * ang + ph + tw * s[a]) for n, ph, tw in waves)
                self.v.append(path[a] + side[a] * math.cos(ang) * width * prof[a] * rid + out[a] * math.sin(ang) * thick * prof[a] * rid)
                self.uv.append((u0 + du * b / sides, s[a] * 0.96 + 0.02))
        n = sides + 1
        for a in range(segs - 1):
            for b in range(sides):
                self.f.append((base + a * n + b, base + a * n + b + 1, base + (a + 1) * n + b + 1, base + (a + 1) * n + b))

    def build(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(p) for p in self.v], [], self.f)
        lay = me.uv_layers.new(name="UVMap")
        for lp in me.loops:
            lay.data[lp.index].uv = self.uv[lp.vertex_index]
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        return me


def grow_hair(bvh, rng):
    return (grow_hair_chunky if HAIR_STYLE == "chunky" else grow_hair_strands)(bvh, rng)


def grow_hair_chunky(bvh, rng):
    """Animated-film hair: few, thick, sculpted tufts with blunt tips that flick away from the head."""
    L = Locks(bvh, rng)
    J = lambda s: rng.normal(0, s)

    def tuft(keys, w, flat=0.50, taper=0.80, segs=22, root=0.6):
        L.add(keys, w, w * flat, segs=segs, taper=taper, rough=0.055, root=root)

    # Closed layer underneath, so the scalp never shows between the tufts
    for i in range(18):
        a = 104 + 152 * i / 17
        L.add([(a, 82, 0.020), (a, 48, 0.042), (a, 12, 0.030), (a, -20 + J(3), 0.004)], 0.054, 0.020, rough=0.05)
    for sgn in (-1, 1):
        for i in range(9):
            a, s = 58 + 60 * i / 8, i / 8
            L.add([(sgn * (a - 14), 72, 0.020), (sgn * (a - 4), 46, 0.046), (sgn * a, 20, 0.034), (sgn * (a + 4), 0 - 5 * s, 0.010)], 0.042, 0.016, rough=0.05)
        # Along the front hairline, down to the temples
        for a, e in ((3, 34), (11, 33), (19, 30), (27, 25), (35, 19), (43, 13), (51, 8), (59, 4)):
            L.add([(sgn * a * 0.7, 74, 0.030), (sgn * a * 0.85, 56, 0.060), (sgn * a, e + 14, 0.040), (sgn * (a + 1), e - 2, 0.008)], 0.040, 0.014, taper=0.6, rough=0.05)
    for i in range(13):
        a, side = -84 + 168 * i / 12, abs(2 * i / 12 - 1)
        arch = 0.016 - 0.024 * side ** 2                  # rounds the outline
        L.add([(a * 0.75, 134 - 34 * side, 0.022), (a * 0.85, 104 - 16 * side, 0.066 + arch), (a * 0.95 + 4, 76 - 6 * side, 0.078 + arch), (a + 5, 52, 0.070 + 0.5 * arch), (a + 4, 38 + 6 * side, 0.040)], 0.060, 0.024, rough=0.05)

    # Back and sides: big overlapping tufts, tips curling out at uneven heights
    for i in range(12):
        a, long = 110 + 140 * i / 11 + J(2), (i % 2) * 7
        c = 1 if a < 180 else -1                          # curl towards the back, away from the ears
        tuft([(a, 80, 0.034), (a + 3 * c, 50, 0.074), (a + 6 * c, 14, 0.064), (a + 11 * c, -12 - long, 0.040), (a + 17 * c, -23 - long + J(2), 0.048)], 0.064 + J(0.004))
    for sgn in (-1, 1):
        for i in range(6):
            s, long = i / 5, (i % 2) * 6
            a = 54 + 62 * s
            clear = 9 * smooth(16, 6, abs(a + 8 - 100))   # stop above the ear
            tuft([(sgn * (a - 18), 74, 0.036), (sgn * (a - 7), 48, 0.070), (sgn * (a - 1), 24, 0.066), (sgn * (a + 4), float(6 - long * 0.5 + 0.5 * clear), 0.044),
                  (sgn * (a + 10), float(-5 - long - 5 * s + clear + J(1.5)), 0.040 if s > 0.3 else 0.026)], 0.048 + J(0.003))

    # Top: tufts fanning out from the crown. Narrow at the root and equally high, or they pile up into a bump
    for i in range(9):
        s = i / 8
        a, side, up = -80 + 160 * s, abs(2 * s - 1), 0.004 if i % 2 else -0.004
        arch = 0.016 - 0.024 * side ** 2
        tuft([(0, 118, 0.050), (a * 0.85 + 4, 84 - 6 * side, 0.086 + arch), (a * 0.95 + 8, 68 - 4 * side, 0.100 + arch + up),
              (a + 13, 52, 0.102 + 0.6 * arch + up), (a + 17, float(36 + 8 * side + J(2)), 0.080 + up)], 0.068 + J(0.003), flat=0.40, segs=26, root=0.15)

    # Fringe, parted a little to the viewer's right: thick tufts swept to both sides in an S-curve
    for i in range(6):
        s, short = i / 5, (i % 2) * 6
        tuft([(20 - 18 * s, 78, 0.044), (3 - 30 * s, 60, 0.112), (-13 - 38 * s, 40, 0.098), (-25 - 38 * s, 21 - 6 * s + short, 0.058),
              (-37 - 34 * s + J(2), 10 - 9 * s + short, 0.040)], 0.056 - 0.008 * s + J(0.003), flat=0.48)
    for i in range(6):
        s, short = i / 5, (i % 2) * 6
        tuft([(16 + 18 * s, 78, 0.044), (23 + 28 * s, 60, 0.112), (30 + 33 * s, 40, 0.098), (37 + 33 * s, 22 - 7 * s + short, 0.058),
              (46 + 29 * s + J(2), 12 - 11 * s + short, 0.040)], 0.053 - 0.006 * s + J(0.003), flat=0.48)
    # Tufts that fall over the forehead
    for az0, az1, el1, w in ((12, -24, 13, 0.034), (17, -7, 17, 0.030), (20, 9, 20, 0.026), (24, 30, 15, 0.033)):
        tuft([(az0, 74, 0.060), (az0 + (az1 - az0) * 0.25, 56, 0.114), (az0 + (az1 - az0) * 0.65, 37, 0.086), (az1, el1 + 9, 0.044), (az1 + (az1 - az0) * 0.22, el1, 0.028)], w, taper=0.90)

    # A few tufts that break the outline at the back and sides
    for az, el, turn, w in ((150, 60, 14, 0.040), (205, 58, -14, 0.040)):
        tuft([(az * 0.85, el + 22, 0.060), (az * 0.95, el + 8, 0.094), (az + turn * 0.5, el - 7, 0.108), (az + turn, el - 18, 0.118 + J(0.004))], w, flat=0.45, taper=0.90, root=0.15)
    for sgn in (-1, 1):
        for az, el, w in ((76, 30, 0.034), (96, 24, 0.036)):
            tuft([(sgn * (az - 10), el + 26, 0.066), (sgn * az, el + 8, 0.082), (sgn * (az + 7), el - 9, 0.076), (sgn * (az + 14), el - 19 + J(2), 0.078)], w, flat=0.52, taper=0.90)
    return L.build("hair")


def grow_hair_strands(bvh, rng):
    """Big tufts give the shape, thinner ones on top break them up, a few loose strands finish it."""
    L = Locks(bvh, rng)
    J = lambda s: rng.normal(0, s)

    def back(a, w, up):
        L.add([(a + J(3), 82, 0.030 + up), (a + J(2), 48 + J(3), 0.058 + up), (a + J(2), 10 + J(3), 0.044 + up), (a + J(3), -24 + J(4), 0.010)], w, w * 0.42)

    def temple(sgn, s, w, up):
        a = 56 + 64 * s
        L.add([(sgn * (a - 16) + J(3), 72, 0.030 + up), (sgn * (a - 5) + J(2), 46 + J(2), 0.062 + up), (sgn * a + J(2), 20 + J(2), 0.048 + up),
               (sgn * (a + 3) + J(2), 5 + J(2), 0.040 + up + 0.010 * (s > 0.35)), (sgn * (a + 6) + J(2), float(-4 - 6 * smooth(0, 0.4, s) + J(2.5)), 0.030 if s > 0.35 else 0.012)],
              w, w * 0.40)

    # Curtain fringe, parted a little to the viewer's right of the middle
    def fringe_l(s, w, up):
        L.add([(20 - 24 * s + J(2), 76, 0.036 + up), (0 - 32 * s + J(2), 55 + J(2), 0.100 + up), (-13 - 40 * s + J(2), 33 - 3 * s + J(2), 0.074 + up),
               (-24 - 38 * s + J(3), 9 - 9 * s + J(4), 0.014 + 0.008 * s + up * 0.5)], w, w * 0.42, taper=0.85)

    def fringe_r(s, w, up):
        L.add([(18 + 16 * s + J(2), 76, 0.036 + up), (24 + 26 * s + J(2), 55 + J(2), 0.100 + up), (34 + 26 * s + J(2), 33 - 3 * s + J(2), 0.074 + up),
               (42 + 24 * s + J(3), 10 - 10 * s + J(4), 0.014 + 0.008 * s + up * 0.5)], w, w * 0.42, taper=0.85)

    def crown(s, w, up):
        a, side = -84 + 168 * s, abs(2 * s - 1)
        up += 0.034 * (1 - side ** 2) + J(0.004)
        L.add([(a * 0.75 + J(2), 134 - 34 * side + J(3), 0.034 + 0.3 * up), (a * 0.85, 104 - 16 * side, 0.080 + up), (a * 0.95 + 4, 76 - 6 * side, 0.094 + up),
               (a + 5 + J(2), 53 + J(2), 0.092 + up), (a + 4 + J(2), float(29 + 9 * side + J(4)), 0.052 + up)], w, w * 0.42, segs=26, taper=0.9)

    for i in range(20):
        back(104 + 152 * i / 19, 0.052 + J(0.004), 0)
    for sgn in (-1, 1):
        for i in range(10):
            temple(sgn, i / 9, 0.040 + J(0.004), 0)
    for i in range(10):
        fringe_l(i / 9, 0.040 + J(0.005), 0)
    for i in range(11):
        fringe_r(-0.25 + 1.25 * i / 10, 0.040 + J(0.005), 0)
    for i in range(17):
        crown(i / 16, 0.052 + J(0.005), 0)
    for _ in range(26):
        back(104 + 152 * rng.random(), rng.uniform(0.012, 0.024), 0.014)
        temple(rng.choice((-1, 1)), rng.random(), rng.uniform(0.010, 0.020), 0.012)
        crown(rng.random(), rng.uniform(0.012, 0.024), 0.014)
    for _ in range(16):
        fringe_l(rng.random(), rng.uniform(0.010, 0.018), 0.012)
        fringe_r(rng.random(), rng.uniform(0.010, 0.018), 0.012)
    # Short tufts that close the parting
    for az0, az1, el1, w in ((8, 2, 30, 0.030), (14, 11, 26, 0.032), (20, 19, 27, 0.032), (26, 27, 24, 0.030)):
        L.add([(az0, 78, 0.050), (az0 + J(1), 60, 0.092), (az1, 46, 0.080), (az1 + J(2), el1, 0.030)], w, w * 0.45, taper=0.95)
    # Loose tufts over the forehead
    for az0, az1, el1, w in ((10, -18, 7, 0.013), (12, -10, 3, 0.011), (14, 0, 7, 0.009), (18, 22, 8, 0.010), (18, 29, 4, 0.013), (8, -26, 3, 0.014)):
        L.add([(az0, 66, 0.060), (az0 + (az1 - az0) * 0.30 + J(2), 46, 0.080), (az0 + (az1 - az0) * 0.72 + J(2), 29, 0.048), (az1, el1 + J(2), 0.010)], w, w * 0.45, taper=1.0)
    # Flyaways
    for _ in range(70):
        fn = (crown, crown, back, fringe_l, fringe_r)[rng.integers(5)]
        s = rng.random()
        fn(104 + 152 * s if fn is back else s, 0.0014, rng.uniform(0.020, 0.034))
    return L.build("hair")


def sample_surface(me, weight, count, rng):
    """Random points on a mesh, denser where weight (per vertex) is higher -> positions, normals."""
    n = len(me.vertices)
    co, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    me.calc_loop_triangles()
    tri = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("vertices", tri)
    tri = tri.reshape(-1, 3)
    tri = tri[weight[tri].max(1) > 0.02]
    a, b, c = co[tri[:, 0]], co[tri[:, 1]], co[tri[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * weight[tri].mean(1)
    pick = tri[np.searchsorted(np.cumsum(area), rng.random(count) * area.sum())]
    r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], 1)[..., None]
    nor = (no[pick] * w).sum(1)
    return (co[pick] * w).sum(1), nor / np.linalg.norm(nor, axis=1)[:, None]


def short_hairs(name, root, nor, flow, length, width, lift, rng, colours, clumps=0, depth=0.0, fade=None):
    """One tapered, bent hair per root. Shaded with the skin's normals, so many hairs read as one soft surface."""
    n = len(root)
    unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=1), 1e-9)[:, None]
    flow = flow - (flow * nor).sum(1)[:, None] * nor
    d = unit(unit(flow) + nor * lift[:, None])
    root = root + nor * (rng.random(n) * depth - 0.001)[:, None]
    ln = length[:, None]
    tip = root + d * ln - nor * ln * 0.18 * lift[:, None]
    if clumps:
        lead = rng.choice(n, clumps, replace=False)
        near = np.concatenate([np.argmin(((part[:, None] - root[lead][None]) ** 2).sum(-1), 1) for part in np.array_split(root, max(1, n // 1500))])
        gap = np.linalg.norm(root - root[lead][near], axis=1)
        pull = (0.42 * rng.uniform(0.4, 1, n) * (gap < 0.02))[:, None]
        if fade is not None:
            pull *= np.clip(1 - 2.4 * fade, 0, 1)[:, None]      # sparse stubble does not clump
        tip = tip * (1 - pull) + tip[lead][near] * pull
    mid = root * 0.5 + tip * 0.5 + nor * ln * 0.09 * rng.uniform(0.3, 1.3, (n, 1))
    axis = unit(tip - root)
    side = unit(np.cross(axis, nor))
    up = np.cross(side, axis)
    V, N, C = [], [], []
    col = colours[rng.integers(0, len(colours), n)] * rng.uniform(0.8, 1.2, (n, 1))
    if fade is not None:
        col = col * (1 - fade[:, None]) + rgb("#97705a") * fade[:, None]
    for c, w, tone in ((root, 1.0, 0.82), (mid, 0.85, 1.0)):
        for a in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6):
            o = side * math.cos(a) + up * math.sin(a)
            V.append(c + o * (width * w)[:, None])
            N.append(unit(nor * 0.8 + o * 0.45))
            C.append(col * tone)
    V.append(tip), N.append(unit(nor + axis * 0.3)), C.append(col * 1.15)
    V, N, C = (np.stack(q, 1).reshape(-1, 3) for q in (V, N, C))
    pat = np.array([(j, (j + 1) % 3, 3 + (j + 1) % 3) for j in range(3)] + [(j, 3 + (j + 1) % 3, 3 + j) for j in range(3)] + [(3 + j, 3 + (j + 1) % 3, 6) for j in range(3)])
    F = (pat[None] + 7 * np.arange(n)[:, None, None]).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    at = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", np.hstack([lin(np.clip(C, 0, 1)), np.ones((len(C), 1))]).astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(N.tolist())
    return me


def grow_beard(me, rng, covered, count=19500):
    """covered(x, z) -> True where a sticker hides the skin."""
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    w = beard_density(*co.reshape(-1, 3).T)
    cz, cx = co.reshape(-1, 3)[:, 2], np.abs(co.reshape(-1, 3)[:, 0])
    root, nor = sample_surface(me, w ** 1.1 * np.where((cz > 0.196) & (cx < 0.11), 3.6, 1.0), count, rng)
    keep = ~covered(root[:, 0], root[:, 2]) & (jaw_mask(root[:, 1], root[:, 2]) > 0.35)
    root, nor = root[keep], nor[keep]
    x, y, z = root.T
    n, thick = len(x), smooth(0.05, 0.75, beard_density(x, y, z))       # shorter, finer and lighter towards the edges
    ax, tache = np.abs(x), (z > 0.196) & (np.abs(x) < 0.11) & (y < -0.1)
    out = np.where(tache, 1.5 * np.clip(ax / 0.04, 0.1, 1), np.where(z > 0.10, 0.10, -0.25)) * np.sign(x)
    flow = np.stack([out + rng.normal(0, 0.25, n), np.where(z < 0.10, -0.25, 0.10) + rng.normal(0, 0.1, n), -np.ones(n)], 1)
    length = np.where(tache, 0.0135, 0.0125 + 0.021 * smooth(0.20, 0.06, z)) * (0.55 + 0.45 * thick) * rng.uniform(0.65, 1.2, n)
    length *= np.where(tache & (ax < 0.083), 0.60 + 0.40 * smooth(0.003, 0.018, z - tache_edge(ax)), 1)     # short above the lip, so it stays clear
    length *= 1 - 0.40 * smooth(0.05, 0.13, ax) * ~tache                # longest at the chin
    width = np.where(tache, 0.00062, 0.00080) * (0.65 + 0.40 * thick) * rng.uniform(0.75, 1.25, n)
    lift = np.where(tache, 0.65, 1.0) * rng.uniform(0.18, 0.55, n)
    tones = np.array([rgb(c) for c in ("#3a2a20", "#443125", "#4e392b", "#584132", "#64493a", "#72563f")])
    me = short_hairs("beard", root, nor, flow, length, width, lift, rng, tones, clumps=1500, depth=0.004, fade=0.42 * (1 - thick))
    return me


def grow_brows(me, rng, count=1900):
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    x, y, z = co.reshape(-1, 3).T
    near = ((np.abs(x) > 0.02) & (np.abs(x) < 0.21) & (z > 0.44) & (z < 0.56) & (y < 0)).astype(float)
    root, nor = sample_surface(me, near, count * 9, rng)
    s = (np.abs(root[:, 0]) - 0.038) / 0.142
    half = 0.0165 * (1 - 0.58 * np.clip(s, 0, 1) ** 1.7) * smooth(-0.02, 0.10, s)
    off = (root[:, 2] - brow_centre(np.clip(s, 0, 1)) - brow_raise(root[:, 0])) / np.maximum(half, 1e-4)
    keep = (s > 0) & (s < 1) & (np.abs(off) < rng.uniform(0.75, 1.05, len(s)))
    root, nor, s, off = root[keep][:count], nor[keep][:count], s[keep][:count], off[keep][:count]
    up = 0.55 * (1 - s) ** 2 - 0.02 - 0.32 * s ** 2 - 0.35 * off + rng.normal(0, 0.12, len(s))
    flow = np.stack([np.sign(root[:, 0]) * np.cos(up), np.zeros(len(s)), np.sin(up)], 1)
    tones = np.array([rgb(c) for c in ("#20140e", "#2b1c14", BROW, "#4a3324")])
    ln = 0.026 * (1 - 0.25 * s) * rng.uniform(0.75, 1.2, len(s))
    return short_hairs("brows", root, nor, flow, ln, 0.0012 * rng.uniform(0.8, 1.2, len(s)), rng.uniform(0.15, 0.40, len(s)), rng, tones, clumps=160, depth=0.010)


# 4. Eyes ---------------------------------------------------------------------------------------
IRIS_DEG, PUPIL_DEG, EYE_MAP_DEG = 15.0, 5.2, 62.0
EYE_GLOW = 0.20                                # how much the eyes keep their brightness in shadow


def eye_mesh(name):
    """Sphere lathed around the view axis; UVs map angle from the axis to distance from the centre."""
    rings = [0, 5, 10, 15, 20, 25, 30, 38, 48, 62, 80, 100, 125, 150, 180]
    seg, verts, faces = 64, [], []
    for a in rings:
        a = math.radians(a)
        # a slight cornea bulge catches the light
        r = EYE_R * (1 + 0.035 * math.exp(-(math.degrees(a) / 20) ** 2))
        verts += [(r * math.sin(a) * math.cos(t), -r * math.cos(a), r * math.sin(a) * math.sin(t)) for t in (2 * math.pi * k / seg for k in range(seg))]
    for ri in range(len(rings) - 1):
        for k in range(seg):
            a, b = ri * seg + k, ri * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    lay = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        ri, k = divmod(lp.vertex_index, seg)
        rr, t = 0.5 * min(1, rings[ri] / EYE_MAP_DEG), 2 * math.pi * k / seg
        lay.data[lp.index].uv = (0.5 + rr * math.cos(t) * 0.98, 0.5 + rr * math.sin(t) * 0.98)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me


def polar_streaks(rng, ang, t, around, along):
    """Random streaks that run outwards from the pupil. t is 0..1 from the inner to the outer edge."""
    table = rng.normal(0, 1, (around, along))
    a, r = (ang / (2 * math.pi)) % 1 * around, np.clip(t, 0, 0.999) * (along - 1)
    i, j = a.astype(int) % around, r.astype(int)
    p, q = a % 1, r % 1
    k = (i + 1) % around
    return (table[i, j] * (1 - p) + table[k, j] * p) * (1 - q) + (table[i, j + 1] * (1 - p) + table[k, j + 1] * p) * q


def eye_texture(rng, n=1024):
    """Iris, pupil and sclera -> (colour, glow). The glow keeps the white alive in shadow and holds the catchlight."""
    g = (np.arange(n) + 0.5) / n - 0.5
    u, v = np.meshgrid(g, g)
    deg, ang = np.hypot(u, v) * 2 * EYE_MAP_DEG / 0.98, np.arctan2(v, u)

    def mix(img, colour, m):
        return img * (1 - m[..., None]) + rgb(colour) * m[..., None]

    # Sclera: warm white, pinker towards the corners, with faint veins that fade before the iris
    white = mix(np.ones((n, n, 3)) * rgb("#f3ece4"), "#d8988a", 0.42 * smooth(22, 50, deg))
    veins = np.zeros((n, n))
    for _ in range(34):
        a, d, stop = rng.uniform(0, 2 * math.pi), 58.0, rng.uniform(21, 36)
        drift = 0.0
        while d > stop:
            r = 0.5 * d / EYE_MAP_DEG * 0.98
            px, py = int((0.5 + r * math.cos(a)) * n), int((0.5 + r * math.sin(a)) * n)
            veins[py % n, px % n] += (d - stop) / (58 - stop)
            drift = 0.93 * drift + rng.normal(0, 0.0011)
            a, d = a + drift, d - 0.09
    veins = blur(veins, 1)
    white = mix(white, "#bd5148", np.clip(veins / np.percentile(veins[veins > 0], 90), 0, 1) * 0.30)

    # Iris: fibres, a jagged amber ring around the pupil, a few crypts and a soft dark rim
    t = np.clip((deg - PUPIL_DEG) / (IRIS_DEG - PUPIL_DEG), 0, 1)
    fine, broad = polar_streaks(rng, ang, t, 210, 5), polar_streaks(rng, ang, t, 74, 4)
    iris = rgb(IRIS_IN) * (1 - t[..., None]) + rgb(IRIS_OUT) * t[..., None]
    iris = mix(iris, "#ead7b4", np.clip(0.45 * fine + 0.25 * broad, 0, 1) * 0.55)
    iris = mix(iris, "#5d4128", np.clip(-0.45 * fine - 0.30 * broad, 0, 1) * 0.62)
    ring = 0.30 + 0.10 * polar_streaks(rng, ang, t * 0, 60, 2)
    iris = mix(iris, "#a8743c", 0.55 * smooth(ring + 0.10, ring - 0.10, t))
    for _ in range(9):
        a0, t0 = rng.uniform(-math.pi, math.pi), rng.uniform(0.40, 0.70)
        da = np.angle(np.exp(1j * (ang - a0)))
        iris = mix(iris, "#54391f", 0.45 * np.exp(-((da / 0.07) ** 2 + ((t - t0) / 0.13) ** 2)))
    iris = mix(iris, "#33241a", 0.80 * smooth(IRIS_DEG - 3.6, IRIS_DEG - 0.2, deg) ** 1.4)
    iris = mix(iris, "#1a110c", 0.55 * smooth(PUPIL_DEG + 1.3, PUPIL_DEG, deg))
    iris *= (1 + 0.26 * smooth(0.02, -0.10, v) - 0.20 * smooth(0.0, 0.11, v))[..., None]       # light pools at the bottom

    img = mix(white, "#8f7c72", 0.38 * np.exp(-((deg - IRIS_DEG - 0.6) / 1.5) ** 2))
    m = smooth(IRIS_DEG + 0.9, IRIS_DEG - 0.9, deg)[..., None]
    img = img * (1 - m) + iris * m
    img = np.clip(mix(img, "#080606", smooth(PUPIL_DEG + 0.45, PUPIL_DEG - 0.45, deg)), 0, 1)

    # Catchlight: a soft window up and to the right, and a faint bounce opposite
    k = 0.98 / (2 * EYE_MAP_DEG)
    box = lambda cx, cy, w, h: np.exp(-(((u / k - cx) / w) ** 4 + ((v / k - cy) / h) ** 4))
    light = 0.95 * box(4.6, 5.4, 2.0, 2.3) + 0.10 * box(-5.0, -5.6, 2.6, 1.6)
    return img, np.clip(img * EYE_GLOW + light[..., None] * rgb("#fff8ee"), 0, 1)


def eye_opening(bvh):
    """Outline of the gap between the lids -> rows of (across from the eye centre, top, bottom), + is outwards."""
    rows, heights = [], np.linspace(0.060, -0.060, 121)
    for e in np.linspace(-0.080, 0.080, 81):
        gap = []
        for dz in heights:
            q = EYE_R ** 2 - e ** 2 - dz ** 2
            h = bvh.ray_cast(Vector((EYE.x + e, -2, EYE.z + dz)), Vector((0, 1, 0)))[0] if q > 0 else None
            if q > 0 and (h is None or h.y > EYE.y - math.sqrt(q)):
                gap.append(dz)
        if len(gap) > 2:
            rows.append((e, max(gap), min(gap)))
    rows = np.array(rows)
    print(f"eye opening {np.ptp(rows[:, 0]):.3f} x {(rows[:, 1] - rows[:, 2]).max():.3f}, {np.ptp(rows[:, 0]) / (rows[:, 1] - rows[:, 2]).max():.2f} times as wide as tall")
    for _ in range(3):
        rows[1:-1, 1:] = (rows[:-2, 1:] + 2 * rows[1:-1, 1:] + rows[2:, 1:]) / 4
    return rows


def lid_lines(ax, z, f, lids):
    """Masks on the skin around the eyes: (crease above the lid, line under the eye, wet edge of the lids)."""
    e, dz = ax - EYE.x, z - EYE.z
    a, b = lids[0, 0], lids[-1, 0]
    top, low = np.interp(e, lids[:, 0], lids[:, 1]), np.interp(e, lids[:, 0], lids[:, 2])
    s = np.clip((e - a) / (b - a), -0.3, 1.3)
    fold = top + 0.0075 + 0.0065 * np.sin(np.clip(s * 0.9 + 0.12, 0, 1) * math.pi) - 0.05 * np.clip(e - b + 0.012, 0, 1)
    crease = np.exp(-((dz - fold) / 0.0021) ** 2) * smooth(-0.02, 0.16, s) * smooth(1.14, 0.92, s) * (f > -0.04)
    bag = low - 0.0125 - 0.006 * np.sin(np.clip(s, 0, 1) * math.pi)
    under = np.exp(-((dz - bag) / 0.0026) ** 2) * smooth(0.02, 0.22, s) * smooth(0.90, 0.55, s) * (f > -0.04)
    edge = np.maximum(np.exp(-(np.clip(dz - top, 0, 1) / 0.0030) ** 2) * (dz > 0), np.exp(-(np.clip(low - dz, 0, 1) / 0.0036) ** 2) * (dz < 0)) * smooth(-0.10, 0.0, s) * smooth(1.08, 1.0, s) * (f > -0.04)
    return crease, under, edge


def age_lines(ax, z, f, lids):
    """Fine expression lines: forehead, between the brows, outer corners of the eyes, nose to mouth."""
    def stroke(points, width):
        best = np.zeros(ax.shape)
        points = np.array(points, float)
        steps = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        for (a, b, s0, s1) in zip(points, points[1:], steps, steps[1:]):
            d = b - a
            t = np.clip(((ax - a[0]) * d[0] + (z - a[1]) * d[1]) / (d @ d), 0, 1)
            along = (s0 + t * (s1 - s0)) / steps[-1]
            dist = np.hypot(ax - a[0] - t * d[0], z - a[1] - t * d[1])
            best = np.maximum(best, np.exp(-(dist / width) ** 2) * np.sin(math.pi * np.clip(0.06 + 0.90 * along, 0, 1)) ** 0.6)
        return best

    cx, cz = EYE.x + lids[-1, 0], EYE.z + lids[-1, 1:].mean()
    lines = [0.55 * stroke([(0.0, 0.574), (0.05, 0.577), (0.12, 0.571)], 0.0026), 0.45 * stroke([(0.0, 0.604), (0.06, 0.608), (0.11, 0.602)], 0.0026),
             0.45 * stroke([(0.017, 0.468), (0.015, 0.486), (0.019, 0.505)], 0.0024),
             0.60 * stroke([(cx + 0.006, cz + 0.004), (cx + 0.018, cz + 0.010), (cx + 0.030, cz + 0.013)], 0.0019),
             0.60 * stroke([(cx + 0.006, cz - 0.004), (cx + 0.019, cz - 0.006), (cx + 0.031, cz - 0.007)], 0.0019),
             0.45 * stroke([(cx + 0.002, cz - 0.012), (cx + 0.014, cz - 0.019), (cx + 0.025, cz - 0.024)], 0.0019),
             0.95 * stroke([(0.060, 0.300), (0.080, 0.276), (0.097, 0.246), (0.108, 0.214)], 0.0042)]
    return np.maximum.reduce(lines) * (f > -0.10) * AGE


def lid_root(bvh, side, e, dz):
    """Point on the skin at the edge of a lid."""
    h = bvh.ray_cast(Vector(((EYE.x + e) * side, -2, EYE.z + dz)), Vector((0, 1, 0)))[0]
    ball = EYE.y - math.sqrt(max(1e-6, EYE_R ** 2 - e ** 2 - dz ** 2))
    return np.array(((EYE.x + e) * side, min(h.y if h else ball, ball) - 0.0006, EYE.z + dz))


def lash_line(bvh, side, lids):
    """Thin dark line where the upper lashes grow."""
    pts = [lid_root(bvh, side, e, top + 0.0012) for e, top, _ in lids[len(lids) // 7:]]
    for _ in range(6):
        pts = [pts[0]] + [(p + q * 2 + r) / 4 for p, q, r in zip(pts, pts[1:], pts[2:])] + [pts[-1]]
    cu = bpy.data.curves.new(f"lashline{side}", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", 0.0015, 1, 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, (p, q) in enumerate(zip(sp.points, pts)):
        p.co = (*q, 1)
        p.radius = 0.15 + math.sin(math.pi * min(1, 0.06 + 0.86 * i / (len(pts) - 1))) ** 0.7
    return cu


def lashes(bvh, side, lids, rng):
    """Single curved lashes: longer and swept outwards on the upper lid, short and sparse on the lower one."""
    V, F = [], []
    a, b = lids[0, 0], lids[-1, 0]
    for upper, count in ((True, 92), (False, 46)):
        for s in np.sort(rng.uniform(0.10 if upper else 0.22, 0.985, count)):
            e = a + (b - a) * s
            dz = float(np.interp(e, lids[:, 0], lids[:, 1 if upper else 2])) + (0.0010 if upper else -0.0012)
            root = lid_root(bvh, side, e, dz)
            grow = math.sin(math.pi * min(1, 0.18 + 0.62 * s))
            length = (0.0125 if upper else 0.0065) * (0.45 + 0.55 * grow) * rng.uniform(0.70, 1.10)
            sweep = side * ((s - 0.42) * 1.15 + rng.normal(0, 0.10))
            rise = (1.0 if upper else -0.75) * rng.uniform(0.80, 1.15)
            rows = []
            for k in range(5):
                t = k / 4
                rows.append(root + length * np.array((sweep * t, -0.80 * t + 0.22 * t * t, rise * (0.10 * t + 0.72 * t * t))))
            thick = (0.00052 if upper else 0.00034) * rng.uniform(0.8, 1.15)
            base = len(V)
            for k, p in enumerate(rows[:-1]):
                for c in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6):
                    V.append(p + thick * (1 - 0.80 * k / 4) * np.array((math.cos(c), 0.25 * math.sin(c), math.sin(c))))
            V.append(rows[-1])
            for k in range(3):
                F += [(base + k * 3 + j, base + k * 3 + (j + 1) % 3, base + k * 3 + 3 + (j + 1) % 3, base + k * 3 + 3 + j) for j in range(3)]
            F += [(base + 9 + j, base + 9 + (j + 1) % 3, base + 12) for j in range(3)]
    me = bpy.data.meshes.new(f"lashes{side}")
    me.from_pydata([tuple(p) for p in V], [], F)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me


def lid_shade(n=128):
    """RGBA for the film over the eyeball: shadow under the lids, pink inner corner that ends in a point, wet lower edge."""
    g = (np.arange(n) + 0.5) / n
    s, t = np.meshgrid(g, g)
    a = 0.85 * smooth(0.42, 1.0, t) ** 1.2
    for m in (0.30 * smooth(0.16, 0.0, t), 0.30 * smooth(0.20, 0.0, s), 0.42 * smooth(0.84, 1.0, s)):
        a = a + m - a * m
    img = np.ones((n, n, 4)) * np.append(rgb("#2b1a15"), 1)
    img[..., 3] = a
    for colour, m in (("#c9756a", 0.95 * smooth(0.125, 0.070, s)), ("#cf957e", smooth(0.42, 0.54, np.abs(t - 0.47) / np.sqrt(np.clip(s / 0.17, 1e-4, 1))) * smooth(0.17, 0.13, s)), ("#fff3ea", 0.38 * np.exp(-((t - 0.075) / 0.030) ** 2) * smooth(0.10, 0.25, s) * smooth(0.95, 0.75, s))):
        out = m + img[..., 3] * (1 - m)
        img[..., :3] = (rgb(colour) * m[..., None] + img[..., :3] * (img[..., 3] * (1 - m))[..., None]) / np.maximum(out, 1e-6)[..., None]
        img[..., 3] = out
    return img


def lid_film(side, lids, rows=14):
    """Curved patch just in front of the eyeball that fills the gap between the lids. It stays still when the eye turns."""
    lids = np.vstack([lids[0] - (0.0045, 0, 0), lids, lids[-1] + (0.0020, 0, 0)])      # reaches just under the skin at both corners
    verts, uvs, faces, n = [], [], [], len(lids)
    r = EYE_R * 1.042
    for j in range(rows + 1):
        t = j / rows
        for i, (e, top, low) in enumerate(lids):
            dz = low - 0.0015 + (top - low + 0.0030) * t
            verts.append(((EYE.x + e) * side, EYE.y - math.sqrt(max(1e-6, r * r - e * e - dz * dz)), EYE.z + dz))
            uvs.append((i / (n - 1), t))
    for j in range(rows):
        for i in range(n - 1):
            q = (j * n + i, j * n + i + 1, j * n + n + i + 1, j * n + n + i)
            faces.append(q if side > 0 else q[::-1])
    me = bpy.data.meshes.new(f"lid{side}")
    me.from_pydata(verts, [], faces)
    lay = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        lay.data[lp.index].uv = uvs[lp.vertex_index]
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me
