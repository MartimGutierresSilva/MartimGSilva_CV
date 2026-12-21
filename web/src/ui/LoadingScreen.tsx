import { useEffect, useRef, useState } from 'react'
import { useProgress } from '@react-three/drei'

// Show the résumé anyway if the 3D files are still loading after this long.
const MAX_WAIT = 15000

// Covers the page with a progress ring until the model and textures are in.
// Fades with CSS transitions and timeouts, so it also finishes in a background tab.
export default function LoadingScreen({ skip }: { skip: boolean }) {
  const { progress } = useProgress()
  const [reached, setReached] = useState(false) // one-way, ignores later batches
  const [hiding, setHiding] = useState(false)
  const [removed, setRemoved] = useState(false)
  // Highest value so far, so the ring never shrinks when more files are queued.
  const peak = useRef(0)
  peak.current = Math.max(peak.current, Math.min(Math.max(progress, 0), 100))

  useEffect(() => {
    if (progress >= 100 || skip) setReached(true)
  }, [progress, skip])

  useEffect(() => {
    const t = setTimeout(() => setReached(true), MAX_WAIT)
    return () => clearTimeout(t)
  }, [])

  useEffect(() => {
    if (!reached) return
    const t1 = setTimeout(() => setHiding(true), 400)
    const t2 = setTimeout(() => setRemoved(true), 1100)
    return () => {
      clearTimeout(t1)
      clearTimeout(t2)
    }
  }, [reached])

  if (removed) return null

  const R = 34
  const C = 2 * Math.PI * R
  const offset = C * (1 - peak.current / 100)

  return (
    <div className={`loading-screen${hiding ? ' is-hidden' : ''}`} aria-hidden="true">
      <div className="loading-ring">
        <svg viewBox="0 0 80 80">
          <circle className="lr-track" cx="40" cy="40" r={R} />
          <circle
            className="lr-arc"
            cx="40"
            cy="40"
            r={R}
            style={{ strokeDasharray: C, strokeDashoffset: offset }}
          />
        </svg>
      </div>
    </div>
  )
}
