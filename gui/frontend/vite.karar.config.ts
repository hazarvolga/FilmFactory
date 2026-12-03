import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5176,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8745',
        changeOrigin: false,
      },
    },
  },
  build: {
    outDir: 'dist-karar',
    emptyOutDir: true,
    rollupOptions: {
      input: 'karar.html',
    },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
  },
});
