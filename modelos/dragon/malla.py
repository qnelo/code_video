"""Construcción procedural de mallas orgánicas del Dragón Chino (Lóng / 龍) - Iteración 2.

Corregido y afinado contra referencias reales de esculturas imperiales (`referencias/`):
- Órbitas oculares realmente abiertas en la malla con párpados superior e inferior esculpidos
  (ojos grandes y expresivos enmarcados bajo arcos superciliares óseos agresivos).
- Plano sagital X = 0 bloqueado tras la escultura (cero hendidura central tras Mirror).
- Cabeza esculpida con stop pronunciado, bulbo nasal bilobulado con fosas nasales prominentes y
  cóncavas, pómulos angulares y mandíbula inferior poderosa.
- Ranura labial real abierta + paladar, encías, piso bucal y garganta profunda de fuego.
- 48 dientes individuales (colmillos curvos imponentes, incisivos y molares serrados en ambas
  arcadas) + lengua larga bífida.
- Cuernos de ciervo (lùjiǎo) robustos y curvados en S, orejas lanceoladas anchas, bigotes
  sinuosos (lóngxū), cresta dorsal alta de 46 espinas y 4 manitos chiquititas imperiales de
  5 dedos prensiles con garras tipo águila.
"""
import math
import bmesh
import bpy
from mathutils import Matrix, Vector

from . import anatomia as A

N_SEG_MEDIA = 16  # 32 vértices por vuelta completa tras Mirror en X = 0


# ================================================================================================
# UTILIDADES GEOMÉTRICAS
# ================================================================================================
def _superelipse(theta: float, rx: float, rz_top: float, rz_bot: float,
                 exp_top: float = 2.0, exp_bot: float = 2.0,
                 cresta_dorsal: float = 0.0, aplanar_vientre: float = 0.0) -> tuple[float, float]:
    """Media sección transversal (theta en [0, pi]: 0=dorsal +Z, pi=ventral -Z)."""
    s = math.sin(theta)
    c = math.cos(theta)
    if c >= 0.0:
        p = exp_top
        dz = rz_top * (c ** (2.0 / p)) if c > 0.0 else 0.0
    else:
        p = exp_bot
        dz = -rz_bot * ((-c) ** (2.0 / p))
    x = rx * (s ** (2.0 / p)) if s > 0.0 else 0.0
    if cresta_dorsal != 0.0 and c > 0.65:
        t = (c - 0.65) / 0.35
        dz += cresta_dorsal * (t ** 2.2)
    if aplanar_vientre != 0.0 and c < -0.58:
        t = (-c - 0.58) / 0.42
        dz += aplanar_vientre * (t ** 1.5)
    return x, dz


def _marco_tangente(tangent: Vector) -> tuple[Vector, Vector, Vector]:
    fwd = tangent.normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = fwd.cross(right)
    if up.length < 1e-6:
        up = Vector((0.0, 0.0, 1.0))
    else:
        up.normalize()
    return right, fwd, up


def _marco_tubo(tangent: Vector, up_hint: Vector = Vector((0.0, 0.0, 1.0))) -> tuple[Vector, Vector]:
    t = tangent.normalized()
    h = up_hint if abs(t.dot(up_hint)) < 0.92 else Vector((1.0, 0.0, 0.0))
    u = t.cross(h).normalized()
    v = u.cross(t).normalized()
    return u, v


def _construir_tubo(bm: bmesh.types.BMesh, puntos: list[Vector], radios: list[float],
                    n_lados: int = 8, tapar_inicio: bool = True, tapar_fin: bool = True,
                    escala_v: float = 1.0, anillo_mod=None, layer_tags: dict | None = None):
    anillos = []
    n = len(puntos)
    for i, (p, r) in enumerate(zip(puntos, radios)):
        if i == 0:
            tang = (puntos[1] - puntos[0]).normalized()
        elif i == n - 1:
            tang = (puntos[-1] - puntos[-2]).normalized()
        else:
            tang = (puntos[i + 1] - puntos[i - 1]).normalized()
        u, v = _marco_tubo(tang)
        ring = []
        for k in range(n_lados):
            ang = 2.0 * math.pi * k / n_lados
            r_eff = r * (anillo_mod(i, k, ang) if anillo_mod else 1.0)
            pos = p + u * (r_eff * math.cos(ang)) + v * (r_eff * escala_v * math.sin(ang))
            vert = bm.verts.new(pos)
            if layer_tags:
                for lay, val in layer_tags.items():
                    vert[lay] = val
            ring.append(vert)
        anillos.append(ring)

    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(n_lados):
            k2 = (k + 1) % n_lados
            bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))

    if tapar_inicio:
        c0 = bm.verts.new(puntos[0])
        if layer_tags:
            for lay, val in layer_tags.items():
                c0[lay] = val
        for k in range(n_lados):
            k2 = (k + 1) % n_lados
            bm.faces.new((c0, anillos[0][k2], anillos[0][k]))

    if tapar_fin:
        tang_f = (puntos[-1] - puntos[-2]).normalized()
        c1 = bm.verts.new(puntos[-1] + tang_f * max(0.002, radios[-1] * 0.45))
        if layer_tags:
            for lay, val in layer_tags.items():
                c1[lay] = val
        for k in range(n_lados):
            k2 = (k + 1) % n_lados
            bm.faces.new((c1, anillos[-1][k], anillos[-1][k2]))
    return anillos


def _suave(a: float, b: float, x: float) -> float:
    if abs(b - a) < 1e-8:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _gauss(x: float, x0: float, sigma: float) -> float:
    d = (x - x0) / sigma
    return math.exp(-0.5 * d * d)


