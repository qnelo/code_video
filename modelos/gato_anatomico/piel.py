"""Capa 5A — Fascia Real sobre Écorché y Malla Quad Hero Unificada (`piel.py`) para Blender 5.x.

Construye `Gato_Hero_Piel` directamente **encima del Esqueleto aprobado (Fase 1) y los 56 Músculos
aprobados (Fase 2)**, siguiendo estrictamente la metodología anatómica por capas:

1. **Medición directa del Écorché (`01_Esqueleto` + `02_Musculos`):**
   - Cada sección transversal del cuello, cruz, tórax, cintura lumbar y grupa se mide por rayos
     hacia adentro (*outermost-envelope raycast*) contra el BVHTree real de huesos y músculos +
     espesor de dermis/fascia felina (`+2,8 mm`).
   - La escápula y el húmero superior permanecen **integrados y al ras** dentro de la pared lateral
     del pecho (tal como en el Écorché real y en *Felis catus*), eliminando cualquier bulto lateral
     de hombro artificial.
2. **Acoples ventro-laterales anatómicos de extremidades (0 costuras, 0 torsión):**
   - Las patas delanteras nacen desde la cara **ventro-lateral del pecho** (altura del codo/axila,
     `i = 11..16`), cayendo rectas y limpias bajo el pecho con un surco esternal en V suave.
   - Las patas traseras nacen desde la cara **ventro-lateral del flanco/grupa** (`i = 10..15`),
     fluyendo desde glúteos y cuádriceps hacia rodilla, gastrocnemio, tendón de Aquiles y calcáneo.
3. **Envoltura real por rayos sobre el Écorché (`_envolver_sobre_ecorche`):**
   - Después de aplicar Mirror + Subsurf Nivel 1, toda la malla corporal (cuello, tronco, hombros,
     muslos, antebrazos y pantorrillas) se envuelve sobre la envolvente externa real de
     `01_Esqueleto + 02_Musculos` + fascia (`+2,8 mm`), preservando intactos el rostro Gate 3,
     los 4 dedos con almohadillas 3D y la cola.
4. **Topología 100 % quad manifold** + atributo suave `pad_mask` + atlas `UVMap_Pelo` disjunto.
"""
from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import anatomia as A
from . import cabeza as C

N_SEG_TRONCO = C.N_SEG_CAB  # 20 segmentos en media sección -> empalme 1:1 sin costura con Gate 3!
ESPESOR_FASCIA = 0.0028     # 2,8 mm de dermis + fascia subcutánea felina sobre el Écorché real


def _suave(a: float, b: float, x: float) -> float:
    denom = b - a
    if abs(denom) < 1e-9:
        return 0.0
    t = min(1.0, max(0.0, (x - a) / denom))
    return t * t * (3.0 - 2.0 * t)


def _marco_tang(tang: Vector) -> tuple[Vector, Vector, Vector]:
    fwd = tang.normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = fwd.cross(right)
    if up.length < 1e-6:
        up = Vector((0.0, 0.0, 1.0))
    else:
        up.normalize()
    return right, fwd, up


def _superelipse_tronco(theta: float, rx: float, rz_top: float, rz_bot: float,
                        exp_t: float = 2.0, exp_b: float = 2.0,
                        keel: float = 0.0) -> tuple[float, float]:
    """Media sección transversal base del tronco (+X, theta en [0=dorso .. pi=vientre])."""
    s = math.sin(theta)
    c = math.cos(theta)
    if c >= 0.0:
        rz, p = rz_top, exp_t
        dz = rz * (c ** (2.0 / p)) if c > 0.0 else 0.0
    else:
        rz, p = rz_bot, exp_b
        dz = -rz * ((-c) ** (2.0 / p))
    x = rx * (s ** (2.0 / p)) if s > 0.0 else 0.0
    if keel != 0.0 and c < -0.1:
        t_v = min(1.0, (-c - 0.1) / 0.9)
        x *= 1.0 - keel * (t_v ** 1.35)
    return x, dz


def _abrir_parche(bm: bmesh.types.BMesh, anillos: list, s_ini: int, s_fin: int,
                  i_ini: int, i_fin: int) -> list:
    """Borra caras en un rectángulo de anillos del tronco y devuelve su loop de borde cerrado."""
    borrar = set()
    for s in range(s_ini, s_fin):
        r0, r1 = anillos[s], anillos[s + 1]
        for i in range(i_ini, i_fin):
            f = bm.faces.get((r1[i], r1[i + 1], r0[i + 1], r0[i])) or bm.faces.get(
                (r0[i], r0[i + 1], r1[i + 1], r1[i])
            )
            if f is not None:
                borrar.add(f)
    bmesh.ops.delete(bm, geom=list(borrar), context="FACES_ONLY")

    loop = []
    for i in range(i_ini, i_fin + 1):
        loop.append(anillos[s_ini][i])
    for s in range(s_ini + 1, s_fin + 1):
        loop.append(anillos[s][i_fin])
    for i in range(i_fin - 1, i_ini - 1, -1):
        loop.append(anillos[s_fin][i])
    for s in range(s_fin - 1, s_ini, -1):
        loop.append(anillos[s][i_ini])
    return loop


# ================================================================================================
# 0. CONSTRUCCIÓN DE BVHTREES DEL ÉCORCHÉ REAL (FASE 1 ESQUELETO + FASE 2 56 MÚSCULOS)
# ================================================================================================
def _construir_bvhs_ecorche(objs_ecorche: list[bpy.types.Object]) -> tuple[BVHTree | None, BVHTree | None]:
    """Construye dos BVHTrees limpios del Écorché aprobado en reposo:

    - `bvh_tronco`: huesos y músculos del cuerpo superior (`z >= 0.130` o `|x| <= 0.022`) para
      medir y envolver cuello, hombros/escápulas, tórax, cintura y grupa sin que los rayos
      enganchen por error los antebrazos o pantorrillas inferiores.
    - `bvh_todo`: todo el Écorché corporal + extremidades (excluyendo cráneo/mandíbula/dientes/
      ojos/orejas/cola/dedos) para envolver brazos, antebrazos, muslos y pantorrillas.
    """
    if not objs_ecorche:
        return None, None

    v_all, p_all = [], []
    v_tr, p_tr = [], []
    off_all = 0
    off_tr = 0

    for obj in objs_ecorche:
        if obj.type != "MESH":
            continue
        nom = obj.name.lower()
        if any(k in nom for k in ("craneo", "mandibula", "diente", "ojo", "oreja", "cartilago", "dedo", "garra")):
            continue
        mw = obj.matrix_world
        mesh = obj.data
        wverts = [mw @ v.co for v in mesh.vertices]

        v_all.extend(wverts)
        for poly in mesh.polygons:
            p_all.append(tuple(vi + off_all for vi in poly.vertices))
        off_all += len(wverts)

        # Filtrar caras pertenecientes al tronco/cinturas (excluye porciones bajas de antebrazo/pantorrilla)
        mapa_tr: dict[int, int] = {}
        for poly in mesh.polygons:
            c = sum((wverts[vi] for vi in poly.vertices), Vector()) / len(poly.vertices)
            # Incluir todo lo que esté sobre el nivel del codo/rodilla o cerca del esternón/vientre
            if c.z >= 0.134 or abs(c.x) <= 0.020:
                idxs = []
                for vi in poly.vertices:
                    ni = mapa_tr.get(vi)
                    if ni is None:
                        ni = off_tr
                        off_tr += 1
                        mapa_tr[vi] = ni
                        v_tr.append(wverts[vi])
                    idxs.append(ni)
                p_tr.append(tuple(idxs))

    bvh_all = BVHTree.FromPolygons(v_all, p_all) if p_all else None
    bvh_tr = BVHTree.FromPolygons(v_tr, p_tr) if p_tr else None
    return bvh_tr, bvh_all


def _rayo_envolvente_externa(bvh: BVHTree, centro: Vector, dir_out: Vector,
                             r_min: float, r_max: float,
                             eje_perp: Vector | None = None) -> float | None:
    """Lanza un micro-abanico de rayos desde afuera hacia `centro` y devuelve el radio más externo."""
    d = dir_out.normalized()
    # Base ortogonal pequeña para evitar caer justo en una rendija de 1 mm entre costillas o músculos
    if eje_perp is None or abs(eje_perp.dot(d)) > 0.95:
        ref = Vector((0.0, 1.0, 0.0)) if abs(d.y) < 0.9 else Vector((0.0, 0.0, 1.0))
        u1 = d.cross(ref).normalized()
    else:
        u1 = (eje_perp - d * eje_perp.dot(d)).normalized()
    u2 = d.cross(u1).normalized()

    dist_ini = r_max + 0.06
    r_hits = []
    offsets = (
        (0.0, 0.0),
        (0.0045, 0.0), (-0.0045, 0.0),
        (0.0, 0.0035), (0.0, -0.0035),
    )
    for du1, du2 in offsets:
        orig = centro + d * dist_ini + u1 * du1 + u2 * du2
        loc, _, _, _ = bvh.ray_cast(orig, -d, dist_ini + 0.01)
        if loc is not None:
            r_val = (loc - centro).dot(d)
            if r_min <= r_val <= r_max:
                r_hits.append(r_val)
    if not r_hits:
        return None
    r_hits.sort()
    # Tomar el percentil alto (casi el máximo) para abrazar el relieve muscular real sin picos aislados
    return r_hits[-1] if len(r_hits) <= 2 else r_hits[-2]


