import * as THREE from 'three';
import { scene } from './scene';
import { loadModels, cloneModel, Models } from './assets';

export const WORLD_HALF = 28;

// Materiais procedurais só para chão/estrada (os edifícios e props vêm do Blender).
const MAT = {
  grass: new THREE.MeshLambertMaterial({ color: 0x5d6b4a }),
  asphalt: new THREE.MeshLambertMaterial({ color: 0x3c3f43 }),
  roadLine: new THREE.MeshBasicMaterial({ color: 0xb8b09a }),
  dirt: new THREE.MeshLambertMaterial({ color: 0x6b5a3f }),
  rail: new THREE.MeshLambertMaterial({ color: 0x4a4d50 }),
  sleeper: new THREE.MeshLambertMaterial({ color: 0x3a3129 }),
};

function box(w: number, h: number, d: number, mat: THREE.Material, x: number, y: number, z: number) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  scene.add(m);
  return m;
}

interface Building {
  group: THREE.Group;
  roofs: THREE.Object3D[];
  halfW: number;
  halfD: number;
  x: number;
  z: number;
  ry: number;
  roofHidden: boolean;
}

export interface World {
  player: THREE.Group;
  updateCutaway: (px: number, pz: number) => void;
}

// Os modelos têm a frente virada para -Z em glTF.
function faceTo(x: number, z: number, tx: number, tz: number) {
  return Math.atan2(-(tx - x), -(tz - z));
}

const MODELS_USED = [
  // Edifícios
  'house_a', 'house_b', 'shop_small', 'gas_station', 'train_station', 'hideout_shack', 'farm_barn',
  // Veículos
  'car_sedan', 'car_pickup', 'car_van', 'car_wreck', 'train_wagon',
  // Props
  'dead_tree_a', 'dead_tree_b', 'lamp_post', 'fence_segment', 'barrel', 'crate', 'dumpster',
  'bench', 'generator', 'water_collector', 'gpu_rig', 'workbench', 'garden_plot', 'radio',
  'safe', 'chest', 'loot_bag', 'street_sign',
  // Personagens
  'survivor', 'zombie_a', 'zombie_b', 'zombie_c', 'raider', 'trader',
];

