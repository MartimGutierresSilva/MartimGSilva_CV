"""Neck and T-shirt: cartoon proportions (big head, slim neck, narrow shoulders) with simulated cloth folds."""
import math
import bpy, bmesh
import numpy as np
from mathutils import Vector

NECK_CUT = (Vector((0, 0.05, -0.02)), Vector((0, -0.40, 1)).normalized())   # plane that separates head and base body
NECK_Y = 0.185
# height -> half width, half depth, centre y
NECK = np.array([(-0.01, 0.147, 0.134, 0.190), (-0.03, 0.149, 0.132, 0.190), (-0.05, 0.150, 0.130, 0.195), (-0.08, 0.152, 0.120, 0.200),
                 (-0.13, 0.185, 0.116, 0.205), (-0.23, 0.260, 0.130, 0.210)])[::-1]
# torso rings: height, half width, half depth
TORSO = [(-0.03, 0.162, 0.124), (-0.075, 0.230, 0.137), (-0.115, 0.316, 0.150), (-0.17, 0.375, 0.160), (-0.26, 0.375, 0.172),
         (-0.38, 0.345, 0.185), (-0.66, 0.350, 0.190), (-1.10, 0.350, 0.185), (-1.40, 0.350, 0.185)]
TORSO_Y = 0.205
SHOULDER, ELBOW = Vector((0.415, 0.215, -0.245)), Vector((0.540, 0.180, -0.86))
COLLAR = (Vector((0, 0.20, -0.055)), Vector((0, -0.30, 1)).normalized())
SHIRT_BOTTOM = -0.95
CLOTH_FRAMES = 40


