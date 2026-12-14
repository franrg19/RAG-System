import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    // Misma dirección para la web y la API: la cookie de sesión funciona sin CORS
    proxy: { '/api': process.env.API_URL ?? 'http://127.0.0.1:8000' },
  },
})
