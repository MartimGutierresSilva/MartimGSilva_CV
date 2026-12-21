import { useCallback, useEffect, useRef, useState, type FocusEvent, type Ref } from 'react'
import { createPortal } from 'react-dom'
import { motion, AnimatePresence, useScroll, useTransform } from 'framer-motion'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import rehypeRaw from 'rehype-raw'
import { SECTIONS, WORKS_TITLE, type WorkItem, type WorkSection } from '../data/works'
import { getWorkDoc, type WorkDoc } from '../data/workDocs'

const EASE = [0.22, 1, 0.36, 1]
const asset = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\//, '')}`

// What an open detail page shows: the row that was clicked and its markdown.
interface OpenDoc {
  item: WorkItem
  doc: WorkDoc
}

function RowContent({ item, arrow }: { item: WorkItem; arrow?: string }) {
  return (
    <>
      <span className="wk-line-name" lang={item.lang}>
        {item.name}
        {arrow && (
          <span className="wk-line-arrow" aria-hidden="true">
            {arrow}
          </span>
        )}
      </span>
      {(item.note || item.meta) && (
        <span className="wk-line-meta">
          {item.note && <span className="wk-line-note">{item.note}</span>}{' '}
          {item.meta && <span className="wk-line-num">{item.meta}</span>}
        </span>
      )}
    </>
  )
}

// A row is a button (opens the detail), a link (opens the paper) or plain text.
function WorkLine({ item, onOpen }: { item: WorkItem; onOpen: (open: OpenDoc) => void }) {
  const doc = getWorkDoc(item.slug)
  return (
    <li className="wk-line">
      {doc ? (
        <button
          className="wk-line-row is-action"
          aria-haspopup="dialog"
          onClick={() => onOpen({ item, doc })}
        >
          <RowContent item={item} arrow="→" />
        </button>
      ) : item.link ? (
        <a
          className="wk-line-row is-action"
          href={item.link}
          target="_blank"
          rel="noopener noreferrer"
        >
          <RowContent item={item} arrow="↗" />
        </a>
      ) : (
        <div className="wk-line-row">
          <RowContent item={item} />
        </div>
      )}
    </li>
  )
}

function Rows({ items, onOpen }: { items: WorkItem[]; onOpen: (open: OpenDoc) => void }) {
  return (
    <ul className="wk-list">
      {items.map((it) => (
        <WorkLine key={it.name} item={it} onOpen={onOpen} />
      ))}
    </ul>
  )
}

// One full-height card: number and title, cover image, list.
function SectionCard({
  section,
  onOpen,
}: {
  section: WorkSection
  onOpen: (open: OpenDoc) => void
}) {
  const [coverError, setCoverError] = useState(false)
  return (
    <article className={`wk-card${section.compact ? ' is-compact' : ''}`}>
      <div className="wk-card-head">
        <span className="wk-card-no" aria-hidden="true">
          {section.no}
        </span>
        <h3 className="wk-card-title">{section.title}</h3>
        <span className="wk-card-tagline">{section.tagline}</span>
      </div>
      <div className="wk-card-cover">
        {coverError ? (
          <div className="wk-card-cover-ph" aria-hidden="true">
            <span className="wk-card-cover-no">{section.no}</span>
          </div>
        ) : (
          <img
            src={asset(`works/covers/${section.cover}`)}
            alt=""
            onError={() => setCoverError(true)}
          />
        )}
      </div>
      <div className="wk-card-body">
        {section.items && <Rows items={section.items} onOpen={onOpen} />}
        {section.groups?.map((g) => (
          <div key={g.heading} className="wk-sub">
            <h4 className="wk-sub-head">{g.heading}</h4>
            {g.chips && (
              <ul className="wk-chips">
                {g.chips.map((c) => (
                  <li key={c} className="wk-badge">
                    {c}
                  </li>
                ))}
              </ul>
            )}
            {g.items && <Rows items={g.items} onOpen={onOpen} />}
          </div>
        ))}
      </div>
    </article>
  )
}

// Links inside a detail page leave the site, so open them in a new tab.
const mdComponents: Components = {
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
}

