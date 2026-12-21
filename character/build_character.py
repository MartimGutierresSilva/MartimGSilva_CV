"""Builds web/public/models/me.glb: placeholder bust + stickers + scroll camera.

  blender -b --factory-startup --python character/build_character.py -- \
      --base human_base_meshes_bundle.blend --out web/public/models/me.glb [--preview DIR]

The bust is a neutral PLACEHOLDER made from Blender Studio's CC0 "Human Base Meshes".
Names the website relies on (see web/src/scene/Scene.tsx):
  CameraAction        camera clip, 24 fps: frame 0 = hero, 50*k = timeline stop k, last = works
  focus-0..5, focus-works   empties the depth of field focuses on
  eye_L / eye_R       follow the cursor (nothing else may have "eye" in its name)
"""
import argparse, glob, math, os, sys
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ap = argparse.ArgumentParser()
ap.add_argument("--base", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--preview")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
HERE = os.path.dirname(os.path.abspath(__file__))

# ---- Tunables -------------------------------------------------------------
SKIN, SHIRT, BROW = "#d6a48c", "#23262b", "#3a2a22"
IRIS, PUPIL, SCLERA = "#5b3a22", "#0c0a0a", "#f3efe8"
PUPIL_DEG, IRIS_DEG = 12, 26

# Stickers: file prefix -> (across, up, size, roll in degrees). across/up are positions on the
# front of the face in model units (0,0 = middle of the chin line); size = longest side.
# 01..05 are the timeline stops, in order; the rest are decoration.
STICKERS = {
    "01": (0.168, 0.268, 0.145, -6),
    "02": (0.158, 0.128, 0.150, 14),
    "03": (-0.168, 0.275, 0.135, 7),
    "04": (-0.150, 0.130, 0.115, -10),
    "05": (0.000, 0.645, 0.270, 2),
    "06": (0.100, 0.755, 0.085, 14),
    "07": (-0.095, 0.750, 0.105, -12),
    "08": (0.232, 0.480, 0.065, 16),
    "09": (-0.232, 0.480, 0.070, -14),
    "10": (0.000, 0.052, 0.105, -4),
}
FOV_V = 22.9            # vertical field of view, degrees
HERO = dict(target=(0, 0.22), dist=4.05)      # target = (across, up)
STOP_DIST = 1.40        # camera distance at the timeline stops
STOP_YAW = 0.75         # 0 = always frontal, 1 = face the sticker straight on
STOP_SHIFT = 0.36       # sticker sits this far left of centre (the text is on the right)
FPS, PER_STOP, WORKS_FRAMES = 24, 50, 100
# ---------------------------------------------------------------------------


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1,)


def material(name, color, rough, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = rgb(color)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    return m


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def P(across, up, front=0.0):
    """Model units (across, up, towards viewer) -> Blender coordinates (face looks along -Y)."""
    return Vector((across, -front, up))


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS

# 1. Placeholder bust ---------------------------------------------------------
BODY, CHIN_Z = "GEO-body_male_stylized", 1.465
with bpy.data.libraries.load(args.base) as (src, dst):
    dst.objects = [n for n in src.objects if n.startswith(BODY)]
objs = {o.name: link(o) for o in dst.objects}
bpy.context.view_layer.update()
body = objs[BODY]
eye_src = [objs[f"{BODY}.eye.{s}"] for s in "LR"]

# The asset file spreads its models out in a row, so work relative to the body itself.
to_body = body.matrix_world.inverted()
co = [v.co.copy() for v in body.data.vertices]
top, chin = max(v.z for v in co), CHIN_Z
S = 0.86 / (top - chin)     # chin at 0, top of the head at 0.86
head_y = sum(v.y for v in co if v.z > chin + 0.1) / max(1, sum(v.z > chin + 0.1 for v in co))
norm = Matrix.Scale(S, 4) @ Matrix.Translation((0, -head_y, -chin))


def clean(o):
    """Detach from the asset file's parent, modifiers and drivers."""
    o.animation_data_clear()
    o.modifiers.clear()
    o.parent = None
    o.data = o.data.copy()


def bake(o):
    m = norm @ to_body @ o.matrix_world
    clean(o)
    o.data.transform(m)
    o.matrix_world = Matrix.Identity(4)
    o.data.materials.clear()


eyes_m = {o: norm @ to_body @ o.matrix_world for o in eye_src}
bake(body)
body.name = body.data.name = "man"

bm = bmesh.new()
bm.from_mesh(body.data)
geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, -1.0), plane_no=(0, 0, 1), clear_inner=True)
bm.to_mesh(body.data)
bm.free()
for poly in body.data.polygons:
    poly.use_smooth = True
body.data.materials.append(material("skin", SKIN, 0.72))

