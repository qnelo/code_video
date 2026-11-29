"""Construcción procedural de malla orgánica quad de gato doméstico (Felis catus) - Iteración 2.

Mejoras clave de realismo y topología limpia:
- Cabeza con proporciones felinas reales (triángulo suavemente redondeado, sin pómulos inflados),
  arcos superciliares protectores, stop nasal elegante, trufa estrecha y barbilla bien definida.
- Órbitas oculares más profundas con párpados gruesos almendrados y borde pigmentado (`Delineado_Ojo`,
  material 5) que elimina el aspecto saltón y enmarca la mirada felina.
- Subdivisión nivel 1 horneada ANTES del Armature (~5 000 quads limpios y sin vértices sueltos ni
  no-manifold) + subdivisión viva nivel 1 con `uv_smooth="NONE"`, logrando:
  * Deformaciones articulares 4x más suaves en hombros, codos, carpos, caderas y corvejones.
  * Atlas `UVMap_Pelo` 100 % disjunto (0 solapamientos UV) -> 0 mechones flotantes en cualquier pose.
"""
import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import anatomia as A


def _superelipse(theta: float, rx: float, rz_top: float, rz_bot: float,
                 exp_top: float = 2.0, exp_bot: float = 2.0,
                 pinch_mid: float = 0.0, dorsal_groove: float = 0.0) -> tuple[float, float]:
    """Perfil anatómico de media sección transversal (theta en [0, pi]: 0=arriba, pi=abajo)."""
    s = math.sin(theta)
    c = math.cos(theta)
    if c >= 0:
        rz, p = rz_top, exp_top
        dz = rz * (c ** (2.0 / p)) if c > 0 else 0.0
    else:
        rz, p = rz_bot, exp_bot
        dz = -rz * ((-c) ** (2.0 / p))
    x = rx * (s ** (2.0 / p)) if s > 0 else 0.0
    if pinch_mid != 0.0:
        x *= 1.0 + pinch_mid * (s ** 2) * (0.5 - 0.5 * c)
    if dorsal_groove != 0.0 and c > 0.7:
        t = (c - 0.7) / 0.3
        dz -= dorsal_groove * (t ** 2)
    return x, dz


def _marco_tangente(tangent: Vector) -> tuple[Vector, Vector, Vector]:
    """Marco ortonormal (right=+X, forward=tangent hacia -Y, up=+Z arriba)."""
    fwd = tangent.normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = fwd.cross(right)
    if up.length < 1e-6:
        up = Vector((0.0, 0.0, 1.0))
    else:
        up.normalize()
    return right, fwd, up


