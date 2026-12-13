"""Capa 1 — Esqueleto anatómico 3D real de gato doméstico (Felis catus) para Blender 5.x.

Construye mallas rígidas anatómicamente detalladas de todos los huesos mayores del gato, agrupadas
por segmento del rig en la colección `01_Esqueleto` para que puedan articularse sin distorsión en
cualquier pose (enroscado, sentado, estirado, saltando, panza arriba, arco defensivo, etc.):

- Cráneo felino real: bóveda craneal, arcos cigomáticos separados, órbitas óseas grandes con proceso
  postorbitario, puente nasal con abertura piriforme, maxilar, paladar duro, bullas timpánicas y
  arcada dental superior (I3 C1 P3 M1 por lado).
- Mandíbula inferior: cuerpo en V, sínfisis, cóndilo TMJ, apófisis coronoides alta, proceso angular
  y arcada dental inferior (I3 C1 P2 M1 por lado).
- Columna vertebral articulada (50 huesos): 7 cervicales (Atlas C1 + Axis C2 + C3..C7), 13 torácicas
  con apófisis espinosas de la cruz y vértebra anticlinal T11, 7 lumbares con apófisis transversas,
  sacro y 18 vértebras caudales.
- Caja torácica: 13 pares de costillas curvas planas + cartílagos costales + esternón segmentado.
- Cintura escapular: escápula triangular con fosa supra/infraespinosa, espina escapular prominente,
  acromion y clavícula vestigial flotante.
- Pelvis 3D: alas ilíacas, cresta ilíaca, acetábulo, isquion, pubis y agujero obturador.
- Extremidades completas: húmero, radio + ulna (con olécranon), carpo + hueso accesorio, 4 metacarpos
  + dewclaw + falanges/garras; fémur + rótula, tibia + fíbula, tarso + calcáneo, 4 metatarsos +
  falanges/garras.
- Referencias de lectura expresiva: ojos y cartílagos auriculares (escutiforme + concha).
"""
from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Matrix, Vector

from . import anatomia as A

# ================================================================================================
# DEFINICIÓN DE SEGMENTOS DEL RIG ESPINAL (compartida con rig_esqueleto.py)
# ================================================================================================
# Agrupamos las 30 vértebras presacras/sacras y 18 caudales en segmentos de rig articulados para que
# el esqueleto se doble con suavidad anatómica total sin explosión de huesos ni rigidez:
# - pelvis: sacro (S1-S3) + pelvis
# - spine_lumbar_1..4: L7..L1 (4 segmentos)
# - spine_thoracic_1..5: T13..T1 + sus pares de costillas + esternón (5 segmentos)
# - neck_1..4: C7..C1 (4 segmentos)
# - tail_01..12: Cd1..Cd18 (12 segmentos)

def puntos_columna_rig() -> dict[str, tuple[Vector, Vector]]:
    """Devuelve `(head, tail)` de cada hueso de columna, cuello y cola derivado de `anatomia.py`."""
    # Orden caudal -> craneal desde la pelvis hasta el occipucio (para jerarquía cog -> pelvis -> ...)
    lum = list(reversed(A.VERTEBRAS_LUMBARES))   # L7 .. L1 (7 pts)
    tor = list(reversed(A.VERTEBRAS_TORACICAS))  # T13 .. T1 (13 pts)
    cer = list(reversed(A.VERTEBRAS_CERVICALES)) # C7 .. C1 (7 pts)

    pts_lum = [A.COLUMNA_HITOS["sacrum_mid"], lum[1], lum[3], lum[5], tor[0]]
    pts_tor = [tor[0], tor[3], tor[6], tor[9], tor[11], cer[0]]
    pts_cer = [cer[0], cer[2], cer[4], cer[5], A.CRANEO["occiput"]]

    res = {
        "pelvis": (A.COLUMNA_HITOS["sacrum_end"], A.COLUMNA_HITOS["sacrum_mid"]),
    }
    for i in range(4):
        res[f"spine_lumbar_{i + 1}"] = (pts_lum[i], pts_lum[i + 1])
    for i in range(5):
        res[f"spine_thoracic_{i + 1}"] = (pts_tor[i], pts_tor[i + 1])
    for i in range(4):
        res[f"neck_{i + 1}"] = (pts_cer[i], pts_cer[i + 1])

    # Cola: 12 segmentos uniformes a lo largo de las 18 vértebras caudales
    cola_pts = A._muestrear_tramo(A.VERTEBRAS_CAUDALES, 13)
    for i in range(12):
        res[f"tail_{i + 1:02d}"] = (cola_pts[i], cola_pts[i + 1])

    return res


def _hueso_mas_cercano(p: Vector, candidatos: dict[str, tuple[Vector, Vector]]) -> str:
    """Elige el segmento de columna cuyo tramo está más próximo al punto `p`."""
    mejor_k, mejor_d = "", 1e9
    for k, (a, b) in candidatos.items():
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        d = (p - (a + ab * t)).length
        if d < mejor_d:
            mejor_d, mejor_k = d, k
    return mejor_k


# ================================================================================================
# PRIMITIVAS ORGÁNICAS DE HUESOS (BMESH)
# ================================================================================================
def _marco_tubo(tang: Vector, up_hint: Vector | None = None) -> tuple[Vector, Vector, Vector]:
    t = tang.normalized()
    hint = up_hint if up_hint is not None else (Vector((0, 0, 1)) if abs(t.z) < 0.92 else Vector((1, 0, 0)))
    u = t.cross(hint)
    if u.length < 1e-6:
        u = t.cross(Vector((0, 1, 0)))
    u.normalize()
    v = t.cross(u).normalized()
    return u, v, t


def _tubo_perfil(bm: bmesh.types.BMesh, estaciones: list[tuple[Vector, float, float]],
                 segs: int = 12, mat_idx: int = 0, up_hint: Vector | None = None,
                 cerrar: bool = True, redondear_extremos: bool = True):
    """Construye un hueso tubular orgánico con secciones elípticas (rx, ry) a lo largo de puntos."""
    pts = [e[0] for e in estaciones]
    anillos = []
    n = len(estaciones)
    for i, (p, rx, ry) in enumerate(estaciones):
        if i == 0:
            tang = pts[1] - pts[0]
        elif i == n - 1:
            tang = pts[-1] - pts[-2]
        else:
            tang = pts[i + 1] - pts[i - 1]
        if tang.length < 1e-6:
            tang = Vector((0, 0, 1))
        u, v, _ = _marco_tubo(tang, up_hint)
        anillo = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            pos = p + u * (rx * math.cos(a)) + v * (ry * math.sin(a))
            anillo.append(bm.verts.new(pos))
        anillos.append(anillo)

    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = mat_idx
            f.smooth = True

    if cerrar:
        for idx_ext, invertir in ((0, True), (-1, False)):
            ring = anillos[idx_ext]
            p_ext = pts[idx_ext]
            tang = (pts[1] - pts[0]).normalized() if idx_ext == 0 else (pts[-1] - pts[-2]).normalized()
            r_prom = 0.5 * (estaciones[idx_ext][1] + estaciones[idx_ext][2])
            offset = (-tang if idx_ext == 0 else tang) * (r_prom * 0.48 if redondear_extremos else 0.0)
            c_v = bm.verts.new(p_ext + offset)
            for k in range(segs):
                k2 = (k + 1) % segs
                verts = (ring[k2], ring[k], c_v) if invertir else (ring[k], ring[k2], c_v)
                f = bm.faces.new(verts)
                f.material_index = mat_idx
                f.smooth = True