# ================================================================================================
# 1. CONSTRUCCIÓN DEL TRONCO + COLA (CALIBRADO DIRECTO SOBRE EL ÉCORCHÉ REAL!)
# ================================================================================================
def _construir_tronco_y_cola(bm: bmesh.types.BMesh, anillo_cuello_cabeza: list,
                             bvh_tronco: BVHTree | None = None,
                             capa_cola=None) -> tuple[list, dict]:
    """Construye cuello + tórax/hombros al ras + cintura felina + grupa + cola de 18 segmentos."""
    # Estaciones base medidas directamente del Écorché real (`01_Esqueleto + 02_Musculos` + 2,8 mm fascia)
    # (nombre, centro, tang_hacia_cabeza, rx, rz_top, rz_bot, exp_t, exp_b, keel)
    secciones = [
        ("neck_mid",      Vector((0.0, -0.174, 0.242)), Vector((0.0, -0.58,  0.81)), 0.0372, 0.0375, 0.0375, 2.02, 2.00, 0.04),
        ("neck_low",      Vector((0.0, -0.158, 0.218)), Vector((0.0, -0.80,  0.60)), 0.0425, 0.0420, 0.0435, 2.04, 1.98, 0.06),
        ("chest_front",   Vector((0.0, -0.140, 0.204)), Vector((0.0, -0.97,  0.24)), 0.0488, 0.0485, 0.0485, 2.06, 1.92, 0.14),
        ("chest_sh_mid",  Vector((0.0, -0.112, 0.202)), Vector((0.0, -1.00,  0.04)), 0.0495, 0.0550, 0.0545, 2.04, 1.90, 0.16),
        ("chest_sh_bk",   Vector((0.0, -0.078, 0.199)), Vector((0.0, -1.00,  0.00)), 0.0498, 0.0530, 0.0565, 2.02, 1.90, 0.16),
        ("rib_mid",       Vector((0.0, -0.042, 0.199)), Vector((0.0, -1.00, -0.02)), 0.0490, 0.0540, 0.0575, 2.02, 1.92, 0.13),
        ("rib_back",      Vector((0.0, -0.005, 0.205)), Vector((0.0, -1.00, -0.04)), 0.0470, 0.0550, 0.0550, 2.02, 1.94, 0.09),
        ("waist_1",       Vector((0.0,  0.032, 0.212)), Vector((0.0, -1.00, -0.03)), 0.0432, 0.0535, 0.0530, 2.04, 1.96, 0.06),
        ("waist_2",       Vector((0.0,  0.070, 0.218)), Vector((0.0, -1.00,  0.00)), 0.0422, 0.0525, 0.0505, 2.05, 1.96, 0.04),
        ("hip_front",     Vector((0.0,  0.106, 0.220)), Vector((0.0, -1.00,  0.04)), 0.0480, 0.0455, 0.0465, 2.06, 1.96, 0.05),
        ("hip_mid",       Vector((0.0,  0.140, 0.220)), Vector((0.0, -0.99,  0.10)), 0.0485, 0.0445, 0.0445, 2.08, 1.96, 0.07),
        ("hip_back",      Vector((0.0,  0.172, 0.220)), Vector((0.0, -0.96,  0.22)), 0.0455, 0.0380, 0.0390, 2.06, 1.96, 0.07),
        ("rump_1",        Vector((0.0,  0.185, 0.228)), Vector((0.0, -0.94,  0.34)), 0.0415, 0.0285, 0.0345, 2.02, 1.98, 0.05),
    ]

    anillos = [anillo_cuello_cabeza]
    idx = {"neck_base": 0}
    for nombre, centro, tang, rx, rzt, rzb, et, eb, keel in secciones:
        right, fwd, up = _marco_tang(tang)
        # Muestrear primero la forma base + rayos al Écorché real para que la malla ya nazca ceñida!
        pts_ring: list[Vector] = []
        for i in range(N_SEG_TRONCO + 1):
            theta = math.pi * (i / N_SEG_TRONCO)
            x, dz = _superelipse_tronco(theta, rx, rzt, rzb, et, eb, keel)
            if i == 0 or i == N_SEG_TRONCO:
                x = 0.0
            p_base = centro + right * x + up * dz
            if bvh_tronco is not None and nombre not in ("rump_1",):
                d_rad = p_base - centro
                r_base = d_rad.length
                if r_base > 1e-5:
                    r_hit = _rayo_envolvente_externa(
                        bvh_tronco, centro, d_rad / r_base,
                        r_min=r_base * 0.55, r_max=r_base * 1.38, eje_perp=fwd,
                    )
                    if r_hit is not None:
                        r_obj = r_hit + ESPESOR_FASCIA
                        # En la línea media ventral (`i >= 18`) y vientre blando, no colapsar en la línea alba
                        if i >= 17 and centro.y > -0.02 and centro.y < 0.13:
                            r_obj = max(r_obj, r_base * 0.94)
                        else:
                            r_obj = max(r_base * 0.78, min(r_base * 1.24, r_obj))
                        # Mezcla 65 % Écorché real + 35 % sección suave para una topología limpia pre-Subd
                        r_final = r_base * 0.35 + r_obj * 0.65
                        p_base = centro + (d_rad / r_base) * r_final
                        if i == 0 or i == N_SEG_TRONCO:
                            p_base.x = 0.0
            pts_ring.append(p_base)

        # Suavizado circunferencial 1D de 2 pasadas para mantener espaciado quad impecable
        for _ in range(2):
            sm = [pts_ring[0].copy()]
            for i in range(1, N_SEG_TRONCO):
                sm.append(pts_ring[i] * 0.55 + (pts_ring[i - 1] + pts_ring[i + 1]) * 0.225)
            sm.append(pts_ring[-1].copy())
            sm[0].x = 0.0
            sm[-1].x = 0.0
            pts_ring = sm

        ring = [bm.verts.new(p) for p in pts_ring]
        idx[nombre] = len(anillos)
        anillos.append(ring)

    # Conectar anillos del tronco (el anillo 0 es `neck_base` de Gate 3 -> 0 costura!)
    for s in range(len(anillos) - 1):
        r_cran, r_caud = anillos[s], anillos[s + 1]
        for i in range(N_SEG_TRONCO):
            bm.faces.new((r_caud[i], r_caud[i + 1], r_cran[i + 1], r_cran[i]))

    # Grupa redondeada + cola de 18 vértebras caudales:
    # `capa_cola` en hip_back/rump_1 se limita a la raíz central (`|x| < 26 mm`) para que las nalgas
    # laterales (`m_biceps_femoris` en isquion `x = ±30 mm`) sigan 100 % a `pelvis` cuando la cola gira!
    cola_pts = A.VERTEBRAS_CAUDALES
    r_prev = anillos[-2]
    r_last = anillos[-1]
    if capa_cola is not None:
        for v_p in r_prev:
            w_cent = _suave(0.028, 0.012, abs(v_p.co.x))
            v_p[capa_cola] = 0.22 * w_cent
        for v_r in r_last:
            w_cent = _suave(0.030, 0.014, abs(v_r.co.x))
            v_r[capa_cola] = 0.54 * w_cent
    # Caída continua monótona de la grupa (hip_back -> rump_1 -> anillo_nalga -> p0 -> cola_k1..k2: 0 aleta ni resalto, 0 tail_01 expuesto!)
    for i in range(5):
        r_prev[i].co.z += 0.0045 * _suave(5.0, 0.0, float(i))
        r_last[i].co.z += 0.0088 * _suave(5.0, 0.0, float(i))
    p0 = cola_pts[0] + Vector((0.0, 0.032, 0.0205))  # y = 0.200 > rump_1 (0.185), holgura limpia sobre tail_01
    t0 = (cola_pts[1] - cola_pts[0]).normalized()
    right_c, _, up_c = _marco_tang(-t0)

    anillo_cola_20 = []
    for i in range(N_SEG_TRONCO + 1):
        theta = math.pi * (i / N_SEG_TRONCO)
        r_c = 0.0242
        p_c = p0 + right_c * (r_c * math.sin(theta)) + up_c * (r_c * math.cos(theta))
        if i == 0 or i == N_SEG_TRONCO:
            p_c.x = 0.0
        v_c = bm.verts.new(p_c)
        if capa_cola is not None:
            v_c[capa_cola] = 0.95
        anillo_cola_20.append(v_c)

    anillo_nalga = []
    for i in range(N_SEG_TRONCO + 1):
        pm = r_last[i].co.lerp(anillo_cola_20[i].co, 0.50)
        t_nalga = _suave(8.0, 16.0, float(i))
        t_dors = _suave(6.0, 0.0, float(i))
        pm += Vector((0.0, 0.005 * t_nalga, -0.002 * t_nalga + 0.0110 * t_dors))
        if i == 0 or i == N_SEG_TRONCO:
            pm.x = 0.0
        v_n = bm.verts.new(pm)
        if capa_cola is not None:
            w_cent_n = _suave(0.032, 0.016, abs(pm.x))
            v_n[capa_cola] = 0.78 * w_cent_n
        anillo_nalga.append(v_n)

    for i in range(N_SEG_TRONCO):
        bm.faces.new((anillo_nalga[i], anillo_nalga[i + 1], r_last[i + 1], r_last[i]))
    for i in range(N_SEG_TRONCO):
        bm.faces.new((anillo_cola_20[i], anillo_cola_20[i + 1], anillo_nalga[i + 1], anillo_nalga[i]))

    # Construir polilínea estrictamente monótona desde p0 hacia la punta de la cola (sin pliegue hacia atrás ni escalón!)
    cola_monotona = [p0] + [pt.copy() for pt in cola_pts if pt.y > p0.y + 0.012]
    if len(cola_monotona) >= 3:
        cola_monotona[1].z += 0.0110
        cola_monotona[2].z += 0.0055
    if len(cola_monotona) < 2:
        cola_monotona = [p0, cola_pts[-1]]
    prev_ring = anillo_cola_20
    n_pasos_cola = 15
    for k in range(1, n_pasos_cola + 1):
        u = k / n_pasos_cola
        idx_f = u * (len(cola_monotona) - 1)
        j0 = min(len(cola_monotona) - 2, int(idx_f))
        frac = idx_f - j0
        pc = cola_monotona[j0].lerp(cola_monotona[j0 + 1], frac)
        if j0 < len(cola_monotona) - 2:
            tang = (cola_monotona[j0 + 2] - cola_monotona[j0]).normalized()
        else:
            tang = (cola_monotona[-1] - cola_monotona[-2]).normalized()
        rc_r, _, uc_r = _marco_tang(-tang)
        rad = 0.0200 * (1.0 - 0.52 * (u ** 0.85))
        ring = []
        for i in range(N_SEG_TRONCO + 1):
            theta = math.pi * (i / N_SEG_TRONCO)
            pt = pc + rc_r * (rad * math.sin(theta)) + uc_r * (rad * math.cos(theta))
            if i == 0 or i == N_SEG_TRONCO:
                pt.x = 0.0
            vt_c = bm.verts.new(pt)
            if capa_cola is not None:
                vt_c[capa_cola] = 1.0
            ring.append(vt_c)
        for i in range(N_SEG_TRONCO):
            bm.faces.new((ring[i], ring[i + 1], prev_ring[i + 1], prev_ring[i]))
        prev_ring = ring

    tang_end = (cola_pts[-1] - cola_pts[-2]).normalized()
    punta_cola = cola_pts[-1] + tang_end * 0.0085
    inner_t = []
    for i, v in enumerate(prev_ring):
        pt = v.co.lerp(punta_cola, 0.56) + tang_end * 0.0025
        if i == 0 or i == N_SEG_TRONCO:
            pt.x = 0.0
        vi_t = bm.verts.new(pt)
        if capa_cola is not None:
            vi_t[capa_cola] = 1.0
        inner_t.append(vi_t)
    for i in range(N_SEG_TRONCO):
        bm.faces.new((inner_t[i], inner_t[i + 1], prev_ring[i + 1], prev_ring[i]))
    v_tip = bm.verts.new(punta_cola)
    if capa_cola is not None:
        v_tip[capa_cola] = 1.0
    for i in range(0, N_SEG_TRONCO, 2):
        bm.faces.new((inner_t[i + 2], inner_t[i + 1], inner_t[i], v_tip))

    # Escultura mínima de bolsa primordial felina (justo delante de las patas traseras)
    for ring in anillos[1:]:
        for v in ring:
            p = v.co
            en_med = abs(p.x) < 1e-5
            w_pouch = C._gauss(Vector((abs(p.x), p.y, p.z)), Vector((0.010, 0.068, 0.165)), 0.020, 0.038, 0.018)
            if w_pouch > 0.02 and p.z < 0.180:
                p.z -= 0.0055 * w_pouch
            if en_med:
                p.x = 0.0

    return anillos, idx