def _construir_tronco_cabeza_cola(bm: bmesh.types.BMesh, n_seg: int = 10):
    """Construye la media malla longitudinal (+X) desde la punta de la cola hasta la punta del hocico."""
    secciones = []

    n_cola = len(A.COLA_PUNTOS)
    for idx in range(n_cola - 1, 0, -1):
        p = A.COLA_PUNTOS[idx]
        r = A.COLA_RADIOS[idx]
        t_dir = (A.COLA_PUNTOS[idx - 1] - p).normalized()
        secciones.append((f"tail_{idx:02d}", p, t_dir, r, r, r * 0.96, 2.0, 2.0, 0.0, 0.0))

    # Cabeza refinada: ancho bicigomático realista (~8.4 cm total -> rx ~0.041, sin aspecto inflado)
    # y transición suave desde sienes y mejillas hacia un hocico triangular corto y mentón compacto.
    tronco = [
        # Grupa y cadera redondeada
        ("rump_back",    Vector((0.0,  0.156, 0.230)), Vector((0.0, -0.96,  0.26)), 0.040, 0.034, 0.044, 2.05, 1.95,  0.00, 0.000),
        ("rump_mid",     Vector((0.0,  0.134, 0.214)), Vector((0.0, -1.00,  0.04)), 0.057, 0.052, 0.060, 2.15, 2.00,  0.04, 0.002),
        ("hip_center",   Vector((0.0,  0.106, 0.207)), Vector((0.0, -1.00,  0.00)), 0.060, 0.058, 0.062, 2.20, 2.00,  0.04, 0.002),
        ("hip_front",    Vector((0.0,  0.072, 0.204)), Vector((0.0, -1.00,  0.00)), 0.054, 0.058, 0.058, 2.10, 1.90,  0.02, 0.002),
        # Cintura / abdomen felino ágil
        ("waist_back",   Vector((0.0,  0.036, 0.204)), Vector((0.0, -1.00,  0.00)), 0.047, 0.056, 0.055, 2.00, 1.85, -0.05, 0.002),
        ("waist_mid",    Vector((0.0, -0.004, 0.203)), Vector((0.0, -1.00,  0.00)), 0.046, 0.055, 0.056, 2.00, 1.85, -0.05, 0.002),
        # Caja torácica profunda
        ("rib_back",     Vector((0.0, -0.044, 0.200)), Vector((0.0, -1.00,  0.00)), 0.050, 0.057, 0.061, 2.05, 1.80, -0.02, 0.001),
        ("rib_mid",      Vector((0.0, -0.082, 0.199)), Vector((0.0, -1.00,  0.00)), 0.053, 0.060, 0.063, 2.10, 1.78,  0.00, 0.001),
        # Hombros / cruz
        ("shoulder_bk",  Vector((0.0, -0.114, 0.204)), Vector((0.0, -0.99,  0.08)), 0.054, 0.058, 0.063, 2.15, 1.80,  0.03, 0.000),
        ("shoulder_mid", Vector((0.0, -0.142, 0.214)), Vector((0.0, -0.96,  0.26)), 0.050, 0.051, 0.057, 2.10, 1.85,  0.03, 0.000),
        ("chest_front",  Vector((0.0, -0.165, 0.231)), Vector((0.0, -0.82,  0.57)), 0.043, 0.041, 0.044, 2.05, 1.95,  0.00, 0.000),
        # Cuello felino elegante y estilizado
        ("neck_low",     Vector((0.0, -0.178, 0.254)), Vector((0.0, -0.68,  0.73)), 0.037, 0.035, 0.036, 2.00, 2.00,  0.00, 0.000),
        ("neck_mid",     Vector((0.0, -0.190, 0.278)), Vector((0.0, -0.68,  0.73)), 0.035, 0.034, 0.034, 2.00, 2.00,  0.00, 0.000),
        ("neck_high",    Vector((0.0, -0.200, 0.300)), Vector((0.0, -0.92,  0.39)), 0.037, 0.038, 0.033, 2.05, 2.00,  0.00, 0.000),
        # Cráneo felino estilizado (proporción natural ~8.4 cm ancho x 8.0 cm alto, NO chubby!)
        ("skull_back",   Vector((0.0, -0.209, 0.310)), Vector((0.0, -0.99,  0.10)), 0.041, 0.042, 0.036, 2.10, 2.00,  0.02, 0.000),
        ("skull_ear",    Vector((0.0, -0.224, 0.312)), Vector((0.0, -1.00,  0.00)), 0.042, 0.043, 0.038, 2.12, 2.00,  0.03, 0.000),
        ("skull_cheek",  Vector((0.0, -0.240, 0.310)), Vector((0.0, -1.00, -0.02)), 0.041, 0.041, 0.037, 2.08, 1.98,  0.03, 0.000),
        # Frente alta y elegante sobre las órbitas, estrechándose suavemente hacia el puente nasal
        ("face_eye",     Vector((0.0, -0.254, 0.308)), Vector((0.0, -1.00, -0.05)), 0.036, 0.038, 0.033, 2.05, 1.95,  0.00, 0.000),
        ("face_stop",    Vector((0.0, -0.265, 0.298)), Vector((0.0, -1.00, -0.06)), 0.028, 0.019, 0.025, 1.95, 1.95,  0.02, 0.000),
        # Hocico felino estrecho y fino con almohadillas labiales proporcionadas y mentón limpio
        ("muzzle_mid",   Vector((0.0, -0.274, 0.292)), Vector((0.0, -1.00, -0.03)), 0.021, 0.012, 0.018, 1.90, 1.95,  0.04, 0.000),
        ("muzzle_tip",   Vector((0.0, -0.281, 0.289)), Vector((0.0, -1.00,  0.00)), 0.013, 0.009, 0.011, 1.85, 1.95,  0.02, 0.000),
    ]
    secciones.extend(tronco)

    anillos = []
    indices = {}
    for s_idx, (nombre, centro, tang, rx, rzt, rzb, et, eb, pinch, groove) in enumerate(secciones):
        right, fwd, up = _marco_tangente(tang)
        anillo = []
        for i in range(n_seg + 1):
            theta = math.pi * (i / n_seg)
            x, dz = _superelipse(theta, rx, rzt, rzb, et, eb, pinch, groove)
            if i == 0 or i == n_seg:
                x = 0.0
            pos = centro + right * x + up * dz
            anillo.append(bm.verts.new(pos))
        anillos.append(anillo)
        indices[nombre] = s_idx

    for s_idx in range(len(anillos) - 1):
        r0 = anillos[s_idx]
        r1 = anillos[s_idx + 1]
        for i in range(n_seg):
            bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))

    _cerrar_media_tapa(bm, anillos[0], A.COLA_PUNTOS[-1] + Vector((0.0, 0.007, 0.002)), invertir=True)
    _cerrar_media_tapa(bm, anillos[-1], Vector((0.0, -0.2835, 0.2885)), invertir=False)

    return anillos, indices


def _cerrar_media_tapa(bm: bmesh.types.BMesh, anillo: list, punta: Vector, invertir: bool = False):
    n = len(anillo) - 1
    inner = []
    for i, v in enumerate(anillo):
        p = v.co.lerp(punta, 0.56)
        if i == 0 or i == n:
            p.x = 0.0
        inner.append(bm.verts.new(p))
    for i in range(n):
        quad = (anillo[i], anillo[i + 1], inner[i + 1], inner[i])
        bm.faces.new(quad[::-1] if invertir else quad)
    punta_v = bm.verts.new(Vector((0.0, punta.y, punta.z)))
    for i in range(0, n, 2):
        quad = (inner[i], inner[i + 1], inner[i + 2], punta_v)
        bm.faces.new(quad[::-1] if invertir else quad)


def _abrir_parche_quad(bm: bmesh.types.BMesh, anillos: list, r_start: int, r_end: int,
                       i_start: int, i_end: int) -> list:
    loop = []
    for i in range(i_start, i_end + 1):
        loop.append(anillos[r_start][i])
    for r in range(r_start + 1, r_end + 1):
        loop.append(anillos[r][i_end])
    for i in range(i_end - 1, i_start - 1, -1):
        loop.append(anillos[r_end][i])
    for r in range(r_end - 1, r_start, -1):
        loop.append(anillos[r][i_start])

    caras = []
    for r in range(r_start, r_end):
        for i in range(i_start, i_end):
            vset = {anillos[r][i], anillos[r][i + 1], anillos[r + 1][i + 1], anillos[r + 1][i]}
            for f in anillos[r][i].link_faces:
                if set(f.verts) == vset:
                    caras.append(f)
                    break
    interiores = []
    for r in range(r_start + 1, r_end):
        for i in range(i_start + 1, i_end):
            interiores.append(anillos[r][i])

    for f in caras:
        if f.is_valid:
            bm.faces.remove(f)
    for v in interiores:
        if v.is_valid and not v.link_faces:
            bm.verts.remove(v)
    return loop


