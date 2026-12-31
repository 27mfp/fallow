"""Os oito personagens fixos do Zona Morta, construídos sobre anatomy.py.

Cada função recebe um `Rigged` vazio e devolve o `Body` que lhe dá articulações.
A postura (corcunda, inclinação, mãos no rifle) vem de motion.py.
"""
import math

from mathutils import Matrix, Vector

import anatomy as A
from anatomy import Grid, SIDES, box, cyl, tbox, tube
from gen_modular_survivor import body_w, cargo_details, decal, fabric_pt, lapels, on_torso, pack_frame, plate, rounded_pack, scarf
from generate import frame, rifle_parts

SIGN = dict(SIDES)
TORN = (0, .022, -.012, .030, .006, -.018, .026, -.006, .034, -.014, .018, .040)


def shell(g, z0, z1, thick):
    """Faixa simples entre duas alturas. A espessura só empurra a face exterior."""
    a = g.offset(thick).cut(g.t_at_z(z0), g.t_at_z(z1))
    return Grid([a.pts[0], a.pts[-1]], [a.w[0], a.w[-1]])


def bump(b, body, z, col, d, size, mat, squash=.55, w=None, seed=0):
    """Tumor ou inchaço facetado, meio enterrado na superfície."""
    p = body.torso_pt(z, col, d) if not isinstance(z, Vector) else z
    n = Vector((p.x, p.y - .01, 0)).normalized() if not isinstance(z, Vector) else col
    rows = []
    q = Vector((0, 0, 1)).rotation_difference(n)
    for h, r in ((-.25, .95), (.25, 1.0), (.70, .68), (.95, .26)):
        rows.append([p + q @ Vector((math.cos(math.tau * (i + seed * .3) / 6) * size * r * (1 + .12 * ((i * 7 + seed) % 3 - 1)),
                                     math.sin(math.tau * (i + seed * .3) / 6) * size * r, size * h * squash * 1.6)) for i in range(6)])
    w = w or body.torso_w(p.z)
    b.grid(Grid(rows, [w] * 4), mat if callable(mat) else lambda r, c: mat, cap1=True)


def stain(b, g, outline, mat, lift=.006):
    """Mancha irregular sobre uma grelha. Pontos (posição, coluna) fracionários, em leque."""
    off = g.offset(lift)

    def at(t, c):
        ring, ws = off.at(t)
        i = math.floor(c)
        return ring[i % g.n].lerp(ring[(i + 1) % g.n], c - i), A.blend(ws[i % g.n], ws[(i + 1) % g.n], c - i)
    pts = [at(*q) for q in outline]
    mid = at(sum(q[0] for q in outline) / len(outline), sum(q[1] for q in outline) / len(outline))
    base = len(b.verts)
    b.verts.extend(p for p, _ in (*pts, mid))
    b.weights.extend(w for _, w in (*pts, mid))
    n = len(pts)
    for i in range(n):
        b._face((base + n, base + i, base + (i + 1) % n), mat)


def ribs(b, body, side, zs, mat, d=.002):
    """Costelas salientes sob a pele exposta."""
    for i, h in enumerate(zs):
        cols = (.75, 1.6, 2.5) if side > 0 else (11.25, 10.4, 9.5)
        b.strap([body.torso_pt(h - .012 * j * (1 if j < 2 else .3), c, d) for j, c in enumerate(cols)], .011, .009, mat,
                side=(0, 0, 1), w=body_w(body))


def jaw_drop(amount, sunk=.006, brow=.004):
    """Cabeça de infetado: maxilar descaído, faces encovadas e arcada pesada."""
    def fn(r, c, p):
        if 2 <= r <= 4 and c <= 3:
            k = (1, 1, .7, .25)[c]
            p.z -= amount * k
            p.y += amount * .35 * k
        if r in (5, 6) and c == 2:
            p.y += sunk
            p.x -= sunk
        if r in (4, 5) and c in (2, 3):
            p.x -= sunk * 1.1
        if r == 9 and c in (1, 2):
            p.y -= brow
        if r in (7, 8) and c in (1, 2):
            p.y += .004
        return p
    return fn


def maw(b, body, open_mat="gore", teeth="teeth"):
    """Dentes irregulares dentro da boca aberta."""
    top = [body.head.pts[5][c] for c in (11, 0, 1)]
    low = [body.head.pts[4][c] for c in (11, 0, 1)]
    for row, s, xs in ((top, -1, (-.72, -.25, .25, .75)), (low, 1, (-.5, .1, .6))):
        for i, x in enumerate(xs):
            p = row[1].lerp(row[2] if x > 0 else row[0], abs(x)) + Vector((0, .002, 0))
            h = .010 + .004 * ((i * 5) % 3)
            b.add(tbox(.006, .005, .003, .003, h), teeth, loc=p + Vector((0, 0, s * h * .4)), rot=(0, 0 if s > 0 else 180, 0), w="Head")


def infected_mats(skin, shade, blood_chin=True):
    def fn(r, c):
        if r == 4 and c == 0:
            return "gore"
        if r in (7, 8) and c <= 1:
            return shade if c == 1 else skin
        if r in (5, 6) and c == 1:
            return shade
        if blood_chin and r in (2, 3) and c == 0:
            return "blood"
        return None
    return fn


def patches(hair, keep):
    """Cabelo às falhas: só ficam as faces (anel, coluna) de `keep`."""
    return lambda r, c: hair if keep(r, c) else None