# ================================================================================================
# 1. CUERPO SERPENTINO + CUELLO EN S + CABEZA ESCULPIDA (MEDIA MALLA +X)
# ================================================================================================
def _secciones_eje_principal():
    secs = []

    # --- A. Cola serpentina ---
    n_cola = len(A.COLA_PUNTOS)
    for i in range(n_cola - 1, 0, -1):
        p = A.COLA_PUNTOS[i]
        r = A.COLA_RADIOS[i]
        t_dir = (A.COLA_PUNTOS[i - 1] - p).normalized()
        secs.append((
            f"tail_{i:02d}", p, t_dir,
            r * 0.96, r * 1.08, r * 0.92,
            2.05, 1.82,
            r * 0.16, r * 0.14, False,
        ))

    # --- B. Tronco musculoso ---
    tronco_specs = [
        (0.00, 0.200, 0.208, 0.180, 2.10, 1.78, 0.028, 0.028),  # pelvis
        (0.45, 0.232, 0.228, 0.198, 2.15, 1.76, 0.028, 0.032),  # cadera
        (1.00, 0.222, 0.215, 0.190, 2.10, 1.76, 0.026, 0.032),
        (1.65, 0.205, 0.200, 0.182, 2.05, 1.76, 0.024, 0.030),
        (2.35, 0.196, 0.195, 0.178, 2.02, 1.76, 0.024, 0.030),  # cintura
        (3.10, 0.202, 0.200, 0.182, 2.05, 1.75, 0.024, 0.030),
        (3.85, 0.218, 0.215, 0.196, 2.10, 1.74, 0.026, 0.032),
        (4.60, 0.238, 0.234, 0.214, 2.12, 1.73, 0.028, 0.034),
        (5.35, 0.258, 0.250, 0.228, 2.15, 1.73, 0.030, 0.034),
        (6.15, 0.272, 0.260, 0.236, 2.18, 1.74, 0.030, 0.032),  # pecho / hombros
        (6.95, 0.260, 0.248, 0.220, 2.15, 1.78, 0.028, 0.028),
        (7.55, 0.228, 0.224, 0.195, 2.10, 1.82, 0.024, 0.024),
        (8.00, 0.195, 0.198, 0.174, 2.05, 1.84, 0.022, 0.022),  # base cuello C7
    ]

    def _interp_cadena(pts, f):
        i0 = min(len(pts) - 2, max(0, int(math.floor(f))))
        frac = f - i0
        pos = pts[i0].lerp(pts[i0 + 1], frac)
        p_prev = pts[max(0, i0 - 1)]
        p_next = pts[min(len(pts) - 1, i0 + 2)]
        tang = (p_next - p_prev).normalized()
        return pos, tang

    for k, (f, rx, rzt, rzb, et, eb, cr, pv) in enumerate(tronco_specs):
        pos, tang = _interp_cadena(A.COLUMNA_PUNTOS, f)
        secs.append((f"trunk_{k:02d}", pos, tang, rx, rzt, rzb, et, eb, cr, pv, False))

    # --- C. Cuello serpentino erguido en S (14 anillos suaves) ---
    n_neck = 14
    for k in range(1, n_neck + 1):
        t = k / n_neck
        f = t * (len(A.CUELLO_PUNTOS) - 1)
        pos, tang = _interp_cadena(A.CUELLO_PUNTOS, f)
        rx = 0.188 * (1.0 - 0.24 * t) + 0.012 * math.sin(math.pi * t)
        rzt = 0.192 * (1.0 - 0.22 * t)
        rzb = 0.170 * (1.0 - 0.20 * t)
        secs.append((
            f"neck_{k:02d}", pos, tang,
            rx, rzt, rzb,
            2.05, 1.82,
            0.022 * (1.0 - 0.25 * t), 0.022, False,
        ))

    # --- D. Cabeza esculpida de dragón chino (15 secciones calibradas contra referencias!) ---
    # Nota: el cráneo se estrecha delante del ojo para crear el stop clásico y los ojos grandes
    # quedan bien visibles en sus cuencas abiertas (OJO_L = (0.140, -2.285, 1.655), r=0.049).
    cabeza_specs = [
        ("skull_occ",    Vector((0.0, -2.055, 1.622)), Vector((0.0, -0.97,  0.22)), 0.162, 0.150, 0.138, 2.10, 1.90, 0.016, 0.010),
        ("skull_back",   Vector((0.0, -2.125, 1.638)), Vector((0.0, -1.00,  0.08)), 0.192, 0.178, 0.155, 2.22, 1.95, 0.014, 0.008),
        ("skull_jaw_j",  Vector((0.0, -2.195, 1.635)), Vector((0.0, -1.00,  0.00)), 0.200, 0.186, 0.168, 2.28, 2.02, 0.010, 0.006),
        ("skull_eye_b",  Vector((0.0, -2.248, 1.630)), Vector((0.0, -1.00, -0.04)), 0.176, 0.178, 0.162, 2.25, 2.02, 0.006, 0.005),
        ("skull_eye_m",  Vector((0.0, -2.295, 1.618)), Vector((0.0, -1.00, -0.10)), 0.154, 0.168, 0.155, 2.18, 2.02, 0.004, 0.004),
        ("skull_eye_f",  Vector((0.0, -2.350, 1.594)), Vector((0.0, -0.99, -0.16)), 0.138, 0.132, 0.144, 2.10, 2.00, 0.004, 0.004),
        # Stop pronunciado del hocico (puente nasal más bajo, dejando la frente y ojos dominantes!)
        ("snout_stop",   Vector((0.0, -2.415, 1.564)), Vector((0.0, -0.99, -0.12)), 0.124, 0.098, 0.128, 2.10, 1.98, 0.005, 0.004),
        ("snout_mid1",   Vector((0.0, -2.485, 1.550)), Vector((0.0, -1.00, -0.06)), 0.118, 0.092, 0.120, 2.14, 1.96, 0.005, 0.004),
        ("snout_mid2",   Vector((0.0, -2.555, 1.544)), Vector((0.0, -1.00, -0.03)), 0.120, 0.092, 0.116, 2.18, 1.96, 0.004, 0.004),
        # Bulbo nasal elevado y ancho (icónico en ref_01, ref_02, ref_03, ref_05!)
        ("snout_bulb1",  Vector((0.0, -2.620, 1.546)), Vector((0.0, -1.00,  0.02)), 0.134, 0.108, 0.112, 2.28, 1.95, 0.002, 0.004),
        ("snout_nost1",  Vector((0.0, -2.675, 1.548)), Vector((0.0, -1.00,  0.02)), 0.138, 0.118, 0.106, 2.35, 1.94, 0.000, 0.004),
        ("snout_nost2",  Vector((0.0, -2.725, 1.542)), Vector((0.0, -1.00, -0.02)), 0.124, 0.104, 0.096, 2.28, 1.92, 0.000, 0.003),
        ("snout_front",  Vector((0.0, -2.762, 1.530)), Vector((0.0, -1.00, -0.04)), 0.094, 0.078, 0.078, 2.12, 1.90, 0.000, 0.002),
        ("snout_tip",    Vector((0.0, -2.790, 1.518)), Vector((0.0, -1.00, -0.05)), 0.052, 0.042, 0.042, 2.00, 1.90, 0.000, 0.000),
    ]
    for tup in cabeza_specs:
        secs.append((*tup, True))

    return secs


