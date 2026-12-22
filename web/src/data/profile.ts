// Name, hero copy and contact links.

export const PROFILE = {
  name: 'Martim Gutierres Silva',
  role: 'AI Researcher',
  heroTitle: 'About Martim',
  intro:
    'I’m Martim Gutierres Silva, an AI researcher at Fraunhofer Portugal. I specialize in multimodality, foundation models, causality and agentic AI, with a deep interest in healthcare applications.',
  // Opening paragraph of the professional version.
  summary:
    'I am an AI researcher at Fraunhofer Portugal with 7 years of experience in fundamental and applied AI research and 7 published papers. I specialize in multimodality, foundation models, causality and agentic AI, with a deep interest in healthcare applications. My work has won best thesis and best paper awards. I lecture two AI courses at FEUP, supervise three master’s students, and was a visiting researcher at the University of Oxford in summer 2026.',
  photo: 'images/martim.jpg',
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