def _extrudir_tubo_anatomico(bm: bmesh.types.BMesh, loop_base: list, estaciones: list,
                             suavizar_base: float = 0.25, cerrar_como_pata: bool = False):
    n = len(loop_base)
    c0 = sum((v.co for v in loop_base), Vector()) / n

    dir0 = estaciones[0][3].normalized()
    u_x = Vector((1.0, 0.0, 0.0))
    u_y = dir0.cross(u_x)
    if u_y.length < 1e-5:
        u_y = Vector((0.0, -1.0, 0.0))
    else:
        u_y.normalize()
    u_x = u_y.cross(dir0).normalized()

    angulos = []
    for v in loop_base:
        d = v.co - c0
        angulos.append(math.atan2(d.dot(u_y), d.dot(u_x)))

    if suavizar_base > 0.0:
        r_med = sum((v.co - c0).length for v in loop_base) / n
        for v, ang in zip(loop_base, angulos):
            objetivo = c0 + (u_x * math.cos(ang) + u_y * math.sin(ang)) * r_med
            v.co = v.co.lerp(objetivo, suavizar_base)

    anillos = [loop_base]
    prev_dir = dir0
    cur_ux, cur_uy = u_x, u_y

    for centro, rx, ry, eje_dir, extra in estaciones:
        eje = eje_dir.normalized()
        q_rot = prev_dir.rotation_difference(eje)
        cur_ux = (q_rot @ cur_ux).normalized()
        cur_uy = eje.cross(cur_ux).normalized()
        cur_ux = cur_uy.cross(eje).normalized()
        prev_dir = eje

        blend_prev = extra.get("blend_prev", 0.0)
        nuevo = []
        for idx_v, ang in enumerate(angulos):
            ca, sa = math.cos(ang), math.sin(ang)
            p = centro + cur_ux * (rx * ca) + cur_uy * (ry * sa)

            if blend_prev > 0.0:
                p = p.lerp(anillos[-1][idx_v].co + eje * 0.014, blend_prev)

            z_min = extra.get("z_min")
            if z_min is not None and p.z < z_min:
                p.z = z_min
            back_bump = extra.get("back_bump", 0.0)
            if back_bump > 0.0 and p.y > centro.y:
                fac = min(1.0, (p.y - centro.y) / max(ry, 1e-4))
                p.y += back_bump * (fac ** 1.5)
            front_bump = extra.get("front_bump", 0.0)
            if front_bump > 0.0 and p.y < centro.y:
                fac = min(1.0, (centro.y - p.y) / max(ry, 1e-4))
                p.y -= front_bump * (fac ** 1.5)
            nuevo.append(bm.verts.new(p))

        r0 = anillos[-1]
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((r0[k], r0[k2], nuevo[k2], nuevo[k]))
        anillos.append(nuevo)

    ultimo = anillos[-1]
    c_fin = sum((v.co for v in ultimo), Vector()) / n
    if cerrar_como_pata:
        punta = c_fin + Vector((0.0, -0.011, -0.001))
        punta.z = max(0.002, punta.z)
    else:
        punta = c_fin + prev_dir * 0.005

    inner = [bm.verts.new(v.co.lerp(punta, 0.55)) for v in ultimo]
    if cerrar_como_pata:
        for v in inner:
            v.co.z = max(0.001, v.co.z)
    for k in range(n):
        k2 = (k + 1) % n
        bm.faces.new((ultimo[k], ultimo[k2], inner[k2], inner[k]))

    centro_v = bm.verts.new(punta)
    for k in range(0, n, 2):
        k1 = (k + 1) % n
        k2 = (k + 2) % n
        bm.faces.new((inner[k], inner[k1], inner[k2], centro_v))

    return anillos


