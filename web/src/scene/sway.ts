import * as THREE from 'three'

// Secondary motion for the T-shirt and the hair. The head turns (the camera orbits it, and it follows the
// cursor), and cloth and hair trail behind on damped springs: they overshoot, swing back and settle.
// Everything happens in the vertex shaders, in the bust's own units: chin at y = 0, +y up, +z to the viewer.
const SHIRT = {
  frequency: 0.85, // swings per second
  damping: 0.28, // 0 = swings forever, 1 = no overshoot
  limit: 20, // most degrees the shirt can twist
  cursorTurn: 13, // degrees the shoulders turn towards the cursor
  foldDepth: 0.011, // depth of the folds at full twist, in bust units
  hemSwing: 0.035, // how far the hem swings sideways at full speed, in bust units
  tilt: 2, // degrees the shoulders tip while swinging
}
const HAIR = {
  frequency: 1.7,
  damping: 0.16,
  limit: 15, // most degrees the tips can trail behind
  cursorTurn: 16, // degrees of cursor movement the hair feels
  lift: 0.03, // how far the tips lift off the head at full speed, in bust units
  breeze: 1.3, // degrees the tips drift when nothing else moves
}

const SHIRT_GLSL = /* glsl */ `
uniform mat4 uToBust;
uniform mat4 uFromBust;
uniform float uTwist;
uniform float uFold;
uniform float uSwing;
uniform float uTilt;

// Height of the folds at a point: diagonal, pulled from the shoulders in the direction of the twist
float swayFold(vec3 p) {
  float side = uTwist < 0.0 ? -1.0 : 1.0;
  float phase = (p.x * 0.72 * side + p.y) * 23.0 + 1.3 * sin(p.x * 8.0 + 0.6) + 0.9 * sin(p.y * 6.5 + p.z * 5.0) + uTwist * 4.0;
  float patches = 0.55 + 0.45 * sin(p.x * 6.0 * side - p.y * 4.5 + 2.0);
  float below = 1.0 - smoothstep(-0.26, -0.12, p.y);
  float sleeve = 1.0 - 0.6 * smoothstep(0.26, 0.40, abs(p.x)); // shallower there, or the arms look lumpy
  return uFold * patches * below * sleeve * (sin(phase) + 0.25 * sin(2.0 * phase + 1.3));
}

void sway(inout vec3 p, inout vec3 n) {
  float h = swayFold(p);
  float e = 0.004;
  vec3 g = vec3(swayFold(p + vec3(e, 0.0, 0.0)), swayFold(p + vec3(0.0, e, 0.0)), swayFold(p + vec3(0.0, 0.0, e))) - h;
  g /= e;
  p += n * h;
  n = normalize(n - (g - n * dot(g, n)));

  // Twist around the spine: nothing at the collar, all of it from the chest down, a bit more at the hem
  float a = uTwist * (1.0 - smoothstep(-0.34, -0.05, p.y)) * (1.0 + 0.3 * (1.0 - smoothstep(-0.95, -0.35, p.y)));
  mat2 r = mat2(cos(a), -sin(a), sin(a), cos(a));
  p.xz = r * (p.xz - vec2(0.0, -0.205)) + vec2(0.0, -0.205);
  n.xz = r * n.xz;

  // While it moves, the shoulders tip and the hem swings like a bell
  float body = 1.0 - smoothstep(-0.32, -0.07, p.y);
  float t = uTilt * body;
  mat2 s = mat2(cos(t), sin(t), -sin(t), cos(t));
  p.xy = s * (p.xy - vec2(0.0, -0.12)) + vec2(0.0, -0.12);
  n.xy = s * n.xy;
  p.x += uSwing * (1.0 - smoothstep(-0.95, -0.12, p.y));
}
`

const HAIR_GLSL = /* glsl */ `
uniform mat4 uToBust;
uniform mat4 uFromBust;
uniform float uTwist;
uniform float uLift;
uniform float uTime;
uniform float uBreeze;
uniform vec2 uTip;

void sway(inout vec3 p, inout vec3 n) {
  // 0 at the root of a tuft, 1 at its tip
  float w = 1.0 - clamp((uv.y - uTip.x) / uTip.y, 0.0, 1.0);
  w *= w;
  float wind = sin(uTime * 1.1 + p.x * 7.0 + p.y * 4.0) + 0.6 * sin(uTime * 1.9 + p.x * 13.0 - p.z * 6.0);
  float a = (uTwist + uBreeze * wind) * w;
  vec2 c = vec2(0.0, -0.13);
  mat2 r = mat2(cos(a), -sin(a), sin(a), cos(a));
  vec3 out3 = normalize(p - vec3(0.0, 0.5, -0.13));
  p.xz = r * (p.xz - c) + c;
  n.xz = r * n.xz;
  p += out3 * uLift * w;
}
`

type Uniforms = Record<string, { value: any }>

