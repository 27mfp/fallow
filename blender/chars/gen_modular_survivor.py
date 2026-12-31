"""Zona Morta: gerador dos jogáveis modulares `survivor_male` e `survivor_female`.

Cada GLB tem o rig de 16 ossos (com tornozelos Foot.L/Foot.R), os dez clips e 26 SkinnedMesh independentes, uma
por peça de roupa. A roupa é um offset da grelha do corpo (ver anatomy.py) e herda
os pesos dela, por isso as camadas dobram em conjunto.

Uso (a partir de zona-morta/):
    blender --background --python blender/chars/gen_modular_survivor.py
    blender --background --python blender/chars/gen_modular_survivor.py -- female

Folgas sobre o corpo, em metros:
    roupa interior .004 · t-shirt .011 · calças .012 · casaco .016 · sobretudo .018
    cinto .030 · colete e rig .027 · alças das mochilas .043
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import anatomy as A  # noqa: E402
import motion  # noqa: E402
from anatomy import Grid, SIDES, box, cyl, lathe, tbox, tube  # noqa: E402

SHIRT, PANTS, JACKET, COAT, VEST = .011, .012, .016, .018, .027


# --- Corpo base ------------------------------------------------------------
def body_head(b, body):
    A.add_head(b, body, brow="hair_female" if body.female else "hair_male",
               mats=None if body.female else lambda r, c: "stubble" if (r in (2, 3) and c <= 3) or (r == 4 and c in (1, 2)) else None)


def body_torso(b, body):
    A.add_torso(b, body)


def body_arms(b, body):
    A.add_arms(b, body)
    A.add_hands(b, body)


def body_legs(b, body):
    A.add_legs(b, body)
    A.add_bare_feet(b, body)


def underwear(b, body):
    """Boxers no masculino, conjunto desportivo no feminino."""
    z = body.z
    main, trim = ("olive_dark", "charcoal") if body.female else ("charcoal", "under_band")
    d, waist = .0045, z["spine"] - (.045 if body.female else .015)
    g = body.torso.offset(d)
    b.grid(g.cut(0, g.t_at_z(waist)), main, cap0=True)
    band = body.torso.offset(d + .0015)
    b.grid(band.cut(band.t_at_z(waist - .026), band.t_at_z(waist + .004)), trim)
    leg_end = body.legs["L"].t_at_z(.758 if body.female else .715)
    for k, _ in SIDES:
        b.grid(body.legs[k].offset(d).cut(0, leg_end), main)
    if body.female:
        top = body.torso.offset(d)
        lo, hi = 1.168, 1.318
        b.grid(top.cut(top.t_at_z(lo), top.t_at_z(hi)), main)
        hem = body.torso.offset(d + .0015)
        b.grid(hem.cut(hem.t_at_z(lo - .004), hem.t_at_z(lo + .022)), trim)
        # As alças sobem à frente, cruzam a linha do trapézio e descem pelas costas.
        path = ((hi - .012, 1.25), (1.366, 1.45), (1.392, 2.0), (1.406, 3.0), (1.392, 4.1), (1.366, 4.7), (hi - .012, 4.9))
        for side in (1, -1):
            pts = [body.torso_pt(h, c if side > 0 else 12 - c, d + .001) for h, c in path]
            b.strap(pts, .024, .004, main, w=body_w(body))


def body_w(body):
    return lambda p: body.torso_w(p.z)


def hair_default(b, body):
    if body.female:
        A.hair_cap(b, body, "hair_female", front=.078, side=.020, back=-.060, d=.007, d1=.016,
                   fringe=lambda r, c: (0, -.004, .006) if r == 1 and c in (0, 1, 2) else (0, 0, 0))
        hair_strands(b, body)
        ponytail(b, body, .030)
    else:
        # Topo mais comprido penteado para o lado e têmporas curtas.
        A.hair_cap(b, body, "hair_male", front=.074, side=.012, back=-.046, d=.005, d1=.017, burn=.012,
                   fringe=lambda r, c: (0, -.007, .009 if c in (0, 1, 11) else .004) if r in (1, 2) and c in (0, 1, 2, 10, 11) else (0, 0, 0))
        for i, (c0, c1) in enumerate(((11, 1), (0, 2), (10, 0))):
            p, q = body.head_pt(c0, .086, .014), body.head_pt(c1, .078, .013)
            b.seg(p + Vector((0, .004, .006)), q, .018, .013, "hair_male", w2=.010, d2=.006, bone="Head")


def hair_strands(b, body):
    """Madeixas à frente das orelhas."""
    for c in (3, 9):
        a = body.head_pt(c, .052, .008)
        e = body.head_pt(c, -.046, .007)
        for p, q, w, w2 in ((a, e, .028, .008),):
            b.seg(p + Vector((0, -.012, 0)), q + Vector((0, -.016, 0)), .008, w, "hair_female", w2=.006, d2=w2, bone="Head")


def ponytail(b, body, z):
    root = body.head_pt(6, z, .010)
    k = body.head_k
    pts = [root + Vector((0, y * k.y, h * k.z)) for y, h in
           ((-.008, .004), (.020, .008), (.050, -.012), (.062, -.066), (.052, -.128), (.040, -.180))]
    radii = ((.015, .015), (.014, .014), (.027, .022), (.029, .021), (.020, .015), (.004, .004))
    ws = [{"Head": 1.0}] * 5 + [{"Head": 1.0}]
    b.grid(A.tube_path(pts, radii, ws, n=6, up=(0, .3, 1)), "hair_female", True, True)
    b.grid(A.tube_path(pts[0:2], ((.019, .019), (.018, .018)), ws[:2], n=6, up=(0, .3, 1)), "charcoal_dark", True, True)


def hat_hair(b, body, tail=False):
    """Cabelo visível por baixo do chapéu, já que `hair_default` fica oculto."""
    hair = "hair_female" if body.female else "hair_male"
    nape = -.060 if body.female else -.046
    lows = [.066, .066, .058, .014, .012, nape + .012, nape]
    g = body.head_shell(lows, [.072, .072, .066, .060, .060, .060, .060], 2, .005)
    b.grid(g, lambda r, c: None if A.face_cols(c) < 2 else hair)
    if body.female:
        hair_strands(b, body)
        if tail:
            ponytail(b, body, .020)


# --- Cabeça e rosto --------------------------------------------------------
def head_beanie(b, body):
    lows = [.058, .058, .052, .040, .030, .018, .014]
    b.grid(body.head_shell([v + .012 for v in lows], A.crown(.026), 4, .013, .026)
           .warp(lambda r, c, p: p + Vector((0, .006 * r / 4, 0))), "brown_light", cap1=True)
    fold = body.head_shell(lows, [v + .040 for v in lows], 2, .017)
    b.grid(fold, "brown")
    for ring, d in ((0, 0), (2, 0)):
        inner = body.head_shell(lows, lows, 1, .004) if ring == 0 else body.head_shell([v + .040 for v in lows], [v + .040 for v in lows], 1, .008)
        b.grid(Grid([inner.pts[0], fold.pts[ring]], [inner.w[0]] * 2), "brown")
    hat_hair(b, body)


def brim(b, body, lows, reach, mat, drop, thick=.005):
    """Aba em volta da copa. `reach` e `drop` têm sete valores, da frente às costas."""
    full = [*range(7), *range(5, 0, -1)]
    inner = body.head_shell(lows, lows, 1, .012).pts[0]
    outer = []
    for c, h in enumerate(full):
        n = Vector((inner[c].x, inner[c].y - body.skull.y, 0)).normalized()
        outer.append(inner[c] + n * reach[h] + Vector((0, 0, -drop[h])))
    up = Vector((0, 0, thick))
    ws = [{"Head": 1.0}] * 12
    b.grid(Grid([[p + up for p in inner], [p + up for p in outer], outer, inner], [ws] * 4), mat)


def head_cap(b, body):
    lows = [.060, .060, .055, .042, .034, .030, .030]
    dome = body.head_shell(lows, A.crown(.019), 4, .013, .019)
    b.grid(dome, lambda r, c: "olive" if A.face_cols(c) < 2 and r < 3 else "olive_dark", cap1=True)
    rim = body.head_shell(lows, lows, 1, .001).pts[0]
    b.grid(Grid([rim, dome.pts[0]], [dome.w[0]] * 2), "charcoal_dark")
    # Pala curva: nasce da copa e desce para as pontas.
    root = [body.head_pt(c, h, .012) for c, h in ((9.0, 0), (10, .056), (11, .060), (0, .061), (1, .060), (2, .056))
            if c != 9.0]
    k = body.head_k.x
    tip = [Vector((x * k, body.skull.y + y * k, root[2].z - dz)) for x, y, dz in
           ((-.062, -.142, .026), (-.036, -.172, .016), (0, -.180, .013), (.036, -.172, .016), (.062, -.142, .026))]
    up = Vector((0, 0, .006))
    ws = [{"Head": 1.0}] * 5
    mid = [a.lerp(t, .5) + Vector((0, 0, .004)) for a, t in zip(root, tip)]
    b.grid(Grid([root, mid, tip, [p + up for p in tip], [p + up for p in mid], [p + up for p in root]], [ws] * 6, closed=False), "charcoal")
    for i in (0, 4):
        b.poly([root[i], tip[i], tip[i] + up, root[i] + up], "charcoal", "Head")
    top = body.head_pt(0, .1205, .019)
    b.add(cyl(.008, .006, .008, 6), "charcoal", loc=(0, body.skull.y + .006, top.z + .004), w="Head")
    p = body.head_pt(0, .092, .017)
    b.add(box(.044, .006, .024), "khaki", loc=p, rot=(-24, 0, 0), w="Head")
    hat_hair(b, body, tail=True)


def head_hat(b, body):
    lows = [.062, .062, .058, .050, .044, .040, .040]
    dome = body.head_shell(lows, A.crown(.020, .97), 4, .013, .034)
    b.grid(dome, "khaki", cap1=True)
    b.grid(body.head_shell([v + .004 for v in lows], [v + .026 for v in lows], 1, .0165), "olive_dark")
    brim(b, body, lows, [.058, .060, .062, .060, .062, .058, .056], "khaki", [.012, .014, .022, .030, .022, .014, .012])
    hat_hair(b, body)


def face_sunglasses(b, body):
    ws = {"Head": 1.0}
    q = [body.head_pt(c, .016, .010) for c in (0, 1, 2, 3)]
    front = min(q[0].y, q[1].y) - .001
    for s in (1, -1):
        def at(x, y, z):
            return Vector((x * s * body.head_k.x, y, body.skull.z + z * body.head_k.z))
        # Lente envolvente em cunha, com aro fino por cima.
        inn, out = (.010, front), (.064, q[2].y + .012)
        pts = [at(inn[0], inn[1], .026), at(.038, front + .004, .029), at(out[0], out[1], .026),
               at(out[0] - .004, out[1] - .001, .006), at(.040, front + .003, -.006), at(inn[0] + .004, inn[1], .002)]
        back = [p + Vector((0, .006, 0)) for p in pts]
        b.grid(Grid([back, pts], [[ws] * 6] * 2), "sunglass_lens", True, True)
        b.strap([at(0, front - .001, .026), at(inn[0], inn[1] - .001, .0275), at(.038, front + .002, .0305),
                 at(out[0] + .002, out[1], .0275)], .0065, .008, "black", side=(0, 0, 1), w="Head")
        ear = body.head_pt(3 if s > 0 else 9, .022, .009)
        end = body.head_pt(4 if s > 0 else 8, .018, .010)
        b.strap([at(out[0] + .002, out[1], .024), ear, end], .009, .005, "black", side=(0, 0, 1), w="Head")


def face_mask(b, body):
    """Balaclava com fenda para os olhos."""
    g = body.head.offset(.0095)
    # Sem o relevo do nariz: malha esticada entre as maçãs do rosto.
    def flat(r, c, p):
        if c == 0:
            p.y += {5: .003, 6: .008, 7: .004}.get(r, 0)
        if r == 7:
            p.z -= .010
        if r == 9:
            p.z += .006
        if 5 <= r <= 9 and c in (3, 4, 8, 9):
            # Volume das orelhas por baixo da malha.
            p.x += math.copysign(.009, p.x)
        return p
    g = g.warp(flat).cut(.35, 12)
    b.grid(g, lambda r, c: None if r in (7, 8) and A.face_cols(c) <= 1 else "charcoal" if r in (4, 5) and A.face_cols(c) == 0 else "mask",
           cap1=True)
    inner = body.head.offset(.001).warp(flat).cut(.35, 12)
    for r in (7, 9):
        cols = [10, 11, 0, 1, 2]
        b.grid(Grid([[g.pts[r][c] for c in cols], [inner.pts[r][c] for c in cols]], [[{"Head": 1.0}] * 5] * 2, closed=False), "charcoal_dark")


# --- Tronco ----------------------------------------------------------------
def top_tshirt(b, body):
    z = body.z
    hem = z["hip"] - .015
    A.torso_shell(b, body, SHIRT, hem, z["neck"] - .026, "olive", flare=.022, lining="olive_dark")
    ribbing(b, body, SHIRT, z["neck"] - .028, "olive_dark")
    A.sleeves(b, body, SHIRT, 4.75, "olive", cuff="olive_dark", d1=.020)


def ribbing(b, body, d, z, mat, h=.012):
    g = A.fabric(body.torso.offset(d + .003))
    ring = g.cut(g.t_at_z(z - h), g.t_at_z(z + .002))
    inner = body.torso.offset(.001).at(body.torso.t_at_z(z + .003))
    b.grid(ring, mat)
    b.grid(Grid([ring.pts[-1], inner[0]], [ring.w[-1], inner[1]]), mat)


def on_torso(b, body, z, col, d, geo, mat, lift=0.0, tilt=0.0, up=0.0):
    """Peça rígida encostada ao tronco: -Y local aponta para fora."""
    p = fabric_pt(body, z, col, d)
    hi, lo = fabric_pt(body, z + .03, col, d), fabric_pt(body, z - .03, col, d)
    side = fabric_pt(body, z, col + .35, d) - fabric_pt(body, z, col - .35, d)
    x, zz = side.normalized(), (hi - lo).normalized()
    y = zz.cross(x).normalized()
    x = y.cross(zz).normalized()
    M = Matrix((x, y, zz)).transposed().to_4x4()
    M.translation = p - y * lift + zz * up
    b.add(geo, mat, parent=M @ Matrix.Rotation(tilt, 4, "X"), w=body_w(body))
    return M


def fabric_pt(body, z, col, d):
    cache = body.__dict__.setdefault("_fab", {})
    if d not in cache:
        cache[d] = A.fabric(body.torso.offset(d))
    g = cache[d]
    ring, _ = g.at(g.t_at_z(z))
    c0 = math.floor(col)
    return ring[c0 % 12].lerp(ring[(c0 + 1) % 12], col - c0)


def top_jacket(b, body):
    z, d = body.z, JACKET
    hem, neck = z["hip"] - .015, z["neck"] - .030
    coat = A.torso_shell(b, body, d, hem, neck, "olive", flare=.042, lining="olive_dark")
    band = coat.offset(.003)
    b.grid(band.cut(0, band.t_at_z(hem + .030)), "olive_dark")
    A.collar(b, body, d, "olive_dark", h=.056)
    zs = [hem + .004, z["hip"] + .05, z["spine"] + .03, z["chest"] - .03, z["chest"] + .06, z["chest"] + .15, neck - .012]
    zip_pts = [fabric_pt(body, h, 0, d + (.015 if h < z["hip"] + .06 else .004)) for h in zs]
    b.strap(zip_pts, .030, .007, "olive_dark", w=body_w(body))
    b.strap([p + Vector((0, -.003, 0)) for p in zip_pts], .007, .006, "gunmetal", w=body_w(body))
    pz = z["chest"] + (.108 if body.female else .125)
    for col in (1.35, 10.65):
        on_torso(b, body, pz, col, d, tbox(.074, .012, .070, .010, .082), "olive_dark", lift=.004)
        on_torso(b, body, pz + .036, col, d, box(.078, .016, .024), "brown", lift=.006)
    # Dragonas acompanham a linha do trapézio.
    for k, s in SIDES:
        arm = body.arms[k].offset(d + .003)
        a, c = arm.pts[0][4].lerp(arm.pts[1][4], .5), arm.pts[2][4]
        w = body.arms[k].w
        b.strap([a, arm.pts[1][4], c], .040, .006, "brown", side=(0, 1, 0),
                w=lambda p, w=w, a=a, c=c: A.blend(w[1][0], w[2][0], abs(p.x - a.x) / max(1e-4, abs(c.x - a.x))))
        elbow = body.arms[k].offset(d + .004).cut(5.35, 7.0)
        b.grid(elbow, lambda r, c: "olive_dark" if c in (1, 2) else None)
    A.sleeves(b, body, d, 9.0, "olive", cuff="brown", d1=.014, folds=.004)


def top_coat(b, body):
    z, d = body.z, COAT
    waist, neck = z["spine"] - .012, z["neck"] - .030
    A.torso_shell(b, body, d, waist, neck,
                  lambda r, c: "dark" if A.face_cols(c) == 0 else "charcoal")
    A.skirt(b, body, d + .001, waist + .004, z["knee"] - .015, "charcoal", flare=.052, gap=1, rows=4, lining="charcoal_dark")
    A.collar(b, body, d, "charcoal", h=.062, flare=.03)
    zs = [waist, z["chest"] - .05, z["chest"] + .06, z["chest"] + .15, neck - .006]
    for col in (.85, 11.15):
        # Bandas da frente e lapelas largas.
        b.strap([fabric_pt(body, h, col, d + .003) for h in zs], .030, .008, "charcoal_dark", w=body_w(body))
    lapels(b, body, d + .006, "gunmetal")
    # Cachecol em volta do pescoço, com a ponta a cair no peito.
    scarf(b, body, "moss", "moss_dark", d)
    A.sleeves(b, body, d, 9.06, "charcoal", cuff="charcoal_dark", d1=.017, folds=.004)
    for k, s in SIDES:
        p = A.fabric(body.torso.offset(d + .016)).at(body.torso.t_at_z(z["hip"] - .02))[0][2 if s > 0 else 10]
        b.add(box(.012, .070, .030), "charcoal_dark", loc=p + Vector((s * .004, .010, -.030)), rot=(0, 0, s * 24),
              w=A.blend({"Hips": 1.0}, {"Thigh." + k: 1.0}, .45))


def lapels(b, body, d, mat, open_at=.05, spread=1.55):
    """Lapelas em bico, em leque sobre a superfície do casaco."""
    chest, neck = body.z["chest"], body.z["neck"]
    for s in (1, -1):
        outline = [(s * c, h) for c, h in ((.12, chest + open_at), (.95, chest + .150), (spread, chest + .185),
                                           (spread - .18, chest + .215), (1.30, neck - .045), (.62, neck - .040))]
        decal(b, body, outline, d, mat)


def decal(b, body, outline, d, mat):
    """Remendo irregular que segue a superfície do tronco. Pontos (coluna, altura)."""
    cc, hh = (sum(v) / len(outline) for v in zip(*outline))
    pts = [fabric_pt(body, h, c, d) for c, h in (*outline, (cc, hh))]
    base, n = len(b.verts), len(outline)
    b.verts.extend(pts)
    b.weights.extend(body.torso_w(p.z) for p in pts)
    out = Vector((pts[n].x, pts[n].y - .01, 0))
    for i in range(n):
        j = (i + 1) % n
        up = (pts[i] - pts[n]).cross(pts[j] - pts[n]).dot(out) > 0
        b._face((base + n, base + i, base + j) if up else (base + n, base + j, base + i), mat)


def scarf(b, body, mat, tail_mat, d, tail=True, z=None):
    zz = z or body.z["neck"] - .012
    r = .098 if body.female else .112
    rows = []
    for i, (h, k) in enumerate(((-.024, .88), (-.010, 1.06), (.016, 1.04), (.034, .84), (.026, .66))):
        rows.append([Vector((math.sin(math.tau * c / 10) * r * k * .92,
                             .012 - math.cos(math.tau * c / 10) * r * k, zz + h - .016 * math.cos(math.tau * c / 10) + .004 * (c % 2))) for c in range(10)])
    b.grid(A.Grid(rows, [{"Chest": 1.0}] * 5), lambda r, c: tail_mat if c in (3, 7) and r in (1, 2) else mat)
    if tail:
        zs = (zz - .020, body.z["chest"] + .16, body.z["chest"] + .06, body.z["chest"] + .0)
        b.strap([fabric_pt(body, h, 10.9, d + .016) + Vector((0, -.006, 0)) for h in zs], .064, .012, tail_mat, w=body_w(body))


# --- Colete e rig ----------------------------------------------------------
def shoulder_straps(b, body, d, width, thick, mat, z_front, z_back, col=1.55, w="Chest"):
    """Precintas do peito às costas por cima do trapézio."""
    n = body.z["neck"]
    for c, back in ((col, 6 - col * .80), (12 - col, 6 + col * .80)):
        front = [fabric_pt(body, h, c, d) for h in (z_front, (z_front + n - .075) / 2, n - .075)]
        rear = [fabric_pt(body, h, back, d) for h in (n - .066, (z_back + n - .066) / 2, z_back)]
        crest = (front[-1] + rear[0]) / 2
        crest.z = n - .028 + d
        b.strap([*front, crest, *rear], width, thick, mat, w=w)


def vest_rig(b, body):
    z, d = body.z, VEST
    zc = z["chest"] + (.012 if body.female else .030)
    g = A.fabric(body.torso.offset(d))
    # Faixa envolvente: segue o tronco em vez de o atravessar.
    b.grid(shell(g, zc - .050, zc + .050, .008), "olive_dark")
    k = .90 if body.female else 1
    for i, col in enumerate((10.55, 11.45, .55, 1.45)):
        on_torso(b, body, zc - .006, col, d + .008, tbox(.058 * k, .034, .056 * k, .030, .112), "olive", lift=.014)
        on_torso(b, body, zc + .042, col, d + .008, box(.061 * k, .040, .022), "khaki", lift=.016)
        on_torso(b, body, zc + .056, col, d + .008, box(.040 * k, .020, .020), "gunmetal", lift=.012)
    on_torso(b, body, zc + .004, 9.35, d + .008, tbox(.050, .034, .046, .030, .100), "charcoal", lift=.012)
    M = on_torso(b, body, zc + .064, 9.35, d + .008, box(.018, .016, .022), "black", lift=.012)
    b.add(cyl(.0035, .0025, .100, 5), "black", loc=(0, 0, .058), parent=M, w="Chest")
    on_torso(b, body, zc, 2.65, d + .008, tbox(.056, .032, .052, .028, .084), "moss_dark", lift=.012)
    shoulder_straps(b, body, d + .003, .034, .010, "olive_dark", zc + .045, zc + .045)
    for col in (4.95, 7.05):
        on_torso(b, body, zc + .120, col, d + .010, box(.030, .008, .020), "black")
    for col in (1.55, 10.45):
        on_torso(b, body, zc + .100, col, d + .010, box(.038, .010, .018), "black")
    b.strap([fabric_pt(body, zc + .120, c, d + .006) for c in (4.85, 6, 7.15)], .024, .007, "olive_dark", side=(0, 0, 1), w="Chest")


def shell(g, z0, z1, thick):
    """Faixa fechada com espessura, entre duas alturas."""
    a = g.cut(g.t_at_z(z0), g.t_at_z(z1))
    o = a.offset(thick)
    rows = [a.pts[0], *o.pts, a.pts[-1]]
    return Grid(rows, [a.w[0], *o.w, a.w[-1]])


def plate(b, body, d, zs, spans, thick, mat, front=True, w="Chest"):
    """Placa balística moldada: `spans` dá a meia largura, em colunas, por altura."""
    centre = 0 if front else 6
    rows, ws = [], []
    for h, sp in zip(zs, spans):
        cols = [centre - sp, centre - sp * .5, centre, centre + sp * .5, centre + sp]
        inner = [fabric_pt(body, h, c % 12, d) for c in cols]
        y = (min if front else max)(p.y for p in inner)
        s = -1 if front else 1
        outer = [Vector((p.x * .97, y + s * thick - s * (.010 if i in (0, 4) else 0), p.z)) for i, p in enumerate(inner)]
        rows.append(inner + outer[::-1])
        ws.append({w: 1.0} if isinstance(w, str) else w(rows[-1][0]))
    b.grid(Grid(rows, ws), mat, True, True)
    return (min if front else max)(p.y for r in rows for p in r)


def vest_armor(b, body):
    z, d = body.z, VEST
    lo, hi = z["chest"] - .055, z["neck"] - .092
    mid = z["chest"] + .10
    zs = (lo, lo + .035, mid, hi - .045, hi)
    yf = plate(b, body, d, zs, (1.45, 1.72, 1.72, 1.60, 1.12), .016, "charcoal", w=body_w(body))
    yb = plate(b, body, d, zs, (1.35, 1.55, 1.55, 1.45, 1.10), .015, "charcoal", front=False, w=body_w(body))
    # Cintas laterais (cummerbund) em volta do tronco.
    g = A.fabric(body.torso.offset(d - .003))
    band = shell(g, lo + .012, lo + .095, .008)
    b.grid(band, lambda r, c: "olive_dark" if A.face_cols(c) in (1, 2, 3, 4) else None)
    line = shell(A.fabric(body.torso.offset(d + .004)), lo + .046, lo + .060, .005)
    b.grid(line, lambda r, c: "charcoal_dark" if A.face_cols(c) in (2, 3) else None)
    k = .86 if body.female else 1
    zp = lo + .068
    for i in (-1, 0, 1):
        x = i * .076 * k
        y = yf + (.004 if i else 0)
        w = body.torso_w(zp)
        b.add(tbox(.070 * k, .034, .067 * k, .028, .108), "dark", loc=(x, y - .012, zp), w=w)
        b.add(box(.073 * k, .038, .026), "olive_dark", loc=(x, y - .014, zp + .046), w=w)
        b.add(box(.014, .006, .040), "khaki", loc=(x, y - .034, zp + .030), w=w)
    b.add(box(.130 * k, .006, .036), "charcoal_dark", loc=(0, yf - .001, hi - .062), w="Chest")
    b.add(box(.070 * k, .006, .020), "khaki", loc=(0, yf - .004, hi - .062), w="Chest")
    for i in range(3):
        b.add(box(.200 * k, .006, .014), "olive_dark", loc=(0, yb + .001, lo + .060 + i * .044), w=body.torso_w(lo + .06 + i * .044))
    b.strap([Vector((s * .036, yb - y, hi + h)) for s, h, y in ((-1, -.030, .004), (-.8, -.010, -.012), (.8, -.010, -.012), (1, -.030, .004))],
            .016, .008, "black", side=(0, 0, 1), w="Chest")
    shoulder_straps(b, body, d + .002, .050, .013, "dark", hi - .030, hi - .030, col=1.25)


# --- Cintura ---------------------------------------------------------------
BELT = .030


def belt_z(body):
    return body.z["hip"] + (.040 if body.female else .062)


def waist_belt(b, body):
    zb = belt_z(body)
    g = A.fabric(body.torso.offset(BELT))
    b.grid(shell(g, zb - .020, zb + .020, .006), "brown_light")
    f = fabric_pt(body, zb, 0, BELT + .006)
    M = Matrix.Translation(f + Vector((0, -.003, 0)))
    for x in (-1, 1):
        b.add(box(.009, .010, .050), "brass", loc=(x * .024, 0, 0), parent=M, w="Hips")
        b.add(box(.057, .010, .009), "brass", loc=(0, 0, x * .021), parent=M, w="Hips")
    b.add(box(.034, .007, .006), "brass", loc=(.004, -.003, 0), parent=M, w="Hips")
    for col in (1.7, 10.3, 4.4, 7.6):
        on_torso(b, body, zb, col, BELT + .006, box(.014, .008, .047), "brown", lift=.001)


def waist_pouch(b, body):
    zb = belt_z(body) - .012
    M = on_torso(b, body, zb, 7.9, BELT + .004, box(.040, .014, .070), "olive_dark", lift=.004)
    b.add(tbox(.100, .052, .092, .044, .104), "khaki", loc=(0, -.034, -.022), parent=M, w="Hips")
    b.add(tbox(.105, .058, .098, .050, .034), "moss_dark", loc=(0, -.035, .024), parent=M, w="Hips")
    b.add(box(.020, .006, .052), "brown", loc=(0, -.064, -.004), parent=M, w="Hips")
    b.add(box(.026, .009, .018), "brass", loc=(0, -.065, -.020), parent=M, w="Hips")


def waist_holster(b, body):
    """Coldre na coxa direita, suspenso do cinto."""
    k, s = "R", -1
    leg = body.legs[k].offset(PANTS + .007)
    zt = body.z["hip"] - .150
    for h in (zt + .018, zt - .062):
        band = leg.cut(leg.t_at_z(h + .013), leg.t_at_z(h - .013))
        b.grid(Grid([body.legs[k].offset(PANTS + .001).at(leg.t_at_z(h + .013))[0], *band.pts,
                     body.legs[k].offset(PANTS + .001).at(leg.t_at_z(h - .013))[0]], [band.w[0], *band.w, band.w[-1]]), "black")
    side = leg.at(leg.t_at_z(zt))[0][2].copy()
    w = {"Thigh." + k: 1.0}
    M = Matrix.Translation(side + Vector((s * .012, -.004, 0))) @ Matrix.Rotation(math.radians(6), 4, "X")
    b.add(tbox(.020, .062, .024, .100, .150), "charcoal_dark", loc=(0, 0, -.030), parent=M, w=w)
    b.add(tbox(.030, .040, .034, .054, .120), "charcoal", loc=(s * .008, -.008, -.026), parent=M, w=w)
    b.add(box(.022, .038, .070), "gunmetal", loc=(s * .010, .020, .062), rot=(-24, 0, 0), parent=M, w=w)
    b.add(box(.040, .018, .052), "brown", loc=(s * .008, .004, .046), rot=(-10, 0, 0), parent=M, w=w)
    b.add(cyl(.006, .006, .006, 6), "brass", loc=(s * .031, .004, .050), rot=(0, 90, 0), parent=M, w=w)
    top = fabric_pt(body, belt_z(body) - .012, 9, BELT + .003)
    low = side + Vector((s * .016, 0, .030))
    b.strap([top, top.lerp(low, .5) + Vector((s * .006, 0, 0)), low], .034, .008, "black", side=(0, 1, 0),
            w=lambda p: A.blend({"Hips": 1.0}, w, A.smooth((top.z - p.z) / (top.z - low.z))))


# --- Pernas ----------------------------------------------------------------
def waistband(b, body, d, zw, mat):
    g = body.torso.offset(d + .002)
    band = g.cut(g.t_at_z(zw - .030), g.t_at_z(zw + .003))
    b.grid(band, mat)
    inner = body.torso.offset(.002).at(body.torso.t_at_z(zw + .003))
    b.grid(Grid([band.pts[-1], inner[0]], [band.w[-1], inner[1]]), mat)


def pants_jeans(b, body):
    zw = body.z["spine"] - (.030 if body.female else 0)
    A.trousers(b, body, PANTS, "blue_dark", zw, t1=9.7, cuff="denim_seam", folds=.003)
    waistband(b, body, PANTS, zw, "denim_seam")
    f = body.torso_pt(zw - .013, 0, PANTS + .003)
    b.add(cyl(.008, .008, .006, 6), "brass", loc=f, rot=(90, 0, 0), w="Hips")
    b.strap([body.torso_pt(zw - h, 0, PANTS + .001) for h in (.030, .065, .100)], .010, .005, "denim_seam", w="Hips", cap0=False)
    for col in (5.05, 6.95):
        on_torso_raw(b, body, body.z["hip"] - .064, col, PANTS, tbox(.060, .006, .070, .006, .074), "denim_seam")
    for col in (1.75, 10.25):
        b.strap([body.torso_pt(zw - .034, col - (.30 if col < 6 else -.30), PANTS + .001),
                 body.torso_pt(zw - .075, col + (.35 if col < 6 else -.35), PANTS + .001)], .009, .005, "denim_seam", w="Hips")


def on_torso_raw(b, body, z, col, d, geo, mat):
    p = body.torso_pt(z, col, d)
    hi, lo = body.torso_pt(z + .03, col, d), body.torso_pt(z - .03, col, d)
    x = (body.torso_pt(z, col + .35, d) - body.torso_pt(z, col - .35, d)).normalized()
    zz = (hi - lo).normalized()
    y = zz.cross(x).normalized()
    M = Matrix((y.cross(zz), y, zz)).transposed().to_4x4()
    M.translation = p
    b.add(geo, mat, parent=M, w="Hips")


def cargo_details(b, body, d, pocket, flap, pad, ribs, sides="LR"):
    """Bolsos laterais e joelheiras moldadas à perna."""
    for k, s in SIDES:
        if k not in sides:
            continue
        leg = body.legs[k].offset(d)
        zc = body.z["knee"] + .155
        p = leg.at(leg.t_at_z(zc))[0][2]
        w = {"Thigh." + k: 1.0}
        M = Matrix.Translation(p + Vector((s * .006, .004, 0))) @ Matrix.Rotation(s * -.07, 4, "Y")
        b.add(tbox(.022, .090, .018, .098, .112), pocket, parent=M, w=w)
        b.add(box(.026, .102, .028), flap, loc=(s * .001, 0, .050), parent=M, w=w)
        for y in () if b.tolerance else (-.028, .028):
            b.add(cyl(.005, .005, .006, 5), "gunmetal", loc=(s * .015, y, .046), rot=(0, 90, 0), parent=M, w=w)
        if pad:
            knee = body.legs[k].offset(d + .010)
            z = body.z["knee"]
            c = knee.cut(knee.t_at_z(z + .062), knee.t_at_z(z - .066))
            cols = [7, 0, 1]
            back = body.legs[k].offset(d - .002).cut(knee.t_at_z(z + .062), knee.t_at_z(z - .066))
            pts, ws = [], []
            for i, ring in enumerate(c.pts):
                f = i / (len(c.pts) - 1)
                bump = .010 * math.sin(math.pi * f)
                rim = [back.pts[i][j] for j in cols]
                pts.append(rim + [ring[j] + Vector((0, -bump, 0)) for j in cols[::-1]])
                # Meio peso em cada osso: a joelheira acompanha a rótula.
                ws.append(A.blend({"Shin." + k: 1.0}, {"Thigh." + k: 1.0}, .5 - (f - .5) * .5))
            b.grid(Grid(pts, ws), lambda r, c: ribs if r % 2 else pad, True, True)


def pants_police(b, body):
    zw = body.z["spine"] - (.030 if body.female else 0)
    A.trousers(b, body, PANTS, "charcoal", zw, t1=9.7, folds=.004)
    waistband(b, body, PANTS, zw, "charcoal_dark")
    cargo_details(b, body, PANTS, "charcoal_dark", "dark", "dark", "black")
    for k, s in SIDES:
        # Vivo lateral do uniforme.
        g = body.legs[k].offset(PANTS + .001)
        rows = range(1, 8)
        b.strap([g.pts[r][2] for r in rows], .012, .004, "blue_dark", side=(0, 1, 0),
                w=lambda p, g=g: g.w[min(range(len(g.pts)), key=lambda r: abs(g.pts[r][2].z - p.z))][2], cap0=False)


# --- Pés -------------------------------------------------------------------
def shoes_sneakers(b, body):
    A.add_shoes(b, body, "sneaker_canvas", "dirty_white", toe="offwhite", shaft=.108, d=PANTS + .006,
                laces="offwhite", shaft_mat="charcoal", flat=True)


def shoes_boots(b, body):
    A.add_shoes(b, body, "charcoal_dark", "black", toe="black", shaft=.262 if not body.female else .245, d=PANTS + .006,
                lugs=6, cuff="black", laces="gunmetal")
    for k, s in SIDES:
        g = body.legs[k].offset(PANTS + .008)
        for h in (.150, .180, .210):
            p = g.at(g.t_at_z(h))[0][0]
            b.add(box(.036, .008, .007), "gunmetal", loc=p, w="Shin." + k)


# --- Mochilas --------------------------------------------------------------
PACK = .043


def pack_frame(body, z, d=PACK):
    """Plano das costas onde a mochila encosta."""
    n = max(fabric_pt(body, z + h, c, d).y for h in (-.10, 0, .10) for c in (5, 6, 7))
    return Matrix.Translation((0, n, z))


def pack_straps(b, body, z_top, z_low, mat, half, width=.034):
    """Alças: saem do topo da mochila, passam o ombro e voltam por baixo do braço."""
    n = body.z["neck"]
    d = PACK
    yb = pack_frame(body, (z_top + z_low) / 2).translation.y
    for s in (1, -1):
        def pt(z, c, extra=0.0):
            return fabric_pt(body, z, c if s > 0 else 12 - c, d + extra)
        crest = pt(n - .070, 1.75).lerp(pt(n - .066, 4.6), .5)
        crest.z = n - .060 + d
        chest = body.z["chest"]
        pts = [Vector((s * half, yb + .012, z_top)), Vector((s * (half + .012), yb - .035, n - .074 + d)), crest,
               pt(n - .085, 1.85), pt(chest + .140, 2.02), pt(chest + .060, 2.35), pt(chest - .005, 3.0),
               pt(chest - .045, 4.0), Vector((s * half, yb + .010, z_low))]
        b.strap(pts, width, .017, mat, w=body_w(body))


def bag_small(b, body):
    k = .90 if body.female else 1
    z = body.z["chest"] + .075
    M = pack_frame(body, z)
    w, h = .235 * k, .270 * k
    rows = [[Vector(p) for p in ((-x, 0, zz), (-x * .86, y, zz), (0, y * 1.08, zz), (x * .86, y, zz), (x, 0, zz))]
            for zz, x, y in ((-h * .52, w * .42, .076), (-h * .40, w * .50, .098), (h * .20, w * .50, .096), (h * .42, w * .44, .080), (h * .52, w * .32, .050))]
    b.grid(Grid([[M @ p for p in r] for r in rows], [{"Chest": 1.0}] * 5), lambda r, c: "charcoal_dark" if r == 0 else "brown", True, True)
    b.add(tbox(w * .78, .036, w * .72, .030, h * .36), "brown_light", loc=(0, .110, -h * .18), parent=M)
    b.add(tbox(w * .84, .030, w * .76, .024, .034), "brown_light", loc=(0, .108, h * .06), parent=M)
    b.add(box(.030, .010, .020), "brass", loc=(0, .125, h * .03), parent=M)
    b.strap([M @ Vector(p) for p in ((-.034, .020, h * .50), (-.026, .022, h * .60), (.026, .022, h * .60), (.034, .020, h * .50))], .014, .008, "charcoal_dark", side=(0, 1, 0))
    pack_straps(b, body, z + h * .40, z - h * .42, "charcoal_dark", w * .34)


def rounded_pack(b, M, w, d, h, mats, taper=.88):
    """Corpo de mochila com cantos chanfrados. `mats` = (base, corpo, tampa)."""
    rows = []
    for zz, k, q in ((-.50, .90, .90), (-.44, 1, 1), (-.36, 1.01, 1.02), (.30, .97, .98), (.46, taper, .92), (.53, taper * .78, .66)):
        x, y = w / 2 * k, d * q
        rows.append([M @ Vector(p) for p in ((-x * .90, 0, zz * h), (-x, d * .16, zz * h), (-x, y * .74, zz * h), (-x * .74, y, zz * h),
                                             (x * .74, y, zz * h), (x, y * .74, zz * h), (x, d * .16, zz * h), (x * .90, 0, zz * h))])
    b.grid(Grid(rows, [{"Chest": 1.0}] * 6), lambda r, c: mats[0] if r < 2 else mats[1] if r < 3 else mats[2], True, True)


def bag_medium(b, body):
    k = .90 if body.female else 1
    z = body.z["chest"] + .070
    M = pack_frame(body, z)
    w, d, h = .290 * k, .150 * k, .380 * k
    rounded_pack(b, M, w, d, h, ("charcoal_dark", "moss", "olive_dark"))
    b.add(tbox(w * .74, .052, w * .68, .044, h * .42), "moss_dark", loc=(0, d + .020, -h * .16), parent=M)
    b.add(tbox(w * .78, .056, w * .70, .046, .030), "olive_dark", loc=(0, d + .021, h * .06), parent=M)
    for s in (-1, 1):
        b.strap([M @ Vector((s * w * .24, y, zz)) for y, zz in ((d + .050, -h * .40), (d + .052, -h * .02), (d + .010, h * .34), (d * .72, h * .53))],
                .022, .007, "brown")
        b.add(box(.030, .012, .022), "brass", loc=(s * w * .24, d + .054, -h * .06), parent=M)
        b.add(tbox(.040, d * .58, .034, d * .54, h * .38), "moss_dark", loc=(s * (w * .5 + .012), d * .48, -h * .20), parent=M)
        b.add(box(.044, d * .62, .022), "olive_dark", loc=(s * (w * .5 + .012), d * .48, h * .00), parent=M)
    pack_straps(b, body, z + h * .38, z - h * .40, "brown", w * .30)


def bag_large(b, body):
    k = .90 if body.female else 1
    z = body.z["chest"] + .090
    M = pack_frame(body, z)
    w, d, h = .330 * k, .190 * k, .500 * k
    rounded_pack(b, M, w, d, h, ("charcoal_dark", "olive", "olive_dark"), taper=.92)
    for s in (-1, 1):
        # Armação tubular entre as costas e o saco.
        b.seg(M @ Vector((s * w * .43, .000, -h * .56)), M @ Vector((s * w * .40, .000, h * .60)), .014, .014, "gunmetal")
        b.add(tbox(.058, d * .66, .050, d * .60, h * .46), "khaki", loc=(s * (w * .5 + .020), d * .50, -h * .16), parent=M)
        b.add(tbox(.062, d * .70, .054, d * .62, .034), "olive_dark", loc=(s * (w * .5 + .020), d * .50, h * .08), parent=M)
        b.strap([M @ Vector((s * w * .24, y, zz)) for y, zz in ((d + .066, -h * .42), (d + .068, -h * .06), (d + .046, h * .26), (d * .92, h * .47), (d * .55, h * .56))],
                .024, .008, "brown")
        b.add(box(.032, .014, .024), "brass", loc=(s * w * .24, d + .072, -h * .10), parent=M)
    b.seg(M @ Vector((-w * .43, .000, -h * .54)), M @ Vector((w * .43, .000, -h * .54)), .014, .014, "gunmetal")
    b.add(tbox(w * .80, .066, w * .74, .056, h * .34), "moss_dark", loc=(0, d + .028, -h * .22), parent=M)
    b.add(tbox(w * .84, .072, w * .76, .060, .034), "olive_dark", loc=(0, d + .029, -h * .03), parent=M)
    b.add(tbox(w * .66, .046, w * .60, .036, h * .24), "khaki", loc=(0, d + .016, h * .14), parent=M)
    # Colchonete enrolado, com a espiral visível nos topos.
    roll = M @ Matrix.Translation((0, d * .52, h * .53 + .052)) @ Matrix.Rotation(math.pi / 2, 4, "Y")
    b.add(cyl(.054, .054, w * 1.12, 10), "khaki", parent=roll)
    b.add(cyl(.036, .036, w * 1.14, 8), "brown_light", parent=roll)
    b.add(cyl(.016, .016, w * 1.15, 6), "khaki", parent=roll)
    for s in (-1, 1):
        b.add(tube(.059, .050, .020, 10), "brown", loc=(0, 0, s * w * .30), parent=roll)
    # Cantil no bolso lateral direito.
    c = M @ Matrix.Translation((-(w * .5 + .024), d * .50, h * .14))
    b.add(lathe([(0, -.060), (.028, -.058), (.030, .020), (.012, .036), (.012, .052), (0, .053)], 8), "enamel_blue", parent=c)
    pack_straps(b, body, z + h * .30, z - h * .40, "brown", w * .28, width=.040)


SLOTS = (body_head, body_torso, body_arms, body_legs, underwear, hair_default,
         head_beanie, head_cap, head_hat, face_sunglasses, face_mask,
         top_tshirt, top_jacket, top_coat, vest_rig, vest_armor,
         waist_belt, waist_pouch, waist_holster, pants_jeans, pants_police,
         shoes_sneakers, shoes_boots, bag_small, bag_medium, bag_large)
HEAD_SLOTS = {"body_head", "hair_default", "head_beanie", "head_cap", "head_hat", "face_sunglasses", "face_mask"}


def build(name):
    A.clear_scene()
    bpy.context.scene.render.fps = motion.FPS
    female = name == "survivor_female"
    body = A.Body(female=female, skin="skin_f" if female else "skin", shade="skin_f_shade" if female else "skin_shade")
    arm = A.build_armature(name, body)
    meshes, tris, soles = [], {}, {"L": [], "R": []}
    for slot in SLOTS:
        b = A.Rigged(slot.__name__, "Head" if slot.__name__ in HEAD_SLOTS else "Hips" if slot.__name__.startswith("waist") else "Chest")
        slot(b, body)
        meshes.append(b.finish(arm))
        tris[slot.__name__] = b.tris()
        if slot in (body_legs, shoes_boots, shoes_sneakers):
            for k, s in SIDES:
                soles[k] += [v for v in b.verts if v.z < .03 and v.x * s > 0]
    motion.animate(arm, body, name, soles)
    path = os.path.join(A.G.OUT, name + ".glb")
    A.export_glb(arm, meshes, path)
    base = sum(tris[s.__name__] for s in SLOTS[:6])
    print(f"[modular] {name} base={base} total={sum(tris.values())} {os.path.getsize(path)} B {tris}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for gender in ("male", "female"):
        if not argv or gender in argv or "survivor_" + gender in argv:
            build("survivor_" + gender)


if __name__ == "__main__":
    main()