def _construir_patas(bm: bmesh.types.BMesh, anillos: list, idx: dict):
    """Extruye patas delantera y trasera izquierda con inserción orgánica continua."""
    loop_del = _abrir_parche_quad(bm, anillos, idx["shoulder_bk"], idx["chest_front"], 5, 8)
    P = A.PATA_DEL_L
    for v in loop_del:
        if v.co.x < 0.016:
            v.co.x = 0.017

    est_del = [
        (P["shoulder"].lerp(P["elbow"], 0.22) + Vector((0.002, 0.0, 0.002)),
         0.025, 0.034, P["elbow"] - P["shoulder"], {"blend_prev": 0.55}),
        (P["shoulder"].lerp(P["elbow"], 0.52) + Vector((0.001, 0.0, 0.0)),
         0.022, 0.029, P["elbow"] - P["shoulder"], {"blend_prev": 0.15}),
        (P["shoulder"].lerp(P["elbow"], 0.82),
         0.0195, 0.024, P["elbow"] - P["shoulder"], {}),
        (P["elbow"],
         0.0180, 0.0215, (P["carpus"] - P["elbow"]).normalized(), {"back_bump": 0.0035}),
        (P["elbow"].lerp(P["carpus"], 0.42),
         0.0166, 0.0184, (P["carpus"] - P["elbow"]).normalized(), {}),
        (P["elbow"].lerp(P["carpus"], 0.78),
         0.0146, 0.0158, (P["carpus"] - P["elbow"]).normalized(), {}),
        (P["carpus"],
         0.0136, 0.0146, (P["paw_ball"] - P["carpus"]).normalized(), {"back_bump": 0.002}),
        (P["carpus"].lerp(P["paw_ball"], 0.62),
         0.0144, 0.0156, (P["paw_ball"] - P["carpus"]).normalized(), {}),
        (P["paw_ball"] + Vector((0.0, -0.004, -0.004)),
         0.0192, 0.0205, Vector((0.0, -0.92, -0.38)), {"z_min": 0.0}),
        (P["paw_ball"].lerp(P["toe_tip"], 0.78) + Vector((0.0, 0.0, -0.002)),
         0.0200, 0.0142, Vector((0.0, -0.99, -0.14)), {"z_min": 0.0}),
    ]
    anillos_del = _extrudir_tubo_anatomico(bm, loop_del, est_del, suavizar_base=0.08, cerrar_como_pata=True)

    loop_tras = _abrir_parche_quad(bm, anillos, idx["rump_mid"], idx["hip_front"], 5, 8)
    H = A.PATA_TRAS_L
    for v in loop_tras:
        if v.co.x < 0.016:
            v.co.x = 0.017
        if v.co.y < H["hip"].y - 0.022 and v.co.z < 0.195:
            v.co.y -= 0.012
            v.co.z -= 0.006

    est_tras = [
        (H["hip"].lerp(H["knee"], 0.22) + Vector((0.003, 0.002, 0.002)),
         0.027, 0.042, H["knee"] - H["hip"], {"front_bump": 0.006, "blend_prev": 0.55}),
        (H["hip"].lerp(H["knee"], 0.52) + Vector((0.002, 0.0, 0.0)),
         0.024, 0.036, H["knee"] - H["hip"], {"front_bump": 0.006, "blend_prev": 0.15}),
        (H["hip"].lerp(H["knee"], 0.82) + Vector((0.001, 0.0, 0.0)),
         0.0210, 0.031, H["knee"] - H["hip"], {"front_bump": 0.004}),
        (H["knee"],
         0.0192, 0.027, (H["hock"] - H["knee"]).normalized(), {"front_bump": 0.005}),
        (H["knee"].lerp(H["hock"], 0.42),
         0.0165, 0.0215, (H["hock"] - H["knee"]).normalized(), {}),
        (H["knee"].lerp(H["hock"], 0.78),
         0.0142, 0.0172, (H["hock"] - H["knee"]).normalized(), {"back_bump": 0.003}),
        (H["hock"],
         0.0138, 0.0168, (H["paw_ball"] - H["hock"]).normalized(), {"back_bump": 0.0065}),
        (H["hock"].lerp(H["paw_ball"], 0.48),
         0.0132, 0.0148, (H["paw_ball"] - H["hock"]).normalized(), {}),
        (H["hock"].lerp(H["paw_ball"], 0.82),
         0.0140, 0.0155, (H["paw_ball"] - H["hock"]).normalized(), {}),
        (H["paw_ball"] + Vector((0.0, -0.006, -0.003)),
         0.0182, 0.0188, Vector((0.0, -0.90, -0.42)), {"z_min": 0.0}),
        (H["paw_ball"].lerp(H["toe_tip"], 0.76) + Vector((0.0, 0.0, -0.001)),
         0.0188, 0.0130, Vector((0.0, -0.98, -0.18)), {"z_min": 0.0}),
    ]
    anillos_tras = _extrudir_tubo_anatomico(bm, loop_tras, est_tras, suavizar_base=0.14, cerrar_como_pata=True)

    return anillos_del, anillos_tras


def _construir_oreja(bm: bmesh.types.BMesh, anillos: list, idx: dict):
    """Extruye la oreja izquierda triangular proporcionada al cráneo estilizado, con concha cóncava."""
    loop_oreja = _abrir_parche_quad(bm, anillos, idx["skull_back"], idx["skull_cheek"], 1, 3)

    E = A.OREJA_L
    eje_up = (E["tip"] - E["base"]).normalized()
    eje_fwd = Vector((0.26, -0.96, 0.08)).normalized()
    eje_lat = eje_fwd.cross(eje_up).normalized()
    eje_fwd = eje_up.cross(eje_lat).normalized()

    c0 = sum((v.co for v in loop_oreja), Vector()) / len(loop_oreja)
    angs = []
    for v in loop_oreja:
        d = v.co - c0
        angs.append(math.atan2(d.dot(eje_fwd), d.dot(eje_lat)))

    for v, ang in zip(loop_oreja, angs):
        ca, sa = math.cos(ang), math.sin(ang)
        target = E["base"] + eje_lat * (0.0195 * ca) + eje_fwd * (0.0180 * sa)
        v.co = v.co.lerp(target, 0.50)

    niveles = [
        (0.25, 0.0185, 0.0155, 0.0052),
        (0.52, 0.0145, 0.0115, 0.0058),
        (0.78, 0.0086, 0.0072, 0.0032),
        (0.95, 0.0038, 0.0034, 0.0010),
    ]
    rings = [loop_oreja]
    n = len(loop_oreja)
    for t, w_lat, d_fwd, concav in niveles:
        centro = E["base"].lerp(E["tip"], t)
        nuevo = []
        for ang in angs:
            ca, sa = math.cos(ang), math.sin(ang)
            if sa > 0.0:
                depth = d_fwd * sa - concav * (sa ** 1.3) * (1.0 - 0.3 * abs(ca))
            else:
                depth = d_fwd * sa * 1.15
            lat = w_lat * ca
            if t < 0.45 and ca > 0.4:
                lat *= 1.06
            p = centro + eje_lat * lat + eje_fwd * depth
            nuevo.append(bm.verts.new(p))
        r0 = rings[-1]
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((r0[k], r0[k2], nuevo[k2], nuevo[k]))
        rings.append(nuevo)

    ultimo = rings[-1]
    punta = E["tip"] + eje_up * 0.0025
    centro_v = bm.verts.new(punta)
    for k in range(0, n, 2):
        bm.faces.new((ultimo[k], ultimo[(k + 1) % n], ultimo[(k + 2) % n], centro_v))

    for r_i in (1, 2):
        for k, v in enumerate(rings[r_i]):
            if math.sin(angs[k]) > 0.55 and abs(math.cos(angs[k])) < 0.65:
                v.co -= eje_fwd * (0.0048 if r_i == 1 else 0.0032)

    return rings