function inject(material: THREE.Material, glsl: string, uniforms: Uniforms, lit: boolean, key: string) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms)
    const bend = /* glsl */ `
      vec3 bustP = (uToBust * vec4(position, 1.0)).xyz;
      vec3 bustN = normalize(mat3(uToBust) * ${lit ? 'objectNormal' : 'normal'});
      sway(bustP, bustN);`
    let code = shader.vertexShader.replace('#include <common>', `#include <common>\n${glsl}`)
    if (lit) {
      code = code.replace(
        '#include <beginnormal_vertex>',
        `#include <beginnormal_vertex>${bend}\nobjectNormal = normalize(mat3(uFromBust) * bustN);`
      )
    }
    shader.vertexShader = code.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>${lit ? '' : bend}\ntransformed = (uFromBust * vec4(bustP, 1.0)).xyz;`
    )
  }
  material.customProgramCacheKey = () => `sway-${key}-${lit}`
}

/** Damped spring that chases a moving goal, in small fixed steps so it behaves the same at any frame rate. */
function createSpring(frequency: number, damping: number) {
  const w = 2 * Math.PI * frequency
  let x: number | null = null
  let v = 0
  return (goal: number, time: number) => {
    if (x === null) x = goal
    const steps = Math.max(1, Math.ceil(time / 0.008))
    const h = time / steps
    for (let i = 0; i < steps; i++) {
      v += (w * w * (goal - x) - 2 * damping * w * v) * h
      x += v * h
    }
    return { x, v }
  }
}

/**
 * Prepares the shirt, collar and hair of a cloned model.
 * Call the returned function once per frame with the camera's heading (radians) and the cursor (-1..1 across).
 */
export function createSway(model: THREE.Object3D) {
  const rad = THREE.MathUtils.degToRad
  const shirt = { uTwist: { value: 0 }, uFold: { value: 0 }, uSwing: { value: 0 }, uTilt: { value: 0 } }
  const hair = { uTwist: { value: 0 }, uLift: { value: 0 }, uTime: { value: 0 }, uBreeze: { value: 0 } }

  model.updateMatrixWorld(true)
  const toModel = model.matrixWorld.clone().invert()
  model.traverse((o: any) => {
    const isHair = o.name === 'hair'
    if (!o.isMesh || !(isHair || /^(shirt|collar)/.test(o.name))) return
    const toBust = toModel.clone().multiply(o.matrixWorld)
    const uniforms: Uniforms = {
      uToBust: { value: toBust },
      uFromBust: { value: toBust.clone().invert() },
      ...(isHair ? hair : shirt),
    }
    if (isHair) {
      // The texture runs from the roots (highest v in the file) to the tips (lowest)
      const v = o.geometry.attributes.uv
      let low = Infinity
      let high = -Infinity
      for (let i = 0; i < v.count; i++) {
        low = Math.min(low, v.getY(i))
        high = Math.max(high, v.getY(i))
      }
      uniforms.uTip = { value: new THREE.Vector2(low, high - low) }
    }
    const [glsl, key] = isHair ? [HAIR_GLSL, 'hair'] : [SHIRT_GLSL, 'shirt']
    // Own copies: the loaded glb is cached and shared
    o.material = o.material.clone()
    inject(o.material, glsl, uniforms, true, key)
    // The shadow has to bend the same way, or the surface would shade itself in patches
    o.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking })
    inject(o.customDepthMaterial, glsl, uniforms, false, key)
  })

  const still = typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true
  const shirtSpring = createSpring(SHIRT.frequency, SHIRT.damping)
  const hairSpring = createSpring(HAIR.frequency, HAIR.damping)
  const soft = (value: number, limit: number) => limit * Math.tanh(value / limit)
  let lastHeading: number | null = null

  return (heading: number, cursorX: number, dt: number) => {
    if (still) return
    const time = Math.min(dt, 0.1)
    if (time <= 0) return
    const turning = lastHeading === null ? 0 : (heading - lastHeading) / time
    lastHeading = heading
    const ease = 1 - Math.exp(-time * 9)

    // The shirt wants to face the same way as the head, plus a turn towards the cursor
    const s = shirtSpring(heading - rad(SHIRT.cursorTurn) * cursorX, time)
    const limit = rad(SHIRT.limit)
    shirt.uTwist.value = soft(heading - s.x, limit)
    shirt.uFold.value = SHIRT.foldDepth * Math.min(1, Math.abs(shirt.uTwist.value) / (0.7 * limit))
    // How fast it twists is what throws the hem to the side and tips the shoulders
    const rate = Math.tanh((turning - s.v) / 1.8)
    shirt.uSwing.value += (SHIRT.hemSwing * rate - shirt.uSwing.value) * ease
    shirt.uTilt.value += (rad(SHIRT.tilt) * rate - shirt.uTilt.value) * ease

    // The hair always comes back to rest, so it only feels changes
    const goal = heading - rad(HAIR.cursorTurn) * cursorX
    const h = hairSpring(goal, time)
    hair.uTwist.value = soft(h.x - goal, rad(HAIR.limit))
    hair.uLift.value += (HAIR.lift * Math.min(1, Math.abs(h.v) / 2.2) - hair.uLift.value) * ease
    hair.uBreeze.value = rad(HAIR.breeze)
    hair.uTime.value += time
  }
}