def _abrir_orbita_y_parpados(bm: bmesh.types.BMesh, layers: dict):
    """Abre un hueco real de órbita ocular en la media malla (+X) y extruye el anillo del párpado.

    Así el ojo grande (`OJO_L`) asoma limpio desde una cuenca profunda real, rodeado de párpados
    superior e inferior con grosor y borde escamado animable.
    """
    ojo_c = A.OJO_L["center"]
    ojo_r = A.OJO_L["radius"]
    yaw = math.radians(A.OJO_L["yaw_out_deg"])
    dir_mira = Vector((math.sin(yaw), -math.cos(yaw), -0.04)).normalized()

    bm.faces.ensure_lookup_table()
    # Seleccionar caras de la cabeza que tapan el globo ocular
    caras_ojo = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < -2.14 and c.x > 0.06:
            rel = c - ojo_c
            # Proyección perpendicular al eje de mirada (acepta caras cerca del ecuador del globo)
            proj = rel.dot(dir_mira)
            perp = (rel - dir_mira * proj).length
            if perp < ojo_r * 1.10 and proj > -ojo_r * 0.70:
                caras_ojo.append(f)

    if not caras_ojo:
        return

    bmesh.ops.delete(bm, geom=caras_ojo, context="FACES_ONLY")
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()

    # Encontrar el bucle de aristas abiertas recién formado alrededor del ojo (excluyendo X=0)
    borde_edges = []
    for e in bm.edges:
        if len(e.link_faces) == 1:
            v0, v1 = e.verts[0], e.verts[1]
            if v0.co.x > 0.02 and v1.co.x > 0.02:
                mid = (v0.co + v1.co) * 0.5
                if (mid - ojo_c).length < ojo_r * 2.4:
                    borde_edges.append(e)

    if len(borde_edges) < 4:
        return

    # Ordenar el anillo del párpado
    borde_verts = list({v for e in borde_edges for v in e.verts})
    borde_set = set(borde_verts)

    # Ajustar cada vértice del borde de órbita a un contorno almendrado pegado al globo saliente
    up_ojo = Vector((0.0, 0.0, 1.0))
    lat_ojo = up_ojo.cross(dir_mira).normalized()

    for v in borde_verts:
        rel = v.co - ojo_c
        u = rel.dot(lat_ojo)
        w = rel.dot(up_ojo)
        ang = math.atan2(w, u)
        # Contorno almendrado reptiliano pegado al ecuador del globo (domo convexo bien visible!)
        r_u = ojo_r * 1.10
        r_w = ojo_r * 0.99
        # Ligera inclinación fiera (comisura frontal más baja, trasera algo más alta)
        inclin = -0.006 * math.cos(ang)
        target = (
            ojo_c
            + lat_ojo * (r_u * math.cos(ang))
            + up_ojo * (r_w * math.sin(ang) + inclin)
            + dir_mira * (ojo_r * 0.16)
        )
        v.co = v.co.lerp(target, 0.90)
        # Marcar si pertenece al párpado superior (+1) o inferior (-1)
        v[layers["parpado"]] = 1.0 if math.sin(ang) >= 0.0 else -1.0

    # Empujar suavemente el 1-ring vecino hacia afuera para crear un reborde orbital convexo (sin fosa/cráter!)
    vecinos = set()
    for v in borde_verts:
        for e in v.link_edges:
            ov = e.other_vert(v)
            if ov not in borde_set and ov.co.x > 0.03:
                vecinos.add(ov)
    for v in vecinos:
        rel = v.co - ojo_c
        u = rel.dot(lat_ojo)
        w = rel.dot(up_ojo)
        proj = rel.dot(dir_mira)
        ang = math.atan2(w, u)
        rad_p = math.hypot(u, w)
        if rad_p > 1e-5:
            r_min = ojo_r * 1.28
            if rad_p < r_min:
                u *= r_min / rad_p
                w *= r_min / rad_p
        # Evitar hundimiento alrededor del ojo: elevar los vecinos hasta un reborde orbital limpio
        proj_obj = max(proj, ojo_r * 0.06)
        p_obj = ojo_c + lat_ojo * u + up_ojo * w + dir_mira * proj_obj
        v.co = v.co.lerp(p_obj, 0.55)

    # Extruir el borde del párpado hacia adentro de la cuenca (2 anillos: labio del párpado + cuenca interna)
    ret1 = bmesh.ops.extrude_edge_only(bm, edges=borde_edges)
    nuevos_v1 = [g for g in ret1["geom"] if isinstance(g, bmesh.types.BMVert)]
    nuevos_e1 = [g for g in ret1["geom"] if isinstance(g, bmesh.types.BMEdge)]
    # Solo el borde interno del párpado recibe el valor 2.0/-2.0 para el delineado fino (sin parche escalonado!)
    for v in borde_verts:
        v[layers["parpado"]] = 1.0 if (v.co.z - ojo_c.z) >= 0.0 else -1.0
    for v in nuevos_v1:
        rel = v.co - ojo_c
        dir_r = (rel - dir_mira * rel.dot(dir_mira))
        if dir_r.length > 1e-6:
            dir_r.normalize()
        v.co = ojo_c + dir_r * (ojo_r * 1.015) + dir_mira * (ojo_r * 0.04)
        v[layers["parpado"]] = 2.0 if (v.co.z - ojo_c.z) >= 0.0 else -2.0

    ret2 = bmesh.ops.extrude_edge_only(bm, edges=nuevos_e1)
    nuevos_v2 = [g for g in ret2["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in nuevos_v2:
        rel = v.co - ojo_c
        dir_r = (rel - dir_mira * rel.dot(dir_mira))
        if dir_r.length > 1e-6:
            dir_r.normalize()
        v.co = ojo_c + dir_r * (ojo_r * 0.86) - dir_mira * (ojo_r * 0.35)
        v[layers["parpado"]] = 2.0 if (v.co.z - ojo_c.z) >= 0.0 else -2.0


def _abrir_narinas(bm: bmesh.types.BMesh, layers: dict):
    """Abre un hueco real de fosa nasal en el bulbo del hocico (+X) con ala elevada y cavidad profunda."""
    nar_c_ref = A.NARINA_L["center"]
    nar_dir = A.NARINA_L["dir"]
    nar_r = A.NARINA_L["radius"]

    bm.faces.ensure_lookup_table()
    # Seleccionar las caras de la superficie externa del bulbo nasal más cercanas al punto objetivo
    candidatas = []
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < -2.61 and c.x > 0.022 and c.z > 1.545:
            # Preferir caras que miren hacia adelante-afuera-arriba (nar_dir)
            if f.normal.dot(nar_dir) > 0.10 or (c - nar_c_ref).length < 0.09:
                d = (c - nar_c_ref).length
                candidatas.append((d, f))
    candidatas.sort(key=lambda t: t[0])
    caras_nar = [f for _, f in candidatas[:2]]
    if not caras_nar:
        return

    # Centro real sobre la superficie de la malla para que el túnel jamás quede enterrado
    nar_c = sum((f.calc_center_median() for f in caras_nar), Vector()) / len(caras_nar)
    bmesh.ops.delete(bm, geom=caras_nar, context="FACES_ONLY")
    bm.edges.ensure_lookup_table()
    borde_edges = []
    for e in bm.edges:
        if len(e.link_faces) == 1:
            v0, v1 = e.verts[0], e.verts[1]
            if v0.co.x > 0.012 and v1.co.x > 0.012:
                mid = (v0.co + v1.co) * 0.5
                if (mid - nar_c).length < 0.095:
                    borde_edges.append(e)
    if len(borde_edges) < 3:
        return

    # Ala nasal abultada y elevada alrededor de la abertura (rasgo muy marcado del Lóng)
    u_n, v_n = _marco_tubo(nar_dir)
    borde_verts = list({v for e in borde_edges for v in e.verts})
    for v in borde_verts:
        rel = v.co - nar_c
        du, dv = rel.dot(u_n), rel.dot(v_n)
        ang = math.atan2(dv, du)
        objetivo = (
            nar_c
            + u_n * (nar_r * 1.15 * math.cos(ang))
            + v_n * (nar_r * 0.90 * math.sin(ang))
            + nar_dir * 0.022
        )
        v.co = v.co.lerp(objetivo, 0.78)

    # Extruir el borde hacia adentro formando un verdadero conducto nasal profundo y oscuro
    ret1 = bmesh.ops.extrude_edge_only(bm, edges=borde_edges)
    nv1 = [g for g in ret1["geom"] if isinstance(g, bmesh.types.BMVert)]
    ne1 = [g for g in ret1["geom"] if isinstance(g, bmesh.types.BMEdge)]
    for v in nv1:
        v.co = v.co.lerp(nar_c, 0.25) - nar_dir * 0.020
        v[layers["parpado"]] = 3.0  # marca interna de cavidad nasal (slot 2)

    ret2 = bmesh.ops.extrude_edge_only(bm, edges=ne1)
    nv2 = [g for g in ret2["geom"] if isinstance(g, bmesh.types.BMVert)]
    for v in nv2:
        v.co = nar_c - nar_dir * 0.068 + (v.co - nar_c) * 0.42
        v[layers["parpado"]] = 3.0
    c_fondo = bm.verts.new(nar_c - nar_dir * 0.075)
    c_fondo[layers["parpado"]] = 3.0
    for e in [g for g in ret2["geom"] if isinstance(g, bmesh.types.BMEdge)]:
        try:
            bm.faces.new((e.verts[0], e.verts[1], c_fondo))
        except ValueError:
            pass


def _construir_eje_y_esculpir(bm: bmesh.types.BMesh, layers: dict):
    """Construye la media malla longitudinal (+X) y esculpe los rasgos de dragón chino."""
    secciones = _secciones_eje_principal()
    anillos = []
    verts_centro = set()

    centros = [s[1] for s in secciones]
    dist_acum = [0.0]
    for a, b in zip(centros, centros[1:]):
        dist_acum.append(dist_acum[-1] + (b - a).length)
    largo_total = max(1e-6, dist_acum[-1])

    for s_idx, (nombre, centro, tang, rx, rzt, rzb, et, eb, cresta, plano_v, es_cab) in enumerate(secciones):
        right, fwd, up = _marco_tangente(tang)
        s_norm = 1.0 - (dist_acum[s_idx] / largo_total)
        anillo = []
        for i in range(N_SEG_MEDIA + 1):
            theta = math.pi * (i / N_SEG_MEDIA)
            x, dz = _superelipse(theta, rx, rzt, rzb, et, eb, cresta, plano_v)
            if i == 0 or i == N_SEG_MEDIA:
                x = 0.0
            pos = centro + right * x + up * dz
            v = bm.verts.new(pos)
            v[layers["s"]] = s_norm
            v[layers["theta"]] = i / N_SEG_MEDIA
            v[layers["region"]] = 1.0 if es_cab else 0.0
            v[layers["parte"]] = 0.0
            v[layers["dedo"]] = -1.0
            v[layers["parpado"]] = 0.0
            if i == 0 or i == N_SEG_MEDIA:
                verts_centro.add(v)
            anillo.append(v)
        anillos.append((nombre, anillo))

    for (_, r0), (_, r1) in zip(anillos, anillos[1:]):
        for i in range(N_SEG_MEDIA):
            bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))

    # Tapas en X = 0 (punta de cola y punta del hocico)
    p_tail_tip = A.COLA_PUNTOS[-1] + (A.COLA_PUNTOS[-1] - A.COLA_PUNTOS[-2]).normalized() * 0.025
    v_tail_tip = bm.verts.new(Vector((0.0, p_tail_tip.y, p_tail_tip.z)))
    v_tail_tip[layers["s"]] = 1.0
    v_tail_tip[layers["theta"]] = 0.5
    v_tail_tip[layers["region"]] = 0.0
    v_tail_tip[layers["parte"]] = 0.0
    v_tail_tip[layers["dedo"]] = -1.0
    v_tail_tip[layers["parpado"]] = 0.0
    verts_centro.add(v_tail_tip)
    r_tail = anillos[0][1]
    for i in range(N_SEG_MEDIA):
        bm.faces.new((v_tail_tip, r_tail[i + 1], r_tail[i]))

    v_snout_tip = bm.verts.new(Vector((0.0, -2.812, 1.514)))
    v_snout_tip[layers["s"]] = 0.0
    v_snout_tip[layers["theta"]] = 0.5
    v_snout_tip[layers["region"]] = 1.0
    v_snout_tip[layers["parte"]] = 0.0
    v_snout_tip[layers["dedo"]] = -1.0
    v_snout_tip[layers["parpado"]] = 0.0
    verts_centro.add(v_snout_tip)
    r_snout = anillos[-1][1]
    for i in range(N_SEG_MEDIA):
        bm.faces.new((v_snout_tip, r_snout[i], r_snout[i + 1]))

    # --- Escultura analítica de cabeza, cejas óseas, narinas y placas ventrales ---
    nar_c = A.NARINA_L["center"]

    for v in bm.verts:
        p = v.co
        th = v[layers["theta"]]
        s_val = v[layers["s"]]
        en_centro = v in verts_centro

        # 1. Placas ventrales segmentadas (escudos abdominales visibles en silueta)
        if th > 0.70 and p.y > -2.14:
            mask_v = _suave(0.70, 0.82, th) * _suave(-2.14, -1.85, p.y) * _suave(0.96, 0.84, s_val)
            fase = s_val * 68.0 * 2.0 * math.pi
            relieve = (0.011 * math.sin(fase) + 0.004 * math.cos(2.0 * fase)) * mask_v
            p.z -= relieve

        # 2. Rasgos escultóricos agresivos de cabeza de dragón chino (p.y < -2.00)
        if p.y < -2.00:
            # 2a. Arcos superciliares óseos marcados (enmarcan el ojo sin enterrarlo en una cueva)
            g_brow = _gauss(p.y, -2.285, 0.085) * _gauss(p.x, 0.130, 0.055) * _gauss(p.z, 1.735, 0.052)
            if g_brow > 0.01:
                p.z += 0.058 * g_brow
                if not en_centro:
                    p.x += 0.030 * g_brow
                p.y -= 0.014 * g_brow

            # Cresta trasera de la ceja hacia el cuerno (continuidad fiera como ref_02 y ref_04)
            g_brow_bk = _gauss(p.y, -2.185, 0.075) * _gauss(p.x, 0.120, 0.050) * _gauss(p.z, 1.745, 0.050)
            if g_brow_bk > 0.01:
                p.z += 0.044 * g_brow_bk
                if not en_centro:
                    p.x += 0.024 * g_brow_bk

            # 2b. Valle profundo entre los arcos superciliares (frente escultural, no balón!)
            g_val = _gauss(p.y, -2.305, 0.085) * _gauss(p.x, 0.0, 0.052) * _suave(1.66, 1.75, p.z)
            if g_val > 0.01:
                p.z -= 0.036 * g_val

            # 2c. Cresta cigomática / pómulo angular bajo el ojo
            g_cheek = _gauss(p.y, -2.235, 0.085) * _gauss(p.x, 0.175, 0.055) * _gauss(p.z, 1.565, 0.050)
            if g_cheek > 0.01 and not en_centro:
                p.x += 0.024 * g_cheek
                p.z -= 0.010 * g_cheek

            # 2d. Ángulo mandibular fuerte y mentón prominente
            g_jaw = _gauss(p.y, -2.175, 0.075) * _gauss(p.x, 0.155, 0.058) * _gauss(p.z, 1.475, 0.055)
            if g_jaw > 0.01:
                if not en_centro:
                    p.x += 0.036 * g_jaw
                p.z -= 0.024 * g_jaw

            # 2e. Bulbo nasal bilobulado elevado + alas nasales + fosa nasal profunda y abierta!
            # Relieve general del bulbo nasal (arruga/corona dorsal del hocico del Lóng)
            g_bulbo = _gauss(p.y, -2.675, 0.065) * _gauss(p.x, 0.075, 0.058) * _gauss(p.z, 1.625, 0.055)
            if g_bulbo > 0.01:
                p.z += 0.044 * g_bulbo
                if not en_centro:
                    p.x += 0.026 * g_bulbo

            # Valle central entre los dos lóbulos de la nariz (bilobulado como ref_01/ref_03/ref_05)
            g_nval = _gauss(p.y, -2.690, 0.060) * _gauss(p.x, 0.0, 0.034) * _suave(1.56, 1.64, p.z)
            if g_nval > 0.01:
                p.z -= 0.028 * g_nval

            # Anillo elevado + cavidad cóncava profunda de cada fosa nasal
            d_nar = (p - nar_c).length
            if d_nar < 0.095:
                anillo_n = _gauss(d_nar, 0.048, 0.016)
                if not en_centro:
                    p.x += 0.024 * anillo_n
                p.z += 0.022 * anillo_n
                if d_nar < 0.036:
                    t_c = 1.0 - d_nar / 0.036
                    if not en_centro:
                        p.x -= 0.028 * (t_c ** 1.3)
                    p.y += 0.030 * (t_c ** 1.3)
                    p.z -= 0.016 * (t_c ** 1.3)

            # 2f. Labio superior festoneado (abultamiento muscular sobre colmillos y bigotes)
            g_can = _gauss(p.y, -2.625, 0.055) * _gauss(p.x, 0.110, 0.038) * _gauss(p.z, 1.535, 0.038)
            if g_can > 0.01 and not en_centro:
                p.x += 0.024 * g_can
                p.z += 0.010 * g_can

            # 2g. Aristas del puente nasal (dos crestas finas corriendo desde las cejas hacia la nariz)
            if -2.60 < p.y < -2.36 and p.z > 1.58:
                g_ridge = _gauss(p.x, 0.052, 0.022)
                p.z += 0.016 * g_ridge

        # 3. Musculatura de hombros y caderas
        if not en_centro:
            g_sh = _gauss(p.y, -0.68, 0.24) * _gauss(p.x, 0.22, 0.09) * _gauss(p.z, 0.66, 0.15)
            p.x += 0.026 * g_sh
            g_hp = _gauss(p.y, 1.24, 0.22) * _gauss(p.x, 0.20, 0.09) * _gauss(p.z, 0.62, 0.14)
            p.x += 0.022 * g_hp

        # GARANTÍA HERMÉTICA DE SIMETRÍA: ningún vértice central abandona X = 0
        if en_centro:
            p.x = 0.0

    # Abrir realmente la órbita ocular (párpados) y las fosas nasales (túnel de humo!)
    _abrir_orbita_y_parpados(bm, layers)
    _abrir_narinas(bm, layers)
    return anillos


