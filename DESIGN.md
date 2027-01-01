# Fallow — design

Brainstorm decisions (2026-12-30). Starting point: the Runevale engine (Three.js + Vite + TS, tile-based world, 600 ms tick, A*, local save). The project started as Runevale and was later called Zona Morta before being renamed Fallow.

## Fantasy
Modern survival in the style of DayZ + extraction in the style of Tarkov/Zero Sievert + idle hideout + black market economy (drugs, crypto, black market). You wake up in an isolated rural zone, in the middle of nowhere; the city is on the other side of the railway line and is rich in loot.

## Camera and visuals
- **Fixed isometric in the style of Project Zomboid**: fixed yaw (~45°), pitch ~30–35°, limited zoom, no rotation (or optional minimal rotation).
- Pixelated low-poly 3D (PZ is 2D isometric; we keep 3D with an isometric camera).
- Cutaway: each roof/cover group (including eaves, porch, portico, silo passage and the separate awnings of the gas station and the platform) is hidden by its oriented footprint whenever it covers the player; outer walls turn see-through (0.18×) and furniture only appears in the real interior of the building. Independent covers that are not above the player stay visible, and the uncovered sidewalk next to the porch does not hide the main roof. When a building (walls or cover) is between the player and the isometric camera, the line of sight is tested with the camera pitch: covers that cross it are hidden and walls turn see-through so the player is never invisible behind a wall, without showing furniture outside the interior and keeping visible the independent covers that do not block the line of sight.
- Internal pixelated render at 0.65×, with readable loot on the floor (minimum outline and contact shadow) without changing positions or range.
- Modern dark palette, day/night, rain, fog, 16×16 pixel textures.
- Moodles on the HUD (health, hunger, thirst, energy, temperature, weight).

## World
> State: the game now has a start menu with 3 local save slots, three starting outfits and a pause menu, plus an extraction summary on return to the hub. The hub has a trader stall by the radio and a scavenger at the station. Raid streets have sidewalks, crosswalks, role signs and awnings, and locked rooms have framed doors that swing open.
> Start menu with 3 local save slots, a safe rural **hub** (no enemies or raid loot) and a seeded 88×88 **raid town** with 8 buildings (4 shops and 4 houses), a station, roads and an extraction car. Loot and enemies reset on each raid while the town layout stays fixed for a save seed. The city districts below are the long-term plan.
- **Two 64×64 maps** linked by train:
  - **Rural Zone (hub)**: starting clearing (spawn), farm, gas station, train station, hideout.
  - **City (raid)**: 8 POIs — market (T1), pharmacy (T2), residential neighborhood (T2), electronics shop (T2), gun shop (T3), hospital (T3), factory (T3), shopping mall (T4, dungeon with boss).
- Fog of war, roads, abandoned cars, POIs with loot and danger tiers.
- More dangerous night (faster/more aggressive zombies).

## Base and raid districts (ROB RUN inspiration)
Decision from 2026-12-31. The **Base** is safe, persistent and grows by purchase. The **raid maps** are dangerous and refill loot and enemies on each run. This evolves the Rural Zone/City pair above: the Rural Zone hosts the base and the city is split into districts by tier.

