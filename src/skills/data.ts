export const SKILL_GROUPS = {
  'Combate': ['melee', 'pistols', 'rifles'],
  'Recolha': ['woodcutting', 'mining'],
  'Ofícios': ['mechanics', 'electronics', 'cooking', 'farming', 'medicine'],
  'Crime/Comércio': ['lockpicking', 'trading'],
  'Sobrevivência': ['endurance'],
} as const;

/** Display names for the skill groups, keyed by the group keys above. */
export const SKILL_GROUP_NAMES: Readonly<Record<keyof typeof SKILL_GROUPS, string>> = {
  'Combate': 'Combat',
  'Recolha': 'Gathering',
  'Ofícios': 'Trades',
  'Crime/Comércio': 'Crime/Trade',
  'Sobrevivência': 'Survival',
};

export type SkillId = (typeof SKILL_GROUPS)[keyof typeof SKILL_GROUPS][number];
export const SKILL_IDS: readonly SkillId[] = Object.values(SKILL_GROUPS).flat();
export const MAX_SKILL_LEVEL = 20;

export const SKILL_NAMES: Readonly<Record<SkillId, string>> = {
  melee: 'Melee',
  pistols: 'Pistols',
  rifles: 'Rifles',
  woodcutting: 'Woodcutting',
  mining: 'Mining',
  mechanics: 'Mechanics',
  electronics: 'Electronics',
  cooking: 'Cooking',
  farming: 'Farming',
  medicine: 'Medicine',
  lockpicking: 'Lockpicking',
  trading: 'Trading',
  endurance: 'Endurance',
};

const MILESTONE_LEVELS = [5, 10, 15, 20] as const;
type MilestoneLevel = (typeof MILESTONE_LEVELS)[number];
export type MilestoneId = `${SkillId}_${MilestoneLevel}`;

export interface SkillMilestone {
  id: MilestoneId;
  skillId: SkillId;
  level: MilestoneLevel;
  description: string;
}

const MILESTONE_DESCRIPTIONS: Record<SkillId, Record<MilestoneLevel, string>> = {
  melee: {
    5: 'You can craft a reinforced bat.',
    10: 'Swings use less energy.',
    15: 'Heavy swings stagger enemies.',
    20: 'You recover faster after each swing.',
  },
  pistols: {
    5: 'You can equip pistols with sights.',
    10: 'You reload pistols faster.',
    15: 'You lose less accuracy while moving.',
    20: 'You control recoil better during rapid fire.',
  },
  rifles: {
    5: 'You can equip rifles with sights.',
    10: 'You steady your aim faster.',
    15: 'You reduce the accuracy penalty at long range.',
    20: 'You control recoil better when firing a rifle.',
  },
  woodcutting: {
    5: 'You can craft a reinforced axe.',
    10: 'You gather more wood per tree.',
    15: 'Cutting wood uses less energy.',
    20: 'Your axe wears down more slowly while gathering.',
  },
  mining: {
    5: 'You can mine ore from dense veins.',
    10: 'You gather more ore per vein.',
    15: 'You find rare components in deep veins.',
    20: 'Your mining tools wear down more slowly.',
  },
  mechanics: {
    5: 'You can repair engines and recondition batteries.',
    10: 'You can repair long guns.',
    15: 'Engines you repair wear down more slowly.',
    20: 'Vehicle repairs take less time.',
  },
  electronics: {
    5: 'You can build a crypto rig.',
    10: 'You can craft scopes.',
    15: 'You improve the energy efficiency of rigs.',
    20: 'You reduce the risk of rig breakdowns.',
  },
  cooking: {
    5: 'You can prepare hot meals.',
    10: 'You can prepare hearty stews.',
    15: 'Your meals restore more energy.',
    20: 'Your meals keep for longer.',
  },
  farming: {
    5: 'You can recover seeds from harvests.',
    10: 'You harvest more herbs per garden plot.',
    15: 'Crops need less water.',
    20: 'Crops recover faster after harvest.',
  },
  medicine: {
    5: 'You can prepare advanced medical kits.',
    10: 'You can prepare stimulant compounds in the lab.',
    15: 'You treat infections more effectively.',
    20: 'Medical kits restore more health.',
  },
  lockpicking: {
    5: 'You can open locked chests.',
    10: 'You can open security locks.',
    15: 'You can open mechanical safes.',
    20: 'Your lockpicks wear down more slowly.',
  },
  trading: {
    5: 'You negotiate better prices.',
    10: 'You get a wider range of stock at the Black Market.',
    15: 'You get more profitable contract offers.',
    20: 'You get better offers for rare items.',
  },
  endurance: {
    5: 'You can sprint for longer.',
    10: 'You recover energy faster while resting.',
    15: 'Heavy loads tire you less.',
    20: 'You resist fatigue better in extreme conditions.',
  },
};