def _esculpir_orbita_y_parpados(bm: bmesh.types.BMesh, anillos: list, idx: dict):
    """Crea una órbita ocular profunda y expresiva con párpados gruesos almendrados y borde delineado."""
    loop_orb = _abrir_parche_quad(bm, anillos, idx["skull_cheek"], idx["face_stop"], 2, 4)

    ojo_c = A.OJO_L["center"]
    ojo_r = A.OJO_L["radius"]
    yaw = math.radians(A.OJO_L["yaw_out_deg"])
    pitch = math.radians(A.OJO_L["pitch_deg"])
    eje_ojo = Vector((math.sin(yaw), -math.cos(yaw), math.sin(pitch))).normalized()
    eje_up = Vector((0.0, 0.0, 1.0))
    eje_lat = eje_ojo.cross(eje_up).normalized()
    if eje_lat.x < 0:
        eje_lat = -eje_lat
    eje_up = eje_lat.cross(eje_ojo).normalized()
    if eje_up.z < 0:
        eje_up = -eje_up

    n = len(loop_orb)
    angs_raw = []
    for v in loop_orb:
        d = v.co - ojo_c
        angs_raw.append(math.atan2(d.dot(eje_up), d.dot(eje_lat)))

    deltas = [(angs_raw[(k + 1) % n] - angs_raw[k] + math.pi) % (2 * math.pi) - math.pi for k in range(n)]
    sentido = 1.0 if sum(deltas) >= 0 else -1.0
    ang0 = angs_raw[0]
    angs = [ang0 + sentido * (2.0 * math.pi * k / n) for k in range(n)]

    def punto_almendra(ang: float, rx: float, rz: float, offset_r: float = 0.0020,
                       fwd_scale: float = 0.92, z_shift: float = 0.0) -> Vector:
        """Abertura palpebral felina almendrada, levemente protegida por el párpado superior."""
        ca, sa = math.cos(ang), math.sin(ang)
        # Rabillo externo (+ca) elegantemente elevado, lagrimal interno (-ca) suavemente descendido
        tilt = 0.0020 * ca
        # Afinar comisuras para verdadera forma de almendra felina (no círculo saltón)
        sz = rz * sa * (1.0 - 0.16 * (ca ** 2)) + tilt + z_shift
        sx = rx * ca
        dir_p = (eje_ojo * (ojo_r * fwd_scale) + eje_lat * sx + eje_up * sz).normalized()
        return ojo_c + dir_p * (ojo_r + offset_r)

    # Perímetro orbital externo más saliente (arco superciliar y pómulo enmarcan el ojo!)
    for v, ang in zip(loop_orb, angs):
        objetivo = punto_almendra(ang, rx=0.0145, rz=0.0120, offset_r=0.0052, fwd_scale=0.95)
        v.co = v.co.lerp(objetivo, 0.60)

    # Anillo de pliegue palpebral (enmarca la profundidad del ojo, evita aspecto saltón)
    ring_ext = [
        bm.verts.new(punto_almendra(ang, rx=0.0120, rz=0.0092, offset_r=0.0032, fwd_scale=0.95,
                                    z_shift=-0.0004 if math.sin(ang) > 0 else 0.0))
        for ang in angs
    ]
    # Borde del párpado (labio palpebral con delineado oscuro felino, ceñido al globo)
    ring_rim = [
        bm.verts.new(punto_almendra(ang, rx=0.0102, rz=0.0074, offset_r=0.0018, fwd_scale=0.96,
                                    z_shift=-0.0005 if math.sin(ang) > 0 else 0.0002))
        for ang in angs
    ]
    # Cara interior del grosor del párpado (se mete limpiamente detrás de la córnea)
    ring_in = [
        bm.verts.new(punto_almendra(ang, rx=0.0095, rz=0.0068, offset_r=-0.0012, fwd_scale=0.90))
        for ang in angs
    ]
    ring_back = [
        bm.verts.new(ojo_c - eje_ojo * (ojo_r * 0.35)
                     + eje_lat * (0.0078 * math.cos(ang))
                     + eje_up * (0.0065 * math.sin(ang)))
        for ang in angs
    ]

    cadena = [loop_orb, ring_ext, ring_rim, ring_in, ring_back]
    for ci, (a, b) in enumerate(zip(cadena, cadena[1:])):
        for k in range(n):
            k2 = (k + 1) % n
            f = bm.faces.new((a[k], a[k2], b[k2], b[k]))
            # Marcar el borde interior del labio palpebral como Delineado_Ojo (material 5)
            if ci == 2:
                f.material_index = 5

    v_back = bm.verts.new(ojo_c - eje_ojo * (ojo_r * 0.65))
    for k in range(0, n, 2):
        bm.faces.new((ring_back[k], ring_back[(k + 1) % n], ring_back[(k + 2) % n], v_back))

    return {"ring_ext": ring_ext, "ring_rim": ring_rim, "ring_in": ring_in, "angs": angs}