# ================================================================================================
# 2. MANITOS CHIQUITITAS IMPERIALES CON 5 DEDOS PRENSILES (LADO +X, LUEGO MIRROR)
# ================================================================================================
def _construir_extremidad_con_dedos(bm: bmesh.types.BMesh, layers: dict, es_delantero: bool):
    """Brazo/pierna cortos y musculosos + palma ancha + 5 dedos imperiales prensiles en abanico."""
    parte_val = 1.0 if es_delantero else 2.0
    if es_delantero:
        d = A.BRAZO_L
        p_sh, p_el, p_wr, p_pm = d["shoulder"], d["elbow"], d["wrist"], d["palm"]
        p_root = Vector((0.165, p_sh.y, p_sh.z + 0.04))
        dedos = A.DEDOS_BRAZO_L
        s_base = 0.28
    else:
        d = A.PIERNA_L
        p_sh, p_el, p_wr, p_pm = d["hip"], d["knee"], d["ankle"], d["foot"]
        p_root = Vector((0.155, p_sh.y, p_sh.z + 0.03))
        dedos = A.DEDOS_PIERNA_L
        s_base = 0.56

    pts_limb = [
        p_root,
        p_sh,
        p_sh.lerp(p_el, 0.38),
        p_sh.lerp(p_el, 0.72),
        p_el,
        p_el.lerp(p_wr, 0.35),
        p_el.lerp(p_wr, 0.72),
        p_wr,
        p_pm,
    ]
    rads_limb = [
        0.118,  # inserción profunda en el torso
        0.108,  # hombro / muslo robusto
        0.092,
        0.076,
        0.066,  # codo / rodilla
        0.064,  # antebrazo poderoso (como ref_02 / ref_04)
        0.052,
        0.046,  # muñeca firme
        0.058,  # palma ensanchada
    ]
    tags_limb = {
        layers["s"]: s_base,
        layers["theta"]: 0.35,
        layers["region"]: 2.0,
        layers["parte"]: parte_val,
        layers["dedo"]: -1.0,
        layers["parpado"]: 0.0,
    }
    anillos_limb = _construir_tubo(
        bm, pts_limb, rads_limb, n_lados=12,
        tapar_inicio=True, tapar_fin=True, escala_v=0.88, layer_tags=tags_limb,
    )
    for v in anillos_limb[-1]:
        v.co.z = p_pm.z + (v.co.z - p_pm.z) * 0.58
        v.co.x = p_pm.x + (v.co.x - p_pm.x) * 1.24

    # Palma musculosa que integra suavemente el abanico de 5 dedos
    palm_pts = [
        p_wr.lerp(p_pm, 0.70),
        p_pm,
        p_pm + Vector((0.0, -0.044, -0.010)),
    ]
    palm_rads = [0.048, 0.064, 0.046]
    an_p = _construir_tubo(
        bm, palm_pts, palm_rads, n_lados=10,
        tapar_inicio=True, tapar_fin=True, escala_v=0.54, layer_tags=tags_limb,
    )
    for ring in an_p:
        for v in ring:
            v.co.z = max(0.020, v.co.z)

    # 5 dedos imperiales prensiles con nudillos marcados
    for idx_dedo, spec in enumerate(dedos):
        p0, p1, p2, p3 = spec["puntos"]
        r0, r1, r2, r3 = spec["radios"]
        pts_d = [
            p0.lerp(p_pm, 0.30),
            p0,
            p0.lerp(p1, 0.55),
            p1,                    # nudillo 1
            p1.lerp(p2, 0.55),
            p2,                    # nudillo 2
            p2.lerp(p3, 0.60),
            p3,                    # punta distal
        ]
        rads_d = [
            r0 * 1.12,
            r0 * 1.05,
            r0 * 0.88,
            r1 * 1.12,             # nudillo robusto (ref_04)
            r1 * 0.86,
            r2 * 1.10,
            r2 * 0.84,
            r3 * 0.90,
        ]
        tags_dedo = {
            layers["s"]: s_base + 0.02,
            layers["theta"]: 0.25,
            layers["region"]: 2.0,
            layers["parte"]: parte_val,
            layers["dedo"]: float(idx_dedo),
            layers["parpado"]: 0.0,
        }
        _construir_tubo(
            bm, pts_d, rads_d, n_lados=8,
            tapar_inicio=True, tapar_fin=True, escala_v=0.90, layer_tags=tags_dedo,
        )


