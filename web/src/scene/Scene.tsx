import { Suspense, useMemo, useRef, useEffect, type MutableRefObject } from 'react'
import { useThree, useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { EffectComposer, Bloom, DepthOfField, SMAA } from '@react-three/postprocessing'
import * as THREE from 'three'
import Env from './Env'
import { createSway } from './sway'
import { FOCUS_POINTS, FRAMES_PER_NODE } from '../data/focusPoints'

const MODEL_URL = `${import.meta.env.BASE_URL}models/me.glb?v=${__MODEL_VERSION__}`
useGLTF.preload(MODEL_URL)

// Focus anchors (focus-* empties in the glb), in timeline order; the list lives in data/focusPoints.ts
const POINTS = FOCUS_POINTS as readonly string[]
const M = POINTS.length // number of timeline stops (= résumé entries), derived from the list
const RESUME_FRAMES = M * FRAMES_PER_NODE // frames used by the timeline: stop k sits at frame k * FRAMES_PER_NODE
const WORKS_ENTRANCE = 50 // frames used while the works gallery slides in from the bottom
const FPS = 24 // all clips share one 24 fps timeline; the camera clip's length is read at runtime (see totalFrames)
const NODE_LINE = 0.3 // a stop is reached when its entry's top hits this height of the viewport (30% from the top)

// Background sphere around the camera with a vertical gradient
function GradientBackground() {
  // The glb camera is narrow (~23 deg) and only sees a band of the gradient; steepness stretches it to fit
  const top = '#6f906f'
  const bottom = '#dbd3b5'
  const steep = 1.4

  const uniforms = useMemo(
    () => ({
      uTop: { value: new THREE.Color() },
      uBottom: { value: new THREE.Color() },
      uSteep: { value: 1 },
    }),
    []
  )
  uniforms.uTop.value.set(top)
  uniforms.uBottom.value.set(bottom)
  uniforms.uSteep.value = steep

  return (
    <mesh scale={100}>
      <sphereGeometry args={[1, 32, 32]} />
      <shaderMaterial
        side={THREE.BackSide}
        depthWrite={false}
        uniforms={uniforms}
        vertexShader={/* glsl */ `
          varying vec3 vDir;
          void main() {
            vDir = normalize(position);
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `}
        fragmentShader={/* glsl */ `
          uniform vec3 uTop;
          uniform vec3 uBottom;
          uniform float uSteep;
          varying vec3 vDir;
          void main() {
            // stretch around the horizon (y=0) so a narrow field of view still shows the full gradient
            float t = clamp(vDir.y * uSteep * 0.5 + 0.5, 0.0, 1.0);
            gl_FragColor = vec4(mix(uBottom, uTop, t), 1.0);
          }
        `}
      />
    </mesh>
  )
}

// All lights (HDRI environment + hemisphere + key/fill directional)
function Lights() {
  const c = {
    envIntensity: 0.55,
    hemiIntensity: 1.0,
    hemiSky: '#ffffff',
    hemiGround: '#404040',
    keyIntensity: 1.9,
    keyColor: '#ffd9c6',
    keyPos: [5, 8, 5] as [number, number, number],
    fillIntensity: 1.8,
    fillColor: '#9fc6ff',
    fillPos: [-5, 4, -4] as [number, number, number],
  }

  return (
    <>
      <Env
        intensity={c.envIntensity}
        rotationX={0}
        rotationY={0}
        rotationZ={0}
        asBackground={false}
        bgIntensity={0.4}
        bgBlur={0}
      />
      <hemisphereLight args={[c.hemiSky, c.hemiGround, c.hemiIntensity]} />
      <directionalLight
        position={c.keyPos}
        intensity={c.keyIntensity}
        color={c.keyColor}
        castShadow
        shadow-mapSize={[2048, 2048]}
      />
      <directionalLight position={c.fillPos} intensity={c.fillIntensity} color={c.fillColor} />
    </>
  )
}

// me.glb: model + its own camera animation (scrubbed by scroll) + autofocus + eyes that follow the cursor
function Man2({
  focusRef,
  frameRef,
  dofBokehRef,
  dofRangeRef,
}: {
  focusRef: MutableRefObject<THREE.Vector3>
  frameRef: MutableRefObject<number>
  dofBokehRef: MutableRefObject<number>
  dofRangeRef: MutableRefObject<number>
}) {
  const posX = 0
  const posY = 0.4
  const posZ = -0.7
  const scale = 2.25
  const rotationY = 0

  // mobilePullback: on mobile, move the camera away from the focus point by this factor (1 = unchanged)
  // stickerRoom: on desktop, half the width a sticker needs beside the timeline text, as a share of the window height
  // mobileTimelineLift: on mobile, how far the sticker moves up during the timeline, as a share of the distance (0 = off)
  const cam = {
    damping: 0.1,
    dwell: 0.35,
    parallax: 4,
    parallaxEase: 0.1,
    mobilePullback: 1.4,
    stickerRoom: 0.34,
    mobileTimelineLift: 0.13,
  }

  const eye = {
    enabled: true,
    gain: 3,
    maxYaw: 15,
    maxPitch: 8,
    limitYaw: 24, // hard stops, so the iris never rolls out of the eyelids in close-ups
    limitPitch: 10,
    invertX: false,
    invertY: false,
    smooth: 0.44,
    crossEye: 0, // degrees the eyes turn inwards when the cursor is close (0 = always parallel)
    crossRadius: 0.25,
  }

  const get = useThree((s) => s.get)
  const { scene, animations } = useGLTF(MODEL_URL)

  // Clone the model; collect the eyes, focus anchors, glb camera and per-anchor depth of field settings
  const { model, eyes, points, startPoint, glbCam, focusNode, dof } = useMemo(() => {
    const clone = scene.clone(true)
    const eyes: any[] = []
    const pmap: Record<string, any> = {}
    let startPoint: any = null
    let glbCam: any = null
    let focusNode: any = null
    clone.traverse((o: any) => {
      if (o.isMesh) {
        // Stickers are transparent quads: their shadow would be a rectangle, not the logo's outline
        // Fine hairs (beard, brows, lashes) would only cast speckles, and the film over the eyes is a painted shadow
        o.castShadow = !/^(sticker|beard|brows|lash|lid)/.test(o.name)
        o.receiveShadow = true
        // Slightly off-white, so bloom doesn't wash out the logos
        if (o.name.startsWith('sticker')) o.material.color.setScalar(0.8)
      }
      if (o.isCamera) glbCam = o
      // Hero anchor: accepts focus-start or focus-0
      if (o.name === 'focus-start' || o.name === 'focus-0') startPoint = o
      if (o.name === 'focus-works') focusNode = o
      if (POINTS.includes(o.name)) pmap[o.name] = o
      // three.js loads an eye with several materials as a group whose children repeat its name. Only the
      // outermost object may turn: rotating the children as well makes the two eyes drift apart.
      if (/eye/i.test(o.name) && !/eye/i.test(o.parent?.name ?? '')) {
        // Smooth shading: recompute vertex normals and turn flatShading off
        if (o.isMesh) {
          o.geometry.computeVertexNormals()
          const mats = Array.isArray(o.material) ? o.material : [o.material]
          mats.forEach((m: any) => {
            m.flatShading = false
            m.needsUpdate = true
          })
        }
        eyes.push({ obj: o, base: o.quaternion.clone(), x: o.position.x })
      }
    })
    // Left/right from local x: leftmost eye sx=-1, rightmost sx=+1 (direction for going cross-eyed)
    if (eyes.length > 1) {
      const xs = eyes.map((e) => e.x)
      const min = Math.min(...xs)
      const max = Math.max(...xs)
      const mid = (min + max) / 2
      eyes.forEach((e) => {
        e.sx = e.x < mid ? -1 : 1
      })
    } else {
      eyes.forEach((e) => (e.sx = 0))
    }
    const pts = POINTS.map((n) => pmap[n] || null)
    // Works anchor: focus-works if present, otherwise the last timeline anchor
    const works = focusNode || pts[pts.length - 1] || null
    // Hero anchor: focus-start / focus-0, otherwise the first timeline anchor
    const start = startPoint || pts[0] || null
    // Optional per-anchor depth of field from glb extras (written by intro3d): dofBokeh, dofFocusRange,
    // dofEnabled (off = bokeh 0). Without them, Post2 uses its own frame-based blend.
    const ud = (o: any): any => o?.userData ?? {}
    const hasDofParams = [...pts, start, works].some((o) => ud(o).dofBokeh !== undefined)
    const effBokeh = (o: any): number => (ud(o).dofEnabled === false ? 0 : (ud(o).dofBokeh ?? 0))
    const effRange = (o: any): number => ud(o).dofFocusRange ?? 0
    return {
      model: clone,
      eyes,
      points: pts,
      startPoint: start,
      glbCam,
      focusNode: works,
      dof: {
        has: hasDofParams,
        bokeh: pts.map(effBokeh),
        range: pts.map(effRange),
        startBokeh: effBokeh(start),
        startRange: effRange(start),
        worksBokeh: effBokeh(works),
        worksRange: effRange(works),
      },
    }
  }, [scene])

  // The T-shirt and the hair trail behind when the head turns (settings in sway.ts)
  const sway = useMemo(() => createSway(model), [model])

  // Total camera frames, read from the CameraAction clip (fallback: longest clip, then a default).
  // The works section uses frames [RESUME_FRAMES, totalFrames], however long that is.
  const totalFrames = useMemo(() => {
    const clips: any[] = animations || []
    const cam = clips.find((c: any) => c.name === 'CameraAction')
    const clip = cam || (clips.length ? clips.reduce((a, b) => (b.duration > a.duration ? b : a)) : null)
    return clip ? Math.round(clip.duration * FPS) : RESUME_FRAMES + 2 * WORKS_ENTRANCE
  }, [animations])

  // Mixer: every clip is attached, then scrubbed by setting time + update(0)
  const mixer = useMemo(() => new THREE.AnimationMixer(model), [model])
  const actions = useRef<any[]>([])
  useEffect(() => {
    if (!animations || animations.length === 0) return
    mixer.stopAllAction()
    actions.current = animations.map((clip) => {
      const a = mixer.clipAction(clip)
      a.play()
      a.paused = true
      return { action: a, duration: clip.duration }
    })
    return () => {
      mixer.stopAllAction()
      actions.current = []
    }
  }, [mixer, animations])

  // Don't switch the active camera (post-processing would keep the old near/far and blur everything).
  // Copy the glb camera's world transform and fov onto the default camera each frame instead.

  // Mouse input on window (smouse is the eased value)
  const mouse = useRef({ x: 0, y: 0 })
  const smouse = useRef({ x: 0, y: 0 })
  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      // Relative to the canvas, which is off-centre on the first screen
      const rect = get().gl.domElement.getBoundingClientRect()
      mouse.current.x = ((e.clientX - rect.left) / rect.width) * 2 - 1
      mouse.current.y = -(((e.clientY - rect.top) / rect.height) * 2 - 1)
    }
    window.addEventListener('mousemove', onMove)
    return () => window.removeEventListener('mousemove', onMove)
  }, [get])

  // Mobile / touch has no cursor to follow: leave the eyes looking straight ahead.
  // Coarse pointer or a narrow viewport (<= 640px, same breakpoint as the CSS).
  const isMobile = useRef(
    typeof window !== 'undefined' &&
      (window.matchMedia?.('(pointer: coarse)').matches === true ||
        window.innerWidth <= 640)
  )

  // Timeline entry DOM elements (decide which stop is playing)
  const anchorEls = useRef<any>(null)
  // Works gallery DOM element (decides the frame during the works section)
  const galleryEl = useRef<any>(null)

  // Reused objects, to avoid allocating every frame
  const frameSmooth = useRef(0)
  const posA = useRef(new THREE.Vector3())
  const posB = useRef(new THREE.Vector3())

  const tmpEuler = useRef(new THREE.Euler(0, 0, 0, 'YXZ'))
  const tmpQuat = useRef(new THREE.Quaternion())
  const desiredQuat = useRef(new THREE.Quaternion())
  const tmpVec = useRef(new THREE.Vector3())

  // For copying the glb camera's world transform
  const camPos = useRef(new THREE.Vector3())
  const camQuat = useRef(new THREE.Quaternion())
  const camScl = useRef(new THREE.Vector3())
  const paraEuler = useRef(new THREE.Euler(0, 0, 0, 'YXZ'))
  const paraQuat = useRef(new THREE.Quaternion())

  useFrame((_, dt) => {
    const a = 1 - Math.pow(cam.damping, dt)

    // 1) Continuous index s from the entries' document positions:
    //    s = -1 at the top of the page, 0 at the first stop, 1 at the second, and so on
    if (!anchorEls.current) {
      anchorEls.current = POINTS.map((n) => document.querySelector(`[data-point="${n}"]`))
    }
    const els = anchorEls.current
    // Dwell: near a stop, s holds still for part of the scroll and moves quickly in between.
    // This only changes the scroll -> s pacing; the glb animation stays linear in s.
    const d = THREE.MathUtils.clamp(cam.dwell, 0, 0.49)
    const dwell = (t: number) => {
      if (d <= 0) return t
      if (t < d) return 0
      if (t > 1 - d) return 1
      return THREE.MathUtils.smoothstep((t - d) / (1 - 2 * d), 0, 1)
    }
    let sTarget = THREE.MathUtils.clamp(frameSmooth.current / FRAMES_PER_NODE - 1, -1, M - 1)
    if (els && els.length === M && els.every(Boolean)) {
      // The reference line sits at NODE_LINE; entries are measured by their top (the text), not their padding
      const refLine = window.scrollY + window.innerHeight * NODE_LINE
      const tops = els.map((el: any) => el.getBoundingClientRect().top + window.scrollY)
      if (refLine <= tops[0]) {
        // Page top -> first stop: s = -1 (frame 0) at scrollY 0, s = 0 when the first entry reaches the line
        const heroScroll = Math.max(1, tops[0] - window.innerHeight * NODE_LINE)
        sTarget = -1 + dwell(THREE.MathUtils.clamp(window.scrollY / heroScroll, 0, 1))
      } else if (refLine >= tops[M - 1]) {
        sTarget = M - 1
      } else {
        for (let i = 0; i < M - 1; i++) {
          if (refLine <= tops[i + 1]) {
            const t = (refLine - tops[i]) / Math.max(1, tops[i + 1] - tops[i])
            sTarget = i + dwell(t)
            break
          }
        }
      }
    }
    // 2) Compute one target frame for timeline and works (both give RESUME_FRAMES at the seam, so it is
    //    continuous), then ease the final frame once. Timeline: 0..RESUME_FRAMES.
    //    Works: gallery slides in, then the first card moves sideways, until the last frame.
    let frameTarget = THREE.MathUtils.clamp((sTarget + 1) * FRAMES_PER_NODE, 0, RESUME_FRAMES)
    let inWorks = false
    if (!galleryEl.current) galleryEl.current = document.querySelector('.wk-gallery')
    if (galleryEl.current) {
      const ih = window.innerHeight
      const rectTop = galleryEl.current.getBoundingClientRect().top
      const range = Math.max(0, galleryEl.current.offsetHeight - ih)
      if (rectTop < ih) {
        inWorks = true
        // Frame at which the gallery fully covers the screen, capped at the clip length
        const entranceEnd = Math.min(RESUME_FRAMES + WORKS_ENTRANCE, totalFrames)
        if (rectTop > 0) {
          // Gallery sliding up from the bottom (rectTop = ih) to full cover (rectTop = 0)
          const pA = THREE.MathUtils.clamp(1 - rectTop / ih, 0, 1)
          frameTarget = RESUME_FRAMES + (entranceEnd - RESUME_FRAMES) * pA
        } else {
          // Pinned: the first 100vw of sideways movement plays the rest of the clip, then holds the last frame.
          // Vertical scroll and sideways movement are 1:1 in px, so 100vw = innerWidth px
          const scrolled = THREE.MathUtils.clamp(-rectTop, 0, range)
          const pB = THREE.MathUtils.clamp(scrolled / window.innerWidth, 0, 1)
          frameTarget = entranceEnd + (totalFrames - entranceEnd) * pB
        }
      }
    }
    // Easing fades out while the gallery slides in, then the camera follows the scroll directly
    const smoothOff = THREE.MathUtils.smoothstep(frameTarget, RESUME_FRAMES, RESUME_FRAMES + WORKS_ENTRANCE)
    const aEff = THREE.MathUtils.lerp(a, 1, smoothOff)
    frameSmooth.current += (frameTarget - frameSmooth.current) * aEff
    const frame = frameSmooth.current
    // All clips share the timeline: time = frame / FPS, capped at each clip's own length
    // (shorter clips hold their last frame while CameraAction runs to totalFrames)
    if (actions.current.length) {
      const t = frame / FPS
      for (const { action: act, duration } of actions.current) {
        act.time = Math.min(t, duration)
      }
      mixer.update(0)
    }
    if (frameRef) frameRef.current = frame

    // Index used for focusing, derived from the eased frame so focus and camera stay in sync
    const s = THREE.MathUtils.clamp(frame / FRAMES_PER_NODE - 1, -1, M - 1)

    // 3) Autofocus: focus-works in the works section, interpolated focus anchors in the timeline
    //    (world positions are read after mixer.update, so they match this frame)
    if (focusRef) {
      if (inWorks && focusNode) {
        focusNode.getWorldPosition(focusRef.current)
      } else if (s < 0 && startPoint && points[0]) {
        startPoint.getWorldPosition(posA.current)
        points[0].getWorldPosition(posB.current)
        focusRef.current.lerpVectors(posA.current, posB.current, THREE.MathUtils.clamp(s + 1, 0, 1))
      } else {
        const sc = THREE.MathUtils.clamp(s, 0, M - 1)
        const iA = Math.floor(sc)
        const iB = Math.min(iA + 1, M - 1)
        const f = sc - iA
        if (points[iA] && points[iB]) {
          points[iA].getWorldPosition(posA.current)
          points[iB].getWorldPosition(posB.current)
          focusRef.current.lerpVectors(posA.current, posB.current, f)
        }
      }
    }

    // 3b) Depth of field: interpolate per-anchor settings if the glb has them and pass them to Post2;
    //     otherwise write -1 so Post2 uses its frame-based blend.
    if (dofBokehRef && dofRangeRef) {
      if (!dof.has) {
        dofBokehRef.current = -1
      } else {
        const sample = (arr: number[], sv: number, wv: number): number => {
          if (inWorks) return wv
          if (s < 0) return THREE.MathUtils.lerp(sv, arr[0] ?? sv, THREE.MathUtils.clamp(s + 1, 0, 1))
          const sc = THREE.MathUtils.clamp(s, 0, M - 1)
          const iA = Math.floor(sc)
          const iB = Math.min(iA + 1, M - 1)
          return THREE.MathUtils.lerp(arr[iA] ?? 0, arr[iB] ?? 0, sc - iA)
        }
        dofBokehRef.current = sample(dof.bokeh, dof.startBokeh, dof.worksBokeh)
        // Scale focusRange with the model group so the sharp area matches what was authored
        dofRangeRef.current = sample(dof.range, dof.startRange, dof.worksRange) * scale
      }
    }

    // 2b) Copy the glb camera to the default camera and add mouse parallax that orbits the focus point
    const camera: any = get().camera
    if (glbCam && camera.isPerspectiveCamera) {
      glbCam.updateWorldMatrix(true, false)
      glbCam.matrixWorld.decompose(camPos.current, camQuat.current, camScl.current)
      // Ease towards the mouse position
      const me = 1 - Math.pow(cam.parallaxEase, dt)
      smouse.current.x += (mouse.current.x - smouse.current.x) * me
      smouse.current.y += (mouse.current.y - smouse.current.y) * me
      const ax = THREE.MathUtils.degToRad(cam.parallax)
      paraEuler.current.set(-smouse.current.y * ax, -smouse.current.x * ax, 0)
      paraQuat.current.setFromEuler(paraEuler.current)
      // Rotate position and orientation around the focus point: it stays put, only the surroundings move
      tmpVec.current
        .copy(camPos.current)
        .sub(focusRef.current)
        .applyQuaternion(paraQuat.current)
      // Mobile: pull back along focus -> camera, so the subject is smaller with more room around it
      if (isMobile.current) tmpVec.current.multiplyScalar(cam.mobilePullback)
      tmpVec.current.add(focusRef.current)
      camera.position.copy(tmpVec.current)
      camera.quaternion.multiplyQuaternions(paraQuat.current, camQuat.current)
      // Timeline: the sticker sits in the middle of the screen, unless the text needs the room.
      // Fades in after the hero (s: -0.8 -> 0.3) and out with smoothOff in the works section.
      const tlWeight = THREE.MathUtils.smoothstep(s, -0.8, 0.3) * (1 - smoothOff)
      if (tlWeight > 0) {
        const dist = camera.position.distanceTo(focusRef.current)
        if (isMobile.current) {
          // Lower the camera, so the sticker shows above the full-width text
          camera.translateY(-dist * cam.mobileTimelineLift * tlWeight)
        } else {
          // Narrow windows: move the camera right, so the sticker stays left of the text (.timeline in styles.css)
          const { innerWidth: w, innerHeight: h } = window
          const textLeft = w * 0.96 - Math.min(480, w * 0.9)
          const overlap = Math.max(0, w / 2 + cam.stickerRoom * h - textLeft)
          const worldPerPixel = (2 * dist * Math.tan(THREE.MathUtils.degToRad(glbCam.fov / 2))) / h
          camera.translateX(overlap * worldPerPixel * tlWeight)
        }
      }
      if (camera.fov !== glbCam.fov) {
        camera.fov = glbCam.fov
        camera.updateProjectionMatrix()
      }
      camera.getWorldDirection(tmpVec.current)
      sway(Math.atan2(-tmpVec.current.x, -tmpVec.current.z), isMobile.current ? 0 : smouse.current.x, dt)
    }

    // 4) Eyes follow the cursor (projected with the active camera); skipped on mobile / touch
    if (!eye.enabled || eyes.length === 0 || isMobile.current) return
    const sx = eye.invertX ? -1 : 1
    const sy = eye.invertY ? -1 : 1

    let ax = 0
    let ay = 0
    for (const e of eyes) {
      e.obj.getWorldPosition(tmpVec.current).project(camera)
      ax += tmpVec.current.x
      ay += tmpVec.current.y
    }
    ax /= eyes.length
    ay /= eyes.length

    const mx = mouse.current.x - ax
    const my = mouse.current.y - ay
    const clampDeg = (v: number, limit: number) =>
      THREE.MathUtils.degToRad(THREE.MathUtils.clamp(v, -limit, limit))
    const yawBase = clampDeg(sx * mx * eye.maxYaw * eye.gain, eye.limitYaw)
    const pitch = clampDeg(sy * -my * eye.maxPitch * eye.gain, eye.limitPitch)

    const dist = Math.hypot(mx, my)
    const convWeight = THREE.MathUtils.clamp(1 - dist / eye.crossRadius, 0, 1)
    const convRad = THREE.MathUtils.degToRad(eye.crossEye) * convWeight

    for (const e of eyes) {
      const yaw = yawBase - e.sx * convRad
      tmpEuler.current.set(pitch, yaw, 0)
      tmpQuat.current.setFromEuler(tmpEuler.current)
      desiredQuat.current.copy(tmpQuat.current).multiply(e.base)
      e.obj.quaternion.slerp(desiredQuat.current, eye.smooth)
    }
  })

  return (
    <group
      position={[posX, posY, posZ]}
      rotation={[0, (rotationY * Math.PI) / 180, 0]}
      scale={scale}
    >
      <primitive object={model} />
    </group>
  )
}

