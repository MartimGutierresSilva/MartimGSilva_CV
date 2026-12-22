import { useState } from 'react'
import { motion } from 'framer-motion'
import { FOCUS_POINTS, type FocusPoint } from '../data/focusPoints'
import { RESUME, type ResumeEntry } from '../data/resume'

const EASE = [0.22, 1, 0.36, 1]
const containerV = {
  hidden: {},
  show: { transition: { staggerChildren: 0.09, delayChildren: 0.04 } },
}
const itemV = {
  hidden: { opacity: 0, y: 26 },
  show: { opacity: 1, y: 0, transition: { duration: 0.75, ease: EASE } },
}

function Logo({ logo }: { logo: NonNullable<ResumeEntry['logo']> }) {
  const [missing, setMissing] = useState(false)
  if (missing) return null
  return (
    <motion.span className={logo.large ? 'tl-logo-chip is-large' : 'tl-logo-chip'} variants={itemV}>
      <img
        src={logo.src}
        alt={`${logo.alt} logo`}
        style={{ height: logo.height }}
        onError={() => setMissing(true)}
      />
    </motion.span>
  )
}

function Entry({ entry, point }: { entry: ResumeEntry; point: FocusPoint }) {
  return (
    // Scene.tsx finds the entries through data-point and moves the camera with them.
    <motion.li
      className="tl-entry"
      data-point={point}
      variants={containerV}
      initial="hidden"
      whileInView="show"
      viewport={{ once: true, margin: '-12% 0px -12% 0px' }}
    >
      <motion.span className="tl-dot" variants={itemV} aria-hidden="true" />
      {/* Wraps the text only, so on mobile it can get a card without the entry's tall padding.
          Must stay a plain div: motion variants pass through it, which keeps the stagger. */}
      <div className="tl-body">
        <motion.div className="tl-period" variants={itemV}>
          {entry.period}
        </motion.div>
        {entry.logo && <Logo logo={entry.logo} />}
        <motion.h3 className="tl-place" variants={itemV}>
          {entry.place}
          {entry.placeNote && <span className="tl-place-note">{entry.placeNote}</span>}
        </motion.h3>
        <motion.div className="tl-role" variants={itemV}>
          {entry.role}
        </motion.div>
        {entry.points && (
          <motion.ul className="tl-points" variants={itemV}>
            {entry.points.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </motion.ul>
        )}
      </div>
    </motion.li>
  )
}

export default function Resume() {
  return (
    <section className="resume">
      <motion.h2
        className="resume-title"
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, margin: '-10% 0px' }}
        transition={{ duration: 0.7, ease: EASE }}
      >
        Résumé
      </motion.h2>
      <ol className="timeline">
        {FOCUS_POINTS.map((point) => (
          <Entry key={point} point={point} entry={RESUME[point]} />
        ))}
      </ol>
    </section>
  )
}
