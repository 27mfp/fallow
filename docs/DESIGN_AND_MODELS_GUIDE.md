# Fallow design and models guide

Use the [operating manual](../AGENTS.md) for the generation and pre-commit commands.
The [design document](../DESIGN.md) records the intent and the roadmap. The
[Blender manual](../blender/README.md) gives context on the export.

## 1. Visual identity and art direction

Fallow is a modern survival game with a rural hub, city runs and a hideout. At camera
scale, the outline must tell a threat, a resource and an entrance apart before the
player recognises the details.

The camera in [scene.ts](../src/scene.ts) is orthographic and fixed, with 45° yaw
(`Math.PI / 4`) and 32.6° pitch (`0.57` radians). It follows the player and allows
limited zoom. Review volumes and contrast along the camera diagonal and at the normal
game distance. In Blender and in the engine, **1 unit = 1 metre**.

| Family | Front in Blender | Front in glTF | Origin |
|---|---|---|---|
| Buildings, vehicles and props | `+Y` | `-Z` | Centre of the base, ground at `z = 0` in Blender |
| Characters and items | `-Y` | `+Z` | Centre of the base, ground at `z = 0` in Blender |
| Weapons | `-Y` | `+Z` | Grip, at the height where the hand should hold it |

Apply *flat shading* and Principled BSDF materials with base colour, usually high
roughness and no external textures. Use a few well-placed planes, visible edges and
functional accents. Glass, lenses and exposed metal can have lower roughness. The
Blender `z` height becomes `y` in glTF.

| Use | World, `C` in [lib.py](../blender/world/lib.py) | Characters and items, `SPECS` in [generate.py](../blender/chars/generate.py) |
|---|---|---|
| Concrete and dark surfaces | `concrete` `#8a8d8f`, `asphalt` `#3d4043` | `dark` `#24272b`, `charcoal` `#262b2f` |
| Wood and wear | `wood_weathered` `#695846`, `brick` `#8a5a44` | `wood` `#6b4f36`, `rust` `#8a4b2a` |
| Metal | `metal_dark` `#3a3d40`, `metal_rust` `#8a4f2d` | `gunmetal` `#3a3e44`, `steel` `#6b7178` |
| Plants and cloth | `moss` `#5a6b3f`, `plant` `#5d7042` | `olive` `#4b5340`, `moss` `#56633f`, `leaf` `#5e7042` |
| Signs and glass | `green_cross` `#4a7a52`, `red_cross` `#9b3a34`, `glass` `#2b3d4a` | `med_white` `#d8d6cc`, `red` `#8e2f28`, `optic_lens` `#3a8a96` |
| Skin and infection | — | `skin` `#c39a7c`, `z_skin_a` `#7f9070`, `blood` `#6a2420` |

Reuse the colour of the same family. Add a tone with a clear name when you need to tell
a material or a function apart at game scale. Check it in daylight, at night and in the
thumbnail. In the world, `mat(name, key, rough, metal)` reads the colour from `C` and
takes roughness and metallic per call. In `SPECS`, each entry is a triple (sRGB hex,
roughness, metallic). `get_mat()` converts the sRGB colour to linear and reuses the
material by name.

## 2. Loot items, crafting materials and weapons

In [generate.py](../blender/chars/generate.py), define a `build_<name>(b)` and register
the pair `("<name>", build_<name>)` in `ASSETS`. Use `snake_case` for the key and the
GLB name. `Builder.add()` takes geometry, a material key and local transforms. The
rotation of `add()` is in degrees and `parent` applies a matrix to the whole set.
`Builder.finish()` builds one mesh per asset and recalculates the normals.

