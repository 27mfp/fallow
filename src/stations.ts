import type { Object3D } from 'three';
import type { StationKind, UpgradeTarget } from './recipes';

const MODULES = {
  gpu_rig: Array.from({ length: 9 }, (_, i) => [`slot_gpu_${String(i + 1).padStart(2, '0')}`]),
  drug_lab: [
    ['stage_01_burner'], ['stage_02_condenser'],
    ['stage_03_reagents', 'stage_03_stock'], ['stage_04_products'],
  ],
  workbench: [
    ['upgrade_01_stock', 'upgrade_01_vise'], ['upgrade_02_board', 'upgrade_02_tools'],
    ['upgrade_03_lamp', 'upgrade_03_shelf', 'upgrade_03_toolbox'],
  ],
  water_collector: [['level_01_water'], ['level_02_water'], ['level_03_water']],
  garden_plot: [['stage_01_sprouts'], ['stage_02_supports'], ['stage_03_harvest']],
};

type ModularStation = keyof typeof MODULES;

const INITIAL: Record<ModularStation, number> = {
  gpu_rig: 0, drug_lab: 0, workbench: 1, water_collector: 1, garden_plot: 1,
};
const EXTRAS = { base: 'base_rack', cooling: 'upgrade_cooling_fans', filter: 'upgrade_filter_carbon' } as const;

function moduleNames(stages: readonly (readonly string[])[]): Set<string> {
  return new Set([...stages.flat(), ...Object.values(EXTRAS)]);
}

/** Node names toggled by station upgrades; keep them separate when merging static meshes. */
export const STATION_MODEL_PARTS: ReadonlySet<string> = new Set(
  Object.values(MODULES).flatMap(stages => [...moduleNames(stages)]),
);

const STAGES: Record<ModularStation, readonly string[]> = {
  gpu_rig: [],
  drug_lab: ['stage_1_frame', 'stage_2_condenser', 'stage_3_reagents', 'stage_4_production'],
  workbench: ['level_1_vise', 'level_2_pegboard', 'level_3_advanced'],
  water_collector: ['level_1_water', 'level_2_water', 'level_3_water'],
  garden_plot: ['level_1_sprouts', 'level_2_supports', 'level_3_harvest'],
};

export const STATION_ACTIONS = {
  workbench: 'Use workbench',
  campfire: 'Use campfire',
  drug_lab: 'Use drug lab',
  garden_plot: 'Use garden plot',
  gpu_rig: 'Use GPU rig',
  water_collector: 'Use water collector',
  bed: 'Rest on the bed',
  radio: 'Open Black Market',
  train_depart: 'Travel to the raid',
  train_extract: 'Take the train to the hub',
  car_extract: 'Escape by car',
} as const;

export type StationProp = keyof typeof STATION_ACTIONS;
export interface StationPoint { kind: StationProp; x: number; z: number }
export const STATION_TAB: Record<Exclude<StationProp, 'bed' | 'radio' | 'train_depart' | 'train_extract' | 'car_extract'>, StationKind> = {
  workbench: 'workbench', campfire: 'campfire', drug_lab: 'drug_lab', garden_plot: 'garden_plot',
  gpu_rig: 'workbench', water_collector: 'workbench',
};

function isModularStation(name: string): name is ModularStation {
  return Object.hasOwn(MODULES, name);
}

export class Stations {
  private levels = { ...INITIAL };
  private extras = { base: false, cooling: false, filter: false };
  private models = new Map<ModularStation, Object3D>();

  constructor(saved: unknown) {
    if (!saved || typeof saved !== 'object') return;
    const { levels, extras } = saved as Partial<ReturnType<Stations['snapshot']>>;
    for (const name of Object.keys(INITIAL) as ModularStation[]) {
      const level = levels?.[name];
      if (typeof level === 'number' && Number.isInteger(level) && level >= INITIAL[name] && level <= MODULES[name].length) {
        this.levels[name] = level;
      }
    }
    this.extras.base = extras?.base === true || this.levels.gpu_rig > 0;
    this.extras.cooling = extras?.cooling === true && this.levels.gpu_rig > 0;
    this.extras.filter = extras?.filter === true;
  }

  snapshot() { return { levels: { ...this.levels }, extras: { ...this.extras } }; }
  level(station: ModularStation) { return this.levels[station]; }

  bind(name: StationProp, model: Object3D) {
    if (!isModularStation(name)) return;
    this.models.set(name, model);
    this.updateModel(name);
  }

  blockedReason({ station, stage }: UpgradeTarget): string | null {
    if (!isModularStation(station)) return 'Station unavailable.';
    const current = this.levels[station];
    if (station === 'gpu_rig') {
      if (stage === 'base_frame') return this.extras.base ? 'The rig frame is already built.' : null;
      if (!this.extras.base) return 'Build the rig frame first.';
      if (stage === 'slot_gpu_next') return current < MODULES.gpu_rig.length ? null : 'All nine slots are full.';
      if (stage === 'upgrade_cooling') {
        if (this.extras.cooling) return 'Cooling is already installed.';
        return current > 0 ? null : 'Install a GPU first.';
      }
    }
    if (station === 'water_collector' && stage === 'upgrade_filter') {
      return this.extras.filter ? 'The filter is already installed.' : null;
    }
    const next = STAGES[station].indexOf(stage) + 1;
    if (!next) return 'Upgrade unavailable.';
    if (next <= current) return 'Upgrade already installed.';
    return next === current + 1 ? null : 'Complete the previous stage first.';
  }

  upgrade(target: UpgradeTarget) {
    const { station, stage } = target;
    if (!isModularStation(station) || this.blockedReason(target)) return false;
    if (stage === 'upgrade_cooling') this.extras.cooling = true;
    else if (stage === 'upgrade_filter') this.extras.filter = true;
    else if (station === 'gpu_rig' && stage === 'base_frame') this.extras.base = true;
    else this.levels[station]++;
    this.updateModel(station);
    return true;
  }

  private updateModel(name: ModularStation) {
    const model = this.models.get(name);
    if (!model) return;
    const visible = new Set(MODULES[name].slice(0, this.levels[name]).flat());
    if (name === 'gpu_rig' && this.extras.base) visible.add(EXTRAS.base);
    if (name === 'gpu_rig' && this.extras.cooling) visible.add(EXTRAS.cooling);
    if (name === 'water_collector' && this.extras.filter) visible.add(EXTRAS.filter);
    const modules = moduleNames(MODULES[name]);
    model.traverse(node => {
      if (modules.has(node.name)) node.visible = visible.has(node.name);
    });
  }
}
