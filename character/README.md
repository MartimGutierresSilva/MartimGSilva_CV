# The 3D character

`web/public/models/me.glb` is a **neutral placeholder**: a plain bust with the logo stickers, eyes that
follow the cursor, and the scroll camera. It is meant to be replaced with your own face.

## Files

| File | What it does |
| --- | --- |
| `build_character.py` | Builds `me.glb`: bust, stickers, focus points, camera path |
| `stickers/*.png` | `01`-`05` are the timeline stops in order, `06`-`10` are decoration |
| `make_stickers.py` | Rebuilds the stickers from `stickers/src/` |
| `make_covers.py` | Renders the four card covers in `web/public/works/covers/` |

## Rebuild the placeholder

Everything here is free. You need [Blender 5.2 LTS](https://www.blender.org/download/) and the CC0
[Human Base Meshes](https://download.blender.org/demo/asset-bundles/human-base-meshes/) bundle (v1.4.1, unzip it).
From the project root:

```
blender -b --factory-startup --python character/build_character.py -- --base path/to/human_base_meshes_bundle.blend --out web/public/models/me.glb --preview previews
```

`previews/` gets one image per camera stop. Colours, sticker positions and sizes, and camera distances are
constants at the top of the script.

## Replace it with your face

1. Make a cartoon portrait from a photo (head and shoulders, facing the camera, eyes open, plain background).
2. Turn it into a 3D model (GLB) with an image-to-3D tool. Free options: [TRELLIS](https://github.com/microsoft/TRELLIS),
   which you can run yourself on an NVIDIA GPU, or the free tier of an
   online tool such as Tripo. Check whether free-tier models are public, and delete yours after exporting.
3. In `build_character.py`, load that model instead of the base mesh in section 1. The stickers, focus points and
   camera in sections 2 and 3 are placed on whatever surface is there; adjust the `STICKERS` positions afterwards.

Keep photos and source models out of the repository if it is public.

## What the website looks for in the GLB

| Name | Purpose |
| --- | --- |
| `CameraAction` | Camera clip at 24 fps: frame 0 is the first screen, frame 50 x k is timeline stop k, the last frame is the work section |
| `focus-0` to `focus-5`, `focus-works` | Empties that depth of field focuses on |
| `eye_L`, `eye_R` | Eyeballs that follow the cursor. No other object may have "eye" in its name |
| `sticker-*` | Stickers. They receive shadows but do not cast them |