export async function buildWorld(): Promise<World> {
  const models = await loadModels(MODELS_USED);

  // Chão 56×56
  box(56, 0.2, 56, MAT.grass, 0, -0.1, 0);

  // Estrada em cruz com linha central
  box(56, 0.22, 7, MAT.asphalt, 0, 0.02, 0);
  box(7, 0.22, 56, MAT.asphalt, 0, 0.021, 0);
  for (let i = -26; i <= 26; i += 4) {
    if (Math.abs(i) < 4) continue;
    box(2, 0.23, 0.35, MAT.roadLine, i, 0.03, 0);
    box(0.35, 0.23, 2, MAT.roadLine, 0, 0.03, i);
  }
  // Terreiro batido no cruzamento
  box(14, 0.21, 14, MAT.dirt, 0, 0.005, 0);

  // Linha férrea a norte (a cidade fica do outro lado da linha)
  for (let i = -27; i <= 27; i += 1.2) {
    box(0.25, 0.24, 2.6, MAT.sleeper, i, 0.025, 15.5);
  }
  box(56, 0.26, 0.14, MAT.rail, 0, 0.04, 15.5 - 0.7);
  box(56, 0.26, 0.14, MAT.rail, 0, 0.04, 15.5 + 0.7);

  const buildings: Building[] = [];

  function placeBuilding(name: string, x: number, z: number, ry: number) {
    const source = getModel(models, name);
    const group = cloneModel(source);
    group.position.set(x, 0, z);
    group.rotation.y = ry;

    // Pegada = caixa das paredes (sem telhados), para o cutaway.
    const roofs: THREE.Object3D[] = [];
    const box3 = new THREE.Box3();
    group.traverse(o => {
      if (o.name.startsWith('roof')) roofs.push(o);
      else if ((o as THREE.Mesh).isMesh) box3.expandByObject(o);
    });
    const size = box3.getSize(new THREE.Vector3());
    buildings.push({
      group, roofs,
      halfW: size.x / 2, halfD: size.z / 2,
      x, z, ry, roofHidden: false,
    });
    scene.add(group);
  }

  function place(name: string, x: number, z: number, ry = 0, scale = 1) {
    const g = cloneModel(getModel(models, name));
    g.position.set(x, 0, z);
    g.rotation.y = ry;
    g.scale.setScalar(scale);
    scene.add(g);
    return g;
  }

  // Edifícios à volta do cruzamento
  placeBuilding('house_a', -13, -13, faceTo(-13, -13, 0, 0));
  placeBuilding('house_b', 13, -13, faceTo(13, -13, 0, 0));
  placeBuilding('shop_small', 14, 12, faceTo(14, 12, 0, 0));
  placeBuilding('gas_station', -14, 12, faceTo(-14, 12, 0, 0));
  placeBuilding('hideout_shack', -22, -8, faceTo(-22, -8, 0, 0));
  placeBuilding('farm_barn', 21, 21, faceTo(21, 21, 0, 0));
  placeBuilding('train_station', -9, 21.5, faceTo(-9, 21.5, 0, 0));

  // Veículos
  place('car_sedan', -8, 2.2, Math.PI / 2);
  place('car_pickup', 8, -2.2, -Math.PI / 2);
  place('car_van', 2.2, 11, Math.PI);
  place('car_wreck', -2.2, -12, 0.35);
  place('train_wagon', -9, 15.5, Math.PI / 2);

  // Postes de luz ao longo das estradas
  for (const [x, z] of [[-9, 4.4], [9, 4.4], [-9, -4.4], [9, -4.4], [4.4, -12], [-4.4, 12], [4.4, 12], [-4.4, -12]]) {
    place('lamp_post', x, z, faceTo(x, z, 0, 0));
  }

  // Praça e rua
  place('street_sign', 5.2, 5.2, Math.PI / 4);
  place('bench', -6.5, 5.5, faceTo(-6.5, 5.5, 0, 0));
  place('dumpster', 18.5, 8, 0.2);
  place('barrel', -9.5, 16.2, 0.4);
  place('crate', -10.2, 14.6, 0.1);
  place('crate', 19.2, 16.4, -0.3, 0.8);

  // Vedação a nascente
  for (let i = 0; i < 6; i++) place('fence_segment', 10 + i * 2, 24, Math.PI / 2);

  // Quintal do hideout (a oeste, junto ao abrigo)
  place('generator', -18.4, -9.2, 0.2);
  place('water_collector', -18.4, -6.6, -0.1);
  place('gpu_rig', -26.2, -9.4, Math.PI / 2);
  place('workbench', -26.2, -6.8, Math.PI / 2);
  place('garden_plot', -16.5, -12.2, 0);
  place('radio', -24.8, -12, 0.4);
  place('safe', -22.9, -12, 0);
  place('chest', -21.1, -12, 0);
  place('loot_bag', -19.4, -12, 0.8);

  // Árvores mortas
  const trees: Array<[number, number]> = [
    [-22, -18], [-20, -24], [22, -22], [-22, 24], [20, 26], [8, -22],
    [-8, 26], [24, 4], [-26, 2], [-6, -24], [26, -8], [12, -24],
  ];
  trees.forEach(([x, z], i) => place(i % 2 ? 'dead_tree_a' : 'dead_tree_b', x, z, (x * 1.7 + z * 0.9) % (Math.PI * 2)));

  // NPCs de teste (estáticos; IA e combate ficam para a fase seguinte).
  place('zombie_a', -7, -6, faceTo(-7, -6, 0, 0));
  place('zombie_b', 7.5, -7, faceTo(7.5, -7, 0, 0));
  place('zombie_c', -18, -13, faceTo(-18, -13, 0, 0));
  place('zombie_a', 17, 6, faceTo(17, 6, 0, 0));
  place('raider', 19, 14.5, faceTo(19, 14.5, 0, 0));
  place('trader', 10.5, 9.5, faceTo(10.5, 9.5, 0, 0));

  // Jogador: survivor.glb (em glTF olha para +Z).
  const player = cloneModel(getModel(models, 'survivor'));
  scene.add(player);

  return {
    player,
    updateCutaway(px: number, pz: number) {
      for (const b of buildings) {
        const dx = px - b.x, dz = pz - b.z;
        const cos = Math.cos(b.ry), sin = Math.sin(b.ry);
        const lx = dx * cos - dz * sin;
        const lz = dx * sin + dz * cos;
        const inside = Math.abs(lx) <= b.halfW + 0.25 && Math.abs(lz) <= b.halfD + 0.25;
        if (inside === b.roofHidden) continue;
        b.roofHidden = inside;
        for (const r of b.roofs) r.visible = !inside;
      }
    },
  };
}

function getModel(models: Models, name: string): THREE.Group {
  const m = models.get(name);
  if (!m) throw new Error(`Modelo não carregado: ${name}`);
  return m;
}
