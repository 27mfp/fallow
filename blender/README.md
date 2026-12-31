# Assets 3D de mundo — Zona Morta

Modelos low-poly dos edifícios, veículos e props de mundo, gerados com Blender
5.3 em modo headless. Os glb de personagens/itens são gerados por outros
scripts (fora desta pasta).

> **Personagens, armas e itens de loot**: ver a secção
> [Personagens, armas e itens (`chars/`)](#personagens-armas-e-itens-chars)
> no fim deste ficheiro.

## Regenerar tudo

A partir da raiz do projeto (`zona-morta/`):

```sh
blender --background --python blender/world/gen_buildings.py   # 13 edifícios
blender --background --python blender/world/gen_vehicles.py    # 5 veículos
blender --background --python blender/world/gen_props.py       # 18 props
blender --background --python blender/world/gen_cargo_and_bases.py  # 6 Cargo, 2 estações e bases T1/T3
```

Cada script exporta diretamente para `assets/models/<nome>.glb` e imprime o
número de triângulos de cada asset. Regenerar é idempotente (sobrescreve).

## Ficheiros

- `world/lib.py` — biblioteca partilhada: paleta, materiais (Principled BSDF),
  primitivas (`box`, `cyl`, `cone`, `wedge`), peças de edifício
  (`wall_front`, `window`, `door`, `flat_roof`) e exportação.
- `world/gen_buildings.py`, `world/gen_vehicles.py`, `world/gen_props.py` —
  geradores principais de edifícios, veículos e props.
- `world/gen_cargo_and_bases.py` — exporta os seis objetos de Cargo, as estações
  `cargo_workbench` e `grow_table` e as bases `trailer_base` e `mansion_base`.
  Aceita nomes depois de `--` para regenerar apenas os modelos indicados.

## Convenções

- **Escala**: 1 unidade Blender = 1 metro (casa ~6×8 m, carro ~1.9×4.4 m).
- **Origem**: centro da base do asset, z = 0 no chão. Transforms aplicadas.
- **Orientação**: frente do modelo (porta/montra) virada para **+Y** em
  Blender. No `.glb` (convenção glTF, eixo Y para cima) a frente fica para
  **-Z**.
- **Estilo**: low-poly (< ~800 tris por asset), flat shading, cor por material
  (Principled BSDF, roughness alto, sem texturas externas).
- **Cutaway**: em edifícios, o telhado é um ou mais objetos separados com nome
  a começar por `roof` (ex.: `roof_house_a`, `roof_barn_upper`) — o motor
  esconde-os quando o jogador entra. Objetos `rooftop_*` (ACs, unidades no
  telhado) também começam por `roof` de propósito: escondem-se com o telhado.
  Em veículos o tejadilho chama-se `cabin_roof` para não ser apanhado pelo
  cutaway.

## Lista de assets (assets/models/)

| Edifícios | Veículos | Props |
|---|---|---|
| house_a, house_b, shop_small, pharmacy, electronics_shop, gun_shop, hospital_block, factory_warehouse, mall_entrance, train_station, farm_barn, gas_station, hideout_shack | car_sedan, car_pickup, car_van, car_wreck, train_wagon | dead_tree_a, dead_tree_b, lamp_post, fence_segment, barrel, crate, dumpster, bench, generator, water_collector, gpu_rig, workbench, garden_plot, radio, safe, chest, loot_bag, street_sign |

---

# Personagens, armas e itens (`chars/`)

Armas e itens de loot saem de `chars/generate.py`. Os dez personagens têm geradores
próprios, descritos no [guia de design](../docs/GUIA_DESIGN_E_MODELOS.md#3-personagens-rigs-e-animações).

## Regenerar e validar

```sh
blender --background --python blender/chars/generate.py          # tudo
blender --background --python blender/chars/generate.py -- pistol medkit       # alguns
blender --background --python blender/chars/rig.py               # 8 personagens fixos
blender --background --python blender/chars/gen_modular_survivor.py  # 2 jogáveis modulares
python3 blender/chars/validate_rig.py                            # personagens
python3 blender/chars/validate.py                                # armas e itens: magic bytes, tamanho, tris
blender --background --python blender/chars/preview.py -- zm_chars /tmp/opencode/zm_chars.png
# outras filas: zm_weapons, zm_items1, zm_items2 (render Cycles CPU de contacto)
```

## Ficheiros

- `chars/generate.py` — gerador único e reutilizável: biblioteca de primitivas
  (`box`, `tbox`, `cyl`, `ring`), `Builder` (acumula geometria, um objeto/mesh
  por asset), materiais partilhados por nome e exportação.
- `chars/validate.py` — valida cada `.glb`: bytes mágicos `glTF`, versão,
  tamanho > 1 KB e contagem de triângulos (via JSON chunk).
- `chars/preview.py` — folha de contactos opcional (não faz parte do pipeline).

## Convenções (chars)

- **Escala**: 1 unidade = 1 metro. Personagens ~1.75 m; `boss` ~2.2 m.
- **Origem**: personagens e itens no centro da base, z = 0 no chão;
  **armas** na zona do punho/centro de massa (para anexar à mão).
- **Orientação**: personagens olham para **-Y** em Blender = **+Z** no `.glb`
  (Three.js). **Armas**: cano ao longo de **-Y** em Blender = **+Z** no
  `.glb` — apontam para +Z no motor; para as pousar, o z mínimo fica abaixo
  de 0. Itens: base no chão.
- **Estilo**: low-poly (itens e armas < 1200 tris, personagens < 2200), flat shading,
  paleta sombria (cinzentos, castanhos, verde musgo, metal enferrujado).

## Lista de assets (chars)

| Personagens | Armas | Itens |
|---|---|---|
| survivor (jogador, sobretudo escuro), zombie_a/b/c (shambler, bruto corcundo, corredor), raider (saqueador com rifle), trader (mercador com mala), scavenger (capuz + cajado), boss (infectado gigante de bata com cutelo) | pistol, rifle (AK ~0.90 m), shotgun (bomba ~0.95 m), melee_axe, knife | medkit, bandage, ammo_box, backpack, food_can, water_bottle, book, key, gpu, laptop, crypto_coin, drug_plant, drug_pack, flashlight, battery, tire, fuel_can, scrap_parts |