def _hueso_largo(bm: bmesh.types.BMesh, a: Vector, b: Vector,
                 r_prox: float, r_mid: float, r_dist: float,
                 curva: Vector = Vector((0, 0, 0)), aplanamiento: float = 1.0,
                 segs: int = 12, mat_idx: int = 0, up_hint: Vector | None = None):
    """Hueso largo anatómico con epífisis ensanchadas, metáfisis suaves y diáfisis curva."""
    perfil = [
        (0.00, r_prox * 0.78),
        (0.07, r_prox * 1.12),
        (0.18, r_mid * 1.15),
        (0.38, r_mid * 0.98),
        (0.56, r_mid * 0.94),
        (0.78, r_mid * 1.08),
        (0.92, r_dist * 1.14),
        (1.00, r_dist * 0.78),
    ]
    est = []
    for t, r in perfil:
        p = a.lerp(b, t) + curva * math.sin(math.pi * t)
        est.append((p, r * aplanamiento, r))
    _tubo_perfil(bm, est, segs=segs, mat_idx=mat_idx, up_hint=up_hint)


def _esfera_elipsoide(bm: bmesh.types.BMesh, centro: Vector, rx: float, ry: float, rz: float,
                      mat_idx: int = 0, subdiv: int = 2, rot: Matrix | None = None):
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    m_scale = Matrix.Diagonal((rx, ry, rz, 1.0))
    m_rot = rot.to_4x4() if rot is not None else Matrix.Identity(4)
    m = Matrix.Translation(centro) @ m_rot @ m_scale
    for v in ret["verts"]:
        v.co = m @ v.co
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True


def _diente_conico(bm: bmesh.types.BMesh, raiz: Vector, dir_punta: Vector, largo: float,
                   radio: float, alargado: float = 1.0, tangente: Vector | None = None,
                   curva: Vector = Vector((0, 0, 0)), mat_idx: int = 2):
    eje = dir_punta.normalized()
    u = (tangente - eje * tangente.dot(eje)).normalized() if tangente is not None else eje.orthogonal().normalized()
    w = eje.cross(u).normalized()
    u = u * alargado
    segs = 8
    anillos = []
    for t, r in ((0.0, radio), (0.42, radio * 0.84), (0.78, radio * 0.44), (1.0, radio * 0.08)):
        c = raiz + eje * (largo * t) + curva * (t * t)
        anillos.append([
            bm.verts.new(c + (u * math.cos(2 * math.pi * k / segs) + w * math.sin(2 * math.pi * k / segs)) * r)
            for k in range(segs)
        ])
    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = mat_idx
            f.smooth = True
    f_tip = bm.faces.new(anillos[-1])
    f_tip.material_index = mat_idx


def _finalizar_objeto(bm: bmesh.types.BMesh, nombre: str, coleccion: bpy.types.Collection,
                      materiales: list[bpy.types.Material]) -> bpy.types.Object:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(nombre)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    for m in materiales:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(nombre, mesh)
    coleccion.objects.link(obj)
    return obj


# ================================================================================================
# CONSTRUCTORES ANATÓMICOS POR REGIÓN ÓSEA
# ================================================================================================
def _agregar_vertebra(bm: bmesh.types.BMesh, centro: Vector, tang: Vector, region: str, idx: int):
    """Construye una vértebra anatómica: cuerpo acinturado, arco neural, espinosa y transversas."""
    fwd = tang.normalized()  # apunta hacia craneal (-Y)
    right = Vector((1.0, 0.0, 0.0))
    up = right.cross(fwd)
    if up.z < 0:
        up = -up
    up.normalize()

    if region == "cervical":
        largo = 0.0115
        r_body = 0.0056 if idx == 0 else 0.0050
        h_spin = 0.004 if idx == 0 else (0.0115 if idx == 1 else 0.0075 + idx * 0.0008)
        ang_spin = -10.0 if idx <= 1 else -25.0
        w_trans = 0.0175 if idx == 0 else (0.0115 if idx == 1 else 0.0105)
    elif region == "thoracic":
        largo = 0.0112
        r_body = 0.0052
        # Apófisis espinosas prominentes en la cruz (T1..T7), decrecen hacia T11 anticlinal
        if idx < 5:
            h_spin = 0.0195 - idx * 0.0006
            ang_spin = -34.0 - idx * 2.5
        elif idx < 10:
            h_spin = 0.0165 - (idx - 5) * 0.0014
            ang_spin = -44.0 + (idx - 5) * 6.5
        else:
            h_spin = 0.0105
            ang_spin = 6.0 if idx >= 11 else 0.0  # T11 anticlinal, T12-T13 inclinan hacia adelante
        w_trans = 0.0095
    elif region == "lumbar":
        largo = 0.0158
        r_body = 0.0066
        h_spin = 0.0118
        ang_spin = 16.0  # espinosas lumbares anchas inclinadas cranealmente
        w_trans = 0.0145 + (idx / 6.0) * 0.0030
    elif region == "sacral":
        largo = 0.0105
        r_body = 0.0062 - idx * 0.0007
        h_spin = 0.0075 - idx * 0.0012
        ang_spin = -15.0
        w_trans = 0.0140 - idx * 0.0025
    else:  # caudal
        t = idx / 17.0
        largo = 0.0145 * (1.0 - 0.35 * t)
        r_body = 0.0042 * (1.0 - 0.58 * t)
        h_spin = 0.0028 * max(0.0, 1.0 - t * 2.4)
        ang_spin = -20.0
        w_trans = 0.0068 * max(0.0, 1.0 - t * 2.0)

    # 1. Cuerpo vertebral acinturado (forma de carrete anatómico)
    p0 = centro - fwd * (largo * 0.48)
    p1 = centro + fwd * (largo * 0.48)
    est = [
        (p0, r_body * 1.06, r_body * 0.96),
        (p0.lerp(p1, 0.25), r_body * 0.86, r_body * 0.82),
        (centro, r_body * 0.80, r_body * 0.78),
        (p0.lerp(p1, 0.75), r_body * 0.86, r_body * 0.82),
        (p1, r_body * 1.06, r_body * 0.96),
    ]
    _tubo_perfil(bm, est, segs=10, mat_idx=0, up_hint=up)

    # Disco intervertebral sutil (cartílago) en la cara caudal
    if region != "sacral":
        _esfera_elipsoide(bm, p0 - fwd * 0.0008, r_body * 0.96, 0.0016, r_body * 0.88,
                          mat_idx=1, subdiv=1)

    # 2. Arco neural dorsal (cierra el canal espinal sobre el cuerpo)
    if region != "caudal" or idx < 5:
        centro_arco = centro + up * (r_body * 1.05)
        _esfera_elipsoide(bm, centro_arco, r_body * 0.88, largo * 0.38, r_body * 0.62,
                          mat_idx=0, subdiv=1)

    # 3. Apófisis espinosa dorsal
    if h_spin > 0.0012:
        rad = math.radians(ang_spin)
        dir_sp = (up * math.cos(rad) + fwd * math.sin(rad)).normalized()
        base_sp = centro + up * (r_body * 1.15)
        punta_sp = base_sp + dir_sp * h_spin
        r_sp_x = 0.0016 if region != "lumbar" else 0.0020
        r_sp_y = 0.0036 if region in ("thoracic", "lumbar") else 0.0028
        _tubo_perfil(bm, [
            (base_sp, r_sp_x * 1.35, r_sp_y * 1.15),
            (base_sp.lerp(punta_sp, 0.55), r_sp_x, r_sp_y),
            (punta_sp, r_sp_x * 0.85, r_sp_y * 0.72),
        ], segs=8, mat_idx=0, up_hint=fwd)

    # 4. Apófisis transversas bilaterales (muy notorias en Atlas C1 y Lumbares L1..L7)
    if w_trans > 0.0015:
        for signo in (1, -1):
            base_t = centro + right * (signo * r_body * 0.72) + up * (r_body * 0.25)
            # En lumbares apuntan adelante-afuera-abajo; en Atlas C1 son alas anchas
            inclin_fwd = 0.42 if region == "lumbar" else (-0.15 if region == "cervical" else -0.10)
            inclin_up = -0.25 if region == "lumbar" else (0.0 if region == "cervical" else 0.22)
            dir_t = (right * signo + fwd * inclin_fwd + up * inclin_up).normalized()
            punta_t = base_t + dir_t * (w_trans - r_body * 0.55)
            _tubo_perfil(bm, [
                (base_t, 0.0024, 0.0028 if region != "cervical" else 0.0042),
                (punta_t, 0.0014, 0.0022 if region != "cervical" else 0.0036),
            ], segs=8, mat_idx=0, up_hint=up)