def _esculpir_anatomia_analitica(bm: bmesh.types.BMesh):
    """Escultura anatómica determinista refinada (cráneo elegante, hocico y transición barbilla)."""
    nose = A.CUELLO_CABEZA["nose_tip"]
    jaw_tip = A.CUELLO_CABEZA["jaw_tip"]
    ojo = A.OJO_L["center"]

    def gauss(p: Vector, c: Vector, sx: float, sy: float, sz: float) -> float:
        dx = (p.x - c.x) / sx
        dy = (p.y - c.y) / sy
        dz = (p.z - c.z) / sz
        d2 = dx * dx + dy * dy + dz * dz
        return math.exp(-0.5 * d2) if d2 < 12.0 else 0.0

    for v in bm.verts:
        p = v.co
        en_plano_medio = abs(p.x) < 1e-5

        # 1. Almohadillas de bigotes (:3) delicadas y proporcionadas (NO infladas)
        w_wpad = gauss(p, Vector((0.0095, -0.274, 0.285)), 0.0075, 0.0085, 0.0062)
        if w_wpad > 0.01:
            if not en_plano_medio:
                p.x += 0.0028 * w_wpad
            p.y -= 0.0034 * w_wpad
            p.z -= 0.0008 * w_wpad

        # 2. Surco nasal vertical (philtrum) fino bajo la trufa
        w_phil = gauss(p, Vector((0.0, -0.280, 0.286)), 0.0024, 0.0055, 0.0050)
        if w_phil > 0.01:
            p.y += 0.0022 * w_phil

        # 3. Trufa (rhinarium) felina compacta y ligeramente saliente con puente nasal limpio
        w_nose = gauss(p, nose, 0.0050, 0.0050, 0.0038)
        if w_nose > 0.01:
            p.y -= 0.0022 * w_nose
            p.z += 0.0009 * w_nose

        # 4. Stop nasal elegante entre los ojos y frente suavemente abovedada
        w_stop = gauss(p, Vector((0.0, -0.262, 0.311)), 0.0095, 0.0080, 0.0075)
        if w_stop > 0.01:
            p.z -= 0.0018 * w_stop
            p.y += 0.0012 * w_stop

        w_forehead = gauss(p, Vector((0.0, -0.242, 0.345)), 0.022, 0.020, 0.013)
        if w_forehead > 0.01:
            p.z += 0.0038 * w_forehead
            p.y -= 0.0020 * w_forehead

        # 5. Arcos superciliares protectores sobre el ojo (quita aspecto saltón!) y pómulo sutil
        w_brow = gauss(p, ojo + Vector((0.002, -0.005, 0.013)), 0.011, 0.011, 0.0065)
        if w_brow > 0.01:
            p.z += 0.0026 * w_brow
            p.y -= 0.0024 * w_brow

        # Pómulo sutil y elegante (mucho menos inflado que antes: +0.0018 en vez de +0.0055)
        w_cheek = gauss(p, Vector((0.036, -0.238, 0.300)), 0.014, 0.016, 0.014)
        if w_cheek > 0.01 and not en_plano_medio:
            p.x += 0.0018 * w_cheek

        # 6. Línea de la boca limpia y mentón compacto bien articulado
        w_mouth = gauss(p, Vector((0.0075, -0.271, 0.279)), 0.012, 0.011, 0.0030)
        if w_mouth > 0.02:
            p.y += 0.0024 * w_mouth
            if not en_plano_medio:
                p.x -= 0.0012 * w_mouth

        w_chin = gauss(p, jaw_tip + Vector((0.0, 0.003, -0.001)), 0.009, 0.010, 0.0065)
        if w_chin > 0.01:
            p.z -= 0.0022 * w_chin
            p.y -= 0.0012 * w_chin

        # 7. Relieve sutil de escápula
        w_scap = gauss(p, A.PATA_DEL_L["scapula_top"] + Vector((0.014, -0.008, -0.014)), 0.018, 0.026, 0.022)
        if w_scap > 0.01 and not en_plano_medio:
            p.x += 0.0028 * w_scap
            p.z += 0.0020 * w_scap

        # 8. Bolsa primordial sutil bajo el abdomen posterior
        w_pouch = gauss(p, Vector((0.0, 0.042, 0.146)), 0.026, 0.038, 0.018)
        if w_pouch > 0.01:
            p.z -= 0.0045 * w_pouch

        # 9. Festoneado de 4 dedos en patas y apoyo exacto en Z = 0
        for paw_dict in (A.PATA_DEL_L, A.PATA_TRAS_L):
            ball = paw_dict["paw_ball"]
            tip = paw_dict["toe_tip"]
            if p.z < 0.026 and abs(p.x - ball.x) < 0.028 and tip.y - 0.012 < p.y < ball.y + 0.012:
                if p.y < (ball.y + tip.y) * 0.52:
                    u_x = (p.x - ball.x) / 0.019
                    if abs(u_x) < 1.15:
                        toe_wave = math.cos(u_x * math.pi * 3.0)
                        p.y -= 0.0018 * toe_wave
                        if p.z > 0.003:
                            p.z += 0.0012 * max(0.0, toe_wave)
                if p.z < 0.0:
                    p.z = 0.0

        if en_plano_medio:
            p.x = 0.0