| Primitive | Use |
|---|---|
| `box(sx, sy, sz)` | Solid centred box, for example the body of a medkit. |
| `tbox(sx0, sy0, sx1, sy1, h, ox=0.0, oy=0.0)` | Tapered box with different bottom and top sections. |
| `cyl(r0, r1, h, seg=8, cap=True)` | Cylinder or tapered trunk in Z, with optional caps. |
| `ring(seg, r_out, r_in, w)` | Hollow ring with axis in X, used for tires. |
| `tube(r_out, r_in, h, seg=12)` | Closed hollow cylinder in Z, for rings and tubes with thickness. |
| `loft(rings, cap_start=True, cap_end=True)` | Surface between 3D rings with the same number of vertices. |
| `lathe(profile_rz, seg=12)` | Solid of revolution in Z, for example a bottle with a neck. |
| `leaf_geo(length, width, arch=0.014, thick=0.004)` | Arched faceted leaf, with thickness. |
| `seg(b, p1, p2, w, d, m, w2=None, d2=None, roll=0.0)` | Adds an oriented box section between two points. |
| `frame(p, direction, up=(0, 0, 1))` | Local matrix to orient sets, with local `+Y` in the given direction. |

- **Items** rest on `z = 0` after export (`minY = 0.0000` in glTF,
  rounded to four decimals). `main()` shifts the vertices by `-minz`
  when the offset is over `1e-4`. Put the main visual marker at the
  front `-Y` and check that the centre of the base makes sense for placing the item.
- **Weapons** keep the origin at the grip. In builders that model the barrel or
  the blade in `+Y`, `_weapon_finish(b)` rotates the set 180° around Z,
  leaving it in `-Y` (`+Z` glTF). Keep the list of exceptions to the `minz`
  adjustment in `main()` when you add a weapon. Validate the fit in the hand
  separately from the display position on the floor.
- **Drawing budget** under 1,000 triangles per item or weapon.
  Start from the outline and save detail for the shape or accent that
  identifies the piece in the isometric thumbnail.

Follow `build_food_can()` and `build_water_bottle()` for cylindrical labels flush
with the body. A raised box changes the outline, and two coplanar surfaces
flicker. For a hollow ring, use `tube()` and rotate its axis as needed. In
`build_scrap_parts()`, the angled tube, the flange and the screws all use
`parent=Mp`. Work out the positions along the local axis and apply the same `M`
matrix to the group to keep the parts in contact.

Always export selectively, only the items for the task.

```sh
blender --background --python blender/chars/generate.py -- food_can scrap_parts
```