# ================================================================================================
# 3. APERTURA REAL DE BOCA: RANURA LABIAL, PALADAR, ENCÍAS, PISO Y GARGANTA DE FUEGO
# ================================================================================================
def _abrir_boca_y_cavidad(cuerpo: bpy.types.Object):
    """Separa los labios hasta la comisura profunda y construye paladar, piso bucal y garganta."""
    mesh = cuerpo.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    lay_boca = bm.verts.layers.float.get("boca_parte") or bm.verts.layers.float.new("boca_parte")
    y_comisura = A.CABEZA["mouth_corner_y"]

    caras_sup = set()
    caras_inf = set()
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < y_comisura and 1.32 < c.z < 1.68:
            lz = A.labio_z(c)
            if c.z >= lz:
                caras_sup.add(f)
            else:
                caras_inf.add(f)

    aristas_corte = []
    for e in bm.edges:
        fs = list(e.link_faces)
        if len(fs) == 2:
            if (fs[0] in caras_sup and fs[1] in caras_inf) or (fs[1] in caras_sup and fs[0] in caras_inf):
                aristas_corte.append(e)

    if not aristas_corte:
        bm.free()
        return

    # Alinear los vértices de la línea labial exactamente sobre la curva suave `A.labio_z(v.co)`
    # ANTES de dividir las aristas: elimina cualquier diente de sierra en el borde de la boca!
    verts_labio = {v for e in aristas_corte for v in e.verts}
    for v in verts_labio:
        if v.co.y < y_comisura + 0.01:
            t_al = _suave(y_comisura + 0.01, -2.26, v.co.y)
            v.co.z = v.co.z + (A.labio_z(v.co) - v.co.z) * (0.88 * t_al)

    bmesh.ops.split_edges(bm, edges=aristas_corte)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    borde_sup_edges = []
    borde_inf_edges = []
    for e in bm.edges:
        if len(e.link_faces) == 1:
            f = e.link_faces[0]
            c = f.calc_center_median()
            if c.y < y_comisura + 0.03 and 1.35 < c.z < 1.62:
                lz = A.labio_z(c)
                if c.z >= lz:
                    borde_sup_edges.append(e)
                else:
                    borde_inf_edges.append(e)

    def _ordenar_cadena(edges):
        if not edges:
            return []
        adj = {}
        for e in edges:
            v0, v1 = e.verts[0], e.verts[1]
            adj.setdefault(v0, []).append(v1)
            adj.setdefault(v1, []).append(v0)
        extremos = [v for v, ns in adj.items() if len(ns) == 1]
        inicio = max(extremos, key=lambda v: v.co.x) if extremos else max(adj.keys(), key=lambda v: v.co.x)
        cadena = [inicio]
        visitados = {inicio}
        actual = inicio
        while True:
            siguientes = [v for v in adj.get(actual, []) if v not in visitados]
            if not siguientes:
                break
            nxt = siguientes[0]
            cadena.append(nxt)
            visitados.add(nxt)
            actual = nxt
        return cadena

    cad_sup = _ordenar_cadena(borde_sup_edges)
    cad_inf = _ordenar_cadena(borde_inf_edges)

    # Marcar EXPLÍCITAMENTE todos los vértices del borde labial superior (+1 -> 100% head)
    # y del borde labial inferior (-1 -> 100% jaw), evitando cualquier peso intermedio en la ranura!
    for v in cad_sup:
        if v.co.y < y_comisura - 0.015:
            v[lay_boca] = 1.0
    for v in cad_inf:
        if v.co.y < y_comisura - 0.015:
            v[lay_boca] = -1.0
    # También marcar los vértices de caras inmediatamente pegadas a la ranura (1 anillo de seguridad)
    for f in bm.faces:
        c = f.calc_center_median()
        if c.y < y_comisura - 0.015 and 1.38 < c.z < 1.60:
            lz = A.labio_z(c)
            if abs(c.z - lz) < 0.032:
                val = 1.0 if c.z >= lz else -1.0
                for v in f.verts:
                    if abs(v[lay_boca]) < 0.5:
                        v[lay_boca] = val

    def _extruir_cavidad(cadena, es_superior: bool):
        if len(cadena) < 4:
            return
        signo_z = 1.0 if es_superior else -1.0
        tag_val = 1.0 if es_superior else -1.0
        factores = [
            (0.86, 0.015, signo_z * 0.012, 3),  # borde labial interno + encía
            (0.58, 0.048, signo_z * 0.032, 3),  # bóveda del paladar / piso lateral
            (0.26, 0.090, signo_z * 0.038, 4),  # fondo hacia la garganta
        ]
        prev = cadena
        for fx, oy, oz, mat_idx in factores:
            nuevo = []
            for v in cadena:
                p = v.co
                t_front = _suave(y_comisura + 0.01, -2.34, p.y)
                nx = p.x * (1.0 - (1.0 - fx) * t_front)
                ny = min(y_comisura + 0.04, p.y + oy * t_front)
                nz = p.z + oz * t_front
                nv = bm.verts.new(Vector((nx, ny, nz)))
                nv[lay_boca] = tag_val
                nuevo.append(nv)
            for i in range(len(prev) - 1):
                try:
                    vq = (prev[i], prev[i + 1], nuevo[i + 1], nuevo[i]) if es_superior else (prev[i], nuevo[i], nuevo[i + 1], prev[i + 1])
                    face = bm.faces.new(vq)
                    face.material_index = mat_idx
                except ValueError:
                    pass
            prev = nuevo

        centro_y = sum(v.co.y for v in prev) / len(prev)
        centro_z = sum(v.co.z for v in prev) / len(prev) + signo_z * 0.012
        v_centro = bm.verts.new(Vector((0.0, min(y_comisura + 0.06, centro_y + 0.06), centro_z)))
        v_centro[lay_boca] = tag_val
        for i in range(len(prev) - 1):
            try:
                vt = (prev[i], prev[i + 1], v_centro) if es_superior else (prev[i + 1], prev[i], v_centro)
                face = bm.faces.new(vt)
                face.material_index = 4
            except ValueError:
                pass

    _extruir_cavidad(cad_sup, es_superior=True)
    _extruir_cavidad(cad_inf, es_superior=False)

    # Túnel profundo de garganta (brilla al cargar el aliento de fuego)
    garg_pts = [
        Vector((0.0, -2.21, 1.505)),
        Vector((0.0, -2.12, 1.515)),
        Vector((0.0, -2.00, 1.520)),
        Vector((0.0, -1.88, 1.480)),
    ]
    garg_rads = [0.078, 0.072, 0.060, 0.038]
    an_g = _construir_tubo(
        bm, garg_pts, garg_rads, n_lados=12,
        tapar_inicio=False, tapar_fin=True, escala_v=0.82,
        layer_tags={lay_boca: 2.0},
    )
    garg_verts = {v for ring in an_g for v in ring}
    for f in bm.faces:
        if all(v in garg_verts for v in f.verts):
            f.normal_flip()
            f.material_index = 4

    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index not in (3, 4)])
    bm.to_mesh(mesh)
    bm.free()


