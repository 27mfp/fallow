# Guia de design e modelos do Zona Morta

Usa o [manual operacional](../AGENTS.md) para os comandos de geração e pré-commit.
O [documento de design](../DESIGN.md) regista a intenção e o roadmap. O
[manual Blender](../blender/README.md) dá contexto sobre a exportação.

## 1. Identidade visual e direção de arte

O Zona Morta é um survival moderno com um hub rural, incursões urbanas e um
esconderijo. À escala da câmara, a silhueta deve distinguir uma ameaça, um
recurso e uma entrada antes de o jogador reconhecer os detalhes.

A câmara em [scene.ts](../src/scene.ts) é ortográfica e fixa, com yaw de 45°
(`Math.PI / 4`) e pitch de 32,6° (`0.57` radianos). Segue o jogador e permite
zoom limitado. Revê volumes e contrastes na diagonal da câmara e à distância
normal de jogo. No Blender e no motor, **1 unidade = 1 metro**.

| Família | Frente no Blender | Frente no glTF | Origem |
|---|---|---|---|
| Edifícios, veículos e props | `+Y` | `-Z` | Centro de referência da base, chão em `z = 0` no Blender |
| Personagens e itens | `-Y` | `+Z` | Centro da base, chão em `z = 0` no Blender |
| Armas | `-Y` | `+Z` | Punho, à altura em que a mão deve agarrar |

Aplica *flat shading* e materiais Principled BSDF com cor base, roughness
geralmente alto e sem texturas externas. Usa poucos planos bem orientados,
arestas visíveis e acentos funcionais. Vidro, lentes e metal exposto admitem
roughness menor. A altura `z` do Blender passa a `y` no glTF.

| Uso | Mundo, `C` em [lib.py](../blender/world/lib.py) | Personagens e itens, `SPECS` em [generate.py](../blender/chars/generate.py) |
|---|---|---|
| Betão e superfícies escuras | `concrete` `#8a8d8f`, `asphalt` `#3d4043` | `dark` `#24272b`, `charcoal` `#262b2f` |
| Madeira e desgaste | `wood_weathered` `#695846`, `brick` `#8a5a44` | `wood` `#6b4f36`, `rust` `#8a4b2a` |
| Metal | `metal_dark` `#3a3d40`, `metal_rust` `#8a4f2d` | `gunmetal` `#3a3e44`, `steel` `#6b7178` |
| Vegetação e tecidos | `moss` `#5a6b3f`, `plant` `#5d7042` | `olive` `#4b5340`, `moss` `#56633f`, `leaf` `#5e7042` |
| Sinalética e vidro | `green_cross` `#4a7a52`, `red_cross` `#9b3a34`, `glass` `#2b3d4a` | `med_white` `#d8d6cc`, `red` `#8e2f28`, `optic_lens` `#3a8a96` |
| Pele e infeção | — | `skin` `#c39a7c`, `z_skin_a` `#7f9070`, `blood` `#6a2420` |

Reutiliza a cor da mesma família. Acrescenta um tom com nome semântico quando
for preciso distinguir um material ou uma função à escala de jogo. Confirma-o
de dia, à noite e na miniatura. No mundo, `mat(name, key, rough, metal)` lê a
cor de `C` e recebe roughness e metallic por chamada. Em `SPECS`, cada entrada
é um triplo (hex sRGB, roughness, metallic). `get_mat()` converte a cor sRGB
para linear e reutiliza o material pelo nome.

## 2. Itens de loot, materiais de fabrico e armas

Em [generate.py](../blender/chars/generate.py), define um `build_<nome>(b)`
e regista o par `("<nome>", build_<nome>)` em `ASSETS`. Usa `snake_case`
para a chave e o nome do GLB. `Builder.add()` recebe geometria, chave de
material e transformações locais. A rotação de `add()` é em graus e
`parent` aplica uma matriz ao conjunto. `Builder.finish()` constrói uma
mesh por asset e recalcula as normais.

