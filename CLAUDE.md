# CLAUDE.md

Notes for AI coding assistants. `README.md` covers usage, editing content and deployment.

A CV with two versions on one page: a plain one, and a fixed 3D scene behind scrollable HTML. React 18, TypeScript, React Three Fiber, framer-motion, Vite. No backend, no router.

## Layout

- `web/`: the app. Run npm commands here. Paths below are relative to it.
- `character/`: Blender scripts and stickers that produce `web/public/models/me.glb`. See `character/README.md`. The head is a stylised likeness of Martim: `face.py` reshapes a CC0 base mesh, paints it and grows hair and beard, `body.py` makes the neck and T-shirt, `build_character.py` does the rest. The style reference is about.senbuzy.com: cartoon proportions with realistic hair, cloth and skin. Follow the style only; Sen's model must not be copied.
- `serve.mjs`, `preview.cmd`: local preview of `web/dist` without npm.

## Commands

```bash
npm run dev        # http://localhost:5173
npm run typecheck
npm run lint
npm run build      # typecheck, then bundle to dist/
```

There are no tests. After a change, run typecheck and lint, then look at the first screen and both versions on desktop and at 390px wide.

## How it fits together

- `src/App.tsx`: picks what is on screen from the address (`src/view.ts`): no hash is the first screen (`ui/Chooser.tsx`), `#professional` and `#interactive` are the two versions. `ui/ViewSwitch.tsx` moves between them. Styles for all of this are in `shell.css`.
- `src/ui/Professional.tsx` and `professional.css`: the plain version, also shown scaled down on the first screen. It must not import three.js: only `Interactive` does, and it is loaded on demand.
- `src/ui/Interactive.tsx`: the 3D version: canvas, overlays and page order (hero, `Resume`, `Works`, `Footer`). It stays mounted once opened, and its `stage` says whether it is the preview on the first screen, live, or hidden with rendering paused. `Scene.tsx` finds the timeline in the page once, so don't unmount the content separately.
- `src/scene/Scene.tsx`: loads `me.glb` and scrubs its `CameraAction` clip with the scroll position. Also handles focus, depth of field and eyes that follow the cursor. Rotate only the outermost `eye` object, or the eyes drift apart. Its settings are constants at the top of each component.
- `src/scene/sway.ts`: makes the T-shirt and the hair trail behind when the camera swings around the head, and react to the cursor. Damped springs drive vertex shaders on the `shirt`, `collar` and `hair` meshes, with the settings in `SHIRT` and `HAIR`. Off with reduced motion. The hair shader reads the texture coordinate: v is highest at the root of a tuft and lowest at its tip.
- At the timeline stops the sticker sits in the middle of the screen. `Scene.tsx` moves it left on narrow windows using the width and margin of `.timeline` in `styles.css`, so change both together.
- `src/scroll.ts`: keeps the reader's place on a refresh, for both versions.
- `src/data/`: all content, shared by both versions. `focusPoints.ts` lists the camera stops, and `resume.ts` must have one entry per stop (enforced by its type).
- Hooks between the HTML and the scene: `Scene.tsx` looks up `[data-point="focus-N"]` (timeline entries) and `.wk-gallery` (work section). Don't rename them.
- `me.glb` needs: a camera with a clip named `CameraAction` at 24 fps (frame 0 is the hero, frame 50k is stop k, the last frame is the work section), empties `focus-0` to `focus-6`, optionally `focus-works`, and eye meshes with `eye` in their names.
- The work section is pinned and slides sideways. CSS stacks it on phones, on windows under 600px tall and with reduced motion. On the pinned version the cards don't scroll, so check that long lists fit at 1366x640.
- Detail pages render outside `#root`, which is made `inert` while one is open.
- `vite.config.ts` adds a hash of `me.glb` to its address (`__MODEL_VERSION__`), so returning visitors get the new model after an update. Other files in `public/` keep a fixed address: browsers can show an old copy for up to 10 minutes after a deploy.
- `base: './'` keeps asset paths relative. Prefix runtime paths to files in `public/` with `import.meta.env.BASE_URL`.

## Rules

- Every claim on the page must come from Martim's CV. Don't add metrics, partners or hospital names.
- Never add a phone number, and never commit the CV PDF, the LaTeX CV (`CV_Martim/`) or Martim's photos (all gitignored). The one exception is the portrait he chose to publish, `web/public/images/martim.jpg`.
- Use the logos unmodified, on white.
- Fraunhofer and Oxford are the best-known names, so their logos stay the largest and most visible, on the face and in the timeline.
- Keep `LICENSE`, `NOTICE` and the credit to Sen Zheng in the footer of the 3D version. Martim doesn't want it on the professional version.

## Pinned dependency

`postprocessing` is pinned to 6.37.8: with three 0.169, 6.39 logs a WebGL `glBlitFramebuffer` error every frame. Set blur ranges through `cocMaterial.worldFocusRange`, which means world units in every version.