// Full-screen detail page, rendered next to #root so the page behind can be made inert.
function WorkDetail({ open: { item, doc }, onClose }: { open: OpenDoc; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null)
  const title = doc.title || item.name

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    const root = document.getElementById('root')
    const prevOverflow = document.body.style.overflow
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()

    window.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    closeRef.current?.focus()
    if (root) root.inert = true
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = prevOverflow
      if (root) root.inert = false
      opener?.focus({ preventScroll: true })
    }
  }, [onClose])

  return (
    <>
      <motion.div
        className="wk-detail-backdrop"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.3 }}
        onClick={onClose}
      />
      <motion.div
        className="wk-detail"
        role="dialog"
        aria-modal="true"
        aria-labelledby="wk-detail-title"
        initial={{ opacity: 0, scale: 0.985, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.99, y: 6 }}
        transition={{ duration: 0.42, ease: EASE }}
      >
        <button ref={closeRef} className="wk-detail-close" onClick={onClose} aria-label="Close">
          ✕
        </button>

        {doc.banner && (
          <div className="wk-detail-banner">
            <img src={asset(doc.banner)} alt="" />
          </div>
        )}

        <article className="wk-detail-article">
          <header className="wk-detail-head">
            <h2 className="wk-detail-title" id="wk-detail-title">
              {title}
            </h2>
            {doc.role && <div className="wk-detail-sub">{doc.role}</div>}
            {doc.tags && doc.tags.length > 0 && (
              <ul className="wk-chips">
                {doc.tags.map((t) => (
                  <li key={t} className="wk-badge">
                    {t}
                  </li>
                ))}
              </ul>
            )}
          </header>

          <div className="wk-md">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeRaw]}
              components={mdComponents}
            >
              {doc.body}
            </ReactMarkdown>
          </div>

          {doc.link && (
            <a
              className="wk-detail-link"
              href={doc.link}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open link <span aria-hidden="true">↗</span>
            </a>
          )}
        </article>
      </motion.div>
    </>
  )
}

export default function Works({ innerRef }: { innerRef: Ref<HTMLElement> }) {
  const [open, setOpen] = useState<OpenDoc | null>(null)
  const close = useCallback(() => setOpen(null), [])

  // The gallery is pinned while vertical scrolling moves the row of cards sideways, 1:1 in px.
  // On narrow or short screens, and with reduced motion, CSS stacks the cards instead.
  const galleryRef = useRef<HTMLDivElement>(null)
  const trackRef = useRef<HTMLDivElement>(null)
  const { scrollYProgress } = useScroll({
    target: galleryRef,
    offset: ['start start', 'end end'],
  })
  const [scrollRange, setScrollRange] = useState(0)
  useEffect(() => {
    const el = trackRef.current
    if (!el) return
    const measure = () => setScrollRange(Math.max(0, el.scrollWidth - window.innerWidth))
    measure()
    const ro = new ResizeObserver(measure)
    ro.observe(el)
    window.addEventListener('resize', measure)
    return () => {
      ro.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [])
  const x = useTransform(scrollYProgress, [0, 1], [0, -scrollRange])
  const hintOpacity = useTransform(scrollYProgress, [0.85, 1], [1, 0])

  // Tabbing to a row on a card that is still off-screen: scroll the page to bring it in.
  const revealFocused = (e: FocusEvent) => {
    const gallery = galleryRef.current
    const card = (e.target as HTMLElement).closest<HTMLElement>('.wk-card')
    if (!gallery || !card || !e.target.matches(':focus-visible')) return
    if (getComputedStyle(gallery.firstElementChild!).position !== 'sticky') return
    const { left, right, width } = card.getBoundingClientRect()
    if (left >= -1 && right <= window.innerWidth + 1) return
    const offset = card.offsetLeft - Math.max(0, (window.innerWidth - width) / 2)
    const top = gallery.getBoundingClientRect().top + window.scrollY
    window.scrollTo({ top: top + Math.min(scrollRange, Math.max(0, offset)), behavior: 'instant' })
  }

  return (
    <section className="works" ref={innerRef}>
      {/* .wk-gallery is also read by Scene.tsx to time the last camera move. */}
      <div
        className="wk-gallery"
        ref={galleryRef}
        style={{ height: `calc(100vh + ${scrollRange}px)` }}
      >
        <div className="wk-gallery-sticky">
          <h2 className="wk-gallery-title">{WORKS_TITLE}</h2>

          <motion.div className="wk-track" ref={trackRef} style={{ x }} onFocus={revealFocused}>
            {SECTIONS.map((s) => (
              <SectionCard key={s.id} section={s} onOpen={setOpen} />
            ))}
          </motion.div>

          <div className="wk-progress" aria-hidden="true">
            <motion.div className="wk-progress-fill" style={{ scaleX: scrollYProgress }} />
          </div>
          <motion.span className="wk-hint" style={{ opacity: hintOpacity }} aria-hidden="true">
            Keep scrolling
          </motion.span>
        </div>
      </div>

      {createPortal(
        <AnimatePresence>
          {open && <WorkDetail key={open.doc.slug} open={open} onClose={close} />}
        </AnimatePresence>,
        document.body
      )}
    </section>
  )
}