# ================================================================================================
# 2. EXTREMIDADES VENTRO-LATERALES (AL RAS DEL ÉCORCHÉ, SIN HOMBROS ABULTADOS NI TORSIÓN)
# ================================================================================================
def _marco_pata(eje: Vector) -> tuple[Vector, Vector]:
    """Marco ortonormal continuo sin giros de 180° para extremidad izquierda (+X)."""
    e = eje.normalized()
    lat_ref = Vector((1.0, 0.0, 0.0))
    u_lat = (lat_ref - e * lat_ref.dot(e)).normalized()
    if u_lat.x < 0.0:
        u_lat = -u_lat
    u_fwd = e.cross(u_lat).normalized()
    return u_fwd, u_lat


def _ordenar_loop_ventrolateral(anillos: list, s_ini: int, s_fin: int,
                                i_ini: int, i_fin: int, loop: list) -> tuple[list, list[float]]:
    """Calcula los ángulos del loop ventro-lateral en el plano tangente exacto del parche (0° torsión!).

    Emparejamiento 1:1 con `_marco_pata`:
      - Borde craneal (`s = s_ini`, `-Y`)       -> Frente de la pata (`+u_fwd`, ang = 0)
      - Borde supero-lateral (`i = i_ini`)      -> Cara exterior/lateral (`+u_lat`, ang = +pi/2)
      - Borde caudal (`s = s_fin`, `+Y`)        -> Cara posterior (`-u_fwd`, ang = ±pi)
      - Borde ventro-medial (`i = i_fin`)       -> Cara interior/axila/ingle (`-u_lat`, ang = -pi/2)
    """
    n = len(loop)
    ctr = sum((v.co for v in loop), Vector()) / max(1, n)

    # Ejes tangentes reales del parche (invariantes a la inclinación ventro-lateral!)
    i_mid = (i_ini + i_fin) // 2
    s_mid = (s_ini + s_fin) // 2
    t_fwd = (anillos[s_ini][i_mid].co - anillos[s_fin][i_mid].co).normalized()
    t_lat = (anillos[s_mid][i_ini].co - anillos[s_mid][i_fin].co)
    t_lat = (t_lat - t_fwd * t_lat.dot(t_fwd)).normalized()

    angs = []
    for v in loop:
        d = v.co - ctr
        angs.append(math.atan2(d.dot(t_lat), d.dot(t_fwd)))
    return loop, angs


def _ajustar_anillo_pata_a_ecorche(ring_pts: list[Vector], ctr: Vector,
                                   bvh_todo: BVHTree | None, eje: Vector,
                                   peso_eco: float = 0.55) -> list[Vector]:
    """Envuelve un anillo de extremidad contra los huesos/músculos reales alrededor de `ctr`."""
    if bvh_todo is None or peso_eco <= 0.0:
        return ring_pts
    n = len(ring_pts)
    ajustados = []
    for p in ring_pts:
        d = p - ctr
        r_base = d.length
        if r_base < 1e-5:
            ajustados.append(p)
            continue
        dir_r = d / r_base
        # En la cara medial (`dir_r.x < -0.5`) limitar `r_max` para no enganchar el pecho o la otra pata!
        r_lim = min(r_base * 1.35, max(0.010, ctr.x - 0.008)) if dir_r.x < -0.35 else r_base * 1.45
        r_hit = _rayo_envolvente_externa(
            bvh_todo, ctr, dir_r,
            r_min=r_base * 0.55, r_max=r_lim, eje_perp=eje,
        )
        if r_hit is not None:
            r_obj = max(r_base * 0.78, min(r_base * 1.28, r_hit + ESPESOR_FASCIA))
            r_fin = r_base * (1.0 - peso_eco) + r_obj * peso_eco
            ajustados.append(ctr + dir_r * r_fin)
        else:
            ajustados.append(p)

    # Suavizado circular leve para evitar aristas quebradas
    sm = []
    for k in range(n):
        sm.append(ajustados[k] * 0.60 + (ajustados[(k - 1) % n] + ajustados[(k + 1) % n]) * 0.20)
    return sm