Follow the integration of [loot and maps](#7-maps-pois-loot-and-extractions) and
[gallery](#gallery-and-visual-review) to make the model findable where it applies.

## 3. Characters, rigs and animations

The ten characters share the same anatomy. Humans and zombies are between 1.70 and
1.82 m and the boss 2.2 m.

| File in [chars/](../blender/chars/) | Responsibility |
|---|---|
| [anatomy.py](../blender/chars/anatomy.py) | Body profiles, weighted grids, generic clothing parts, armature and export. |
| [motion.py](../blender/chars/motion.py) | Procedural poses, arm IK and assembly of the clips `Idle`, `Walk`, `Jog`, `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk`, `Jump` and `JumpLand`. |
| [retarget_ual.py](../blender/chars/retarget_ual.py) | Retarget of the CC0 clips from the Quaternius Universal Animation Library (`ual/`) to the game rig; used on `survivor`, `survivor_male` and `survivor_female`. |
| [characters.py](../blender/chars/characters.py) | The eight fixed characters. [rig.py](../blender/chars/rig.py) exports them. |
| [gen_modular_survivor.py](../blender/chars/gen_modular_survivor.py) | `survivor_male` and `survivor_female`, with 26 wearable meshes. |

**Continuous meshes.** A `Grid` is a sequence of vertex rings with weights. The arms
start inside the chest and the legs inside the pelvis, with gradual weights at the
shoulders, elbows, knees and neck. Change the proportions in `MALE_*`, `FEMALE_*` and
`HEAD`, or shape them by archetype with the `torso`, `head`, `limb`, `leg` and
`arm_fix` parameters of `Body`.

**Clothing by offset.** `grid.offset(d)` moves the surface out by `d` metres and keeps
the weights. Two layers with different gaps bend together. The gaps are at the top of
`gen_modular_survivor.py`. For rigid parts use `on_torso()`, `plate()` or
`pack_frame()`, which rest on the torso surface. Avoid boxes at fixed coordinates.

**Sides.** `.R` is the anatomical right side, at `-X` in Blender, and `.L` the left.

**18-bone rig.** `Root`, `Hips`, `Spine`, `Chest`, `Head`, `UpperArm.L/R`, `Forearm.L/R`,
`Hand.L/R`, `Arm.R`, `Thigh.L/R`, `Shin.L/R` and `Foot.L/R`. `Arm.R` is a vertical helper bone 57 cm long. Its tip is
in the right palm and, at rest, the weapon points to `+Z` in glTF. `src/entities/` depends on these
values. The clips animate `Arm.R` separately from the forearm to keep the barrel oriented. The rifle, the
staff and the cleaver belong to it, and the hands of `raider` and `scavenger` reach the prop by IK.
`Hand.L/R` carries the palm, fingers and thumb, and `Foot.L/R` the feet and footwear.

**Clips.** At 24 fps: `Idle`, `Walk`, `Jog`, `Run`, `Attack`, `AttackStab`, `AttackShoot`,
`AttackShotgun`, `CrouchIdle`, `CrouchWalk`, `Jump`, `JumpLand` and, on characters with UAL
retarget, `PistolIdle` and `PistolShoot` (pistol stance at rest/movement and shot).
On the three characters with UAL retarget (`survivor`, `survivor_male`, `survivor_female`) the
durations come from `CLIP_MAP` in `retarget_ual.py` (e.g. `Walk` 32 f from `Walk_Loop`, `Jog` 22 f
from `Jog_Fwd_Loop`, `Run` 16 f from `Sprint_Loop`, `CrouchWalk` 48 f, `PistolIdle` 40 f from
`Pistol_Idle_Loop`, `PistolShoot` 15 f from `Pistol_Shoot`); `Jog`, `PistolIdle` and `PistolShoot`
only exist on those characters. On the others the clips are procedural and the durations are in
`LENGTH` of `motion.py`. With a pistol equipped, the player uses `PistolIdle` at rest and as an
upper layer while moving, and `PistolShoot` when shooting (while moving, only torso and arms).
The engine picks the attack clip by weapon type (`Attack` for bats/axe, `AttackStab`
for knife, `AttackShoot` for pistol/rifle and `AttackShotgun` for shotgun) and uses the phase of
`Walk`/`Jog`/`Run`/`CrouchWalk` to trigger steps on foot contact. While moving, the attack
uses only the upper layer (torso and arms) so the legs do not slide. `Jump` starts and ends
standing; `JumpLand` covers the landing while still. The feet rest on the ground in every
frame: the solver adjusts the hip height by the lowest sole. Strides cover ~1.39 m (`Walk`),
~2.55 m (`Jog`), ~2.65 m (`Run`) and ~1.18 m (`CrouchWalk`) per cycle; the game derives the
`timeScale` from that so the feet do not slide. `scripts/anim-videos.mjs`
records videos and contact sheets in `gallery/renders/lote26_animacoes/` for review, and the
**Animation Lab** tab of the gallery lets you test each character with any
weapon/item in hand, clip by clip and frame by frame.

**Budget.** Under 2,400 triangles per fixed character. `rig.py` removes
redundant rings and faces no camera sees. In the modular characters, the base body stays under 2,400.

```sh
blender --background --python blender/chars/rig.py -- survivor
blender --background --python blender/chars/gen_modular_survivor.py -- female
python3 blender/chars/validate_rig.py
blender --background --python blender/chars/validate_rig.py -- survivor survivor_female
blender --background --python blender/chars/rig_preview.py -- survivor:Walk:0,5 survivor_male:Attack:6@tatico:58
```

The Python validation confirms bones, clips, weights, ground, heights, budget and the 26 meshes.
In Blender it re-imports the GLB files, checks the ground in every frame and measures whether
the body pokes out of the clothes. The last command writes the preview to `/tmp/opencode/zm_preview.png`.
`rig_preview.py -- sheets` generates the sheets in
[lote20_personagens_opus](../gallery/renders/lote20_personagens_opus/).

For a new character, add the function to `BUILDERS`, the pose to `pose()` in `motion.py`, the
height to `FIXED` in `validate_rig.py` and the name to the gallery. If it enters the game, also update
[world/](../src/world/index.ts) and [entities/](../src/entities/index.ts).

## 4. Buildings and POIs

In [gen_buildings.py](../blender/world/gen_buildings.py), follow
`reset_scene()`, construction, `export_glb("<name>")` and registration in
`BUILDERS`. Use the primitives of [lib.py](../blender/world/lib.py).
Rest the base on `z = 0` and face the front to `+Y` (`-Z` glTF).
Centre the main opening on `x = 0`. In `src/world/builder.ts`,
`placeBuilding()` creates the wall colliders and reserves the entrance area in
front of the local opening, with `DOOR_CLEARANCE = 1` m depth and the width of the
opening. Model a matching visual opening and test the passage in the game. Side or back doors drawn in the GLB need their
own collisions if they are meant to let you through.

**Cutaway rule.** All cover objects start with `roof`,
including slabs, eaves, parapets, skylights, helipads, rooftop signs and HVAC. `rooftop_*` satisfies the same rule. Keep each cover
and accessory as a separate object so the engine can toggle visibility.
Shelves, counters, partitions and signs attached to the front can stay
visible, as long as the interior stays readable. In `src/world/`,
`updateCutaway()` groups the `roof*` nodes by cover and calculates the oriented
footprint of each group from the GLB. Each cover hides when the
player is under it (0.02 m margin), without hiding the others.
Porches, porticos and outside awnings with their own prefix must be
registered in `EXTERNAL_ROOF_GROUPS` to keep an independent footprint;
`opensBuilding` also opens the main roof when the cover is
between the player and the camera. Also, `updateCutaway()` tests the line of
sight to the isometric camera (direction of `cam.yaw`, tilt of
`cam.pitch`): walls and each cover whose footprint crosses that line
below the top height turn see-through (walls at 0.18×) or hidden,
so the player never disappears behind a building; independent covers
that do not block the line stay visible. Inside the
building or under the station awning, the outer walls turn
see-through and furniture only appears in the real interior.

- Flat roof: use `flat_roof(..., loc=(x, y))` to place the slab.
  `parapet_roof()` does that and adds parapets. The combined
  `roof_helipad*` of the hospital is an example of a roof with accessories.
- Sloped roof: use `gable_roof()` for two slopes or extrude
  sections in XZ with `profile_y()`, as in the gambrel roof of
  `farm_barn()`. Give thickness to visible parts, close the gable ends and separate
  decorative faces from the planes that support them to avoid *z-fighting*.
- Rural: use porches, eaves, chimneys and timber framing, with the contrast of the
  Project Zomboid style. In `house_a()`, the porch awning disappears
  with the roof to keep the entrance readable.
- Urban: use shop windows and awnings for T1/T2 and 3D signs with simple shapes
  and contrast to identify T3/T4 too. Use `storefront_bay()`,
  `sloped_awning()` and `cross_3d()` as references. Include back service doors
  where they make sense for warehouses, clinics or shops. Leave
  space for indoor movement and test readability with the roof hidden.

## 5. Vehicles

In [gen_vehicles.py](../blender/world/gen_vehicles.py), start with
`reset_scene()`, build the body and export with `export_glb()` from
[lib.py](../blender/world/lib.py). The front is `+Y` in Blender (`-Z` in
glTF). The tires rest on `z = 0`. Keep **zero `roof*` nodes**, including
on the roof. Use names like `cabin_roof` or `wagon_top` to stay out of the
cutaway.

Use `profile_x()` to extrude a YZ outline across the width and
`profile_y()` to extrude an XZ section along the length. Use them to define a
sloped hood and windshield, a cabin with A/B/C pillars when
applicable and a readable roof. Follow `car_wheel()`, `fender_arch()` and
`add_side_mirror()` for wheels, wheel arches and mirrors. Use distinct accents
for headlights, indicators and tail lights. Aim for **600–1,500 triangles**
per vehicle. The reference GLB files `car_sedan` and `train_wagon` have
1,048 and 1,468 triangles, respectively.

For rail vehicles, the gauge is exactly **1.40 m**.
`train_wagon()` uses `train_wheel(..., x_tread=sx * 0.70, ...)` to
centre the running bands at `x = ±0.70 m` in Blender. After
rotating the wagon on the map, confirm alignment with the two rails and
the clearance of the whole wagon in the rail corridor. If you add a
vehicle, update the list of functions in the generator entry point.
To export a single model, use the selective call from the [operating manual](../AGENTS.md).

## 6. Props and hideout stations

Define the function and register it in `PROPS` of
[gen_props.py](../blender/world/gen_props.py). The Cargo objects, the stations
`cargo_workbench` and `grow_table` and the T1/T3 bases share the generator
[gen_cargo_and_bases.py](../blender/world/gen_cargo_and_bases.py) and the `BUILDERS` list. Keep the base at `z = 0`, the front at `+Y` for orientable props
and **zero `roof*` nodes** in props, Cargo and stations.

For trees, `limb_chain()` generates continuous meshes from pairs
(position, radius). Use `LimbChain.at(seg_idx, t)`, `radius()` and `tangent()`
to place each child branch on the axis and radius of the parent branch. Sink the join
with `embed` when needed and visually confirm that the branches and roots
touch the trunk. See `dead_tree_a()` as a reference. In modular props,
keep exact dimensions. `fence_segment()` measures **2.000 m** in X
(`[-1.000, +1.000]`). The rails reach the ends and the posts sit
slightly back to allow repeating every 2 m.

| Station | Shape and access |
|---|---|
| `workbench` | Top and visible tools, with standing space in front. |
| `campfire` | Ring of stones, embers and tripod, about 1.20 × 1.20 m base. |
| `bed` | Headboard at the back, readable mattress and blanket, about 1.05 × 2.05 m base. |
| `drug_lab` | Bench with equipment laid out on the top, about 1.65 × 0.78 m base. |
| `gpu_rig` | Open frame with cards, fans and a readable front. |
| `water_collector` | Recognisable container and access area to the tap. |
| `generator` | Compact casing with distinguishable controls and vents. |
| `garden_plot` | Low bed, with border and access from the path. |

Measure the footprint with all accessories and leave approach space outside
the collider. Confirm placement in `src/world/` and instantiate the model where
it is used. For stations with recipes, match the identifier to
`StationKind` in [recipes/](../src/recipes/index.ts). Currently, `workbench`,
`campfire`, `drug_lab` and `garden_plot` are part of that catalogue. Bed,
collector, generator and rig can have their own interactions. The GLB only provides
the visual representation.

## 7. Maps, POIs, loot and extractions

In [world/](../src/world/index.ts), the rural map measures 64 × 64 m (`WORLD_HALF = 32`,
`WORLD_LIMIT = 31`). It has crossroads 7 m wide and rails
centred at `z = 22`. Add the GLB to `MODELS_USED` and place it with
`placeBuilding()` or `place()`. Distinguish the visual footprint from the collider:
`place()` supports full size, `'shrink'` (80%) and `false`. Use
`faceTo()` to turn models with front `-Z` towards a target.

In [cityMap/](../src/cityMap/index.ts), the city measures **88 × 88 m** at the
GLB scale (`CITY_HALF = 44`, `CITY_LIMIT = 43`). Draw first the
road stretches, sidewalks and junction in `CITY_ROADS` and keep
`CITY_RAIL` free, centred at `CITY_RAIL_Z = 39`. The factory takes
25.490 × 32.650 m and the hospital 21.250 × 18.139 m of footprint without roof,
so it is best to reserve space for the largest POIs first.
In the reference checkout, `main.ts` starts the rural map.
`CITY_*` provides data and `validateCityLayout()` for city integration.

### Furniture with loot

`INTERIORS`, in `src/world/`, lists the furniture of each building: model, wall
(`fundo`, `esquerda` or `direita`, seen from the entrance) and position along it.
The code rests them against the wall from the GLB box. `layoutIssues` reports
overlaps with walls, built-in furniture, other furniture and the free metre
behind the door. New built-in furniture must be in `furniture`, in
`BUILDING_SPECS`. For a new type, add the entry to `CATALOG` of
[containers.ts](../src/containers.ts) and the GLB to the list in [assets.ts](../src/assets.ts).
The saved `id` includes the index in the list, so add new furniture at the end.

### Measure and validate footprints

Load the real GLB files with [assets.ts](../src/assets.ts) and measure each instance
before the translation and rotation on the map. Use a `Box3` and the updated
node matrices. For buildings, exclude meshes whose name starts with
`roof`, as `localBox(group, true)` does in the rural map. For vehicles and props
use all meshes. The approach assumes separate cover objects.
In the city use both the local centre of the box and the size, because the box
can be off-centre relative to the export origin.

TypeScript example to run in the game context, where Vite
resolves the GLB imports.

```ts
import { Box3, Vector3, type Mesh } from 'three';
import { instantiate, loadModels } from './assets';
import {
  CITY_BUILDINGS, CITY_VEHICLES, CITY_PROPS, validateCityLayout,
  type CityFootprint, type CityPlacement,
} from './cityMap';

const placements = [
  ...CITY_BUILDINGS.map(p => ({ p, kind: 'building' as const })),
  ...CITY_VEHICLES.map(p => ({ p, kind: 'vehicle' as const })),
  ...CITY_PROPS.map(p => ({ p, kind: 'prop' as const })),
];
const models = await loadModels([...new Set(placements.map(({ p }) => p.model))]);

function measure(p: CityPlacement, kind: CityFootprint['kind']): CityFootprint {
  const asset = models.get(p.model);
  if (!asset) throw new Error(`Missing model: ${p.model}`);
  const group = instantiate(asset);
  group.position.set(0, 0, 0);
  group.rotation.set(0, 0, 0);
  group.scale.setScalar(1);
  group.updateMatrixWorld(true);
  const bounds = new Box3();
  group.traverse(o => {
    if (!(o as Mesh).isMesh || (kind === 'building' && o.name.startsWith('roof'))) return;
    bounds.expandByObject(o);
  });
  if (bounds.isEmpty()) throw new Error(`Empty footprint: ${p.id}`);
  const size = bounds.getSize(new Vector3());
  const center = bounds.getCenter(new Vector3());
  return {
    x: p.x, z: p.z, ry: p.ry, label: p.id, kind,
    halfW: size.x / 2, halfD: size.z / 2,
    localCenterX: center.x, localCenterZ: center.z,
  };
}

const issues = validateCityLayout(placements.map(({ p, kind }) => measure(p, kind)));
if (issues.length) throw new Error(issues.join('\n'));
```

Require **zero reported overlaps and zero bound violations**.
`validateCityLayout()` rotates the centres and extents on the XZ plane, compares
boxes aligned with the axes and allows a contact tolerance of 0.02 m.
The train identified by `CITY_TRAIN.id` stays fully inside the
rail corridor. Road vehicles can occupy a road stretch when they fit
fully in the roadway. Sidewalks and junctions stay free.
The rural validator checks all footprints against the bounds, tests
buildings against roads and rails, and compares pairs of buildings and pairs
of vehicles. It also confirms the gaps between props, the walking paths and
the visible geometry at angles that the box simplifies.

For the rural map, build and use `DUMP_FOOTPRINTS=1 node scripts/capture.mjs layout`.
Confirm `LAYOUT ISSUES: nenhum` and inspect `map-top.png`. The zoom limit in
`scene.ts` means this image only shows the centre of the map.
The rural validator checks all footprints, including those outside
the frame. The capture script uses the world exposed by `main.ts`,
so the city needs its own validation over its GLB files and positions.

### POIs, loot and raid exit

- Add to `CITY_POIS` a unique `id`, `model`, `x`, `z`, `ry`,
  name, description and `tier`. Use `annexes` for a second building, like
  `casa-b` in the Residential Neighborhood. `CITY_BUILDINGS` includes the POIs, annexes
  and the station.
- Grade risk and reward with the current examples. T1 is the Market, with
  groceries. T2 includes Pharmacy, Residential Neighborhood and Electronics Shop.
  T3 includes Gun shop, Hospital and Factory, with specialized loot and more
  enemies. T4 is the Shopping mall, with rare loot and a boss in the lobby.
- Define `lootTable` with real item IDs and put `lootPoints` at
  reachable world coordinates, next to matching surfaces. Define
  `enemies` with `kind`, position and rotation. For example, in the Market,
  `shop_small` is at `(-34, 12)` and a loot point at `(-34, 11)`.
  `CITY_LOOT_SPAWNS` and `CITY_ENEMY_SPAWNS` propagate `poiId` and `tier`.
- Connect city access to `CITY_ARRIVAL` and describe the exits in
  `CITY_EXTRACTIONS`. The train links station and vehicle by ID, with a
  12 min interval and a 90 s window. The car points to
  `carro-extracao` and requires all IDs in `allOf` (`battery`, `tire`,
  `fuel_can`). The tunnel accepts one of `anyOf` (`key`, `lockpick_set`).
  Confirm that each point is reachable with the colliders active and validate
  the requirements and the timer in the flow that uses this data. The geometric
  validator takes object footprints and does not check these points.

## 8. Game systems and extension

### Crafting and skills

Add an entry to `RECIPES` of [recipes/](../src/recipes/index.ts) with
ID, name, description, `station`, ingredients and output, `skill`,
`minSkillLevel`, `xpReward` and `craftTimeSec`. Use `item(id, qty)` for
quantities. For a recipe with a required blueprint, enable
`blueprintRequired` and pass the **recipe** ID in the set of unlocked blueprints.
The station catalogue also includes `hand` for crafting by hand.

Existing example: `barbed_bat` consumes one unit of each of
`wood_planks`, `nails_box` and `wire_spool`, requires `hammer` in `tools`
and keeps it. It requires `melee` 5, takes 16 s and gives 25 base XP.
`canCraft()` combines repeated ingredients and reserves one unit per
tool, even if the same ID is also consumable. When the time controlled by the
station or queue finishes, use `performCraft()`. `InventoryAdapter.exchange()` must check and apply consumption and delivery
together. XP and events are produced after the exchange succeeds.

The 13 skills of [skills/](../src/skills/index.ts) progress by use
up to level 20.

| Group | IDs |
|---|---|
| Combat | `melee`, `pistols`, `rifles` |
| Gathering | `woodcutting`, `mining` |
| Crafts | `mechanics`, `electronics`, `cooking`, `farming`, `medicine` |
| Crime/Trade | `lockpicking`, `trading` |
| Survival | `endurance` |

The milestones in `MILESTONES` are generated at levels 5, 10, 15 and 20
(`<skillId>_<level>`). To align a recipe with `medicine_5`, follow
`medkit` and use `skill: 'medicine', minSkillLevel: 5`. Update the
matching description in `MILESTONE_DESCRIPTIONS` if the milestone changes.
`canCraft()` checks the level directly. Use `hasMilestone()` in
perks that need that check and the events of `gainSkillXp()` to
report levels and milestones reached.

### Procedural audio

In [audio.ts](../src/audio.ts), add a method to `SoundEngine`
and connect it to the matching event when there is a consumer in the game.
Follow `playFootstep()`, which combines a noise band with a short tone
depending on the floor. Use `Mixer.noise()` or `Mixer.tone()` with suitable
duration, envelope and peak. The sources are noise buffers and Web Audio
oscillators, with no external files. `variation()` gives a factor between
0.93 and 1.07, applied to the noise filter frequency and to selected
tones. Vary repeated effects slightly and use
`this.active` to respect volume, mute and context state.

Call `audio.unlock()` on a player gesture. Keep the routing through the
bus with low-pass filter, dynamic compressor, soft limiter
(`WaveShaper`) and master gain. Test effects alone and together,
volume and mute, and confirm the ambience when it rains or night falls
(`setAmbience({ rainIntensity, isNight })`).

### Weather and lighting

In [atmosphere/](../src/atmosphere/index.ts), add a weather type to `Weather`
and to the `WEATHER` table, with rain, fog and cloud cover. Use
`setWeather()` and let `update()` interpolate to the new values.
If the weather has its own logic, also check the conditions used
in the effects progression, such as the lightning timing of
`tempestade`.

To adjust lighting, add or tune an hourly point in
`LIGHT_FRAMES`. Order the points and keep the `MIDNIGHT` repeat at
24 h to close the cycle. `lightFrame()` parameterises sky, sun, hemisphere
light, ground, intensities, fog and lamp posts. If you add a phase,
update `DayPhase` and `dayPhase()`. Danger has its own limits
in `getDangerModifiers()`: before 06:00 and from 20:00, zombies
have multipliers of 1.25 for speed and 1.35 for aggression.

At the integration point, advance `update(dt, playerPos, playerAim)` in
seconds and call `registerLampPosts()` again after a map transition.
Test day transitions, night, rain, pause and flashlight. The crafting,
skills, audio and atmosphere modules provide their own
APIs. Check the consumer in [main.ts](../src/main.ts) before assuming
that a change to the module shows up during the game.

### Gallery and visual review

Add the GLB name, without extension, to the right group of `CATEGORIES`
in [gallery.js](../gallery/gallery.js). The viewer loads it from
`../assets/models/<name>.glb`. `WORLD_FRONT_NEG_Z` and `thumbYawFor()`
orient the thumbnail by category. Confirm the count, search,
filter and model dimensions. For characters, confirm that the viewer
offers the ten clips and plays them correctly. The **Animation Lab** tab
(`gallery/showcase-lab.js`) lets you choose a character, outfit and any weapon/item in hand,
play or step frame by frame, change the camera angle and adjust the item grip/scale
to tune animations and holds.

1. Produce front and back Cycles renders for each changed model, and
   a third cutaway view for buildings, hiding `roof*` in
   Blender. Confirm base, orientation, contacts, normals, faces without
   flicker and interior readability. Contact sheets for characters,
   weapons and items can be generated with [preview.py](../blender/chars/preview.py)
   and animation frames with [rig_preview.py](../blender/chars/rig_preview.py).
   Use the batches in [gallery/renders/](../gallery/renders/) as reference.
2. Serve `gallery/` over HTTP with the command in the [operating manual](../AGENTS.md).
   Inspect the thumbnail and viewer and confirm the console has no
   loading errors.
3. Run `npm run build` and `node scripts/capture.mjs all`. Inspect
   the top-down map and the walk and chase sequences. Confirm
   there are no console errors, including `PAGEERROR`, and open the game
   to check entrance, exit and cutaway when the change affects them.
   The captures from [capture.mjs](../scripts/capture.mjs) are from the game. Review
   the gallery at its own URL as well.
4. Validate the rigs and, if you touched a map, confirm zero problems in the
   matching validator. Keep only the evidence asked for in the task.
