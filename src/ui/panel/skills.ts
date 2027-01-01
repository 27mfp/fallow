import { el, formatNumber, get, replaceContents } from '../../dom';
import {
  ATTRIBUTE_SKILLS, getAttributes, SKILL_GROUPS, SKILL_GROUP_NAMES, SKILL_NAMES, xpToNextLevel, type AttributeId, type SkillId,
} from '../../skills';
import { icon } from '../icons/ui-glyphs';
import type { PanelRenderContext } from './context';
import { heading } from './format';
import { ATTRIBUTE_NAMES, SKILL_ICONS } from './types';

export function renderSkills(ctx: PanelRenderContext) {
  const state = ctx.crafting.skills;
  const attributes = el('div', '', 'attributes');
  for (const [id, value] of Object.entries(getAttributes(state)) as [AttributeId, number][]) {
    const badge = el('div');
    badge.append(el('small', id), el('strong', formatNumber(value)));
    ctx.slots.mark(badge, { tip: { title: ATTRIBUTE_NAMES[id], meta: 'Skill average', body: ATTRIBUTE_SKILLS[id].map(skill => SKILL_NAMES[skill]).join(', ') } });
    attributes.append(badge);
  }
  const groups = Object.entries(SKILL_GROUPS).flatMap(([name, skills]) => [heading(SKILL_GROUP_NAMES[name as keyof typeof SKILL_GROUP_NAMES]), ...skills.map(id => {
    const { level, xp } = state.skills[id as SkillId];
    const max = xpToNextLevel(level);
    const row = el('div', '', 'skill');
    const bar = el('progress');
    bar.max = max || 1;
    bar.value = max ? xp : 1;
    bar.setAttribute('aria-label', `XP · ${SKILL_NAMES[id as SkillId]}`);
    row.append(icon(SKILL_ICONS[id as SkillId]), el('strong', SKILL_NAMES[id as SkillId]),
      el('small', max ? `${formatNumber(xp)} / ${max} XP` : 'Max level'), el('span', String(level), 'skill-level'), bar);
    return row;
  })]);
  replaceContents(get('skill-panel'), [attributes, ...groups]);
}
