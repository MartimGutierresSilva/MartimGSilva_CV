// Keeps the reader's place when the page is refreshed, or when they come back from a paper's link.
// Browsers do this themselves, but too early here: often before React has drawn the page.
const KEY = 'scroll'

function takeSaved(): { hash: string; y: number } | null {
  try {
    const saved = JSON.parse(sessionStorage.getItem(KEY) ?? 'null')
    sessionStorage.removeItem(KEY)
    const [visit] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[]
    return visit?.type === 'reload' || visit?.type === 'back_forward' ? saved : null
  } catch {
    return null // storage is blocked: start at the top
  }
}

let saved = takeSaved()
history.scrollRestoration = 'manual'

window.addEventListener('pagehide', () => {
  try {
    sessionStorage.setItem(KEY, JSON.stringify({ hash: location.hash, y: window.scrollY }))
  } catch {
    // storage is blocked
  }
})

/** Call once the open version is on the page. Only the first call does anything. */
export function restoreScroll() {
  const y = saved?.hash === location.hash ? saved.y : 0
  saved = null
  if (!y) return
  const go = () => window.scrollTo({ top: y, behavior: 'instant' })
  go()
  // The fonts arrive a moment later and shift the text a little. Correct for that, unless the
  // reader has already scrolled on.
  document.fonts.ready.then(() => {
    if (Math.abs(window.scrollY - y) < 100) go()
  })
}