# T-shirt: a copy of the torso, cut by a tilted neckline and pushed outwards.
shirt = link(body.copy())
shirt.data = body.data.copy()
shirt.name = shirt.data.name = "shirt"
bm = bmesh.new()
bm.from_mesh(shirt.data)
bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                       plane_co=(0, 0, -0.10), plane_no=Vector((0, -0.42, 1)).normalized(), clear_outer=True)
bm.normal_update()
for v in bm.verts:
    v.co += v.normal * 0.022
bm.to_mesh(shirt.data)
bm.free()
shirt.data.materials.clear()
shirt.data.materials.append(material("shirt", SHIRT, 0.85))
sol = shirt.modifiers.new("thickness", "SOLIDIFY")
sol.thickness, sol.offset = 0.018, 1
for o in (body, shirt):
    sub = o.modifiers.new("smooth", "SUBSURF")
    sub.levels = sub.render_levels = 1

# Eyes: lathed around the view axis, origin at the eyeball centre so the site can rotate them.
eyes = []
mats = [material("sclera", SCLERA, 0.18, 1), material("iris", IRIS, 0.2, 1), material("pupil", PUPIL, 0.12, 1)]
rings = [0, 6, PUPIL_DEG, IRIS_DEG, 35, 48, 62, 78, 95, 115, 138, 160, 180]
for side, o in zip("LR", eye_src):
    m = eyes_m[o]
    radius = 0.0365 * S
    me = bpy.data.meshes.new(f"eye_{side}")
    seg, verts, faces, idx = 48, [], [], []
    for a in rings:
        a = math.radians(a)
        verts += [(radius * math.sin(a) * math.cos(t), -radius * math.cos(a), radius * math.sin(a) * math.sin(t))
                  for t in (2 * math.pi * k / seg for k in range(seg))]
    for ri in range(len(rings) - 1):
        for k in range(seg):
            a, b = ri * seg + k, ri * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
            idx.append(2 if rings[ri + 1] <= PUPIL_DEG else 1 if rings[ri + 1] <= IRIS_DEG else 0)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.faces.layers.int.new("m")
    for f, mi in zip(bm.faces, idx):
        f[lay] = mi
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index, f.smooth = f[lay], True
    bm.to_mesh(me)
    bm.free()
    for mt in mats:
        me.materials.append(mt)
    bpy.data.objects.remove(o)
    ball = link(bpy.data.objects.new(f"eye_{side}", me))
    ball.location = m.translation
    eyes.append(ball)

# Plain brows, so the placeholder does not look like a mannequin.
bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())


def hit(origin, direction):
    loc, nor, _, _ = bvh.ray_cast(origin, direction)
    return (loc, nor) if loc else None