| Primitiva | Aplicação |
|---|---|
| `box(sx, sy, sz)` | Caixa sólida centrada, por exemplo o corpo de um kit médico. |
| `tbox(sx0, sy0, sx1, sy1, h, ox=0.0, oy=0.0)` | Caixa afunilada com secções de base e topo diferentes. |
| `cyl(r0, r1, h, seg=8, cap=True)` | Cilindro ou tronco cónico em Z, com tampas opcionais. |
| `ring(seg, r_out, r_in, w)` | Anel oco com eixo em X, usado para pneus. |
| `tube(r_out, r_in, h, seg=12)` | Cilindro oco fechado em Z, para argolas e tubos com espessura. |
| `loft(rings, cap_start=True, cap_end=True)` | Superfície entre anéis 3D com o mesmo número de vértices. |
| `lathe(profile_rz, seg=12)` | Sólido de revolução em Z, por exemplo uma garrafa com gargalo. |
| `leaf_geo(length, width, arch=0.014, thick=0.004)` | Folha facetada arqueada, com espessura. |
| `seg(b, p1, p2, w, d, m, w2=None, d2=None, roll=0.0)` | Acrescenta uma secção de caixa orientada entre dois pontos. |
| `frame(p, direction, up=(0, 0, 1))` | Matriz local para orientar conjuntos, com `+Y` local na direção indicada. |

- **Itens** assentam em `z = 0` após exportar (`minY = 0.0000` em glTF,
  arredondado a quatro casas). O `main()` desloca os vértices em `-minz`
  quando o desvio ultrapassa `1e-4`. Põe o principal identificador visual na
  frente `-Y` e verifica que o centro da base faz sentido para pousar o item.
- **Armas** mantêm a origem no punho. Nos builders que modelam o cano ou a
  lâmina em `+Y`, `_weapon_finish(b)` roda o conjunto 180° em torno de Z,
  deixando-o em `-Y` (`+Z` glTF). Mantém a lista de exceções ao ajuste de
  `minz` no `main()` quando adicionares uma arma. Valida o encaixe na mão
  separadamente da posição de exposição no chão.
- **Orçamento de desenho** inferior a 1 000 triângulos por item ou arma.
  Começa pela silhueta e reserva detalhe para a forma ou o acento que
  identifica a peça na miniatura isométrica.

Segue `build_food_can()` e `build_water_bottle()` para rótulos cilíndricos
rentes ao corpo. Uma caixa saliente altera o contorno, e duas superfícies
coplanares cintilam. Para uma argola oca, usa `tube()` e roda o seu eixo
conforme necessário. Em `build_scrap_parts()`, o tubo inclinado, a flange
e os parafusos usam todos `parent=Mp`. Calcula as posições ao longo do eixo
local e aplica a mesma matriz `M` ao grupo para manter o contacto entre as
peças.

Exporta sempre seletivamente, só os itens da tarefa.

```sh
blender --background --python blender/chars/generate.py -- food_can scrap_parts
```

