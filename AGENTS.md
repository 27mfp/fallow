# Working on Fallow

Read this file before changing any content in the project.
Run the commands below at the repo root, inside the active worktree.

## Required references

- [DESIGN.md](DESIGN.md) keeps the design decisions and the roadmap. Preserve it.
- [Design and models guide](docs/DESIGN_AND_MODELS_GUIDE.md) documents the
  conventions for geometry, rigs, maps and systems, with examples based on the code.
- [Blender manual](blender/README.md) describes the export pipeline. Check
  the lists and historical numbers in the code and in the GLB files actually present.
- [README.md](README.md) gives the entry points for development.

## Project map

| Path | Responsibility |
|---|---|
| [src/](src/) | Three.js, Vite and TypeScript. `main.ts` starts the game, `scene.ts` controls the camera and `assets.ts` loads the models. |
| [src/world/](src/world/) | Rural map, footprints, collisions, cutaway and layout validation; `data.ts` stores `INTERIORS` and the map data. |
| [src/containers.ts](src/containers.ts) | Furniture with loot: catalogue by type, reach, transfers and saved state. Each piece of furniture is positioned in `INTERIORS`, in `src/world/data.ts`. |
| [src/cityMap/](src/cityMap/) | City data and layout validation, POIs, loot, enemies and extractions. |
| [src/ui/](src/ui/) and [src/styles/](src/styles/) | HUD, inventory, help, minimap, start menu, journal, market and styles in partials by responsibility. |
| [src/game/](src/game/) | Actions, simulation, input, movement, interaction, raid clock and diagnosis tools. |
| [src/raid/](src/raid/) | Seeded raid town layout, building loot profiles and raid world placement. |
| [src/save/](src/save/) | Local save slots, session and legacy save migration. |
| [src/entities/](src/entities/), [src/inventory/](src/inventory/) and [src/handPose/](src/handPose/) | Characters and AI, inventory and vitals, and hand grips/IK. |
| [src/recipes/](src/recipes/), [src/skills/](src/skills/) and [src/atmosphere/](src/atmosphere/) | Recipes and crafting, skills and attributes, weather and lighting. |
| [blender/world/](blender/world/) | Headless Blender generators for buildings, vehicles and props, with a shared library. |
| [blender/chars/](blender/chars/) | Generator for characters, weapons and loot, rig pipeline and validation. |
| [assets/models/](assets/models/) | Versioned `.glb` models, loaded by the game and the gallery. |
| [gallery/](gallery/) | Model catalogue, animation viewer and reference renders. |
| [scripts/capture.mjs](scripts/capture.mjs) | Playwright captures of rural layout, walk, chase, motion and inventory. |
| [scripts/verify.mjs](scripts/verify.mjs) | Regression for WASD, movement, interaction, weapons, cutaway and occlusion. |
| [scripts/anim-videos.mjs](scripts/anim-videos.mjs) | Animation videos, contact sheets and occlusion/hint captures. |
| [lab/](lab/) and [src/lab/](src/lab/) | Static items and UI lab page, built with `npm run build:lab`. |

## Project rules

- Use plain, natural English for new natural-language text: code comments, documentation,
  UI and commits. Keep existing identifiers and contracts unless a task explicitly
  renames them.
- Preserve `DESIGN.md` as the record of decisions. Keep the roadmap separate from implemented behaviour.
- Work in the active worktree, check `git status` before editing and preserve parallel work.
- Make local commits only. Never `push` or `merge`.
- In `generate.py`, always pass `-- <names>` with an explicit list of items or weapons.
  The eight fixed characters (`survivor`, `zombie_a`, `zombie_b`, `zombie_c`, `raider`, `trader`,
  `scavenger`, `boss`) come from `rig.py`. The playable characters `survivor_male` and `survivor_female`
  come from `gen_modular_survivor.py`.
- Never include `__pycache__`, Python bytecode or build output in a commit.
- Keep the scale of 1 unit per metre and confirm the orientation after exporting.
- In buildings, all cover objects and their accessories start
  with `roof`. In vehicles and props, no node may have that prefix.

## Development

```sh
bun install
bun run dev
```

The default build writes `dist/index.html` with split assets in `dist/assets`.
`capture.mjs` and `verify.mjs` serve `dist/` on a local HTTP server, so rebuild
before running them. `bun run build:single` still produces one inlined HTML file
for offline use. Vite 8, TypeScript 7 and Bun are the project tools; `bun.lock`
is the lockfile.

## Selective generation

Replace the names in the examples with the models for the task. The generators
overwrite the matching GLB files in `assets/models/`.

```sh
# Combine the items and weapons to regenerate in one explicit list.
blender --background --python blender/chars/generate.py -- food_can pistol
# Characters with armature and the ten clips.
blender --background --python blender/chars/rig.py -- survivor boss
# Modular playable characters, with the 26 wearable pieces.
blender --background --python blender/chars/gen_modular_survivor.py -- male female
# Buildings and props.
blender --background --python blender/world/gen_buildings.py -- house_a train_station
blender --background --python blender/world/gen_props.py -- bench workbench
# Cargo, Cargo stations and bases.
blender --background --python blender/world/gen_cargo_and_bases.py -- cargo_safe grow_table trailer_base
# One vehicle. The normal entry point of gen_vehicles.py generates all five.
blender --background --python-expr "import runpy; runpy.run_path('blender/world/gen_vehicles.py')['car_sedan']()"
```

Check the names and the export count in the log. `generate.py`
ignores unknown names in the filter. Every generator runs `blender/glb_optimize.py`
after export. If you edit a GLB outside the generators, run
`bun run optimize:models` to re-optimize all models. If you change a shared
primitive, review every affected model before choosing what to regenerate.

## Required validation before commit

```sh
bun run build
bun run capture
bun run verify
python3 blender/chars/validate_rig.py
blender --background --python blender/chars/validate_rig.py
git diff --cached --check
```

- `capture.mjs` and `verify.mjs` depend on the Playwright installed by the
  system `playwright-cli` and on Chromium. By default, captures are saved in
  `/tmp/opencode/zm-frames`.
- Read the log and inspect the PNG files. Require `LAYOUT ISSUES: none`, no console
  errors and coherent walk and chase. The script prints layout problems
  and console errors, so the exit code is not enough.
- On Linux, `verify`, `capture` and `anim-videos` use the local GPU when `/dev/dri`
  exists. Set `BROWSER_GPU=0` to force software rendering or `BROWSER_GPU=1` to
  force the GPU flags on Linux; CI keeps software rendering unless forced.
- For city changes, also validate the real footprints with
  `validateCityLayout`. Confirm bounds, roads, rails and access to interaction points.
- For character changes, validate re-import with Blender and inspect
  the frames from `rig_preview.py`. For buildings, review the front, the back and the cutaway.
- Stage only the files for the task in the index. Run `code-review` on
  `git diff --cached` and confirm with `git status --short`. Repeat the review if the
  staged content changes.

## Gallery

```sh
python3 -m http.server 8765 --bind 0.0.0.0
```

Open [the local gallery](http://127.0.0.1:8765/gallery/). The server listens on
all interfaces. Register new models in `CATEGORIES` of
[gallery.js](gallery/gallery.js) and confirm the thumbnail, orientation and
model sheet. For characters, go through `Idle`, `Walk`, `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk` and `Jump`.