def _construir_pata_delantera(bm: bmesh.types.BMesh, anillos: list, idx: dict,
                              bvh_todo: BVHTree | None = None, capa_del=None):
    """Extremidad delantera izquierda (+X) nacida del parche VENTRO-LATERAL del pecho (`i=11..16`).

    La escápula y el hombro quedan 100 % integrados y al ras en el pecho (sin bultos laterales);
    el brazo/codo emerge limpiamente por debajo-afuera hacia el antebrazo, carpo y 4 dedos!
    """
    P = A.PATA_DEL_L
    # Parche ventro-lateral exacto sobre todo el húmero (`neck_low` y=-0.158 .. `chest_sh_bk` y=-0.078)
    # y `i = 10..15` (90°..135°): 3 + 5 + 3 + 5 = 16 vértices con amplia holgura en la axila!
    s_ini, s_fin = idx["neck_low"], idx["chest_sh_bk"]
    i_ini, i_fin = 10, 15
    loop = _abrir_parche(bm, anillos, s_ini, s_fin, i_ini, i_fin)
    if capa_del is not None:
        for v in loop:
            v[capa_del] = 0.40
    n = len(loop)  # 16 vértices

    sh = P["shoulder"]
    el = P["elbow"]
    ca = P["carpus"]
    pb = P["paw_ball"]
    tt = P["toe_tip"]

    loop, angs = _ordenar_loop_ventrolateral(anillos, s_ini, s_fin, i_ini, i_fin, loop)

    e_hum = (el - sh).normalized()
    e_fa = (ca - el).normalized()
    e_mc = (pb - ca).normalized()
    e_toe = (tt - pb).normalized()

    # Nota clave: ZERO desplazamiento artificial +X (`+0.008`)! Cada anillo sigue el eje óseo real
    # (`x = 0.032 -> 0.031 -> 0.029 -> 0.027`) quedando completamente al ras con el pecho (x_max = 0.047)!
    estaciones = [
        # Collar ventro-lateral paralelo al parche del pecho (0 aristas aplastadas, holgura limpia sin tocar costillas!)
        (sh.lerp(el, 0.76) + Vector((-0.002, -0.008, -0.002)), Vector((0.0,  0.14, -0.99)).normalized(), 0.026, 0.0215, 0.0152, 0.0140, "brazo",     0.40),
        (sh.lerp(el, 0.90) + Vector((-0.001, -0.002,  0.000)), Vector((0.0,  0.04, -1.00)).normalized(), 0.0205, 0.0210, 0.0142, 0.0134, "codo_sup",  0.50),
        # Codo (olécranon saliente atrás + articulación limpia)
        (el + Vector((0.0, 0.002, 0.000)),                    e_hum.lerp(e_fa, 0.62), 0.0176, 0.0215, 0.0138, 0.0130, "olecranon", 0.55),
        (el.lerp(ca, 0.18),                                   e_fa,                   0.0158, 0.0195, 0.0134, 0.0128, "codo_inf",  0.55),
        # Antebrazo atlético felino (proporción robusta real + holgura lateral/posterior para extensores y flexores!)
        (el.lerp(ca, 0.40),                                   e_fa,                   0.0152, 0.0184, 0.0146, 0.0132, "antebrazo", 0.55),
        (el.lerp(ca, 0.64),                                   e_fa,                   0.0144, 0.0172, 0.0154, 0.0134, "antebrazo", 0.55),
        (el.lerp(ca, 0.84),                                   e_fa,                   0.0136, 0.0160, 0.0134, 0.0128, "antebrazo", 0.50),
        # Carpo + almohadilla carpiana + metacarpo (ejes paralelos bisectores + holgura medial para espolón/metacarpo!)
        (ca + Vector((0.0, 0.0, 0.008)),                      (e_fa + e_mc).normalized(), 0.0158, 0.0200, 0.0154, 0.0205, "carpo_sup", 0.40),
        (ca + Vector((0.0, 0.0, -0.004)),                     (e_fa + e_mc).normalized(), 0.0160, 0.0230, 0.0156, 0.0232, "carpo_pad", 0.35),
        (ca.lerp(pb, 0.46),                                   e_mc,                       0.0162, 0.0245, 0.0158, 0.0270, "metacarpo", 0.00),
        # Pata delantera compacta + 4 dedos apoyados en Z = 0.0
        (pb + Vector((0.0, 0.001, 0.002)),                    e_mc.lerp(e_toe, 0.52),     0.0152, 0.0205, 0.0158, 0.0248, "pata_base", 0.00),
        (pb.lerp(tt, 0.50) + Vector((0.0, 0.0, 0.0015)),      e_toe,                  0.0114, 0.0094, 0.0162, 0.0162, "dedos_mid", 0.00),
        (tt + Vector((0.0, 0.002, 0.0020)),                   e_toe,                  0.0080, 0.0068, 0.0142, 0.0142, "dedos_tip", 0.00),
    ]

    prev = loop
    for ctr, eje, rf, rb, rl, rm, tag, peso_eco in estaciones:
        u_fwd, u_lat = _marco_pata(eje)
        pts = []
        for ang in angs:
            ca_a, sa_a = math.cos(ang), math.sin(ang)
            r_y = rf if ca_a >= 0.0 else rb
            r_x = rl if sa_a >= 0.0 else rm
            p = ctr + u_fwd * (r_y * ca_a) + u_lat * (r_x * sa_a)

            if tag == "olecranon" and ca_a < -0.55:
                p += u_fwd * (0.0040 * ca_a)
            if tag == "carpo_pad" and ca_a < -0.60:
                p += u_fwd * (0.0026 * ca_a)
            if tag == "metacarpo" and sa_a < -0.65 and ca_a > -0.2:
                p += u_lat * (-0.0022 * (-sa_a - 0.65) / 0.35)
            if tag in ("pata_base", "dedos_mid", "dedos_tip"):
                if tag in ("dedos_mid", "dedos_tip"):
                    frac_lat = abs(sa_a)
                    p.y += 0.0040 * (frac_lat ** 1.7)
                    if ca_a > -0.45:
                        lob = max(math.exp(-0.5 * ((sa_a - c_d) / 0.15) ** 2) for c_d in (-0.76, -0.26, 0.26, 0.76))
                        surco = 1.0 - lob
                        p.y -= 0.0030 * lob - 0.0017 * surco
                        p.z += 0.0020 * lob - 0.0011 * surco
                if p.z < 0.0014:
                    p.z = 0.0012
            pts.append(p)

        if peso_eco > 0.0:
            pts = _ajustar_anillo_pata_a_ecorche(pts, ctr, bvh_todo, eje, peso_eco=peso_eco)

        ring = []
        for p in pts:
            v_r = bm.verts.new(p)
            if capa_del is not None:
                v_r[capa_del] = 0.80 if tag == "brazo" else 1.0
            ring.append(v_r)
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((prev[k], prev[k2], ring[k2], ring[k]))
        prev = ring

    p_fin = tt + Vector((0.0, -0.0035, 0.0015))
    inner = []
    for v in prev:
        q = v.co.lerp(p_fin, 0.52)
        q.z = max(0.0012, q.z)
        vi_p = bm.verts.new(q)
        if capa_del is not None:
            vi_p[capa_del] = 1.0
        inner.append(vi_p)
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((prev[k], prev[k2], inner[k2], inner[k]))
    v_c = bm.verts.new(Vector((p_fin.x, p_fin.y, max(0.0025, p_fin.z))))
    if capa_del is not None:
        v_c[capa_del] = 1.0
    for k in range(0, n, 2):
        bm.faces.new((inner[k], inner[(k + 1) % n], inner[(k + 2) % n], v_c))