# ================================================================================================
# 4. ATRIBUTOS DE SUPERFICIE, MATERIALES Y UVS
# ================================================================================================
def _asignar_regiones_y_atributos(cuerpo: bpy.types.Object):
    mesh = cuerpo.data
    ojo_l = A.OJO_L["center"]
    ojo_r = A.espejo_x(ojo_l)
    ojo_r_rad = A.OJO_L["radius"]
    nar_l = A.NARINA_L["center"]
    nar_r = A.espejo_x(nar_l)

    n_v = len(mesh.vertices)
    for aname, atype in (("dragon_s", "FLOAT"), ("dragon_theta", "FLOAT"),
                         ("dragon_region", "FLOAT"), ("rest_position", "FLOAT_VECTOR")):
        if mesh.attributes.get(aname) is None:
            mesh.attributes.new(aname, atype, "POINT")

    curva = A.linea_central_completa()
    seg_lens = [(b - a).length for a, b in zip(curva, curva[1:])]
    tot_len = sum(seg_lens)
    acum = [0.0]
    for l in seg_lens:
        acum.append(acum[-1] + l)

    parte_attr = mesh.attributes.get("parte")
    parp_attr = mesh.attributes.get("parpado")

    s_vals = [0.0] * n_v
    th_vals = [0.0] * n_v
    reg_vals = [0.0] * n_v
    rest_vals = [0.0] * (n_v * 3)

    for i, v in enumerate(mesh.vertices):
        p = v.co
        rest_vals[3 * i] = p.x
        rest_vals[3 * i + 1] = p.y
        rest_vals[3 * i + 2] = p.z

        mejor_d2 = 1e9
        mejor_s = 0.0
        mejor_c = curva[0]
        for k, (a, b) in enumerate(zip(curva, curva[1:])):
            ab = b - a
            l2 = ab.length_squared
            if l2 < 1e-10:
                continue
            t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
            q = a + ab * t
            d2 = (p - q).length_squared
            if d2 < mejor_d2:
                mejor_d2 = d2
                mejor_s = (acum[k] + seg_lens[k] * t) / tot_len
                mejor_c = q

        s_vals[i] = mejor_s
        rel = p - mejor_c
        ang = math.atan2(abs(rel.x), rel.z) / math.pi
        th_vals[i] = max(0.0, min(1.0, ang))

        es_ext = (parte_attr.data[i].value > 0.5) if parte_attr else False
        if es_ext:
            reg_vals[i] = 2.0
        elif p.y < -2.00:
            reg_vals[i] = 1.0
        else:
            reg_vals[i] = 0.0

    mesh.attributes["dragon_s"].data.foreach_set("value", s_vals)
    mesh.attributes["dragon_theta"].data.foreach_set("value", th_vals)
    mesh.attributes["dragon_region"].data.foreach_set("value", reg_vals)
    mesh.attributes["rest_position"].data.foreach_set("vector", rest_vals)

    for poly in mesh.polygons:
        if poly.material_index in (3, 4):
            continue
        c = poly.center
        v_ids = poly.vertices
        # Cavidad nasal profunda (slot 2): caras marcadas con parpado ≈ 3.0 o dentro del túnel nasal
        if parp_attr and sum(1 for vi in v_ids if parp_attr.data[vi].value > 2.4) >= 2:
            poly.material_index = 2
            continue
        if min((c - nar_l).length, (c - nar_r).length) < 0.026:
            poly.material_index = 2
            continue
        # Borde fino del párpado (slot 5): solo caras del anillo interno/cuenca (|parpado| > 1.5)
        if parp_attr and sum(1 for vi in v_ids if 1.4 < abs(parp_attr.data[vi].value) < 2.4) >= 2:
            poly.material_index = 5
            continue
        # Placas ventrales (slot 1)
        avg_th = sum(th_vals[vi] for vi in v_ids) / len(v_ids)
        avg_reg = sum(reg_vals[vi] for vi in v_ids) / len(v_ids)
        if avg_reg < 0.5 and avg_th > 0.70 and c.y > -2.14 and c.y < 4.05:
            poly.material_index = 1
        elif 0.5 <= avg_reg < 1.5 and c.z < 1.470 and abs(c.x) < 0.120 and c.y > -2.65:
            poly.material_index = 1
        else:
            poly.material_index = 0


def _crear_uvs_limpios(obj: bpy.types.Object):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")

    uv_melena = obj.data.uv_layers.new(name="UVMap_Melena")
    n_polys = len(obj.data.polygons)
    grid = math.ceil(math.sqrt(n_polys))
    cell = 1.0 / grid
    pad = cell * 0.14
    for idx, poly in enumerate(obj.data.polygons):
        gx, gy = idx % grid, idx // grid
        u0, v0 = gx * cell + pad, gy * cell + pad
        u1, v1 = (gx + 1) * cell - pad, (gy + 1) * cell - pad
        corners = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
        for li, loop_idx in enumerate(poly.loop_indices):
            uv_melena.data[loop_idx].uv = corners[li % 4]


# ================================================================================================
# 5. MALLAS ESPECIALIZADAS
# ================================================================================================
def _crear_cuernos(coleccion) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("Dragon_Cuernos")
    bm = bmesh.new()

    def _anillo_queratina(i, k, ang):
        return 1.0 + (0.11 if i in (1, 2, 3) else 0.0) * math.cos(4.0 * ang)

    for signo in (1.0, -1.0):
        pts = [Vector((p.x * signo, p.y, p.z)) for p, _ in A.CUERNO_L["tronco"]]
        rads = [r for _, r in A.CUERNO_L["tronco"]]
        pts_hi, rads_hi = [], []
        for (p0, r0), (p1, r1) in zip(zip(pts, rads), zip(pts[1:], rads[1:])):
            pts_hi.append(p0)
            rads_hi.append(r0)
            pts_hi.append(p0.lerp(p1, 0.5))
            rads_hi.append((r0 + r1) * 0.5)
        pts_hi.append(pts[-1])
        rads_hi.append(rads[-1])
        _construir_tubo(bm, pts_hi, rads_hi, n_lados=10, tapar_inicio=True, tapar_fin=True,
                        anillo_mod=_anillo_queratina)

        for rama in A.CUERNO_L["ramas"]:
            r_pts = [Vector((p.x * signo, p.y, p.z)) for p, _ in rama]
            r_rads = [r for _, r in rama]
            _construir_tubo(bm, r_pts, r_rads, n_lados=8, tapar_inicio=True, tapar_fin=True)

        # Espolones óseos faciales de dragón (crestas malares y arcos traseros de ceja, como ref_01 y ref_04!)
        espolones = [
            # Cresta trasera del arco superciliar
            [(0.148, -2.235, 1.740), (0.195, -2.145, 1.765), (0.228, -2.055, 1.778)],
            # Espolón cigomático superior (pómulo)
            [(0.192, -2.195, 1.590), (0.252, -2.110, 1.595), (0.295, -2.025, 1.605)],
            # Espolón cigomático inferior (ángulo de mandíbula)
            [(0.175, -2.170, 1.520), (0.232, -2.090, 1.515), (0.270, -2.015, 1.520)],
        ]
        for pts_e in espolones:
            e_pts = [Vector((x * signo, y, z)) for x, y, z in pts_e]
            _construir_tubo(bm, e_pts, [0.022, 0.014, 0.003], n_lados=6, tapar_inicio=True, tapar_fin=True, escala_v=0.65)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Dragon_Cuernos", mesh)
    coleccion.objects.link(obj)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return obj


def _crear_orejas(coleccion) -> bpy.types.Object:
    """Orejas / aletas auriculares anchas y lanceoladas (como ref_02 y ref_04)."""
    mesh = bpy.data.meshes.new("Dragon_Orejas")
    bm = bmesh.new()
    for signo in (1.0, -1.0):
        b = Vector((A.OREJA_L["base"].x * signo, A.OREJA_L["base"].y, A.OREJA_L["base"].z))
        m = Vector((A.OREJA_L["mid"].x * signo, A.OREJA_L["mid"].y, A.OREJA_L["mid"].z))
        t = Vector((A.OREJA_L["tip"].x * signo, A.OREJA_L["tip"].y, A.OREJA_L["tip"].z))
        pts = [b, b.lerp(m, 0.45), m, m.lerp(t, 0.55), t]
        rads = [0.048, 0.068, 0.064, 0.038, 0.006]
        _construir_tubo(bm, pts, rads, n_lados=8, tapar_inicio=True, tapar_fin=True, escala_v=0.34)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Dragon_Orejas", mesh)
    coleccion.objects.link(obj)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return obj


