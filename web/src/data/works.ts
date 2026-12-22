import { TEACHING } from './resume'

// The "Work" section: four cards, each with a list of rows. The professional version shows the same rows.
//
// A row opens a detail page when `slug` matches src/content/works/<slug>.md,
// links out when it only has `link`, and is plain text otherwise.

export interface WorkItem {
  name: string
  /** Highlighted text on the right, usually a year. */
  meta?: string
  /** Quieter text on the right: venue, organisation. */
  note?: string
  slug?: string
  link?: string
  /** Language of `name` when it isn't English. */
  lang?: string
}

export interface WorkGroup {
  heading: string
  items?: WorkItem[]
  chips?: string[]
}

export interface WorkSection {
  id: string
  no: string
  title: string
  tagline: string
  /** File in public/works/covers/. */
  cover: string
  /** Puts the cover next to the title, leaving more room for a long list. */
  compact?: boolean
  items?: WorkItem[]
  groups?: WorkGroup[]
}

export const WORKS_TITLE = 'Work'
// The professional version lists this group under Education.
export const EDUCATION_HEADING = 'Education & certificates'
// ... and shows this one as entries with logos, straight from TEACHING.
export const TEACHING_HEADING = 'Teaching'

export const SECTIONS: WorkSection[] = [
  {
    id: 'research',
    no: '01',
    title: 'Research',
    tagline: 'Machine learning for healthcare',
    cover: 'research.jpg',
    items: [
      {
        name: 'Multimodal ICU foundation model',
        meta: 'Ongoing',
        note: 'Fraunhofer Portugal',
        slug: 'icu-foundation-model',
      },
      {
        name: 'Decentralized glaucoma model',
        note: 'Fraunhofer Portugal',
        slug: 'glaucoma',
      },
      {
        name: 'CardioRiskAI: cardiovascular risk from an ECG',
        note: 'M.Sc. dissertation',
        slug: 'cardioriskai',
      },
      {
        name: 'Federated learning on ECG and PCG signals',
        note: 'INESC TEC',
        slug: 'ecg-pcg',
      },
      {
        name: 'Detecting Alzheimer’s disease from speech',
        note: 'CBQF',
        slug: 'alzheimers-speech',
      },
    ],
  },
  {
    id: 'publications',
    no: '02',
    title: 'Publications',
    tagline: 'Journal and conference papers',
    cover: 'publications.jpg',
    compact: true,
    items: [
      {
        name: 'Controllable Biomarker Synthetic Augmentation for Glaucoma Classification Across Multiple Fundus Cohorts',
        note: 'JMIR AI',
        meta: '2026',
      },
      {
        name: 'Federated Learning Strategies in Diabetic Retinopathy Classification: the Impact of Aggregation and Data Splitting on Model Fine-tuning',
        note: 'Computer Methods and Programs in Biomedicine',
        meta: '2026',
      },
      {
        name: 'Fast & Non-Invasive Cardiovascular Risk Assessment via ECG Analysis using Machine Learning',
        note: 'RECPAD, pp. 23–24',
        meta: '2025',
        link: 'https://aprp.pt/en/recpad-publications/',
      },
      {
        name: 'CardioRiskAI: A Clinical Application using AI to Analyze ECG for Cardiovascular Risk Assessment',
        note: 'European Journal of Heart Failure',
        meta: '2025',
        link: 'https://hdl.handle.net/10400.14/57147',
      },
      {
        name: 'A Comparative Analysis of Centralized and Federated Learning for Multimodal ECG and PCG Classification',
        note: 'IEEE EMBC',
        meta: '2025',
        link: 'https://doi.org/10.1109/EMBC58623.2025.11253247',
      },
      {
        name: 'Speech non-linear multiband-time-series analysis for detecting Alzheimer’s disease',
        note: 'International Online Conference on Bioengineering',
        meta: '2024',
        link: 'https://hdl.handle.net/10400.14/53371',
      },
      {
        name: 'Detecção da Doença de Alzheimer através de Parâmetros Não-Lineares de Sinais de Fala',
        note: 'Simpósio Brasileiro de Telecomunicações e Processamento de Sinais',
        meta: '2023',
        link: 'https://doi.org/10.14209/sbrt.2023.1570923829',
        lang: 'pt',
      },
    ],
  },
  {
    id: 'awards',
    no: '03',
    title: 'Awards & teaching',
    tagline: 'Prizes, funding, conference talks, lectures and supervision',
    cover: 'awards.jpg',
    compact: true,
    groups: [
      {
        heading: 'Awards',
        items: [
          { name: 'Start-up funding', note: 'Hong Kong Techathon', meta: '2025' },
          { name: 'Best Paper Award', note: 'RECPAD', meta: '2025' },
          {
            name: 'National project contest, winner',
            note: 'Fraunhofer AICOS Portugal Challenge',
            meta: '2024',
          },
          {
            name: 'National project contest, top 5',
            note: 'H-INNOVA Health Innovation Hub',
            meta: '2023',
          },
          {
            name: 'Full university scholarship',
            note: 'Universidade Católica Portuguesa',
            meta: '2020',
          },
        ],
      },
      {
        heading: 'Conference talks',
        items: [
          {
            name: 'RECPAD',
            note: 'Portuguese Conference on Pattern Recognition',
            meta: '2025',
          },
          {
            name: 'IOCBE',
            note: 'International Online Conference on Bioengineering',
            meta: '2024',
          },
        ],
      },
      {
        heading: TEACHING_HEADING,
        items: TEACHING.flatMap(({ place, points = [] }) =>
          points.map((point) => ({ name: point.replace(/\.$/, ''), note: place })),
        ),
      },
    ],
  },
  {
    id: 'skills',
    no: '04',
    title: 'Skills & education',
    tagline: 'What I work with, and where I learned it',
    cover: 'skills.jpg',
    compact: true,
    groups: [
      {
        heading: 'Technical',
        chips: [
          'Machine Learning',
          'Deep Learning',
          'Representation Learning',
          'Multimodal Models',
          'Foundation Models',
          'Causality',
          'Agentic AI',
          'Generative AI',
          'Geometric Deep Learning / GNNs',
          'Distributed / Federated Learning',
        ],
      },
      {
        heading: 'Languages',
        items: [
          { name: 'Portuguese', note: 'Native' },
          { name: 'English', note: 'Fluent, IELTS Academic 7.5/9' },
        ],
      },
      {
        heading: EDUCATION_HEADING,
        items: [
          {
            name: 'Machine Learning in Production',
            note: 'DeepLearning.AI, Coursera',
            meta: '2025',
          },
          {
            name: 'Explainable Deep Learning Models for Healthcare',
            note: 'University of Glasgow, Coursera',
          },
          {
            name: 'Postgraduate Certificate in Data Science and Bio-Data Analytics',
            note: 'Universidade Católica Portuguesa, 6-month programme',
            meta: '2024 – 2025',
          },
          { name: 'High school', note: 'Grade 18.6/20', meta: '2017 – 2020' },
        ],
      },
    ],
  },
]