export const MILESTONES: readonly SkillMilestone[] = SKILL_IDS.flatMap(skillId =>
  MILESTONE_LEVELS.map(level => ({
    id: `${skillId}_${level}`,
    skillId,
    level,
    description: MILESTONE_DESCRIPTIONS[skillId][level],
  })),
);

export interface Background {
  name: string;
  startingLevels: Readonly<Partial<Record<SkillId, number>>>;
  xpSkills: readonly SkillId[];
}

export const BACKGROUNDS = {
  ex_military: { name: 'Ex-military', startingLevels: { rifles: 3, pistols: 2, endurance: 2 }, xpSkills: ['rifles', 'pistols', 'endurance'] },
  mechanic: { name: 'Mechanic', startingLevels: { mechanics: 3, mining: 2 }, xpSkills: ['mechanics', 'mining'] },
  medic: { name: 'Medic', startingLevels: { medicine: 3, endurance: 2 }, xpSkills: ['medicine', 'endurance'] },
  farmer: { name: 'Farmer', startingLevels: { farming: 3, woodcutting: 2, cooking: 2 }, xpSkills: ['farming', 'woodcutting', 'cooking'] },
  hacker: { name: 'Hacker', startingLevels: { electronics: 3, lockpicking: 2 }, xpSkills: ['electronics', 'lockpicking'] },
  trader: { name: 'Trader', startingLevels: { trading: 3, cooking: 2 }, xpSkills: ['trading', 'cooking'] },
  criminal: { name: 'Criminal', startingLevels: { lockpicking: 3, melee: 2, pistols: 2 }, xpSkills: ['lockpicking', 'melee', 'pistols'] },
  student: { name: 'Student', startingLevels: { electronics: 2, medicine: 2 }, xpSkills: ['electronics', 'medicine'] },
} satisfies Record<string, Background>;

export type BackgroundId = keyof typeof BACKGROUNDS;
export const BACKGROUND_XP_PERCENT = 15;

export interface Trait {
  name: string;
  description: string;
  xpPercent?: Readonly<Partial<Record<SkillId, number>>>;
  modifiers?: Readonly<Partial<Record<'hungerRate' | 'foodIllnessRisk' | 'carryCapacity' | 'sprintSpeed' | 'rareLootChance', number>>>;
}

export const POSITIVE_TRAITS = {
  golden_hands: { name: 'Golden hands', description: 'You gain 10% more XP in Mechanics and Electronics.', xpPercent: { mechanics: 10, electronics: 10 } },
  cold_blood: { name: 'Cold blood', description: 'You gain 10% more XP in Pistols and Rifles.', xpPercent: { pistols: 10, rifles: 10 } },
  iron_stomach: { name: 'Iron stomach', description: 'The risk of food illness is 25% lower.', modifiers: { foodIllnessRisk: 0.75 } },
  backpacker: { name: 'Backpacker', description: 'You can carry 15% more weight.', modifiers: { carryCapacity: 1.15 } },
  eagle_eye: { name: 'Eagle eye', description: 'You have a 10% higher chance to find rare loot.', modifiers: { rareLootChance: 1.1 } },
} satisfies Record<string, Trait>;

export const NEGATIVE_TRAITS = {
  nervous_hunger: { name: 'Nervous hunger', description: 'Hunger rises 20% faster.', modifiers: { hungerRate: 1.2 } },
  short_legs: { name: 'Short legs', description: 'You run 10% slower.', modifiers: { sprintSpeed: 0.9 } },
  weak: { name: 'Weak', description: 'You can carry 15% less weight.', modifiers: { carryCapacity: 0.85 } },
  unlucky: { name: 'Unlucky', description: 'You have a 15% lower chance to find rare loot.', modifiers: { rareLootChance: 0.85 } },
} satisfies Record<string, Trait>;

export type PositiveTraitId = keyof typeof POSITIVE_TRAITS;
export type NegativeTraitId = keyof typeof NEGATIVE_TRAITS;
export type SelectedTraits = readonly [PositiveTraitId, PositiveTraitId, NegativeTraitId];

export const DEFAULT_TRAITS: SelectedTraits = ['iron_stomach', 'backpacker', 'nervous_hunger'];
