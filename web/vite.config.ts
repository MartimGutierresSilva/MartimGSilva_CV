import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  // Relative asset paths, so dist/ works in any folder (e.g. user.github.io/repo-name/).
  base: './',
  plugins: [react()],
  server: { port: 5173 },
})