def _construir_pata_trasera(bm: bmesh.types.BMesh, anillos: list, idx: dict,
                            bvh_todo: BVHTree | None = None, capa_tras=None):
    """Extremidad trasera izquierda (+X) nacida del parche VENTRO-LATERAL de la grupa (`i=10..15`).

    La pelvis y glúteos forman un contorno continuo con el muslo (sin escalón lateral), fluyendo
    suavemente a la rodilla (rótula), gastrocnemio, tendón de Aquiles, calcáneo y 4 dedos!
    """
    H = A.PATA_TRAS_L
    # Parche 3 x 5 ventro-lateral en el flanco/grupa (`waist_2 .. hip_back`, `i = 10..15` -> 16 vértices!)
    s_ini, s_fin = idx["waist_2"], idx["hip_back"]
    i_ini, i_fin = 10, 15
    loop = _abrir_parche(bm, anillos, s_ini, s_fin, i_ini, i_fin)
    if capa_tras is not None:
        for v in loop:
            v[capa_tras] = 0.40
    n = len(loop)  # 16 vértices

    hip = H["hip"]
    kn = H["knee"]
    hk = H["hock"]
    pb = H["paw_ball"]
    tt = H["toe_tip"]

    loop, angs = _ordenar_loop_ventrolateral(anillos, s_ini, s_fin, i_ini, i_fin, loop)

    e_fem = (kn - hip).normalized()
    e_tib = (hk - kn).normalized()
    e_mt = (pb - hk).normalized()
    e_toe = (tt - pb).normalized()

    # ZERO desplazamiento +X artificial y Z ESTRICTAMENTE DECRECIENTE tanto adelante como atrás!
    # Nota geométrica clave: `e_tib` se inclina 50° atrás (+Y), por lo que en el muslo/rodilla
    # mantenemos anillos casi horizontales (eje cercano a -Z) para abrazar todo el bíceps femoral
    # (`y_back = +0.190 -> +0.168`) sin doblar jamás los anillos hacia arriba!
    estaciones = [
        # Muslo alto -> muslo bajo -> rodilla (anillos paralelos suaves -> 0 colisión de 0,26 mm detrás de rodilla!)
        (Vector((0.032, 0.128, 0.172)), Vector((0.0, -0.04, -1.00)).normalized(), 0.038, 0.062, 0.0168, 0.0155, "muslo",        0.35),
        (Vector((0.033, 0.122, 0.156)), Vector((0.0,  0.02, -1.00)).normalized(), 0.035, 0.062, 0.0156, 0.0145, "muslo_bajo",   0.45),
        (Vector((0.034, 0.116, 0.142)), Vector((0.0,  0.08, -1.00)).normalized(), 0.028, 0.056, 0.0146, 0.0138, "rod_sup",      0.50),
        (Vector((0.035, 0.114, 0.128)), Vector((0.0,  0.14, -0.99)).normalized(), 0.022, 0.052, 0.0140, 0.0132, "rotula",       0.00),
        (Vector((0.034, 0.124, 0.114)), Vector((0.0,  0.22, -0.975)).normalized(), 0.020, 0.044, 0.0134, 0.0126, "rod_inf",     0.00),
        # Pantorrilla -> Tendón de Aquiles (ejes graduales sin colisión trasera + holgura Aquiles/calcáneo!)
        (Vector((0.033, 0.136, 0.104)), Vector((0.0,  0.26, -0.966)).normalized(), 0.0165, 0.035, 0.0130, 0.0124, "pantorrilla", 0.00),
        (kn.lerp(hk, 0.76),             Vector((0.0,  0.32, -0.947)).normalized(), 0.0144, 0.036, 0.0128, 0.0124, "aquiles",     0.00),
        (kn.lerp(hk, 0.90),             Vector((0.0,  0.38, -0.925)).normalized(), 0.0142, 0.039, 0.0126, 0.0122, "aquiles",     0.00),
        # Corvejón + calcáneo saliente atrás (ejes paralelos bisectores + holgura real sobre calcáneo y Aquiles!)
        (hk + Vector((0.0, 0.006, 0.008)),              (e_tib + e_mt).normalized(), 0.0156, 0.0390, 0.0152, 0.0150, "calcaneo",    0.00),
        (hk + Vector((0.0, -0.001, -0.008)),            (e_tib + e_mt).normalized(), 0.0156, 0.0248, 0.0166, 0.0168, "corvejon_inf",0.00),
        # Metatarso esbelto felino (+1,8 mm holgura medial para 0 protrusión de Hueso_TarsoMetatarso en esfinge!)
        (hk.lerp(pb, 0.36),                             e_mt,                        0.0154, 0.0162, 0.0158, 0.0166, "metatarso",   0.00),
        (hk.lerp(pb, 0.70),                             e_mt,                        0.0154, 0.0158, 0.0158, 0.0164, "metatarso",   0.00),
        # Pata trasera + 4 dedos apoyados en Z = 0.0
        (pb + Vector((0.0, 0.001, 0.002)),                    e_mt.lerp(e_toe, 0.52),  0.0136, 0.0120, 0.0144, 0.0144, "pata_base",   0.00),
        (pb.lerp(tt, 0.50) + Vector((0.0, 0.0, 0.0015)),      e_toe,                   0.0110, 0.0090, 0.0158, 0.0158, "dedos_mid",   0.00),
        (tt + Vector((0.0, 0.002, 0.0020)),                   e_toe,                   0.0078, 0.0066, 0.0136, 0.0136, "dedos_tip",   0.00),
    ]

    prev = loop
    for ctr, eje, rf, rb, rl, rm, tag, peso_eco in estaciones:
        u_fwd, u_lat = _marco_pata(eje)
        pts = []
        for ang in angs:
            ca_a, sa_a = math.cos(ang), math.sin(ang)
            r_y = rf if ca_a >= 0.0 else rb
            r_x = rl if sa_a >= 0.0 else rm
            p = ctr + u_fwd * (r_y * ca_a) + u_lat * (r_x * sa_a)

            if tag == "rotula" and ca_a > 0.65:
                p += u_fwd * (0.0022 * (ca_a - 0.65) / 0.35)
            if tag == "aquiles":
                if -0.55 < ca_a < 0.25:
                    p -= u_lat * (0.0022 * sa_a * (1.0 - abs(ca_a + 0.15) / 0.45))
                if ca_a < -0.65:
                    p += u_fwd * (0.0026 * ca_a)
            if tag == "calcaneo" and ca_a < -0.55:
                p += u_fwd * (0.0046 * ca_a)
            if tag in ("pata_base", "dedos_mid", "dedos_tip"):
                if tag in ("dedos_mid", "dedos_tip"):
                    frac_lat = abs(sa_a)
                    p.y += 0.0040 * (frac_lat ** 1.7)
                    if ca_a > -0.45:
                        lob = max(math.exp(-0.5 * ((sa_a - c_d) / 0.15) ** 2) for c_d in (-0.76, -0.26, 0.26, 0.76))
                        surco = 1.0 - lob
                        p.y -= 0.0030 * lob - 0.0017 * surco
                        p.z += 0.0020 * lob - 0.0011 * surco
                if p.z < 0.0014:
                    p.z = 0.0012
            pts.append(p)

        if peso_eco > 0.0:
            pts = _ajustar_anillo_pata_a_ecorche(pts, ctr, bvh_todo, eje, peso_eco=peso_eco)

        ring = []
        for p in pts:
            v_r = bm.verts.new(p)
            if capa_tras is not None:
                v_r[capa_tras] = 0.80 if tag == "muslo" else 1.0
            ring.append(v_r)
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((prev[k], prev[k2], ring[k2], ring[k]))
        prev = ring

    p_fin = tt + Vector((0.0, -0.0035, 0.0015))
    inner = []
    for v in prev:
        q = v.co.lerp(p_fin, 0.52)
        q.z = max(0.0012, q.z)
        vi_p = bm.verts.new(q)
        if capa_tras is not None:
            vi_p[capa_tras] = 1.0
        inner.append(vi_p)
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((prev[k], prev[k2], inner[k2], inner[k]))
    v_c = bm.verts.new(Vector((p_fin.x, p_fin.y, max(0.0025, p_fin.z))))
    if capa_tras is not None:
        v_c[capa_tras] = 1.0
    for k in range(0, n, 2):
        bm.faces.new((inner[k], inner[(k + 1) % n], inner[(k + 2) % n], v_c))


# ================================================================================================
# 3. ENVOLTURA REAL DE FASCIA POST-SUBSURF SOBRE EL ÉCORCHÉ + ALMOHADILLAS 3D + UVMap_Pelo
# ================================================================================================
def _punto_eje_mas_cercano(p: Vector, segs: list[tuple[Vector, Vector]]) -> tuple[Vector, Vector]:
    """Devuelve `(punto_proyectado, direccion_eje)` más cercano sobre una polilínea de segmentos."""
    mejor_d2 = 1e9
    mejor_q = segs[0][0]
    mejor_e = (segs[0][1] - segs[0][0]).normalized()
    for a, b in segs:
        ab = b - a
        l2 = ab.length_squared
        if l2 < 1e-12:
            continue
        t = min(1.0, max(0.0, (p - a).dot(ab) / l2))
        q = a + ab * t
        d2 = (p - q).length_squared
        if d2 < mejor_d2:
            mejor_d2 = d2
            mejor_q = q
            mejor_e = ab.normalized()
    return mejor_q, mejor_e


