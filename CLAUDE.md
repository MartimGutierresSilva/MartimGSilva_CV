# CLAUDE.md

Notes for AI coding assistants. `README.md` covers usage, editing content and deployment.

A one-page CV: a fixed 3D scene behind scrollable HTML. React 18, TypeScript, React Three Fiber, framer-motion, Vite. No backend, no router.

## Layout

- `web/`: the app. Run npm commands here. Paths below are relative to it.
- `character/`: Blender scripts and stickers that produce `web/public/models/me.glb`. See `character/README.md`. The current head is a neutral CC0 placeholder that Martim will replace. Don't describe it as his likeness.
- `serve.mjs`, `preview.cmd`: local preview of `web/dist` without npm.

## Commands

```bash
npm run dev        # http://localhost:5173
npm run typecheck
npm run lint
npm run build      # typecheck, then bundle to dist/
```

There are no tests. After a change, run typecheck and lint, then look at the page on desktop and at 390px wide.

## How it fits together

- `src/App.tsx`: canvas, overlays and page order (hero, `Resume`, `Works`, `Footer`).
- `src/scene/Scene.tsx`: loads `me.glb` and scrubs its `CameraAction` clip with the scroll position. Also handles focus, depth of field and eyes that follow the cursor. Its settings are constants at the top of each component.
- `src/data/`: all content. `focusPoints.ts` lists the camera stops, and `resume.ts` must have one entry per stop (enforced by its type).
- Hooks between the HTML and the scene: `Scene.tsx` looks up `[data-point="focus-N"]` (timeline entries) and `.wk-gallery` (work section). Don't rename them.
- `me.glb` needs: a camera with a clip named `CameraAction` at 24 fps (frame 0 is the hero, frame 50k is stop k, the last frame is the work section), empties `focus-0` to `focus-5`, optionally `focus-works`, and eye meshes with `eye` in their names.
- The work section is pinned and slides sideways. CSS stacks it on phones, on windows under 600px tall and with reduced motion. On the pinned version the cards don't scroll, so check that long lists fit at 1366x640.
- Detail pages render outside `#root`, which is made `inert` while one is open.
- `base: './'` keeps asset paths relative. Prefix runtime paths to files in `public/` with `import.meta.env.BASE_URL`.

## Rules

- Every claim on the page must come from Martim's CV. Don't add metrics, partners or hospital names.
- Never add a phone number, and never commit the CV PDF.
- Use the logos unmodified, on white.
- Keep `LICENSE`, `NOTICE` and the footer credit to Sen Zheng.

## Pinned dependency

`postprocessing` is pinned to 6.37.8: with three 0.169, 6.39 logs a WebGL `glBlitFramebuffer` error every frame. Set blur ranges through `cocMaterial.worldFocusRange`, which means world units in every version.
