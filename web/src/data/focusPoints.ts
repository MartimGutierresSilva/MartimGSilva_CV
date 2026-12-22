// Camera stops on the résumé timeline. Each name is an empty object inside
// public/models/me.glb, listed in the order the camera visits them.
// This list is the single source of truth: Scene.tsx uses it to drive the camera and
// data/resume.ts must have exactly one entry per name (TypeScript enforces it).
//
// Frame convention of the glb's `CameraAction` clip (24 fps):
//   frame 0       hero shot (`focus-0`, or the older name `focus-start`)
//   frame 50 * k  timeline stop k (k = 1..M, i.e. FOCUS_POINTS[k - 1])
//   last frame    work section (`focus-works`; falls back to the last timeline stop)
export const FOCUS_POINTS = ['focus-1', 'focus-2', 'focus-3', 'focus-4', 'focus-5', 'focus-6'] as const

export type FocusPoint = (typeof FOCUS_POINTS)[number]

// Frames between two timeline stops in the camera animation.
export const FRAMES_PER_NODE = 50
