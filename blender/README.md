# Assets 3D de mundo — Zona Morta

Modelos low-poly dos edifícios, veículos e props de mundo, gerados com Blender
5.3 em modo headless. Os glb de personagens/itens são gerados por outros
scripts (fora desta pasta).

## Regenerar tudo

A partir da raiz do projeto (`zona-morta/`):

```sh
blender --background --python blender/world/gen_buildings.py   # 13 edifícios
blender --background --python blender/world/gen_vehicles.py    # 5 veículos
blender --background --python blender/world/gen_props.py       # 18 props
```

Cada script exporta diretamente para `assets/models/<nome>.glb` e imprime o
número de triângulos de cada asset. Regenerar é idempotente (sobrescreve).

## Ficheiros

- `world/lib.py` — biblioteca partilhada: paleta, materiais (Principled BSDF),
  primitivas (`box`, `cyl`, `cone`, `wedge`), peças de edifício
  (`wall_front`, `window`, `door`, `flat_roof`) e exportação.
- `world/gen_buildings.py`, `world/gen_vehicles.py`, `world/gen_props.py` —
  um gerador por categoria.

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