def _crear_bigotes(coleccion) -> bpy.types.Object:
    mesh = bpy.data.meshes.new("Dragon_Bigotes")
    bm = bmesh.new()

    def _submuestrear(pts, rads, pasos=3):
        out_p, out_r = [], []
        for i in range(len(pts) - 1):
            p0, p1 = pts[i], pts[i + 1]
            r0, r1 = rads[i], rads[i + 1]
            for s in range(pasos):
                f = s / pasos
                out_p.append(p0.lerp(p1, f))
                out_r.append(r0 + (r1 - r0) * f)
        out_p.append(pts[-1])
        out_r.append(rads[-1])
        return out_p, out_r

    for signo in (1.0, -1.0):
        pts1 = [Vector((p.x * signo, p.y, p.z)) for p in A.BIGOTE_L_PUNTOS]
        p_hi, r_hi = _submuestrear(pts1, A.BIGOTE_L_RADIOS, pasos=3)
        _construir_tubo(bm, p_hi, r_hi, n_lados=8, tapar_inicio=True, tapar_fin=True)
        pts2 = [Vector((p.x * signo, p.y, p.z)) for p in A.BIGOTE_SEC_L_PUNTOS]
        p2_hi, r2_hi = _submuestrear(pts2, A.BIGOTE_SEC_L_RADIOS, pasos=2)
        _construir_tubo(bm, p2_hi, r2_hi, n_lados=6, tapar_inicio=True, tapar_fin=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Dragon_Bigotes", mesh)
    coleccion.objects.link(obj)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return obj


def _crear_espinas_dorsales(coleccion) -> bpy.types.Object:
    """Cresta dorsal alta y dramática de 46 espinas curvadas hacia atrás (ref_02)."""
    mesh = bpy.data.meshes.new("Dragon_Espinas")
    bm = bmesh.new()

    curva = [A.CABEZA["occiput"]] + list(reversed(A.CUELLO_PUNTOS[:-1])) + list(reversed(A.COLUMNA_PUNTOS[:-1])) + A.COLA_PUNTOS[1:-1]
    seg_lens = [(b - a).length for a, b in zip(curva, curva[1:])]
    tot = sum(seg_lens)
    acum = [0.0]
    for l in seg_lens:
        acum.append(acum[-1] + l)

    n_espinas = 46
    for idx in range(n_espinas):
        u = (idx + 0.30) / n_espinas
        dist = u * tot
        seg_i = 0
        for k in range(len(seg_lens)):
            if dist <= acum[k + 1] or k == len(seg_lens) - 1:
                seg_i = k
                break
        f = (dist - acum[seg_i]) / max(1e-6, seg_lens[seg_i])
        base_c = curva[seg_i].lerp(curva[seg_i + 1], f)
        tang_back = (curva[seg_i + 1] - curva[seg_i]).normalized()
        right = Vector((1.0, 0.0, 0.0))
        up = right.cross(tang_back).normalized()
        if up.z < 0:
            up = -up

        if u < 0.24:
            r_cuerpo = 0.155 + 0.055 * (u / 0.24)
            alto = 0.190 + 0.075 * math.sin(math.pi * u / 0.24)  # cresta muy vistosa en el cuello!
        elif u < 0.56:
            r_cuerpo = 0.230 - 0.025 * ((u - 0.24) / 0.32)
            alto = 0.215 - 0.045 * ((u - 0.24) / 0.32)
        else:
            t_col = (u - 0.56) / 0.44
            r_cuerpo = 0.190 * (1.0 - 0.80 * t_col)
            alto = 0.165 * (1.0 - 0.80 * t_col)

        base = base_c + up * (r_cuerpo * 0.80)
        largo_base = alto * 0.48
        grosor = alto * 0.14
        pts_e = [
            base - tang_back * (largo_base * 0.12),
            base + up * (alto * 0.42) + tang_back * (alto * 0.18),
            base + up * (alto * 0.80) + tang_back * (alto * 0.48),
            base + up * (alto * 1.02) + tang_back * (alto * 0.85),
        ]
        anillos = []
        anchos_x = [grosor, grosor * 0.72, grosor * 0.38, 0.002]
        largos_y = [largo_base * 0.55, largo_base * 0.42, largo_base * 0.22, 0.003]
        for pe, ax, ly in zip(pts_e, anchos_x, largos_y):
            ring = []
            for k in range(6):
                ang = 2.0 * math.pi * k / 6
                pos = pe + right * (ax * math.sin(ang)) + tang_back * (ly * math.cos(ang))
                ring.append(bm.verts.new(pos))
            anillos.append(ring)
        for r0, r1 in zip(anillos, anillos[1:]):
            for k in range(6):
                k2 = (k + 1) % 6
                bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        tip_v = bm.verts.new(pts_e[-1] + tang_back * 0.015 + up * 0.010)
        for k in range(6):
            k2 = (k + 1) % 6
            bm.faces.new((tip_v, anillos[-1][k], anillos[-1][k2]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Dragon_Espinas", mesh)
    coleccion.objects.link(obj)
    sub = obj.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1
    return obj


def _agregar_diente(bm: bmesh.types.BMesh, base: Vector, direccion: Vector, largo: float,
                    radio_base: float, curva_atras: float = 0.22):
    d = direccion.normalized()
    atras = Vector((0.0, 1.0, 0.0))
    pts = [
        base - d * (largo * 0.22),  # raíz profunda en la encía
        base,
        base + d * (largo * 0.45) + atras * (largo * curva_atras * 0.35),
        base + d * (largo * 0.82) + atras * (largo * curva_atras * 0.80),
        base + d * largo + atras * (largo * curva_atras),
    ]
    rads = [radio_base * 0.94, radio_base, radio_base * 0.72, radio_base * 0.36, 0.0014]
    _construir_tubo(bm, pts, rads, n_lados=8, tapar_inicio=True, tapar_fin=True, escala_v=0.84)


def _crear_dentadura_y_lengua(coleccion):
    """Dentadura completa fiera de 48 piezas calibrada contra ref_02, ref_04 y ref_05 + lengua bífida."""
    # --- A. Arcada superior (26 dientes) ---
    m_sup = bpy.data.meshes.new("Dragon_Dientes_Sup")
    bm_sup = bmesh.new()

    for x in (-0.048, -0.028, -0.009, 0.009, 0.028, 0.048):
        y = -2.742 + abs(x) * 0.55
        z = A.labio_z(Vector((x, y, 0.0))) + 0.016
        _agregar_diente(bm_sup, Vector((x, y, z)), Vector((x * 0.25, -0.18, -1.0)), 0.036, 0.0078, 0.16)

    for signo in (1.0, -1.0):
        # Colmillo principal superior (imponente y curvo como ref_04 y ref_05!)
        y_c = -2.642
        z_c = A.labio_z(Vector((signo * 0.088, y_c, 0.0))) + 0.018
        _agregar_diente(bm_sup, Vector((signo * 0.088, y_c, z_c)), Vector((signo * 0.08, -0.06, -1.0)),
                        0.088, 0.0165, 0.26)
        # Colmillo secundario superior
        y_c2 = -2.586
        z_c2 = A.labio_z(Vector((signo * 0.094, y_c2, 0.0))) + 0.018
        _agregar_diente(bm_sup, Vector((signo * 0.094, y_c2, z_c2)), Vector((signo * 0.06, 0.0, -1.0)),
                        0.058, 0.0122, 0.24)
        # Premolares y molares serrados (8 por lado hacia la comisura)
        for k in range(8):
            t = k / 7.0
            ym = -2.536 + t * 0.305
            xm = signo * (0.090 + 0.024 * t)
            zm = A.labio_z(Vector((xm, ym, 0.0))) + 0.016
            largo = 0.048 - 0.015 * t + (0.006 if k % 2 == 0 else 0.0)
            rad = 0.0112 - 0.0028 * t
            _agregar_diente(bm_sup, Vector((xm, ym, zm)), Vector((signo * 0.05, 0.05, -1.0)),
                            largo, rad, 0.22)

    bmesh.ops.recalc_face_normals(bm_sup, faces=bm_sup.faces)
    bm_sup.to_mesh(m_sup)
    bm_sup.free()
    for p in m_sup.polygons:
        p.use_smooth = True
    dientes_sup = bpy.data.objects.new("Dragon_Dientes_Sup", m_sup)
    coleccion.objects.link(dientes_sup)

    # --- B. Arcada inferior (22 dientes) ---
    m_inf = bpy.data.meshes.new("Dragon_Dientes_Inf")
    bm_inf = bmesh.new()

    for x in (-0.040, -0.024, -0.008, 0.008, 0.024, 0.040):
        y = -2.710 + abs(x) * 0.55
        z = A.labio_z(Vector((x, y, 0.0))) - 0.016
        _agregar_diente(bm_inf, Vector((x, y, z)), Vector((x * 0.22, -0.14, 1.0)), 0.030, 0.0068, 0.14)

    for signo in (1.0, -1.0):
        # Colmillo inferior (encaja limpiamente delante/adentro del superior al cerrar!)
        y_ci = -2.670
        z_ci = A.labio_z(Vector((signo * 0.072, y_ci, 0.0))) - 0.016
        _agregar_diente(bm_inf, Vector((signo * 0.072, y_ci, z_ci)), Vector((signo * 0.06, -0.05, 1.0)),
                        0.070, 0.0140, 0.22)
        for k in range(7):
            t = k / 6.0
            ym = -2.565 + t * 0.310
            xm = signo * (0.075 + 0.022 * t)
            zm = A.labio_z(Vector((xm, ym, 0.0))) - 0.016
            largo = 0.042 - 0.014 * t
            rad = 0.0098 - 0.0022 * t
            _agregar_diente(bm_inf, Vector((xm, ym, zm)), Vector((signo * 0.04, 0.05, 1.0)),
                            largo, rad, 0.20)

    bmesh.ops.recalc_face_normals(bm_inf, faces=bm_inf.faces)
    bm_inf.to_mesh(m_inf)
    bm_inf.free()
    for p in m_inf.polygons:
        p.use_smooth = True
    dientes_inf = bpy.data.objects.new("Dragon_Dientes_Inf", m_inf)
    coleccion.objects.link(dientes_inf)

    # --- C. Lengua larga y flexible con surco central y punta bífida ---
    m_len = bpy.data.meshes.new("Dragon_Lengua")
    bm_len = bmesh.new()
    t_pts = [
        A.CABEZA["tongue_01"],
        A.CABEZA["tongue_01"].lerp(A.CABEZA["tongue_02"], 0.5),
        A.CABEZA["tongue_02"],
        A.CABEZA["tongue_02"].lerp(A.CABEZA["tongue_03"], 0.5),
        A.CABEZA["tongue_03"],
        A.CABEZA["tongue_03"].lerp(A.CABEZA["tongue_04"], 0.5),
        A.CABEZA["tongue_04"],
        A.CABEZA["tongue_tip"],
    ]
    t_rads = [0.048, 0.046, 0.042, 0.037, 0.032, 0.025, 0.018, 0.008]
    an_l = _construir_tubo(bm_len, t_pts, t_rads, n_lados=10, tapar_inicio=True, tapar_fin=True, escala_v=0.38)
    for ring in an_l:
        for v in ring:
            if abs(v.co.x) < 0.012 and v.co.z > 1.476:
                v.co.z -= 0.004
    p_tip = A.CABEZA["tongue_tip"]
    for signo in (1.0, -1.0):
        fork_pts = [
            p_tip + Vector((signo * 0.004, 0.012, 0.0)),
            p_tip + Vector((signo * 0.012, -0.018, 0.0)),
            p_tip + Vector((signo * 0.018, -0.042, 0.002)),
        ]
        _construir_tubo(bm_len, fork_pts, [0.008, 0.005, 0.0014], n_lados=6, escala_v=0.45)

    bmesh.ops.recalc_face_normals(bm_len, faces=bm_len.faces)
    bm_len.to_mesh(m_len)
    bm_len.free()
    for p in m_len.polygons:
        p.use_smooth = True
    lengua = bpy.data.objects.new("Dragon_Lengua", m_len)
    coleccion.objects.link(lengua)
    sub = lengua.modifiers.new("Subdivision", "SUBSURF")
    sub.levels = sub.render_levels = 1

    return dientes_sup, dientes_inf, lengua


def _crear_ojos_y_nictitantes(coleccion):
    ojos = []
    nicts = []
    rad = A.OJO_L["radius"]
    yaw = math.radians(A.OJO_L["yaw_out_deg"])
    pitch = math.radians(A.OJO_L["pitch_deg"])

    for suf, signo in ((".L", 1.0), (".R", -1.0)):
        centro = Vector((A.OJO_L["center"].x * signo, A.OJO_L["center"].y, A.OJO_L["center"].z))
        dir_mira = Vector((
            signo * math.sin(yaw) * math.cos(pitch),
            -math.cos(yaw) * math.cos(pitch),
            math.sin(pitch),
        )).normalized()
        rot_m = dir_mira.to_track_quat("Z", "Y").to_matrix().to_4x4()

        m = bpy.data.meshes.new(f"Dragon_Ojo{suf}")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=rad)
        bm.to_mesh(m)
        bm.free()
        for p in m.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(f"Dragon_Ojo{suf}", m)
        o.matrix_world = Matrix.Translation(centro) @ rot_m
        coleccion.objects.link(o)
        ojos.append(o)

        mn = bpy.data.meshes.new(f"Dragon_Nictitante{suf}")
        bmn = bmesh.new()
        bmesh.ops.create_uvsphere(bmn, u_segments=24, v_segments=14, radius=rad * 1.032)
        borrar = [v for v in bmn.verts if (v.co.x * signo > rad * 0.05) or (v.co.z < -rad * 0.20)]
        bmesh.ops.delete(bmn, geom=borrar, context="VERTS")
        bmn.to_mesh(mn)
        bmn.free()
        for p in mn.polygons:
            p.use_smooth = True
        on = bpy.data.objects.new(f"Dragon_Nictitante{suf}", mn)
        on.matrix_world = Matrix.Translation(centro) @ rot_m
        coleccion.objects.link(on)
        nicts.append(on)

    return ojos[0], ojos[1], nicts[0], nicts[1]


def _crear_garras(coleccion) -> bpy.types.Object:
    """20 garras robustas y curvadas en gancho tipo águila (ref_02 y ref_04)."""
    mesh = bpy.data.meshes.new("Dragon_Garras")
    bm = bmesh.new()
    lay_lim = bm.verts.layers.float.new("garra_lim")
    lay_ded = bm.verts.layers.float.new("garra_dedo")

    grupos = [
        (0.0, A.DEDOS_BRAZO_L, 1),
        (1.0, A.dedos_lado(A.DEDOS_BRAZO_L, -1), -1),
        (2.0, A.DEDOS_PIERNA_L, 1),
        (3.0, A.dedos_lado(A.DEDOS_PIERNA_L, -1), -1),
    ]
    for lim_id, dedos, signo in grupos:
        for idx_d, spec in enumerate(dedos):
            p_prev = spec["puntos"][-2]
            p_tip = spec["puntos"][-1]
            r_tip = spec["radios"][-1]
            dir_f = p_tip - p_prev
            dir_f.z = 0.0
            dir_f = dir_f.normalized() if dir_f.length > 1e-6 else Vector((0.0, -1.0, 0.0))
            largo = 0.068 if idx_d != 0 else 0.060
            # Gancho curvo de águila: sale alto en la raíz y cae afilado hacia el suelo
            pts = [
                p_tip - dir_f * 0.014 + Vector((0.0, 0.0, 0.002)),
                p_tip + dir_f * (largo * 0.28) + Vector((0.0, 0.0, 0.010)),
                p_tip + dir_f * (largo * 0.66) + Vector((0.0, 0.0, -0.002)),
                p_tip + dir_f * (largo * 0.94) + Vector((0.0, 0.0, -0.022)),
                p_tip + dir_f * (largo * 0.96) + Vector((0.0, 0.0, -0.036)),
            ]
            for pt in pts:
                pt.z = max(0.001, pt.z)
            rads = [r_tip * 0.96, r_tip * 0.84, r_tip * 0.56, r_tip * 0.24, 0.0014]
            _construir_tubo(
                bm, pts, rads, n_lados=6, tapar_inicio=True, tapar_fin=True, escala_v=1.30,
                layer_tags={lay_lim: lim_id, lay_ded: float(idx_d)},
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new("Dragon_Garras", mesh)
    coleccion.objects.link(obj)
    return obj


# ================================================================================================
# 6. ENSAMBLAJE PRINCIPAL DE MALLAS
# ================================================================================================
def construir_mallas(coleccion) -> dict:
    mesh = bpy.data.meshes.new("Dragon_Cuerpo")
    bm = bmesh.new()

    layers = {
        "s": bm.verts.layers.float.new("s"),
        "theta": bm.verts.layers.float.new("theta"),
        "region": bm.verts.layers.float.new("region"),
        "parte": bm.verts.layers.float.new("parte"),
        "dedo": bm.verts.layers.float.new("dedo"),
        "parpado": bm.verts.layers.float.new("parpado"),
    }

    _construir_eje_y_esculpir(bm, layers)
    _construir_extremidad_con_dedos(bm, layers, es_delantero=True)
    _construir_extremidad_con_dedos(bm, layers, es_delantero=False)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for _ in range(6):
        mesh.materials.append(None)

    cuerpo = bpy.data.objects.new("Dragon_Cuerpo", mesh)
    coleccion.objects.link(cuerpo)
    bpy.context.view_layer.objects.active = cuerpo
    cuerpo.select_set(True)

    mir = cuerpo.modifiers.new("Mirror", "MIRROR")
    mir.use_axis = (True, False, False)
    mir.use_mirror_merge = True
    mir.merge_threshold = 0.0015
    mir.use_clip = True
    bpy.ops.object.modifier_apply(modifier=mir.name)

    sm = cuerpo.modifiers.new("Relajar", "CORRECTIVE_SMOOTH")
    sm.factor = 0.20
    sm.iterations = 2
    sm.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=sm.name)

    sub_b = cuerpo.modifiers.new("Subd_Base", "SUBSURF")
    sub_b.levels = sub_b.render_levels = 1
    sub_b.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.modifier_apply(modifier=sub_b.name)

    for v in cuerpo.data.vertices:
        if v.co.z < 0.0:
            v.co.z = 0.0

    _abrir_boca_y_cavidad(cuerpo)
    _asignar_regiones_y_atributos(cuerpo)

    for p in cuerpo.data.polygons:
        p.use_smooth = True

    _crear_uvs_limpios(cuerpo)

    sub_v = cuerpo.modifiers.new("Subdivision", "SUBSURF")
    sub_v.levels = sub_v.render_levels = 1
    sub_v.uv_smooth = "NONE"
    sub_v.boundary_smooth = "PRESERVE_CORNERS"

    cuernos = _crear_cuernos(coleccion)
    orejas = _crear_orejas(coleccion)
    bigotes = _crear_bigotes(coleccion)
    espinas = _crear_espinas_dorsales(coleccion)
    dientes_sup, dientes_inf, lengua = _crear_dentadura_y_lengua(coleccion)
    ojo_l, ojo_r, nict_l, nict_r = _crear_ojos_y_nictitantes(coleccion)
    garras = _crear_garras(coleccion)

    return {
        "cuerpo": cuerpo,
        "cuernos": cuernos,
        "orejas": orejas,
        "bigotes": bigotes,
        "espinas": espinas,
        "dientes_sup": dientes_sup,
        "dientes_inf": dientes_inf,
        "lengua": lengua,
        "ojo_l": ojo_l,
        "ojo_r": ojo_r,
        "nict_l": nict_l,
        "nict_r": nict_r,
        "garras": garras,
    }
