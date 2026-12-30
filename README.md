# Zona Morta

Survival moderno estilo DayZ + extração estilo Tarkov/Zero Sievert, hideout idle e
economia negra. Mantido em `~/Code/game/zona-morta/`; o design completo (decisões do
brainstorm, roadmap por fases) está em [DESIGN.md](DESIGN.md).

Motor: Three.js + Vite + TypeScript, câmara isométrica fixa estilo Project Zomboid.

## Estado (Fase 1)

- [x] Design registado
- [x] Câmara isométrica fixa (ortográfica, yaw/pitch fixos, zoom limitado)
- [ ] Cutaway de telhados ao entrar em edifícios
- [x] Modelos visuais no Blender (67 assets: edifícios, POIs, personagens, veículos, armas, itens, props)
- [ ] Mundo: Zona Rural (hub) + Cidade (raid)

## Desenvolvimento

```sh
npm install
npm run dev
npm run build
```

Os modelos Blender ficam em `assets/models/` (`.glb`), gerados por scripts headless
(`blender --background --python`); os scripts vivem em `blender/`.
