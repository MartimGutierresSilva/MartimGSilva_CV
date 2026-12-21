// Previews the built site (web/dist) on this computer. No dependencies, only Node.
//   node serve.mjs             start and open the browser
//   node serve.mjs --no-open   start only
import { createServer } from 'node:http'
import { createReadStream, existsSync, statSync } from 'node:fs'
import { spawn } from 'node:child_process'
import { extname, join, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = resolve(fileURLToPath(new URL('./web/dist', import.meta.url)))
const FIRST_PORT = 4173
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json',
  '.txt': 'text/plain; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.webp': 'image/webp',
  '.woff2': 'font/woff2',
  '.glb': 'model/gltf-binary',
  '.hdr': 'image/vnd.radiance',
  '.mp4': 'video/mp4',
}

if (!existsSync(join(ROOT, 'index.html'))) {
  console.error('web/dist is missing. Build it first:  cd web  &&  npm ci  &&  npm run build')
  process.exit(1)
}

// The file a request points at, or null if it doesn't exist or lies outside web/dist.
function findFile(url) {
  let path
  try {
    path = decodeURIComponent(url.split(/[?#]/)[0])
  } catch {
    return null
  }
  if (path.includes('\0')) return null
  let file = resolve(ROOT, `.${sep}${path}`)
  if (file !== ROOT && !file.startsWith(ROOT + sep)) return null
  if (path.endsWith('/')) file = join(file, 'index.html')
  return statSync(file, { throwIfNoEntry: false })?.isFile() ? file : null
}

const server = createServer((req, res) => {
  if (req.method !== 'GET' && req.method !== 'HEAD') return res.writeHead(405).end()
  const file = findFile(req.url)
  if (!file) return res.writeHead(404, { 'Content-Type': 'text/plain' }).end('Not found')
  res.writeHead(200, {
    'Content-Type': TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream',
    'Content-Length': statSync(file).size,
    'Cache-Control': 'no-cache',
    'X-Content-Type-Options': 'nosniff',
  })
  if (req.method === 'HEAD') return res.end()
  createReadStream(file).on('error', () => res.destroy()).pipe(res)
})

function openBrowser(url) {
  const [cmd, args] =
    process.platform === 'win32'
      ? ['cmd', ['/c', 'start', '', url]]
      : process.platform === 'darwin'
        ? ['open', [url]]
        : ['xdg-open', [url]]
  spawn(cmd, args, { stdio: 'ignore', detached: true }).on('error', () => {}).unref()
}

server.on('listening', () => {
  const url = `http://127.0.0.1:${server.address().port}/`
  console.log(`Your site is running at ${url}\nClose this window (or press Ctrl+C) to stop it.`)
  if (!process.argv.includes('--no-open')) openBrowser(url)
})
server.on('error', (err) => {
  // Port taken: let the system pick a free one.
  if (err.code === 'EADDRINUSE' || err.code === 'EACCES') return server.listen(0, '127.0.0.1')
  throw err
})
server.listen(FIRST_PORT, '127.0.0.1')
