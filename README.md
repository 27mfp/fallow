# Zona Morta

Survival moderno estilo DayZ + extração estilo Tarkov/Zero Sievert, hideout idle e
economia negra. Mantido em `~/Code/game/zona-morta/`; o design completo (decisões do
brainstorm, roadmap por fases) está em [DESIGN.md](DESIGN.md).

Motor: Three.js + Vite + TypeScript, câmara isométrica fixa estilo Project Zomboid.

## Estado (Fase 1)

- [x] Design registado
- [x] Câmara isométrica fixa (ortográfica, yaw/pitch fixos, zoom limitado)
- [x] Cutaway por cobertura, interior translúcido e oclusão por linha de visão atrás de edifícios
- [x] Modelos visuais no Blender (edifícios, POIs, personagens, veículos, armas, itens, props e Cargo)
- [ ] Mundo: Zona Rural (hub) + Cidade (raid)

## Desenvolvimento

```sh
npm install
npm run dev
npm run build
```

## Galeria de modelos

`gallery/` mostra todos os modelos (miniaturas, filtros, pesquisa e
visualizador com rotação, animações, cutaway e controlos das estações incrementais),
além do separador **Laboratório de Animação** para testar cada personagem com qualquer
arma ou item na mão, clip a clip e fotograma a fotograma.
Precisa de um servidor HTTP na raiz de
`zona-morta/`:

```sh
python3 -m http.server 8765 --bind 127.0.0.1
# http://127.0.0.1:8765/gallery/
```

## Verificação frame a frame

```sh
node scripts/capture.mjs layout   # valida sobreposições e tira mapa top-down
node scripts/capture.mjs walk     # frames do ciclo de marcha
node scripts/capture.mjs chase    # perseguição/ataque de zombies
node scripts/capture.mjs motion   # quadros de marcha, corrida, agachado e salto
node scripts/anim-videos.mjs gallery/renders/lote26_animacoes # vídeos (requer ffmpeg) + folhas e capturas
node scripts/verify.mjs           # regressão de WASD, movimento, rato, armas e cutaway
```

## Coordenação (T3 Code)

A sessão de coordenação vive no T3 Code (projeto `game`, thread
`mcp:fd9578b8-5167-47a4-b3d4-22931c3cbe3e`): o **Gemini 4 Neon** coordena e
decide a próxima tarefa; o **Nexus Auto** implementa via
`opencode run --model nexus-fireworks/auto --auto "..."` e devolve imagens
(`gallery/renders/`) + resumo.

Os modelos Blender ficam em `assets/models/` (`.glb`), gerados por scripts headless
(`blender --background --python`); os scripts vivem em `blender/`.
