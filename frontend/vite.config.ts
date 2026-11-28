import { existsSync } from 'node:fs'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  define: {
    'import.meta.env.VITE_HAS_OFFLINE_PUBLICATION': JSON.stringify(String(existsSync(new URL('./public/demo/snapshot.json', import.meta.url))))
  },
  plugins: [react(), tailwindcss()],
})
