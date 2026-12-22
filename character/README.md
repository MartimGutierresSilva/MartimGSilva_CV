# The 3D character

`web/public/models/me.glb` is a stylised portrait of Martim: a bust with the logo stickers, eyes that follow the
cursor, and the scroll camera. Scripts build all of it. No photo is used as a texture or stored in the model.

## Files

| File | What it does |
| --- | --- |
| `build_character.py` | Builds the model: bust, stickers, focus points, camera path |
| `face.py` | The likeness: face shape, skin, hair, beard, brows, eyes |
| `body.py` | Neck and T-shirt. A cloth simulation makes the folds |
| `stickers/*.png` | `01`-`05` and `11` are the timeline stops in order. `12`-`14` (awards, experience) only decorate the face. `06`-`10` are spare and not on the face |
| `make_stickers.py` | Rebuilds the stickers from `stickers/src/` |
| `make_covers.py` | Renders the four card covers in `web/public/works/covers/` |

## Rebuild

Everything here is free. You need [Blender 5.2 LTS](https://www.blender.org/download/) and the CC0
[Human Base Meshes](https://download.blender.org/demo/asset-bundles/human-base-meshes/) bundle (v1.4.1, unzip it).
From the project root, build the model and then compress it for the web:

```
blender -b --factory-startup --python character/build_character.py -- --base path/to/human_base_meshes_bundle.blend --out previews/me.glb --preview previews
npx @gltf-transform/cli meshopt previews/me.glb web/public/models/me.glb --level medium
```

Keep `--level medium`: the default level turns the whole scene black.

`previews/` gets close-ups of the face and one image per camera stop. Add `--close` for the close-ups only.

## Adjust the face

| To change | Edit |
| --- | --- |
| Skin, hair, lip and eye colours | Constants at the top of `face.py` |
| Face shape: jaw, nose, mouth height, eye position | `sculpt` in `face.py` |
| Size of the ears, width of the nose | `EAR_SHRINK` and `NOSE_THIN` in `face.py` |
| Outline of the lower face (triangular, square, round) | `FACE_OUTLINE` in `face.py` |
| Width at the cheekbones | `FACE_WIDER` in `face.py` |
| Age: lines on the forehead, around the eyes and beside the nose | `AGE` in `face.py` (0 = none) |
| Skin texture: pore spacing and depth | `PORE_SIZE` and `PORE_DEPTH` in `face.py` |
| Where the beard grows and how dense it is | `beard_density` and `jaw_mask` (where it stops) in `face.py` |
| Beard length, thickness and colour | `grow_beard` in `face.py` |
| How round or narrow the eyes are | `UPPER_LID` and `LOWER_LID` in `face.py` (the build prints the proportions) |
| Fullness of the lips, their outline | `LIP_UPPER`, `LIP_LOWER` and `lip_shape` in `face.py`. The moustache follows the upper lip |
| Iris and pupil size | `IRIS_DEG` and `PUPIL_DEG` in `face.py` |
| Iris pattern, veins, catchlight, brightness in shadow | `eye_texture` and `EYE_GLOW` in `face.py` |
| Lashes, lid crease, shadow over the eyeball | `lashes`, `lid_lines` and `lid_shade` in `face.py` |
| Neck, shoulders and T-shirt shape | Constants at the top of `body.py` |
| Hairstyle | `HAIR_STYLE` in `face.py`: `chunky` (thick animated-film tufts, `grow_hair_chunky`) or `strands` (combed natural hair, `grow_hair_strands`) |
| Eyebrows | `brow_centre` and `grow_brows` in `face.py` |
| Sticker positions and sizes, order of the stops, T-shirt colour | Constants at the top of `build_character.py` (`STICKERS`, `STOPS`). Keep wide logos off the nose, where they fold |
| Camera: first screen, how close it gets to a sticker, how far it backs off in between | `HERO`, `STOP_DIST`, `STOP_FILL` and `PULL_BACK` in `build_character.py` |
| How much the T-shirt and hair move | `SHIRT` and `HAIR` in `web/src/scene/sway.ts` |
| How far the eyes turn | `limitYaw` and `limitPitch` in `web/src/scene/Scene.tsx` |

Keep reference photos out of the repository if it is public. Files with "photo" in the name in the project root are
already ignored by git.

## What the website looks for in the GLB

| Name | Purpose |
| --- | --- |
| `CameraAction` | Camera clip at 24 fps: frame 0 is the first screen, frame 50 x k is timeline stop k, the last frame is the work section |
| `focus-0` to `focus-6`, `focus-works` | Empties that depth of field focuses on |
| `eye_L`, `eye_R` | Eyeballs that follow the cursor. No other object may have "eye" in its name |
| `shirt`, `collar`, `hair` | Bent by `web/src/scene/sway.ts` so they trail behind when the head turns |
| `sticker-*` | Stickers. They receive shadows but do not cast them |
| `lid_L`, `lid_R` | Transparent film in front of each eyeball: lid shadow and pink corner. It stays still when the eyes turn |
