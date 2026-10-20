import { fileURLToPath } from 'node:url';
import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const envDir = fileURLToPath(new URL('..', import.meta.url));
  const env = loadEnv(mode, envDir, '');
  return {
    plugins: [react(), tailwindcss()],
    envDir,
    server: {
      port: 5173,
      strictPort: true,
      watch: { usePolling: env.WATCH_POLLING === 'true' },
    },
  };
});
