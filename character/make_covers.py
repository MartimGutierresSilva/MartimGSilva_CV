"""Render the four works-section covers (original clay-style 3D stills).

Free tools only: Blender 5.x, headless, Cycles.

  blender -b --python character/make_covers.py -- --out web/public/works/covers
  blender -b --python character/make_covers.py -- --out <dir> --only awards --samples 64

Every shape is generated in this file, so there are no third-party assets to license.
"""
import argparse
import math
import os
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, geometry

SAGE = "#6f906f"
DEEP_SAGE = "#3f5f49"
CREAM = "#efe6cc"
SAND = "#dbd3b5"
INK = "#17191c"
CORAL = "#e5533d"
GOLD = "#e3a63a"
WHITE = "#f7f3e8"

MAX_BYTES = 250_000


# ---------------------------------------------------------------- helpers

def rgb(hexcol):
    c = [int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)


def clay(color, rough=0.42, coat=0.35, bump=0.06, name=None):
    """Soft vinyl/clay: mild subsurface, a thin clear coat and faint surface grain."""
    m = bpy.data.materials.new(name or f"clay{color}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.25
    b.inputs["Subsurface Weight"].default_value = 0.12
    b.inputs["Subsurface Radius"].default_value = (0.08, 0.05, 0.03)
    if bump:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 9.0
        tex.inputs["Detail"].default_value = 5.0
        co = nt.nodes.new("ShaderNodeTexCoord")
        bn = nt.nodes.new("ShaderNodeBump")
        bn.inputs["Strength"].default_value = bump
        bn.inputs["Distance"].default_value = 0.08
        nt.links.new(co.outputs["Object"], tex.inputs["Vector"])
        nt.links.new(tex.outputs["Fac"], bn.inputs["Height"])
        nt.links.new(bn.outputs["Normal"], b.inputs["Normal"])
    return m


def link(ob, mat=None, parent=None, smooth=True):
    if ob.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(ob)
    if mat:
        ob.data.materials.append(mat)
    if parent:
        ob.parent = parent
    if smooth and ob.type == "MESH":
        ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    return ob


def mesh(name, verts, faces, mat, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate()
    me.update()
    return link(bpy.data.objects.new(name, me), mat, parent, smooth)


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    e.rotation_euler = [math.radians(a) for a in rot]
    e.scale = (scale,) * 3
    bpy.context.scene.collection.objects.link(e)
    return e


def box(name, size, loc, mat, bevel=0.05, rot=(0, 0, 0), parent=None):
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
         (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = mesh(name, v, f, mat, parent)
    ob.location = loc
    ob.rotation_euler = [math.radians(a) for a in rot]
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width = min(bevel, min(size) * 0.49)
    md.segments = 6
    md.harden_normals = False
    return ob


def sphere(name, r, loc, mat, parent=None, seg=64):
    v, f = uv_sphere(seg, seg // 2)
    ob = mesh(name, np.array(v) * r, f, mat, parent)
    ob.location = loc
    return ob


def uv_sphere(nu, nv):
    v = [(0, 0, 1)]
    for j in range(1, nv):
        th = math.pi * j / nv
        for i in range(nu):
            ph = 2 * math.pi * i / nu
            v.append((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    v.append((0, 0, -1))
    f = [(0, 1 + i, 1 + (i + 1) % nu) for i in range(nu)]
    for j in range(nv - 2):
        a, b = 1 + j * nu, 1 + (j + 1) * nu
        f += [(a + i, b + i, b + (i + 1) % nu, a + (i + 1) % nu) for i in range(nu)]
    last, a = len(v) - 1, 1 + (nv - 2) * nu
    f += [(last, a + (i + 1) % nu, a + i) for i in range(nu)]
    return v, f


def lathe(name, profile, mat, parent=None, seg=96):
    """Spin an (r, z) profile around Z; the ends are closed when r = 0."""
    v, f, n = [], [], len(profile)
    for i in range(seg):
        a = 2 * math.pi * i / seg
        v += [(r * math.cos(a), r * math.sin(a), z) for r, z in profile]
    for i in range(seg):
        j = (i + 1) % seg
        f += [(i * n + k, j * n + k, j * n + k + 1, i * n + k + 1) for k in range(n - 1)]
    ob = mesh(name, v, f, mat, parent)
    w = ob.modifiers.new("weld", "WELD")
    w.merge_threshold = 1e-4
    return ob


def smooth_profile(pts, n=10):
    """Catmull-Rom through (r, z) points for soft lathe silhouettes."""
    p = [np.array(q, float) for q in pts]
    p = [p[0]] + p + [p[-1]]
    out = []
    for i in range(1, len(p) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            q = 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
            out.append((max(0.0, q[0]), q[1]))
    out.append(tuple(pts[-1]))
    return out


def tube(name, pts, r, mat, parent=None, smooth=True, cyclic=False, radii=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 8
    cu.use_fill_caps = True
    cu.resolution_u = 12
    sp = cu.splines.new("NURBS" if smooth else "POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (*p, 1)
        sp.points[i].radius = radii[i] if radii else 1
    sp.use_cyclic_u = cyclic
    if smooth:
        sp.order_u = min(4, len(pts))
        sp.use_endpoint_u = not cyclic
    return link(bpy.data.objects.new(name, cu), mat, parent)


def prism(name, outline, depth, mat, parent=None, bevel=0.03):
    """Extrude an (x, z) outline along Y with a soft bevel."""
    n = len(outline)
    v = [(x, -depth / 2, z) for x, z in outline] + [(x, depth / 2, z) for x, z in outline]
    f = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    f += [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    ob = mesh(name, v, f, mat, parent)
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width, md.segments, md.limit_method = bevel, 5, "ANGLE"
    return ob


def star(r1, r2, n=5):
    return [((r1 if i % 2 == 0 else r2) * math.sin(math.pi * i / n),
             (r1 if i % 2 == 0 else r2) * math.cos(math.pi * i / n)) for i in range(2 * n)]


# ------------------------------------------------------------------ stage

def stage(cam, target, lens=70):
    """Seamless sage-to-cream sweep, three soft boxes and a camera."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    prof = [(-14, 0), (3.2, 0)]
    prof += [(3.2 + 2.6 * math.sin(a), 2.6 - 2.6 * math.cos(a)) for a in np.linspace(0.08, math.pi / 2, 24)]
    prof += [(5.8, 16)]
    v = [(x, y, z) for y, z in prof for x in (-22, 22)]
    f = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(prof) - 1)]
    m = bpy.data.materials.new("sweep")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = 0.0, 4.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = rgb(SAND)
    ramp.color_ramp.elements[1].color = rgb(SAGE)
    nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], b.inputs["Base Color"])
    mesh("sweep", v, f, m)

    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.85, 0.92, 1.0, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35

    def area(name, loc, size, power, color):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape, ld.size, ld.energy, ld.color = "DISK", size, power, color
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc
        ob.rotation_euler = (Vector((0, 0, 1.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(ob)

    area("key", (-4.5, -5.0, 6.5), 3.5, 620, (1.0, 0.93, 0.85))
    area("fill", (6.0, -4.5, 3.0), 5.0, 170, (0.85, 0.93, 1.0))
    area("rim", (3.8, 3.0, 5.5), 2.0, 330, (1.0, 0.95, 0.88))

    cd = bpy.data.cameras.new("cam")
    cd.lens = lens
    co = bpy.data.objects.new("cam", cd)
    co.location = cam
    co.rotation_euler = (Vector(target) - Vector(cam)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(co)
    sc.camera = co


# ----------------------------------------------------------------- covers

def heart_radius(d):
    """Radial root of the implicit heart surface along unit directions d (n, 3)."""
    x, y, z = d[:, 0], d[:, 1], d[:, 2]
    lo, hi = np.zeros(len(d)), np.full(len(d), 2.0)

    def g(r):
        X, Y, Z = x * r, y * r, z * r
        return (X * X + 2.25 * Y * Y + Z * Z - 1) ** 3 - X * X * Z ** 3 - 0.1125 * Y * Y * Z ** 3

    for _ in range(50):
        mid = (lo + hi) / 2
        inside = g(mid) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    return lo


def research():
    stage(cam=(0.0, -13.2, 2.9), target=(0.02, 0, 1.30), lens=80)
    coral, white, ink = clay(CORAL, 0.35, 0.6), clay(WHITE, 0.4, 0.4), clay(INK, 0.3, 0.6)

    # Heart
    h = empty("heart", (-1.27, 0.1, 1.125), (0, -7, 12), 1.13)
    v, f = uv_sphere(160, 100)
    # poles on Y so the cleft and tip stay clean
    d = np.array(v)[:, [0, 2, 1]] * np.array([1, 1, -1])
    r = heart_radius(d)
    ob = mesh("heart", d * r[:, None], f, coral, h)
    md = ob.modifiers.new("soft", "CORRECTIVE_SMOOTH")
    md.iterations, md.factor, md.use_only_smooth = 12, 0.5, True

    # ECG trace wrapped on the front of the heart
    ecg = [(-1.12, 0), (-0.80, 0), (-0.66, 0.11), (-0.52, 0), (-0.36, 0), (-0.27, -0.13), (-0.10, 0.62),
           (0.08, -0.46), (0.19, 0.0), (0.36, 0), (0.50, 0.17), (0.66, 0), (0.84, 0), (1.12, 0)]
    path = []
    for (x0, z0), (x1, z1) in zip(ecg, ecg[1:]):
        for t in np.linspace(0, 1, 14, endpoint=False):
            path.append((x0 + (x1 - x0) * t, z0 + (z1 - z0) * t + 0.16))
    pts = []
    for x, z in path:
        ys = np.linspace(0.0, 1.0, 400)
        val = (x * x + 2.25 * ys ** 2 + z * z - 1) ** 3 - x * x * z ** 3 - 0.1125 * ys ** 2 * z ** 3
        ins = np.where(val < 0)[0]
        # stop just short of the silhouette so the trace never overhangs the edge
        if len(ins) and ys[ins[-1]] > 0.24:
            pts.append((x, -ys[ins[-1]] - 0.012, z))
    tube("ecg", pts, 0.052, white, h, smooth=False)

    # Eye with retinal vessels creeping round from the back
    e = empty("eye", (1.42, -0.15, 1.12), (0, 0, 0), 1.12)
    m = clay(WHITE, 0.22, 0.9, bump=0, name="eye")
    nt = m.node_tree
    co, vm = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeVectorMath")
    gaze = Vector((-0.24, -1, 0.10)).normalized()
    vm.operation = "DOT_PRODUCT"
    vm.inputs[1].default_value = gaze
    ac = nt.nodes.new("ShaderNodeMath")
    ac.operation = "ARCCOSINE"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    stops = [(0.0, INK), (0.215, INK), (0.225, "#a9c79a"), (0.40, SAGE), (0.475, DEEP_SAGE),
             (0.485, INK), (0.525, INK), (0.54, WHITE)]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], rgb(stops[0][1])
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], rgb(stops[-1][1])
    for p, c in stops[1:-1]:
        cr.elements.new(p).color = rgb(c)
    nrm = nt.nodes.new("ShaderNodeVectorMath")
    nrm.operation = "NORMALIZE"
    nt.links.new(co.outputs["Object"], nrm.inputs[0])
    nt.links.new(nrm.outputs[0], vm.inputs[0])
    nt.links.new(vm.outputs["Value"], ac.inputs[0])
    nt.links.new(ac.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
    sphere("ball", 1.0, (0, 0, 0), m, e, seg=128)

    rnd = random.Random(5)
    q = gaze.to_track_quat("Z", "Y")

    def on_ball(theta, phi, lift=1.004):
        return q @ Vector((math.sin(theta) * math.cos(phi), math.sin(theta) * math.sin(phi), math.cos(theta))) * lift

    def vessel(theta, phi, end, wid, forks=2):
        """Wavy, tapering vessel from behind the ball towards the iris, with side branches."""
        steps, amp, off = 26, rnd.uniform(0.05, 0.09), rnd.uniform(0, 6.28)
        line = []
        for i in range(steps):
            t = i / (steps - 1)
            line.append((theta + (end - theta) * t, phi + amp * math.sin(off + 7.5 * t)))
        tube("vessel", [on_ball(a, b) for a, b in line], wid, coral, e,
             radii=[1 - 0.72 * i / (steps - 1) for i in range(steps)])
        for f in range(forks):
            th, ph = line[int(steps * (0.42 + 0.24 * f))]
            side, reach = (-1) ** f, (0.34, 0.22)[f]
            twig = [on_ball(th - reach * u, ph + side * (0.30 * u ** 0.8 + 0.05 * math.sin(6 * u))) for u in np.linspace(0, 1, 9)]
            tube("twig", twig, wid * 0.6, coral, e, radii=[1 - 0.65 * i / 8 for i in range(9)])

    for k in range(8):
        vessel(2.0, 2 * math.pi * k / 8 + 0.35, 0.74 + 0.13 * (k % 2), 0.030)
    # catch-light
    c = sphere("glint", 0.12, on_ball(0.26, 2.2, 0.985), white, e)
    c.scale = (1, 0.35, 1)

    # little clay pills in front for scale
    box("pill", (0.52, 0.24, 0.24), (0.18, -1.30, 0.125), ink, bevel=0.119, rot=(0, 0, 24))
    sphere("bead", 0.13, (-0.34, -1.42, 0.13), clay(GOLD, 0.35, 0.5))


def journal(name, size, z, rot, cover, pages, parent=None, x=0.0, y=0.0):
    """Closed journal: two covers, a spine and an inset page block."""
    w, d, t = size
    e = empty(name, (x, y, z), (0, 0, rot))
    if parent:
        e.parent = parent
    c = 0.055
    box("bottom", (w, d, c), (0, 0, c / 2), cover, 0.025, parent=e)
    box("top", (w, d, c), (0, 0, t - c / 2), cover, 0.025, parent=e)
    box("spine", (w, 0.09, t), (0, -d / 2 + 0.03, t / 2), cover, 0.044, parent=e)
    box("pages", (w - 0.14, d - 0.16, t - 2 * c + 0.004), (0, 0.02, t / 2), pages, 0.015, parent=e)
    return e


def publications():
    stage(cam=(0.0, -13.2, 3.9), target=(0.06, 0, 1.22), lens=80)
    pages, ink, coral = clay(WHITE, 0.7, 0.0), clay(INK, 0.4, 0.4), clay(CORAL, 0.38, 0.5)
    sage, cream, gold = clay(DEEP_SAGE, 0.4, 0.4), clay(CREAM, 0.45, 0.3), clay(GOLD, 0.38, 0.4)

    s = empty("stack", (-1.02, 0.1, 0), (0, 0, 0))
    layers = [((2.75, 2.0, 0.40), 14, ink), ((2.55, 1.9, 0.32), 3, gold),
              ((2.60, 1.85, 0.46), 188, sage), ((2.25, 1.75, 0.30), 5, coral)]
    z = 0.0
    for i, (size, rot, mat) in enumerate(layers):
        # spines with two raised bands read as "journal" without any lettering
        j = journal(f"j{i}", size, z, rot, mat, pages, s, x=(-0.05, 0.06, -0.02, 0.05)[i])
        band = cream if mat is not cream else ink
        for bx in (-size[0] * 0.36, -size[0] * 0.29):
            box("band", (0.07, 0.03, size[2] * 0.72), (bx, -size[1] / 2 - 0.016, size[2] / 2), band, 0.014, parent=j)
        if i == 2:
            # this one is turned round: its pages face us and the ribbon bookmark hangs out of them
            x0, y0 = -size[0] * 0.27, size[1] / 2
            rib = [(x0, y0 - 0.3, 0.25), (x0, y0 + 0.02, 0.25), (x0, y0 + 0.17, 0.17),
                   (x0, y0 + 0.23, -0.05), (x0 - 0.01, y0 + 0.24, -0.26), (x0 - 0.02, y0 + 0.27, -0.50)]
            ribbon("bookmark", rib, 0.22, 0.026, coral, j, notch=0)
        z += size[2]

    # A paper leaning against the pile: clay bars for lines, plus a small chart
    p = empty("paper", (1.62, -0.30, 0.02), (-11, 0, -14))
    box("sheet", (1.75, 0.07, 2.42), (0, 0, 1.21), pages, 0.034, parent=p)
    yb = -0.05

    def bar(x, zc, w, mat, h=0.085):
        box("bar", (w, 0.05, h), (x + w / 2, yb, zc), mat, 0.024, parent=p)

    bar(-0.64, 2.12, 1.00, ink, 0.15)
    bar(-0.64, 1.90, 0.62, coral, 0.09)
    for i, w in enumerate((1.28, 1.28, 0.95)):
        bar(-0.64, 1.67 - 0.16 * i, w, sage)
    for i, hgt in enumerate((0.28, 0.46, 0.38, 0.66, 0.84)):
        box("col", (0.19, 0.07, hgt), (-0.52 + 0.26 * i, yb - 0.01, 0.20 + hgt / 2),
            (sage, sage, gold, sage, coral)[i], 0.03, parent=p)

    # Reading glasses on top of the pile
    g = empty("glasses", (-1.05, -0.32, z + 0.245), (0, 0, 10))
    for sx in (-1, 1):
        ring = [(sx * 0.33 + 0.235 * math.cos(a), 0, 0.235 * math.sin(a))
                for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)]
        tube("rim", ring, 0.034, ink, g, cyclic=True)
        tube("arm", [(sx * 0.57, 0, 0.05), (sx * 0.60, 0.10, 0.06), (sx * 0.60, 0.55, 0.02), (sx * 0.58, 0.85, -0.14)],
             0.030, ink, g)
    tube("bridge", [(-0.10, 0, 0.05), (-0.05, -0.02, 0.10), (0.05, -0.02, 0.10), (0.10, 0, 0.05)], 0.030, ink, g)


def ribbon(name, path, width, thick, mat, parent=None, axis=(1, 0, 0), notch=0.10):
    """Flat strip following a 3D path; the end gets a swallow-tail notch."""
    p = [Vector(q) for q in path]
    fine = []
    for i in range(len(p) - 1):
        a, b, c, d = p[max(i - 1, 0)], p[i], p[i + 1], p[min(i + 2, len(p) - 1)]
        for t in np.linspace(0, 1, 10, endpoint=False):
            fine.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    fine.append(p[-1])
    ax = Vector(axis).normalized() * width / 2
    v, f = [], []
    for i, q in enumerate(fine):
        mid = q
        if i == len(fine) - 1 and notch:
            mid = q - (fine[-1] - fine[-4]).normalized() * notch
        v += [q - ax, mid, q + ax]
    for i in range(len(fine) - 1):
        f += [(3 * i, 3 * i + 1, 3 * i + 4, 3 * i + 3), (3 * i + 1, 3 * i + 2, 3 * i + 5, 3 * i + 4)]
    ob = mesh(name, v, f, mat, parent)
    md = ob.modifiers.new("solid", "SOLIDIFY")
    md.thickness, md.offset = thick, 0
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method = thick * 0.4, 3, "ANGLE"
    return ob


def awards():
    stage(cam=(0.0, -13.4, 3.0), target=(-0.12, 0, 1.38), lens=78)
    gold, ink, coral = clay(GOLD, 0.28, 0.8), clay(INK, 0.35, 0.6), clay(CORAL, 0.38, 0.5)
    cream, sage = clay(CREAM, 0.4, 0.4), clay(DEEP_SAGE, 0.4, 0.4)

    # Trophy
    t = empty("trophy", (-0.35, 0.25, 0), (0, 0, 0), 1.0)
    lathe("base", smooth_profile([(0, 0), (0.70, 0), (0.78, 0.04), (0.78, 0.36), (0.72, 0.42), (0, 0.42)], 6), ink, t)
    lathe("cup", smooth_profile([(0, 0.40), (0.46, 0.41), (0.48, 0.50), (0.20, 0.64), (0.14, 0.86), (0.22, 1.04),
                                 (0.62, 1.26), (0.92, 1.72), (1.00, 2.30), (1.04, 2.68), (1.10, 2.78), (1.04, 2.86),
                                 (0.95, 2.78), (0.90, 2.30), (0.78, 1.75), (0.40, 1.38), (0, 1.30)], 10), gold, t)
    for s in (-1, 1):
        tube("handle", [(s * 0.96, 0, 2.52), (s * 1.18, 0, 2.62), (s * 1.52, 0, 2.52), (s * 1.56, 0, 2.05),
                        (s * 1.28, 0, 1.62), (s * 0.98, 0, 1.52), (s * 0.74, 0, 1.50)], 0.105, gold, t)
    # the star sits on the bowl's front tangent plane
    st = prism("star", star(0.42, 0.20), 0.16, cream, t, 0.045)
    st.location = (0, -1.00, 2.10)
    st.rotation_euler = (math.radians(8), 0, 0)

    # Medal on a pin-bar ribbon, propped against the trophy
    m = empty("medal", (1.52, -0.72, 0.60), (-14, 0, -12))
    disc = lathe("disc", smooth_profile([(0, -0.07), (0.52, -0.07), (0.58, -0.03), (0.58, 0.03), (0.52, 0.07), (0, 0.07)], 6), coral, m)
    disc.rotation_euler = (math.radians(90), 0, 0)
    ring = [(0.44 * math.cos(a), -0.075, 0.44 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    tube("ring", ring, 0.030, cream, m, cyclic=True)
    ms = prism("mstar", star(0.29, 0.135), 0.08, cream, m, 0.024)
    ms.location = (0, -0.09, 0)
    tube("loop", [(0.09 * math.cos(a), 0, 0.64 + 0.09 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 16, endpoint=False)],
         0.028, gold, m, cyclic=True)
    taper = [(-0.10, 0.70), (0.10, 0.70), (0.33, 0.98), (0.33, 1.52), (-0.33, 1.52), (-0.33, 0.98)]
    prism("drape", taper, 0.07, sage, m, 0.02)
    prism("stripe", [(-0.05, 0.71), (0.05, 0.71), (0.10, 0.98), (0.10, 1.52), (-0.10, 1.52), (-0.10, 0.98)], 0.10, cream, m, 0.015)
    box("pin", (0.80, 0.15, 0.16), (0, 0, 1.55), gold, 0.06, parent=m)

    # Microphone on a little stand
    k = empty("mic", (-2.20, -0.55, 0), (0, 0, 0), 1.05)
    lathe("foot", smooth_profile([(0, 0), (0.42, 0), (0.46, 0.04), (0.40, 0.11), (0, 0.13)], 6), ink, k)
    tube("post", [(0, 0, 0.08), (0, 0, 0.5), (0, 0, 0.80)], 0.045, ink, k, smooth=False)
    a = empty("head", (0, 0, 0.72), (22, 14, 0))
    a.parent = k
    lathe("body", smooth_profile([(0, -0.22), (0.12, -0.21), (0.15, -0.12), (0.22, 0.52), (0.22, 0.60), (0, 0.60)], 6), ink, a)
    lathe("collar", smooth_profile([(0, 0.55), (0.25, 0.55), (0.29, 0.60), (0.29, 0.68), (0.25, 0.73), (0, 0.73)], 5), coral, a)
    head = sphere("grille", 0.335, (0, 0, 0.94), cream, a, seg=48)
    # woven grille from real geometry: a wireframe over the ball
    wire = sphere("wire", 0.338, (0, 0, 0.94), sage, a, seg=28)
    wf = wire.modifiers.new("wf", "WIREFRAME")
    wf.thickness = 0.022
    head.scale = wire.scale = (1, 1, 1.04)

    # confetti
    rnd = random.Random(11)
    cols = [coral, cream, sage, gold]
    for i, (x, y) in enumerate([(-1.30, -1.15), (0.55, -1.35), (-0.45, -1.45), (2.35, -0.95), (2.62, -0.35), (-2.75, 0.75)]):
        if i % 2:
            sphere("dot", 0.085, (x, y, 0.085), cols[i % 4])
        else:
            box("chip", (0.24, 0.11, 0.07), (x, y, 0.036), cols[i % 4], 0.03, rot=(0, 0, rnd.uniform(0, 180)))


# brain side view (facing left): outline of the cerebrum, then cerebellum and stem
BRAIN = [(-1.52, 0.02), (-1.56, 0.46), (-1.34, 0.86), (-0.98, 1.16), (-0.52, 1.34), (-0.02, 1.40), (0.48, 1.33),
         (0.94, 1.12), (1.30, 0.80), (1.50, 0.38), (1.46, -0.06), (1.12, -0.30), (0.62, -0.30), (0.16, -0.38),
         (-0.28, -0.60), (-0.76, -0.62), (-1.12, -0.30)]
INNER = [(-1.06, 0.40), (-0.70, 0.78), (-0.22, 0.92), (0.30, 0.90), (0.78, 0.70), (1.02, 0.28), (0.58, 0.26),
         (0.10, 0.44), (-0.36, 0.38), (-0.72, 0.10), (-0.26, -0.10), (0.24, 0.02)]
CEREBELLUM = [(1.34, -0.62), (1.02, -0.90), (0.62, -0.78)]


def skills():
    stage(cam=(0.0, -13.2, 2.8), target=(0.02, 0, 1.50), lens=80)
    ink, coral, gold = clay(INK, 0.25, 0.8), clay(CORAL, 0.25, 0.8), clay(GOLD, 0.25, 0.8)
    cream, sage = clay(WHITE, 0.25, 0.8), clay(DEEP_SAGE, 0.25, 0.8)
    b = empty("brain", (0, 0, 1.42), (0, 0, -9), 1.12)
    rnd = random.Random(3)

    pts2 = BRAIN + INNER + CEREBELLUM
    nb, ni = len(BRAIN), len(INNER)
    pos = []
    for i, (x, z) in enumerate(pts2):
        # interior nodes bulge towards and away from the viewer to give the graph volume
        y = 0.0 if i < nb else (0.42 * (-1) ** i if i < nb + ni else 0.0)
        pos.append(Vector((x, y + rnd.uniform(-0.05, 0.05), z)))

    edges = {(i, (i + 1) % nb) for i in range(nb)}
    tri = geometry.delaunay_2d_cdt([Vector(p) for p in pts2[:nb + ni]], [], [list(range(nb))], 1, 1e-5)
    for e in tri[1]:
        i, j = sorted((tri[3][e[0]][0], tri[3][e[1]][0]))
        if (i, j) in edges or (j, i) in edges:
            continue
        if (pos[i] - pos[j]).length < 1.05:
            edges.add((i, j))
    c0 = nb + ni
    edges |= {(c0, c0 + 1), (c0 + 1, c0 + 2), (c0, c0 + 2), (c0, 11), (c0 + 2, 12), (c0 + 2, 13)}
    for i, j in edges:
        rim = i < nb and j < nb
        tube("edge", [pos[i], pos[j]], 0.050 if rim else 0.028, ink if rim else cream, b, smooth=False)

    hot = {nb + 1, nb + 7, nb + 4, 5, 0, 9, 14}
    warm = {nb + 9, nb + 3, 2, 7, 12, c0}
    for i, p in enumerate(pos):
        mat = coral if i in hot else gold if i in warm else cream if i % 3 == 0 else sage
        r = 0.145 if i < nb else 0.165 if i < c0 else 0.125
        if i in hot:
            r *= 1.22
        sphere("node", r, p, mat, b, seg=48)

    # brain stem doubles as the stand
    s = empty("stand", (0.32, 0.0, 0), (0, 0, 0))
    lathe("foot", smooth_profile([(0, 0), (0.80, 0), (0.88, 0.05), (0.80, 0.15), (0, 0.18)], 6), ink, s)
    tube("stem", [(0, 0, 0.12), (0.0, 0, 0.35), (-0.03, 0, 0.62), (-0.14, 0, 0.98)], 0.085, ink, s)


COVERS = {"research": research, "publications": publications, "awards": awards, "skills": skills}


# ----------------------------------------------------------------- render

def render(path, samples, width):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    device = "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except TypeError:
            continue
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            sc.cycles.device, device = "GPU", kind
            break
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    sc.render.resolution_x, sc.render.resolution_y = width, width * 2 // 3
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Khronos PBR Neutral"
    sc.render.image_settings.file_format = "JPEG"
    sc.render.filepath = path
    for quality in (90, 84, 78, 70):
        sc.render.image_settings.quality = quality
        if quality == 90:
            bpy.ops.render.render(write_still=True)
        else:
            bpy.data.images["Render Result"].save_render(path)
        if os.path.getsize(path) < MAX_BYTES:
            break
    print(f"COVER {path} {device} q{quality} {os.path.getsize(path)} bytes")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*", choices=list(COVERS), default=list(COVERS))
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--width", type=int, default=1440)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    for name in a.only:
        COVERS[name]()
        render(os.path.join(os.path.abspath(a.out), f"{name}.jpg"), a.samples, a.width)


main()
