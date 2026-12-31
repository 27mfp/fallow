import type * as THREE from 'three';

export type Weather = 'limpo' | 'nublado' | 'chuva' | 'tempestade';
export type DayPhase = 'madrugada' | 'manha' | 'dia' | 'entardecer' | 'noite';

export interface AtmosphereState {
  timeOfDay: number;
  phase: DayPhase;
  weather: Weather;
  rainIntensity: number;
  fogDensity: number;
  flashlightEnabled: boolean;
  paused: boolean;
}

export interface DangerModifiers {
  readonly zombieSpeedMul: number;
  readonly zombieAggroMul: number;
  readonly isNight: boolean;
}

export interface AtmosphereOptions {
  timeOfDay?: number;
  dayLengthSeconds?: number;
  weather?: Weather;
  sun?: THREE.DirectionalLight;
  hemi?: THREE.HemisphereLight;
}

export interface GroundPosition {
  x: number;
  z: number;
}

export interface PlayerVector extends GroundPosition {
  y?: number;
}
