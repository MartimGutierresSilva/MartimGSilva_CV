import type { View } from '../view'

const VERSIONS: { view: View; label: string }[] = [
  { view: 'professional', label: 'Professional' },
  { view: 'interactive', label: 'Interactive' },
]

// Switches between the two versions. Same place on both, so it can be clicked back and forth.
export default function ViewSwitch({ view }: { view: View }) {
  return (
    <nav className="view-switch" data-view={view} aria-label="Version of this CV">
      {VERSIONS.map((v) => (
        <a key={v.view} href={`#${v.view}`} aria-current={v.view === view ? 'page' : undefined}>
          {v.label}
        </a>
      ))}
    </nav>
  )
}
