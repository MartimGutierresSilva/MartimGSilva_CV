// Name, hero copy and contact links.

export const PROFILE = {
  name: 'Martim Gutierres Silva',
  role: 'AI Researcher',
  heroTitle: 'About Martim',
  intro:
    'I’m Martim Gutierres Silva, an AI researcher at Fraunhofer Portugal. I build multimodal and federated machine learning models for healthcare, including work implemented in Portuguese hospitals.',
  // Small print in the corners of the hero frame.
  corners: {
    topRight: 'CV — 2026',
    bottomLeft: 'ECG · Retina · Speech',
    right: 'Fraunhofer Portugal',
  },
}

export type ContactId = 'email' | 'linkedin' | 'scholar'

export const CONTACTS: { id: ContactId; label: string; href: string }[] = [
  { id: 'email', label: 'Email', href: 'mailto:martimjosesilva@gmail.com' },
  {
    id: 'linkedin',
    label: 'LinkedIn',
    href: 'https://www.linkedin.com/in/martim-gutierres-silva/',
  },
  {
    id: 'scholar',
    label: 'Google Scholar',
    href: 'https://scholar.google.com/citations?user=wTiVlR0AAAAJ',
  },
]