// Post-processing: DepthOfField -> Bloom -> SMAA.
// Focus follows focusRef each frame; close-ups use a tighter sharp range and stronger blur.
function Post2({
  focusRef,
  frameRef,
  dofBokehRef,
  dofRangeRef,
}: {
  focusRef: MutableRefObject<THREE.Vector3>
  frameRef: MutableRefObject<number>
  dofBokehRef: MutableRefObject<number>
  dofRangeRef: MutableRefObject<number>
}) {
  const post = {
    bloomIntensity: 0.6,
    bloomThreshold: 0.82,
    dof: true,
    startBokeh: 7.4,
    startRange: 2.0,
    focusBokeh: 11.0,
    focusRange: 0.5,
    startBlendFrame: 48,
    endBlendFrame: RESUME_FRAMES - 50, // back to the opening depth of field around the last stop
  }

  const dofRef = useRef<any>(null)
  useFrame(() => {
    const e = dofRef.current
    if (!e) return
    if (e.target && focusRef) e.target.copy(focusRef.current)
    // w=1 uses the "start" settings, w=0 the "focus" settings.
    // The hero and the last stop use "start"; the stops in between use "focus".
    const f = frameRef ? frameRef.current : 0
    const wStart = 1 - THREE.MathUtils.smoothstep(f, 0, post.startBlendFrame)
    const wEnd = THREE.MathUtils.smoothstep(f, post.endBlendFrame, RESUME_FRAMES)
    const w = Math.max(wStart, wEnd)
    if (dofBokehRef && dofBokehRef.current >= 0) {
      // The glb has per-anchor settings: use them as they are (bokeh 0 = off at that point).
      e.bokehScale = dofBokehRef.current
      if (e.cocMaterial) e.cocMaterial.worldFocusRange = Math.max(1e-4, dofRangeRef ? dofRangeRef.current : post.focusRange)
    } else {
      // No per-anchor settings: blend between the two presets.
      e.bokehScale = THREE.MathUtils.lerp(post.focusBokeh, post.startBokeh, w)
      if (e.cocMaterial) e.cocMaterial.worldFocusRange = THREE.MathUtils.lerp(post.focusRange, post.startRange, w)
    }
  })

  return (
    <EffectComposer multisampling={0} stencilBuffer={false} depthBuffer>
      {(post.dof ? (
        <DepthOfField
          ref={dofRef}
          target={[0, 1.3, 0]}
          worldFocusRange={post.focusRange}
          bokehScale={post.focusBokeh}
          height={480}
        />
      ) : null) as any}
      <Bloom
        mipmapBlur
        intensity={post.bloomIntensity}
        luminanceThreshold={post.bloomThreshold}
        luminanceSmoothing={0.3}
      />
      <SMAA />
    </EffectComposer>
  )
}

// Scene root: shows me.glb, with the camera driven by its animation and the scroll
export default function Scene() {
  const focusRef = useRef(new THREE.Vector3(0, 1.3, 0))
  const frameRef = useRef(0)
  // Per-anchor depth of field: written by Man2 and read by Post2 every frame. dofBokeh = -1 means "not set".
  const dofBokehRef = useRef(-1)
  const dofRangeRef = useRef(0.15)
  return (
    <>
      <GradientBackground />

      <Suspense fallback={null}>
        <Lights />
        <Man2 focusRef={focusRef} frameRef={frameRef} dofBokehRef={dofBokehRef} dofRangeRef={dofRangeRef} />
      </Suspense>

      <Post2 focusRef={focusRef} frameRef={frameRef} dofBokehRef={dofBokehRef} dofRangeRef={dofRangeRef} />
    </>
  )
}
