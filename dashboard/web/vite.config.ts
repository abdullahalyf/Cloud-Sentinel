import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { ServerResponse } from 'node:http';

const target = process.env.CS_API_URL || 'http://localhost:8000';
const token = process.env.CS_API_TOKEN;

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    allowedHosts: process.env.CS_PREVIEW_HOST ? [process.env.CS_PREVIEW_HOST] : [],
    proxy: {
      '/v1': {
        target,
        changeOrigin: true,
        ws: true,
        headers: token ? { 'X-CS-Token': token } : {},
        configure: (proxy) => {
          proxy.on('error', (error: NodeJS.ErrnoException, _req, response) => {
            if (error.code === 'ECONNREFUSED' && response instanceof ServerResponse &&
                !response.headersSent && !response.writableEnded && !response.destroyed) {
              response.writeHead(502, { 'Content-Type': 'application/json' });
              response.end(JSON.stringify({ detail: 'The API is temporarily unreachable.' }));
            }
          });
          // A closed tab can abort its WebSocket while the proxy is still connecting.
          proxy.on('proxyReqWs', (_proxyReq, _req, socket) => socket.on('error', () => {}));
        },
      },
    },
  },
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    include: ['src/**/*.{test,spec}.{ts,tsx}'],
  },
});
