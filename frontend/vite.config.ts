import { defineConfig } from 'vite';

const backend = 'http://127.0.0.1:' + (process.env.ICPCMS_API_PORT || '8000');
 
export default defineConfig({
  server: { proxy: { '/api': backend, '/health': backend } },
});