# ---------------------------------------------------------------------------
def build_survivor(b):
    """Veterano de sobretudo aberto, cachecol musgo, barba curta e mochila."""
    body = A.Body(skin="skin", shade="skin_shade")
    z, d = body.z, .018
    A.add_head(b, body, brow="hair_dark", ears=True,
               mats=lambda r, c: "hair_dark" if (r in (2, 3) and c <= 3) or (r == 4 and c in (1, 2, 3)) or (r == 5 and c == 3) else None)
    A.hair_cap(b, body, "hair_dark", front=.078, side=.006, back=-.052, d=.006, d1=.018, burn=.022,
               fringe=lambda r, c: (0, -.006, .008 if c in (0, 1) else .003) if r == 2 and c in (0, 1, 2, 11) else (0, 0, 0))
    A.trousers(b, body, .011, "dark", z["spine"], t1=9.2, folds=.004)
    waist, neck = z["spine"] - .012, z["neck"] - .030
    A.torso_shell(b, body, d, waist, neck, lambda r, c: "gray_cloth" if A.face_cols(c) == 0 else "charcoal")
    A.skirt(b, body, d + .002, waist + .004, z["knee"] - .02, "charcoal", flare=.058, gap=1, rows=3, lining="charcoal_dark")
    A.collar(b, body, d, "charcoal", h=.060, flare=.03)
    for col in (.95, 11.05):
        b.strap([fabric_pt(body, h, col, d + .004) for h in (waist, z["chest"], z["chest"] + .12, neck)], .034, .010, "charcoal_dark", w=body_w(body))
    scarf(b, body, "moss", "moss_dark", d)
    A.sleeves(b, body, d, 9.0, "charcoal", cuff="charcoal_dark", d1=.016, folds=.004)
    A.add_hands(b, body, "leather_dark", d=.002)
    A.add_shoes(b, body, "charcoal_dark", "black", shaft=.27, d=.017, cuff="black")
    # Cinto com fivela e bolsa.
    zb = z["hip"] + .062
    b.grid(shell(A.fabric(body.torso.offset(d + .010)), zb - .020, zb + .020, .005), "leather")
    b.add(box(.044, .010, .044), "brass", loc=fabric_pt(body, zb, 0, d + .017), w="Hips")
    on_torso(b, body, zb - .014, 9.6, d + .016, tbox(.070, .040, .064, .034, .080), "leather_dark", lift=.018)
    # Mochila com manta enrolada.
    M = pack_frame(body, z["chest"] + .06, d + .004)
    rounded_pack(b, M, .270, .130, .340, ("leather_dark", "brown_light", "brown"))
    b.add(tbox(.180, .040, .165, .032, .130), "brown", loc=(0, .142, -.060), parent=M)
    b.add(cyl(.044, .044, .300, 8), "olive_dark", loc=(0, .070, .222), rot=(0, 90, 0), parent=M)
    for s in (-1, 1):
        b.add(tube(.049, .040, .018, 8), "leather", loc=(s * .090, .070, .222), rot=(0, 90, 0), parent=M)
        c = 1.75 if s > 0 else 10.25
        n = z["neck"]
        b.strap([M @ Vector((s * .10, .02, .15)), Vector((s * .118, .02, n - .012)), fabric_pt(body, n - .085, c, d + .010),
                 fabric_pt(body, z["chest"] + .10, c + s * .25, d + .010), fabric_pt(body, z["chest"], 3 if s > 0 else 9, d + .010),
                 M @ Vector((s * .10, .01, -.12))], .032, .012, "leather", w=body_w(body))
    return body


def build_zombie_a(b):
    """Arrastado: esquelético, camisa rasgada, costelas à mostra e um sapato perdido."""
    def thin(r, c, p):
        if 3 <= r <= 6:
            p.x *= .88
            p.y = .002 + (p.y - .002) * .84
        elif r >= 7:
            p.x *= .95
            p.y = .002 + (p.y - .002) * .90
        return p
    body = A.Body(skin="z_skin_a", shade="z_shade_a", torso=thin, limb=.80, leg=.88, shoulder=-.008,
                  head=jaw_drop(.020, .009))
    z = body.z
    A.add_head(b, body, mats=infected_mats("z_skin_a", "z_shade_a"), eyes=("z_eye", None), brow=None, mouth=None)
    maw(b, body)
    A.hair_cap(b, body, patches("hair_dark", lambda r, c: c not in (0, 1, 2, 11) or (c == 2 and r > 2)),
               front=.082, side=.010, back=-.060, d=.005, d1=.009)
    # Pele do tronco visível nos rasgões. A camisa omite essas faces.
    A.add_torso(b, body, lambda r, c: "z_shade_a" if r in (3, 4) and A.face_cols(c) < 3 else "z_skin_a", z0=1.0)
    d = .010
    holes = {(1, 10), (2, 10), (2, 9), (3, 9), (3, 10), (4, 9), (1, 9), (5, 2), (2, 4), (3, 4), (0, 2)}
    A.torso_shell(b, body, d, z["hip"] + .010, z["neck"] - .034,
                  lambda r, c: None if (r, c) in holes else "gray_cloth", flare=.014, tatter=TORN, exact=True)
    decal(b, body, ((.3, 1.41), (1.0, 1.39), (1.7, 1.34), (1.5, 1.27), (1.1, 1.29), (.8, 1.20), (.4, 1.30), (-.1, 1.33)), d + .008, "blood")
    ribs(b, body, -1, (1.262, 1.222, 1.182), "bone")
    decal(b, body, ((9.6, 1.14), (10.1, 1.10), (10.7, 1.115), (10.6, 1.15), (10.0, 1.17)), .004, "flesh")
    A.collar(b, body, d, "gray_cloth", h=.034)
    A.trousers(b, body, .011, "dark", z["spine"] - .01, t1=8.9, folds=.004, tatter=(.0, .03, -.01, .05, .02, -.02, .04, .01),
               legmat=lambda k, r, c: "z_skin_a" if k == "L" and r in (4, 5) and c in (0, 7) else "dark")
    A.add_legs(b, body, sides="LR")
    A.add_arms(b, body, lambda r, c: "z_shade_a" if r > 6 and c in (0, 1) else "z_skin_a", t0=3)
    A.sleeves(b, body, d, 8.0, lambda r, c: None if (r, c) in ((6, 5), (6, 6), (5, 5)) else "gray_cloth", sides="L", tatter=(.02, -.02, .03, 0, -.03, .02, .01, -.01))
    A.sleeves(b, body, d, 5.0, "gray_cloth", sides="R", tatter=(.02, -.02, .03, 0, -.03, .02, .01, -.01))
    # Dentada no antebraço direito.
    arm = body.arms["R"].offset(.002).cut(7.1, 8.2)
    b.grid(arm, lambda r, c: "flesh" if c in (4, 5) else "gore" if c == 3 and r == 0 else None)
    A.add_hands(b, body, curl=.35)
    A.add_shoes(b, body, "charcoal_dark", "black", shaft=.12, d=.012, sides="R", flat=True)
    feet = A.Rigged("pe")
    A.add_bare_feet(feet, body)
    merge(b, feet, lambda p: p.x > 0)
    return body


def merge(b, other, keep):
    """Copia de `other` as faces cujos vértices passam em `keep`."""
    base = len(b.verts)
    b.verts.extend(other.verts)
    b.weights.extend(other.weights)
    for f, m in zip(other.faces, other.fmats):
        if all(keep(other.verts[i]) for i in f):
            b._face([base + i for i in f], other.matnames[m])


