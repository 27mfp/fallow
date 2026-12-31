import { build } from 'esbuild';
import { fileURLToPath } from 'node:url';
import { resolve } from 'node:path';

const path = relative => fileURLToPath(new URL(relative, import.meta.url));

await build({
  entryPoints: [path('../gallery/showcase-entry.js')],
  outfile: path('../gallery/showcase-bundle.js'),
  banner: { js: '// Gerado por node scripts/build-gallery.mjs.' },
  bundle: true,
  format: 'esm',
  platform: 'browser',
  target: 'es2022',
  minify: true,
  external: ['three', 'three/*', './models.js'],
  plugins: [{
    name: 'modelos-estaticos',
    setup(build) {
      // O jogo resolve os URL com import.meta.glob no Vite.
      build.onResolve({ filter: /^\.\/assets$/ }, ({ resolveDir }) => {
        if (resolve(resolveDir, 'assets.ts') === path('../src/assets.ts')) {
          return { path: 'modelos-estaticos', namespace: 'modelos-estaticos' };
        }
      });
      build.onLoad({ filter: /.*/, namespace: 'modelos-estaticos' }, () => ({
        contents: [
          `export { loadModels, instantiate } from './models.js';`,
          `export function getModel(models, name) {`,
          `  const model = models.get(name);`,
          `  if (!model) throw new Error(\`Modelo não carregado: \${name}\`);`,
          `  return model;`,
          `}`,
        ].join('\n'),
        loader: 'js',
      }));
    },
  }],
});
