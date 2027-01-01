import { existsSync } from 'node:fs';

/**
 * Chromium launch options shared by the browser checks.
 * On Linux, use the local GPU when a DRM device is available outside CI.
 * Set BROWSER_GPU=0 to force the software path or BROWSER_GPU=1 to force the GPU flags.
 */
export function chromiumOptions(executablePath) {
  const force = process.env.BROWSER_GPU;
  const useGpu = process.platform === 'linux' && force !== '0' &&
    (force === '1' || (!process.env.CI && existsSync('/dev/dri')));
  return { executablePath, args: useGpu ? ['--use-gl=angle', '--use-angle=gl'] : [] };
}
