import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Changes with the model. Added to its address, so browsers never reuse an old copy after an update.
const modelVersion = createHash('sha256').update(readFileSync('public/models/me.glb')).digest('hex').slice(0, 10)

export default defineConfig({
  // Relative asset paths, so dist/ works in any folder (e.g. user.github.io/repo-name/).
  base: './',
  plugins: [react()],
  define: { __MODEL_VERSION__: JSON.stringify(modelVersion) },
  server: { port: 5173 },
})
