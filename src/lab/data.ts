import type { UiIcon } from '../ui/icons/ui-glyphs';

export type VitalKey = 'hp' | 'stamina' | 'hunger' | 'thirst' | 'energy';
export type VitalValues = Record<VitalKey, number>;
export type VitalPresetId = 'full' | 'medium' | 'low' | 'critical';

export const VITAL_ROWS: readonly { key: VitalKey; label: string; icon: UiIcon }[] = [
  { key: 'hp', label: 'Health', icon: 'heart' },
  { key: 'stamina', label: 'Stamina', icon: 'bolt' },
  { key: 'hunger', label: 'Hunger', icon: 'food' },
  { key: 'thirst', label: 'Thirst', icon: 'drop' },
  { key: 'energy', label: 'Energy', icon: 'moon' },
];

export const LOW_VITAL = 25;

export interface VitalPreset {
  id: VitalPresetId;
  label: string;
  values: VitalValues;
  weight: number;
  maxWeight: number;
  armor: number;
  slotsUsed: number;
  slotsTotal: number;
}

export const VITAL_PRESETS: Record<VitalPresetId, VitalPreset> = {
  full: {
    id: 'full', label: 'Full',
    values: { hp: 100, stamina: 100, hunger: 92, thirst: 88, energy: 95 },
    weight: 7.8, maxWeight: 25, armor: 0.3, slotsUsed: 5, slotsTotal: 11,
  },
  medium: {
    id: 'medium', label: 'Medium',
    values: { hp: 62, stamina: 55, hunger: 48, thirst: 40, energy: 52 },
    weight: 16.4, maxWeight: 25, armor: 0.3, slotsUsed: 5, slotsTotal: 11,
  },
  low: {
    id: 'low', label: 'Low',
    values: { hp: 22, stamina: 18, hunger: 20, thirst: 16, energy: 24 },
    weight: 22.6, maxWeight: 25, armor: 0.3, slotsUsed: 5, slotsTotal: 11,
  },
  critical: {
    id: 'critical', label: 'Critical',
    values: { hp: 8, stamina: 4, hunger: 6, thirst: 5, energy: 9 },
    weight: 27.8, maxWeight: 25, armor: 0.3, slotsUsed: 5, slotsTotal: 11,
  },
};

export const VITAL_PRESET_IDS: readonly VitalPresetId[] = ['full', 'medium', 'low', 'critical'];

export interface MoodleDef {
  label: string;
  icon: UiIcon;
  severity: 'warn' | 'bad';
}

/** Mirrors computeMoodles in src/ui/hud.ts for the static samples. */
export function moodlesFor(values: VitalValues, weight: number, maxWeight: number): MoodleDef[] {
  const list: MoodleDef[] = [];
  const add = (label: string, icon: UiIcon, severity: MoodleDef['severity']) => list.push({ label, icon, severity });
  if (values.hp <= 35) add(values.hp <= 15 ? 'At risk' : 'Injured', 'heart', values.hp <= 15 ? 'bad' : 'warn');
  if (values.hunger <= 35) add(values.hunger <= 15 ? 'Starving' : 'Hungry', 'food', values.hunger <= 15 ? 'bad' : 'warn');
  if (values.thirst <= 35) add(values.thirst <= 15 ? 'Dehydrated' : 'Thirsty', 'drop', values.thirst <= 15 ? 'bad' : 'warn');
  if (values.stamina <= 25) add('Exhausted', 'bolt', 'warn');
  if (values.energy <= 25) add('Sleepy', 'moon', 'warn');
  if (weight > maxWeight * 0.85) add('Overloaded', 'weight', weight > maxWeight ? 'bad' : 'warn');
  return list;
}

export const BASE_TOKENS: readonly [string, string][] = [
  ['--olive', 'Accent'],
  ['--amber', 'Warning'],
  ['--rust', 'Danger'],
  ['--text', 'Text'],
  ['--muted', 'Muted'],
  ['--glass', 'Panel'],
  ['--glass-deep', 'Panel deep'],
  ['--slot', 'Slot'],
  ['--raised', 'Raised'],
  ['--border', 'Border'],
  ['--border-strong', 'Border strong'],
  ['--shadow', 'Shadow'],
  ['--scanline', 'Scanline'],
];

export const VITAL_COLOR_TOKENS: readonly { key: VitalKey; label: string; className: string }[] = [
  { key: 'hp', label: 'Health', className: 'vital-hp' },
  { key: 'stamina', label: 'Stamina', className: 'vital-stamina' },
  { key: 'hunger', label: 'Hunger', className: 'vital-hunger' },
  { key: 'thirst', label: 'Thirst', className: 'vital-thirst' },
  { key: 'energy', label: 'Energy', className: 'vital-energy' },
];
