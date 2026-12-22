import { useLayoutEffect, useRef, useState } from 'react'
import { PROFILE } from '../data/profile'
import type { View } from '../view'
import Professional from './Professional'

// The professional page is laid out at this width, then scaled down to fit its half.
const sheetWidth = () => (window.innerWidth <= 640 ? 480 : 1100)

function ProfessionalPreview() {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ width: sheetWidth(), scale: 0 })
  useLayoutEffect(() => {
    const el = ref.current
    if (!el) return
    el.inert = true // a picture of the page: nothing in it can be clicked or focused
    const measure = () => {
      const width = sheetWidth()
      setSize({ width, scale: el.clientWidth / width })
    }
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])
  return (
    <div className="choose-sheet" ref={ref} aria-hidden="true">
      <div style={{ width: size.width, transform: `scale(${size.scale})` }}>
        <Professional />
      </div>
    </div>
  )
}

// First screen: one half per version. The 3D head on the right is the real scene, placed there by
// .stage in shell.css.
export default function Chooser({ leavingTo }: { leavingTo?: View }) {
  return (
    <main className="choose" data-leaving={leavingTo}>
      <h1 className="visually-hidden">{PROFILE.name}: choose a version of my CV</h1>
      <section className="choose-half choose-professional">
        <ProfessionalPreview />
        <a className="choose-link" href="#professional">
          <h2 className="choose-title">Professional</h2>
          <p className="choose-text">My CV on one page: experience, publications and awards.</p>
          <span className="choose-button">Open the CV</span>
        </a>
      </section>
      <section className="choose-half choose-interactive">
        <a className="choose-link" href="#interactive">
          <h2 className="choose-title">Interactive</h2>
          <p className="choose-text">The same CV, told by a 3D version of me as you scroll.</p>
          <span className="choose-button">Open the 3D version</span>
        </a>
      </section>
    </main>
  )
}