def _envolver_sobre_ecorche(obj: bpy.types.Object, bvh_tronco: BVHTree | None, bvh_todo: BVHTree | None,
                            objs_ecorche: list[bpy.types.Object] | None = None):
    """Envuelve la malla subdividida sobre la envolvente externa real de `01_Esqueleto + 02_Musculos`.

    - Garantiza que **0 huesos ni músculos atraviesen la piel** (espesor mínimo `>= 2,2 mm` en todo
      el cuerpo y extremidades!).
    - Ciñe la fascia sobre relieves reales (escápulas, deltoides, tríceps, costillas, cintura,
      glúteos, cuádriceps, gastrocnemio, tendón de Aquiles y calcáneo) mediante rayos hacia el eje
      anatómico correspondiente.
    - Preserva 100 % intacta la cabeza Gate 3 (`y < -0.184`), las patas/dedos (`z < 0.026`) y la cola.
    """
    if bvh_tronco is None or bvh_todo is None:
        return

    mesh = obj.data
    n_v = len(mesh.vertices)

    # Leer atributos topológicos antes de editar
    def _leer(nom: str) -> list[float]:
        a = mesh.attributes.get(nom)
        vals = [0.0] * n_v
        if a is not None:
            a.data.foreach_get("value", vals)
        return vals

    z_del = _leer("zona_pata_del")
    z_tras = _leer("zona_pata_tras")
    z_cola = _leer("zona_cola")

    # Polilíneas anatómicas de centro para lanzar rayos radiales exactos hacia adentro!
    eje_tronco = [
        (Vector((0.0, -0.195, 0.258)), Vector((0.0, -0.155, 0.215))),
        (Vector((0.0, -0.155, 0.215)), Vector((0.0, -0.100, 0.200))),
        (Vector((0.0, -0.100, 0.200)), Vector((0.0, -0.020, 0.202))),
        (Vector((0.0, -0.020, 0.202)), Vector((0.0,  0.075, 0.216))),
        (Vector((0.0,  0.075, 0.216)), Vector((0.0,  0.165, 0.222))),
    ]
    P_L, H_L = A.PATA_DEL_L, A.PATA_TRAS_L
    eje_del = {
        1:  [(P_L["shoulder"], P_L["elbow"]), (P_L["elbow"], P_L["carpus"]), (P_L["carpus"], P_L["paw_ball"])],
        -1: [(A.espejo_x(P_L["shoulder"]), A.espejo_x(P_L["elbow"])),
             (A.espejo_x(P_L["elbow"]), A.espejo_x(P_L["carpus"])),
             (A.espejo_x(P_L["carpus"]), A.espejo_x(P_L["paw_ball"]))],
    }
    eje_tras = {
        1:  [(H_L["hip"], H_L["knee"]), (H_L["knee"], H_L["hock"]), (H_L["hock"], H_L["paw_ball"])],
        -1: [(A.espejo_x(H_L["hip"]), A.espejo_x(H_L["knee"])),
             (A.espejo_x(H_L["knee"]), A.espejo_x(H_L["hock"])),
             (A.espejo_x(H_L["hock"]), A.espejo_x(H_L["paw_ball"]))],
    }

    # Paso 1: Envoltura radial real hacia el Écorché (outermost-envelope raycast + 2,8 mm fascia)
    nuevas_co = [v.co.copy() for v in mesh.vertices]
    pesos_wrap = [0.0] * n_v

    for v in mesh.vertices:
        vi = v.index
        p = v.co
        w_cab = _suave(-0.186, -0.162, p.y)
        w_cola = (1.0 - min(1.0, z_cola[vi])) * _suave(0.186, 0.162, p.y)
        w_pata = _suave(0.026, 0.046, p.z)
        w = w_cab * w_cola * w_pata
        pesos_wrap[vi] = w
        if w < 0.02:
            continue

        signo = 1 if p.x >= 0.0 else -1
        en_pata_del = z_del[vi] > 0.78 and p.z < 0.148
        en_pata_tras = z_tras[vi] > 0.78 and p.z < 0.165

        # Atenuar suavemente la envoltura justo en la costura axila/ingle (donde los anillos base ya
        # fueron medidos del Écorché y Subd_Base garantiza espaciado uniforme sin colapsar aristas!)
        w_pliegue_del = 1.0 - _suave(0.22, 0.45, z_del[vi]) * _suave(0.85, 0.68, z_del[vi])
        w_pliegue_tras = 1.0 - _suave(0.22, 0.45, z_tras[vi]) * _suave(0.85, 0.68, z_tras[vi])
        w_eff = w * min(w_pliegue_del, w_pliegue_tras)
        if w_eff < 0.02:
            continue

        if en_pata_del:
            ctr, eje = _punto_eje_mas_cercano(p, eje_del[signo])
            bvh = bvh_todo
        elif en_pata_tras:
            ctr, eje = _punto_eje_mas_cercano(p, eje_tras[signo])
            bvh = bvh_todo
        else:
            ctr, eje = _punto_eje_mas_cercano(p, eje_tronco)
            bvh = bvh_tronco

        d_vec = p - ctr
        r_cur = d_vec.length
        if r_cur < 1e-5:
            continue
        dir_r = d_vec / r_cur

        # En la cara interna de las patas (`dir_r.x * signo < -0.35`) limitar para no enganchar la otra pata
        if (en_pata_del or en_pata_tras) and dir_r.x * signo < -0.35:
            r_lim = min(r_cur * 1.35, max(0.008, abs(ctr.x) - 0.008))
        else:
            r_lim = r_cur * 1.45

        r_hit = _rayo_envolvente_externa(
            bvh, ctr, dir_r,
            r_min=r_cur * 0.50, r_max=r_lim, eje_perp=eje,
        )
        if r_hit is None:
            continue

        r_obj = r_hit + ESPESOR_FASCIA

        # Zonas de piel holgada natural (vientre blando/bolsa primordial) y porción distal de patas: no encoger hacia adentro!
        en_vientre = (p.z < 0.178 and -0.02 < p.y < 0.125 and abs(p.x) < 0.036)
        en_dorso = (p.z > 0.232 and p.y > -0.155 and abs(p.x) < 0.030)
        en_costillas = (-0.115 < p.y < 0.065 and 0.155 < p.z < 0.242 and abs(p.x) > 0.022)
        en_pata_baja = (en_pata_del and p.z < 0.125) or (en_pata_tras and p.z < 0.112)
        if r_obj > r_cur:
            r_fin = r_cur + min(0.012, (r_obj - r_cur)) * (0.85 * w_eff)
        elif not (en_vientre or en_pata_baja):
            # En dorso y costillas ceñimos suave (0.26) para una silueta felina atlética sin costillas marcadas ni bultos
            f_cenir = 0.26 if (en_dorso or en_costillas) else 0.52
            r_fin = r_cur - min(0.007, (r_cur - r_obj) * f_cenir) * w_eff
        else:
            r_fin = r_cur

        np = ctr + dir_r * r_fin
        if abs(p.x) < 1e-4:
            np.x = 0.0
        nuevas_co[vi] = np

    for v in mesh.vertices:
        v.co = nuevas_co[v.index]

    # Paso 2: 5 pasadas de suavizado Taubin-fascia (lomo sedoso, pecho sin arrugas, preserva volumen!)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    for _ in range(5):
        tmp = {}
        for v in bm.verts:
            w = pesos_wrap[v.index]
            if w < 0.05 or not v.link_edges:
                continue
            p = v.co
            # Un poco más de relajación en dorso y frente del pecho para eliminar cualquier micro-cresta
            extra = 0.14 if (p.z > 0.232 or (-0.165 < p.y < -0.105 and p.z > 0.150)) else 0.0
            prom = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            np = p.lerp(prom, min(0.55, (0.38 + extra) * w))
            if abs(p.x) < 1e-4:
                np.x = 0.0
            tmp[v] = np
        for v, np in tmp.items():
            v.co = np
        tmp2 = {}
        for v in bm.verts:
            w = pesos_wrap[v.index]
            if w < 0.05 or not v.link_edges:
                continue
            p = v.co
            prom = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            np = p + (p - prom) * (0.22 * w)
            if abs(p.x) < 1e-4:
                np.x = 0.0
            tmp2[v] = np
        for v, np in tmp2.items():
            v.co = np

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Paso 3: Proyección inversa exacta Écorché -> Piel (0 huesos ni músculos fuera en reposo, incluso tras Subsurf!)
    # Proyecta CADA vértice real de hueso y músculo contra `bvh_piel` y empuja los 4 vértices de la cara
    # más cercana -> jamás se escapa una apófisis espinosa ni un borde muscular por el centro de un quad!
    vecinos_p: list[list[int]] = [[] for _ in range(n_v)]
    for e in mesh.edges:
        a_e, b_e = e.vertices
        vecinos_p[a_e].append(b_e)
        vecinos_p[b_e].append(a_e)

    w_guard = [0.0] * n_v
    for v in mesh.vertices:
        vi = v.index
        p = v.co
        # Proteger rostro/orejas Gate 3 (`z > 0.290`), pero permitir cuello/garganta (`z <= 0.290`, sterno/brachio)!
        y_lim = -0.222 if p.z < 0.290 else -0.194
        w_cab_g = _suave(y_lim, y_lim + 0.018, p.y)
        w_pata_g = _suave(0.004, 0.010, p.z)
        w_guard[vi] = w_cab_g * w_pata_g

    pts_ecorche: list[Vector] = []
    if objs_ecorche:
        excluir_eco = ("craneo", "mandibula", "diente", "ojo", "oreja", "cartilago", "dedo", "garra")
        for ob_e in objs_ecorche:
            if ob_e is None or ob_e.type != "MESH":
                continue
            nom_e = ob_e.name.lower()
            if any(k in nom_e for k in excluir_eco):
                continue
            mw_e = ob_e.matrix_world
            for ve in ob_e.data.vertices:
                pw = mw_e @ ve.co
                if pw.z < 0.005 or (pw.y < -0.194 and pw.z > 0.242):
                    continue
                pts_ecorche.append(pw)

    rays_par = (
        Vector((0.831, 0.397, 0.389)).normalized(),
        Vector((-0.831, 0.397, 0.389)).normalized(),
        Vector((0.0, -0.517, 0.856)).normalized(),
    )

    def _esta_dentro(bvh_p: BVHTree, pw: Vector) -> bool:
        votos_in = 0
        for rd in rays_par:
            sc = 0
            orig = pw + rd * 1e-6
            for _ in range(24):
                hl, hn, _, _ = bvh_p.ray_cast(orig, rd)
                if hl is None or hn is None:
                    break
                sc += 1 if rd.dot(hn) > 0.0 else -1
                orig = hl + rd * 1e-5
            if sc > 0:
                votos_in += 1
        return votos_in >= 2

    co_pre_step3 = [v.co.copy() for v in mesh.vertices]
    clearance = 0.0056
    for _pasada in range(4):
        mesh.update()
        v_cos = [v.co.copy() for v in mesh.vertices]
        v_nrms = [v.normal.normalized() if v.normal.length > 1e-6 else Vector((1.0 if v.co.x >= 0 else -1.0, 0.0, 0.0)) for v in mesh.vertices]
        polys = [tuple(poly.vertices) for poly in mesh.polygons]
        bvh_piel = BVHTree.FromPolygons(v_cos, polys)

        empujes = [0.0] * n_v
        for pw in pts_ecorche:
            loc, fnrm, fidx, dist = bvh_piel.find_nearest(pw, 0.028)
            if loc is None or fnrm is None or fidx is None:
                continue
            d_out = (pw - loc).dot(fnrm)
            if d_out <= -clearance:
                continue
            if d_out > 0.0 and _esta_dentro(bvh_piel, pw):
                continue
            req = min(0.018, d_out + clearance)
            for vi in polys[fidx]:
                # Si el músculo está REALMENTE fuera (d_out > 0) siempre cubrirlo (pectoralis/gluteus/trapezius);
                # si ya está adentro (d_out <= 0), exigir alineación normal para jamás inflar axila/ingle lateralmente!
                if d_out <= 0.0 and (pw - v_cos[vi]).dot(v_nrms[vi]) <= -clearance * 1.25:
                    continue
                val = req * w_guard[vi]
                if val > empujes[vi]:
                    empujes[vi] = val

        # Difusión local suave (2 pasadas, nunca flood-fill expansivo de 4 anillos!)
        for _ in range(2):
            nuevos_e = list(empujes)
            for vi in range(n_v):
                if w_guard[vi] < 0.02 or not vecinos_p[vi]:
                    continue
                m_nb = sum(empujes[nb] for nb in vecinos_p[vi]) / len(vecinos_p[vi])
                nuevos_e[vi] = max(empujes[vi], 0.55 * empujes[vi] + 0.45 * m_nb) * w_guard[vi]
            empujes = nuevos_e

        max_e = 0.0
        for v in mesh.vertices:
            vi = v.index
            if empujes[vi] > 1e-5:
                ns = v_nrms[vi].copy()
                if vecinos_p[vi]:
                    for nb in vecinos_p[vi]:
                        ns += v_nrms[nb] * 0.35
                    if ns.length > 1e-6:
                        ns.normalize()
                np = v.co + ns * empujes[vi]
                if abs(v.co.x) < 1e-4:
                    np.x = 0.0
                max_e = max(max_e, (np - v.co).length)
                v.co = np
        if max_e < 0.0004:
            break

    # Paso 3B: Suavizado Taubin ligero (2 pasadas) focalizado en la transición tronco-extremidad (0 encogimiento en lomo/cuello!)
    bm_s = bmesh.new()
    bm_s.from_mesh(mesh)
    for _ in range(2):
        tmp = {}
        for v in bm_s.verts:
            wg = w_guard[v.index]
            if wg < 0.08 or not v.link_edges or v.co.z < 0.085 or v.co.z > 0.215 or v.co.y < -0.145:
                continue
            prom = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            np = v.co.lerp(prom, 0.28 * wg)
            if abs(v.co.x) < 1e-4:
                np.x = 0.0
            tmp[v] = np
        for v, np in tmp.items():
            v.co = np
        tmp2 = {}
        for v in bm_s.verts:
            wg = w_guard[v.index]
            if wg < 0.08 or not v.link_edges or v.co.z < 0.085 or v.co.z > 0.215 or v.co.y < -0.145:
                continue
            prom = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / len(v.link_edges)
            np = v.co + (v.co - prom) * (0.18 * wg)
            if abs(v.co.x) < 1e-4:
                np.x = 0.0
            tmp2[v] = np
        for v, np in tmp2.items():
            v.co = np
    bmesh.ops.recalc_face_normals(bm_s, faces=bm_s.faces)
    bm_s.to_mesh(mesh)
    bm_s.free()

    # Paso 4: Relajación PURAMENTE TANGENCIAL + salvaguarda de longitud mínima de arista (>= 1,4 mm)
    # seguida de 2 pasadas finales de proyección inversa para que ningún vértice pierda su holgura!
    for _ in range(10):
        mesh.update()
        cos_cur = [v.co.copy() for v in mesh.vertices]
        nrms_cur = [v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0)) for v in mesh.vertices]
        desp = [Vector((0.0, 0.0, 0.0)) for _ in range(n_v)]
        for v in mesh.vertices:
            vi = v.index
            wg = w_guard[vi]
            if wg < 0.05 or not vecinos_p[vi]:
                continue
            prom = sum((cos_cur[nb] for nb in vecinos_p[vi]), Vector()) / len(vecinos_p[vi])
            delta = prom - cos_cur[vi]
            nrm = nrms_cur[vi]
            tang = delta - nrm * delta.dot(nrm)
            desp[vi] += tang * (0.48 * wg)
        for e in mesh.edges:
            a_e, b_e = e.vertices
            wg_e = min(w_guard[a_e], w_guard[b_e])
            if wg_e < 0.15 or cos_cur[a_e].z < 0.025 or cos_cur[a_e].y > 0.28:
                continue
            dv = cos_cur[b_e] - cos_cur[a_e]
            ln = dv.length
            if 1e-6 < ln < 0.0014:
                d_dir = dv / ln
                need = (0.0014 - ln) * 0.35 * wg_e
                na, nb = nrms_cur[a_e], nrms_cur[b_e]
                ta = d_dir - na * d_dir.dot(na)
                tb = d_dir - nb * d_dir.dot(nb)
                desp[a_e] -= ta * need
                desp[b_e] += tb * need
        for v in mesh.vertices:
            vi = v.index
            if desp[vi].length_squared > 1e-12:
                np = cos_cur[vi] + desp[vi]
                if abs(cos_cur[vi].x) < 1e-4:
                    np.x = 0.0
                v.co = np

    # Re-asegurar holgura exacta >= 5,8 mm tras la relajación tangencial (0 músculos fuera en reposo!)
    for _pasada_fin in range(2):
        mesh.update()
        v_cos = [v.co.copy() for v in mesh.vertices]
        v_nrms = [v.normal.normalized() if v.normal.length > 1e-6 else Vector((1.0 if v.co.x >= 0 else -1.0, 0.0, 0.0)) for v in mesh.vertices]
        polys = [tuple(poly.vertices) for poly in mesh.polygons]
        bvh_piel = BVHTree.FromPolygons(v_cos, polys)
        empujes = [0.0] * n_v
        for pw in pts_ecorche:
            loc, fnrm, fidx, dist = bvh_piel.find_nearest(pw, 0.028)
            if loc is None or fnrm is None or fidx is None:
                continue
            d_out = (pw - loc).dot(fnrm)
            if d_out <= -0.0058:
                continue
            if d_out > 0.0 and _esta_dentro(bvh_piel, pw):
                continue
            req = min(0.016, d_out + 0.0058)
            for vi in polys[fidx]:
                if d_out <= 0.0 and (pw - v_cos[vi]).dot(v_nrms[vi]) <= -0.0072:
                    continue
                val = req * w_guard[vi]
                if val > empujes[vi]:
                    empujes[vi] = val
        for _ in range(2):
            nuevos_e = list(empujes)
            for vi in range(n_v):
                if w_guard[vi] < 0.02 or not vecinos_p[vi]:
                    continue
                m_nb = sum(empujes[nb] for nb in vecinos_p[vi]) / len(vecinos_p[vi])
                nuevos_e[vi] = max(empujes[vi], 0.55 * empujes[vi] + 0.45 * m_nb) * w_guard[vi]
            empujes = nuevos_e
        for v in mesh.vertices:
            vi = v.index
            if empujes[vi] > 1e-5:
                ns = v_nrms[vi].copy()
                if vecinos_p[vi]:
                    for nb in vecinos_p[vi]:
                        ns += v_nrms[nb] * 0.35
                    if ns.length > 1e-6:
                        ns.normalize()
                np = v.co + ns * empujes[vi]
                if abs(v.co.x) < 1e-4:
                    np.x = 0.0
                v.co = np

    # Salvaguarda final PURAMENTE tangencial contra aristas < 2,2 mm (0 pérdida de holgura radial!)
    for _ in range(6):
        mesh.update()
        cos_cur = [v.co.copy() for v in mesh.vertices]
        nrms_cur = [v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0)) for v in mesh.vertices]
        desp = [Vector((0.0, 0.0, 0.0)) for _ in range(n_v)]
        for e in mesh.edges:
            a_e, b_e = e.vertices
            wg_e = min(w_guard[a_e], w_guard[b_e])
            if wg_e < 0.15 or cos_cur[a_e].z < 0.025 or cos_cur[a_e].y > 0.28:
                continue
            dv = cos_cur[b_e] - cos_cur[a_e]
            ln = dv.length
            if 1e-6 < ln < 0.0022:
                d_dir = dv / ln
                need = (0.0022 - ln) * 0.45 * wg_e
                na, nb = nrms_cur[a_e], nrms_cur[b_e]
                ta = d_dir - na * d_dir.dot(na)
                tb = d_dir - nb * d_dir.dot(nb)
                desp[a_e] -= ta * need
                desp[b_e] += tb * need
        for v in mesh.vertices:
            vi = v.index
            if desp[vi].length_squared > 1e-12:
                np = cos_cur[vi] + desp[vi]
                if abs(cos_cur[vi].x) < 1e-4:
                    np.x = 0.0
                v.co = np

    bm2 = bmesh.new()
    bm2.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    bm2.to_mesh(mesh)
    bm2.free()