def _agregar_costilla(bm: bmesh.types.BMesh, par: int, rx: float, z_v: float,
                      es_esternal: bool, dy_v: float, vt: Vector, signo: int):
    """Costilla curva anatómica plana (cuerpo óseo + cartílago costal hacia el esternón)."""
    # Curva suave en 9 estaciones desde la vértebra torácica hasta el arco ventral/esternón
    p_dorsal = Vector((signo * 0.0055, vt.y, vt.z + 0.001))
    p_hombro = Vector((signo * rx * 0.72, vt.y + dy_v * 0.12, vt.z + 0.004))
    p_lat_sup = Vector((signo * rx * 1.00, vt.y + dy_v * 0.42, vt.z * 0.66 + z_v * 0.34))
    p_lat_inf = Vector((signo * rx * 0.96, vt.y + dy_v * 0.72, vt.z * 0.34 + z_v * 0.66))
    p_union_cart = Vector((signo * rx * 0.62, vt.y + dy_v * 0.95, z_v + 0.006))

    # Parte ósea de la costilla (sección aplanada medio-lateralmente)
    pts_oseos = A._muestrear_tramo([p_dorsal, p_hombro, p_lat_sup, p_lat_inf, p_union_cart], 10)
    r_espesor = 0.0015
    r_ancho = 0.0027 if par <= 9 else 0.0022
    est_osea = [(p, r_espesor, r_ancho) for p in pts_oseos]
    _tubo_perfil(bm, est_osea, segs=8, mat_idx=0, up_hint=Vector((0, 1, 0)))

    # Cartílago costal hacia el esternón (o hacia el arco costal en asternales 10..12)
    if es_esternal:
        t_est = (par - 1) / 8.0
        p_est = A.ESTERNON["manubrium"].lerp(A.ESTERNON["xiphoid"], t_est * 0.85)
        p_fin = Vector((signo * 0.0038, p_est.y, p_est.z))
        p_mid = p_union_cart.lerp(p_fin, 0.5) + Vector((signo * 0.004, 0.004, -0.005))
        pts_cart = A._muestrear_tramo([p_union_cart, p_mid, p_fin], 5)
        _tubo_perfil(bm, [(p, 0.0013, 0.0020) for p in pts_cart], segs=6, mat_idx=1, up_hint=Vector((0, 1, 0)))
    elif par <= 12:
        # Costillas falsas (10-12) se curvan cranealmente formando el arco costal
        p_arco = Vector((signo * rx * 0.34, vt.y + dy_v - 0.022, z_v - 0.005))
        pts_cart = A._muestrear_tramo([p_union_cart, p_union_cart.lerp(p_arco, 0.5) + Vector((0, 0, -0.003)), p_arco], 4)
        _tubo_perfil(bm, [(p, 0.0011, 0.0017) for p in pts_cart], segs=6, mat_idx=1, up_hint=Vector((0, 1, 0)))


def _construir_craneo(coleccion, mats) -> bpy.types.Object:
    """Cráneo felino 3D realista con neurocráneo, órbitas, arcos cigomáticos, nariz y dientes."""
    bm = bmesh.new()
    C = A.CRANEO

    # 1. Neurocráneo abovedado (bóveda parietal + occipital + frontal)
    centro_boveda = Vector((0.0, -0.228, 0.303))
    _esfera_elipsoide(bm, centro_boveda, rx=0.0265, ry=0.0325, rz=0.0225, mat_idx=0, subdiv=3)
    # Suavizar cara ventral de la bóveda para base craneal plana + cresta sagital sutil
    for v in bm.verts:
        if v.co.z < 0.283:
            v.co.z = 0.283 + (v.co.z - 0.283) * 0.30
        if v.co.y > -0.205 and v.co.z > 0.298:
            # Cresta nucal / inion
            w = max(0.0, 1.0 - abs(v.co.x) / 0.018)
            v.co.y += 0.0035 * w
            v.co.z += 0.0020 * w

    # 2. Hueso frontal y puente nasal (conectando frente -> stop -> punta nasal sobre abertura piriforme)
    est_nasal = [
        (Vector((0.0, -0.246, 0.312)), 0.0185, 0.0105),
        (Vector((0.0, -0.264, 0.306)), 0.0110, 0.0085),
        (Vector((0.0, -0.278, 0.298)), 0.0085, 0.0068),
        (Vector((0.0, -0.289, 0.292)), 0.0062, 0.0046),
    ]
    _tubo_perfil(bm, est_nasal, segs=12, mat_idx=0, up_hint=Vector((0, 0, 1)))

    # 3. Maxilar, premaxilar y paladar duro (base del hocico + arcada dental superior)
    est_max = [
        (Vector((0.0, -0.236, 0.282)), 0.0205, 0.0055),
        (Vector((0.0, -0.258, 0.281)), 0.0215, 0.0062),
        (Vector((0.0, -0.276, 0.281)), 0.0175, 0.0065),
        (Vector((0.0, -0.289, 0.280)), 0.0115, 0.0052),
    ]
    _tubo_perfil(bm, est_max, segs=12, mat_idx=0, up_hint=Vector((0, 0, 1)))

    # Paredes laterales de la abertura piriforme (fosa nasal ósea visible de frente!)
    for signo in (1, -1):
        _tubo_perfil(bm, [
            (Vector((signo * 0.0060, -0.289, 0.292)), 0.0018, 0.0022),
            (Vector((signo * 0.0072, -0.290, 0.285)), 0.0018, 0.0024),
            (Vector((signo * 0.0055, -0.290, 0.279)), 0.0020, 0.0024),
        ], segs=8, mat_idx=0, up_hint=Vector((0, -1, 0)))

    # 4. Estructuras bilaterales del cráneo: arcos cigomáticos, anillos orbitales y bullas timpánicas
    for signo in (1, -1):
        CL = A.lado(A.CRANEO_L, signo)
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        r_orb = A.OJO_L["radius"] * 1.18

        # Arco cigomático prominente (el rasgo más distintivo del cráneo felino!)
        pts_zig = A._muestrear_tramo([
            Vector((signo * 0.024, -0.214, 0.286)),
            CL["zygomatic_post"],
            CL["zygomatic_mid"],
            CL["zygomatic_ant"],
            Vector((signo * 0.014, -0.276, 0.285)),
        ], 10)
        _tubo_perfil(bm, [(p, 0.0022, 0.0044) for p in pts_zig], segs=8, mat_idx=0, up_hint=Vector((0, 0, 1)))

        # Anillo orbital superior y proceso postorbitario (en el gato la órbita casi cierra atrás)
        yaw = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        eje_ojo = Vector((math.sin(yaw), -math.cos(yaw), -0.04)).normalized()
        eje_up = Vector((0, 0, 1))
        eje_lat = eje_ojo.cross(eje_up).normalized()
        if eje_lat.x * signo < 0:
            eje_lat = -eje_lat
        eje_up = eje_lat.cross(eje_ojo).normalized()
        if eje_up.z < 0:
            eje_up = -eje_up

        # Arco orbital de -140° (infraorbitario) pasando por arriba hasta +15° (proceso postorbitario)
        pts_orb = []
        for k in range(13):
            ang = math.radians(-145.0 + (295.0 * k / 12.0))
            p = (ojo_c + eje_ojo * (r_orb * 0.14)
                 + eje_lat * (math.cos(ang) * r_orb * 0.96)
                 + eje_up * (math.sin(ang) * r_orb * 0.96))
            pts_orb.append((p, 0.0024, 0.0032))
        _tubo_perfil(bm, pts_orb, segs=8, mat_idx=0, up_hint=eje_ojo)

        # Proceso postorbitario inferior subiendo suavemente desde el arco cigomático hacia el anillo
        _tubo_perfil(bm, [
            (CL["zygomatic_mid"] + Vector((-signo * 0.002, -0.006, 0.002)), 0.0022, 0.0030),
            (CL["zygomatic_mid"] + Vector((-signo * 0.004, -0.009, 0.009)), 0.0016, 0.0022),
        ], segs=6, mat_idx=0, up_hint=Vector((0, -1, 0)))

        # Bulla timpánica (cápsula auditiva redondeada bajo el cráneo) y cóndilo occipital
        _esfera_elipsoide(bm, CL["auditory_bulla"], rx=0.0072, ry=0.0085, rz=0.0062, mat_idx=0, subdiv=2)
        _esfera_elipsoide(bm, Vector((signo * 0.009, -0.203, 0.286)), 0.0045, 0.0040, 0.0042, mat_idx=0, subdiv=1)

        # 5. Arcada dental superior (I3, C1 grande, P3 con carnicera, M1)
        piezas_sup = [
            # (x, y, z, largo, radio, alargado)
            (0.0018, -0.290, 0.277, 0.0024, 0.0007, 1.0),  # I1
            (0.0036, -0.289, 0.277, 0.0026, 0.0007, 1.0),  # I2
            (0.0056, -0.288, 0.277, 0.0030, 0.0008, 1.0),  # I3
            (0.0095, -0.284, 0.277, 0.0082, 0.0018, 1.0),  # Canino superior
            (0.0128, -0.277, 0.277, 0.0024, 0.0008, 1.3),  # P2
            (0.0155, -0.271, 0.277, 0.0044, 0.0012, 2.0),  # P3
            (0.0185, -0.263, 0.277, 0.0056, 0.0015, 2.5),  # P4 carnicera
        ]
        for x, y, z, largo, radio, alarg in piezas_sup:
            raiz = Vector((signo * x, y, z))
            dir_d = Vector((signo * 0.06, -0.05, -1.0)).normalized()
            tang = Vector((signo * 0.35, 1.0, 0.0)).normalized()
            curva = Vector((-signo * 0.0008, 0.0008, 0.0)) if largo > 0.006 else Vector()
            _diente_conico(bm, raiz, dir_d, largo, radio, alarg, tang, curva, mat_idx=2)

    return _finalizar_objeto(bm, "Hueso_Craneo", coleccion, mats)