def extend_neck(me):
    """Cuts the base body off below the jaw and grows a new neck down into the collar."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=NECK_CUT[0], plane_no=NECK_CUT[1], clear_inner=True)
    loop = [e for e in bm.edges if e.is_boundary and all(abs((v.co - NECK_CUT[0]).dot(NECK_CUT[1])) < 1e-4 for v in e.verts)]
    start = {v: v.co.copy() for e in loop for v in e.verts}
    rings = 9
    for k in range(1, rings + 1):
        t = k / rings
        out = bmesh.ops.extrude_edge_only(bm, edges=loop)["geom"]
        verts = [g for g in out if isinstance(g, bmesh.types.BMVert)]
        moved = {}
        for v in verts:
            old = next(e.other_vert(v) for e in v.link_edges if e.other_vert(v) in start)
            p = start[old]
            a = math.atan2(p.x, -(p.y - NECK_Y))
            z = p.z + (NECK[0][0] - p.z) * t
            rx, ry, cy = (float(np.interp(z, NECK[:, 0], NECK[:, i])) for i in (1, 2, 3))
            b = min(1.0, t / 0.35)
            b = b * b * (3 - 2 * b)
            moved[v] = (p, Vector((p.x * (1 - b) + math.sin(a) * rx * b, p.y * (1 - b) + (cy - math.cos(a) * ry) * b, z)))
        start = {v: p for v, (p, _) in moved.items()}
        for v, (_, q) in moved.items():
            v.co = q
        loop = [g for g in out if isinstance(g, bmesh.types.BMEdge)]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def tube(bm, rings, seg=40):
    """rings: list of (centre, axis_u, axis_v); closed at both ends."""
    loops = [[bm.verts.new(c + u * math.cos(2 * math.pi * i / seg) + v * math.sin(2 * math.pi * i / seg)) for i in range(seg)] for c, u, v in rings]
    for a, b in zip(loops, loops[1:]):
        for i in range(seg):
            bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    bm.faces.new(loops[0][::-1])
    bm.faces.new(loops[-1])


def torso(name, grow, belly, arm0, arm1, voxel, relax):
    """Torso and arms merged into one smooth closed surface."""
    bm = bmesh.new()
    tube(bm, [(Vector((0, TORSO_Y, z)), Vector((rx + grow + belly * min(1, max(0, (-0.21 - z) / 0.4)), 0, 0)),
               Vector((0, ry + grow + belly * min(1, max(0, (-0.21 - z) / 0.4)), 0))) for z, rx, ry in TORSO])
    for s in (-1, 1):
        a, b = (Vector((p.x * s, p.y, p.z)) for p in (SHOULDER, ELBOW))
        d = (b - a).normalized()
        u = d.cross(Vector((0, 1, 0))).normalized()
        v = d.cross(u)
        rings = []
        for t, r in ((-0.20, 0.35), (-0.15, 0.72), (-0.07, 0.94), (0, 1), (0.25, 1), (0.5, 1), (0.75, 1), (1, 1)):
            r *= arm0 + (arm1 - arm0) * max(0, t)
            rings.append((a + (b - a) * t, u * r, v * r))
        tube(bm, rings)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("merge", "REMESH")
    m.mode, m.voxel_size, m.use_smooth_shade = "VOXEL", voxel, True
    m = ob.modifiers.new("relax", "SMOOTH")
    m.factor, m.iterations = 0.5, relax
    freeze(ob)
    return ob


def freeze(ob):
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    ob.modifiers.clear()
    ob.data = me


def make_shirt():
    scene = bpy.context.scene
    dummy = torso("dummy", 0.0, 0.0, 0.092, 0.070, 0.03, 10)
    shirt = torso("shirt", 0.026, 0.030, 0.122, 0.140, 0.018, 34)
    bm = bmesh.new()
    bm.from_mesh(shirt.data)
    for co, no in (COLLAR, (Vector((0, 0, SHIRT_BOTTOM - 0.12)), Vector((0, 0, -1)))):
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=no, clear_outer=True)
    # open the sleeves
    for s in (-1, 1):
        e, d = Vector((ELBOW.x * s, ELBOW.y, ELBOW.z)), Vector(((ELBOW - SHOULDER).x * s, 0, (ELBOW - SHOULDER).z)).normalized()
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median() - e).dot(d) > -0.04 and abs(f.calc_center_median().x) > 0.30 and f.normal.dot(d) > 0.4], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(shirt.data)
    bm.free()

    # Drape: a slightly oversized cloth settles on the hidden dummy, held at the collar
    pin = shirt.vertex_groups.new(name="pin")
    for v in shirt.data.vertices:
        h = (v.co - COLLAR[0]).dot(COLLAR[1])
        if h > -0.035 and abs(v.co.x) < 0.26:
            pin.add([v.index], max(0.0, min(1.0, 1 + (h + 0.012) / 0.023)), "REPLACE")
    dummy.modifiers.new("collide", "COLLISION")
    dummy.collision.thickness_outer = 0.012
    dummy.collision.cloth_friction = 12
    cl = shirt.modifiers.new("cloth", "CLOTH")
    st = cl.settings
    st.quality, st.mass, st.air_damping = 6, 0.35, 2.0
    st.tension_stiffness = st.compression_stiffness = 14
    st.shear_stiffness, st.bending_stiffness = 5, 0.12
    st.shrink_min = -0.15
    st.vertex_group_mass = "pin"
    cl.collision_settings.distance_min = 0.008
    cl.point_cache.frame_start, cl.point_cache.frame_end = 1, CLOTH_FRAMES
    old = scene.frame_start, scene.frame_end
    scene.frame_start, scene.frame_end = 1, CLOTH_FRAMES
    for f in range(1, CLOTH_FRAMES + 1):
        scene.frame_set(f)
    freeze(shirt)
    scene.frame_start, scene.frame_end = old
    scene.frame_set(0)
    bpy.data.objects.remove(dummy)
    shirt.vertex_groups.clear()

    bm = bmesh.new()
    bm.from_mesh(shirt.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, SHIRT_BOTTOM), plane_no=(0, 0, -1), clear_outer=True)
    rim = ordered_rim(bm)
    bm.to_mesh(shirt.data)
    bm.free()
    m = shirt.modifiers.new("relax", "SMOOTH")
    m.factor, m.iterations = 0.5, 30
    m = shirt.modifiers.new("fine", "SUBSURF")
    m.levels = m.render_levels = 1
    freeze(shirt)
    sew(shirt.data)
    shirt.name = shirt.data.name = "shirt"
    return shirt, ribbing(rim)


def seam_distance(co):
    """Signed distance to the armhole seam, a slightly tilted plane at each shoulder."""
    return np.abs(co[:, 0]) - (0.372 + 0.16 * (co[:, 2] + 0.13) + 0.9 * np.clip(-0.28 - co[:, 2], 0, 1) ** 2)


def sew(me):
    """Presses a shallow seam between sleeve and torso."""
    co, no = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    d = seam_distance(co)
    co -= no * (0.0065 * np.exp(-(d / 0.007) ** 2) - 0.0030 * np.exp(-((d - 0.016) / 0.010) ** 2))[:, None]
    me.vertices.foreach_set("co", co.ravel())
    me.update()


def ordered_rim(bm):
    edges = [e for e in bm.edges if e.is_boundary and all(v.co.z > -0.20 and abs(v.co.x) < 0.28 for v in e.verts)]
    pts = {v for e in edges for v in e.verts}
    c = sum((v.co for v in pts), Vector()) / len(pts)
    pts = sorted(pts, key=lambda v: math.atan2(v.co.x - c.x, -(v.co.y - c.y)))
    P = np.array([v.co for v in pts])
    for _ in range(25):
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    return P


def ribbing(P):
    """Knitted collar band that follows the neck opening."""
    n = 220
    s = np.linspace(0, len(P), n, endpoint=False)
    i, f = s.astype(int) % len(P), (s % 1)[:, None]
    P = P[i] * (1 - f) + P[(i + 1) % len(P)] * f
    c = P.mean(0)
    out = P - c
    out[:, 2] = 0
    out /= np.linalg.norm(out, axis=1)[:, None]
    up = -0.35 * out + np.array([0, 0, 1.0])
    up /= np.linalg.norm(up, axis=1)[:, None]
    nrm = np.cross(np.gradient(P, axis=0), up)
    nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    nrm *= np.sign((nrm * out).sum(1))[:, None]
    prof = [(-0.027, -0.010), (-0.025, 0.003), (-0.012, 0.009), (0.004, 0.0095), (0.014, 0.008), (0.020, 0.002), (0.018, -0.005), (0.004, -0.008)]
    rib = 1 + 0.10 * np.cos(np.arange(n) * math.pi)
    V = np.concatenate([P + up * a + nrm * (b * (rib[:, None] if b > 0 else 1)) for a, b in prof])
    m = len(prof)
    F = [(k * n + j, k * n + (j + 1) % n, ((k + 1) % m) * n + (j + 1) % n, ((k + 1) % m) * n + j) for k in range(m) for j in range(n)]
    me = bpy.data.meshes.new("collar")
    me.from_pydata([tuple(v) for v in V], [], F)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new("collar", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def worn_colour(me, dark, light, rng):
    """Washed-cotton look: folds are lighter on their ridges and darker in their valleys."""
    n = len(me.vertices)
    co, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", e)
    a, b = e.reshape(-1, 2).T
    cnt = np.maximum(np.bincount(a, minlength=n) + np.bincount(b, minlength=n), 1)

    def spread(v):
        return np.stack([(np.bincount(a, v[:, k][b], n) + np.bincount(b, v[:, k][a], n)) / cnt for k in range(v.shape[1])], 1)

    near = co.copy()
    for _ in range(8):
        near = spread(near)
    wide = near
    for _ in range(40):
        wide = spread(wide)
    ridge = ((near - wide) * no).sum(1)[:, None]
    noise = rng.normal(0, 1, (n, 1))
    for _ in range(60):
        noise = spread(noise)
    for _ in range(24):
        ridge = spread(ridge)
    t = np.clip(0.30 + 0.22 * ridge / (np.abs(ridge).mean() * 2 + 1e-9) + 0.10 * noise / noise.std(), 0, 1)
    t *= 1 - 0.65 * np.exp(-(seam_distance(co) / 0.006) ** 2)[:, None]
    col = dark * (1 - t) + light * t
    at = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    at.data.foreach_set("color", np.hstack([col, np.ones((n, 1))]).astype(np.float32).ravel())
