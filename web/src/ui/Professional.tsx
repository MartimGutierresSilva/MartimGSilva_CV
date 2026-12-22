import type { ReactNode } from 'react'
import { FOCUS_POINTS } from '../data/focusPoints'
import { CONTACTS, PROFILE } from '../data/profile'
import { RESUME, TEACHING, type Position } from '../data/resume'
import { getWorkDoc } from '../data/workDocs'
import { EDUCATION_HEADING, SECTIONS, TEACHING_HEADING, type WorkItem } from '../data/works'
import Markdown from './Markdown'
import '../professional.css'

// The professional version: a plain CV built from the same data files as the 3D one.

const newestFirst = FOCUS_POINTS.map((point) => RESUME[point]).reverse()
const jobs = newestFirst.filter((entry) => entry.kind === 'work')
const degrees = newestFirst.filter((entry) => entry.kind === 'education')

const itemsOf = (id: string) => SECTIONS.find((s) => s.id === id)?.items ?? []
const groupsOf = (id: string) => SECTIONS.find((s) => s.id === id)?.groups ?? []
const courses = groupsOf('skills').find((g) => g.heading === EDUCATION_HEADING)?.items ?? []
const honours = groupsOf('awards').filter((g) => g.heading !== TEACHING_HEADING)
const skills = groupsOf('skills').filter((g) => g.heading !== EDUCATION_HEADING)

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="pro-section">
      <h2>{title}</h2>
      {children}
    </section>
  )
}

function Entry({ entry }: { entry: Position }) {
  return (
    <li className="pro-entry">
      <div className={`pro-logo${entry.logo?.large ? ' is-large' : ''}`}>
        {entry.logo && <img src={entry.logo.src} alt={`${entry.logo.alt} logo`} />}
      </div>
      <div>
        <div className="pro-entry-head">
          <h3>{entry.role}</h3>
          {entry.period && <span className="pro-date">{entry.period}</span>}
        </div>
        <p className="pro-place">
          {entry.place}
          {entry.placeNote && <span>, {entry.placeNote}</span>}
        </p>
        {entry.points && (
          <ul className="pro-points">
            {entry.points.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        )}
      </div>
    </li>
  )
}

function Row({ item }: { item: WorkItem }) {
  return (
    <li className="pro-row">
      <div>
        <span className="pro-row-name" lang={item.lang}>
          {item.link ? (
            <a href={item.link} target="_blank" rel="noopener noreferrer">
              {item.name}
            </a>
          ) : (
            item.name
          )}
        </span>
        {item.note && <span className="pro-row-note">{item.note}</span>}
      </div>
      {item.meta && <span className="pro-date">{item.meta}</span>}
    </li>
  )
}

function Rows({ items }: { items: WorkItem[] }) {
  return (
    <ul>
      {items.map((item) => (
        <Row key={item.name} item={item} />
      ))}
    </ul>
  )
}

// A research project; its description opens in place.
function Project({ item }: { item: WorkItem }) {
  const doc = getWorkDoc(item.slug)
  if (!doc) return <Row item={item} />
  return (
    <li>
      <details className="pro-project">
        <summary>
          <span>
            <span className="pro-row-name">{item.name}</span>
            <span className="pro-row-note">{item.note}</span>
          </span>
          {item.meta && <span className="pro-date">{item.meta}</span>}
        </summary>
        <div className="pro-md">
          <Markdown>{doc.body}</Markdown>
        </div>
      </details>
    </li>
  )
}

export default function Professional() {
  return (
    <div className="pro">
      <header className="pro-header">
        <div>
          <h1>{PROFILE.name}</h1>
          <p className="pro-role">{PROFILE.role}</p>
          <p className="pro-summary">{PROFILE.summary}</p>
          <ul className="pro-contacts">
            {CONTACTS.map(({ id, label, href }) => (
              <li key={id}>
                {id === 'email' ? (
                  <a href={href}>{href.replace('mailto:', '')}</a>
                ) : (
                  <a href={href} target="_blank" rel="noopener noreferrer">
                    {label}
                  </a>
                )}
              </li>
            ))}
          </ul>
        </div>
        <img
          className="pro-photo"
          src={`${import.meta.env.BASE_URL}${PROFILE.photo}`}
          alt={PROFILE.name}
          width={480}
          height={600}
        />
      </header>

      <main>
        <Section title="Experience">
          <ul>
            {jobs.map((entry) => (
              <Entry key={entry.period + entry.place} entry={entry} />
            ))}
          </ul>
        </Section>

        <Section title="Teaching">
          <ul>
            {TEACHING.map((entry) => (
              <Entry key={entry.place} entry={entry} />
            ))}
          </ul>
        </Section>

        <Section title="Education">
          <ul>
            {degrees.map((entry) => (
              <Entry key={entry.period + entry.place} entry={entry} />
            ))}
          </ul>
          <div className="pro-courses">
            <Rows items={courses} />
          </div>
        </Section>

        <Section title="Research projects">
          <ul>
            {itemsOf('research').map((item) => (
              <Project key={item.name} item={item} />
            ))}
          </ul>
        </Section>

        <Section title="Publications">
          <Rows items={itemsOf('publications')} />
        </Section>

        <div className="pro-pair">
          {honours.map((g) => (
            <Section key={g.heading} title={g.heading}>
              <Rows items={g.items ?? []} />
            </Section>
          ))}
        </div>

        <Section title="Skills">
          <dl className="pro-skills">
            {skills.map((g) => (
              <div key={g.heading}>
                <dt>{g.heading}</dt>
                <dd>
                  {g.chips?.join(', ')}
                  {g.items?.map((item) => `${item.name} (${item.note})`).join(', ')}
                </dd>
              </div>
            ))}
          </dl>
        </Section>
      </main>
    </div>
  )
}
