"""Zona Morta — gerador de vestuário/contentores SCUM e peças de crafting (low-poly, flat shading).

Uso (headless, a partir da raiz de zona-morta):
    blender --background --python blender/chars/gen_gear.py
    blender --background --python blender/chars/gen_gear.py -- tshirt large_backpack wooden_bat

Convenções:
  * 1 unidade = 1 metro.
  * Itens (9 modelos): origem no centro da base (z = 0 no chão, minY = 0.0000 em glTF),
    frente/detalhe principal virado para -Y em Blender (+Z em glTF).
  * Armas (wooden_bat): origem no punho via _weapon_finish, cabo/corpo virado para -Y (+Z em glTF).
  * Flat shading, materiais Principled BSDF de generate.SPECS, < 950 triângulos por modelo.
  * Exporta para assets/models/<nome>.glb.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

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
_weapon_finish = G._weapon_finish
clear_scene = G.clear_scene
export_obj = G.export_obj

WEAPON_ASSETS = {"wooden_bat"}


def _folded_slab(b, mat, z_base, w, d, h, bulge_front=0.012, bulge_back=0.006, waist=0.96, yaw=0.0, loc_xy=(0.0, 0.0)):
    """Bloco dobrado de tecido com lombada arredondada à frente (-Y) e costas suaves (+Y)."""
    M = Matrix.Translation((loc_xy[0], loc_xy[1], z_base)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    stations = [
        (-w * 0.50, d * 0.90, h * 0.78),
        (-w * 0.28, d * 1.00, h * 1.02),
        (0.00,      d * waist, h * 0.97),
        (w * 0.28,  d * 1.00, h * 1.02),
        (w * 0.50,  d * 0.90, h * 0.78),
    ]
    rings = []
    for x, ld, lh in stations:
        hd = ld * 0.5
        rings.append([
            (x, -hd + bulge_front * 0.35, 0.0),
            (x,  hd - bulge_back * 0.35,  0.0),
            (x,  hd + bulge_back,         lh * 0.48),
            (x,  hd - bulge_back * 0.4,   lh),
            (x, -hd + bulge_front * 0.4,  lh),
            (x, -hd - bulge_front,        lh * 0.50),
        ])
    b.add(loft(rings), mat, parent=M)


def _strap_arch(b, mat, stations, cap_start=True, cap_end=True):
    """Cria uma tira contínua de loft a partir de estações (cx, cy, cz, hw, ht)."""
    rings = []
    for cx, cy, cz, hw, ht in stations:
        rings.append([
            (cx - hw, cy - ht, cz - ht * 0.7),
            (cx + hw, cy - ht, cz - ht * 0.7),
            (cx + hw, cy + ht, cz + ht * 0.7),
            (cx - hw, cy + ht, cz + ht * 0.7),
        ])
    b.add(loft(rings, cap_start=cap_start, cap_end=cap_end), mat)


# ---------------------------------------------------------------------------
# A. 8 Modelos de Vestuário e Contentores (sistema de slots estilo SCUM)
# ---------------------------------------------------------------------------
def build_tshirt(b):
    """T-shirt gasta dobrada (~0.36 × 0.30 × 0.07 m), gola redonda e mangas dobradas."""
    # camada inferior dobrada (assente em z = 0)
    _folded_slab(b, "gray_cloth", 0.000, 0.285, 0.275, 0.032, bulge_front=0.010, bulge_back=0.005, yaw=-1.5)
    # camada principal superior
    _folded_slab(b, "olive", 0.028, 0.278, 0.268, 0.034, bulge_front=0.011, bulge_back=0.005, yaw=0.5)

    # mangas dobradas para dentro e visíveis nas laterais (apoiam até z = 0)
    for s in (-1, 1):
        b.add(tbox(0.052, 0.165, 0.044, 0.150, 0.048), "olive_dark",
              loc=(s * 0.152, 0.018, 0.024), rot=(0, 0, s * -6))
        # punho dobrado da manga
        b.add(box(0.048, 0.020, 0.044), "gray_cloth",
              loc=(s * 0.148, -0.064, 0.022), rot=(0, 0, s * -6))

    # costura frontal da dobra e ligeiro relevo dos ombros
    b.add(box(0.245, 0.008, 0.008), "olive_dark", loc=(0, -0.142, 0.030))
    b.add(box(0.235, 0.008, 0.007), "charcoal", loc=(0, -0.136, 0.008))

    # gola redonda visível no topo frontal (-Y)
    b.add(tube(0.062, 0.044, 0.012, 12), "olive_dark", loc=(0, -0.062, 0.064), scale=(1.12, 0.86, 1.0))
    b.add(cyl(0.045, 0.045, 0.008, 12), "charcoal_dark", loc=(0, -0.062, 0.062), scale=(1.12, 0.86, 1.0))

    # vinco/dobra lateral discreto no topo e etiqueta interior pequena
    b.add(box(0.022, 0.012, 0.004), "dirty_white", loc=(0, -0.034, 0.066))
    for s in (-1, 1):
        b.add(box(0.046, 0.115, 0.006), "olive_dark", loc=(s * 0.105, 0.030, 0.063), rot=(0, 0, s * 4))


def build_tactical_jacket(b):
    """Casaco tático dobrado (~0.42 × 0.34 × 0.12 m), gola dobrada, fecho e 2 bolsos de peito."""
    # camada inferior dobrada
    _folded_slab(b, "olive_dark", 0.000, 0.345, 0.305, 0.046, bulge_front=0.012, bulge_back=0.008, yaw=0.0)
    # camada superior principal do tronco
    _folded_slab(b, "olive", 0.040, 0.335, 0.295, 0.052, bulge_front=0.012, bulge_back=0.008, yaw=0.0)

    # mangas grossas dobradas nas laterais (atingem ~0.42 m de largura total)
    for s in (-1, 1):
        b.add(tbox(0.064, 0.245, 0.054, 0.228, 0.072), "olive_dark",
              loc=(s * 0.178, 0.010, 0.036), rot=(0, 0, s * -4))
        # punho com tira velcro/ajuste
        b.add(box(0.062, 0.028, 0.066), "brown", loc=(s * 0.174, -0.106, 0.034), rot=(0, 0, s * -4))
        b.add(box(0.024, 0.030, 0.014), "gunmetal", loc=(s * 0.194, -0.106, 0.052), rot=(0, 0, s * -4))

    # reforços acolchoados nos ombros (envoltos no topo lateral)
    for s in (-1, 1):
        b.add(box(0.095, 0.105, 0.016), "brown", loc=(s * 0.112, 0.088, 0.094))
        b.add(box(0.090, 0.022, 0.014), "brown_light", loc=(s * 0.112, 0.132, 0.088))

    # gola dobrada erguida no topo traseiro (+Y) com forro interior escuro
    b.add(tbox(0.185, 0.048, 0.170, 0.038, 0.032), "olive_dark", loc=(0, 0.105, 0.104))
    b.add(box(0.140, 0.026, 0.018), "charcoal_dark", loc=(0, 0.090, 0.102))
    # abas da gola dobradas em V na frente da gola
    for s in (-1, 1):
        b.add(box(0.068, 0.078, 0.014), "olive_dark",
              loc=(s * 0.058, 0.048, 0.096), rot=(8, s * -8, s * 22))

    # carcela frontal e fecho metálico central
    b.add(box(0.034, 0.220, 0.010), "olive_dark", loc=(0, -0.042, 0.093))
    b.add(box(0.012, 0.222, 0.012), "gunmetal", loc=(0, -0.042, 0.095))
    b.add(box(0.018, 0.020, 0.008), "steel_light", loc=(0, 0.038, 0.101))

    # 2 bolsos de peito com abas inclinadas e botões metálicos
    for s in (-1, 1):
        b.add(box(0.094, 0.106, 0.014), "olive_dark", loc=(s * 0.086, -0.046, 0.096))
        b.add(box(0.098, 0.034, 0.018), "brown", loc=(s * 0.086, -0.006, 0.101))
        b.add(cyl(0.007, 0.007, 0.008, 6), "brass", loc=(s * 0.086, -0.010, 0.111))

    # bainha inferior frontal e reforço lateral
    b.add(box(0.322, 0.016, 0.018), "charcoal", loc=(0, -0.152, 0.044))


def build_jeans(b):
    """Calças de ganga dobradas (~0.36 × 0.34 × 0.09 m), presilhas, bolsos e rebites em latão."""
    # perna inferior dobrada (assente em z = 0)
    _folded_slab(b, "blue_dark", 0.000, 0.340, 0.318, 0.042, bulge_front=0.012, bulge_back=0.008, yaw=-1.0)
    # camada superior (cintura + zona das coxas)
    _folded_slab(b, "blue_dark", 0.038, 0.332, 0.300, 0.040, bulge_front=0.010, bulge_back=0.006, yaw=0.5)

    # cós reforçado no topo frontal (-Y)
    b.add(box(0.324, 0.048, 0.016), "blue_dark", loc=(0, -0.118, 0.080))
    b.add(box(0.328, 0.008, 0.012), "charcoal", loc=(0, -0.140, 0.078))

    # costura central e braguilha
    b.add(box(0.022, 0.118, 0.009), "charcoal", loc=(0, -0.044, 0.081))
    b.add(box(0.010, 0.110, 0.006), "brass", loc=(0, -0.044, 0.084))
    # botão principal de latão no cós
    b.add(cyl(0.010, 0.010, 0.008, 8), "brass", loc=(0, -0.118, 0.089))

    # 5 presilhas do cinto
    for lx in (-0.132, -0.068, 0.000, 0.068, 0.132):
        b.add(box(0.016, 0.046, 0.010), "charcoal_dark", loc=(lx, -0.118, 0.086))

    # 2 bolsos frontais em diagonal + bolso pequeno de moedas à direita (+X)
    for s in (-1, 1):
        b.add(box(0.088, 0.012, 0.008), "charcoal",
              loc=(s * 0.102, -0.056, 0.080), rot=(0, 0, s * 28))
        # rebites em latão nas extremidades dos bolsos
        b.add(cyl(0.005, 0.005, 0.006, 6), "brass", loc=(s * 0.068, -0.076, 0.082))
        b.add(cyl(0.005, 0.005, 0.006, 6), "brass", loc=(s * 0.136, -0.036, 0.082))
    # bolso pequeno (coin pocket)
    b.add(box(0.044, 0.042, 0.007), "blue_dark", loc=(0.108, -0.078, 0.081))
    b.add(cyl(0.0045, 0.0045, 0.006, 6), "brass", loc=(0.090, -0.064, 0.083))

    # dobra visível das bainhas atrás (+Y) + etiqueta de couro no cós
    b.add(box(0.320, 0.022, 0.014), "charcoal", loc=(0, 0.146, 0.020))
    b.add(box(0.052, 0.034, 0.007), "brown_light", loc=(-0.118, -0.118, 0.086))


def build_police_pants(b):
    """Calças táticas/cargo de polícia dobradas (~0.38 × 0.36 × 0.10 m) com cinto e joelheiras."""
    # camada inferior dobrada (assente em z = 0)
    _folded_slab(b, "charcoal", 0.000, 0.342, 0.332, 0.046, bulge_front=0.012, bulge_back=0.008, yaw=0.0)
    # camada superior
    _folded_slab(b, "charcoal", 0.040, 0.334, 0.312, 0.046, bulge_front=0.010, bulge_back=0.008, yaw=0.0)

    # cinto tático preto no cós (-Y) com fivela metálica
    b.add(box(0.344, 0.042, 0.022), "black", loc=(0, -0.120, 0.084))
    for s in (-1, 1):
        b.add(box(0.018, 0.050, 0.076), "black", loc=(s * 0.168, -0.120, 0.056))
    # fivela tática metálica central
    b.add(box(0.056, 0.046, 0.028), "gunmetal", loc=(0, -0.122, 0.086))
    b.add(box(0.034, 0.028, 0.032), "steel", loc=(0, -0.122, 0.088))
    # presilhas do cinto
    for lx in (-0.118, -0.056, 0.056, 0.118):
        b.add(box(0.018, 0.048, 0.026), "charcoal_dark", loc=(lx, -0.120, 0.085))

    # grandes bolsos cargo laterais salientes com abas e botões
    for s in (-1, 1):
        b.add(tbox(0.042, 0.148, 0.036, 0.138, 0.068), "charcoal_dark",
              loc=(s * 0.172, 0.018, 0.044))
        b.add(box(0.044, 0.146, 0.020), "dark", loc=(s * 0.174, 0.018, 0.076))
        for by in (-0.036, 0.072):
            b.add(cyl(0.006, 0.006, 0.008, 6), "gunmetal", loc=(s * 0.194, by, 0.076))

    # braguilha central + costuras laterais
    b.add(box(0.024, 0.112, 0.010), "charcoal_dark", loc=(0, -0.044, 0.088))
    # joelheiras reforçadas discretas na face superior traseira (+Y)
    for s in (-1, 1):
        b.add(tbox(0.110, 0.105, 0.098, 0.092, 0.012), "dark", loc=(s * 0.082, 0.074, 0.089))
        for ry in (0.046, 0.074, 0.102):
            b.add(box(0.094, 0.010, 0.014), "black", loc=(s * 0.082, ry, 0.091))

    # bainhas reforçadas atrás
    b.add(box(0.326, 0.026, 0.016), "black", loc=(0, 0.156, 0.022))


def build_tactical_pouch(b):
    """Bolsa/pouch tática de cinto em pé no chão (~0.22 × 0.14 × 0.18 m)."""
    # base reforçada (assente em z = 0)
    b.add(tbox(0.205, 0.108, 0.210, 0.110, 0.022), "charcoal_dark", loc=(0, 0, 0.011))
    # corpo principal vertical
    b.add(tbox(0.208, 0.108, 0.194, 0.100, 0.136), "khaki", loc=(0, 0, 0.090))
    # cúpula/topo arredondado com fecho central
    b.add(tbox(0.194, 0.100, 0.168, 0.082, 0.022), "moss_dark", loc=(0, 0, 0.168))
    b.add(box(0.172, 0.022, 0.012), "charcoal_dark", loc=(0, 0, 0.178))
    b.add(box(0.020, 0.028, 0.012), "steel", loc=(0.038, -0.008, 0.180))

    # bolso frontal (-Y) com aba, correia e fivela de latão
    b.add(tbox(0.152, 0.044, 0.144, 0.040, 0.102), "moss_dark", loc=(0, -0.064, 0.064))
    b.add(box(0.156, 0.048, 0.028), "olive_dark", loc=(0, -0.064, 0.110))
    b.add(box(0.028, 0.014, 0.068), "brown", loc=(0, -0.088, 0.092))
    b.add(box(0.034, 0.018, 0.028), "brass", loc=(0, -0.092, 0.068))

    # pequenas presilhas elásticas laterais
    for s in (-1, 1):
        b.add(box(0.014, 0.068, 0.018), "charcoal", loc=(s * 0.104, 0.0, 0.078))
        b.add(box(0.014, 0.068, 0.018), "charcoal", loc=(s * 0.104, 0.0, 0.122))
        b.add(box(0.016, 0.020, 0.016), "gunmetal", loc=(s * 0.098, 0.0, 0.156))

    # painel e 2 tiras MOLLE verticais atrás (+Y) com botões metálicos
    b.add(box(0.168, 0.012, 0.116), "olive_dark", loc=(0, 0.056, 0.092))
    for sx in (-0.052, 0.052):
        b.add(box(0.026, 0.018, 0.118), "brown", loc=(sx, 0.064, 0.090))
        b.add(cyl(0.006, 0.006, 0.010, 6), "gunmetal", loc=(sx, 0.074, 0.044))


def build_chest_rig(b):
    """Chest rig leve de bolsos (~0.42 × 0.22 × 0.40 m), arnês fino em X/H e 4 bolsas de carregador."""
    # painel frontal leve (assente em z = 0 para manter estabilidade no chão)
    b.add(box(0.392, 0.028, 0.172), "khaki", loc=(0, -0.078, 0.086))
    b.add(box(0.396, 0.032, 0.018), "olive_dark", loc=(0, -0.078, 0.009))

    # 4 bolsas frontais largas para carregadores (-Y)
    for px in (-0.132, -0.044, 0.044, 0.132):
        b.add(tbox(0.076, 0.044, 0.072, 0.040, 0.148), "olive", loc=(px, -0.106, 0.078))
        b.add(box(0.078, 0.048, 0.022), "olive_dark", loc=(px, -0.106, 0.140))
        # elástico/aba de retenção e carregador a espreitar
        b.add(box(0.058, 0.024, 0.030), "gunmetal", loc=(px, -0.104, 0.164))
        b.add(box(0.014, 0.008, 0.056), "charcoal_dark", loc=(px, -0.129, 0.144))
        b.add(box(0.016, 0.030, 0.010), "brown", loc=(px, -0.106, 0.180))

    # bolso lateral de rádio no lado direito (+X) com antena curta
    b.add(tbox(0.052, 0.078, 0.048, 0.074, 0.144), "olive_dark", loc=(0.200, -0.050, 0.088))
    b.add(box(0.044, 0.052, 0.032), "black", loc=(0.200, -0.050, 0.170))
    b.add(cyl(0.006, 0.004, 0.068, 6), "black", loc=(0.204, -0.036, 0.218))

    # pequeno bolso utilitário no lado esquerdo (-X)
    b.add(tbox(0.044, 0.076, 0.040, 0.072, 0.124), "moss_dark", loc=(-0.198, -0.050, 0.078))
    b.add(box(0.046, 0.078, 0.018), "brown", loc=(-0.198, -0.050, 0.132))

    # painel/faixa abdominal traseira (+Y) ligando os dois lados até ao chão
    b.add(box(0.320, 0.022, 0.056), "olive_dark", loc=(0, 0.082, 0.056))
    for s in (-1, 1):
        seg(b, (s * 0.188, -0.068, 0.056), (s * 0.156, 0.080, 0.056), 0.022, 0.052, "brown")
        b.add(box(0.018, 0.034, 0.040), "black", loc=(s * 0.184, -0.016, 0.056))

    # arnês fino em H nos ombros (tiras arqueadas contínuas) + fivelas frontais
    for s in (-1, 1):
        ox = s * 0.118
        _strap_arch(b, "olive_dark", [
            (ox, -0.080, 0.168, 0.026, 0.009),
            (ox, -0.084, 0.295, 0.028, 0.010),
            (ox, -0.048, 0.382, 0.030, 0.012),
            (ox,  0.026, 0.390, 0.030, 0.012),
            (ox,  0.078, 0.335, 0.028, 0.010),
            (ox,  0.082, 0.076, 0.026, 0.009),
        ])
        # fivela rápida frontal
        b.add(box(0.044, 0.018, 0.036), "black", loc=(ox, -0.086, 0.205))
        b.add(box(0.026, 0.022, 0.012), "gunmetal", loc=(ox, -0.088, 0.205))

    # travessa horizontal H atrás e cruz diagonal em X discreta
    b.add(box(0.242, 0.018, 0.036), "olive", loc=(0, 0.084, 0.285))
    seg(b, (-0.118, 0.084, 0.285), (0.118, 0.084, 0.078), 0.022, 0.012, "brown")
    seg(b, (0.118, 0.084, 0.285), (-0.118, 0.084, 0.078), 0.022, 0.012, "brown")
    # pequena fita peitoral frontal ligando as alças
    b.add(box(0.236, 0.012, 0.018), "charcoal", loc=(0, -0.086, 0.292))


def build_small_bag(b):
    """Mala pequena a tiracolo / mochila compacta urbana (~0.32 × 0.16 × 0.36 m)."""
    # base reforçada (assente em z = 0)
    b.add(tbox(0.278, 0.132, 0.282, 0.130, 0.034), "charcoal", loc=(0, 0, 0.017))
    # corpo principal
    b.add(tbox(0.280, 0.130, 0.262, 0.118, 0.248), "brown", loc=(0, 0, 0.156))

    # aba frontal grande caída sobre a frente (-Y)
    b.add(tbox(0.272, 0.128, 0.252, 0.112, 0.042), "brown_light", loc=(0, -0.004, 0.292))
    b.add(box(0.266, 0.026, 0.172), "brown_light", loc=(0, -0.072, 0.208), rot=(5, 0, 0))
    # 2 correias verticais e fivelas de latão na frente
    for s in (-1, 1):
        b.add(box(0.026, 0.014, 0.184), "charcoal_dark", loc=(s * 0.078, -0.082, 0.188), rot=(5, 0, 0))
        b.add(box(0.032, 0.020, 0.030), "brass", loc=(s * 0.078, -0.088, 0.148))

    # bolso lateral direito pequeno (+X) com aba e botão
    b.add(tbox(0.042, 0.092, 0.038, 0.086, 0.126), "brown_light", loc=(0.146, 0.0, 0.094))
    b.add(box(0.044, 0.094, 0.022), "charcoal", loc=(0.148, 0.0, 0.152))
    b.add(cyl(0.006, 0.006, 0.008, 6), "brass", loc=(0.170, 0.0, 0.150))

    # bolso traseiro plano (+Y)
    b.add(box(0.228, 0.014, 0.168), "brown_light", loc=(0, 0.068, 0.132))
    b.add(box(0.220, 0.010, 0.012), "charcoal_dark", loc=(0, 0.074, 0.208))

    # pega superior curta (forma arco até z ~ 0.36 m)
    _strap_arch(b, "charcoal_dark", [
        (-0.072, 0.008, 0.308, 0.014, 0.008),
        (-0.058, 0.008, 0.352, 0.015, 0.009),
        (0.000,  0.008, 0.356, 0.018, 0.010),
        (0.058,  0.008, 0.352, 0.015, 0.009),
        (0.072,  0.008, 0.308, 0.014, 0.008),
    ])

    # argola lateral esquerda + alça a tiracolo dobrada até z = 0
    b.add(box(0.022, 0.032, 0.026), "gunmetal", loc=(-0.140, 0.0, 0.228))
    strap_pts = [
        (-0.142, 0.000, 0.228),
        (-0.156, -0.008, 0.175),
        (-0.158, -0.016, 0.092),
        (-0.152, -0.024, 0.012),
        (-0.118, -0.036, 0.010),
        (-0.072, -0.064, 0.010),
    ]
    for i in range(len(strap_pts) - 1):
        seg(b, strap_pts[i], strap_pts[i + 1], 0.022, 0.014, "charcoal_dark")


def build_large_backpack(b):
    """Mochilão militar grande de expedição (~0.44 × 0.32 × 0.66 m), armação, colchonete e cantil."""
    # base reforçada (assente em z = 0)
    b.add(tbox(0.340, 0.236, 0.336, 0.232, 0.056), "charcoal_dark", loc=(0, 0, 0.028))
    # compartimento principal alto
    b.add(tbox(0.334, 0.228, 0.304, 0.210, 0.456), "olive", loc=(0, 0, 0.282))

    # aba superior (storm flap) grande com reforço
    b.add(tbox(0.324, 0.226, 0.282, 0.194, 0.090), "olive_dark", loc=(0, -0.008, 0.526))
    b.add(box(0.308, 0.036, 0.128), "olive_dark", loc=(0, -0.118, 0.458), rot=(8, 0, 0))

    # bolso inferior grande frontal (-Y) com fecho
    b.add(tbox(0.278, 0.088, 0.264, 0.078, 0.172), "moss_dark", loc=(0, -0.136, 0.126))
    b.add(box(0.274, 0.082, 0.014), "olive_dark", loc=(0, -0.138, 0.214))
    # bolso frontal superior mais achatado + tiras MOLLE
    b.add(tbox(0.252, 0.064, 0.238, 0.058, 0.168), "khaki", loc=(0, -0.128, 0.304))
    for mz in (0.262, 0.308, 0.354):
        b.add(box(0.222, 0.008, 0.014), "olive_dark", loc=(0, -0.164, mz))

    # 2 correias verticais compridas frontais + fivelas de latão
    for s in (-1, 1):
        b.add(box(0.030, 0.016, 0.390), "brown", loc=(s * 0.082, -0.168, 0.302))
        b.add(box(0.038, 0.024, 0.034), "brass", loc=(s * 0.082, -0.172, 0.242))
        b.add(box(0.038, 0.024, 0.032), "brass", loc=(s * 0.082, -0.172, 0.402))

    # 2 bolsos laterais grandes de expedição
    for s in (-1, 1):
        b.add(tbox(0.068, 0.156, 0.062, 0.146, 0.288), "khaki", loc=(s * 0.192, -0.004, 0.214))
        b.add(box(0.072, 0.160, 0.034), "olive_dark", loc=(s * 0.194, -0.004, 0.354))
        b.add(box(0.024, 0.014, 0.070), "brown", loc=(s * 0.224, -0.004, 0.332))

    # cantil metálico preso no lado direito frontal (+X, -Y)
    b.add(cyl(0.036, 0.036, 0.132, 10), "enamel_blue", loc=(0.188, -0.098, 0.142))
    b.add(cyl(0.014, 0.014, 0.028, 8), "steel", loc=(0.188, -0.098, 0.218))
    b.add(box(0.080, 0.018, 0.026), "brown", loc=(0.188, -0.098, 0.130))

    # colchonete enrolado no topo (~z = 0.658 m)
    b.add(cyl(0.066, 0.066, 0.386, 10), "khaki", loc=(0, 0.008, 0.592), rot=(0, 90, 0))
    b.add(tube(0.052, 0.026, 0.390, 10), "brown_light", loc=(0, 0.008, 0.592), rot=(0, 90, 0))
    for s in (-1, 1):
        b.add(cyl(0.070, 0.070, 0.024, 10), "brown", loc=(s * 0.112, 0.008, 0.592), rot=(0, 90, 0))
        b.add(box(0.026, 0.020, 0.026), "brass", loc=(s * 0.112, -0.058, 0.592))

    # armação metálica traseira discreta (+Y) assente em z = 0
    for s in (-1, 1):
        seg(b, (s * 0.148, 0.122, 0.012), (s * 0.142, 0.118, 0.562), 0.022, 0.022, "gunmetal")
    seg(b, (-0.148, 0.122, 0.012), (0.148, 0.122, 0.012), 0.024, 0.024, "gunmetal")
    seg(b, (-0.144, 0.120, 0.285), (0.144, 0.120, 0.285), 0.020, 0.018, "gunmetal")
    seg(b, (-0.142, 0.118, 0.520), (0.142, 0.118, 0.520), 0.020, 0.018, "gunmetal")

    # alças grossas acolchoadas, fita peitoral e cinto lombar atrás (+Y)
    b.add(box(0.268, 0.022, 0.365), "charcoal", loc=(0, 0.118, 0.292))
    for s in (-1, 1):
        b.add(box(0.058, 0.028, 0.398), "brown", loc=(s * 0.098, 0.136, 0.296))
        b.add(box(0.044, 0.014, 0.292), "charcoal_dark", loc=(s * 0.098, 0.148, 0.312))
    b.add(box(0.200, 0.018, 0.022), "dark", loc=(0, 0.150, 0.324))
    # cinto lombar acolchoado
    b.add(box(0.352, 0.036, 0.088), "olive_dark", loc=(0, 0.132, 0.098))
    b.add(box(0.064, 0.024, 0.048), "black", loc=(0, 0.152, 0.098))


# ---------------------------------------------------------------------------
# B. 2 Peças Intermediárias para Crafting Multi-Etapa
# ---------------------------------------------------------------------------
def build_wooden_bat(b):
    """Taco de basebol liso de madeira torneada (~0.80 m), origem no punho, SEM arame nem pregos."""
    # construído com punho na origem e cabeça em +Y; _weapon_finish roda 180° => -Y (glTF +Z)
    Mbat = Matrix.Rotation(math.radians(-90), 4, "X")
    bat_prof = [
        (0.014, -0.142),   # base do pomo
        (0.024, -0.134),   # anel largo do pomo
        (0.023, -0.120),
        (0.0145, -0.108),  # punho fino
        (0.0155,  0.088),
        (0.0195,  0.220),  # transição cónica
        (0.0265,  0.340),
        (0.0335,  0.460),  # corpo alargado liso
        (0.0355,  0.575),
        (0.0330,  0.632),
        (0.0245,  0.654),  # topo arredondado
        (0.0140,  0.658),
        (0.0000,  0.650),  # ligeira cavidade na ponta
    ]
    b.add(lathe(bat_prof, 12), "wood", parent=Mbat)
    # pomo reforçado em madeira escura
    b.add(cyl(0.0245, 0.0235, 0.014, 12), "wood_dark", loc=(0, -0.127, 0), rot=(90, 0, 0))
    # anel sutil de marcação perto da transição
    b.add(cyl(0.0205, 0.0218, 0.018, 12, cap=False), "wood_light", loc=(0, 0.232, 0), rot=(90, 0, 0))

    # fita de aderência no punho
    b.add(cyl(0.0168, 0.0176, 0.206, 10, cap=False), "charcoal_dark", loc=(0, -0.004, 0), rot=(90, 0, 0))
    for i, gy in enumerate((-0.090, -0.058, -0.026, 0.006, 0.038, 0.070, 0.092)):
        b.add(cyl(0.0182, 0.0182, 0.012, 10, cap=False), "tape" if i % 2 == 0 else "brown",
              loc=(0, gy, 0), rot=(90, 0, 10 if i % 2 == 0 else -10))

    _weapon_finish(b)


def build_barbed_wire(b):
    """Rolo/bobina de arame farpado enferrujado (~0.26 × 0.24 × 0.11 m) assente em z = 0."""
    def add_wire_coil(cx, cy, cz, rx, ry, r_tube, yaw_deg, tilt_x, mat, seg_u=12, seg_v=4):
        M = (Matrix.Translation((cx, cy, cz))
             @ Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
             @ Matrix.Rotation(math.radians(tilt_x), 4, "X"))
        rings = []
        barb_nodes = []
        for i in range(seg_u):
            a = 2.0 * math.pi * i / seg_u
            ca, sa = math.cos(a), math.sin(a)
            p = Vector((rx * ca, ry * sa, 0.0))
            tang = Vector((-rx * sa, ry * ca, 0.0)).normalized()
            up = Vector((0.0, 0.0, 1.0))
            rad = tang.cross(up).normalized()
            ring_pts = []
            for j in range(seg_v):
                ph = 2.0 * math.pi * j / seg_v
                off = rad * (r_tube * math.cos(ph)) + up * (r_tube * math.sin(ph))
                ring_pts.append(tuple(M @ (p + off)))
            rings.append(ring_pts)
            if i % 4 == 0:
                p_w = M @ p
                r_w = (M.to_3x3() @ rad).normalized()
                t_w = (M.to_3x3() @ tang).normalized()
                u_w = (M.to_3x3() @ up).normalized()
                barb_nodes.append((p_w, r_w, t_w, u_w))
        rings.append(rings[0])
        b.add(loft(rings, cap_start=False, cap_end=False), mat)
        return barb_nodes

    coils = [
        (0.000,  0.000, 0.011, 0.114, 0.102, 0.0072,  0,  0, "rust"),
        (0.005, -0.004, 0.036, 0.110, 0.098, 0.0070, 14,  4, "steel"),
        (-0.004, 0.004, 0.062, 0.106, 0.096, 0.0070, -10, -3, "rust_dark"),
        (0.002, -0.002, 0.088, 0.102, 0.092, 0.0068, 22,  5, "rust"),
    ]
    all_nodes = []
    for params in coils:
        all_nodes.extend(add_wire_coil(*params))

    # farpas curtas anguladas fixadas diretamente nos nós das espiras
    for idx, (p, rad, tang, up) in enumerate(all_nodes):
        s = 1.0 if idx % 2 == 0 else -1.0
        dir_a = (rad * 0.78 + tang * 0.42 + up * (0.45 * s)).normalized()
        dir_b = (rad * 0.72 - tang * 0.46 - up * (0.45 * s)).normalized()
        b_mat = "steel_light" if idx % 3 == 0 else "rust_dark"
        seg(b, p - dir_a * 0.003, p + dir_a * 0.020, 0.0042, 0.0042, b_mat, w2=0.0010, d2=0.0010)
        seg(b, p - dir_b * 0.003, p + dir_b * 0.018, 0.0038, 0.0038, "steel", w2=0.0010, d2=0.0010)

    # 2 arames de amarração a prender a bobina em lados opostos
    for ang_deg in (-25, 155):
        rad = math.radians(ang_deg)
        wx, wy = 0.108 * math.cos(rad), 0.097 * math.sin(rad)
        Mw = (Matrix.Translation((wx, wy, 0.049))
              @ Matrix.Rotation(rad + math.pi * 0.5, 4, "Z")
              @ Matrix.Rotation(math.radians(90), 4, "Y"))
        b.add(tube(0.048, 0.040, 0.012, 8), "steel", parent=Mw, scale=(1.0, 0.50, 1.0))


ASSETS = [
    ("tshirt", build_tshirt),
    ("tactical_jacket", build_tactical_jacket),
    ("jeans", build_jeans),
    ("police_pants", build_police_pants),
    ("tactical_pouch", build_tactical_pouch),
    ("chest_rig", build_chest_rig),
    ("small_bag", build_small_bag),
    ("large_backpack", build_large_backpack),
    ("wooden_bat", build_wooden_bat),
    ("barbed_wire", build_barbed_wire),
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
        if name not in WEAPON_ASSETS:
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
        print(f"[gear] {name:16s} tris={tris:4d} dims=({dims.x:.3f},{dims.y:.3f},{dims.z:.3f}) size={os.path.getsize(path)}")
    print(f"[gear] exportados {len(results)} assets para {OUT}")


if __name__ == "__main__":
    main()