def _construir_mandibula(coleccion, mats) -> bpy.types.Object:
    """Mandíbula inferior felina: ramas en V, cóndilo TMJ, apófisis coronoides y arcada inferior."""
    bm = bmesh.new()
    M = A.MANDIBULA

    # Sínfisis del mentón
    _esfera_elipsoide(bm, M["chin_symphysis"], 0.0075, 0.0045, 0.0042, mat_idx=0, subdiv=2)

    for signo in (1, -1):
        cond = M["condyle_L"].copy(); cond.x *= signo
        coro = M["coronoid_L"].copy(); coro.x *= signo
        ang = M["angular_L"].copy(); ang.x *= signo
        mid = M["body_mid_L"].copy(); mid.x *= signo
        chin_side = M["chin_symphysis"] + Vector((signo * 0.005, 0.002, 0.0))

        # Cuerpo horizontal mandibular (aplanado lateralmente)
        pts_cuerpo = A._muestrear_tramo([chin_side, mid, ang], 7)
        est_c = [(p, 0.0026, 0.0048) for p in pts_cuerpo]
        _tubo_perfil(bm, est_c, segs=8, mat_idx=0, up_hint=Vector((0, 0, 1)))

        # Rama ascendente hacia el cóndilo TMJ y apófisis coronoides alta (inserción temporal)
        _tubo_perfil(bm, [
            (ang, 0.0026, 0.0052),
            (ang.lerp(cond, 0.55) + Vector((0, -0.003, 0)), 0.0024, 0.0055),
            (cond, 0.0046, 0.0030),  # cóndilo cilíndrico transversal
        ], segs=8, mat_idx=0, up_hint=Vector((0, -1, 0)))

        # Apófisis coronoides triangular subiendo dentro del arco cigomático
        base_coro = ang.lerp(mid, 0.35) + Vector((0, 0, 0.004))
        _tubo_perfil(bm, [
            (base_coro, 0.0022, 0.0062),
            (base_coro.lerp(coro, 0.55), 0.0018, 0.0052),
            (coro, 0.0014, 0.0034),
        ], segs=8, mat_idx=0, up_hint=Vector((0, -1, 0)))

        # Cóndilo transversal articular
        _esfera_elipsoide(bm, cond, 0.0048, 0.0026, 0.0026, mat_idx=0, subdiv=1)

        # Arcada dental inferior (I3, C1 delante del superior, P2, M1 carnicera)
        piezas_inf = [
            (0.0015, -0.283, 0.268, 0.0018, 0.00055, 1.0),
            (0.0031, -0.282, 0.268, 0.0019, 0.00055, 1.0),
            (0.0048, -0.281, 0.268, 0.0021, 0.00060, 1.0),
            (0.0074, -0.279, 0.269, 0.0066, 0.00160, 1.0),  # Canino inferior
            (0.0124, -0.269, 0.270, 0.0032, 0.00100, 1.8),  # P3
            (0.0154, -0.262, 0.270, 0.0042, 0.00115, 2.1),  # P4
            (0.0182, -0.254, 0.271, 0.0050, 0.00130, 2.4),  # M1 carnicera
        ]
        for x, y, z, largo, radio, alarg in piezas_inf:
            raiz = Vector((signo * x, y, z))
            dir_d = Vector((signo * 0.14, -0.06, 1.0)).normalized()
            tang = Vector((signo * 0.30, 1.0, 0.0)).normalized()
            curva = Vector((-signo * 0.0008, 0.0008, 0.0)) if largo > 0.005 else Vector()
            _diente_conico(bm, raiz, dir_d, largo, radio, alarg, tang, curva, mat_idx=2)

    return _finalizar_objeto(bm, "Hueso_Mandibula", coleccion, mats)


