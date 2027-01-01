# Zona Morta — design

Decisões do brainstorm (2026-12-30). Ponto de partida: motor do Runevale (Three.js + Vite + TS, mundo por tiles, tick 600 ms, A*, save local).

## Fantasia
Survival moderno estilo DayZ + extração estilo Tarkov/Zero Sievert + hideout idle + economia negra (droga, cripto, mercado negro). Acordas numa zona rural isolada, no meio do nada; a cidade fica do outro lado da linha férrea e é rica em loot.

## Câmara e visual
- **Isométrica fixa estilo Project Zomboid**: yaw fixo (~45°), pitch ~30–35°, zoom limitado, sem rotação (ou rotação mínima opcional).
- 3D low-poly pixelado (o PZ é 2D isométrico; mantemos 3D com câmara isométrica).
- Cutaway: cada grupo de telhado/cobertura (incluindo beirais, alpendre, pórtico, passagem do silo e as palas independentes do posto e da plataforma) é ocultado pela sua pegada orientada sempre que cobre o jogador; as paredes exteriores ficam translúcidas (0,18×) e o mobiliário só aparece no interior real do edifício. Coberturas independentes que não estão por cima continuam visíveis e o passeio descoberto ao lado do alpendre não esconde o telhado principal. Quando um edifício (paredes ou cobertura) fica entre o jogador e a câmara isométrica, a linha de visão é testada com o pitch da câmara: as coberturas que a cruzam são ocultadas e as paredes ficam translúcidas para o jogador nunca ficar invisível atrás de uma parede, sem mostrar mobiliário fora do interior e mantendo visíveis as coberturas independentes que não bloqueiem a linha de visão.
- Render interno pixelado a 0,65×, com loot no chão legível (silhueta mínima e sombra de contacto) sem alterar posições nem alcance.
- Paleta moderna e sombria, dia/noite, chuva, névoa, texturas pixel 16×16.
- Moodles no HUD (vida, fome, sede, energia, temperatura, peso).

## Mundo
- **Dois mapas 64×64** ligados pelo comboio:
  - **Zona Rural (hub)**: clareira inicial (spawn), quinta, posto de abastecimento, estação de comboios, hideout.
  - **Cidade (raid)**: 8 POIs — mercado (T1), farmácia (T2), bairro residencial (T2), loja de eletrónica (T2), armaria (T3), hospital (T3), fábrica (T3), centro comercial (T4, dungeon com chefe).
- Fog of war, estradas, carros abandonados, POIs com tiers de loot e perigo.
- Noite mais perigosa (zombies mais rápidos/agressivos).

## Base e distritos de raid (inspiração ROB RUN)
Decisão de 2026-12-31. A **Base** é segura, persistente e cresce por compra. Os **mapas de raid** são perigosos e repõem loot e inimigos em cada incursão. Evolui o par Zona Rural/Cidade acima: a Zona Rural acolhe a base e a cidade divide-se em distritos por tier.