Segue a integração de [loot e mapas](#7-mapas-pois-loot-e-extrações) e
[galeria](#galeria-e-revisão-visual) para tornar o modelo encontrável onde se aplica.

## 3. Personagens, rigs e animações

Os dez personagens partilham a mesma anatomia. Humanos e zombies medem entre 1,70 e
1,82 m e o chefe 2,2 m.

| Ficheiro em [chars/](../blender/chars/) | Responsabilidade |
|---|---|
| [anatomy.py](../blender/chars/anatomy.py) | Perfis do corpo, grelhas com pesos, peças de roupa genéricas, armature e exportação. |
| [motion.py](../blender/chars/motion.py) | Poses procedurais, IK dos braços e montagem dos clips `Idle`, `Walk`, `Jog`, `Run`, `Attack`, `AttackStab`, `AttackShoot`, `AttackShotgun`, `CrouchIdle`, `CrouchWalk`, `Jump` e `JumpLand`. |
| [retarget_ual.py](../blender/chars/retarget_ual.py) | Retarget dos clips CC0 da Quaternius Universal Animation Library (`ual/`) para o rig do jogo; usado em `survivor`, `survivor_male` e `survivor_female`. |
| [characters.py](../blender/chars/characters.py) | Os oito personagens fixos. [rig.py](../blender/chars/rig.py) exporta-os. |
| [gen_modular_survivor.py](../blender/chars/gen_modular_survivor.py) | `survivor_male` e `survivor_female`, com 26 malhas vestíveis. |

**Malhas contínuas.** Um `Grid` é uma sequência de anéis de vértices com pesos. Os braços
nascem dentro do peito e as pernas dentro da bacia, com pesos graduais em ombros, cotovelos,
joelhos e pescoço. Altera as proporções em `MALE_*`, `FEMALE_*` e `HEAD`, ou deforma-as por
arquétipo com os parâmetros `torso`, `head`, `limb`, `leg` e `arm_fix` de `Body`.

**Roupa por offset.** `grid.offset(d)` afasta a superfície `d` metros e conserva os pesos.
Duas camadas com folgas diferentes dobram em conjunto. As folgas estão no topo de
`gen_modular_survivor.py`. Para peças rígidas usa `on_torso()`, `plate()` ou `pack_frame()`,
que se apoiam na superfície do tronco. Evita caixas em coordenadas fixas.

**Lados.** `.R` é o lado direito anatómico, em `-X` no Blender, e `.L` o esquerdo.

**Rig de 18 ossos.** `Root`, `Hips`, `Spine`, `Chest`, `Head`, `UpperArm.L/R`, `Forearm.L/R`,
`Hand.L/R`, `Arm.R`, `Thigh.L/R`, `Shin.L/R` e `Foot.L/R`. `Arm.R` é um osso auxiliar vertical com 57 cm. A ponta fica
na palma direita e, em repouso, a arma aponta para `+Z` no glTF. `src/entities/` depende destes
valores. Os clips animam `Arm.R` à parte do antebraço para manter o cano orientado. O rifle, o
cajado e o cutelo pertencem-lhe, e as mãos do `raider` e do `scavenger` chegam ao adereço por IK.
`Hand.L/R` leva a palma, dedos e polegar, e o `Foot.L/R` os pés e o calçado.

**Clips.** A 24 fps: `Idle`, `Walk`, `Jog`, `Run`, `Attack`, `AttackStab`, `AttackShoot`,
`AttackShotgun`, `CrouchIdle`, `CrouchWalk`, `Jump`, `JumpLand` e, nos personagens com retarget
UAL, `PistolIdle` e `PistolShoot` (postura de pistola em repouso/movimento e disparo).
Nos três personagens com retarget UAL (`survivor`, `survivor_male`, `survivor_female`) as
durações vêm de `CLIP_MAP` em `retarget_ual.py` (p. ex. `Walk` 32 f de `Walk_Loop`, `Jog` 22 f
de `Jog_Fwd_Loop`, `Run` 16 f de `Sprint_Loop`, `CrouchWalk` 48 f, `PistolIdle` 40 f de
`Pistol_Idle_Loop`, `PistolShoot` 15 f de `Pistol_Shoot`); `Jog`, `PistolIdle` e `PistolShoot`
só existem nesses personagens. Nos restantes os clips são procedurais e as durações estão em
`LENGTH` de `motion.py`. Com pistola equipada, o jogador usa `PistolIdle` em repouso e como
camada superior em movimento, e `PistolShoot` no disparo (em movimento, só tronco e braços).
O motor escolhe o clip de ataque pelo tipo de arma (`Attack` para bastões/machado, `AttackStab`
para faca, `AttackShoot` para pistola/rifle e `AttackShotgun` para caçadeira) e usa a fase do
`Walk`/`Jog`/`Run`/`CrouchWalk` para disparar os passos no contacto do pé. Em movimento, o ataque
usa só a camada superior (tronco e braços) para as pernas não patinarem. O `Jump` começa e termina
em pé; `JumpLand` cobre a aterragem parada. Os pés assentam no chão em todos os fotogramas: o
solver ajusta a altura da anca pela sola mais baixa. As passadas cobrem ~1,39 m (`Walk`),
~2,55 m (`Jog`), ~2,65 m (`Run`) e ~1,18 m (`CrouchWalk`) por ciclo; o jogo deriva daí o
`timeScale` para os pés não deslizarem. `scripts/anim-videos.mjs`
grava vídeos e folhas de contacto em `gallery/renders/lote26_animacoes/` para revisão, e o
separador **Laboratório de Animação** da galeria permite testar cada personagem com qualquer
arma/item na mão, clip a clip e fotograma a fotograma.

**Orçamento.** Menos de 2 400 triângulos por personagem fixo. `rig.py` retira os anéis
redundantes e as faces que nenhuma câmara vê. Nos modulares, o corpo base fica abaixo de 2 400.

```sh
blender --background --python blender/chars/rig.py -- survivor
blender --background --python blender/chars/gen_modular_survivor.py -- female
python3 blender/chars/validate_rig.py
blender --background --python blender/chars/validate_rig.py -- survivor survivor_female
blender --background --python blender/chars/rig_preview.py -- survivor:Walk:0,5 survivor_male:Attack:6@tatico:58
```

A validação em Python confirma ossos, clips, pesos, chão, alturas, orçamento e as 26 malhas.
No Blender reimporta os GLB, verifica o chão em todos os fotogramas e mede se o corpo sai da
roupa. O último comando escreve a pré-visualização em `/tmp/opencode/zm_preview.png`.
`rig_preview.py -- sheets` gera as pranchas de
[lote20_personagens_opus](../gallery/renders/lote20_personagens_opus/).

Para um novo personagem, acrescenta a função a `BUILDERS`, a pose a `pose()` em `motion.py`, a
altura a `FIXED` em `validate_rig.py` e o nome à galeria. Se entrar no jogo, atualiza também
[world/](../src/world/index.ts) e [entities/](../src/entities/index.ts).

## 4. Edifícios e POIs

Em [gen_buildings.py](../blender/world/gen_buildings.py), segue
`reset_scene()`, construção, `export_glb("<nome>")` e registo em
`BUILDERS`. Usa as primitivas de [lib.py](../blender/world/lib.py).
Assenta o soco em `z = 0` e vira a fachada para `+Y` (`-Z` glTF).
Centra o vão principal em `x = 0`. Em `src/world/builder.ts`,
`placeBuilding()` cria os colisores das paredes e reserva a zona de entrada à
frente do vão local, com `DOOR_CLEARANCE = 1` m de profundidade e a largura do
vão. Modela um vão visual compatível e testa a passagem no jogo. Portas laterais ou traseiras desenhadas no GLB exigem colisões
próprias se estiverem destinadas a abrir passagem.

**Regra do cutaway.** Todos os objetos de cobertura começam por `roof`,
incluindo lajes, beirais, platibandas, claraboias, heliportos, letreiros de
telhado e HVAC. `rooftop_*` satisfaz a mesma regra. Mantém cada cobertura
e acessório como objeto separado para o motor poder alternar a visibilidade.
Prateleiras, balcões, divisórias e sinalética presa à fachada podem ficar
visíveis, desde que o interior continue legível. Em `src/world/`,
`updateCutaway()` agrupa os nós `roof*` por cobertura e calcula a pegada
orientada de cada grupo a partir do GLB. Cada cobertura oculta-se quando o
jogador está por baixo dela (margem de 0,02 m), sem esconder as restantes.
Alpendres, pórticos e palas exteriores com prefixo próprio devem ser
registados em `EXTERNAL_ROOF_GROUPS` para manterem pegada independente;
`opensBuilding` abre também o telhado principal quando a cobertura fica
entre o jogador e a câmara. Além disso, `updateCutaway()` testa a linha de
visão até à câmara isométrica (direção de `cam.yaw`, inclinação de
`cam.pitch`): as paredes e cada cobertura cuja pegada interseta essa linha
abaixo da altura do topo ficam translúcidas (paredes a 0,18×) ou ocultas,
para o jogador nunca desaparecer atrás de um edifício; coberturas
independentes que não bloqueiem a linha continuam visíveis. Dentro do
edifício ou sob a pala da estação, as paredes exteriores passam a
translúcidas e o mobiliário só aparece no interior real.

- Cobertura plana: usa `flat_roof(..., loc=(x, y))` para posicionar a laje.
  `parapet_roof()` faz isso e acrescenta platibandas. O combinado
  `roof_helipad*` do hospital é um exemplo de cobertura com acessórios.
- Cobertura inclinada: usa `gable_roof()` para duas águas ou extrude
  secções em XZ com `profile_y()`, como na cobertura gambrel de
  `farm_barn()`. Dá espessura às peças visíveis, fecha as empenas e separa
  as faces decorativas dos planos que as suportam para evitar *z-fighting*.
- Rural: usa alpendres, beirais, chaminés e entabuamento, com o contraste do
  estilo Project Zomboid. Em `house_a()`, a pala do alpendre desaparece
  com o telhado para deixar a entrada legível.
- Urbano: usa montras e toldos para T1/T2 e sinalética 3D com formas simples
  e contraste para identificar também T3/T4. Usa `storefront_bay()`,
  `sloped_awning()` e `cross_3d()` como referências. Inclui portas de serviço
  traseiras onde fizerem sentido para armazéns, clínica ou lojas. Reserva
  espaço para a circulação interior e testa a leitura com a cobertura oculta.

## 5. Veículos

Em [gen_vehicles.py](../blender/world/gen_vehicles.py), começa por
`reset_scene()`, constrói a carroçaria e exporta com `export_glb()` de
[lib.py](../blender/world/lib.py). A frente é `+Y` no Blender (`-Z` no
glTF). Os pneus assentam em `z = 0`. Mantém **zero nós `roof*`**, incluindo
no tejadilho. Segue nomes como `cabin_roof` ou `wagon_top` para ficar fora
do cutaway.

Usa `profile_x()` para extrudir uma silhueta YZ na largura e
`profile_y()` para extrudir uma secção XZ no comprimento. Define com eles
capô e para-brisas inclinados, uma cabine com pilares A/B/C quando
aplicável e um tejadilho legível. Segue `car_wheel()`, `fender_arch()` e
`add_side_mirror()` para rodas, cavas e espelhos. Usa acentos distintos
para faróis, piscas e luzes traseiras. Aponta a **600–1 500 triângulos**
por veículo. Os GLB de referência `car_sedan` e `train_wagon` têm
1 048 e 1 468 triângulos, respetivamente.

Para veículos ferroviários, a bitola é exatamente **1,40 m**.
`train_wagon()` usa `train_wheel(..., x_tread=sx * 0.70, ...)` para
centrar as bandas de rolamento em `x = ±0.70 m` no Blender. Depois
de rodar o vagão no mapa, confirma o alinhamento com os dois carris e
a folga de todo o vagão no corredor ferroviário. Se acrescentares um
veículo, atualiza a lista de funções no ponto de entrada do gerador.
Para exportar um só modelo, usa a chamada seletiva do [manual operacional](../AGENTS.md).

## 6. Props e estações do esconderijo

Define a função e regista-a em `PROPS` de
[gen_props.py](../blender/world/gen_props.py). Os objetos de Cargo, as estações
`cargo_workbench` e `grow_table` e as bases T1/T3 partilham o gerador
[gen_cargo_and_bases.py](../blender/world/gen_cargo_and_bases.py) e a lista
`BUILDERS`. Mantém a base em `z = 0`, a frente em `+Y` para props orientáveis
e **zero nós `roof*`** nos props, no Cargo e nas estações.

Para árvores, `limb_chain()` gera malhas contínuas a partir de pares
(posição, raio). Usa `LimbChain.at(seg_idx, t)`, `radius()` e `tangent()`
para colocar cada ramo filho no eixo e no raio do ramo pai. Enterra a união
com `embed` quando necessário e confirma visualmente que os ramos e raízes
tocam no tronco. Consulta `dead_tree_a()` como referência. Em props modulares,
preserva dimensões exatas. `fence_segment()` mede **2,000 m** em X
(`[-1.000, +1.000]`). As travessas chegam às extremidades e os postes ficam
ligeiramente recuados para permitir repetição a cada 2 m.

| Estação | Forma e acesso |
|---|---|
| `workbench` | Tampo e ferramentas visíveis, com espaço de pé à frente. |
| `campfire` | Aro de pedras, brasas e tripé, cerca de 1,20 × 1,20 m de base. |
| `bed` | Cabeceira atrás, colchão e cobertor legíveis, cerca de 1,05 × 2,05 m de base. |
| `drug_lab` | Bancada com equipamento disposto sobre o tampo, cerca de 1,65 × 0,78 m de base. |
| `gpu_rig` | Estrutura aberta com placas, ventoinhas e frente legível. |
| `water_collector` | Recipiente reconhecível e zona de acesso à torneira. |
| `generator` | Carcaça compacta com comandos e grelhas distinguíveis. |
| `garden_plot` | Canteiro baixo, com bordadura e acesso a partir do caminho. |

Mede a pegada com todos os acessórios e reserva espaço de aproximação fora
do colisor. Confirma a colocação em `src/world/` e instancia o modelo onde
for usado. Para estações com receitas, faz corresponder o identificador a
`StationKind` em [recipes/](../src/recipes/index.ts). Atualmente, `workbench`,
`campfire`, `drug_lab` e `garden_plot` fazem parte desse catálogo. Cama,
recolhedor, gerador e rig podem ter interações próprias. O GLB fornece só
a representação visual.

## 7. Mapas, POIs, loot e extrações

Em [world/](../src/world/index.ts), o mapa rural mede 64 × 64 m (`WORLD_HALF = 32`,
`WORLD_LIMIT = 31`). Tem estradas em cruz com 7 m de largura e carris
centrados em `z = 22`. Adiciona o GLB a `MODELS_USED` e coloca-o com
`placeBuilding()` ou `place()`. Distingue a pegada visual do colisor:
`place()` suporta o tamanho todo, `'shrink'` (80%) e `false`. Usa
`faceTo()` para orientar modelos de frente `-Z` para um alvo.

Em [cityMap/](../src/cityMap/index.ts), a cidade mede **88 × 88 m** à escala
dos GLB (`CITY_HALF = 44`, `CITY_LIMIT = 43`). Desenha primeiro os
troços, passeios e entroncamento em `CITY_ROADS` e deixa livre
`CITY_RAIL`, com centro em `CITY_RAIL_Z = 39`. A fábrica ocupa
25,490 × 32,650 m e o hospital 21,250 × 18,139 m de pegada sem cobertura,
pelo que convém reservar primeiro espaço para os maiores POIs.
No checkout de referência, `main.ts` arranca o mapa rural.
`CITY_*` fornece dados e `validateCityLayout()` para a integração da cidade.

### Móveis com saque

`INTERIORS`, em `src/world/`, lista os móveis de cada edifício: modelo, parede
(`fundo`, `esquerda` ou `direita`, vista de quem entra) e posição ao longo dela.
O código encosta-os à parede a partir da caixa do GLB. `layoutIssues` acusa
sobreposições com paredes, mobiliário embutido, outros móveis e o metro livre
atrás da porta. O mobiliário embutido novo tem de constar em `furniture`, em
`BUILDING_SPECS`. Para um tipo novo, acrescenta a entrada em `CATALOG` de
[containers.ts](../src/containers.ts) e o GLB à lista de [assets.ts](../src/assets.ts).
O `id` guardado inclui o índice na lista, por isso acrescenta os móveis novos no fim.

### Medir e validar as pegadas

Carrega os GLB reais com [assets.ts](../src/assets.ts) e mede cada instância
antes da translação e rotação no mapa. Usa uma `Box3` e as matrizes dos
nós atualizadas. Para edifícios, exclui as malhas cujo nome começa por
`roof`, tal como `localBox(group, true)` no rural. Para veículos e props
usa todas as malhas. A abordagem pressupõe objetos de cobertura separados.
Na cidade usa tanto o centro local da caixa como o tamanho, pois a caixa
pode ser assimétrica em relação à origem de exportação.

Exemplo em TypeScript para executar no contexto do jogo, onde o Vite
resolve os imports dos GLB.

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
  if (!asset) throw new Error(`Modelo em falta: ${p.model}`);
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
  if (bounds.isEmpty()) throw new Error(`Pegada vazia: ${p.id}`);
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

Exige **zero sobreposições reportadas e zero violações de limites**.
`validateCityLayout()` roda os centros e as extensões no plano XZ, compara
caixas alinhadas com os eixos e admite uma tolerância de contacto de 0,02 m.
O comboio identificado por `CITY_TRAIN.id` fica integralmente dentro do
corredor férreo. Os veículos de estrada podem ocupar um troço quando cabem
integralmente na faixa de rodagem. Os passeios e entroncamentos ficam livres.
O validador rural verifica todas as pegadas contra os limites, testa os
edifícios contra estradas e carris, e compara pares com edifícios e pares
de veículos. Confirma também as folgas entre props, os percursos a pé e
a geometria visível em ângulos que a caixa simplifica.

Para o rural, faz o build e usa `DUMP_FOOTPRINTS=1 node scripts/capture.mjs layout`.
Confirma `LAYOUT ISSUES: nenhum` e inspeciona `map-top.png`. O limite de
zoom em `scene.ts` faz com que esta imagem mostre só o centro do mapa.
O validador rural verifica todas as pegadas, incluindo as que ficam fora
do enquadramento. O script de capturas usa o mundo exposto por `main.ts`,
pelo que a cidade precisa da validação própria sobre os seus GLB e posições.

### POIs, loot e saída da raid

- Adiciona a `CITY_POIS` um `id` único, `model`, `x`, `z`, `ry`,
  nome, descrição e `tier`. Usa `annexes` para um segundo edifício, como
  `casa-b` no Bairro Residencial. `CITY_BUILDINGS` inclui os POIs, anexos
  e a estação.
- Gradua risco e recompensa com os exemplos atuais. T1 é o Mercado, com
  mantimentos. T2 inclui Farmácia, Bairro Residencial e Loja de Eletrónica.
  T3 inclui Armaria, Hospital e Fábrica, com loot especializado e mais
  inimigos. T4 é o Centro Comercial, com loot raro e um chefe no átrio.
- Define `lootTable` com IDs de itens reais e põe `lootPoints` em
  coordenadas mundiais alcançáveis, junto de superfícies coerentes. Define
  `enemies` com `kind`, posição e rotação. Por exemplo, no Mercado, o
  `shop_small` está em `(-34, 12)` e um ponto de loot em `(-34, 11)`.
  `CITY_LOOT_SPAWNS` e `CITY_ENEMY_SPAWNS` propagam `poiId` e `tier`.
- Liga o acesso à cidade a `CITY_ARRIVAL` e descreve as saídas em
  `CITY_EXTRACTIONS`. O comboio associa estação e veículo por ID, com
  intervalo de 12 min e janela de 90 s. O carro aponta para
  `carro-extracao` e exige todos os IDs de `allOf` (`battery`, `tire`,
  `fuel_can`). O túnel aceita um de `anyOf` (`key`, `lockpick_set`).
  Confirma que cada ponto fica acessível com os colisores ativos e valida
  os requisitos e o relógio no fluxo que consome estes dados. O validador
  geométrico recebe pegadas de objetos e não verifica esses pontos.

## 8. Sistemas de jogo e extensão

### Fabrico e competências

Adiciona uma entrada em `RECIPES` de [recipes/](../src/recipes/index.ts) com
ID, nome, descrição, `station`, ingredientes e output, `skill`,
`minSkillLevel`, `xpReward` e `craftTimeSec`. Usa `item(id, qty)` para
quantidades. Para uma receita com projeto obrigatório, ativa
`blueprintRequired` e passa o ID da **receita** no conjunto de projetos
desbloqueados. O catálogo de estações também inclui `hand` para fabrico à mão.

Exemplo existente: `barbed_bat` consome uma unidade de cada
`wood_planks`, `nails_box` e `wire_spool`, exige `hammer` em `tools`
e conserva-o. Requer `melee` 5, demora 16 s e atribui 25 de XP base.
`canCraft()` agrega ingredientes repetidos e reserva uma unidade por
ferramenta, mesmo que o mesmo ID seja também consumível. Ao concluir o
tempo que a estação ou fila controla, usa `performCraft()`. O
`InventoryAdapter.exchange()` deve verificar e aplicar consumo e entrega
em conjunto. A XP e os eventos são produzidos depois de a troca ter sucesso.

As 13 competências de [skills/](../src/skills/index.ts) progridem por uso
até ao nível 20.

| Grupo | IDs |
|---|---|
| Combate | `melee`, `pistols`, `rifles` |
| Recolha | `woodcutting`, `mining` |
| Ofícios | `mechanics`, `electronics`, `cooking`, `farming`, `medicine` |
| Crime/Comércio | `lockpicking`, `trading` |
| Sobrevivência | `endurance` |

Os marcos em `MILESTONES` são gerados nos níveis 5, 10, 15 e 20
(`<skillId>_<nível>`). Para alinhar uma receita com `medicine_5`, segue
`medkit` e usa `skill: 'medicine', minSkillLevel: 5`. Atualiza a
descrição correspondente em `MILESTONE_DESCRIPTIONS` se o marco mudar.
`canCraft()` verifica o nível diretamente. Usa `hasMilestone()` nos
perks que precisem desse predicado e os eventos de `gainSkillXp()` para
comunicar níveis e marcos atingidos.

### Áudio procedural

Em [audio.ts](../src/audio.ts), acrescenta um método a `SoundEngine`
e liga-o ao evento correspondente quando houver um consumidor no jogo.
Segue `playFootstep()`, que combina uma banda de ruído com um tom curto
conforme o piso. Usa `Mixer.noise()` ou `Mixer.tone()` com duração,
envelope e pico adequados. As fontes são buffers de ruído e osciladores
Web Audio, sem ficheiros externos. `variation()` dá um fator entre
0,93 e 1,07, aplicado à frequência do filtro de ruído e a tons
selecionados. Varia ligeiramente os efeitos repetidos e usa
`this.active` para respeitar volume, silêncio e estado do contexto.

Chama `audio.unlock()` num gesto do jogador. Mantém o encaminhamento pelo
bus com filtro passa-baixo, compressor dinâmico, limitador suave
(`WaveShaper`) e ganho master. Testa efeitos isolados e simultâneos,
volume e silêncio, e confirma o som ambiente quando chove ou anoitece
(`setAmbience({ rainIntensity, isNight })`).

### Clima e iluminação

Em [atmosphere/](../src/atmosphere/index.ts), acrescenta um clima a `Weather`
e à tabela `WEATHER`, com chuva, névoa e nebulosidade. Usa
`setWeather()` e deixa `update()` interpolar até aos novos valores.
Se o clima tiver lógica própria, verifica também as condições usadas
na progressão de efeitos, como a temporização de relâmpagos de
`tempestade`.

Para ajustar a iluminação, acrescenta ou afina um ponto horário em
`LIGHT_FRAMES`. Ordena os pontos e mantém a repetição de `MIDNIGHT` às
24 h para fechar o ciclo. `lightFrame()` parametriza céu, sol, luz
hemisférica, chão, intensidades, névoa e postes. Se acrescentares uma fase,
atualiza `DayPhase` e `dayPhase()`. O perigo tem os seus próprios limites
em `getDangerModifiers()`: antes das 06:00 e a partir das 20:00, os zombies
têm multiplicadores de 1,25 para velocidade e 1,35 para agressividade.

No ponto de integração, avança `update(dt, playerPos, playerAim)` em
segundos e volta a chamar `registerLampPosts()` após uma transição de
mapa. Testa transições diurnas, noite, chuva, pausa e lanterna. Os módulos
de fabrico, competências, áudio e atmosfera disponibilizam as respetivas
APIs. Confirma o consumidor em [main.ts](../src/main.ts) antes de assumir
que uma alteração ao módulo aparece durante o jogo.

### Galeria e revisão visual

Adiciona o nome do GLB, sem extensão, ao grupo correto de `CATEGORIES`
em [gallery.js](../gallery/gallery.js). O visualizador carrega-o de
`../assets/models/<nome>.glb`. `WORLD_FRONT_NEG_Z` e `thumbYawFor()`
orientam a miniatura por categoria. Confirma a contagem, a pesquisa, o
filtro e as dimensões do modelo. Em personagens, confirma que o visualizador
oferece os dez clips e que os reproduz corretamente. O separador **Laboratório de Animação**
(`gallery/showcase-lab.js`) permite escolher personagem, fato e qualquer arma/item na mão,
reproduzir ou avançar fotograma a fotograma, mudar o ângulo da câmara e ajustar a pega/escala
do item para afinar animações e agarras.

1. Produz renders Cycles frontal e traseiro para cada modelo alterado, e
   uma terceira vista de cutaway para edifícios, ocultando `roof*` no
   Blender. Confirma base, orientação, contactos, normais, faces sem
   cintilação e leitura do interior. As folhas de contacto de personagens,
   armas e itens podem ser geradas com [preview.py](../blender/chars/preview.py)
   e os frames de animação com [rig_preview.py](../blender/chars/rig_preview.py).
   Usa os lotes de [gallery/renders/](../gallery/renders/) como referência.
2. Serve `gallery/` por HTTP com o comando do [manual operacional](../AGENTS.md).
   Inspeciona miniatura e visualizador e confirma que a consola não tem
   erros de carregamento.
3. Executa `npm run build` e `node scripts/capture.mjs all`. Inspeciona
   o mapa top-down e as sequências de marcha e perseguição. Confirma
   ausência de erros de consola, incluindo `PAGEERROR`, e abre o jogo
   para verificar entrada, saída e cutaway quando a alteração os afetar.
   As capturas de [capture.mjs](../scripts/capture.mjs) são do jogo. Revê
   também a galeria no seu próprio URL.
4. Valida os rigs e, se mexeste num mapa, confirma zero problemas no
   validador respetivo. Guarda apenas a evidência pedida para a tarefa.
