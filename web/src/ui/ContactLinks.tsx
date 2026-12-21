import type { SVGProps } from 'react'
import { CONTACTS, type ContactId } from '../data/profile'

const stroke = {
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 1.8,
  strokeLinecap: 'round',
  strokeLinejoin: 'round',
  'aria-hidden': true,
} as const

function MailIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...stroke} {...props}>
      <rect x="3" y="5" width="18" height="14" rx="2.5" />
      <path d="M3.5 7.5 12 13l8.5-5.5" />
    </svg>
  )
}

function LinkedInIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...stroke} {...props}>
      <path d="M6 10v8M11 18v-8M11 14c0-2.5 1.6-4 3.7-4S18 11.4 18 14v4" strokeWidth={2.4} />
      <circle cx="6" cy="5.9" r="1.5" fill="currentColor" stroke="none" />
    </svg>
  )
}

function ScholarIcon(props: SVGProps<SVGSVGElement>) {
  return (
    <svg {...stroke} {...props}>
      <path d="M12 4 2 9.5 12 15l10-5.5L12 4z" />
      <path d="M6 12v4.5c0 1.4 2.7 2.9 6 2.9s6-1.5 6-2.9V12M22 9.5v5.5" />
    </svg>
  )
}

const ICONS: Record<ContactId, (props: SVGProps<SVGSVGElement>) => JSX.Element> = {
  email: MailIcon,
  linkedin: LinkedInIcon,
  scholar: ScholarIcon,
}

export default function ContactLinks() {
  return (
    <ul className="contact-links">
      {CONTACTS.map(({ id, label, href }) => {
        const Icon = ICONS[id]
        const external = href.startsWith('http')
        return (
          <li key={id}>
            <a
              className="contact-link"
              href={href}
              aria-label={label}
              title={label}
              {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
            >
              <Icon />
            </a>
          </li>
        )
      })}
    </ul>
  )
}
