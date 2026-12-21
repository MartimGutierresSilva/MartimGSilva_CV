// Detail pages: one markdown file per project in src/content/works/<slug>.md,
// linked from the item with the same `slug` in works.ts.
//
// Optional frontmatter: title, role, banner (path inside public/, e.g. works/ecg/banner.jpg),
// tags ([a, b]) and link (adds a button under the text).

export interface WorkDoc {
  slug: string
  title?: string
  role?: string
  banner?: string
  tags?: string[]
  link?: string
  body: string
}

// Inlined as raw strings at build time.
const files = import.meta.glob('../content/works/*.md', {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>

// Tiny frontmatter parser: `key: value`, with arrays written as [a, b].
function parseFrontmatter(raw: string): {
  data: Record<string, string | string[]>
  body: string
} {
  const m = /^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$/.exec(raw)
  if (!m) return { data: {}, body: raw }
  const data: Record<string, string | string[]> = {}
  for (const line of m[1].split('\n')) {
    const mm = /^([A-Za-z0-9_-]+)\s*:\s*(.*)$/.exec(line.trim())
    if (!mm) continue
    const rawVal = mm[2].trim()
    const unquote = (s: string) => s.trim().replace(/^['"]|['"]$/g, '')
    data[mm[1]] =
      rawVal.startsWith('[') && rawVal.endsWith(']')
        ? rawVal.slice(1, -1).split(',').map(unquote).filter(Boolean)
        : unquote(rawVal)
  }
  return { data, body: m[2].trim() }
}

const docs: Record<string, WorkDoc> = {}
for (const path in files) {
  const slug = path.split('/').pop()!.replace(/\.md$/, '')
  const { data, body } = parseFrontmatter(files[path])
  docs[slug] = { slug, ...data, body } as WorkDoc
}

export function getWorkDoc(slug?: string): WorkDoc | null {
  return slug ? docs[slug] || null : null
}
