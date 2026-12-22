import { lazy, Suspense, useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Stage } from './ui/Interactive'
import Chooser from './ui/Chooser'
import Professional from './ui/Professional'
import ViewSwitch from './ui/ViewSwitch'
import { restoreScroll } from './scroll'
import { useView, type View } from './view'
import './shell.css'

// Holds three.js and the 3D model, so the professional version loads without them.
const Interactive = lazy(() => import('./ui/Interactive'))

// Length of the slide from the first screen into a version; matches --slide in shell.css.
const SLIDE_MS = 700

export default function App() {
  const view = useView()

  // The first screen stays up while it slides away; `settled` follows `view` once that is done.
  const [settled, setSettled] = useState<View>(view)
  useEffect(() => {
    const t = setTimeout(() => setSettled(view), SLIDE_MS)
    return () => clearTimeout(t)
  }, [view])
  const leaving = view !== 'choose' && settled === 'choose'

  // Load the 3D version the first time it is needed, then keep it.
  const [started, setStarted] = useState(view !== 'professional')
  if (view !== 'professional' && !started) setStarted(true)

  // Every switch starts at the top. A refresh keeps its place (Interactive does its own, once loaded).
  const previous = useRef(view)
  useLayoutEffect(() => {
    document.documentElement.dataset.view = view
    if (previous.current !== view) window.scrollTo({ top: 0, behavior: 'instant' })
    else if (view === 'professional') restoreScroll()
    previous.current = view
  }, [view])

  const stage: Stage =
    view === 'choose'
      ? 'preview'
      : view === 'professional'
        ? 'hidden'
        : leaving
          ? 'entering'
          : 'live'

  return (
    <>
      {view !== 'choose' && <ViewSwitch view={view} />}
      {(view === 'choose' || leaving) && <Chooser leavingTo={leaving ? view : undefined} />}
      {view === 'professional' && <Professional />}
      {started && (
        <Suspense
          fallback={
            <div className="stage" data-stage={stage}>
              <div className="loading-screen" />
            </div>
          }
        >
          <Interactive stage={stage} />
        </Suspense>
      )}
    </>
  )
}
