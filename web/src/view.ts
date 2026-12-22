import { useSyncExternalStore } from 'react'

// The site has two versions of the CV on one page. The address says which one is open, so the back
// button works and each version can be linked to directly:
//   (no hash)       first screen, where visitors choose
//   #professional   plain CV
//   #interactive    3D CV
export type View = 'choose' | 'professional' | 'interactive'

function read(): View {
  const hash = window.location.hash.slice(1)
  return hash === 'professional' || hash === 'interactive' ? hash : 'choose'
}

function subscribe(onChange: () => void) {
  window.addEventListener('hashchange', onChange)
  return () => window.removeEventListener('hashchange', onChange)
}

export const useView = () => useSyncExternalStore(subscribe, read)
