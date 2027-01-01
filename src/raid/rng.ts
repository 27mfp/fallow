/** Small deterministic random helpers used by the seeded raid world. */

export type Random = () => number;

export function hashSeed(seed: number, ...parts: (string | number)[]): number {
  let hash = (seed >>> 0) ^ 0x9e3779b9;
  for (const part of parts) {
    const text = String(part);
    for (let i = 0; i < text.length; i++) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 0x01000193);
    }
    hash ^= 0x85ebca6b;
    hash = Math.imul(hash, 0xc2b2ae35);
    hash ^= hash >>> 16;
  }
  return hash >>> 0;
}

export function mulberry32(seed: number): Random {
  let state = seed >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function rngFor(seed: number, ...parts: (string | number)[]): Random {
  return mulberry32(hashSeed(seed, ...parts));
}

export function pickOne<T>(rng: Random, values: readonly T[]): T {
  return values[Math.floor(rng() * values.length) % values.length];
}

export function shuffle<T>(rng: Random, values: readonly T[]): T[] {
  const copy = [...values];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function randRange(rng: Random, min: number, max: number): number {
  return min + rng() * (max - min);
}

export function randInt(rng: Random, min: number, max: number): number {
  return Math.floor(randRange(rng, min, max + 1));
}