for side in (-1, 1):
    cu = bpy.data.curves.new(f"brow{side}", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", 0.017, 4, 10
    sp = cu.splines.new("NURBS")
    pts = [(0.055, 0.530, 0.6), (0.09, 0.552, 1.0), (0.13, 0.562, 0.95), (0.17, 0.552, 0.7), (0.20, 0.530, 0.25)]
    sp.points.add(len(pts) - 1)
    for p, (x, z, r) in zip(sp.points, pts):
        loc, nor = hit(P(side * x, z, 2), Vector((0, 1, 0)))
        p.co = (*(loc + nor * 0.004), 1)
        p.radius = r
    sp.use_endpoint_u = True
    cu.materials.append(bpy.data.materials.get("brow") or material("brow", BROW, 0.8))
    cu.use_fill_caps = True
    link(bpy.data.objects.new(f"brow{side}", cu))

# 2. Stickers -----------------------------------------------------------------
files = {os.path.basename(f)[:2]: f for f in sorted(glob.glob(os.path.join(HERE, "stickers", "*.png")))}
missing = [k for k in ("01", "02", "03", "04", "05") if k not in files]
if missing:
    sys.exit(f"missing timeline stickers: {missing}")
anchors = {}
for key, (across, up, size, roll) in STICKERS.items():
    if key not in files:
        continue
    img = bpy.data.images.load(files[key])
    w, h = img.size
    sx, sy = size * w / max(w, h), size * h / max(w, h)
    spot = hit(P(across, up, 2), Vector((0, 1, 0)))
    if not spot:
        sys.exit(f"sticker {key}: ({across}, {up}) is outside the face, move it inwards")
    loc, nor = spot
    # Average the normal around the centre so the sticker follows the cheek, not one polygon.
    around = [hit(P(across + dx, up + dz, 2), Vector((0, 1, 0))) for dx in (-0.03, 0, 0.03) for dz in (-0.03, 0, 0.03)]
    nor = sum((n for _, n in filter(None, around)), Vector()).normalized()
    right = Vector((0, 0, 1)).cross(nor).normalized()
    upv = nor.cross(right)
    rot = Matrix.Rotation(math.radians(roll), 3, nor)
    right, upv = rot @ right, rot @ upv
    n = 28
    me = bpy.data.meshes.new(f"sticker-{key}")
    verts, faces, uvs = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            u, v = i / n, j / n
            o = loc + right * (u - 0.5) * sx + upv * (v - 0.5) * sy
            r = hit(o + nor * 0.15, -nor)
            p = r[0] if r and (r[0] - o).length < 0.13 else o
            verts.append(p + nor * 0.0045 - loc)
            uvs.append((u, v))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            faces.append((a, a + 1, a + n + 2, a + n + 1))
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        uvl.data[lp.index].uv = uvs[lp.vertex_index]
    for poly in me.polygons:
        poly.use_smooth = True
    m = material(f"sticker-{key}", "#ffffff", 0.42)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    me.materials.append(m)
    ob = link(bpy.data.objects.new(f"sticker-{key}", me))
    ob.location = loc
    anchors[key] = (loc.copy(), nor.copy())

# 3. Focus anchors and scroll camera -------------------------------------------
stops = [anchors[k] for k in ("01", "02", "03", "04", "05")]
nose = hit(P(0, 0.36, 2), Vector((0, 1, 0)))[0]
eyes_c = sum((o.location for o in eyes), Vector()) / 2


def empty(name, loc):
    e = link(bpy.data.objects.new(name, None))
    e.location, e.empty_display_size = loc, 0.03


empty("focus-0", eyes_c + Vector((0, -0.05, 0)))
for i, (loc, _) in enumerate(stops, 1):
    empty(f"focus-{i}", loc)
empty("focus-works", nose)

# A key = what is looked at, plus yaw / pitch / distance around it and a sideways shift.
half = math.tan(math.radians(FOV_V / 2))
keys = [(0, dict(t=P(*HERO["target"]), yaw=0, pitch=0, d=HERO["dist"], s=0))]
for i, (loc, nor) in enumerate(stops, 1):
    yaw = math.atan2(nor.x, -nor.y) * STOP_YAW
    pitch = math.asin(max(-1, min(1, nor.z))) * 0.45
    keys.append((i * PER_STOP, dict(t=loc, yaw=yaw, pitch=pitch, d=STOP_DIST, s=STOP_SHIFT * half * 16 / 9 * STOP_DIST)))
end = len(stops) * PER_STOP + WORKS_FRAMES
keys.append((end - WORKS_FRAMES // 2, dict(t=nose, yaw=0.25, pitch=0.02, d=2.4, s=0)))
keys.append((end, dict(t=nose, yaw=-0.12, pitch=0.0, d=1.9, s=0)))

cam_data = bpy.data.cameras.new("Camera")
cam_data.sensor_fit, cam_data.angle_y = "VERTICAL", math.radians(FOV_V)
cam_data.clip_start, cam_data.clip_end = 0.1, 100
cam = link(bpy.data.objects.new("Camera", cam_data))
cam.rotation_mode = "QUATERNION"
scene.camera = cam
prev = None
for f in range(0, end + 1):
    k = max(i for i, (kf, _) in enumerate(keys) if kf <= f)
    a, b = keys[k][1], keys[min(k + 1, len(keys) - 1)][1]
    span = max(1, keys[min(k + 1, len(keys) - 1)][0] - keys[k][0])
    x = (f - keys[k][0]) / span
    x = x * x * (3 - 2 * x)
    g = {n: a[n] * (1 - x) + b[n] * x for n in a}
    away = Vector((math.sin(g["yaw"]) * math.cos(g["pitch"]), -math.cos(g["yaw"]) * math.cos(g["pitch"]), math.sin(g["pitch"])))
    rt = Vector((math.cos(g["yaw"]), math.sin(g["yaw"]), 0))
    cam.location = g["t"] + away * g["d"] + rt * g["s"]
    q = away.to_track_quat("Z", "Y")
    if prev and prev.dot(q) < 0:
        q.negate()
    cam.rotation_quaternion = prev = q
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_quaternion", frame=f)
cam.animation_data.action.name = "CameraAction"
scene.frame_start, scene.frame_end = 0, end

# 4. Export ---------------------------------------------------------------------
os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
bpy.ops.export_scene.gltf(
    filepath=os.path.abspath(args.out), export_format="GLB", export_apply=True, export_cameras=True,
    export_yup=True, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True,
    export_image_format="WEBP", export_image_quality=88, export_extras=False)
print("wrote", args.out, os.path.getsize(args.out) // 1024, "KB,", end, "camera frames")

if args.preview:
    os.makedirs(args.preview, exist_ok=True)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    scene.eevee.taa_render_samples = 16
    scene.world = bpy.data.worlds.new("w")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = rgb("#a9b593")
    for loc, e in (((2, -3, 3), 260), ((-3, -2, 1), 90)):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.size = e, 2
        o = link(bpy.data.objects.new("l", l))
        o.location = loc
        o.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.view_settings.view_transform = "Standard"
    for f in [k for k, _ in keys]:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(os.path.abspath(args.preview), f"frame{f:03d}.png")
        bpy.ops.render.render(write_still=True)
