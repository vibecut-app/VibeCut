import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { realpathSync } from 'node:fs'
import { defineConfig, searchForWorkspaceRoot } from 'vite'

// The backend (python -m web.backend) serves the API, local video and
// thumbnails on :8765. Nothing here talks to anything off this machine.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:8765' },
    // a checkout whose node_modules is a symlink (a git worktree sharing the
    // main one's) still gets its fonts served
    fs: { allow: [searchForWorkspaceRoot(process.cwd()), realpathSync('node_modules')] },
  },
})
