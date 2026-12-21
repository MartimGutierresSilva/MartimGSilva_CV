import { CONTACTS } from '../data/profile'
import ContactLinks from './ContactLinks'

const email = CONTACTS.find((c) => c.id === 'email')

export default function Footer() {
  return (
    <footer className="site-footer" id="contact">
      <h2 className="site-footer-title">Get in touch</h2>
      {email && (
        <a className="site-footer-email" href={email.href}>
          {email.href.replace('mailto:', '')}
        </a>
      )}
      <ContactLinks />
      {/* Sen's code is MIT licensed; please keep this credit. */}
      <p className="site-footer-credit">
        Original 3D portfolio code by{' '}
        <a href="https://about.senbuzy.com" target="_blank" rel="noopener noreferrer">
          Sen Zheng
        </a>
      </p>
    </footer>
  )
}
