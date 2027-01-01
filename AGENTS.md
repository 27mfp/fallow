# Trabalhar no Zona Morta

Lê este ficheiro antes de alterar qualquer conteúdo em `zona-morta/`.
Executa os comandos abaixo na raiz de `zona-morta/`, dentro da worktree ativa.

## Referências obrigatórias

- [DESIGN.md](DESIGN.md) guarda as decisões de design e o roadmap. Preserva-o.
- [Guia de design e modelos](docs/GUIA_DESIGN_E_MODELOS.md) documenta as convenções
  de geometria, rigs, mapas e sistemas, com exemplos baseados no código.
- [Manual Blender](blender/README.md) descreve o pipeline de exportação. Confirma
  as listas e os números históricos no código e nos GLB efetivamente presentes.
- [README.md](README.md) indica os pontos de entrada para desenvolvimento.

## Mapa do projeto

| Caminho | Responsabilidade |
|---|---|
| [src/](src/) | Three.js, Vite e TypeScript. `main.ts` arranca o jogo, `scene.ts` controla a câmara e `assets.ts` carrega os modelos. |
| [src/world/](src/world/) | Mapa rural, pegadas, colisões, cutaway e validação de layout; `data.ts` guarda `INTERIORS` e os dados do mapa. |
| [src/containers.ts](src/containers.ts) | Móveis com saque: catálogo por tipo, alcance, transferências e estado guardado. A posição de cada móvel está em `INTERIORS`, em `src/world/data.ts`. |
| [src/cityMap/](src/cityMap/) | Dados e validação de layout da cidade, POIs, loot, inimigos e extrações. |
| [src/ui/](src/ui/) e [src/styles/](src/styles/) | HUD, inventário, ajuda, minimapa e estilos em parciais por responsabilidade. |
| [src/game/](src/game/) | Ações, simulação, input, locomoção, interação e ferramentas de diagnóstico. |
| [src/entities/](src/entities/), [src/inventory/](src/inventory/) e [src/handPose/](src/handPose/) | Personagens e IA, inventário e vitais, e pegas/IK das mãos. |
| [src/recipes/](src/recipes/), [src/skills/](src/skills/) e [src/atmosphere/](src/atmosphere/) | Receitas e fabrico, competências e atributos, clima e iluminação. |
| [blender/world/](blender/world/) | Geradores Blender headless de edifícios, veículos e props, com biblioteca comum. |
| [blender/chars/](blender/chars/) | Gerador de personagens, armas e loot, pipeline de rig e validação. |
| [assets/models/](assets/models/) | Modelos `.glb` versionados, carregados pelo jogo e pela galeria. |
| [gallery/](gallery/) | Catálogo de modelos, visualizador de animações e renders de referência. |
| [scripts/capture.mjs](scripts/capture.mjs) | Capturas Playwright de layout rural, marcha, perseguição, movimento e inventário. |
| [scripts/verify.mjs](scripts/verify.mjs) | Regressão de WASD, movimento, interação, armas, cutaway e oclusão. |
| [scripts/anim-videos.mjs](scripts/anim-videos.mjs) | Vídeos das animações, folhas de contacto e capturas de oclusão/dica. |

## Regras do projeto

- Usa português de Portugal no código novo em linguagem natural, na documentação
  e nos commits. Mantém os identificadores e os contratos existentes.
- Preserva `DESIGN.md` como registo das decisões. Distingue o roadmap do comportamento implementado.
- Trabalha na worktree ativa, verifica `git status` antes de editar e preserva o trabalho em paralelo.
- Faz apenas commits locais. Nunca faças `push` nem `merge`.
- Em `generate.py`, passa sempre `-- <nomes>` com uma lista explícita de itens ou armas.
  Os oito personagens fixos (`survivor`, `zombie_a`, `zombie_b`, `zombie_c`, `raider`, `trader`,
  `scavenger`, `boss`) saem de `rig.py`. Os jogáveis `survivor_male` e `survivor_female`
  saem de `gen_modular_survivor.py`.
- Nunca incluas `__pycache__`, bytecode Python ou saídas de build no commit.
- Mantém a escala de 1 unidade por metro e confirma a orientação após exportar.
- Em edifícios, todos os objetos de cobertura e respetivos acessórios começam
  por `roof`. Em veículos e props, nenhum nó pode ter esse prefixo.

## Desenvolvimento

```sh
npm ci
npm run dev
```

O build produz `dist/index.html` com os assets incorporados. O script de
capturas abre esse ficheiro, por isso recompila antes de o executar.

## Geração seletiva

Substitui os nomes dos exemplos pelos modelos da tarefa. Os geradores
sobrescrevem os GLB correspondentes em `assets/models/`.

```sh
# Combina os itens e as armas a regenerar numa lista explícita.
blender --background --python blender/chars/generate.py -- food_can pistol
# Personagens com armature e os dez clips.
blender --background --python blender/chars/rig.py -- survivor boss
# Jogáveis modulares, com as 26 peças vestíveis.
blender --background --python blender/chars/gen_modular_survivor.py -- male female
# Edifícios e props.
blender --background --python blender/world/gen_buildings.py -- house_a train_station
blender --background --python blender/world/gen_props.py -- bench workbench
# Cargo, estações de Cargo e bases.
blender --background --python blender/world/gen_cargo_and_bases.py -- cargo_safe grow_table trailer_base
# Um veículo. O ponto de entrada normal de gen_vehicles.py gera os cinco.
blender --background --python-expr "import runpy; runpy.run_path('blender/world/gen_vehicles.py')['car_sedan']()"
```

Confirma os nomes e a contagem de exportações no log. `generate.py`
ignora nomes desconhecidos no filtro. Se alterares uma primitiva
partilhada, revê cada modelo afetado antes de selecionar o que regenerar.

## Validação obrigatória antes do commit

```sh
npm run build
node scripts/capture.mjs all
node scripts/verify.mjs
python3 blender/chars/validate_rig.py
blender --background --python blender/chars/validate_rig.py
git diff --cached --check
```

- `capture.mjs` e `verify.mjs` dependem do Playwright instalado pelo
  `playwright-cli` do sistema e do Chromium. Por omissão, as capturas gravam em
  `/tmp/opencode/zm-frames`.
- Lê o log e inspeciona os PNG. Exige `LAYOUT ISSUES: nenhum`, ausência de
  erros de consola e marcha e perseguição coerentes. O script imprime problemas
  de layout e erros de consola, pelo que o código de saída é insuficiente.
- Para alterações à cidade, valida também as pegadas reais com
  `validateCityLayout`. Confirma limites, vias, carris e acesso aos pontos de interação.
- Para alterações a personagens, valida a reimportação com Blender e inspeciona
  os frames de `rig_preview.py`. Para edifícios, revê a frente, a traseira e o cutaway.
- Prepara no índice apenas os ficheiros da tarefa. Usa `code-review` sobre
  `git diff --cached` e confirma com `git status --short`. Repete a revisão se o
  conteúdo preparado mudar.

## Galeria

```sh
python3 -m http.server 8765 --bind 0.0.0.0
```

Abre [a galeria local](http://127.0.0.1:8765/gallery/). O servidor escuta em
todas as interfaces. Regista novos modelos em `CATEGORIES` de
[gallery.js](gallery/gallery.js) e confirma a miniatura, a orientação e a
ficha do modelo. Para personagens, percorre `Idle`, `Walk`, `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk` e `Jump`.