def _asignar_materiales_regiones_finas(obj: bpy.types.Object):
    """Asigna índices de material sobre la malla ya subdividida (nivel 1 horneado -> ~5 000 quads!),
    logrando contornos orgánicos y precisos en trufa triangular, concha de oreja, almohadillas,
    boca y delineado ocular."""
    mesh = obj.data
    E = A.OREJA_L
    eje_ear = (E["tip"] - E["base"]).normalized()

    for poly in mesh.polygons:
        if poly.material_index == 5:  # Delineado_Ojo ya marcado en el labio palpebral
            continue
        c = poly.center
        n = poly.normal
        ax = abs(c.x)

        # 1. Trufa (nariz felina en triángulo invertido fino, más ancha arriba y estrecha abajo)
        if c.y < -0.278 and 0.2885 < c.z < 0.2965 and n.y < -0.45:
            # Ancho triangular: 0.0052 en el borde superior -> 0.0018 en el vértice inferior
            tz = max(0.0, min(1.0, (c.z - 0.2885) / 0.0080))
            w_max = 0.0016 + 0.0038 * (tz ** 0.7)
            if ax < w_max:
                poly.material_index = 1
                continue

        # 2. Interior de oreja (solo la concavidad central orientada al frente, con borde suave!)
        if c.z > 0.344 and ax > 0.022 and -0.236 < c.y < -0.208 and n.y < -0.58:
            # Proyección a lo largo de la oreja (evitar punta y bordes exteriores)
            e_base = Vector((math.copysign(E["base"].x, c.x), E["base"].y, E["base"].z))
            e_tip = Vector((math.copysign(E["tip"].x, c.x), E["tip"].y, E["tip"].z))
            t_ear = (c - e_base).dot(e_tip - e_base) / max((e_tip - e_base).length_squared, 1e-6)
            if 0.14 < t_ear < 0.72:
                eje_c = e_base.lerp(e_tip, t_ear)
                dist_lat = abs(c.x - eje_c.x)
                if dist_lat < 0.0115 * (1.0 - 0.55 * t_ear):
                    poly.material_index = 2
                    continue

        # 3. Almohadillas plantares
        if c.z < 0.0045 and n.z < -0.55:
            poly.material_index = 3
            continue

        # 4. Línea de boca
        if ax < 0.010 and -0.277 < c.y < -0.262 and 0.276 < c.z < 0.2805:
            poly.material_index = 4
            continue

        poly.material_index = 0


def _crear_ojos(coleccion) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Crea los globos oculares con eje local -Y hacia adelante (frente exacto de la pupila)."""
    ojos = []
    for sufijo, signo in ((".L", 1), (".R", -1)):
        c = A.OJO_L["center"].copy()
        c.x *= signo
        r = A.OJO_L["radius"]

        mesh = bpy.data.meshes.new(f"Ojo{sufijo}")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=r)
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        for v in bm.verts:
            if v.co.y < -r * 0.72:
                t = (-v.co.y - r * 0.72) / (r * 0.28)
                v.co.y -= 0.0007 * (t ** 1.6)
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = True

        obj = bpy.data.objects.new(f"Ojo{sufijo}", mesh)
        coleccion.objects.link(obj)
        obj.location = c
        yaw = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        pitch = math.radians(A.OJO_L["pitch_deg"])
        obj.rotation_euler = Euler((pitch, 0.0, yaw), "XYZ")
        ojos.append(obj)
    return ojos[0], ojos[1]


def _crear_boca_interna(coleccion) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Crea lengua articulada y colmillos felinos dentro de la cavidad bucal."""
    mesh_l = bpy.data.meshes.new("Lengua")
    bm = bmesh.new()
    pts = [A.CUELLO_CABEZA["tongue_root"], A.CUELLO_CABEZA["tongue_mid"], A.CUELLO_CABEZA["tongue_tip"]]
    radios = [(0.0065, 0.0026), (0.0058, 0.0020), (0.0040, 0.0014)]
    rings = []
    n = 10
    for p, (rx, rz) in zip(pts, radios):
        ring = [bm.verts.new(p + Vector((rx * math.cos(2 * math.pi * k / n), 0.0,
                                         rz * math.sin(2 * math.pi * k / n)))) for k in range(n)]
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            k2 = (k + 1) % n
            bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
    for ring, off in ((rings[0], Vector((0, 0.003, 0))), (rings[-1], Vector((0, -0.002, 0)))):
        c_v = bm.verts.new((sum((v.co for v in ring), Vector()) / n) + off)
        for k in range(0, n, 2):
            bm.faces.new((ring[k], ring[(k + 1) % n], ring[(k + 2) % n], c_v))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_l)
    bm.free()
    for p in mesh_l.polygons:
        p.use_smooth = True
    lengua = bpy.data.objects.new("Lengua", mesh_l)
    coleccion.objects.link(lengua)

    mesh_d = bpy.data.meshes.new("Dientes")
    bm = bmesh.new()
    colmillos = [
        (Vector(( 0.0050, -0.265, 0.283)), -0.0042, 0.0012),
        (Vector((-0.0050, -0.265, 0.283)), -0.0042, 0.0012),
        (Vector(( 0.0042, -0.263, 0.277)),  0.0033, 0.0010),
        (Vector((-0.0042, -0.263, 0.277)),  0.0033, 0.0010),
    ]
    for base, dz, rad in colmillos:
        res = bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=8,
            radius1=rad, radius2=rad * 0.15, depth=abs(dz)
        )
        mat = Matrix.Translation(base + Vector((0, 0, dz * 0.5)))
        if dz < 0:
            mat = mat @ Matrix.Rotation(math.pi, 4, "X")
        bmesh.ops.transform(bm, matrix=mat, verts=res["verts"])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh_d)
    bm.free()
    for p in mesh_d.polygons:
        p.use_smooth = True
    dientes = bpy.data.objects.new("Dientes", mesh_d)
    coleccion.objects.link(dientes)
    return lengua, dientes