def _esculpir_almohadillas_3d(obj: bpy.types.Object):
    """Esculpe relieve 3D en las 5 almohadillas plantares + carpiana y hornea el atributo `pad_mask` suave."""
    mesh = obj.data
    P, H = A.PATA_DEL_L, A.PATA_TRAS_L

    pads = []
    pb_f = P["paw_ball"]
    pads.append((Vector((pb_f.x,          pb_f.y - 0.001, 0.001)), 0.0066, 0.0058, "plantar"))
    pads.append((Vector((pb_f.x - 0.0040, pb_f.y + 0.002, 0.001)), 0.0044, 0.0042, "plantar"))
    pads.append((Vector((pb_f.x + 0.0040, pb_f.y + 0.002, 0.001)), 0.0044, 0.0042, "plantar"))
    for nom, dx, dy, _, largo, es_apoyo in A.DEDOS_DEL_L:
        if not es_apoyo:
            continue
        pads.append((Vector((pb_f.x + dx * 1.15, pb_f.y + dy - largo * 0.78, 0.001)),
                     0.0033, 0.0040, "plantar"))
    pads.append((Vector((P["carpus"].x, P["carpus"].y + 0.011, P["carpus"].z - 0.001)), 0.0042, 0.0042, "carpo"))

    pb_b = H["paw_ball"]
    pads.append((Vector((pb_b.x,          pb_b.y - 0.001, 0.001)), 0.0064, 0.0056, "plantar"))
    pads.append((Vector((pb_b.x - 0.0038, pb_b.y + 0.002, 0.001)), 0.0042, 0.0040, "plantar"))
    pads.append((Vector((pb_b.x + 0.0038, pb_b.y + 0.002, 0.001)), 0.0042, 0.0040, "plantar"))
    for nom, dx, dy, _, largo, es_apoyo in A.DEDOS_TRAS_L:
        pads.append((Vector((pb_b.x + dx * 1.15, pb_b.y + dy - largo * 0.78, 0.001)),
                     0.0032, 0.0038, "plantar"))

    n_v = len(mesh.vertices)
    pad_vals = [0.0] * n_v

    for v in mesh.vertices:
        p = v.co
        if p.z > 0.052:
            continue
        pa = Vector((abs(p.x), p.y, p.z))
        best = 0.0
        for c, rx, ry, tipo in pads:
            if tipo == "plantar" and p.z < 0.0065 and v.normal.z < -0.15:
                d2 = ((pa.x - c.x) / rx) ** 2 + ((pa.y - c.y) / ry) ** 2
                if d2 < 1.35:
                    w = _suave(1.35, 0.55, d2)
                    best = max(best, w)
                    if d2 < 1.0:
                        v.co.z = max(0.0002, p.z - 0.0014 * ((1.0 - d2) ** 1.1))
            elif tipo == "carpo" and abs(p.z - c.z) < 0.008 and v.normal.y > 0.15:
                d2 = ((pa.x - c.x) / rx) ** 2 + ((pa.z - c.z) / ry) ** 2 + ((pa.y - c.y) / 0.007) ** 2
                if d2 < 1.35:
                    w = _suave(1.35, 0.55, d2)
                    best = max(best, w)
                    if d2 < 1.0:
                        v.co.y += 0.0020 * (1.0 - d2)
        pad_vals[v.index] = best

    attr_pad = mesh.attributes.get("pad_mask") or mesh.attributes.new(name="pad_mask", type="FLOAT", domain="POINT")
    attr_pad.data.foreach_set("value", pad_vals)


