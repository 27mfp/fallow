"""Zona Morta — gerador de pickups de calçado e acessórios vestíveis (low-poly, flat shading).

Uso (headless, a partir da raiz de zona-morta):
    blender --background --python blender/chars/gen_accessories.py
    blender --background --python blender/chars/gen_accessories.py -- boots beanie cap

Convenções:
  * 1 unidade = 1 metro.
  * Todos os 8 modelos são pickups pousados no chão: origem no centro da base
    (z = 0 no chão, minY = 0.0000 em glTF), frente/detalhe principal virado para
    -Y em Blender (+Z em glTF).
  * Flat shading, materiais Principled BSDF de generate.SPECS, < 850 triângulos por modelo.
  * Exporta para assets/models/<nome>.glb.
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import generate as G  # noqa: E402

OUT = G.OUT
Builder = G.Builder
box = G.box
tbox = G.tbox
cyl = G.cyl
tube = G.tube
loft = G.loft
lathe = G.lathe
seg = G.seg
clear_scene = G.clear_scene
export_obj = G.export_obj


def _ellipse_ring(cx, cy, z, rx, ry, segs=12, pinch_front=1.0, pinch_back=1.0, wave_amp=0.0, wave_freq=4, phase=0.0):
    """Anel elíptico horizontal em z com ligeiro afinamento frente (-Y) / trás (+Y)."""
    pts = []
    for i in range(segs):
        a = 2.0 * math.pi * i / segs + phase
        ca, sa = math.cos(a), math.sin(a)
        sy = sa
        sx = ca
        if sy < 0:
            sx *= 1.0 + (pinch_front - 1.0) * (-sy)
        else:
            sx *= 1.0 + (pinch_back - 1.0) * sy
        dz = wave_amp * math.cos(wave_freq * a) if wave_amp else 0.0
        pts.append((cx + rx * sx, cy + ry * sy, z + dz))
    return pts


def _ribbon_loft(centers, widths, height, mat, b, z0=0.0):
    """Fita vertical fechada (ex.: cinto) ao longo de uma lista de pontos 2D (x, y)."""
    rings = []
    n = len(centers)
    for i in range(n):
        p = Vector((centers[i][0], centers[i][1], 0.0))
        if i == 0:
            t = Vector((centers[1][0] - centers[0][0], centers[1][1] - centers[0][1], 0.0))
        elif i == n - 1:
            t = Vector((centers[-1][0] - centers[-2][0], centers[-1][1] - centers[-2][1], 0.0))
        else:
            t = Vector((centers[i + 1][0] - centers[i - 1][0], centers[i + 1][1] - centers[i - 1][1], 0.0))
        t.normalize()
        nr = Vector((-t.y, t.x, 0.0)).normalized()
        hw = widths[i] * 0.5
        h = height[i] if isinstance(height, (list, tuple)) else height
        rings.append([
            tuple(p - nr * hw + Vector((0, 0, z0))),
            tuple(p + nr * hw + Vector((0, 0, z0))),
            tuple(p + nr * hw + Vector((0, 0, z0 + h))),
            tuple(p - nr * hw + Vector((0, 0, z0 + h))),
        ])
    b.add(loft(rings, cap_start=True, cap_end=True), mat)


# ---------------------------------------------------------------------------
# 1. boots (~0.32 × 0.30 × 0.24 m)
# ---------------------------------------------------------------------------
def _add_single_boot(b, M, side=1):
    """Uma bota tática preta de cano médio; frente em -Y local, sola assente em z = 0."""
    ph = math.pi / 8.0
    # sola grossa dentada (rubber)
    sole_bot = _ellipse_ring(0.0, -0.020, 0.000, 0.060, 0.136, segs=8, pinch_front=0.92, pinch_back=0.84, phase=ph)
    sole_top = _ellipse_ring(0.0, -0.020, 0.030, 0.062, 0.138, segs=8, pinch_front=0.92, pinch_back=0.84, phase=ph)
    b.add(loft([sole_bot, sole_top]), "rubber", parent=M)

    # tacão traseiro mais espesso e saliências/dentes da sola
    b.add(tbox(0.102, 0.076, 0.096, 0.072, 0.022), "charcoal_dark", loc=(0.0, 0.068, 0.011), parent=M)
    for ty in (-0.100, -0.042, 0.014):
        lw = 0.098 if ty < -0.08 else 0.118
        b.add(box(lw, 0.022, 0.012), "charcoal_dark", loc=(0.0, ty, 0.006), parent=M)

    # biqueira reforçada (frente -Y) e gáspea baixa
    vamp_rings = [
        _ellipse_ring(0.0, -0.022, 0.028, 0.058, 0.132, segs=8, pinch_front=0.90, pinch_back=0.86, phase=ph),
        _ellipse_ring(0.0, -0.020, 0.064, 0.055, 0.122, segs=8, pinch_front=0.84, pinch_back=0.84, phase=ph),
        _ellipse_ring(0.0,  0.028, 0.096, 0.050, 0.072, segs=8, pinch_front=0.92, pinch_back=0.92, phase=ph),
    ]
    b.add(loft(vamp_rings), "black", parent=M)

    # reforço rígido na biqueira (rente à gáspea)
    b.add(tbox(0.082, 0.070, 0.068, 0.054, 0.032), "charcoal_dark",
          loc=(0.0, -0.096, 0.044), rot=(14, 0, 0), parent=M)
    # reforço do calcanhar atrás (+Y)
    b.add(tbox(0.088, 0.062, 0.078, 0.050, 0.064), "charcoal_dark",
          loc=(0.0, 0.076, 0.062), rot=(-4, 0, 0), parent=M)

    # cano médio (tornozelo até ~0.22 m)
    shaft_rings = [
        _ellipse_ring(0.0, 0.034, 0.088, 0.050, 0.066, segs=8, phase=ph),
        _ellipse_ring(0.0, 0.038, 0.156, 0.052, 0.064, segs=8, phase=ph),
        _ellipse_ring(0.0, 0.042, 0.218, 0.056, 0.068, segs=8, phase=ph),
    ]
    b.add(loft(shaft_rings), "black", parent=M)

    # colarinho almofadado no topo e interior escuro do cano
    b.add(tube(0.058, 0.044, 0.026, 8), "charcoal", loc=(0.0, 0.042, 0.222), scale=(0.98, 1.14, 1.0), parent=M)
    b.add(cyl(0.045, 0.045, 0.018, 8), "charcoal_dark", loc=(0.0, 0.042, 0.214), scale=(0.98, 1.14, 1.0), parent=M)

    # presilha de puxar atrás (+Y)
    b.add(box(0.024, 0.014, 0.042), "charcoal_dark", loc=(0.0, 0.106, 0.222), rot=(8, 0, 0), parent=M)

    # língua frontal visível sob os atacadores
    b.add(tbox(0.046, 0.018, 0.050, 0.016, 0.128), "charcoal",
          loc=(0.0, -0.022, 0.148), rot=(-8, 0, 0), parent=M)

    # atacadores cruzados e ilhoses metálicos rentes ao cano
    lace_rows = [
        (-0.042, 0.094, 0.034),
        (-0.028, 0.136, 0.035),
        (-0.018, 0.178, 0.036),
    ]
    for ly, lz, lw in lace_rows:
        b.add(box(lw * 1.9, 0.010, 0.009), "charcoal_dark", loc=(0.0, ly - 0.005, lz), parent=M)
        for sx in (-1, 1):
            b.add(box(0.009, 0.008, 0.009), "gunmetal",
                  loc=(sx * lw, ly - 0.002, lz), rot=(0, 0, sx * 22), parent=M)


def build_boots(b):
    """Par de botas militares/táticas pretas de cano médio (~0.32 × 0.30 × 0.24 m)."""
    Ml = Matrix.Translation((-0.082, -0.006, 0.0)) @ Matrix.Rotation(math.radians(10), 4, "Z")
    Mr = Matrix.Translation((0.084,  0.008, 0.0)) @ Matrix.Rotation(math.radians(-11), 4, "Z")
    _add_single_boot(b, Ml, side=-1)
    _add_single_boot(b, Mr, side=1)


# ---------------------------------------------------------------------------
# 2. sneakers (~0.30 × 0.28 × 0.14 m)
# ---------------------------------------------------------------------------
def _add_single_sneaker(b, M):
    """Um ténis gasto de sobrevivente; frente em -Y local, sola assente em z = 0."""
    ph = math.pi / 8.0
    # sola fina escura + entressola branca-suja grossa
    out_bot = _ellipse_ring(0.0, -0.012, 0.000, 0.056, 0.132, segs=8, pinch_front=0.92, pinch_back=0.84, phase=ph)
    out_mid = _ellipse_ring(0.0, -0.012, 0.012, 0.058, 0.134, segs=8, pinch_front=0.92, pinch_back=0.84, phase=ph)
    mid_top = _ellipse_ring(0.0, -0.012, 0.036, 0.059, 0.135, segs=8, pinch_front=0.92, pinch_back=0.84, phase=ph)
    b.add(loft([out_bot, out_mid]), "charcoal_dark", parent=M)
    b.add(loft([out_mid, mid_top]), "dirty_white", parent=M)

    # biqueira de borracha branca-suja
    b.add(tbox(0.074, 0.064, 0.062, 0.044, 0.024), "offwhite",
          loc=(0.0, -0.098, 0.042), rot=(14, 0, 0), parent=M)

    # corpo cinzento/azul escuro do ténis
    upper_rings = [
        _ellipse_ring(0.0, -0.010, 0.034, 0.054, 0.126, segs=8, pinch_front=0.90, pinch_back=0.86, phase=ph),
        _ellipse_ring(0.0,  0.002, 0.072, 0.050, 0.106, segs=8, pinch_front=0.84, pinch_back=0.88, phase=ph),
        _ellipse_ring(0.0,  0.034, 0.102, 0.046, 0.068, segs=8, pinch_front=0.90, pinch_back=0.92, phase=ph),
    ]
    b.add(loft(upper_rings), "blue_dark", parent=M)

    # reforços laterais e tira traseira desgastada
    for sx in (-1, 1):
        b.add(box(0.010, 0.102, 0.024), "gray_cloth",
              loc=(sx * 0.048, 0.012, 0.056), rot=(0, 0, sx * -4), parent=M)
        b.add(box(0.008, 0.066, 0.010), "dirty_white",
              loc=(sx * 0.052, 0.008, 0.054), rot=(16, 0, sx * -4), parent=M)
    b.add(box(0.062, 0.022, 0.042), "gray_cloth", loc=(0.0, 0.090, 0.068), parent=M)

    # abertura do tornozelo escura
    b.add(tube(0.048, 0.035, 0.018, 8), "gray_cloth", loc=(0.0, 0.034, 0.102), scale=(0.94, 1.18, 1.0), parent=M)
    b.add(cyl(0.036, 0.036, 0.014, 8), "charcoal_dark", loc=(0.0, 0.034, 0.098), scale=(0.94, 1.18, 1.0), parent=M)

    # língua saliente e etiqueta
    b.add(tbox(0.048, 0.018, 0.052, 0.016, 0.062), "dirty_white",
          loc=(0.0, -0.020, 0.104), rot=(-22, 0, 0), parent=M)
    b.add(box(0.028, 0.008, 0.012), "rust", loc=(0.0, -0.032, 0.122), rot=(-22, 0, 0), parent=M)

    # atacadores brancos-sujos e ilhoses rentes à gáspea
    for ly, lz, lw in ((-0.056, 0.068, 0.030), (-0.038, 0.082, 0.032), (-0.022, 0.096, 0.032)):
        b.add(box(lw * 1.9, 0.010, 0.007), "offwhite", loc=(0.0, ly - 0.006, lz), parent=M)
        for sx in (-1, 1):
            b.add(box(0.008, 0.007, 0.008), "steel",
                  loc=(sx * lw, ly - 0.003, lz), rot=(0, 0, sx * 20), parent=M)


def build_sneakers(b):
    """Par de ténis/sapatilhas gastas de sobrevivente (~0.30 × 0.28 × 0.14 m)."""
    Ml = Matrix.Translation((-0.078, -0.006, 0.0)) @ Matrix.Rotation(math.radians(12), 4, "Z")
    Mr = Matrix.Translation((0.080,  0.008, 0.0)) @ Matrix.Rotation(math.radians(-12), 4, "Z")
    _add_single_sneaker(b, Ml)
    _add_single_sneaker(b, Mr)


# ---------------------------------------------------------------------------
# 3. belt (~0.24 × 0.22 × 0.06 m)
# ---------------------------------------------------------------------------
def build_belt(b):
    """Cinto tático/de couro enrolado em espiral em z = 0 com fivela em latão/aço na frente (-Y)."""
    # espiral de ~1.55 voltas; extremidade exterior termina na frente (-Y) com a fivela
    pts = []
    n = 28
    for i in range(n):
        t = i / (n - 1)
        ang = -math.pi * 0.50 + t * (math.pi * 3.10)
        r = 0.118 - 0.048 * t
        pts.append((r * math.cos(ang), r * math.sin(ang) * 0.88))
    _ribbon_loft(pts, [0.014] * n, 0.048, "brown", b, z0=0.000)

    # tira fina de acabamento escura no topo do couro
    pts_top = [(x, y) for (x, y) in pts]
    _ribbon_loft(pts_top, [0.0155] * n, 0.005, "charcoal_dark", b, z0=0.047)

    # ponta da correia estendida ligeiramente à frente da fivela (-Y)
    b.add(box(0.042, 0.015, 0.046), "brown_light", loc=(0.046, -0.106, 0.025), rot=(0, 0, -10))
    # furos do cinto na ponta
    for fx in (0.038, 0.054):
        b.add(cyl(0.004, 0.004, 0.017, 6), "charcoal_dark", loc=(fx, -0.108, 0.025), rot=(90, 0, -10))

    # passador de couro logo atrás da fivela
    b.add(box(0.020, 0.024, 0.054), "charcoal_dark", loc=(0.020, -0.105, 0.027), rot=(0, 0, -4))

    # fivela metálica bem visível na frente (-Y)
    Mb = Matrix.Translation((-0.018, -0.112, 0.029)) @ Matrix.Rotation(math.radians(4), 4, "Z")
    # aro superior, inferior e laterais da fivela em latão
    b.add(box(0.070, 0.015, 0.011), "brass", loc=(0.0, -0.006,  0.024), parent=Mb)
    b.add(box(0.070, 0.015, 0.011), "brass", loc=(0.0, -0.006, -0.024), parent=Mb)
    b.add(box(0.011, 0.015, 0.059), "brass", loc=(-0.030, -0.006, 0.0), parent=Mb)
    b.add(box(0.011, 0.015, 0.059), "brass", loc=( 0.030, -0.006, 0.0), parent=Mb)
    # pino central e barra da fivela em aço claro
    b.add(box(0.009, 0.017, 0.048), "steel_light", loc=(0.0, -0.004, 0.0), parent=Mb)
    b.add(box(0.036, 0.011, 0.009), "steel_light", loc=(0.014, -0.013, 0.0), parent=Mb)


# ---------------------------------------------------------------------------
# 4. beanie (~0.22 × 0.22 × 0.14 m)
# ---------------------------------------------------------------------------
def build_beanie(b):
    """Gorro de malha gasto pousado em z = 0 com aba dobrada espessa e cúpula canelada/facetada."""
    segs = 14
    # aba dobrada espessa (assente em z = 0)
    cuff_rings = []
    for z, r_base, rib in ((0.000, 0.098, 0.002), (0.018, 0.105, 0.004), (0.046, 0.104, 0.004), (0.054, 0.098, 0.002)):
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            r = r_base + (rib if i % 2 == 0 else -rib * 0.6)
            pts.append((r * math.cos(a), r * math.sin(a) * 1.04, z))
        cuff_rings.append(pts)
    b.add(loft(cuff_rings), "gray_cloth")

    # cúpula canelada facetada com ligeira inclinação traseira (+Y)
    dome_rings = []
    for z, r_base, cy, rib in (
        (0.050, 0.092, 0.000, 0.003),
        (0.078, 0.088, 0.006, 0.004),
        (0.108, 0.072, 0.012, 0.0035),
        (0.128, 0.044, 0.016, 0.002),
        (0.138, 0.012, 0.018, 0.000),
    ):
        pts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            r = r_base + (rib if i % 2 == 0 else -rib * 0.7)
            pts.append((r * math.cos(a), cy + r * math.sin(a) * 1.05, z))
        dome_rings.append(pts)
    b.add(loft(dome_rings), "charcoal")

    # vinco subtil entre aba e cúpula + etiqueta tecida na frente (-Y)
    b.add(tube(0.099, 0.092, 0.008, segs), "charcoal_dark", loc=(0.0, 0.0, 0.052), scale=(1.0, 1.04, 1.0))
    b.add(box(0.036, 0.012, 0.022), "brown_light", loc=(0.0, -0.109, 0.026), rot=(-6, 0, 0))
    b.add(box(0.024, 0.014, 0.008), "dirty_white", loc=(0.0, -0.111, 0.026), rot=(-6, 0, 0))


# ---------------------------------------------------------------------------
# 5. cap (~0.21 × 0.29 × 0.13 m)
# ---------------------------------------------------------------------------
def build_cap(b):
    """Boné tático/baseball com cúpula facetada, botão superior, velcro frontal e pala curva em -Y."""
    segs = 12
    # cúpula 6-painéis (assente em z = 0)
    crown_rings = [
        _ellipse_ring(0.0, 0.036, 0.000, 0.098, 0.108, segs=segs, pinch_front=0.96, pinch_back=0.98),
        _ellipse_ring(0.0, 0.038, 0.044, 0.096, 0.105, segs=segs, pinch_front=0.94, pinch_back=0.98),
        _ellipse_ring(0.0, 0.042, 0.086, 0.082, 0.088, segs=segs, pinch_front=0.90, pinch_back=0.96),
        _ellipse_ring(0.0, 0.046, 0.116, 0.050, 0.052, segs=segs),
        _ellipse_ring(0.0, 0.048, 0.124, 0.014, 0.014, segs=segs),
    ]
    b.add(loft(crown_rings), "olive")

    # faixa inferior escura (sweatband)
    b.add(tube(0.101, 0.094, 0.016, segs), "olive_dark", loc=(0.0, 0.036, 0.008), scale=(0.98, 1.08, 1.0))

    # botão superior
    b.add(cyl(0.012, 0.010, 0.010, 8), "charcoal_dark", loc=(0.0, 0.048, 0.126))

    # velcro frontal discreto (-Y) rente à curvatura da cúpula
    b.add(box(0.060, 0.008, 0.036), "charcoal", loc=(0.0, -0.062, 0.056), rot=(18, 0, 0))
    b.add(box(0.054, 0.006, 0.030), "dark", loc=(0.0, -0.066, 0.057), rot=(18, 0, 0))

    # pala curva a apontar para -Y (+Z glTF)
    visor_rows = [
        # (y, half_width, z_center, arch_drop, thick)
        (-0.048, 0.084, 0.022, 0.016, 0.008),
        (-0.086, 0.080, 0.018, 0.016, 0.008),
        (-0.118, 0.066, 0.013, 0.013, 0.007),
        (-0.136, 0.038, 0.009, 0.007, 0.006),
    ]
    xs = [-1.0, -0.5, 0.0, 0.5, 1.0]
    v_rings = []
    for y, hw, zc, drop, th in visor_rows:
        top = [(t * hw, y, zc - drop * (t * t) + th) for t in xs]
        bot = [(t * hw, y, zc - drop * (t * t)) for t in reversed(xs)]
        v_rings.append(top + bot)
    b.add(loft(v_rings), "olive_dark")

    # tira traseira de ajuste e fivela metálica (+Y)
    b.add(box(0.064, 0.016, 0.016), "charcoal_dark", loc=(0.0, 0.144, 0.014))
    b.add(box(0.020, 0.018, 0.018), "gunmetal", loc=(0.0, 0.148, 0.014))


# ---------------------------------------------------------------------------
# 6. boonie_hat (~0.34 × 0.34 × 0.14 m)
# ---------------------------------------------------------------------------
def build_boonie_hat(b):
    """Chapéu de mato/boonie militar verde-oliva com aba larga ondulada, presilhas e cordão."""
    segs = 16
    # aba larga ondulada/inclinada com espessura real
    brim_inner_b = _ellipse_ring(0.0, 0.0, 0.018, 0.088, 0.096, segs=segs, wave_amp=0.005, wave_freq=2)
    brim_mid_b = _ellipse_ring(0.0, 0.0, 0.010, 0.132, 0.138, segs=segs, wave_amp=0.009, wave_freq=3)
    brim_out_b = _ellipse_ring(0.0, 0.0, 0.004, 0.168, 0.172, segs=segs, wave_amp=0.008, wave_freq=3)
    # desloca para assentar com segurança em z = 0
    min_b = min(p[2] for p in brim_out_b)
    brim_inner_b = [(x, y, z - min_b + 0.000) for (x, y, z) in brim_inner_b]
    brim_mid_b = [(x, y, z - min_b + 0.000) for (x, y, z) in brim_mid_b]
    brim_out_b = [(x, y, z - min_b + 0.000) for (x, y, z) in brim_out_b]
    brim_out_t = [(x, y, z + 0.009) for (x, y, z) in brim_out_b]
    brim_mid_t = [(x, y, z + 0.010) for (x, y, z) in brim_mid_b]
    brim_inner_t = [(x, y, z + 0.011) for (x, y, z) in brim_inner_b]
    b.add(loft([brim_inner_b, brim_mid_b, brim_out_b, brim_out_t, brim_mid_t, brim_inner_t],
               cap_start=False, cap_end=False), "olive")

    # copa cilíndrica ligeiramente afunilada com topo plano rebaixado
    crown_rings = [
        _ellipse_ring(0.0, 0.0, 0.016, 0.092, 0.100, segs=segs),
        _ellipse_ring(0.0, 0.0, 0.072, 0.089, 0.097, segs=segs),
        _ellipse_ring(0.0, 0.0, 0.122, 0.084, 0.092, segs=segs),
        _ellipse_ring(0.0, 0.0, 0.130, 0.068, 0.076, segs=segs),
        _ellipse_ring(0.0, 0.0, 0.124, 0.036, 0.042, segs=segs),
    ]
    b.add(loft(crown_rings), "olive")

    # fita de presilhas (branch loops) à volta da copa
    b.add(tube(0.096, 0.088, 0.022, segs), "olive_dark", loc=(0.0, 0.0, 0.048), scale=(1.0, 1.08, 1.0))
    for i in range(0, segs, 2):
        a = 2.0 * math.pi * (i + 0.5) / segs
        lx, ly = 0.096 * math.cos(a), 0.104 * math.sin(a)
        b.add(box(0.010, 0.008, 0.024), "khaki", loc=(lx, ly, 0.048), rot=(0, 0, math.degrees(a)))

    # ilhoses de ventilação laterais
    for sx in (-1, 1):
        for ly in (-0.022, 0.022):
            b.add(cyl(0.006, 0.006, 0.008, 6), "gunmetal",
                  loc=(sx * 0.090, ly, 0.092), rot=(0, 90, 0))

    # cordão de queixo pousado em z = 0 à frente (-Y), contornando a aba sem clipping
    cord_pts = [
        (-0.092, -0.008, 0.032),
        (-0.124, -0.044, 0.024),
        (-0.146, -0.104, 0.014),
        (-0.108, -0.168, 0.006),
        (-0.032, -0.194, 0.006),
        ( 0.034, -0.190, 0.006),
        ( 0.106, -0.164, 0.006),
        ( 0.144, -0.098, 0.014),
        ( 0.124, -0.040, 0.024),
        ( 0.092, -0.008, 0.032),
    ]
    for i in range(len(cord_pts) - 1):
        seg(b, cord_pts[i], cord_pts[i + 1], 0.007, 0.007, "charcoal_dark")
    # trava do cordão (toggle) à frente
    b.add(box(0.022, 0.014, 0.014), "black", loc=(0.0, -0.194, 0.009))


# ---------------------------------------------------------------------------
# 7. sunglasses (~0.16 × 0.15 × 0.05 m)
# ---------------------------------------------------------------------------
def build_sunglasses(b):
    """Óculos de sol táticos abertos e pousados sobre as hastes em z = 0 (frente em -Y)."""
    # frente ligeiramente inclinada para trás
    Mf = Matrix.Translation((0.0, -0.068, 0.024)) @ Matrix.Rotation(math.radians(-8), 4, "X")

    # barra superior (brow bar) e ponte nasal
    b.add(box(0.148, 0.010, 0.008), "black", loc=(0.0, 0.0, 0.020), parent=Mf)
    b.add(box(0.024, 0.009, 0.007), "charcoal_dark", loc=(0.0, -0.002, 0.009), parent=Mf)
    # plaquetas nasais
    for sx in (-1, 1):
        b.add(box(0.007, 0.010, 0.012), "rubber", loc=(sx * 0.012, 0.006, -0.002), parent=Mf)

    # 2 aros e 2 lentes escuras/refletoras inclinadas
    for sx in (-1, 1):
        lx = sx * 0.042
        # aro retangular chanfrado
        b.add(box(0.056, 0.010, 0.007), "charcoal_dark", loc=(lx, 0.0,  0.018), parent=Mf)
        b.add(box(0.050, 0.010, 0.007), "charcoal_dark", loc=(lx, 0.0, -0.021), parent=Mf)
        b.add(box(0.008, 0.010, 0.042), "charcoal_dark", loc=(lx - 0.025, 0.0, -0.001), parent=Mf)
        b.add(box(0.008, 0.010, 0.042), "charcoal_dark", loc=(lx + 0.025, 0.0, -0.001), parent=Mf)
        # lente refletora tática
        b.add(tbox(0.046, 0.006, 0.050, 0.006, 0.036), "optic_lens",
              loc=(lx, -0.003, -0.001), rot=(0, sx * -3, 0), parent=Mf)
        # dobradiça lateral metálica
        b.add(box(0.012, 0.014, 0.012), "gunmetal", loc=(sx * 0.072, 0.005, 0.015), parent=Mf)

    # 2 hastes abertas estendidas para trás (+Y) e apoiadas em z = 0
    for sx in (-1, 1):
        pts = [
            (sx * 0.072, -0.062, 0.038),
            (sx * 0.075, -0.010, 0.032),
            (sx * 0.074,  0.042, 0.020),
            (sx * 0.068,  0.072, 0.006),
            (sx * 0.062,  0.082, 0.004),
        ]
        for i in range(len(pts) - 1):
            w = 0.007 if i < 3 else 0.008
            d = 0.010 if i < 2 else 0.008
            seg(b, pts[i], pts[i + 1], w, d, "black" if i < 3 else "rubber")


# ---------------------------------------------------------------------------
# 8. balaclava (~0.24 × 0.26 × 0.07 m)
# ---------------------------------------------------------------------------
def build_balaclava(b):
    """Passamontanha / máscara tática preta/carvão dobrada em z = 0 com abertura dos olhos e boca."""
    # camada inferior dobrada do pescoço/ombros (+Y)
    lower_rings = [
        _ellipse_ring(0.0, 0.032, 0.000, 0.112, 0.096, segs=12, pinch_front=0.92, pinch_back=0.88),
        _ellipse_ring(0.0, 0.032, 0.028, 0.116, 0.098, segs=12, pinch_front=0.92, pinch_back=0.88),
        _ellipse_ring(0.0, 0.034, 0.042, 0.104, 0.086, segs=12, pinch_front=0.90, pinch_back=0.86),
    ]
    b.add(loft(lower_rings), "charcoal_dark")

    # dobra principal da cabeça/rosto (frente -Y)
    head_rings = [
        _ellipse_ring(0.0, -0.022, 0.004, 0.100, 0.102, segs=12, pinch_front=0.88, pinch_back=0.96),
        _ellipse_ring(0.0, -0.022, 0.038, 0.104, 0.104, segs=12, pinch_front=0.88, pinch_back=0.96),
        _ellipse_ring(0.0, -0.018, 0.064, 0.088, 0.090, segs=12, pinch_front=0.84, pinch_back=0.94),
    ]
    b.add(loft(head_rings), "charcoal")

    # abertura escura dos olhos no topo frontal (-Y)
    b.add(tbox(0.114, 0.038, 0.104, 0.032, 0.012), "black", loc=(0.0, -0.040, 0.064))
    # borda fina acolchoada à volta dos olhos
    b.add(box(0.120, 0.010, 0.010), "dark", loc=(0.0, -0.058, 0.066))
    b.add(box(0.114, 0.010, 0.010), "dark", loc=(0.0, -0.022, 0.066))

    # zona da boca / respirador em relevo bem visível na face frontal (-Y)
    b.add(tbox(0.072, 0.042, 0.060, 0.032, 0.014), "dark", loc=(0.0, -0.090, 0.054), rot=(28, 0, 0))
    for rx in (-0.018, 0.0, 0.018):
        b.add(box(0.007, 0.030, 0.009), "gunmetal", loc=(rx, -0.095, 0.058), rot=(28, 0, 0))

    # costuras da dobra no topo e barra da gola atrás (+Y)
    for sx in (-1, 1):
        b.add(box(0.008, 0.118, 0.006), "charcoal_dark", loc=(sx * 0.056, -0.002, 0.064), rot=(0, 0, sx * -10))
    b.add(box(0.176, 0.024, 0.016), "black", loc=(0.0, 0.114, 0.014))


ASSETS = [
    ("boots", build_boots),
    ("sneakers", build_sneakers),
    ("belt", build_belt),
    ("beanie", build_beanie),
    ("cap", build_cap),
    ("boonie_hat", build_boonie_hat),
    ("sunglasses", build_sunglasses),
    ("balaclava", build_balaclava),
]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    wanted = set(argv)
    os.makedirs(OUT, exist_ok=True)
    clear_scene()
    results = []
    for name, fn in ASSETS:
        if wanted and name not in wanted:
            continue
        b = Builder(name)
        fn(b)
        obj = b.finish()
        minz = min(v.co.z for v in obj.data.vertices)
        if abs(minz) > 1e-4:
            for v in obj.data.vertices:
                v.co.z -= minz
            obj.data.update()
        obj.location = (0, 0, 0)
        path = os.path.join(OUT, name + ".glb")
        tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
        dims = obj.dimensions
        export_obj(obj, path)
        results.append((name, tris, dims.x, dims.y, dims.z, os.path.getsize(path)))
        bpy.data.objects.remove(obj, do_unlink=True)
        print(f"[accessories] {name:14s} tris={tris:4d} dims=({dims.x:.3f},{dims.y:.3f},{dims.z:.3f}) size={os.path.getsize(path)}")
    print(f"[accessories] exportados {len(results)} assets para {OUT}")


if __name__ == "__main__":
    main()