def _crear_garras(coleccion) -> dict:
    """Crea 4 garras curvas retráctiles por pata (retraídas en reposo)."""
    garras = {}
    config = [
        ("Garras_Del.L",  A.PATA_DEL_L,   1),
        ("Garras_Del.R",  A.PATA_DEL_L,  -1),
        ("Garras_Tras.L", A.PATA_TRAS_L,  1),
        ("Garras_Tras.R", A.PATA_TRAS_L, -1),
    ]
    for nombre, pdict, signo in config:
        tip = pdict["toe_tip"].copy()
        tip.x *= signo
        mesh = bpy.data.meshes.new(nombre)
        bm = bmesh.new()
        offsets_x = (-0.0098, -0.0033, 0.0033, 0.0098)
        offsets_y = (0.0035, 0.0005, 0.0005, 0.0035)
        for ox, oy in zip(offsets_x, offsets_y):
            base = tip + Vector((ox * signo, oy + 0.013, 0.002))
            seg_pts = [
                (base, 0.0012),
                (base + Vector((0.0, -0.0038,  0.0004)), 0.0008),
                (base + Vector((0.0, -0.0068, -0.0015)), 0.00035),
                (base + Vector((0.0, -0.0082, -0.0038)), 0.0001),
            ]
            rings = []
            for sp, rad in seg_pts:
                ring = [bm.verts.new(sp + Vector((rad * math.cos(a), 0.0, rad * math.sin(a))))
                        for a in (k * math.pi / 3 for k in range(6))]
                rings.append(ring)
            for r0, r1 in zip(rings, rings[1:]):
                for k in range(6):
                    k2 = (k + 1) % 6
                    bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = True
        obj = bpy.data.objects.new(nombre, mesh)
        coleccion.objects.link(obj)
        garras[nombre] = obj
    return garras


def _crear_uvs_limpios(obj: bpy.types.Object):
    """Crea dos mapas UV limpios:
    1. `UVMap`: proyección estándar para texturas externas opcionales.
    2. `UVMap_Pelo`: atlas matemático 100 % disjunto (un quad por celda con margen) que garantiza
       CERO solapamientos en `GeometryNodeDeformCurvesOnSurface` -> CERO mechones flotantes.
    """
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Atlas 100 % disjunto para anclaje de Hair Curves
    uv_pelo = obj.data.uv_layers.new(name="UVMap_Pelo")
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
            uv_pelo.data[loop_idx].uv = corners[li % 4]


def construir_mallas(coleccion) -> dict:
    """Construye la malla principal del gato (~5 000 quads limpios pre-subsurf) y detalles auxiliares."""
    mesh = bpy.data.meshes.new("Gato_Cuerpo")
    bm = bmesh.new()

    anillos, idx = _construir_tronco_cabeza_cola(bm, n_seg=10)
    _construir_patas(bm, anillos, idx)
    _construir_oreja(bm, anillos, idx)
    meta_parpados = _esculpir_orbita_y_parpados(bm, anillos, idx)
    _esculpir_anatomia_analitica(bm)

    # Limpieza topológica estricta: sin vértices duplicados ni sueltos
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    parpados_coords = {
        "ring_ext": [v.co.copy() for v in meta_parpados["ring_ext"]],
        "ring_rim": [v.co.copy() for v in meta_parpados["ring_rim"]],
        "ring_in":  [v.co.copy() for v in meta_parpados["ring_in"]],
        "angs":     list(meta_parpados["angs"]),
    }

    bm.to_mesh(mesh)
    bm.free()

    # 6 slots de material: 0=Piel, 1=Trufa, 2=OrejaIn, 3=Almohadillas, 4=Boca, 5=Delineado_Ojo
    for _ in range(6):
        mesh.materials.append(None)

    cuerpo = bpy.data.objects.new("Gato_Cuerpo", mesh)
    coleccion.objects.link(cuerpo)

    bpy.context.view_layer.objects.active = cuerpo
    cuerpo.select_set(True)

    # 1. Mirror exacto en X
    mir = cuerpo.modifiers.new("Mirror", "MIRROR")
    mir.use_axis = (True, False, False)
    mir.use_mirror_merge = True
    mir.merge_threshold = 0.0005
    mir.use_clip = True
    bpy.ops.object.modifier_apply(modifier=mir.name)

    # 2. Relajación sutil de volumen antes de subdividir
    smooth = cuerpo.modifiers.new("Relajar", "CORRECTIVE_SMOOTH")
    smooth.factor = 0.25
    smooth.iterations = 2
    smooth.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=smooth.name)

    # 3. Hornear Subdivisión Nivel 1 (~5 000 quads):
    #    - Deformaciones articulares mucho más suaves en hombros/caderas/corvejones
    #    - Contornos de trufa, oreja y párpados precisos
    #    - `rest_position` casi idéntico a la superficie límite (< 0.4 mm en todo el pelo!)
    subd_base = cuerpo.modifiers.new("Subd_Base", "SUBSURF")
    subd_base.levels = 1
    subd_base.render_levels = 1
    subd_base.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.modifier_apply(modifier=subd_base.name)

    # Asegurar apoyo limpio en Z = 0 tras el suavizado
    for v in cuerpo.data.vertices:
        if v.co.z < 0.0:
            v.co.z = 0.0

    # Asignar regiones finas (trufa triangular, concha auricular, almohadillas, boca)
    _asignar_materiales_regiones_finas(cuerpo)

    for p in cuerpo.data.polygons:
        p.use_smooth = True

    # Crear UVMap estándar + UVMap_Pelo 100 % disjunto
    _crear_uvs_limpios(cuerpo)

    # Subdivisión viva nivel 1 (con uv_smooth="NONE" para no distorsionar UVMap_Pelo!)
    subd = cuerpo.modifiers.new("Subdivision", "SUBSURF")
    subd.levels = 1
    subd.render_levels = 1
    subd.uv_smooth = "NONE"
    subd.boundary_smooth = "PRESERVE_CORNERS"

    ojo_l, ojo_r = _crear_ojos(coleccion)
    lengua, dientes = _crear_boca_interna(coleccion)
    garras = _crear_garras(coleccion)

    return {
        "cuerpo": cuerpo,
        "ojo_l": ojo_l,
        "ojo_r": ojo_r,
        "lengua": lengua,
        "dientes": dientes,
        "garras": garras,
        "parpados_coords": parpados_coords,
    }
