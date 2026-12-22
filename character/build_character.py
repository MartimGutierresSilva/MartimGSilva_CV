"""Builds web/public/models/me.glb: stylised bust + stickers + scroll camera.

  blender -b --factory-startup --python character/build_character.py -- \
      --base human_base_meshes_bundle.blend --out web/public/models/me.glb [--preview DIR]

The bust starts from Blender Studio's CC0 "Human Base Meshes"; face.py turns it into the likeness.
Names the website relies on (see web/src/scene/Scene.tsx):
  CameraAction        camera clip, 24 fps: frame 0 = hero, 50*k = timeline stop k, last = works
  focus-0..6, focus-works   empties the depth of field focuses on
  eye_L / eye_R       follow the cursor (nothing else may have "eye" in its name)
"""
import argparse, glob, math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ap = argparse.ArgumentParser()
ap.add_argument("--base", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--preview")
ap.add_argument("--close", action="store_true", help="only render the face close-ups")
args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import body as torso
import face

# ---- Tunables -------------------------------------------------------------
SHIRT, SHIRT_WORN = "#161d29", "#46536a"      # cotton colour in the folds and on the ridges

# Stickers: file prefix -> (across, up, size, roll in degrees). across/up are positions on the
# front of the face in model units (0,0 = middle of the chin line); size = longest side.
# Fraunhofer (05) and Oxford (11) are the best known, so they get the most visible spots and the
# largest sizes. Keep wide logos off the nose: they fold over it and can't be read.
# Stickers that aren't in STOPS are decoration: the camera doesn't stop at them.
STICKERS = {
    "01": (-0.110, 0.320, 0.070, 6),
    "02": (0.138, 0.212, 0.088, 8),
    "03": (-0.194, 0.292, 0.064, 9),
    "04": (-0.128, 0.238, 0.070, -8),
    "05": (0.000, 0.568, 0.225, 0),
    "11": (0.136, 0.312, 0.122, -4),
    "12": (0.001, 0.470, 0.054, 4),
    "13": (0.212, 0.326, 0.057, 5),
    "14": (-0.182, 0.372, 0.060, -5),
}
STOPS = ("01", "02", "03", "04", "05", "11")     # the timeline stops, in order
SKIN_LEVEL = 1          # subdivision of the skin
STICKER_STIFFNESS = 260 # higher = stickers bridge folds more
FOV_V = 22.9            # vertical field of view, degrees
HERO = dict(target=(0, 0.335), dist=4.5)      # target = (across, up)
STOP_DIST = 0.80        # camera distance at the timeline stops; larger for stickers that would exceed STOP_FILL
STOP_FILL = (0.50, 0.33)    # largest width and height of a sticker at its stop, as shares of the window height
PULL_BACK = 0.70        # how far the camera backs off between two stops, so each arrival is a zoom
STOP_YAW = 0.85         # 0 = always frontal, 1 = face the sticker straight on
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

# 1. Bust ----------------------------------------------------------------------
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


for o in eye_src:
    bpy.data.objects.remove(o)
bake(body)
P0 = np.empty(len(body.data.vertices) * 3)
body.data.vertices.foreach_get("co", P0)
body.data.vertices.foreach_set("co", face.sculpt(P0.reshape(-1, 3)).ravel())
body.name = body.data.name = "man"

# T-shirt first: its cloth simulation needs a scene without animation
rng = np.random.default_rng(7)
shirt, collar = torso.make_shirt()
torso.worn_colour(shirt.data, *(face.lin(face.rgb(c)) for c in (SHIRT, SHIRT_WORN)), rng)

# Skin: replace the neck, subdivide, give the beard some volume, then paint it
torso.extend_neck(body.data)
for poly in body.data.polygons:
    poly.use_smooth = True
sub = body.modifiers.new("smooth", "SUBSURF")
sub.levels = sub.render_levels = SKIN_LEVEL
me = bpy.data.meshes.new_from_object(body.evaluated_get(bpy.context.evaluated_depsgraph_get()))
body.modifiers.clear()
body.data = me
me.name = "man"
co, nor = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
me.vertices.foreach_get("co", co)
me.vertices.foreach_get("normal", nor)
co, nor = co.reshape(-1, 3), nor.reshape(-1, 3)
d = face.beard_density(*co.T)
co += nor * (d * 0.004)[:, None]
me.vertices.foreach_set("co", co.ravel())
me.update()


def textured(name, image, rough, coat=0.0):
    m = material(name, "#ffffff", rough, coat)
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = image
    m.node_tree.links.new(t.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def add_normal_map(m, name, pixels):
    nt = m.node_tree
    tex, bump = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
    tex.image = face.to_image(name, pixels)
    tex.image.colorspace_settings.name = "Non-Color"
    nt.links.new(tex.outputs["Color"], bump.inputs["Color"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])


def coloured(name, rough):
    m = material(name, "#ffffff", rough)
    n = m.node_tree.nodes.new("ShaderNodeVertexColor")
    n.layer_name = "Col"
    m.node_tree.links.new(n.outputs["Color"], m.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return m


me.materials.clear()
bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
lids = face.eye_opening(bvh)
surface = face.position_map(me, *face.unwrap(me))
relief, pores, rough = face.skin_relief(surface, rng, lids)
skin = textured("skin", face.to_image("skin", face.paint(surface, rng, pores, lids)), 0.60)
add_normal_map(skin, "skin-normal", relief)
nt = skin.node_tree
tex, split = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeSeparateColor")
tex.image = face.to_image("skin-rough", rough)
tex.image.colorspace_settings.name = "Non-Color"
nt.links.new(tex.outputs["Color"], split.inputs["Color"])
nt.links.new(split.outputs["Green"], nt.nodes["Principled BSDF"].inputs["Roughness"])
# Weak highlights: the fill light casts no shadow, so glossier skin shines inside the lips
nt.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.28
me.materials.append(skin)


def hit(origin, direction):
    loc, nor, _, _ = bvh.ray_cast(origin, direction)
    return (loc, nor) if loc else None


shirt.data.materials.append(coloured("shirt", 0.92))
collar.data.materials.append(material("collar", SHIRT, 0.92))
colour_map, normal_map = face.strand_maps(rng)
hair_mat = textured("hair", face.to_image("hair", colour_map), 0.60 if face.HAIR_STYLE == "chunky" else 0.48)
add_normal_map(hair_mat, "hair-normal", normal_map)
mesh = face.grow_hair(bvh, rng)
mesh.materials.append(hair_mat)
link(bpy.data.objects.new("hair", mesh))

# Eyes: origin at the eyeball centre so the site can rotate them
colour_map, glow = face.eye_texture(rng)
eye_mat = textured("eyeball", face.to_image("eyeball", colour_map), 0.09, 1)
nt = eye_mat.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = face.to_image("eyeball-glow", glow)
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Emission Color"])
nt.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 1
film_mat = material("lid", "#ffffff", 0.55)
nt = film_mat.node_tree
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = face.to_image("lid", face.lid_shade())
nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
nt.links.new(tex.outputs["Alpha"], nt.nodes["Principled BSDF"].inputs["Alpha"])
lash_mat = material("lash", "#2a1c15", 0.8)
eyes = []
for side, tag in ((1, "L"), (-1, "R")):
    mesh = face.eye_mesh(f"eye_{tag}")
    mesh.materials.append(eye_mat)
    ball = link(bpy.data.objects.new(f"eye_{tag}", mesh))
    ball.location = (face.EYE.x * side, face.EYE.y, face.EYE.z)
    ball.rotation_euler.z = math.radians(face.REST_YAW * side)
    eyes.append(ball)
    for name, data, mat in (("lashline", face.lash_line(bvh, side, lids), lash_mat), ("lashes", face.lashes(bvh, side, lids, rng), lash_mat), ("lid", face.lid_film(side, lids), film_mat)):
        data.materials.append(mat)
        link(bpy.data.objects.new(f"{name}_{tag}", data))

# 2. Stickers -----------------------------------------------------------------
files = {os.path.basename(f)[:2]: f for f in sorted(glob.glob(os.path.join(HERE, "stickers", "*.png")))}
missing = [k for k in STOPS if k not in files]
if missing:
    sys.exit(f"missing timeline stickers: {missing}")
anchors, patches = {}, []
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
    # Height of the skin above the sticker's plane, relaxed like paper: it follows the cheek but
    # bridges folds such as the sides of the nose instead of dropping into them.
    n = 28
    base = [[loc + right * (i / n - 0.5) * sx + upv * (j / n - 0.5) * sy for i in range(n + 1)] for j in range(n + 1)]
    H = np.full((n + 1, n + 1), -0.08)
    for j in range(n + 1):
        for i in range(n + 1):
            t = hit(base[j][i] + nor * 0.15, -nor)
            if t:
                H[j, i] = max(-0.08, (t[0] - base[j][i]).dot(nor))
    sheet = H.copy()
    cell = (sx / n, sy / n)
    for _ in range(STICKER_STIFFNESS):
        e = np.pad(sheet, 1, mode="reflect", reflect_type="odd")
        wx, wy = 1 / cell[0] ** 2, 1 / cell[1] ** 2
        sheet = np.maximum(H, (wx * (e[1:-1, :-2] + e[1:-1, 2:]) + wy * (e[:-2, 1:-1] + e[2:, 1:-1])) / (2 * (wx + wy)))
    me = bpy.data.meshes.new(f"sticker-{key}")
    verts, faces, uvs = [], [], []
    for j in range(n + 1):
        for i in range(n + 1):
            verts.append(base[j][i] + nor * (float(sheet[j, i]) + 0.0035) - loc)
            uvs.append((i / n, j / n))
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
    m = material(f"sticker-{key}", "#ffffff", 0.6)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    me.materials.append(m)
    ob = link(bpy.data.objects.new(f"sticker-{key}", me))
    ob.location = loc
    anchors[key] = (loc.copy(), nor.copy(), max(sx / STOP_FILL[0], sy / STOP_FILL[1]))
    patches.append((across, up, math.radians(roll), sx / 2 + 0.004, sy / 2 + 0.004))



def covered(x, z):
    """True behind a sticker, so no beard hair pokes through it."""
    out = np.zeros(len(x), bool)
    for cx, cz, a, hx, hz in patches:
        u, v = (x - cx) * math.cos(a) + (z - cz) * math.sin(a), -(x - cx) * math.sin(a) + (z - cz) * math.cos(a)
        out |= (np.abs(u) < hx) & (np.abs(v) < hz)
    return out


for name, mesh in (("beard", face.grow_beard(body.data, rng, covered)), ("brows", face.grow_brows(body.data, rng))):
    mesh.materials.append(coloured(name, 0.9))
    mesh.materials[0].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.05   # no blue glints
    link(bpy.data.objects.new(name, mesh))

# 3. Focus anchors and scroll camera -------------------------------------------
stops = [anchors[k] for k in STOPS]
nose = hit(P(0, 0.36, 2), Vector((0, 1, 0)))[0]
eyes_c = sum((o.location for o in eyes), Vector()) / 2


def empty(name, loc):
    e = link(bpy.data.objects.new(name, None))
    e.location, e.empty_display_size = loc, 0.03


empty("focus-0", eyes_c + Vector((0, -0.05, 0)))
for i, (loc, _, _) in enumerate(stops, 1):
    empty(f"focus-{i}", loc)
empty("focus-works", nose)

# A key = what is looked at, plus yaw / pitch / distance around it and a sideways shift.
keys = [(0, dict(t=P(*HERO["target"]), yaw=0, pitch=0, d=HERO["dist"], s=0))]
for i, (loc, nor, view) in enumerate(stops, 1):     # view = window height needed, in model units
    yaw = math.atan2(nor.x, -nor.y) * STOP_YAW
    pitch = math.asin(max(-1, min(1, nor.z))) * 0.45
    d = max(STOP_DIST, view / 2 / math.tan(math.radians(FOV_V) / 2))
    keys.append((i * PER_STOP, dict(t=loc, yaw=yaw, pitch=pitch, d=d, s=0)))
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
    if 0 < k < len(stops):
        g["d"] += PULL_BACK * math.sin(math.pi * x) ** 2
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
    for tag, yaw, tz, dist in (("a-front", 0, 0.20, 4.15), ("b-left", -38, 0.25, 3.8), ("c-side", 82, 0.25, 3.8), ("d-face", 0, 0.34, 2.0)):
        c2 = bpy.data.objects.get("close") or link(bpy.data.objects.new("close", cam_data.copy()))
        a = math.radians(yaw)
        away = Vector((math.sin(a), -math.cos(a), 0))
        c2.location, c2.rotation_euler = Vector((0, 0.02, tz)) + away * dist, away.to_track_quat("Z", "Y").to_euler()
        scene.camera = c2
        scene.render.resolution_x, scene.render.resolution_y = 760, 760
        scene.render.filepath = os.path.join(os.path.abspath(args.preview), f"{tag}.png")
        bpy.ops.render.render(write_still=True)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 640, 360
    for f in [k for k, _ in keys] if not args.close else []:
        scene.frame_set(f)
        scene.render.filepath = os.path.join(os.path.abspath(args.preview), f"frame{f:03d}.png")
        bpy.ops.render.render(write_still=True)
