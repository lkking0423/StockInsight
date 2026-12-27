import { readFileSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Explicit allow-list. Never expose the training cache or model files.
const experiments = Object.fromEntries(['51', '52', '521'].map(key => [
  '/study-' + key + '.html', new URL('../research/step' + key + '/index.html', import.meta.url)
]))
const papers = ['StockInsight_Report_5', 'Review_5', 'StockInsight_Report_4', 'StockInsight_Report']
for (const key of papers) experiments['/' + key + '.pdf'] = new URL('../docs/' + key + '.pdf', import.meta.url)

export default defineConfig({
  plugins: [
    react(),
    {
      name: 'stockinsight-experiments',
      configureServer(server) {
        server.middlewares.use((req, res, next) => {
          const path = req.url.split('?')[0]
          if (!Object.hasOwn(experiments, path)) return next()
          res.setHeader('Content-Type', path.endsWith('.pdf') ? 'application/pdf' : 'text/html; charset=utf-8')
          res.end(readFileSync(experiments[path]))
        })
      },
      generateBundle() {
        for (const [path, file] of Object.entries(experiments)) {
          this.emitFile({ type: 'asset', fileName: path.slice(1), source: readFileSync(file) })
        }
      },
    },
  ],
  server: { host: '127.0.0.1', port: 5173 },
  preview: { host: '127.0.0.1', port: 4173 },
})
