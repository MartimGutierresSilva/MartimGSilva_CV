import type { FocusPoint } from './focusPoints'

export interface Position {
  period?: string
  place: string
  /** Full name behind an acronym, or the location. */
  placeNote?: string
  role: string
  /** Shown on a white chip; `height` in px evens out wide and square logos. `large` makes the chip bigger. */
  logo?: { src: string; alt: string; height: number; large?: boolean }
  points?: string[]
}

export interface ResumeEntry extends Position {
  /** Section of the professional version. */
  kind: 'work' | 'education'
  period: string
}

const logo = (file: string, alt: string, height: number, large = false) => ({
  src: `${import.meta.env.BASE_URL}images/${file}`,
  alt,
  height,
  large,
})

// One entry per camera stop, oldest first. Adding or removing an entry means changing
// FOCUS_POINTS in focusPoints.ts and the glb too.
export const RESUME: Record<FocusPoint, ResumeEntry> = {
  'focus-1': {
    kind: 'education',
    period: '2020 – 2023',
    place: 'Universidade Católica Portuguesa',
    placeNote: 'Porto',
    role: 'B.Sc. in Biomedical Engineering',
    logo: logo('ucp.png', 'Universidade Católica Portuguesa', 48),
    points: ['Studied on a full merit scholarship.'],
  },
  'focus-2': {
    kind: 'work',
    period: 'Oct 2021 – Aug 2025',
    place: 'CBQF',
    placeNote: 'Centro de Biotecnologia e Química Fina',
    role: 'AI Researcher',
    logo: logo('cbqf.svg', 'CBQF', 60),
    points: [
      'Combined speech analysis, machine learning and signal processing to detect Alzheimer’s disease, a 5% improvement over the state of the art.',
    ],
  },
  'focus-3': {
    kind: 'work',
    period: 'Sep 2023 – Sep 2024',
    place: 'INESC TEC',
    role: 'AI Research Grant',
    logo: logo('inesctec.svg', 'INESC TEC', 30),
    points: [
      'Researched federated learning for a multimodal model that combines ECG and PCG signals.',
      'My algorithm and pipeline were clinically implemented at a major Portuguese hospital.',
    ],
  },
  'focus-4': {
    kind: 'education',
    period: '2023 – 2025',
    place: 'Universidade Católica Portuguesa',
    placeNote: 'Porto',
    role: 'M.Sc. in Biomedical Engineering · 17.4/20',
    logo: logo('ucp.png', 'Universidade Católica Portuguesa', 48),
    points: [
      'Dissertation graded 20/20: CardioRiskAI, a clinical application for rapid and affordable cardiovascular risk assessment using ECG analysis and machine learning.',
      'My research proposal identified a gap in the literature and led to academic awards, publications and a startup.',
    ],
  },
  'focus-5': {
    kind: 'work',
    period: 'Sep 2024 – Present',
    place: 'Fraunhofer Portugal',
    role: 'AI Researcher',
    logo: logo('fraunhofer.svg', 'Fraunhofer Portugal', 72, true),
    points: [
      'Building a multimodal ICU foundation model, to be implemented at a major Portuguese hospital.',
      'Set up a decentralized glaucoma model in a Portuguese hospital with image analysis, generative AI and federated learning.',
      'Developed a machine learning method that assesses cardiovascular risk from cardiac features.',
    ],
  },
  'focus-6': {
    kind: 'work',
    period: 'Summer 2026',
    place: 'University of Oxford',
    placeNote: 'MultiMeDIA Lab (Multimodal Medical Data Integration & Analysis)',
    role: 'Visiting Researcher',
    logo: logo('oxford.png', 'University of Oxford', 100, true),
  },
}

// Not a camera stop: the professional version shows these as entries, and the 3D version lists
// the points in the "Awards & teaching" card. Add a `period` once the dates are known.
export const TEACHING: Position[] = [
  {
    place: 'FEUP',
    placeNote: 'Faculty of Engineering, University of Porto',
    role: 'Invited Lecturer and Thesis Supervisor',
    logo: logo('feup.png', 'FEUP', 40),
    points: [
      'Lecturer in the Master in Artificial Intelligence (M.IA).',
      'Lecturer in the Data Science and Bio-Data Analytics course.',
      'Supervisor of three master’s students and their theses.',
    ],
  },
  {
    place: 'CBQF',
    placeNote: 'Centro de Biotecnologia e Química Fina',
    role: 'Invited Lecturer',
    logo: logo('cbqf.svg', 'CBQF', 60),
    points: ['Taught machine learning to undergraduate students.'],
  },
]
