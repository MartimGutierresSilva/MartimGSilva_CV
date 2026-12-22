import { Suspense, useEffect, useRef, useState } from 'react'
import { Canvas } from '@react-three/fiber'
import {
  motion,
  MotionConfig,
  useScroll,
  useTransform,
  type MotionValue,
} from 'framer-motion'
import * as THREE from 'three'
import Scene from '../scene/Scene'
import ContactLinks from './ContactLinks'
import ErrorBoundary from './ErrorBoundary'
import Footer from './Footer'
import LoadingScreen from './LoadingScreen'
import NoiseOverlay from './NoiseOverlay'
import Resume from './Resume'
import Works from './Works'
import { PROFILE } from '../data/profile'
import { restoreScroll } from '../scroll'

function Hero({
  scrollY,
  cueOpacity,
}: {
  scrollY: MotionValue<number>
  cueOpacity: MotionValue<number>
}) {
  // 0 at the top of the page, 1 after scrolling 60% of a screen. Not tied to the text's
  // position, so longer copy doesn't start out half faded.
  const progress = useTransform(scrollY, [0, window.innerHeight * 0.6], [0, 1])
  const blur = useTransform(progress, [0, 0.5], ['blur(0px)', 'blur(16px)'])
  const opacity = useTransform(progress, [0, 0.5], [1, 0])
  // Parallax: the title rises faster than the text and its letters spread apart.
  const titleY = useTransform(progress, [0, 1], [0, -96])
  const bodyY = useTransform(progress, [0, 1], [0, -52])
  const titleSpacing = useTransform(progress, [0, 1], ['0.01em', '0.42em'])
  return (
    <section className="hero">
      <motion.div className="about" style={{ filter: blur, opacity }}>
        {/* The entrance animation lives on an inner element so that its final opacity
            doesn't override the scroll-driven opacity on the outer one. */}
        <div className="about-intro">
          <motion.h1 className="about-title" style={{ y: titleY, letterSpacing: titleSpacing }}>
            {PROFILE.heroTitle}
          </motion.h1>
          <motion.p className="about-body" style={{ y: bodyY }}>
            {PROFILE.intro}
          </motion.p>
        </div>
      </motion.div>
      <motion.div className="hero-contact" style={{ opacity: cueOpacity }}>
        <ContactLinks />
      </motion.div>
      <motion.div className="scroll-cue" style={{ opacity: cueOpacity }} aria-hidden="true">
        <span className="scroll-cue-label">Scroll</span>
        <span className="scroll-cue-track">
          <span className="scroll-cue-dot" />
        </span>
      </motion.div>
    </section>
  )
}

// preview    the head alone, shown in one half of the first screen
// entering   sliding from that half to the full window
// live       the full page
// hidden     kept in memory while the professional version is open, so switching back is instant
export type Stage = 'preview' | 'entering' | 'live' | 'hidden'

// The interactive version: a fixed 3D scene behind scrollable HTML.
export default function Interactive({ stage }: { stage: Stage }) {
  const [sceneFailed, setSceneFailed] = useState(false)
  useEffect(() => {
    // Next frame, when the work section has its full height
    const id = requestAnimationFrame(restoreScroll)
    return () => cancelAnimationFrame(id)
  }, [])
  const { scrollY } = useScroll()

  // Darkens the 3D scene as the work section scrolls in.
  const worksRef = useRef(null)
  const { scrollYProgress: worksProgress } = useScroll({
    target: worksRef,
    offset: ['start end', 'start center'],
  })
  const fogBg = useTransform(worksProgress, [0, 1], ['rgba(8, 11, 18, 0)', 'rgba(8, 11, 18, 0.41)'])
  // Darkens the scene behind the timeline once the hero is gone.
  const scrimOpacity = useTransform(scrollY, [0, 520], [0, 0.62])
  // Hero-only decoration fades out on scroll.
  const cueOpacity = useTransform(scrollY, [0, 160], [1, 0])
  const heroChromeOpacity = useTransform(scrollY, [0, 280], [1, 0])
  // Frosted strip behind the timeline, off during the hero.
  const vh = window.innerHeight
  const railOpacity = useTransform(scrollY, [vh * 0.5, vh * 1.1], [0, 1])

  return (
    <MotionConfig reducedMotion="user">
      <div className="stage" data-stage={stage}>
        <LoadingScreen skip={sceneFailed} />

        {/* Fixed 3D background. Without WebGL the plain gradient on .scene-bg remains. */}
        <div className="scene-bg" aria-hidden="true">
          <ErrorBoundary onError={() => setSceneFailed(true)}>
            <Canvas
              frameloop={stage === 'hidden' ? 'never' : 'always'}
              shadows={{ type: THREE.PCFShadowMap }}
              dpr={[1, 1.5]}
              camera={{ position: [0, 5, 19], fov: 39, near: 0.1, far: 500 }}
              gl={{
                antialias: false,
                stencil: false,
                depth: true,
                toneMapping: THREE.ACESFilmicToneMapping,
              }}
            >
              <color attach="background" args={['#0a0e16']} />
              <Suspense fallback={null}>
                <Scene />
              </Suspense>
            </Canvas>
          </ErrorBoundary>
        </div>

        <motion.div className="scrim" style={{ opacity: scrimOpacity }} aria-hidden="true" />
        <motion.div className="stage-fog" style={{ background: fogBg }} aria-hidden="true" />
        <motion.div className="glass-rail" style={{ opacity: railOpacity }} aria-hidden="true" />

        {/* Hairline frame, corner marks and small print around the hero. */}
        <motion.div className="hero-chrome" style={{ opacity: heroChromeOpacity }} aria-hidden="true">
          <div className="hero-frame" />
          <span className="hero-mark tl">+</span>
          <span className="hero-mark tr">+</span>
          <span className="hero-mark bl">+</span>
          <span className="hero-mark br">+</span>
          <div className="hero-meta hm-tl">
            <span className="hm-name">{PROFILE.name}</span>
            <span>{PROFILE.role}</span>
          </div>
          <div className="hero-meta hm-tr">{PROFILE.corners.topRight}</div>
          <div className="hero-meta hm-bl">{PROFILE.corners.bottomLeft}</div>
          <div className="hero-meta hm-right">{PROFILE.corners.right}</div>
        </motion.div>

        <ErrorBoundary>
          <NoiseOverlay />
        </ErrorBoundary>

        <div className="content">
          <main>
            <Hero scrollY={scrollY} cueOpacity={cueOpacity} />
            <Resume />
            <Works innerRef={worksRef} />
          </main>
          <Footer />
        </div>
      </div>
    </MotionConfig>
  )
}