def _generar_uvmap_pelo(obj: bpy.types.Object):
    """Genera el atlas `UVMap_Pelo` 100 % disjunto en `[0, 1]²` para grooming Hair Curves (Fase 6)."""
    mesh = obj.data
    uv_pelo = mesh.uv_layers.get("UVMap_Pelo") or mesh.uv_layers.new(name="UVMap_Pelo")
    verts = mesh.vertices
    P, H = A.PATA_DEL_L, A.PATA_TRAS_L

    for poly in mesh.polygons:
        c = poly.center
        ax = abs(c.x)
        es_izq = c.x >= 0.0

        if c.y < -0.172:
            isla = "cabeza"
        elif c.y > 0.188:
            isla = "cola"
        elif c.z < 0.148 and c.y < 0.005 and ax > 0.010:
            isla = "pata_del"
        elif c.z < 0.168 and c.y >= 0.045 and ax > 0.010:
            isla = "pata_tras"
        else:
            isla = "tronco"

        for li in poly.loop_indices:
            p = verts[mesh.loops[li].vertex_index].co
            if isla == "cabeza":
                ang = math.atan2(p.x, p.z - 0.295)
                u = 0.02 + 0.44 * ((ang / math.pi) * 0.5 + 0.5)
                v = 0.54 + 0.44 * min(1.0, max(0.0, (p.y - (-0.300)) / 0.130))
            elif isla == "tronco":
                ang = math.atan2(p.x, p.z - 0.208)
                u = 0.52 + 0.46 * ((ang / math.pi) * 0.5 + 0.5)
                v = 0.54 + 0.44 * min(1.0, max(0.0, (p.y - (-0.180)) / 0.375))
            elif isla == "pata_del":
                cx = P["carpus"].x if es_izq else -P["carpus"].x
                ang = math.atan2(p.x - cx, -(p.y - P["carpus"].y))
                base_u = 0.02 if es_izq else 0.18
                u = base_u + 0.13 * ((ang / math.pi) * 0.5 + 0.5)
                v = 0.02 + 0.46 * min(1.0, max(0.0, p.z / 0.165))
            elif isla == "pata_tras":
                cx = H["hock"].x if es_izq else -H["hock"].x
                ang = math.atan2(p.x - cx, -(p.y - H["hock"].y))
                base_u = 0.35 if es_izq else 0.51
                u = base_u + 0.13 * ((ang / math.pi) * 0.5 + 0.5)
                v = 0.02 + 0.46 * min(1.0, max(0.0, p.z / 0.185))
            else:
                ang = math.atan2(p.x, p.z - 0.185)
                u = 0.68 + 0.30 * ((ang / math.pi) * 0.5 + 0.5)
                v = 0.02 + 0.46 * min(1.0, max(0.0, (p.y - 0.180) / 0.300))
            uv_pelo.data[li].uv = (min(0.995, max(0.005, u)), min(0.995, max(0.005, v)))


# ================================================================================================
# ENSAMBLAJE MAESTRO DE CAPA 5A (`Gato_Hero_Piel` + ACCESORIOS CEFÁLICOS)
# ================================================================================================
def construir_piel_hero(coleccion_piel: bpy.types.Collection,
                        coleccion_aux: bpy.types.Collection,
                        materiales: dict,
                        objs_ecorche: list[bpy.types.Object] | None = None) -> dict:
    """Construye `Gato_Hero_Piel` directamente envuelta sobre el Écorché real + accesorios cefálicos."""
    bvh_tronco, bvh_todo = _construir_bvhs_ecorche(objs_ecorche or [])

    bm = bmesh.new()
    # Crear capas topológicas ANTES de crear vértices (invariante BMesh Blender 5.x!)
    capa_del = bm.verts.layers.float.new("zona_pata_del")
    capa_tras = bm.verts.layers.float.new("zona_pata_tras")
    capa_cola = bm.verts.layers.float.new("zona_cola")

    # 1. Media cabeza (+X) de Gate 3 + tronco medido del Écorché + extremidades ventro-laterales
    anillo_cuello, meta_parpados = C.construir_media_cabeza_en_bmesh(bm)
    anillos_tronco, idx_tronco = _construir_tronco_y_cola(
        bm, anillo_cuello, bvh_tronco=bvh_tronco, capa_cola=capa_cola,
    )
    _construir_pata_delantera(bm, anillos_tronco, idx_tronco, bvh_todo=bvh_todo, capa_del=capa_del)
    _construir_pata_trasera(bm, anillos_tronco, idx_tronco, bvh_todo=bvh_todo, capa_tras=capa_tras)

    wire_edges = [e for e in bm.edges if len(e.link_faces) == 0]
    if wire_edges:
        bmesh.ops.delete(bm, geom=wire_edges, context="EDGES")
    loose_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Gato_Hero_Piel")
    bm.to_mesh(mesh)
    bm.free()
    for m in materiales["cabeza"]:
        mesh.materials.append(m)

    piel = bpy.data.objects.new("Gato_Hero_Piel", mesh)
    coleccion_piel.objects.link(piel)

    bpy.context.view_layer.objects.active = piel
    piel.select_set(True)

    # 2. Mirror exacto en X
    mir = piel.modifiers.new("Mirror", "MIRROR")
    mir.use_axis = (True, False, False)
    mir.use_mirror_merge = True
    mir.merge_threshold = 0.0004
    mir.use_clip = True
    bpy.ops.object.modifier_apply(modifier=mir.name)

    # 3. Relajación sutil + Subdivisión Nivel 1 horneada (~11 000 quads limpios!)
    rel = piel.modifiers.new("Relajar", "CORRECTIVE_SMOOTH")
    rel.factor = 0.25
    rel.iterations = 2
    rel.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=rel.name)

    subd_base = piel.modifiers.new("Subd_Base", "SUBSURF")
    subd_base.levels = 1
    subd_base.render_levels = 1
    subd_base.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.modifier_apply(modifier=subd_base.name)

    # 4. Detalle facial Gate 3 (narinas 3D huecas + boca en bisagra cosida + UV_Cara)
    C._esculpir_narinas_3d(piel)
    encia = C._abrir_boca_anatomica(piel)
    C._asignar_materiales_cabeza(piel)

    # 5. Envoltura real de fascia post-Subsurf sobre `01_Esqueleto + 02_Musculos` + almohadillas + UVMap_Pelo
    _envolver_sobre_ecorche(piel, bvh_tronco, bvh_todo, objs_ecorche=objs_ecorche)
    _esculpir_almohadillas_3d(piel)
    _generar_uvmap_pelo(piel)

    for p in piel.data.polygons:
        p.use_smooth = True

    # Garantizar suelo exacto (0 vértices por debajo de Z = 0.0 en reposo!)
    z_min = min(v.co.z for v in piel.data.vertices)
    if z_min < 0.0002:
        dz = 0.0003 - z_min
        for v in piel.data.vertices:
            if v.co.z < 0.018:
                v.co.z += dz * _suave(0.018, 0.002, v.co.z)

    # 6. Accesorios cefálicos de Gate 3
    acc = C.construir_accesorios_cabeza(coleccion_aux, encia, materiales)

    return {
        "piel":          piel,
        "cabeza":        piel,
        "meta_parpados": meta_parpados,
        **acc,
    }


def validar_topologia_piel(piel_obj: bpy.types.Object) -> dict:
    """Verifica topología 100 % manifold, apoyo en Z = 0 y presencia de UVs disjuntos."""
    bm = bmesh.new()
    bm.from_mesh(piel_obj.data)
    no_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    sueltos = sum(1 for v in bm.verts if len(v.link_faces) == 0)
    area_cero = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    n_quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    n_faces = len(bm.faces)
    z_min = min(v.co.z for v in bm.verts)
    bm.free()

    uvs = [u.name for u in piel_obj.data.uv_layers]
    assert no_manifold == 0, f"Aristas no-manifold detectadas en Gato_Hero_Piel: {no_manifold}"
    assert sueltos == 0, f"Vértices sueltos detectados en Gato_Hero_Piel: {sueltos}"
    assert z_min >= -0.0005 and z_min <= 0.004, f"Apoyo al suelo fuera de rango en reposo: z_min={z_min*1000:.2f} mm"
    assert "UVMap_Pelo" in uvs and "UV_Cara" in uvs, f"Faltan capas UV obligatorias: {uvs}"

    return {
        "n_faces": n_faces,
        "n_quads": n_quads,
        "no_manifold": no_manifold,
        "sueltos": sueltos,
        "area_cero": area_cero,
        "z_min_mm": z_min * 1000.0,
        "uvs": uvs,
    }
