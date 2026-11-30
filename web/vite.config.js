import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// The build goes into the Python package, so `pip install` ships the UI and FastAPI serves it.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: '../src/fair_pr_triage/web', emptyOutDir: true },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
})