def _construir_pelvis(coleccion, mats, segs_columna: dict) -> bpy.types.Object:
    """Pelvis anatómica 3D (alas ilíacas, acetábulo, isquion, pubis, agujero obturador) + Sacro."""
    bm = bmesh.new()

    # Sacro (S1-S3) fusionado en el centro
    for i, p in enumerate(A.VERTEBRAS_SACRAS):
        tang = (A.VERTEBRAS_LUMBARES[-1] - A.COLUMNA_HITOS["sacrum_end"]).normalized()
        _agregar_vertebra(bm, p, tang, "sacral", i)

    for signo in (1, -1):
        PL = A.lado(A.PELVIS_L, signo)
        # 1. Ala y cuerpo del Ilion (desde cresta ilíaca hasta acetábulo, aplanada en pala)
        p_crest = PL["iliac_crest"]
        p_mid_il = p_crest.lerp(PL["acetabulum"], 0.45) + Vector((signo * 0.002, 0.0, 0.004))
        est_ilion = [
            (p_crest + Vector((0, -0.005, 0.001)), 0.0025, 0.0115),
            (p_crest, 0.0032, 0.0140),
            (p_mid_il, 0.0038, 0.0110),
            (PL["acetabulum"], 0.0072, 0.0085),
        ]
        _tubo_perfil(bm, est_ilion, segs=10, mat_idx=0, up_hint=Vector((0, 0, 1)))

        # Unión sacroilíaca sólida
        _tubo_perfil(bm, [
            (PL["sacroiliac"] + Vector((-signo * 0.005, 0, 0)), 0.0045, 0.0065),
            (p_mid_il, 0.0042, 0.0065),
        ], segs=8, mat_idx=0, up_hint=Vector((0, 0, 1)))

        # 2. Acetábulo (copa articular de la cadera)
        _esfera_elipsoide(bm, PL["acetabulum"], 0.0078, 0.0082, 0.0080, mat_idx=0, subdiv=2)

        # 3. Isquion (desde acetábulo hasta la tuberosidad isquiática)
        est_isq = [
            (PL["acetabulum"], 0.0052, 0.0062),
            (PL["acetabulum"].lerp(PL["ischial_tub"], 0.55) + Vector((signo * 0.002, 0, 0.002)), 0.0038, 0.0055),
            (PL["ischial_tub"], 0.0055, 0.0072),
        ]
        _tubo_perfil(bm, est_isq, segs=8, mat_idx=0, up_hint=Vector((0, 0, 1)))

        # 4. Rama púbica (desde acetábulo hacia la sínfisis púbica) + rama isquiopúbica (crea agujero obturador!)
        p_sinf = PL["pubic_symph"]
        p_sinf_ant = p_sinf + Vector((signo * 0.003, -0.010, 0.004))
        p_sinf_post = p_sinf + Vector((signo * 0.003, 0.014, -0.001))
        _tubo_perfil(bm, [
            (PL["acetabulum"] + Vector((0, -0.002, -0.005)), 0.0034, 0.0042),
            (p_sinf_ant, 0.0030, 0.0036),
            (p_sinf + Vector((0, -0.009, 0.003)), 0.0032, 0.0038),
        ], segs=8, mat_idx=0, up_hint=Vector((0, 1, 0)))

        _tubo_perfil(bm, [
            (PL["ischial_tub"] + Vector((0, 0, -0.004)), 0.0036, 0.0042),
            (p_sinf_post, 0.0032, 0.0038),
            (p_sinf + Vector((0, 0.014, -0.001)), 0.0034, 0.0040),
        ], segs=8, mat_idx=0, up_hint=Vector((0, 1, 0)))

    # Puente de sínfisis púbica en plano medio
    _tubo_perfil(bm, [
        (A.PELVIS_L["pubic_symph"] + Vector((0, -0.010, 0.003)), 0.0055, 0.0034),
        (A.PELVIS_L["pubic_symph"] + Vector((0,  0.015, -0.001)), 0.0058, 0.0034),
    ], segs=8, mat_idx=1, up_hint=Vector((0, 0, 1)))

    return _finalizar_objeto(bm, "Hueso_Pelvis", coleccion, mats)


def _construir_escapula(coleccion, mats, signo: int, suf: str,
                        bvh_costillas=None) -> bpy.types.Object:
    """Escápula felina triangular con fosa subescapular cóncava adaptada al tórax, espina y acromion."""
    bm = bmesh.new()
    P = A.lado(A.PATA_DEL_L, signo)

    # Eje longitudinal de la escápula: hombro (glenoide) -> borde dorsal
    eje = (P["scapula_dorsal"] - P["shoulder"]).normalized()
    lat = Vector((signo, 0.0, 0.0))
    ant_post = eje.cross(lat).normalized()
    if ant_post.y > 0:
        ant_post = -ant_post  # apunta hacia adelante (-Y)
    lat = ant_post.cross(eje).normalized()
    if lat.x * signo < 0:
        lat = -lat

    # 1. Hoja triangular aplanada (15 anillos densos para ceñir con precisión las costillas sin cuerdas secantes)
    est_hoja = []
    # (fraccion_largo, semiespesor_lat, semiancho_craneo_caudal)
    perfil_ctrl = [
        (0.00, 0.0048, 0.0062),  # cavidad glenoidea
        (0.14, 0.0030, 0.0072),  # cuello escapular
        (0.32, 0.0022, 0.0124),
        (0.50, 0.0020, 0.0162),
        (0.68, 0.0019, 0.0178),
        (0.84, 0.0018, 0.0172),  # borde dorsal ancho
        (0.95, 0.0016, 0.0132),
        (1.00, 0.0012, 0.0078),
    ]
    # Submuestrear suavemente a 15 estaciones para que ninguna cara larga corte una costilla curva
    perfil_hoja = []
    for k_i in range(len(perfil_ctrl) - 1):
        t0, rl0, ra0 = perfil_ctrl[k_i]
        t1, rl1, ra1 = perfil_ctrl[k_i + 1]
        perfil_hoja.append((t0, rl0, ra0))
        perfil_hoja.append((0.5 * (t0 + t1), 0.5 * (rl0 + rl1), 0.5 * (ra0 + ra1)))
    perfil_hoja.append(perfil_ctrl[-1])
    for t, rl, ra in perfil_hoja:
        c = P["shoulder"].lerp(P["scapula_dorsal"], t) + ant_post * (0.0015 * math.sin(math.pi * t))
        est_hoja.append((c, rl, ra))
    _tubo_perfil(bm, est_hoja, segs=14, mat_idx=0, up_hint=ant_post)

    # 2. Espina escapular prominente (cresta lateral que sobresale hacia afuera y termina en acromion!)
    est_espina = []
    for t, h_lat, r_a in ((0.06, 0.0044, 0.0019), (0.30, 0.0040, 0.0016),
                          (0.62, 0.0034, 0.0014), (0.90, 0.0019, 0.0012)):
        c = P["shoulder"].lerp(P["scapula_dorsal"], t) + lat * h_lat
        est_espina.append((c, 0.0012, r_a))
    _tubo_perfil(bm, est_espina, segs=6, mat_idx=0, up_hint=ant_post)
    # Acromion saliente (hito palpable lateral del hombro)
    _esfera_elipsoide(bm, P["acromion"], 0.0028, 0.0032, 0.0026, mat_idx=0, subdiv=1)

    # 3. Contorneado anatómico de la fosa subescapular conservando el espesor real de la hoja (>= 2.2 mm)
    #    para que la cara medial jamás colapse ni invierta normales sobre la cara lateral/espina!
    bm.verts.ensure_lookup_table()
    # Registrar para cada vértice su desplazamiento lateral original respecto a la línea media de la hoja
    p_sh = P["shoulder"]
    v_eje_tot = P["scapula_dorsal"] - p_sh
    l2_eje = max(v_eje_tot.length_squared, 1e-8)
    espesor_lat: dict = {}
    for v in bm.verts:
        t_proj = min(1.0, max(0.0, (v.co - p_sh).dot(v_eje_tot) / l2_eje))
        x_centro = p_sh.x + v_eje_tot.x * t_proj
        # Verts mediales (hacia costillas) tienen offset 0; laterales preservan espesor real (>= 0.6 mm, sin colapsar!)
        dx_lat = signo * (v.co.x - x_centro)
        espesor_lat[v] = min(0.0008, max(0.0006, dx_lat)) if dx_lat > 0.0002 else 0.0

    c_el = A.TORAX_ELIPSOIDE["centro"]
    r_el = A.TORAX_ELIPSOIDE["radios"]
    rn_objetivo = 1.032
    for v in bm.verts:
        dy_n = (v.co.y - c_el.y) / r_el.y
        dz_n = (v.co.z - c_el.z) / r_el.z
        dx_n = (v.co.x - c_el.x) / r_el.x
        rn2 = dx_n * dx_n + dy_n * dy_n + dz_n * dz_n
        if rn2 < (rn_objetivo + 0.06) ** 2:
            rem = rn_objetivo * rn_objetivo - dy_n * dy_n - dz_n * dz_n
            if rem > 0.0:
                x_req = abs(c_el.x + signo * r_el.x * math.sqrt(rem)) + espesor_lat[v]
                if abs(v.co.x) < x_req:
                    v.co.x = signo * x_req

    # Refinamiento exacto contra la malla real de costillas preservando espesor lateral
    if bvh_costillas is not None:
        margen = 0.0034
        for _ in range(4):
            for v in bm.verts:
                loc, _, _, d = bvh_costillas.find_nearest(v.co)
                if loc is None:
                    continue
                m_v = margen + espesor_lat[v]
                if d < m_v or (signo * (v.co.x - loc.x) < m_v and abs(v.co.y - loc.y) < 0.010 and abs(v.co.z - loc.z) < 0.010):
                    v.co.x = signo * max(abs(v.co.x), abs(loc.x) + m_v)

    return _finalizar_objeto(bm, f"Hueso_Escapula{suf}", coleccion, mats)