def build_zombie_b(b):
    """Bruto corcundo: trapézios enormes, braço direito desproporcionado, cara deformada."""
    def hulk(r, c, p):
        k = 1.12 if r < 3 else 1.24 if r < 6 else 1.30
        p.x *= k
        p.y *= k * (1.10 if p.y < 0 and r < 6 else 1)
        if r in (8, 9, 10):
            # Corcunda e trapézios sobem quase até às orelhas.
            back = max(0, p.y) / .13
            p.y += .075 * back
            p.z += (.030 if r > 8 else .012) * (1 if c in (4, 5, 6, 7, 8) else .3)
            p.x *= 1.12 if r > 8 else 1
        return p

    def face(r, c, p):
        p = jaw_drop(.010, -.004, .010)(r, c, p)
        if r <= 1:
            p.x *= 1.32
            p.y *= 1.20
        elif r <= 5:
            p.x *= 1.16
        if r >= 9:
            p.x *= .95
        return p

    def arms(i, row):
        x, y, zz, a, f, k = row
        g = (1, 1.12, 1.18, 1.20, 1.22, 1.15, 1.08, 1.12, 1.10, 1.02)[i]
        return x + .010 * min(i, 2), y, zz + (.022 if i < 3 else 0), a * g, f * g, k * g
    body = A.Body(skin="z_skin_b", shade="z_shade_b", torso=hulk, limb=1.18, leg=1.17, shoulder=.062, head=face, arm_fix=arms, foot=1.10)
    z, d = body.z, .014
    A.add_head(b, body, mats=infected_mats("z_skin_b", "z_shade_b"), eyes=("z_eye", None), brow=None, mouth=None)
    maw(b, body)
    # Olho esquerdo fechado pelo inchaço, cicatriz e falta de cabelo.
    bump(b, body, body.head_pt(2, .030, .002), Vector((.75, -.62, .1)), 0, .030, "tumour", w={"Head": 1.0}, seed=1)
    bump(b, body, body.head_pt(9, .080, .000), Vector((-.8, .1, .6)), 0, .034, "z_shade_b", w={"Head": 1.0}, seed=2)
    b.strap([body.head_pt(c, h, .002) for c, h in ((11, .095), (10, .060), (10, .034))], .010, .004, "flesh", w="Head")
    A.torso_shell(b, body, d, z["hip"] - .010, z["neck"] - .030,
                  lambda r, c: "z_skin_b" if A.face_cols(c) == 0 and r > 5 else "rust_cloth",
                  flare=.016, tatter=TORN, exact=True)
    A.add_torso(b, body, z0=1.43)
    for col in (.75, 11.25):
        b.strap([fabric_pt(body, h, col, d + .004) for h in (1.30, 1.40, z["neck"] - .034)], .044, .010, "brown", w="Chest")
    decal(b, body, ((-.7, 1.17), (.2, 1.13), (1.1, 1.15), (1.5, 1.22), (.7, 1.27), (-.4, 1.25)), d + .007, "blood")
    decal(b, body, ((-.2, 1.16), (.5, 1.17), (.7, 1.215), (-.1, 1.22)), d + .009, "gore")
    # Tecido rebentado na corcunda, com carne à vista.
    bump(b, body, 1.445, 5.3, .004, .062, lambda r, c: "flesh" if r > 1 else "tumour", seed=1)
    bump(b, body, 1.385, 6.7, .004, .044, lambda r, c: "tumour", seed=2)
    A.trousers(b, body, .012, "olive_dark", z["spine"], t1=9.5, folds=.006)
    zb = z["hip"] + .055
    b.grid(shell(A.fabric(body.torso.offset(d + .017)), zb - .018, zb + .018, .005), "leather_dark")
    b.add(box(.050, .010, .042), "steel", loc=fabric_pt(body, zb, 0, d + .024), w="Hips")
    A.sleeves(b, body, d, 8.4, "rust_cloth", sides="L", tatter=(.02, -.01, .03, 0, -.02, .02, .01, -.01), folds=.005)
    A.sleeves(b, body, d, 4.6, "rust_cloth", sides="R", tatter=(.03, -.02, .02, .04, -.03, .01, .03, -.01))
    A.add_arms(b, body, t0=7.6, sides="L")
    A.add_arms(b, body, lambda r, c: "flesh" if r == 4 and c in (4, 5) else "z_shade_b" if c in (0, 1) else "z_skin_b", t0=3.4, sides="R")
    A.add_hands(b, body, sides="L", curl=.7)
    A.add_hands(b, body, "blood", sides="R", curl=.7)
    A.add_shoes(b, body, "charcoal_dark", "black", shaft=.24, d=.018, cuff="black")
    return body


def build_zombie_c(b):
    """Corredor: esguio e tenso, t-shirt esfarrapada e feições agressivas."""
    def lean(r, c, p):
        k = .84 if 3 <= r <= 6 else .92
        p.x *= k
        p.y *= .88 if r < 7 else .94
        return p
    body = A.Body(skin="z_skin_c", shade="z_shade_c", torso=lean, limb=.86, leg=.92, shoulder=-.006,
                  head=lambda r, c, p: jaw_drop(.026, .010, .007)(r, c, p))
    z, d = body.z, .009
    A.add_head(b, body, mats=infected_mats("z_skin_c", "z_shade_c"), eyes=("z_eye", None), brow="z_shade_c", mouth=None)
    maw(b, body)
    A.hair_cap(b, body, "black", front=.076, side=.004, back=-.066, d=.006, d1=.014,
               fringe=lambda r, c: (0, .004 * r, .007 * (c % 2) * (r > 1)))
    A.add_torso(b, body, lambda r, c: "z_shade_c" if r == 4 else "z_skin_c", z0=1.0)
    holes = {(1, 1), (2, 1), (1, 2), (2, 2), (1, 7), (2, 7), (4, 10), (0, 5), (0, 9), (1, 9)}
    A.torso_shell(b, body, d, z["hip"] + .030, z["neck"] - .044,
                  lambda r, c: None if (r, c) in holes else "dirty_white", flare=.013, tatter=TORN, exact=True)
    decal(b, body, ((-.8, 1.44), (.9, 1.43), (1.35, 1.36), (1.0, 1.30), (.75, 1.17), (.4, 1.27), (.1, 1.10), (-.3, 1.25), (-.9, 1.30), (-1.2, 1.38)), d + .008, "blood")
    decal(b, body, ((-.4, 1.42), (.5, 1.41), (.6, 1.34), (.1, 1.28), (-.4, 1.34)), d + .010, "gore")
    ribs(b, body, 1, (1.232, 1.192, 1.152), "z_shade_c")
    A.sleeves(b, body, d, 4.4, "dirty_white", sides="L", d1=.018, tatter=(.02, -.02, .03, 0, -.02, .02, .03, -.01))
    A.sleeves(b, body, d, 3.6, "dirty_white", sides="R", d1=.016, tatter=(.0, -.02, .02, .03, -.03, .02, .01, -.01))
    A.add_arms(b, body, lambda r, c: "blood" if r > 6 and c in (0, 1, 7) else "z_skin_c", t0=2.5)
    A.add_hands(b, body, "blood", curl=.4)
    A.trousers(b, body, .010, "charcoal", z["spine"] - .010, t1=8.0, folds=.004, tatter=(.02, -.03, .04, -.01, .03, -.04, .02, .0),
               legmat=lambda k, r, c: "z_skin_c" if k == "R" and r in (4, 5) and c in (0, 7) else "charcoal")
    A.add_legs(b, body)
    b.grid(shell(A.fabric(body.torso.offset(.016)), z["hip"] + .036, z["hip"] + .066, .004), "leather_dark")
    A.add_shoes(b, body, "sneaker_canvas", "dirty_white", toe="offwhite", shaft=.105, d=.010, flat=True)
    return body


