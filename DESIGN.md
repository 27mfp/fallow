# Zona Morta — design

Decisões do brainstorm (2026-12-30). Ponto de partida: motor do Runevale (Three.js + Vite + TS, mundo por tiles, tick 600 ms, A*, save local).

## Fantasia
Survival moderno estilo DayZ + extração estilo Tarkov/Zero Sievert + hideout idle + economia negra (droga, cripto, mercado negro). Acordas numa zona rural isolada, no meio do nada; a cidade fica do outro lado da linha férrea e é rica em loot.

## Câmara e visual
- **Isométrica fixa estilo Project Zomboid**: yaw fixo (~45°), pitch ~30–35°, zoom limitado, sem rotação (ou rotação mínima opcional).
- 3D low-poly pixelado (o PZ é 2D isométrico; mantemos 3D com câmara isométrica).
- Telhados/paredes exteriores escondidos quando o jogador entra em edifícios (cutaway).
- Paleta moderna e sombria, dia/noite, chuva, névoa, texturas pixel 16×16.
- Moodles no HUD (vida, fome, sede, energia, temperatura, peso).

## Mundo
- **Dois mapas 64×64** ligados pelo comboio:
  - **Zona Rural (hub)**: clareira inicial (spawn), quinta, posto de abastecimento, estação de comboios, hideout.
  - **Cidade (raid)**: 8 POIs — mercado (T1), farmácia (T2), bairro residencial (T2), loja de eletrónica (T2), armaria (T3), hospital (T3), fábrica (T3), centro comercial (T4, dungeon com chefe).
- Fog of war, estradas, carros abandonados, POIs com tiers de loot e perigo.
- Noite mais perigosa (zombies mais rápidos/agressivos).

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
- **WASD** anda, **rato** aponta no plano do chão, **clique esquerdo** dispara/golpeia; **R** recarrega.
- Corpo a corpo em arco; armas de fogo com precisão que cai com distância e movimento.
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
- **Droga**: cultivar ervas → processar no lab → vender (preço varia, risco de rusga/polícia; pode ser usada como stim).
- **Cripto**: GPUs de lojas/casas → rigs no hideout → moedas offline → vender (preço flutua).
- **Loot de POIs** e componentes também se vendem; preços dinâmicos simples por categoria.
- Comprar: armas, munições, coletes, blueprints, kits médicos, peças de carro.

## Quests e objetivos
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
- Nome final (Runevale: Zona Morta?).
- Lista fechada de traits e valores.
- Curva de XP das skills (1–20) e números de loot/preços.
- Som/áudio (Web Audio, sons de tiros, zombies, ambiente).
- Mapa detalhado da cidade e da zona rural.