def _construir_clavicula(coleccion, mats, signo: int, suf: str) -> bpy.types.Object:
    """Clavícula vestigial flotante felina (malla independiente colgada de `clavicle.L/.R`)."""
    bm = bmesh.new()
    P = A.lado(A.PATA_DEL_L, signo)
    p_c0, p_c1 = P["clavicle_med"], P["clavicle_lat"]
    _hueso_largo(bm, p_c0, p_c1, 0.0014, 0.0012, 0.0014,
                 curva=Vector((0, -0.0025, 0.001)), segs=8, mat_idx=0)
    return _finalizar_objeto(bm, f"Hueso_Clavicula{suf}", coleccion, mats)


def _construir_pata_delantera(coleccion, mats, signo: int, suf: str) -> dict[str, bpy.types.Object]:
    """Húmero, Radio+Ulna con olécranon, Carpo+Metacarpos y 4 dedos + dewclaw."""
    P = A.lado(A.PATA_DEL_L, signo)
    out = {}

    # 1. Húmero
    bm_h = bmesh.new()
    _esfera_elipsoide(bm_h, P["shoulder"] + Vector((-signo * 0.002, 0.002, 0.002)), 0.0072, 0.0078, 0.0074, mat_idx=0, subdiv=2)
    _hueso_largo(bm_h, P["shoulder"], P["elbow"], r_prox=0.0068, r_mid=0.0048, r_dist=0.0068,
                 curva=Vector((0.0, -0.0045, -0.002)), aplanamiento=0.88, segs=12, mat_idx=0)
    # Cóndilo / tróclea distal transversal del húmero
    _esfera_elipsoide(bm_h, P["elbow"], 0.0076, 0.0056, 0.0052, mat_idx=0, subdiv=2)
    out[f"humerus{suf}"] = _finalizar_objeto(bm_h, f"Hueso_Humero{suf}", coleccion, mats)

    # 2. Antebrazo: Radio (anterior-medial) + Ulna (posterior-lateral con olécranon prominente!)
    bm_f = bmesh.new()
    # Radio
    r_prox = P["elbow"] + Vector((-signo * 0.0018, -0.0032, -0.002))
    r_dist = P["carpus"] + Vector((-signo * 0.0020, -0.0022, 0.002))
    _hueso_largo(bm_f, r_prox, r_dist, r_prox=0.0044, r_mid=0.0036, r_dist=0.0052,
                 curva=Vector((0.0, -0.0025, 0.0)), aplanamiento=1.12, segs=10, mat_idx=0)
    # Ulna (desde la punta del olécranon detrás del codo hasta la apófisis estiloides lateral del carpo)
    u_dist = P["carpus"] + Vector((signo * 0.0028, 0.0020, 0.001))
    _hueso_largo(bm_f, P["olecranon"], u_dist, r_prox=0.0050, r_mid=0.0032, r_dist=0.0030,
                 curva=Vector((signo * 0.0015, 0.0028, 0.0)), aplanamiento=0.82, segs=10, mat_idx=0)
    _esfera_elipsoide(bm_f, P["olecranon"], 0.0042, 0.0052, 0.0046, mat_idx=0, subdiv=2)
    out[f"forearm{suf}"] = _finalizar_objeto(bm_f, f"Hueso_RadioUlna{suf}", coleccion, mats)

    # 3. Carpo + hueso accesorio carpiano + 4 metacarpos (II..V) + metacarpo I (dewclaw)
    bm_c = bmesh.new()
    _esfera_elipsoide(bm_c, P["carpus"], 0.0076, 0.0056, 0.0046, mat_idx=0, subdiv=2)
    # Hueso accesorio saliente hacia atrás (pisiforme)
    _tubo_perfil(bm_c, [
        (P["carpus"], 0.0028, 0.0032),
        (P["carpus_accessory"], 0.0026, 0.0030),
    ], segs=8, mat_idx=0)
    for _, dx_b, dy_b, dx_m, _, apoyo in A.DEDOS_DEL_L:
        p_prox = P["carpus"] + Vector((signo * dx_m * 0.72, -0.001 if apoyo else 0.002, -0.002))
        p_dist = P["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0 if apoyo else 0.011))
        _hueso_largo(bm_c, p_prox, p_dist, r_prox=0.0021, r_mid=0.0016, r_dist=0.0022,
                     curva=Vector((0, -0.0012, 0.0005)), segs=8, mat_idx=0)
    out[f"carpus{suf}"] = _finalizar_objeto(bm_c, f"Hueso_CarpoMetacarpo{suf}", coleccion, mats)

    # 4. Falanges de los 4 dedos de apoyo + dewclaw + falanges distales con garras
    bm_p = bmesh.new()
    for _, dx_b, dy_b, dx_m, largo_d, apoyo in A.DEDOS_DEL_L:
        p0 = P["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0 if apoyo else 0.011))
        p1 = p0 + Vector((signo * dx_m * 0.12, -largo_d * 0.50, -0.0025 if apoyo else -0.003))
        p2 = p0 + Vector((signo * dx_m * 0.22, -largo_d * 0.85, -0.0045 if apoyo else -0.005))
        p3 = p2 + Vector((0.0, -0.0048, -0.0012))  # falange ungueal / garra retraída
        _hueso_largo(bm_p, p0, p1, 0.0020, 0.0015, 0.0018, segs=8, mat_idx=0)
        _hueso_largo(bm_p, p1, p2, 0.0018, 0.0014, 0.0016, segs=8, mat_idx=0)
        _diente_conico(bm_p, p2, (p3 - p2).normalized(), 0.0060, 0.0012, alargado=0.65,
                       tangente=Vector((1, 0, 0)), curva=Vector((0, 0, -0.0028)), mat_idx=1)
    out[f"paw_front{suf}"] = _finalizar_objeto(bm_p, f"Hueso_DedosDel{suf}", coleccion, mats)
    return out


def _construir_pata_trasera(coleccion, mats, signo: int, suf: str) -> dict[str, bpy.types.Object]:
    """Fémur+Rótula, Tibia+Fíbula, Tarso+Calcáneo+Metatarsos y 4 dedos traseros."""
    H = A.lado(A.PATA_TRAS_L, signo)
    out = {}

    # 1. Fémur (cabeza esférica + cuello + trocánter mayor prominente + diáfisis + cóndilos + rótula)
    bm_t = bmesh.new()
    _esfera_elipsoide(bm_t, H["hip"], 0.0068, 0.0068, 0.0068, mat_idx=0, subdiv=2)
    # Cuello femoral hacia el trocánter mayor
    _tubo_perfil(bm_t, [(H["hip"], 0.0048, 0.0048), (H["trochanter"], 0.0062, 0.0066)], segs=8, mat_idx=0)
    _esfera_elipsoide(bm_t, H["trochanter"] + Vector((0, 0, 0.003)), 0.0052, 0.0062, 0.0065, mat_idx=0, subdiv=2)
    # Diáfisis robusta desde trocánter/cuello a rodilla
    f_prox = H["hip"].lerp(H["trochanter"], 0.72)
    _hueso_largo(bm_t, f_prox, H["knee"], r_prox=0.0066, r_mid=0.0056, r_dist=0.0076,
                 curva=Vector((signo * 0.001, -0.0038, 0.0)), aplanamiento=0.95, segs=12, mat_idx=0)
    # Cóndilos distales del fémur (rótula separada a su propio hueso/malla `Hueso_Rotula`)
    _esfera_elipsoide(bm_t, H["knee"], 0.0078, 0.0074, 0.0068, mat_idx=0, subdiv=2)
    out[f"thigh{suf}"] = _finalizar_objeto(bm_t, f"Hueso_Femur{suf}", coleccion, mats)

    # 1b. Rótula sesamoidea separada (guiada en arco troclear por `patella.L/.R`)
    bm_pat = bmesh.new()
    _esfera_elipsoide(bm_pat, H["patella"], 0.0038, 0.0028, 0.0052, mat_idx=0, subdiv=2)
    out[f"patella{suf}"] = _finalizar_objeto(bm_pat, f"Hueso_Rotula{suf}", coleccion, mats)

    # 2. Tibia (robusta con cresta tibial anterior) + Fíbula (fina lateral)
    bm_s = bmesh.new()
    _hueso_largo(bm_s, H["knee"], H["hock"], r_prox=0.0070, r_mid=0.0044, r_dist=0.0054,
                 curva=Vector((0.0, -0.0032, 0.0)), aplanamiento=0.90, segs=12, mat_idx=0)
    # Fíbula fina corriendo por el borde caudo-lateral
    fib_prox = H["knee"] + Vector((signo * 0.0058, 0.0045, -0.005))
    fib_dist = H["hock"] + Vector((signo * 0.0046, 0.0025, 0.002))
    _hueso_largo(bm_s, fib_prox, fib_dist, r_prox=0.0022, r_mid=0.0014, r_dist=0.0024,
                 curva=Vector((signo * 0.0010, 0.0015, 0.0)), segs=8, mat_idx=0)
    out[f"shin{suf}"] = _finalizar_objeto(bm_s, f"Hueso_TibiaFibula{suf}", coleccion, mats)

    # 3. Tarso + Calcáneo (gran palanca del talón) + 4 Metatarsos largos
    bm_hk = bmesh.new()
    _esfera_elipsoide(bm_hk, H["hock"], 0.0062, 0.0064, 0.0056, mat_idx=0, subdiv=2)
    # Calcáneo saliente atrás-arriba
    _hueso_largo(bm_hk, H["hock"] + Vector((0, 0.001, -0.004)), H["calcaneus"],
                 r_prox=0.0046, r_mid=0.0042, r_dist=0.0052, aplanamiento=0.82, segs=10, mat_idx=0)
    for _, dx_b, dy_b, dx_m, _, _ in A.DEDOS_TRAS_L:
        p_prox = H["hock"] + Vector((signo * dx_m * 0.65, -0.003, -0.005))
        p_dist = H["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0))
        _hueso_largo(bm_hk, p_prox, p_dist, r_prox=0.0024, r_mid=0.0019, r_dist=0.0024,
                     curva=Vector((0, -0.0015, 0.0)), segs=8, mat_idx=0)
    out[f"hock{suf}"] = _finalizar_objeto(bm_hk, f"Hueso_TarsoMetatarso{suf}", coleccion, mats)

    # 4. Falanges de los 4 dedos traseros + garras
    bm_p = bmesh.new()
    for _, dx_b, dy_b, dx_m, largo_d, _ in A.DEDOS_TRAS_L:
        p0 = H["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0))
        p1 = p0 + Vector((signo * dx_m * 0.12, -largo_d * 0.50, -0.0025))
        p2 = p0 + Vector((signo * dx_m * 0.22, -largo_d * 0.85, -0.0045))
        p3 = p2 + Vector((0.0, -0.0048, -0.0012))
        _hueso_largo(bm_p, p0, p1, 0.0022, 0.0016, 0.0019, segs=8, mat_idx=0)
        _hueso_largo(bm_p, p1, p2, 0.0019, 0.0015, 0.0017, segs=8, mat_idx=0)
        _diente_conico(bm_p, p2, (p3 - p2).normalized(), 0.0060, 0.0012, alargado=0.65,
                       tangente=Vector((1, 0, 0)), curva=Vector((0, 0, -0.0028)), mat_idx=1)
    out[f"paw_back{suf}"] = _finalizar_objeto(bm_p, f"Hueso_DedosTras{suf}", coleccion, mats)
    return out


def _construir_referencias_cabeza(coleccion, mats) -> dict[str, bpy.types.Object]:
    """Ojos y cartílagos auriculares (escutiforme + concha) para leer expresión en el esqueleto."""
    out = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        # Globo ocular
        bm_o = bmesh.new()
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        _esfera_elipsoide(bm_o, ojo_c, A.OJO_L["radius"], A.OJO_L["radius"], A.OJO_L["radius"],
                          mat_idx=3, subdiv=2)
        out[f"eye{suf}"] = _finalizar_objeto(bm_o, f"Ref_Ojo{suf}", coleccion, mats)

        # Cartílago escutiforme (en ear_scutiform) y concha auricular triangular (en ear_base)
        E = A.lado(A.OREJA_L, signo)
        bm_e = bmesh.new()
        _esfera_elipsoide(bm_e, E["scutiform"], 0.0042, 0.0052, 0.0022, mat_idx=1, subdiv=1)
        eje_up = (E["tip"] - E["base"]).normalized()
        eje_fwd = Vector((signo * 0.22, -0.97, 0.08)).normalized()
        eje_lat = eje_fwd.cross(eje_up).normalized()
        if eje_lat.x * signo < 0:
            eje_lat = -eje_lat
        eje_fwd = eje_up.cross(eje_lat).normalized()

        # Lámina cóncava estilizada del cartílago de la pinna (permite ver orientación de orejas!)
        niveles = [
            (0.00, 0.0135, 0.0050),
            (0.30, 0.0145, 0.0062),
            (0.65, 0.0102, 0.0044),
            (0.95, 0.0038, 0.0018),
        ]
        anillos = []
        n_arc = 8
        for t, w, prof in niveles:
            c = E["base"].lerp(E["tip"], t)
            ring = []
            for k in range(n_arc):
                # Semicírculo abierto hacia el frente (-Y)
                ang = math.radians(-10.0 + 200.0 * k / (n_arc - 1))
                p = c + eje_lat * (math.cos(ang) * w) - eje_fwd * (math.sin(ang) * prof)
                ring.append(bm_e.verts.new(p))
            anillos.append(ring)
        for r0, r1 in zip(anillos, anillos[1:]):
            for k in range(n_arc - 1):
                f = bm_e.faces.new((r0[k], r0[k + 1], r1[k + 1], r1[k]))
                f.material_index = 1
                f.smooth = True
        bmesh.ops.solidify(bm_e, geom=bm_e.faces[:], thickness=0.0014)
        out[f"ear_base{suf}"] = _finalizar_objeto(bm_e, f"Cartilago_Oreja{suf}", coleccion, mats)
    return out


# ================================================================================================
# ENSAMBLAJE MAESTRO DE LA CAPA 1 (ESQUELETO)
# ================================================================================================
def construir_esqueleto(coleccion: bpy.types.Collection,
                        materiales: list[bpy.types.Material]) -> dict[str, list[bpy.types.Object]]:
    """Construye el esqueleto completo y devuelve `{nombre_hueso_rig: [objetos_malla]}`."""
    segs = puntos_columna_rig()
    por_hueso: dict[str, list[bpy.types.Object]] = {}

    def registrar(hueso: str, obj: bpy.types.Object):
        por_hueso.setdefault(hueso, []).append(obj)

    # 1. Cráneo, mandíbula y referencias de ojos/orejas
    registrar("head", _construir_craneo(coleccion, materiales))
    registrar("jaw", _construir_mandibula(coleccion, materiales))
    for h, obj in _construir_referencias_cabeza(coleccion, materiales).items():
        registrar(h, obj)

    # 2. Pelvis + Sacro
    registrar("pelvis", _construir_pelvis(coleccion, materiales, segs))

    # 3. Columna vertebral (agrupada en una malla limpia por cada hueso espinal del rig)
    bms_espina: dict[str, bmesh.types.BMesh] = {}

    def _bm_de(hueso: str) -> bmesh.types.BMesh:
        if hueso not in bms_espina:
            bms_espina[hueso] = bmesh.new()
        return bms_espina[hueso]

    # Cervicales C1..C7 -> neck_1..4
    segs_cer = {k: v for k, v in segs.items() if k.startswith("neck_")}
    for i, p in enumerate(A.VERTEBRAS_CERVICALES):
        tang = (A.VERTEBRAS_CERVICALES[max(0, i - 1)] - A.VERTEBRAS_CERVICALES[min(6, i + 1)]).normalized()
        h = _hueso_mas_cercano(p, segs_cer)
        _agregar_vertebra(_bm_de(h), p, tang, "cervical", i)

    # Torácicas T1..T13 (vértebras rígidas por segmento `spine_thoracic_1..5`)
    segs_tor = {k: v for k, v in segs.items() if k.startswith("spine_thoracic_")}
    for i, p in enumerate(A.VERTEBRAS_TORACICAS):
        tang = (A.VERTEBRAS_TORACICAS[max(0, i - 1)] - A.VERTEBRAS_TORACICAS[min(12, i + 1)]).normalized()
        # Costilla 2 / T2 coherente con `spine_thoracic_5` (junto al manubrio)
        h = "spine_thoracic_5" if i <= 1 else _hueso_mas_cercano(p, segs_tor)
        _agregar_vertebra(_bm_de(h), p, tang, "thoracic", i)

    # Caja torácica continua (13 pares de costillas + cartílagos) y Esternón continuo con
    # skinning suave multi-hueso sobre `spine_thoracic_1..5` (elimina escalones esternales de 18 mm
    # y desprendimiento del cartílago de Costilla 2 en `13_arco_defensivo` y `08_estiramiento`).
    centros_tor = {k: 0.5 * (a.y + b.y) for k, (a, b) in segs_tor.items()}

    def _pesos_toracicos_y(y_val: float, sigma: float = 0.032) -> dict[str, float]:
        raw = {k: math.exp(-0.5 * ((y_val - yc) / sigma) ** 2) for k, yc in centros_tor.items()}
        tot = sum(raw.values()) or 1.0
        return {k: w / tot for k, w in raw.items() if w / tot > 0.01}

    # Esternón continuo (`Hueso_Esternon`): manubrio + 8 esternebras + xifoides en una sola malla
    bm_est = bmesh.new()
    pts_est = A._muestrear_tramo([A.ESTERNON["manubrium"], A.ESTERNON["mid"], A.ESTERNON["xiphoid"]], 17)
    est_perfiles = []
    for idx_e, pe in enumerate(pts_est):
        u_e = idx_e / (len(pts_est) - 1)
        # Ligero abultamiento en cada unión esternebral + manubrio algo más robusto
        onda = 1.0 + 0.14 * math.cos(2.0 * math.pi * (u_e * 8.0))
        r_base = 0.0034 if idx_e <= 1 else (0.0028 if idx_e < len(pts_est) - 1 else 0.0022)
        est_perfiles.append((pe, r_base * 1.28 * onda, r_base * onda))
    _tubo_perfil(bm_est, est_perfiles, segs=10, mat_idx=0, up_hint=Vector((0, 0, 1)))
    obj_esternon = _finalizar_objeto(bm_est, "Hueso_Esternon", coleccion, materiales)
    vgs_est = {k: obj_esternon.vertex_groups.new(name=k) for k in sorted(segs_tor.keys())}
    for v in obj_esternon.data.vertices:
        pesos = _pesos_toracicos_y(v.co.y, sigma=0.034)
        for k, w in pesos.items():
            vgs_est[k].add([v.index], w, "REPLACE")
    obj_esternon["esqueleto_armature_skin"] = True
    registrar("spine_thoracic_3", obj_esternon)

    # 13 pares de costillas + cartílagos (`Hueso_Costillas`) con anclaje vertebral exacto en dorsal
    # y transición suave hacia los pesos esternales en ventral/cartílago
    bm_cost = bmesh.new()
    meta_verts_cost: list[tuple[str, float, float]] = []  # (h_vert, z_dorsal, z_ventral) por vértice
    for i, p in enumerate(A.VERTEBRAS_TORACICAS):
        h_vert = "spine_thoracic_5" if i <= 1 else _hueso_mas_cercano(p, segs_tor)
        par, rx, z_v, es_est, dy_v = A.COSTILLAS_PERFIL[i]
        for signo in (1, -1):
            n_prev = len(bm_cost.verts)
            _agregar_costilla(bm_cost, par, rx, z_v, es_est, dy_v, p, signo)
            n_new = len(bm_cost.verts) - n_prev
            meta_verts_cost.extend([(h_vert, p.z, z_v)] * n_new)
    obj_costillas = _finalizar_objeto(bm_cost, "Hueso_Costillas", coleccion, materiales)
    vgs_cost = {k: obj_costillas.vertex_groups.new(name=k) for k in sorted(segs_tor.keys())}
    for v in obj_costillas.data.vertices:
        h_vert, z_d, z_v = meta_verts_cost[v.index]
        # alpha = 0 en cabeza costal dorsal (rígida en su vértebra), -> 1 en cartílago esternal
        denom = max(z_d - z_v, 0.015)
        alpha_v = max(0.0, min(1.0, (z_d - v.co.z) / denom))
        # Blend suave cuadrático para preservar rigidez en el arco costal dorsal/lateral
        blend = alpha_v * alpha_v
        pesos_y = _pesos_toracicos_y(v.co.y, sigma=0.034)
        combinado: dict[str, float] = {k: w * blend for k, w in pesos_y.items()}
        combinado[h_vert] = combinado.get(h_vert, 0.0) + (1.0 - blend)
        tot_w = sum(combinado.values()) or 1.0
        for k, w in combinado.items():
            if w / tot_w > 0.01:
                vgs_cost[k].add([v.index], w / tot_w, "REPLACE")
    obj_costillas["esqueleto_armature_skin"] = True
    registrar("spine_thoracic_3", obj_costillas)

    # Lumbares L1..L7 -> spine_lumbar_1..4
    segs_lum = {k: v for k, v in segs.items() if k.startswith("spine_lumbar_")}
    for i, p in enumerate(A.VERTEBRAS_LUMBARES):
        tang = (A.VERTEBRAS_LUMBARES[max(0, i - 1)] - A.VERTEBRAS_LUMBARES[min(6, i + 1)]).normalized()
        h = _hueso_mas_cercano(p, segs_lum)
        _agregar_vertebra(_bm_de(h), p, tang, "lumbar", i)

    # Caudales Cd1..Cd18 -> tail_01..12
    segs_cola = {k: v for k, v in segs.items() if k.startswith("tail_")}
    for i in range(18):
        p0, p1 = A.VERTEBRAS_CAUDALES[i], A.VERTEBRAS_CAUDALES[i + 1]
        pm = (p0 + p1) * 0.5
        tang = (p0 - p1).normalized()
        h = _hueso_mas_cercano(pm, segs_cola)
        _agregar_vertebra(_bm_de(h), pm, tang, "caudal", i)

    for h, bm_s in bms_espina.items():
        registrar(h, _finalizar_objeto(bm_s, f"Hueso_{h}", coleccion, materiales))

    # 4. Escápulas, clavículas y extremidades bilaterales
    from mathutils.bvhtree import BVHTree
    bvh_cost = BVHTree.FromPolygons(
        [v.co.copy() for v in obj_costillas.data.vertices],
        [tuple(p.vertices) for p in obj_costillas.data.polygons],
    )
    for suf, signo in ((".L", 1), (".R", -1)):
        registrar(f"scapula{suf}", _construir_escapula(coleccion, materiales, signo, suf, bvh_costillas=bvh_cost))
        registrar(f"clavicle{suf}", _construir_clavicula(coleccion, materiales, signo, suf))
        for h, obj in _construir_pata_delantera(coleccion, materiales, signo, suf).items():
            registrar(h, obj)
        for h, obj in _construir_pata_trasera(coleccion, materiales, signo, suf).items():
            registrar(h, obj)

    return por_hueso