def build_raider(b):
    """Saqueador: capacete, passamontanhas, placas, ombreira, rádio e rifle a duas mãos."""
    def broad(r, c, p):
        p.x *= 1.05
        p.y *= 1.05
        return p
    body = A.Body(skin="skin_tan", shade="skin_shade", torso=broad, limb=1.06, leg=1.04, shoulder=.012)
    z, d = body.z, .015
    mask(b, body)
    helmet(b, body)
    A.trousers(b, body, .013, "charcoal", z["spine"], t1=9.4, folds=.005)
    cargo_details(b, body, .013, "charcoal_dark", "dark", "gunmetal", "black")
    A.torso_shell(b, body, d, z["hip"] - .010, z["neck"] - .034, "olive", flare=.014, lining="olive_dark")
    A.collar(b, body, d, "olive_dark", h=.046)
    A.sleeves(b, body, d, 8.8, lambda r, c: "olive", d1=.013)
    A.add_hands(b, body, "black", d=.003)
    A.add_shoes(b, body, "leather_dark", "black", shaft=.27, d=.020, cuff="black")
    v = .024
    lo, hi = z["chest"] - .060, z["neck"] - .095
    yf = plate(b, body, v, (lo, lo + .04, hi - .04, hi), (1.4, 1.7, 1.65, 1.15), .020, "olive_dark", w=body_w(body))
    yb = plate(b, body, v, (lo, hi - .04, hi), (1.45, 1.5, 1.1), .016, "olive_dark", front=False, w=body_w(body))
    b.grid(shell(A.fabric(body.torso.offset(v - .003)), lo + .012, lo + .105, .008), lambda r, c: "dark" if 1 <= A.face_cols(c) <= 4 else None)
    for i in (-1, 0, 1):
        w = body.torso_w(lo + .06)
        b.add(tbox(.074, .040, .070, .032, .116), "dark", loc=(i * .080, yf - .014, lo + .066), w=w)
        b.add(box(.077, .044, .026), "charcoal_dark", loc=(i * .080, yf - .016, lo + .116), w=w)
    # Fita ferrugenta que identifica o bando.
    b.add(box(.060, .008, .032), "rust", loc=(.052, yf - .003, hi - .050), w="Chest")
    for c, back in ((1.3, 4.8), (10.7, 7.2)):
        f = [fabric_pt(body, h, c, v + .003) for h in (hi - .03, z["neck"] - .078)]
        r = [fabric_pt(body, h, back, v + .003) for h in (z["neck"] - .070, hi - .03)]
        crest = (f[1] + r[0]) / 2
        crest.z = z["neck"] - .004
        b.strap([*f, crest, *r], .054, .016, "olive_dark", w="Chest")
    # Ombreira balística articulada com o braço esquerdo.
    arm = body.arms["L"].offset(d + .012)
    pad = arm.cut(1.5, 4.0).offset(.008)
    b.grid(Grid([pad.pts[0], pad.pts[1], pad.pts[-1]], [pad.w[0], pad.w[1], pad.w[-1]]), lambda r, c: ("dark" if r % 2 else "gunmetal") if 2 <= c <= 5 else None)
    # Rádio com antena e mochila rasa.
    M = Matrix.Translation((0, yb, z["chest"] + .06))
    rounded_pack(b, M, .270, .105, .330, ("charcoal_dark", "olive", "olive_dark"))
    b.add(box(.100, .044, .150), "dark", loc=(-.060, .122, .020), parent=M)
    b.add(box(.060, .010, .030), "screen", loc=(-.060, .146, .062), parent=M)
    b.add(cyl(.006, .0025, .420, 5), "black", loc=(-.112, .070, .350), rot=(5, -4, 0), parent=M)
    zb = z["hip"] + .055
    b.grid(shell(A.fabric(body.torso.offset(d + .016)), zb - .020, zb + .020, .006), "leather_dark")
    b.add(box(.050, .010, .036), "gunmetal", loc=fabric_pt(body, zb, 0, d + .024), w="Hips")
    # O rifle segue Arm.R. As mãos chegam a ele por IK.
    palm = body.joints["Arm.R"][1]
    b.bone = "Arm.R"
    rifle_parts(b, frame(palm + Vector((0, .010, .050)), (0, -1, 0)), s=.80)
    return body


def mask(b, body):
    """Passamontanhas completo sobre a cabeça, com fenda e olhos."""
    A.add_head(b, body, brow=None, ears=False, mouth=None,
               mats=lambda r, c: None if r in (7, 8) and c <= 1 else "charcoal" if r in (4, 5) and c == 0 else "mask")