> State: the [lootable interiors](#lootable-interiors) are in the game in the Rural Zone. The gallery includes the models of the T1/T3 Bases, the six Cargo objects, the two stations and the eight new POIs. Base progression, Cargo transport and processing and the playable districts are planned in the roadmap.

### Base in 3 tiers
| Tier | Place | Access | Stations and capacity | Black Market |
|---|---|---|---|---|
| 1 | `trailer_base` — Trailer | Starting | 2 stations | T1 catalogue |
| 2 | Medium house/land | *Plot Title* on the Black Market | 5 stations, +15% storage and sale value | T2 catalogue |
| 3 | `mansion_base` — Complex/Mansion | *Plot Title* on the Black Market | All stations, up to 9 GPUs, several Cargo and growing tables | T3 catalogue |

- Moving up a tier changes the base place and the available catalogue.
- The base tier limits what you can buy. The district tier defines what you find and the risk.

### Raid districts and POIs
The POI list is decided. The split by district, loot and risk are a first proposal.

| District | POIs | Main loot | Risk |
|---|---|---|---|
| **T1 — Suburbs** | Convenience store, Hardware store, Pharmacy | Food, tools, materials, medicine | Scattered zombies |
| **T2 — Commercial Downtown** | Gun shop, Jewelry store, Hotel, Strip club, Police station | Weapons, jewels, money, tactical gear | More zombies, raiders, alarms |
| **T3 — Financial & Cultural District** | Bank, Museum/Gallery, Hospital, Factory, Shopping mall | Safes, art, GPUs, blueprints, rare medical supplies | Armed groups and bosses |

## Cargo — bulky objects
- They do not fit in inventory slots and are carried **in both hands**: `cargo_weed_plant`, `cargo_safe`, `cargo_weapon_case`, `cargo_money_bag`, `cargo_art_statue`, `cargo_jewelry_box`.
- Carrying them lowers speed and blocks the use of weapons. **Switching to a weapon drops the object on the floor**, where it can be picked up again.
- It counts as extracted when it reaches the **train** or the **car**.
- At the base, the player chooses between **selling it whole** on the Black Market (instant) or **processing/placing** it: `grow_table` for rare plants, `cargo_workbench` to open safes, bags and cases.
- Processing takes **45–120 s** and is faster with the right tools. The short time keeps the decision inside the session.

## Lootable interiors
- Buildings have 3D furniture with their own contents, against the walls and visible with the cutaway. `[E]` at ≤ 2.4 m opens the inventory with the furniture highlighted in the middle column. With `Tab`, furniture at ≤ 3.0 m is listed by name.
- Loot matches the furniture:
  - Kitchen: `fridge`, `stove`, `kitchen_counter` — food, water, utensils.
  - Bedroom and laundry: `dresser_poor`, `washing_machine` — clothes, rags, bandages.
  - Shop: `cash_register_counter`, `store_fridge`, `store_shelf`, `vending_machine` — coins, keys, groceries.
  - Workshop: `tool_cabinet`, `metal_shelf` — tools and materials.
  - Valuables: `filing_cabinet`, `safe` — blueprints, GPUs, lockpicks, ammo.
  - Specialized: `medical_cabinet`, `gun_rack` — medicine and weapons.
- A piece of furniture stays **to be searched** until it is opened. The state and contents are saved. In the Rural Zone loot does not refill; in raid maps it will refill on each run.
- Furniture also stores items, each type with its own number of slots.
- Placement: never on built-in furniture or in the free metre behind the door, with room for the player in front. The map layout validation checks this.

## Keys, safes and locked rooms
> State: every raid building has a **safe** (Green Key), a **special room** with a locked door (Purple Key) and an **inner vault** inside it (Legendary Key). Locked purple and gold doors show a frosted veil and the room contents stay hidden until the door opens; the prompt only names the key when the player carries it. Keys are generic and consumed on use; they drop from containers and map pickups with per-building percentages. Each shop/house has its own loot profile, and locked areas roll better tables. Lockpick sets are not used on these locks yet.

## Raid and extraction
> State: the first playable raid loop is in — travel by train from the hub station, extract on the train (every 12 minutes with a 90-second window) or by car (battery, tire and fuel can), with an on-screen raid timer. The tunnel, optional raid objectives and the full city districts are still in the roadmap.
- **Single-player PvE** with AI (zombies + raiders); no server in the MVP.
- **Train every 12 min**, **90 s** window to board; raid of ~10–12 min; loot and enemies refill on each raid.
- **Alternative extraction**: car (battery/tires/fuel), tunnel (lockpick/key), last train (more dangerous).
- Optional **raid objectives**: clear a shop, open a safe, turn a generator on/off, rescue a survivor, turn off an alarm, boss.
- Missing the train: you stay in the city until the next one or pay for an alternative extraction.

## Death and risk — "hard but fair"
- Dying: you lose everything you are carrying and return to the hideout; the secure container is kept. There is no death bag (decision changed for the first raid version).
- **Secure container**: 2 slots (upgrade to 4).
- **Insurance**: you pay ~20% of the kit value; you get ~50% back after 30 real minutes.
- **Scav run**: free random kit every 20 min.
- Skills, attributes, hideout, bank, blueprints and reputation are always safe.

## Progression — only skills by use
- **No global level, no global XP, no talent trees.**
- **13 skills (1–20)**, XP only by use:
  - Combat: Melee, Pistols, Rifles
  - Gathering: Axe, Mining
  - Crafts: Mechanics, Electronics, Cooking, Farming, Medicine
  - Crime/Trade: Lockpick, Trade
  - Survival: Endurance
- **Milestones every 5 levels**: recipes/perks (Mechanics 5 → repair engine; Electronics 5 → crypto rig; Cooking 5 → meals; Lockpick 5 → locked chests; Trade 5 → better prices).
- **Books/magazines** in POIs: extra XP or unlock recipes.
- **Derived attributes**: STR (Melee, Axe, Mining), AGI (Pistols, Rifles, Lockpick, Endurance), VIT (Farming, Medicine, Endurance), INT (Electronics, Cooking, Trade) — attribute = average of the skills in the group.
- **Creation**: 8 backgrounds (ex-military, mechanic, doctor, farmer, hacker, trader, criminal, student) that give starting levels + +15% XP in 2–3 skills; **2 positive traits + 1 negative** (e.g. Golden hands, Cold blood, Iron stomach, Backpacker / Nervous hunger, Short legs, Weak, Unlucky).

## Combat — real-time twin-stick
- **WASD** moves and sets the character direction; **mouse** only interacts (hovering over items shows name, description, damage/range, slots and bonuses and **left click** shoots/strikes in the direction the character is facing); **R** reloads; **Control** toggles crouch; **Space** jumps; holding **Shift** is sprint and a quick tap toggles jog; with stamina empty sprint drops to jog; the mouse wheel zooms. Movement stays active with inventory, crafting or container open; the click to fight is blocked in those panels.
- Speed matched to the stride: `Walk` covers ~1.39 m per cycle, `Jog` ~2.55 m, `Run` ~2.65 m and `CrouchWalk` ~1.18 m, with `timeScale` calculated from the real speed and steps on foot contact (1.4 m/s walking, 2.8 m/s jogging, 4.34 m/s running, 0.90 m/s crouched).
- Melee in an arc (`Attack` for bats/axe, `AttackStab` for knife); firearms in hip fire with recoil (`AttackShoot` for pistol/rifle, `AttackShotgun` for shotgun) and accuracy that drops with distance and movement.
- Stamina, reload, durability/condition, simple mods (sight, silencer, magazine).
  - State: scope and silencer have a first playable version — install them on the equipped firearm from the inventory, with range/accuracy and gunshot-noise effects, saved per weapon type. Magazine mods and durability are still in the roadmap.
- Enemies: slow/fast zombies (sound/sight), raiders (patrol, chase, shoot, retreat), boss per dungeon.
- Simple stealth: crouching reduces noise/sight; gunshots attract zombies.
- Damage/AI logic on the 600 ms tick; input in real time.

## Idle / offline (up to 8h)
> State: the water collector, garden plot and GPU rig produce resources over time, including offline (capped at 8 hours), and the player claims them at each station. Expeditions, craft queue, insurance, power and the remaining idle systems are still in the roadmap.
- **Hideout**: crypto rig (GPUs + power + cooling), crops, drug lab, water collector, craft queue, insurance, black market restock.
- **Expeditions**: send a scavenger to a discovered POI for 1–8h; comes back with loot/XP/report (risk of injury/partial loss).
- Report on return.
- No automatic combat and no offline raids.

## Black economy
- **Black market by radio** at the hideout: rotating stock, buy/sell, contracts, **reputation 0–5**.
  - State: the first version of the radio market is in the game — interact with the radio in the shelter yard to buy (limited stock, refilled at the turn of the game day) and sell loot, with a crypto coin balance and 0–5 reputation that improves prices. Contracts are still in the roadmap.
- **Drugs**: grow herbs → process in the lab → sell (price varies, risk of raid/police; can be used as a stim).
- **Crypto**: GPUs from shops/houses → rigs in the hideout → offline coins → sell (price fluctuates).
- **POI loot** and components also sell; simple dynamic prices by category.
- Buy: weapons, ammo, vests, blueprints, medical kits, car parts.

## Quests and objectives
> State: the game includes a starting **objective diary** with 5 steps (station, first loot, hot meal, bandage and first trade on the black market), tracker on the HUD, panel with `J`, XP rewards and saved progress. The main chain, contracts and dailies are still in the roadmap.
- **Main chain (10 steps)**: survive the first night → station → first train → bring 3 items from the city → generator → crypto rig → sell on the black market → clear the shopping mall → hospital boss → what happened to the city.
- **Black market contracts**: 3 active, renew every 24h (deliver loot, clear a POI, blueprint, boss, rare component).
- **Raid objectives** (optional) and **POI quests** (keys, safes, notes, survivors).
- **Dailies**: extract with X loot, kill Y zombies, clear a POI.

## Vitals
- Health, Hunger, Thirst, Energy, Temperature, Bleeding/Infection, Weight (backpack limits load).
- Eat/drink/cook, campfire warms, bed restores energy, meds heal.

## Session and pace
- 2–5 min check-in at the hideout, 10–12 min raid, offline up to 8h.
- Single-player PvE in the MVP; optional co-op/PvP with Colyseus later.

## Roadmap
1. **Phase 1 — Re-theme + extraction**: modern world (asphalt, houses, shops, zombies, weapons), station + train + timer, city with POIs, extraction, death/secure container, fixed isometric camera.
2. **Phase 2 — Character**: backgrounds + traits, 13 skills by use, derived attributes, vitals (hunger/thirst/energy/temperature/weight), milestones and books.
3. **Phase 3 — Hideout + idle**: generator, workbench, chests, bed, garden, collector; craft/blueprints; crypto rig; offline production; expeditions.
4. **Phase 4 — Black economy**: black market, contracts, drug lab, vehicle, T3/T4 POIs, dungeon with boss.
5. **Phase 5 — Extras**: night events, raids, seasonal wipe, co-op/multiplayer.

## Open questions
- Final split of POIs by T1/T2/T3 districts and match with the T1–T4 tiers of the current city.
- Fate of stations, upgrades and stored items when changing base.
- Final name: decided as Fallow (the project started as Runevale and was later called Zona Morta).
- Closed list of traits and values.
- Skill XP curve (1–20) and loot/price numbers.
- Sound/audio (Web Audio, gunshots, zombies, ambience).
- Detailed map of the city and the rural zone.