> Estado: os [interiores lootáveis](#interiores-lootáveis) estão no jogo na Zona Rural. A galeria inclui os modelos das Bases T1/T3, dos seis objetos de Cargo, das duas estações e dos oito novos POIs. A progressão da Base, o transporte e processamento de Cargo e os distritos jogáveis estão previstos no roadmap.

### Base em 3 tiers
| Tier | Local | Acesso | Estações e capacidade | Black Market |
|---|---|---|---|---|
| 1 | `trailer_base` — Rulote | Inicial | 2 estações | Catálogo T1 |
| 2 | Casa/Terreno médio | *Plot Title* no Black Market | 5 estações, +15% de armazenamento e de valor de venda | Catálogo T2 |
| 3 | `mansion_base` — Complexo/Mansão | *Plot Title* no Black Market | Todas as estações, até 9 GPUs, várias mesas de Cargo e de cultivo | Catálogo T3 |

- Subir de tier muda o local da base e o catálogo disponível.
- O tier da base limita o que se compra. O tier do distrito define o que se encontra e o risco.

### Distritos de raid e POIs
A lista de POIs está decidida. A repartição por distrito, o loot e o risco são uma primeira proposta.

| Distrito | POIs | Loot dominante | Risco |
|---|---|---|---|
| **T1 — Subúrbios** | Conveniência, Ferragens, Farmácia | Comida, ferramentas, materiais, medicamentos | Zombies dispersos |
| **T2 — Baixa Comercial** | Armaria, Joalharia, Hotel, Bar de Strip, Esquadra da Polícia | Armas, joias, dinheiro, equipamento tático | Mais zombies, saqueadores, alarmes |
| **T3 — Distrito Financeiro & Cultural** | Banco, Museu/Galeria, Hospital, Fábrica, Centro Comercial | Cofres, arte, GPUs, blueprints, material médico raro | Grupos armados e chefes |

## Cargo — objetos volumosos
- Não cabem nos slots do inventário e são carregados **nas 2 mãos**: `cargo_weed_plant`, `cargo_safe`, `cargo_weapon_case`, `cargo_money_bag`, `cargo_art_statue`, `cargo_jewelry_box`.
- Transportar reduz a velocidade e impede o uso de armas. **Sacar uma arma larga o objeto no chão**, onde pode ser recuperado.
- Conta como extraído quando chega ao **comboio** ou ao **carro**.
- Na base, o jogador escolhe entre **vender inteiro** no Black Market (imediato) ou **processar/colocar**: `grow_table` para plantas raras, `cargo_workbench` para abrir cofres, malas e caixas.
- O processamento demora **45–120 s** e acelera com as ferramentas certas. O tempo curto mantém a decisão dentro da sessão.

## Interiores lootáveis
- Os edifícios têm móveis 3D com conteúdo próprio, encostados às paredes e visíveis com o cutaway. `[E]` a ≤ 2,4 m abre o inventário com o móvel em destaque na coluna central. Com `Tab`, os móveis a ≤ 3,0 m aparecem listados por nome.
- O loot corresponde ao móvel:
  - Cozinha: `fridge`, `stove`, `kitchen_counter` — comida, água, utensílios.
  - Quarto e lavandaria: `dresser_poor`, `washing_machine` — roupa, trapos, ligaduras.
  - Comércio: `cash_register_counter`, `store_fridge`, `store_shelf`, `vending_machine` — moedas, chaves, mantimentos.
  - Oficina: `tool_cabinet`, `metal_shelf` — ferramentas e materiais.
  - Valor: `filing_cabinet`, `safe` — blueprints, GPUs, gazuas, munições.
  - Especializados: `medical_cabinet`, `gun_rack` — medicamentos e armas.
- Um móvel fica **por revistar** até ser aberto. O estado e o conteúdo são guardados. Na Zona Rural o loot não se repõe; nos mapas de raid será reposto por incursão.
- Os móveis também guardam itens, cada tipo com um número próprio de slots.
- Colocação: nunca sobre mobiliário embutido nem no metro livre atrás da porta, com espaço para o jogador à frente. A validação de layout do mapa verifica-o.

## Raid e extração
- **PvE single-player** com IA (zombies + saqueadores); sem servidor no MVP.
- **Comboio a cada 12 min**, janela de **90 s** para embarcar; raid de ~10–12 min; loot e inimigos repõem por raid.
- **Extração alternativa**: carro (bateria/pneus/combustível), túnel (lockpick/chave), último comboio (mais perigoso).
- **Objetivos de raid** opcionais: limpar loja, abrir cofre, ligar/desligar gerador, resgatar sobrevivente, desligar alarme, chefe.
- Perder o comboio: ficas na cidade até ao próximo ou pagas extração alternativa.

## Morte e risco — "dura mas justa"
- Morrer: perdes o loot transportado (fica um **saco** no local, recuperável numa próxima raid); voltas ao hideout.
- **Contentor seguro**: 2 slots (upgrade para 4).
- **Seguro**: pagas ~20% do valor do kit; recuperas ~50% ao fim de 30 min reais.
- **Scav run**: kit aleatório grátis a cada 20 min.
- Skills, atributos, hideout, banco, blueprints e reputação ficam sempre seguros.

## Progressão — só skills por uso
- **Sem nível global, sem XP global, sem árvores de talentos.**
- **13 skills (1–20)**, XP só por usar:
  - Combate: Corpo a corpo, Pistolas, Rifles
  - Recolha: Machado, Mineração
  - Ofícios: Mecânica, Eletrónica, Cozinha, Agricultura, Medicina
  - Crime/Comércio: Lockpick, Comércio
  - Sobrevivência: Resistência
- **Milestones a cada 5 níveis**: receitas/perks (Mecânica 5 → reparar motor; Eletrónica 5 → rig de cripto; Cozinha 5 → refeições; Lockpick 5 → baús trancados; Comércio 5 → melhores preços).
- **Livros/revistas** em POIs: XP extra ou desbloqueiam receitas.
- **Atributos derivados**: FOR (Corpo a corpo, Machado, Mineração), AGI (Pistolas, Rifles, Lockpick, Resistência), VIT (Agricultura, Medicina, Resistência), INT (Eletrónica, Cozinha, Comércio) — atributo = média das skills do grupo.
- **Criação**: 8 backgrounds (ex-militar, mecânico, médico, agricultor, hacker, comerciante, criminoso, estudante) que dão níveis iniciais + +15% XP em 2–3 skills; **2 traits positivos + 1 negativo** (ex.: Mãos de ouro, Sangue-frio, Estômago de ferro, Mochileiro / Fome nervosa, Pernas curtas, Fraco, Azarado).

## Combate — tempo real twin-stick
- **WASD** anda e define a direção do personagem; **rato** só interage (passar sobre itens mostra nome, descrição, dano/alcance, slots e bónus e **clique esquerdo** dispara/golpeia na direção em que o personagem está virado); **R** recarrega; **Control** alterna agachado; **Espaço** salta; **Shift** premido é sprint e um toque rápido alterna o trote; com a stamina esgotada o sprint cai ao trote; a roda do rato faz zoom. O movimento continua ativo com inventário, crafting ou contentor aberto; o clique para combater fica bloqueado nesses painéis.
- Velocidade sincronizada com a passada: `Walk` cobre ~1,39 m por ciclo, `Jog` ~2,55 m, `Run` ~2,65 m e `CrouchWalk` ~1,18 m, com `timeScale` calculado a partir da velocidade real e passos no contacto do pé (1,4 m/s a andar, 2,8 m/s a trote, 4,34 m/s a correr, 0,90 m/s agachado).
- Corpo a corpo em arco (`Attack` para bastões/machado, `AttackStab` para faca); armas de fogo em hip fire com recuo (`AttackShoot` para pistola/rifle, `AttackShotgun` para caçadeira) e precisão que cai com distância e movimento.
- Stamina, recarga, durabilidade/condição, mods simples (mira, silenciador, carregador).
- Inimigos: zombies lentos/rápidos (som/visão), saqueadores (patrulha, persegue, atira, recua), chefe por dungeon.
- Furtividade simples: agachar reduz barulho/visão; tiros atraem zombies.
- Lógica de dano/IA no tick 600 ms; input em tempo real.

## Idle / offline (até 8h)
- **Hideout**: rig de cripto (GPUs + energia + arrefecimento), culturas, lab de droga, recolhedor de água, fila de craft, seguro, restock do mercado negro.
- **Expedições**: mandar um scavenger a um POI descoberto 1–8h; volta com loot/XP/relatório (risco de ferimento/perda parcial).
- Relatório ao voltar.
- Sem combate automático nem raids offline.

## Economia negra
- **Mercado negro por rádio** no hideout: stock rotativo, compra/venda, contratos, **reputação 0–5**.
  - Estado: a primeira versão do mercado por rádio está no jogo — interage com o rádio do quintal do abrigo para comprar (stock limitado, reposto ao virar o dia de jogo) e vender loot, com saldo em moedas cripto e reputação 0–5 que melhora os preços. Contratos continuam no roadmap.
- **Droga**: cultivar ervas → processar no lab → vender (preço varia, risco de rusga/polícia; pode ser usada como stim).
- **Cripto**: GPUs de lojas/casas → rigs no hideout → moedas offline → vender (preço flutua).
- **Loot de POIs** e componentes também se vendem; preços dinâmicos simples por categoria.
- Comprar: armas, munições, coletes, blueprints, kits médicos, peças de carro.

## Quests e objetivos
> Estado: o jogo inclui um **diário de objetivos** inicial com 5 passos (estação, primeiro saque, refeição quente, ligadura e primeira troca no mercado negro), tracker no HUD, painel com `J`, recompensas de XP e progresso guardado. A cadeia principal, contratos e diárias continuam no roadmap.
- **Cadeia principal (10 passos)**: sobreviver à primeira noite → estação → primeiro comboio → trazer 3 itens da cidade → gerador → rig de cripto → vender no mercado negro → limpar o centro comercial → chefe do hospital → o que aconteceu à cidade.
- **Contratos do mercado negro**: 3 ativos, renovam a cada 24h (entregar loot, limpar POI, blueprint, chefe, componente raro).
- **Objetivos de raid** (opcionais) e **quests de POI** (chaves, cofres, notas, sobreviventes).
- **Diárias**: extrair com X loot, matar Y zombies, limpar um POI.

## Vitals
- Vida, Fome, Sede, Energia, Temperatura, Sangramento/Infeção, Peso (mochila limita carga).
- Comer/beber/cozinhar, fogueira aquece, cama recupera energia, meds curam.

## Sessão e ritmo
- Check-in de 2–5 min no hideout, raid de 10–12 min, offline até 8h.
- Single-player PvE no MVP; co-op/PvP opcional com Colyseus depois.

## Roadmap
1. **Fase 1 — Re-tema + extração**: mundo moderno (asfalto, casas, lojas, zombies, armas), estação + comboio + timer, cidade com POIs, extração, morte/saco/contentor seguro, câmara isométrica fixa.
2. **Fase 2 — Personagem**: backgrounds + traits, 13 skills por uso, atributos derivados, vitals (fome/sede/energia/temperatura/peso), milestones e livros.
3. **Fase 3 — Hideout + idle**: gerador, bancada, baús, cama, horta, recolhedor; craft/blueprints; rig de cripto; produção offline; expedições.
4. **Fase 4 — Economia negra**: mercado negro, contratos, lab de droga, veículo, POIs T3/T4, dungeon com chefe.
5. **Fase 5 — Extras**: eventos noturnos, rusgas, wipe sazonal, co-op/multiplayer.

## Em aberto
- Repartição final dos POIs pelos distritos T1/T2/T3 e correspondência com os tiers T1–T4 da cidade atual.
- Destino das estações, melhorias e itens guardados ao mudar de base.
- Nome final (Runevale: Zona Morta?).
- Lista fechada de traits e valores.
- Curva de XP das skills (1–20) e números de loot/preços.
- Som/áudio (Web Audio, sons de tiros, zombies, ambiente).
- Mapa detalhado da cidade e da zona rural.
