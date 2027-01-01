import { defineConfig } from 'vite';
import { viteSingleFile } from 'vite-plugin-singlefile';

const singleFile = process.env.SINGLE_FILE === '1';

export default defineConfig({
  base: './',
  plugins: singleFile ? [viteSingleFile()] : [],
  build: {
    target: 'es2022',
    assetsInlineLimit: singleFile ? 100000000 : 4096,
    cssCodeSplit: !singleFile,
  },
  optimizeDeps: {
    include: [
      'three',
      'three/examples/jsm/loaders/GLTFLoader.js',
      'three/examples/jsm/utils/SkeletonUtils.js',
    ],
  },
  server: {
    warmup: { clientFiles: ['index.html', 'src/main.ts'] },
  },
});