def helmet(b, body):
    lows = [.066, .064, .058, .020, -.004, -.016, -.018]
    dome = body.head_shell(lows, A.crown(.030), 3, .021, .032)
    b.grid(dome, lambda r, c: "olive_dark" if r else "gunmetal", cap1=True)
    rim = body.head_shell(lows, lows, 1, .004).pts[0]
    b.grid(Grid([rim, dome.pts[0]], [dome.w[0]] * 2), "black")
    # Óculos de proteção levantados e calha frontal.
    for s in (-1, 1):
        p = body.head_pt(1 if s > 0 else 11, .092, .030)
        b.add(tbox(.046, .018, .038, .014, .032), "sunglass_lens", loc=p + Vector((s * .008, -.004, 0)), rot=(-22, 0, s * 16), w="Head")
    b.strap([body.head_pt(c, h, .031) for c, h in ((10, .082), (8, .050), (6, .040), (4, .050), (2, .082))], .020, .007, "black", side=(0, 0, 1), w="Head")


def build_trader(b):
    """Mercador do mercado negro: casaco comprido, lapelas, cachecol, gorra, óculos e mala."""
    def stout(r, c, p):
        k = 1.10 if 3 <= r <= 6 else 1.05
        p.x *= k
        p.y *= k * (1.12 if p.y < 0 and 2 <= r <= 6 else 1)
        return p
    body = A.Body(skin="skin", shade="skin_shade", torso=stout, limb=1.05, leg=1.02, shoulder=.010)
    z, d = body.z, .018
    A.add_head(b, body, brow="hair_grey", mouth=None, mats=lambda r, c: "skin_shade" if r == 2 and c <= 2 else None)
    # Bigode farto com pontas caídas.
    for s in (1, 11):
        a, m, e = body.head.pts[5][0], body.head.pts[5][s], body.head.pts[4][2 if s == 1 else 10]
        lift = Vector((0, -.006, .008))
        b.strap([a + lift, m + lift + Vector((0, -.001, .001)), m.lerp(e, .62) + Vector((0, -.004, -.004))], .017, .013, "hair_grey", side=(0, 0, 1), w="Head")
    A.hair_cap(b, body, patches("hair_grey", lambda r, c: r < 2), front=.070, side=.000, back=-.050, d=.005, d1=.008, burn=.016)
    # Óculos redondos de aro metálico.
    for s in (1, -1):
        p = body.head.pts[8][1 if s > 0 else 11].lerp(body.head.pts[8][2 if s > 0 else 10], .5) + Vector((s * .001, -.018, -.004))
        M = Matrix.Translation(p) @ Matrix.Rotation(s * .16, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")
        b.add(tube(.0225, .0185, .005, 8), "brass", parent=M, w="Head")
        b.add(cyl(.0185, .0185, .002, 8), "sunglass_lens", parent=M, w="Head")
        b.strap([p + Vector((s * .022, .002, .004)), body.head_pt(3 if s > 0 else 9, .022, .006), body.head_pt(4 if s > 0 else 8, .016, .008)],
                .005, .004, "brass", side=(0, 0, 1), w="Head")
    n = body.head.pts[8][0] + Vector((0, -.010, .002))
    b.add(box(.018, .005, .005), "brass", loc=n, w="Head")
    flat_cap(b, body)
    A.trousers(b, body, .011, "dark", z["spine"], t1=9.6)
    waist, neck = z["spine"] - .010, z["neck"] - .030
    A.torso_shell(b, body, d, waist, neck, "brown", exact=True)
    A.skirt(b, body, d + .001, waist + .004, z["knee"] - .055, "brown", flare=.060, gap=0, rows=4, lining="leather_dark")
    A.collar(b, body, d, "leather", h=.058, flare=.03)
    # Trespasse, lapelas largas e botões de latão.
    b.strap([fabric_pt(body, h, 11.35, d + .003) for h in (waist, z["chest"] - .04, z["chest"] + .06, z["chest"] + .13)], .012, .008, "leather_dark", w=body_w(body))
    lapels(b, body, d + .006, "leather", open_at=.065)
    for h in (z["chest"] + .035, z["chest"] - .045, z["chest"] - .125):
        for col in (.55, 11.45):
            p = fabric_pt(body, h, col, d + .004)
            b.add(cyl(.011, .009, .008, 6), "brass", loc=p, rot=(90, 0, 0), w=body.torso_w(h))
    zb = z["hip"] + .062
    b.grid(shell(A.fabric(body.torso.offset(d + .005)), zb - .018, zb + .018, .006), "leather_dark")
    b.add(box(.044, .010, .042), "brass", loc=fabric_pt(body, zb, 0, d + .013), w="Hips")
    for col in (2.1, 9.9):
        p = A.fabric(body.torso.offset(d + .020)).at(body.torso.t_at_z(z["hip"] - .02))[0][round(col)]
        s = 1 if p.x > 0 else -1
        b.add(box(.012, .086, .034), "leather", loc=p + Vector((s * .010, .006, -.050)), rot=(0, 0, s * 22), w=A.blend({"Hips": 1.0}, {"Thigh." + ("L" if s > 0 else "R"): 1.0}, .5))
    scarf(b, body, "rust_cloth", "rust", d + .002)
    A.sleeves(b, body, d, 9.0, "brown", cuff="leather", d1=.017, folds=.004)
    A.add_hands(b, body, "leather_dark", d=.002)
    A.add_shoes(b, body, "charcoal_dark", "black", shaft=.16, d=.016, flat=True)
    # Mala de couro: a pega passa dentro da mão esquerda.
    M = Matrix.Translation((body.palm.x + .012, body.palm.y, body.palm.z))
    w = "Forearm.L"
    b.add(cyl(.011, .011, .110, 6), "leather_dark", rot=(90, 0, 0), parent=M, w=w)
    for y in (-.055, .055):
        b.seg(M @ Vector((0, y, .004)), M @ Vector((0, y * 1.05, -.052)), .014, .012, "brass", bone=w)
    rows = [[M @ Vector((x * kx, y * ky, -.050 - h)) for x, y in ((-.052, -.180), (.052, -.180), (.052, .180), (-.052, .180))]
            for h, kx, ky in ((0, .60, .92), (.018, 1, 1), (.105, 1.06, 1.01), (.112, 1.06, 1.01), (.235, 1.04, 1), (.250, .92, .97))]
    b.grid(Grid(rows, [{w: 1.0}] * 6), lambda r, c: "leather_dark" if r in (2, 4) else "leather", True, True)
    for y in (-.105, .105):
        b.add(box(.122, .026, .250), "leather_dark", loc=(0, y, -.172), parent=M, w=w)
        for x in (-.062, .062):
            b.add(box(.008, .034, .034), "brass", loc=(x, y, -.158), parent=M, w=w)
    return body


def flat_cap(b, body):
    lows = [.064, .063, .058, .044, .036, .030, .028]
    g = body.head_shell(lows, A.crown(.016), 3, .012, .040)
    g = g.warp(lambda r, c, p: p + Vector((0, -.022 * A.smooth(r / 3) if p.y < 0 else 0, -.010 * A.smooth(r / 3) if p.y < -.05 else 0)))
    b.grid(g, lambda r, c: "leather_dark" if r == 0 else "brown_light", cap1=True)
    f = body.head_pt(0, .062, .010)
    rows = []
    for y, zz, w in ((0, .004, .080), (-.034, -.002, .076), (-.062, -.014, .052)):
        rows.append([Vector((x * w, f.y + y + abs(x) ** 2 * .030, f.z + zz - abs(x) * .010 + t)) for x, t in
                     ((-1, 0), (-.5, .003), (0, .004), (.5, .003), (1, 0), (1, .006), (.5, .010), (0, .011), (-.5, .010), (-1, .006))])
    b.grid(Grid(rows, [{"Head": 1.0}] * 3), "leather_dark", True, True)


def build_scavenger(b):
    """Explorador dos ermos: capuz fundo, poncho em camadas, mochila de expedição e cajado."""
    body = A.Body(skin="skin_tan", shade="skin_shade", limb=.98, leg=1.0)
    z, d = body.z, .014
    A.add_head(b, body, brow="hair_dark", ears=False, mouth=None,
               mats=lambda r, c: "khaki" if r <= 5 and c <= 4 else None)
    # Lenço sobre o nariz.
    b.grid(body.head.offset(.007).cut(2.2, 6.5), lambda r, c: "khaki" if A.face_cols(c) <= 4 else None)
    A.trousers(b, body, .012, "brown", z["spine"], t1=9.4, folds=.005)
    for k, s in SIDES:
        # Grevas de pano enroladas na canela.
        g = body.legs[k].offset(lambda r, c: .017 + .003 * (r % 2)).cut(5.5, 8.4)
        b.grid(g, lambda r, c: "khaki" if r % 2 else "brown_light")
    A.torso_shell(b, body, d, z["hip"] - .010, z["neck"] - .034, "khaki", flare=.018, lining="brown")
    zb = z["hip"] + .058
    b.grid(shell(A.fabric(body.torso.offset(d + .018)), zb - .020, zb + .020, .006), "leather")
    on_torso(b, body, zb - .024, 1.9, d + .024, tbox(.082, .046, .074, .038, .100), "leather_dark", lift=.020)
    A.sleeves(b, body, d, 8.9, "khaki", cuff="brown", d1=.013, folds=.005)
    A.add_hands(b, body, "leather_dark", d=.003)
    A.add_shoes(b, body, "leather", "leather_dark", toe="leather_dark", shaft=.235, d=.022, cuff="brown")
    poncho(b, body)
    hood(b, body)
    M = pack_frame(body, z["chest"] + .070, .062)
    rounded_pack(b, M, .330, .185, .470, ("leather_dark", "brown_light", "brown"))
    b.add(tbox(.240, .058, .220, .046, .170), "brown", loc=(0, .205, -.080), parent=M)
    b.add(tbox(.250, .064, .225, .050, .032), "leather", loc=(0, .206, .015), parent=M)
    for s in (-1, 1):
        b.add(tbox(.054, .120, .046, .108, .200), "leather", loc=(s * .185, .090, -.070), parent=M)
        b.strap([M @ Vector((s * .080, y, h)) for y, h in ((.240, -.170), (.242, .020), (.196, .130), (.150, .240))], .022, .008, "leather_dark")
        b.add(tube(.071, .058, .022, 8), "leather_dark", loc=(s * .120, .090, .298), rot=(0, 90, 0), parent=M)
    b.add(cyl(.020, .016, .010, 6), "brass", loc=(0, -.118, z["neck"] - .030), rot=(62, 0, 0), w="Chest")
    b.add(cyl(.062, .062, .400, 8), "olive_dark", loc=(0, .090, .298), rot=(0, 90, 0), parent=M)
    b.add(cyl(.036, .036, .080, 8), "steel", loc=(-.185, .100, .070), parent=M)
    # Cajado: um só osso (Arm.R), com a mão direita em IK.
    # Em repouso o osso sobe para a ponta tocar em z = 0. Os clips levam-no à mão.
    low, top = 1.13, .52
    head, palm, parent = body.joints["Arm.R"]
    lift = Vector((0, 0, low - palm.z + .0002))
    head, palm = head + lift, palm + lift
    body.joints["Arm.R"] = head, palm, parent
    b.bone = "Arm.R"
    pts = [palm + Vector((x, y, h)) for x, y, h in ((0, 0, -low), (.004, .004, -.60), (0, 0, 0), (-.006, .004, .30), (.004, -.004, top))]
    b.grid(A.tube_path(pts, [(r, r) for r in (.013, .015, .016, .016, .019)], [{"Arm.R": 1.0}] * 5, n=6), lambda r, c: "wood" if (r + c) % 3 else "wood_light", True, True)
    for h in (-.055, .060):
        b.add(cyl(.020, .020, .030, 6), "leather_dark", loc=palm + Vector((0, 0, h)))
    b.add(tube(.026, .018, .022, 6), "rust", loc=palm + Vector((.003, -.003, top - .050)))
    for i, (x, m) in enumerate(((.022, "rust_cloth"), (-.020, "moss_dark"))):
        b.add(tbox(.006, .026, .004, .036, .120), m, loc=palm + Vector((x, 0, top - .125)), rot=(180, x * 200, 0))
    return body


def poncho(b, body):
    """Duas camadas de manta sobre os ombros. As pontas laterais seguem os braços."""
    z = body.z
    n = 16
    for (hem, reach, mats, dz) in ((.335, 1.0, ("moss_dark", "moss_dark"), 0), (.200, .93, ("moss", "moss"), .012)):
        rows, ws = [], []
        for i, f in enumerate((0, .30, .58, 1)):
            row, wrow = [], []
            for c in range(n):
                a = math.tau * c / n
                sx, cy = math.sin(a), -math.cos(a)
                # Elipse que abre do pescoço para fora dos deltoides.
                rx = (.092, .180, .292, .325)[i] * (reach if i > 1 else 1)
                ry = (.092, .138, .172, .200)[i]
                drop = (0, .030 + .020 * abs(sx), .085 + .010 * abs(sx), hem)[i]
                p = Vector((sx * rx, .012 + cy * ry, z["neck"] + .012 - drop + dz))
                if i == 3:
                    p.z += (.026 if c % 2 else -.020) - .060 * abs(cy) + .030 * abs(sx)
                p += Vector((sx, cy, 0)) * (.008 if c % 2 else -.004) * f
                side = abs(sx) ** 3
                arm = "UpperArm.L" if sx > 0 else "UpperArm.R"
                row.append(p)
                wrow.append(A.blend({"Chest": 1.0}, {arm: 1.0}, side * (0, .12, .55, .80)[i]))
            rows.append(row)
            ws.append(wrow)
        b.grid(Grid(rows, ws), lambda r, c, m=mats: m[c % 2])


def hood(b, body):
    """Capuz fundo com rebordo dobrado e bico caído atrás."""
    k = body.skull
    n = 11
    prof = ((-.150, .022, .82), (-.140, .012, .92), (-.060, .010, 1.0), (.040, .012, 1.04), (.112, -.004, .94), (.156, -.040, .62), (.172, -.070, .20))
    rows = []
    for i, (y, lift, w) in enumerate(prof):
        row = []
        for j in range(n):
            a = math.pi * (j / (n - 1)) * 1.24 - math.pi * .12
            x, h = -math.cos(a), math.sin(a)
            r = .120 * w * (.90 if i == 0 else 1)
            zz = h * r * 1.16 + .018 + lift
            if j in (0, n - 1):
                zz = -.150 + .04 * (1 - w)
                x *= 1.02
            row.append(k + Vector((x * r * (1 if j not in (0, n - 1) else .92), y + (.030 * (1 - h) if i < 2 else 0), zz)))
        rows.append(row)
    g = Grid(rows, [[{"Head": 1.0} if 0 < j < n - 1 else {"Head": .5, "Chest": .5} for j in range(n)]] * len(rows), closed=False)
    b.grid(g, lambda r, c: "moss_dark" if r == 0 else "moss")
    inner = Grid([[k + (p - k) * .90 + Vector((0, .010, 0)) for p in ring] for ring in rows[1:5]], g.w[1:5], closed=False)
    b.grid(inner, "charcoal_dark")


def build_boss(b):
    """Cirurgião infetado de 2,18 m: musculatura assimétrica, tumores, bata, touca e cutelo."""
    def giant(r, c, p):
        k = 1.16 if r < 4 else 1.24 if r < 7 else 1.20
        p.x *= k
        p.y *= k * (1.14 if p.y < 0 and 2 <= r <= 6 else 1.04)
        if r in (8, 9, 10) and c in (3, 4, 5, 6, 7, 8, 9):
            p.y += .030
            p.z += .016
        if p.x > 0 and 7 <= r <= 10:
            # Trapézio esquerdo inchado.
            p.z += .020
            p.x *= 1.05
        return p

    def face(r, c, p):
        p = jaw_drop(.014, .002, .010)(r, c, p)
        if r <= 1:
            p.x *= 1.38
            p.y *= 1.22
        elif r <= 5:
            p.x *= 1.14
        return p

    def arms(i, row):
        x, y, zz, a, f, k = row
        g = (1.1, 1.14, 1.16, 1.18, 1.18, 1.12, 1.06, 1.14, 1.12, 1.0)[i]
        return x + .010 * min(i, 2), y, zz + (.014 if i < 3 else 0), a * g, f * g, k * g
    body = A.Body(skin="boss_skin", shade="boss_shade", torso=giant, limb=1.16, leg=1.16, shoulder=.055, head=face, arm_fix=arms,
                  scale=1.215, foot=1.10)
    z = body.z
    A.add_head(b, body, mats=infected_mats("boss_skin", "boss_shade", False), eyes=("boss_eye", None), brow="boss_shade", mouth=None)
    maw(b, body)
    # Máscara cirúrgica descida para o queixo e touca com elástico.
    b.grid(body.head.offset(.007).cut(2.3, 4.1), lambda r, c: "dirty_white" if A.face_cols(c) <= 2 else None)
    for c, e in ((2, 4), (10, 8)):
        b.strap([body.head_pt(c, -.075, .008), body.head_pt(3 if c == 2 else 9, -.030, .008), body.head_pt(e, .010, .010)], .007, .004, "offwhite", side=(0, 0, 1), w="Head")
    lows = [.060, .060, .054, .036, .024, .010, .006]
    cap = body.head_shell(lows, A.crown(.030), 4, .011, .034)
    b.grid(cap.warp(lambda r, c, p: p + Vector((0, .012 * (r == 2), .006 * ((c * 5) % 3 - 1) * (r in (2, 3))))),
           "dirty_white", cap1=True)
    stain(b, cap, ((.9, 1.2), (1.2, 2.2), (2.2, 2.4), (3.0, 1.7), (2.1, 1.3), (2.4, .7), (1.4, .5)), "blood", .006)
    band = body.head_shell(lows, [v + .016 for v in lows], 1, .016)
    rim = body.head_shell(lows, lows, 1, .001).pts[0]
    b.grid(Grid([rim, *band.pts], [band.w[0]] * 3), "apron")
    # Tronco nu e braços com pele mais escura por baixo.
    A.add_torso(b, body, lambda r, c: "boss_shade" if r in (4, 5) and A.face_cols(c) < 4 else "boss_skin", z0=z["hip"])
    A.add_arms(b, body, "boss_skin", sides="R")
    A.add_arms(b, body, "boss_skin", sides="L", t0=7.6)
    b.grid(body.arms["L"].cut(0, 3), "boss_skin")
    # Braço esquerdo mais grosso, com ligadura e cicatriz cosida.
    swell = body.arms["L"].offset(lambda r, c: .012 + .012 * (r in (3, 4, 7))).cut(2.6, 8.0)
    b.grid(swell, "boss_skin")
    stain(b, swell, ((.8, 3.6), (1.0, 4.6), (1.9, 5.0), (2.8, 4.5), (2.5, 3.8), (1.7, 3.4)), "tumour")
    stain(b, swell, ((1.3, 4.0), (1.5, 4.5), (2.2, 4.4), (2.0, 3.9)), "flesh", .009)
    b.grid(body.arms["R"].offset(.005).cut(7.2, 8.7), lambda r, c: "dirty_white" if (r + c) % 4 else "blood")
    A.add_hands(b, body, "blood", sides="R", d=.002)
    A.add_hands(b, body, sides="L", d=.006, curl=.6)
    for args in ((1.43, 4.4, .000, .088, 1), (1.33, 5.3, .000, .058, 2)):
        zz, col, dd, size, seed = args
        bump(b, body, zz, col, dd, size, lambda r, c, s=seed: "flesh" if r == 3 or (r == 2 and s == 1) else "tumour" if (r + c + s) % 3 else "boss_skin", seed=seed)
    sh = body.arms["L"].pts[2][4]
    bump(b, body, sh + Vector((.004, .010, -.004)), Vector((.6, .1, .8)), 0, .064, lambda r, c: "tumour" if r > 1 else "boss_skin", w=body.arms["L"].w[2][4], seed=5)
    A.trousers(b, body, .013, "dark", z["spine"], t1=9.5, folds=.006)
    apron(b, body)
    A.add_shoes(b, body, "rubber", "black", shaft=.33, d=.022, cuff="black")
    # Cutelo enorme preso a Arm.R, com o gume para baixo.
    palm = body.joints["Arm.R"][1]
    b.bone = "Arm.R"
    M = Matrix.Translation(palm)
    b.add(cyl(.019, .022, .230, 6), "wood_dark", loc=(0, .018, 0), rot=(90, 0, 0), parent=M)
    b.add(cyl(.026, .026, .022, 6), "gunmetal", loc=(0, .136, 0), rot=(90, 0, 0), parent=M)
    edge = [(-.100, .034), (-.520, .052), (-.560, .010), (-.548, -.225), (-.150, -.205), (-.116, -.040)]
    b.grid(Grid([[M @ Vector((x, y, h)) for y, h in edge] for x in (-.013, .013)], [{"Arm.R": 1.0}] * 2), "steel", True, True)
    # Gume afiado, manchado de sangue seco.
    lo = [(-.548, -.225), (-.150, -.205)]
    pts = [M @ Vector((x, y, h)) for x in (-.013, .013) for y, h in lo]
    tip = [M @ Vector((0, y, h - .042)) for y, h in lo]
    b.poly([pts[0], pts[1], tip[1], tip[0]], "steel_light", "Arm.R")
    b.poly([pts[2], tip[0], tip[1], pts[3]], "steel_light", "Arm.R")
    b.poly([pts[0], tip[0], pts[2]], "steel_light", "Arm.R")
    b.poly([pts[1], pts[3], tip[1]], "steel_light", "Arm.R")
    for x in (-.0145, .0145):
        b.poly([M @ Vector((x, y, h)) for y, h in ((-.545, -.222), (-.555, -.090), (-.470, -.130), (-.400, -.075), (-.330, -.160), (-.250, -.140), (-.200, -.206))], "blood", "Arm.R")
        b.add(cyl(.020, .020, .002, 8), "black", loc=(x, -.505, .005), rot=(0, 90, 0), parent=M)
    return body


def apron(b, body):
    """Bata de cirurgião: peitilho moldado e saia com pregas que segue as coxas."""
    z, d = body.z, .016
    top, waist = z["neck"] - .110, z["spine"] - .010
    zs = (waist, z["chest"] - .07, z["chest"] + .06, z["chest"] + .14, top)
    spans = (2.6, 2.2, 1.85, 1.45, 1.05)
    rows, ws = [], []
    for h, sp in zip(zs, spans):
        cols = [-sp, -sp * .66, -sp * .33, 0, sp * .33, sp * .66, sp]
        rows.append([fabric_pt(body, h, c % 12, d) + Vector((0, -.004 * (i % 2), 0)) for i, c in enumerate(cols)])
        ws.append(body.torso_w(h))
    bib = Grid(rows, ws, closed=False)
    b.grid(bib, "apron")
    stain(b, bib, ((3.3, 1.6), (3.5, 2.6), (3.1, 3.7), (2.4, 4.3), (2.0, 3.9), (1.1, 4.0), (1.5, 3.2), (.5, 2.9), (1.6, 2.3), (2.2, 1.3)), "blood")
    stain(b, bib, ((3.0, 2.2), (2.9, 3.2), (2.2, 3.5), (1.9, 2.9), (2.3, 2.1)), "gore", .009)
    g = A.skirt(b, body, d + .002, waist + .006, z["knee"] - .03, lambda r, c: "apron" if A.face_cols(c) < 4 else None,
                flare=.050, rows=4, tatter=(0, -.03, .02, .04, 0, 0, 0, 0, 0, .01, -.04, .03))
    stain(b, g, ((.6, 11.2), (.5, 12.4), (1.3, 13.3), (2.4, 13.6), (3.5, 13.2), (2.7, 12.7), (3.8, 12.2), (2.6, 11.8), (1.7, 11.0)), "blood")
    stain(b, g, ((1.0, 11.8), (1.3, 12.6), (2.2, 12.8), (2.0, 12.1), (1.6, 11.6)), "gore", .009)
    stain(b, g, ((2.6, 9.7), (2.9, 10.6), (3.8, 10.5), (3.3, 10.0), (3.5, 9.5)), "blood")
    zb = z["hip"] + .078
    b.grid(shell(A.fabric(body.torso.offset(d + .006)), zb - .016, zb + .016, .005), "dirty_white")
    for s in (-1, 1):
        # Atilhos atados atrás e alças ao pescoço.
        b.strap([fabric_pt(body, zb, 6, d + .014), fabric_pt(body, zb, 6, d + .024) + Vector((s * .050, .012, -.030)),
                 fabric_pt(body, zb, 6, d + .014) + Vector((s * .070, .004, -.150))], .022, .005, "dirty_white", w="Hips")
        # Alças por cima do trapézio, atadas a meio das costas.
        n = z["neck"]
        path = ((top - .004, 1.0), (n - .078, 1.15), (n - .046, 1.8), (n - .026, 3.0), (n - .046, 4.2), (n - .100, 5.1), (n - .150, 5.9))
        b.strap([fabric_pt(body, h, c if s > 0 else 12 - c, .020) for h, c in path], .026, .007, "dirty_white", w="Chest")


BUILDERS = {
    "survivor": build_survivor, "zombie_a": build_zombie_a, "zombie_b": build_zombie_b, "zombie_c": build_zombie_c,
    "raider": build_raider, "trader": build_trader, "scavenger": build_scavenger, "boss": build_boss,
}
