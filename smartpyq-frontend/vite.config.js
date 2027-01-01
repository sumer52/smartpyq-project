import path from 'node:path'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// https://vitejs.dev/config/
export default defineConfig({
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  plugins: [
    react(),
    tailwindcss(),
    // Fail the production build when the backend origin is not configured.
    {
      name: 'require-backend-url',
      apply: 'build',
      configResolved() {
        // Vercel sets VERCEL=1 in its build environment; fail THERE when the
        // backend origin is missing. Local builds only warn.
        // Preview deployments have no VITE_BACKEND_URL env (production-only
        // in Vercel settings); default them to the known Render origin so
        // PR previews build and can be verified. Production still fails.
        if (!process.env.VITE_BACKEND_URL && process.env.VERCEL_ENV === 'preview') {
          process.env.VITE_BACKEND_URL = 'https://smartpyq-backend.onrender.com';
        }
        if (!process.env.VITE_BACKEND_URL) {
          const msg =
            '[smartpyq] VITE_BACKEND_URL is not set.\n' +
            'Set it to the Render origin (e.g. https://smartpyq-backend.onrender.com)\n' +
            'in Vercel → Settings → Environment Variables, then redeploy.';
          if (process.env.VERCEL) {
            throw new Error(msg);
          }
          console.warn(msg + '\n(local build continuing with localhost fallback)');
        }
      },
    },
  ],
  server: {
    port: 5173,
    open: true,
    host: true,
    headers: {
      'Cache-Control': 'no-cache, no-store, must-revalidate',
      'Pragma': 'no-cache',
      'Expires': '0'
    }
  },
  build: {
    outDir: 'dist',
    sourcemap: false, // production source maps disabled (no private error-monitoring upload)
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          router: ['react-router-dom'],
          motion: ['framer-motion']
        }
      }
    }
  },
  optimizeDeps: {
    include: ['react', 'react-dom', 'react-router-dom', 'framer-motion']
  }
})