"""Capa 4A — Módulo Cefálico Anatómico de Alta Precisión (`cabeza.py`) para Blender 5.x.

Construye la cabeza felina como un módulo topológico propio alrededor del cráneo, músculos
`temporalis`/`masseter`, ojos y mandíbula reales de `anatomia.py` (sin extruir desde el tubo
del tronco):

- `Cabeza_Piel`: malla quad limpia (~6 000 quads pre-Subsurf) con bóveda craneal, arcos cigomáticos
  felinos, arcos superciliares protectores, **órbitas profundas con párpados almendrados gruesos y
  borde delineado**, **trufa 3D con dos narinas huecas reales en forma de coma**, *philtrum* y
  *whisker pads* en "W", **boca felina cosida** (labio interior, encías, paladar con rugae, piso y
  garganta) y mentón compacto bien articulado.
- `Oreja_Hero.L/.R`: orejas de alta precisión con concha profunda, borde **hélix** enrollado,
  **trago/antitrago** y **Bolsa de Henry** (bolsa marginal cutánea posterior), 100 % aisladas de la
  bóveda craneal (garantizando **0,000 mm de deformación del cráneo** ante cualquier rotación/aplanado).
- `Ojo_Hero.L/.R`: globos oculares con córnea convexa e iris felino con pupila vertical fotoreactiva
  + `Nictitante.L/.R` (tercer párpado funcional ceñido al globo).
- `Dientes_Sup_Hero`, `Dientes_Inf_Hero` (fórmula real 30 dientes apoyados sobre la encía real) y
  `Lengua_Hero` (3 segmentos con surco medial).
- `Vibrisas_Hero`: bigotes mistaciales (4 hileras por lado), superciliares y genales anclados sobre
  las almohadillas de vibrisas y sincronizados con `AU200/AU201/AU202`.
"""
from __future__ import annotations

import heapq
import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import anatomia as A

# ================================================================================================
# PARÁMETROS TOPOLÓGICOS DE LA CABEZA FELINA (ESPACIO REAL 1:1 EN METROS)
# ================================================================================================
N_SEG_CAB = 20               # vértices por media vuelta (40 por vuelta completa -> topología fina!)
LABIO_COMISURA_Y = -0.256    # comisura felina bajo el centro del ojo (vértice de bisagra labial real!)
GARGANTA_PT = Vector((0.0, -0.244, 0.2775))


def _superelipse(theta: float, rx: float, rz_top: float, rz_bot: float,
                 exp_top: float = 2.0, exp_bot: float = 2.0,
                 pinch_jaw: float = 0.0) -> tuple[float, float]:
    """Media sección transversal anatómica (theta en [0, pi]: 0=arriba, pi=abajo)."""
    s = math.sin(theta)
    c = math.cos(theta)
    if c >= 0.0:
        rz, p = rz_top, exp_top
        dz = rz * (c ** (2.0 / p)) if c > 0.0 else 0.0
    else:
        rz, p = rz_bot, exp_bot
        dz = -rz * ((-c) ** (2.0 / p))
    x = rx * (s ** (2.0 / p)) if s > 0.0 else 0.0
    # Estrechamiento triangular felino hacia la mandíbula (pómulo lleno arriba, mandíbula fina abajo)
    if pinch_jaw != 0.0 and c < 0.15:
        t_low = min(1.0, (0.15 - c) / 1.15)
        x *= 1.0 - pinch_jaw * (t_low ** 1.35)
    return x, dz


def _marco_tang(tang: Vector) -> tuple[Vector, Vector, Vector]:
    fwd = tang.normalized()
    right = Vector((1.0, 0.0, 0.0))
    up = fwd.cross(right)
    if up.length < 1e-6:
        up = Vector((0.0, 0.0, 1.0))
    else:
        up.normalize()
    return right, fwd, up


def _gauss(p: Vector, c: Vector, sx: float, sy: float, sz: float) -> float:
    dx = (p.x - c.x) / sx
    dy = (p.y - c.y) / sy
    dz = (p.z - c.z) / sz
    d2 = dx * dx + dy * dy + dz * dz
    return math.exp(-0.5 * d2) if d2 < 14.0 else 0.0


def labio_z(p: Vector) -> float:
    """Altura exacta de la línea labial felina en `p`: 'W'/:3 bajo el philtrum y comisura compacta."""
    ax = abs(p.x)
    # Frente: ligero pico hacia el philtrum (ax=0), caída suave sobre los caninos (:3) y subida suave a comisura
    frente = (
        0.2748
        + 0.0010 * math.exp(-0.5 * (ax / 0.0028) ** 2)
        - 0.0014 * math.exp(-0.5 * ((ax - 0.0072) / 0.0038) ** 2)
        + 0.16 * max(0.0, ax - 0.0115)
    )
    # Costado corto hasta la comisura (y = -0.262): leve elevación hacia el ángulo bucal
    lado = 0.2742 + (p.y + 0.284) * 0.115
    t = min(1.0, max(0.0, (p.y + 0.286) / 0.012))
    w = t * t * (3.0 - 2.0 * t)
    return frente + (lado - frente) * w


# ================================================================================================
# 1. ENVOLVENTE CRANEOFACIAL BASE + ÓRBITAS + NARINAS 3D + BOCA COSIDA
# ================================================================================================
def _construir_base_craneo(bm: bmesh.types.BMesh, cerrar_cuello: bool = True):
    """Construye la media cabeza (+X) desde el cuello alto (C3) hasta la punta del hocico."""
    # Estaciones diseñadas sobre las medidas exactas de A.CRANEO (occiput y=-0.205 -> trufa y=-0.293)
    # (nombre, centro, tangente, rx, rz_top, rz_bot, exp_t, exp_b, pinch_jaw)
    secciones = [
        ("neck_base",    Vector((0.0, -0.180, 0.244)), Vector((0.0, -0.50,  0.86)), 0.0295, 0.0305, 0.0290, 2.00, 2.00, 0.00),
        ("neck_high",    Vector((0.0, -0.195, 0.275)), Vector((0.0, -0.76,  0.65)), 0.0315, 0.0330, 0.0290, 2.02, 2.00, 0.06),
        ("occiput",      Vector((0.0, -0.210, 0.295)), Vector((0.0, -0.96,  0.28)), 0.0370, 0.0350, 0.0305, 2.08, 2.00, 0.12),
        ("skull_back",   Vector((0.0, -0.222, 0.302)), Vector((0.0, -1.00,  0.04)), 0.0410, 0.0360, 0.0320, 2.10, 1.98, 0.18),
        ("skull_ear",    Vector((0.0, -0.234, 0.303)), Vector((0.0, -1.00,  0.00)), 0.0432, 0.0355, 0.0325, 2.10, 1.96, 0.24),
        ("skull_cheek",  Vector((0.0, -0.246, 0.302)), Vector((0.0, -1.00, -0.02)), 0.0435, 0.0340, 0.0318, 2.08, 1.94, 0.32),
        ("face_eye_bk",  Vector((0.0, -0.256, 0.300)), Vector((0.0, -1.00, -0.05)), 0.0405, 0.0315, 0.0296, 2.04, 1.92, 0.40),
        ("face_eye",     Vector((0.0, -0.265, 0.297)), Vector((0.0, -1.00, -0.07)), 0.0358, 0.0280, 0.0262, 2.00, 1.90, 0.45),
        ("face_stop",    Vector((0.0, -0.274, 0.291)), Vector((0.0, -1.00, -0.08)), 0.0295, 0.0205, 0.0212, 1.95, 1.90, 0.48),
        ("muzzle_back",  Vector((0.0, -0.282, 0.286)), Vector((0.0, -1.00, -0.05)), 0.0245, 0.0145, 0.0172, 1.92, 1.90, 0.44),
        ("muzzle_mid",   Vector((0.0, -0.288, 0.283)), Vector((0.0, -1.00, -0.02)), 0.0198, 0.0115, 0.0142, 1.88, 1.90, 0.38),
        ("muzzle_tip",   Vector((0.0, -0.293, 0.282)), Vector((0.0, -1.00,  0.00)), 0.0132, 0.0095, 0.0102, 1.85, 1.90, 0.24),
    ]

    anillos = []
    idx = {}
    for s_idx, (nombre, centro, tang, rx, rzt, rzb, et, eb, pinch) in enumerate(secciones):
        right, _, up = _marco_tang(tang)
        anillo = []
        for i in range(N_SEG_CAB + 1):
            theta = math.pi * (i / N_SEG_CAB)
            x, dz = _superelipse(theta, rx, rzt, rzb, et, eb, pinch)
            if i == 0 or i == N_SEG_CAB:
                x = 0.0
            anillo.append(bm.verts.new(centro + right * x + up * dz))
        anillos.append(anillo)
        idx[nombre] = s_idx

    for s_idx in range(len(anillos) - 1):
        r0, r1 = anillos[s_idx], anillos[s_idx + 1]
        for i in range(N_SEG_CAB):
            bm.faces.new((r0[i], r0[i + 1], r1[i + 1], r1[i]))

    # Cerrar tapa frontal (punta del hocico / trufa) con anillos concéntricos limpios (0 polos n-gon!)
    punta = Vector((0.0, -0.2962, 0.2840))
    r_last = anillos[-1]
    inner = []
    for i, v in enumerate(r_last):
        p = v.co.lerp(punta, 0.54)
        if i == 0 or i == N_SEG_CAB:
            p.x = 0.0
        inner.append(bm.verts.new(p))
    for i in range(N_SEG_CAB):
        bm.faces.new((r_last[i], r_last[i + 1], inner[i + 1], inner[i]))
    punta_v = bm.verts.new(punta)
    for i in range(0, N_SEG_CAB, 2):
        bm.faces.new((inner[i], inner[i + 1], inner[i + 2], punta_v))

    # Cerrar cuello base suavemente solo cuando la cabeza se construye aislada (Fase 3);
    # en Fase 4 (`cerrar_cuello=False`) `anillos[0]` se cose sin costura al tronco!
    if cerrar_cuello:
        c_cuello = Vector((0.0, -0.180, 0.242))
        r0 = anillos[0]
        inner_c = []
        for i, v in enumerate(r0):
            p = v.co.lerp(c_cuello, 0.55)
            if i == 0 or i == N_SEG_CAB:
                p.x = 0.0
            inner_c.append(bm.verts.new(p))
        for i in range(N_SEG_CAB):
            bm.faces.new((r0[i + 1], r0[i], inner_c[i], inner_c[i + 1]))
        cuello_v = bm.verts.new(c_cuello)
        for i in range(0, N_SEG_CAB, 2):
            bm.faces.new((inner_c[i + 2], inner_c[i + 1], inner_c[i], cuello_v))

    return anillos, idx


def _abrir_parche(bm: bmesh.types.BMesh, anillos: list, s_ini: int, s_fin: int, i_ini: int, i_fin: int) -> list:
    """Borra caras en un rectángulo de anillos y devuelve su borde ordenado como loop cerrado."""
    borrar = set()
    for s in range(s_ini, s_fin):
        r0, r1 = anillos[s], anillos[s + 1]
        for i in range(i_ini, i_fin):
            f = bm.faces.get((r0[i], r0[i + 1], r1[i + 1], r1[i]))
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


def _esculpir_orbita_y_parpados(bm: bmesh.types.BMesh, anillos: list, idx: dict) -> dict:
    """Crea órbita ocular profunda con 5 anillos concéntricos y labio palpebral delineado."""
    def _i(deg: float) -> int:
        return max(1, min(N_SEG_CAB - 1, round(deg / 180.0 * N_SEG_CAB)))

    loop_orb = _abrir_parche(bm, anillos, idx["skull_cheek"], idx["face_stop"], _i(34), _i(74))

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
    angs_raw = [math.atan2((v.co - ojo_c).dot(eje_up), (v.co - ojo_c).dot(eje_lat)) for v in loop_orb]
    deltas = [(angs_raw[(k + 1) % n] - angs_raw[k] + math.pi) % (2 * math.pi) - math.pi for k in range(n)]
    sentido = 1.0 if sum(deltas) >= 0 else -1.0
    ang0 = angs_raw[0]
    angs = [ang0 + sentido * (2.0 * math.pi * k / n) for k in range(n)]

    def punto_almendra(ang: float, rx: float, rz: float, offset_r: float = 0.0018,
                       fwd_scale: float = 0.94, z_shift: float = 0.0) -> Vector:
        ca, sa = math.cos(ang), math.sin(ang)
        # Rabillo externo (+ca) ligeramente elevado, lagrimal interno (-ca) descendido
        tilt = 0.0022 * ca
        sz = rz * sa * (1.0 - 0.18 * (ca ** 2)) + tilt + z_shift
        sx = rx * ca
        dir_p = (eje_ojo * (ojo_r * fwd_scale) + eje_lat * sx + eje_up * sz).normalized()
        return ojo_c + dir_p * (ojo_r + offset_r)

    # Arco orbital protector (evita ojo saltón)
    for v, ang in zip(loop_orb, angs):
        objetivo = punto_almendra(ang, rx=0.0155, rz=0.0128, offset_r=0.0054, fwd_scale=0.95)
        v.co = v.co.lerp(objetivo, 0.65)

    # 4 anillos internos: pliegue palpebral -> borde delineado -> cara interna -> cuenca trasera
    ring_pliegue = [
        bm.verts.new(punto_almendra(ang, rx=0.0128, rz=0.0098, offset_r=0.0034, fwd_scale=0.96,
                                    z_shift=-0.0004 if math.sin(ang) > 0 else 0.0))
        for ang in angs
    ]
    ring_borde = [
        bm.verts.new(punto_almendra(ang, rx=0.0108, rz=0.0079, offset_r=0.0016, fwd_scale=0.97,
                                    z_shift=-0.0005 if math.sin(ang) > 0 else 0.0002))
        for ang in angs
    ]
    ring_interno = [
        bm.verts.new(punto_almendra(ang, rx=0.0100, rz=0.0072, offset_r=-0.0014, fwd_scale=0.90))
        for ang in angs
    ]
    ring_fondo = [
        bm.verts.new(ojo_c - eje_ojo * (ojo_r * 0.36)
                     + eje_lat * (0.0082 * math.cos(ang))
                     + eje_up * (0.0068 * math.sin(ang)))
        for ang in angs
    ]

    cadena = [loop_orb, ring_pliegue, ring_borde, ring_interno, ring_fondo]
    for ci, (a, b) in enumerate(zip(cadena, cadena[1:])):
        for k in range(n):
            k2 = (k + 1) % n
            f = bm.faces.new((a[k], a[k2], b[k2], b[k]))
            if ci == 2:
                f.material_index = 5  # Delineado_Ojo (labio palpebral pigmentado)

    v_back = bm.verts.new(ojo_c - eje_ojo * (ojo_r * 0.65))
    for k in range(0, n, 2):
        bm.faces.new((ring_fondo[k], ring_fondo[(k + 1) % n], ring_fondo[(k + 2) % n], v_back))

    return {
        "ring_pliegue": [v.co.copy() for v in ring_pliegue],
        "ring_borde":   [v.co.copy() for v in ring_borde],
        "ring_interno": [v.co.copy() for v in ring_interno],
        "angs":         list(angs),
        "eje_ojo":      eje_ojo,
        "eje_lat":      eje_lat,
        "eje_up":       eje_up,
    }


def _esculpir_anatomia_facial(bm: bmesh.types.BMesh):
    """Escultura facial analítica determinista sobre el cráneo real: pómulos, stop, trufa, :3 y mentón."""
    nose = Vector((0.0, -0.2945, 0.2892))
    chin = Vector((0.0, -0.2820, 0.2660))
    ojo = A.OJO_L["center"]

    for v in bm.verts:
        p = v.co
        en_medio = abs(p.x) < 1e-5

        # 1. Almohadillas de vibrisas (:3) tridimensionales y elegantes (W invertida)
        w_wpad = _gauss(p, Vector((0.0110, -0.2865, 0.2795)), 0.0085, 0.0090, 0.0068)
        if w_wpad > 0.01:
            if not en_medio:
                p.x += 0.0036 * w_wpad
            p.y -= 0.0040 * w_wpad
            p.z -= 0.0010 * w_wpad

        # 2. Surco philtrum nítido bajo la trufa
        w_phil = _gauss(p, Vector((0.0, -0.2930, 0.2815)), 0.0022, 0.0055, 0.0052)
        if w_phil > 0.01:
            p.y += 0.0026 * w_phil

        # 3. Trufa (rhinarium) saliente con relieve triangular real
        w_nose = _gauss(p, nose, 0.0060, 0.0055, 0.0042)
        if w_nose > 0.01:
            p.y -= 0.0028 * w_nose
            p.z += 0.0012 * w_nose

        # 4. Puente nasal recto + stop suave entre ojos + bóveda frontal elegante
        w_bridge = _gauss(p, Vector((0.0, -0.281, 0.296)), 0.0070, 0.0100, 0.0055)
        if w_bridge > 0.01:
            p.z += 0.0016 * w_bridge

        w_stop = _gauss(p, Vector((0.0, -0.272, 0.305)), 0.0090, 0.0075, 0.0065)
        if w_stop > 0.01:
            p.z -= 0.0014 * w_stop
            p.y += 0.0010 * w_stop

        w_crown = _gauss(p, Vector((0.0, -0.236, 0.335)), 0.025, 0.024, 0.014)
        if w_crown > 0.01:
            p.z += 0.0032 * w_crown

        # 5. Arcos superciliares protectores sobre los ojos y pómulo cigomático real
        w_brow = _gauss(p, ojo + Vector((0.002, -0.004, 0.0135)), 0.012, 0.011, 0.0065)
        if w_brow > 0.01:
            p.z += 0.0028 * w_brow
            p.y -= 0.0024 * w_brow

        w_zig = _gauss(p, A.CRANEO_L["zygomatic_mid"] + Vector((0.005, 0.0, -0.002)), 0.014, 0.018, 0.013)
        if w_zig > 0.01 and not en_medio:
            p.x += 0.0026 * w_zig

        # 6. Surco labial suave y mentón compacto y estrecho (retraído bajo el labio superior como en Felis catus)
        w_mouth = _gauss(p, Vector((0.0080, -0.284, 0.2746)), 0.012, 0.012, 0.0030)
        if w_mouth > 0.02:
            p.y += 0.0020 * w_mouth
            if not en_medio:
                p.x -= 0.0012 * w_mouth

        w_chin = _gauss(p, chin + Vector((0.0, -0.001, 0.0020)), 0.0085, 0.0090, 0.0062)
        if w_chin > 0.01:
            p.z -= 0.0012 * w_chin
            p.y += 0.0010 * w_chin  # mentón ligeramente retraído como en gato real!
            if not en_medio:
                p.x *= (1.0 - 0.22 * w_chin)

        if en_medio:
            p.x = 0.0


def _esculpir_narinas_3d(obj: bpy.types.Object):
    """Talla dos narinas (fosas nasales) huecas reales en forma de coma sobre la trufa subdividida."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    capa_pliegue = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")
    bm.faces.ensure_lookup_table()

    for signo in (1, -1):
        objetivo = Vector((signo * 0.0038, -0.2958, 0.2882))
        candidatas = [
            f for f in bm.faces
            if f.calc_center_median().x * signo > 0.0012
            and f.calc_center_median().y < -0.291
            and f.normal.y < -0.35
        ]
        if not candidatas:
            continue
        candidatas.sort(key=lambda f: (f.calc_center_median() - objetivo).length)
        semillas = candidatas[:2]

        # Inset fino para crear el ala nasal carnosa manteniendo un orificio 3D bien legible tras Subsurf
        res_in = bmesh.ops.inset_region(
            bm, faces=semillas, thickness=0.00022, depth=0.00025,
            use_boundary=True, use_even_offset=True, use_relative_offset=False,
        )
        for f in res_in["faces"]:
            f.material_index = 0

        # Abrir y perfilar suavemente el borde de la narina en forma de coma felina (inclinada hacia el philtrum)
        verts_orificio = {v for f in semillas for v in f.verts}
        ctr_o = sum((v.co for v in verts_orificio), Vector()) / max(1, len(verts_orificio))
        for v in verts_orificio:
            d = v.co - ctr_o
            # Ensanchar ligeramente el ala lateral (+signo*X, +Z) y ahusar hacia el philtrum (-signo*X, -Z)
            lat_f = 1.28 if d.x * signo > 0.0 else 1.05
            z_off = 0.00035 if d.x * signo > 0.0 else -0.00025
            v.co = ctr_o + Vector((d.x * lat_f, d.y, d.z * 1.18 + z_off))

        # Pliegue marcado en el borde del orificio para que Subsurf mantenga las narinas 3D nítidas
        for f in semillas:
            for e in f.edges:
                if any(nf in res_in["faces"] for nf in e.link_faces):
                    e[capa_pliegue] = 0.72

        # Extruir 2 anillos hacia adentro-atrás-arriba formando la cavidad nasal real (material 6)
        # Eliminar las caras base originales tras extruir para evitar tapas internas no-manifold!
        caras_actuales = list(semillas)
        for dx, dy, dz, esc in (
            (-signo * 0.0004, 0.0028, 0.0005, 0.86),
            (-signo * 0.0006, 0.0040, 0.0010, 0.52),
        ):
            viejas = [f for f in caras_actuales if f.is_valid]
            ret = bmesh.ops.extrude_face_region(bm, geom=viejas)
            verts_ext = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
            caras_ext = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]
            bmesh.ops.delete(bm, geom=viejas, context="FACES_ONLY")
            aristas_sueltas = [e for e in bm.edges if len(e.link_faces) == 0]
            if aristas_sueltas:
                bmesh.ops.delete(bm, geom=aristas_sueltas, context="EDGES")
            ctr = sum((v.co for v in verts_ext if v.is_valid), Vector()) / max(1, sum(1 for v in verts_ext if v.is_valid))
            for v in verts_ext:
                if v.is_valid:
                    v.co = ctr + (v.co - ctr) * esc + Vector((dx, dy, dz))
            for f in caras_ext:
                if f.is_valid:
                    f.material_index = 6
            for v in verts_ext:
                if not v.is_valid:
                    continue
                for f in v.link_faces:
                    if f.is_valid and f not in res_in["faces"]:
                        f.material_index = 6
            caras_actuales = [f for f in caras_ext if f.is_valid]

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(obj.data)
    bm.free()


# Anillos de cavidad bucal cosida (borde labial enrollado, encía compacta, paladar con rugae / piso y garganta)
_CAVIDAD = [
    (0.0018, 0.0004, -0.0002, 0.95, 0.84),   # borde labial interior enrollado (0 fuga cerrada!)
    (0.0036, 0.0038, -0.0008, 0.86, 0.66),   # línea de encía compacta (caninos sup ~±8 mm, inf ~±6.2 mm!)
    (0.0064, 0.0050, -0.0011, 0.80, 0.52),   # encía hacia paladar y piso mandibular (estrictamente dentro de la quijada!)
    (0.32,   0.0056, -0.0011, 0.78, 0.48),   # paladar duro anterior (con rugae) y piso mandibular
    (0.64,   0.0054, -0.0009, 0.72, 0.44),   # paladar posterior y base lingual
    (0.88,   0.0032, -0.0006, 0.62, 0.38),   # garganta / faringe oscura detrás de la lengua
]


def _camino_labio(bm: bmesh.types.BMesh) -> list:
    """Camino de aristas de comisura a comisura siguiendo `labio_z(p)` (Dijkstra, comisura compacta)."""
    zona = {
        v for v in bm.verts
        if v.co.y < LABIO_COMISURA_Y + 0.0035 and v.co.z > 0.258 and abs(v.co.z - labio_z(v.co)) < 0.0065
    }

    def extremo(signo: int):
        cand = [v for v in zona if v.co.x * signo > 0.010]
        return min(cand, key=lambda v: abs(v.co.y - LABIO_COMISURA_Y) + 1.4 * abs(v.co.z - labio_z(v.co)))

    ini, fin = extremo(1), extremo(-1)
    dist, previo, cola = {ini: 0.0}, {}, [(0.0, id(ini), ini)]
    while cola:
        d, _, v = heapq.heappop(cola)
        if v is fin:
            break
        if d > dist[v]:
            continue
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in zona:
                continue
            medio = (v.co + w.co) * 0.5
            desvio = abs(medio.z - labio_z(medio))
            nd = d + (v.co - w.co).length * (1.0 + (desvio / 0.0005) ** 2)
            if nd < dist.get(w, 1e9):
                dist[w], previo[w] = nd, (v, e)
                heapq.heappush(cola, (nd, id(w), w))
    aristas, v = [], fin
    while v is not ini:
        v, e = previo[v]
        aristas.append(e)
    return aristas


def _abrir_boca_anatomica(obj: bpy.types.Object) -> dict:
    """Rasga limpiamente la línea labial, cose la cavidad bucal con rugae y marca `mandibula` por topología."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    capa_prof = bm.verts.layers.float.new("boca_prof")
    capa_labio = bm.verts.layers.float.new("labio")
    capa_mand = bm.verts.layers.float.new("mandibula")
    capa_pliegue = bm.edges.layers.float.get("crease_edge") or bm.edges.layers.float.new("crease_edge")

    camino = _camino_labio(bm)
    orden = [camino[0].verts[0] if camino[0].verts[0] not in camino[1].verts else camino[0].verts[1]]
    for e in camino:
        orden.append(e.other_vert(orden[-1]))
    vecinos_piel = {w for v in orden for e in v.link_edges for w in (e.other_vert(v),)} - set(orden)

    # Relajar zigzag de Dijkstra sobre la curva suave del labio
    for _ in range(5):
        qs = [v.co.copy() for v in orden]
        for i in range(1, len(orden) - 1):
            orden[i].co = qs[i].lerp((qs[i - 1] + qs[i + 1]) * 0.5, 0.62)
        for v in orden:
            v.co.z = labio_z(v.co)
        for w in vecinos_piel:
            prom = sum((n.co for e in w.link_edges for n in (e.other_vert(w),)), Vector()) / len(w.link_edges)
            w.co = w.co.lerp(prom, 0.25)

    bmesh.ops.split_edges(bm, edges=camino)

    # Recolectar el borde único de la ranura (pliegue suave en comisuras para evitar cicatriz lateral)
    vecinos = {}
    for e in bm.edges:
        if e.is_boundary:
            ym = 0.5 * (e.verts[0].co.y + e.verts[1].co.y)
            t_com = min(1.0, max(0.0, (ym - (-0.278)) / (LABIO_COMISURA_Y - (-0.278))))
            e[capa_pliegue] = 0.42 * (1.0 - 0.65 * t_com)
            for v in e.verts:
                vecinos.setdefault(v, []).append(e.other_vert(v))
    assert sorted({len(v) for v in vecinos.values()}) == [2], "El borde labial no es un lazo simple"
    lazo = [next(iter(vecinos))]
    while len(lazo) <= len(vecinos):
        sig = [v for v in vecinos[lazo[-1]] if v not in lazo[-2:]]
        if not sig or sig[0] is lazo[0]:
            break
        lazo.append(sig[0])
    assert len(lazo) == len(vecinos), "La boca debe formar un único lazo cerrado"

    # Clasificar labio superior vs inferior POR TOPOLOGÍA (dos cadenas entre comisuras)
    i1, i2 = sorted(lazo.index(v) for v in (orden[0], orden[-1]))
    cad_a = lazo[i1 + 1:i2]
    cad_b = lazo[i2 + 1:] + lazo[:i1]

    def altura_media(cad):
        vals = [f.calc_center_median().z - labio_z(f.calc_center_median()) for v in cad for f in v.link_faces]
        return sum(vals) / max(1, len(vals))

    arriba = set(cad_a if altura_media(cad_a) > altura_media(cad_b) else cad_b)
    lados = []
    for i, v in enumerate(lazo):
        lado = 0 if i in (i1, i2) else (1 if v in arriba else -1)
        v[capa_labio] = float(lado)
        lados.append((v.co.copy(), lado))

    # Flood-fill topológico de piel de la mandíbula (cubre todo el labio inferior hasta la comisura
    # y se detiene estrictamente bajo `labio_z` y antes de la comisura -> imposible cruzar al labio superior!)
    comisuras = {lazo[i1], lazo[i2]}
    arriba_lazo = {v for v, (_, lado) in zip(lazo, lados) if lado > 0}
    pila = [v for v, (_, lado) in zip(lazo, lados) if lado < 0]
    visto = set(pila)
    while pila:
        v = pila.pop()
        v[capa_mand] = 1.0
        for e in v.link_edges:
            w = e.other_vert(v)
            if w in visto or w in comisuras or w in arriba_lazo:
                continue
            if w.co.y > LABIO_COMISURA_Y - 0.0004 or w.co.z < 0.252:
                continue
            if w.co.z > labio_z(w.co) - 0.0003:
                continue
            visto.add(w)
            pila.append(w)
    assert not (visto & arriba_lazo), "El relleno de la mandíbula cruzó al labio superior"

    # Extruir cavidad bucal cosida al borde labial + rugae en paladar duro
    anillos = [lazo]
    encia = {"sup": [], "inf": []}
    for k, (avance, dz_s, dz_i, ancho_s, ancho_i) in enumerate(_CAVIDAD, start=1):
        nuevo = []
        for q, lado in lados:
            dz = dz_s if lado > 0 else (dz_i if lado < 0 else 0.0)
            ancho = ancho_s if lado > 0 else (ancho_i if lado < 0 else 0.5 * (ancho_s + ancho_i))
            base = Vector((q.x * ancho, q.y, 0.0))
            hacia = Vector((GARGANTA_PT.x, GARGANTA_PT.y, 0.0)) - base
            t = min(1.0, avance / max(hacia.length, 1e-6)) if avance < 0.01 else avance
            p = base + hacia * t
            # Sutiles crestas palatinas (rugae) en paladar duro superior (anillos 4 y 5)
            rugae = (0.00045 * math.sin(p.y * 550.0)) if (lado > 0 and k in (4, 5)) else 0.0
            p.z = labio_z(p) + dz + rugae
            nv = bm.verts.new(p)
            nv[capa_prof] = k / len(_CAVIDAD)
            nv[capa_labio] = float(lado)
            nuevo.append(nv)
            if k == 2 and lado != 0:
                encia["sup" if lado > 0 else "inf"].append(p.copy())
        prev_a = anillos[-1]
        n = len(prev_a)
        for i in range(n):
            f = bm.faces.new((prev_a[i], prev_a[(i + 1) % n], nuevo[(i + 1) % n], nuevo[i]))
            # Anillo 1 es el borde labial enrollado (piel exterior -> 0 línea rosa con boca cerrada!)
            f.material_index = 0 if k == 1 else 4
        anillos.append(nuevo)

    ultimo = anillos[-1]
    fondo_p = Vector((GARGANTA_PT.x, GARGANTA_PT.y + 0.003, labio_z(GARGANTA_PT)))
    fondo = bm.verts.new(fondo_p)
    fondo[capa_prof] = 1.0
    for i in range(len(ultimo)):
        f = bm.faces.new((ultimo[i], ultimo[(i + 1) % len(ultimo)], fondo))
        f.material_index = 4

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(obj.data)
    bm.free()
    return encia


def _asignar_materiales_cabeza(obj: bpy.types.Object):
    """Genera el mapa `UV_Cara` (proyección frontal de hocico/trufa) y preserva boca/delineado/narinas.

    El contorno exacto de la trufa felina se resuelve por SDF analítico sobre `UV_Cara` en el shader,
    eliminando por completo cualquier borde escalonado de polígonos incluso en close-up macro.
    """
    mesh = obj.data
    uv_layer = mesh.uv_layers.get("UV_Cara") or mesh.uv_layers.new(name="UV_Cara")
    verts = mesh.vertices
    for poly in mesh.polygons:
        c = poly.center
        es_frente = (c.y < -0.285) and (poly.normal.y < -0.20)
        for li in poly.loop_indices:
            p = verts[mesh.loops[li].vertex_index].co
            if es_frente:
                # Centrado en el corazón de la trufa (0.0, 0.2882); 1 unidad UV = 20 mm
                u = 0.5 + p.x / 0.020
                v = 0.5 + (p.z - 0.2882) / 0.020
            else:
                u, v = 5.0, 5.0
            uv_layer.data[li].uv = (u, v)

        if poly.material_index in (4, 5, 6):  # Boca, Delineado_Ojo y Narinas 3D ya marcados
            continue
        poly.material_index = 0


# ================================================================================================
# 2. OREJAS FELINAS DE ALTA PRECISIÓN (HÉLIX, CONCHA, TRAGO Y BOLSA DE HENRY) — 100 % AISLADAS
# ================================================================================================
def _construir_oreja_hero(coleccion, signo: int, suf: str, materiales: list) -> bpy.types.Object:
    """Construye una oreja felina anatómica independiente con hélix, trago y Bolsa de Henry.

    Vive como malla propia emparentada al rig (`ear_base`, `ear_mid`, `ear_tip`) bajo
    `ear_scutiform`, garantizando **0,000 mm de deformación en la bóveda craneal** al rotar 150°
    o aplanar completamente (`EAD103`).
    """
    E = A.lado(A.OREJA_L, signo)
    eje_up = (E["tip"] - E["base"]).normalized()
    eje_fwd = Vector((signo * 0.24, -0.96, 0.08)).normalized()
    eje_lat = eje_fwd.cross(eje_up).normalized()
    if eje_lat.x * signo < 0:
        eje_lat = -eje_lat
    eje_fwd = eje_up.cross(eje_lat).normalized()

    bm = bmesh.new()
    # Perfil de 9 anillos desde el cuello basal anidado suavemente en la sien hasta la punta
    n_arc = 22
    niveles = [
        # (t, w_lat, d_back, d_front, concav_concha, espesor_borde, bolsa_henry)
        (-0.22, 0.0138, 0.0112, 0.0084, 0.0010, 0.0022, 0.0000),  # cuello cartilaginoso anidado en sien
        (-0.02, 0.0160, 0.0120, 0.0086, 0.0042, 0.0024, 0.0006),  # entrada conducto / trago
        ( 0.14, 0.0172, 0.0124, 0.0080, 0.0070, 0.0022, 0.0034),  # zona de Bolsa de Henry (borde lateral!)
        ( 0.27, 0.0168, 0.0112, 0.0070, 0.0078, 0.0020, 0.0040),  # pico de Bolsa de Henry
        ( 0.42, 0.0152, 0.0100, 0.0058, 0.0070, 0.0018, 0.0014),  # mitad de concha profunda
        ( 0.58, 0.0126, 0.0082, 0.0046, 0.0054, 0.0016, 0.0000),
        ( 0.74, 0.0094, 0.0060, 0.0034, 0.0036, 0.0014, 0.0000),
        ( 0.88, 0.0056, 0.0038, 0.0022, 0.0016, 0.0012, 0.0000),
        ( 0.97, 0.0026, 0.0020, 0.0013, 0.0005, 0.0010, 0.0000),  # punta suavemente redondeada
    ]

    anillos = []
    t_por_vert = {}
    henry_por_vert = {}
    for t, w_lat, d_bk, d_fw, conc, esp, b_henry in niveles:
        centro = E["base"].lerp(E["tip"], t)
        ring = []
        for k in range(n_arc):
            ang = 2.0 * math.pi * k / n_arc
            ca, sa = math.cos(ang), math.sin(ang)
            # sa > 0 -> cara anterior (concha abierta hacia -Y); sa < 0 -> dorso convexo de la oreja
            if sa > 0.0:
                # Concha cóncava profunda en el centro y borde hélix enrollado hacia adelante en los costados
                prof = d_fw * (sa ** 0.75) - conc * (sa ** 1.35) * (1.0 - 0.55 * (ca * ca))
                # Trago / antitrago (pequeño relieve carnoso en la base inferior)
                if 0.02 <= t <= 0.22 and abs(ca) < 0.45:
                    prof += 0.0022 * (1.0 - abs(ca) / 0.45)
            else:
                prof = -d_bk * ((-sa) ** 0.82)

            lat = w_lat * ca
            # Bolsa de Henry (pliegue cutáneo marginal en el borde látero-posterior: ca > 0.6, sa cercano a 0)
            w_h = 0.0
            if b_henry > 0.0 and ca > 0.55:
                w_h = ((ca - 0.55) / 0.45) * math.exp(-((sa + 0.15) / 0.45) ** 2)
                # Doblez saliente hacia atrás/afuera creando el bolsillo característico del gato!
                lat += b_henry * 0.95 * w_h
                prof -= b_henry * 0.85 * w_h * (1.0 if sa < 0.1 else -0.5)

            # Leve reborde del hélix en el borde medial (ca < -0.6)
            if ca < -0.65 and sa > -0.1:
                prof += esp * 0.45 * ((-ca - 0.65) / 0.35)

            p = centro + eje_lat * lat + eje_fwd * prof
            v = bm.verts.new(p)
            ring.append(v)
            t_por_vert[v] = t
            henry_por_vert[v] = w_h
        anillos.append((t, ring))

    for i in range(len(anillos) - 1):
        t0, r0 = anillos[i]
        t1, r1 = anillos[i + 1]
        tm = 0.5 * (t0 + t1)
        for k in range(n_arc):
            k2 = (k + 1) % n_arc
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            ang_m = 2.0 * math.pi * (k + 0.5) / n_arc
            # Interior de la concha (mat_idx = 2: OrejaIn rosado suave)
            es_concha = (0.10 < tm < 0.78) and (math.sin(ang_m) > 0.42) and (abs(math.cos(ang_m)) < 0.74)
            f.material_index = 2 if es_concha else 0
            f.smooth = True

    # Cerrar punta redondeada y base interna
    punta_v = bm.verts.new(E["tip"] + eje_up * 0.0020)
    t_por_vert[punta_v] = 1.0
    henry_por_vert[punta_v] = 0.0
    r_top = anillos[-1][1]
    for k in range(0, n_arc, 2):
        f = bm.faces.new((r_top[k], r_top[(k + 1) % n_arc], r_top[(k + 2) % n_arc], punta_v))
        f.material_index = 0
        f.smooth = True

    base_v = bm.verts.new(E["base"] - eje_up * 0.0065)
    t_por_vert[base_v] = -0.10
    henry_por_vert[base_v] = 0.0
    r_bot = anillos[0][1]
    for k in range(0, n_arc, 2):
        f = bm.faces.new((r_bot[(k + 2) % n_arc], r_bot[(k + 1) % n_arc], r_bot[k], base_v))
        f.material_index = 0
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()

    # Guardar pesos por índice y marcas de Bolsa de Henry ANTES de destruir BMesh
    pesos_oreja = []
    henry_idx = []
    for v in bm.verts:
        t = t_por_vert[v]
        # Distribución suave a lo largo de ear_base (0..0.45), ear_mid (0.35..0.85), ear_tip (0.75..1.0)
        if t <= 0.35:
            wb, wm, wt = 1.0, 0.0, 0.0
        elif t <= 0.65:
            u = (t - 0.35) / 0.30
            u = u * u * (3.0 - 2.0 * u)
            wb, wm, wt = 1.0 - u, u, 0.0
        elif t <= 0.88:
            u = (t - 0.65) / 0.23
            u = u * u * (3.0 - 2.0 * u)
            wb, wm, wt = 0.0, 1.0 - u, u
        else:
            wb, wm, wt = 0.0, 0.0, 1.0
        pesos_oreja.append((v.index, wb, wm, wt))
        henry_idx.append((v.index, henry_por_vert[v], t))

    mesh = bpy.data.meshes.new(f"Oreja_Hero{suf}")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    for m in materiales:
        mesh.materials.append(m)

    obj = bpy.data.objects.new(f"Oreja_Hero{suf}", mesh)
    coleccion.objects.link(obj)

    # Vertex groups: exclusivamente ear_base/mid/tip (0 % peso en cráneo!)
    vg_b = obj.vertex_groups.new(name=f"ear_base{suf}")
    vg_m = obj.vertex_groups.new(name=f"ear_mid{suf}")
    vg_t = obj.vertex_groups.new(name=f"ear_tip{suf}")
    for vi, wb, wm, wt in pesos_oreja:
        if wb > 1e-4:
            vg_b.add([vi], wb, "REPLACE")
        if wm > 1e-4:
            vg_m.add([vi], wm, "REPLACE")
        if wt > 1e-4:
            vg_t.add([vi], wt, "REPLACE")

    # Guardar metadatos para Shape Keys correctivos (Bolsa de Henry + Constrictor EAD107)
    obj["henry_meta"] = str(len(henry_idx))
    subd = obj.modifiers.new("Subdivision", "SUBSURF")
    subd.levels = 1
    subd.render_levels = 1

    return obj, {"eje_up": eje_up, "eje_lat": eje_lat, "eje_fwd": eje_fwd, "henry_idx": henry_idx}


# ================================================================================================
# 3. OJOS CON PUPILA VERTICAL FOTOREACTIVA + TERCER PÁRPADO (MEMBRANA NICTITANTE)
# ================================================================================================
def _crear_ojos_y_nictitantes(coleccion, mat_ojo, mat_nict) -> dict:
    """Crea globos oculares con eje local -Y hacia adelante + membranas nictitantes funcionales."""
    res = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        c = A.OJO_L["center"].copy()
        c.x *= signo
        r = A.OJO_L["radius"]

        # Globo ocular con córnea suavemente convexa en -Y local
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=22, radius=r)
        bmesh.ops.rotate(bm, verts=bm.verts, matrix=Matrix.Rotation(math.radians(90.0), 3, "X"))
        for v in bm.verts:
            if v.co.y < -r * 0.72:
                t = (-v.co.y - r * 0.72) / (r * 0.28)
                v.co.y -= 0.0008 * (t ** 1.6)
        mesh = bpy.data.meshes.new(f"Ojo_Hero{suf}")
        bm.to_mesh(mesh)
        bm.free()
        for p in mesh.polygons:
            p.use_smooth = True
        mesh.materials.append(mat_ojo)

        obj = bpy.data.objects.new(f"Ojo_Hero{suf}", mesh)
        coleccion.objects.link(obj)
        obj.location = c
        yaw = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        pitch = math.radians(A.OJO_L["pitch_deg"])
        obj.rotation_euler = Euler((pitch, 0.0, yaw), "XYZ")
        res[f"ojo{suf}"] = obj

        # Tercer párpado (membrana nictitante): casquete fino rosado en el ángulo lagrimal interno
        bm_n = bmesh.new()
        r_n = r + 0.00055
        n_u, n_v = 10, 12
        grid = []
        for iu in range(n_u):
            u = iu / (n_u - 1)  # 0 = borde nasal interno, 1 = borde libre diagonal
            phi = math.radians(-58.0 + 54.0 * u) * signo  # se extiende desde medial hacia afuera
            col = []
            for iv in range(n_v):
                v_f = iv / (n_v - 1)
                theta = math.radians(-38.0 + 72.0 * v_f)
                # Borde libre curvo en diagonal (típico del tercer párpado felino)
                phi_eff = phi - signo * math.radians(14.0 * v_f * u)
                p_loc = Vector((
                    math.sin(phi_eff) * math.cos(theta) * r_n,
                    -math.cos(phi_eff) * math.cos(theta) * r_n,
                    math.sin(theta) * r_n,
                ))
                col.append(bm_n.verts.new(p_loc))
            grid.append(col)
        for iu in range(n_u - 1):
            for iv in range(n_v - 1):
                f = bm_n.faces.new((grid[iu][iv], grid[iu + 1][iv], grid[iu + 1][iv + 1], grid[iu][iv + 1]))
                f.smooth = True
        bmesh.ops.solidify(bm_n, geom=bm_n.faces[:], thickness=0.00035)
        bmesh.ops.recalc_face_normals(bm_n, faces=bm_n.faces)
        mesh_n = bpy.data.meshes.new(f"Nictitante{suf}")
        bm_n.to_mesh(mesh_n)
        bm_n.free()
        for p in mesh_n.polygons:
            p.use_smooth = True
        mesh_n.materials.append(mat_nict)

        obj_n = bpy.data.objects.new(f"Nictitante{suf}", mesh_n)
        coleccion.objects.link(obj_n)
        obj_n.location = c
        # En reposo queda escondida en el ángulo nasal interno (+-36° hacia medial)
        obj_n.rotation_euler = Euler((pitch, 0.0, yaw - signo * math.radians(34.0)), "XYZ")
        res[f"nict{suf}"] = obj_n

    return res


# ================================================================================================
# 4. DENTADURA (30 DIENTES SOBRE ENCÍA REAL) + LENGUA ARTICULADA DE 3 SEGMENTOS
# ================================================================================================
def _diente_hero(bm: bmesh.types.BMesh, raiz: Vector, eje: Vector, largo: float, radio: float,
                 curva: Vector = Vector(), a_lo_largo: Vector | None = None, alargado: float = 1.0):
    eje = eje.normalized()
    u = (a_lo_largo - eje * a_lo_largo.dot(eje)).normalized() if a_lo_largo else eje.orthogonal().normalized()
    w = eje.cross(u).normalized()
    u = u * alargado
    segs = 8
    anillos = []
    for t, r in ((0.0, radio), (0.42, radio * 0.84), (0.78, radio * 0.45), (1.0, radio * 0.06)):
        c = raiz + eje * (largo * t) + curva * (t * t)
        anillos.append([
            bm.verts.new(c + (u * math.cos(2 * math.pi * k / segs) + w * math.sin(2 * math.pi * k / segs)) * r)
            for k in range(segs)
        ])
    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.smooth = True
    bm.faces.new(anillos[0][::-1])
    bm.faces.new(anillos[-1])


def _incisivo_cuadrado(bm: bmesh.types.BMesh, raiz: Vector, eje: Vector, largo: float,
                       ancho: float, grosor: float, a_lo_largo: Vector):
    """Incisivo felino diminuto de forma cuadrada y borde incisal plano (sin punta!)."""
    eje = eje.normalized()
    u = (a_lo_largo - eje * a_lo_largo.dot(eje)).normalized()
    w = eje.cross(u).normalized()
    # Perfil rectangular/cuadrado con esquinas levemente biseladas (8 vértices por anillo)
    esquinas = [
        ( 0.85,  0.55), ( 0.55,  0.85),
        (-0.55,  0.85), (-0.85,  0.55),
        (-0.85, -0.55), (-0.55, -0.85),
        ( 0.55, -0.85), ( 0.85, -0.55),
    ]
    segs = len(esquinas)
    anillos = []
    # Mismo ancho cuadrado hasta la punta plana (t=1.0), con leve bisel en 0.92 para lectura nítida
    for t, su, sw in ((0.0, 0.88, 0.92), (0.55, 1.00, 0.95), (0.92, 1.00, 0.88), (1.0, 0.92, 0.72)):
        c = raiz + eje * (largo * t)
        anillos.append([
            bm.verts.new(c + u * (cu * ancho * su) + w * (cw * grosor * sw))
            for cu, cw in esquinas
        ])
    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(segs):
            k2 = (k + 1) % segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.smooth = False
    bm.faces.new(anillos[0][::-1]).smooth = False
    bm.faces.new(anillos[-1]).smooth = False


def _sobre_encia(arco: list, signo: int, s_arco: float) -> tuple[Vector, Vector, Vector]:
    lado = [p for p in arco if p.x * signo >= 0.0]
    lado.sort(key=lambda p: math.atan2(abs(p.x), GARGANTA_PT.y - p.y))
    pts = [Vector((0.0, lado[0].y, lado[0].z))] + lado
    acum = 0.0
    for p0, p1 in zip(pts, pts[1:]):
        l = (p1 - p0).length
        if acum + l >= s_arco or p1 is pts[-1]:
            p = p0.lerp(p1, min(1.0, (s_arco - acum) / max(l, 1e-6)))
            adentro = Vector((GARGANTA_PT.x - p.x, GARGANTA_PT.y - p.y, 0.0)).normalized()
            return p, adentro, (p1 - p0).normalized()
        acum += l
    return pts[-1], Vector((0, 1, 0)), Vector((0, 1, 0))


def _crear_boca_interna(coleccion, encia: dict, mat_diente, mat_lengua) -> dict:
    """Crea Lengua carnosa y ancha articulada (3 segmentos con surco medial) + Dientes Sup/Inf (30 piezas)."""
    # Lengua felina real: contenida estrictamente ENCIMA del piso mandibular y DETRÁS de los incisivos!
    p_root = Vector((0.0, -0.252, 0.2768))
    p_mid = Vector((0.0, -0.267, 0.2756))
    p_tip = Vector((0.0, -0.281, 0.2742))
    pts = [
        p_root,
        p_root.lerp(p_mid, 0.5),
        p_mid,
        p_mid.lerp(p_tip, 0.5),
        p_tip,
    ]
    radios = [(0.0066, 0.0022), (0.0074, 0.0022), (0.0072, 0.0020), (0.0060, 0.0017), (0.0044, 0.0011)]
    bm_l = bmesh.new()
    rings = []
    n = 16
    for p, (rx, rz) in zip(pts, radios):
        ring = []
        for k in range(n):
            ang = 2.0 * math.pi * k / n
            ca, sa = math.cos(ang), math.sin(ang)
            # Surco dorsal medial felino en la cara superior (sa > 0.6)
            surco = -0.00075 * max(0.0, (sa - 0.55) / 0.45) ** 2
            ring.append(bm_l.verts.new(p + Vector((rx * ca, 0.0, rz * sa + surco))))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(n):
            k2 = (k + 1) % n
            f = bm_l.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.smooth = True
    for ring, off in ((rings[0], Vector((0, 0.0035, 0))), (rings[-1], Vector((0, -0.0035, 0.0002)))):
        c_v = bm_l.verts.new((sum((v.co for v in ring), Vector()) / n) + off)
        for k in range(0, n, 2):
            bm_l.faces.new((ring[k], ring[(k + 1) % n], ring[(k + 2) % n], c_v))
    bmesh.ops.recalc_face_normals(bm_l, faces=bm_l.faces)
    mesh_l = bpy.data.meshes.new("Lengua_Hero")
    bm_l.to_mesh(mesh_l)
    bm_l.free()
    for p in mesh_l.polygons:
        p.use_smooth = True
    mesh_l.materials.append(mat_lengua)
    lengua = bpy.data.objects.new("Lengua_Hero", mesh_l)
    coleccion.objects.link(lengua)

    def _dentadura(nombre: str, arco: list, abajo: bool) -> bpy.types.Object:
        bm_d = bmesh.new()
        arriba = Vector((0, 0, 1))
        if abajo:
            # (s_arco, corona, radio, alarg, apert, es_incisivo)
            # 6 incisivos pequeños cuadrados (mismo largo!) + 2 caninos inferiores + premolares/molar
            piezas = [
                (0.0007, 0.0010, 0.00048, 1.0, 0.0, True),
                (0.0019, 0.0011, 0.00048, 1.0, 0.0, True),
                (0.0031, 0.0012, 0.00052, 1.0, 0.0, True),
                (0.0056, 0.0054, 0.00140, 1.0, 0.24, False),
                (0.0102, 0.0022, 0.00080, 1.8, 0.0, False),
                (0.0138, 0.0027, 0.00090, 2.0, 0.0, False),
                (0.0176, 0.0032, 0.00100, 2.2, 0.0, False),
            ]
        else:
            # 6 incisivos pequeños cuadrados (mismo largo!) + 2 caninos superiores + premolares P2/P3/P4 + M1
            piezas = [
                (0.0008, 0.0014, 0.00050, 1.0, 0.0, True),
                (0.0021, 0.0015, 0.00052, 1.0, 0.0, True),
                (0.0034, 0.0017, 0.00058, 1.0, 0.0, True),
                (0.0072, 0.0068, 0.00155, 1.0, 0.10, False),
                (0.0102, 0.0012, 0.00055, 1.4, 0.0, False),
                (0.0136, 0.0024, 0.00085, 2.0, 0.0, False),
                (0.0174, 0.0033, 0.00102, 2.4, 0.0, False),
                (0.0208, 0.0010, 0.00060, 1.3, 0.0, False),
            ]
        for signo in (1, -1):
            for s_arco, corona, radio, alarg, apert, es_inc in piezas:
                p, adentro, tang = _sobre_encia(arco, signo, s_arco)
                sentido = ((arriba if abajo else -arriba) - adentro * apert).normalized()
                raiz = p + adentro * (0.0014 if abajo else 0.0005) - sentido * (0.0006 if abajo else 0.0010)
                if es_inc:
                    _incisivo_cuadrado(bm_d, raiz, sentido, corona + 0.0010, radio * 1.10, radio * 0.85, tang)
                else:
                    curva = adentro * (0.0008 if corona > 0.004 else 0.0)
                    _diente_hero(bm_d, raiz, sentido, corona + 0.0010, radio, curva, tang, alarg)
        bmesh.ops.recalc_face_normals(bm_d, faces=bm_d.faces)
        mesh_d = bpy.data.meshes.new(nombre)
        bm_d.to_mesh(mesh_d)
        bm_d.free()
        mesh_d.materials.append(mat_diente)
        obj = bpy.data.objects.new(nombre, mesh_d)
        coleccion.objects.link(obj)
        return obj

    return {
        "lengua":      lengua,
        "dientes_sup": _dentadura("Dientes_Sup_Hero", encia["sup"], abajo=False),
        "dientes_inf": _dentadura("Dientes_Inf_Hero", encia["inf"], abajo=True),
    }


# ================================================================================================
# 5. VIBRISAS (BIGOTES MISTACIALES, SUPERCILIARES Y GENALES) — CON METADATOS PARA AU200/201/202
# ================================================================================================
def _crear_vibrisas(coleccion, mat_vibrisa) -> tuple[bpy.types.Object, list]:
    """Crea 12 vibrisas mistaciales + 4 superciliares + 2 genales por lado (malla fina ahusada)."""
    bm = bmesh.new()
    meta_verts = []  # lista de (vert_idx, signo, es_mistacial, t_largo)

    def agregar_bigote(raiz: Vector, dir_ini: Vector, largo: float, caida: float,
                       r_base: float, signo: int, es_mist: bool):
        n_seg = 7
        segs_c = 5
        d0 = dir_ini.normalized()
        pts = []
        for i in range(n_seg):
            t = i / (n_seg - 1)
            # Curva elegante natural hacia afuera-atrás y levemente descendente
            p = raiz + d0 * (largo * t) + Vector((0.0, 0.010 * (t * t), -caida * (t ** 1.7)))
            pts.append((t, p))
        anillos = []
        for i, (t, p) in enumerate(pts):
            tang = (pts[min(n_seg - 1, i + 1)][1] - pts[max(0, i - 1)][1]).normalized()
            u = tang.orthogonal().normalized()
            v = tang.cross(u).normalized()
            r = r_base * (1.0 - 0.86 * (t ** 1.1))
            ring = []
            for k in range(segs_c):
                a = 2.0 * math.pi * k / segs_c
                vert = bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r)
                ring.append(vert)
                meta_verts.append((vert, signo, es_mist, t))
            anillos.append(ring)
        for r0, r1 in zip(anillos, anillos[1:]):
            for k in range(segs_c):
                k2 = (k + 1) % segs_c
                f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
                f.smooth = True

    for signo in (1, -1):
        # 4 hileras mistaciales sobre el whisker pad (3 bigotes por hilera = 12 por lado)
        hileras = [
            (0.2832, 0.052, 0.008,  0.10),
            (0.2810, 0.062, 0.012,  0.02),
            (0.2788, 0.064, 0.015, -0.06),
            (0.2768, 0.050, 0.014, -0.14),
        ]
        for z_h, largo_base, caida, dz_dir in hileras:
            for j, (dx, dy, k_len) in enumerate(((0.0125, -0.2905, 0.86),
                                                 (0.0165, -0.2875, 1.00),
                                                 (0.0195, -0.2840, 0.92))):
                raiz = Vector((signo * dx, dy, z_h))
                dvec = Vector((signo * 0.94, -0.26 + j * 0.14, dz_dir))
                agregar_bigote(raiz, dvec, largo_base * k_len, caida, 0.00038, signo, True)

        # 4 vibrisas superciliares sobre el arco orbital
        for j in range(4):
            raiz = Vector((signo * (0.014 + j * 0.0032), -0.266 + j * 0.0015, 0.3175 - j * 0.0008))
            dvec = Vector((signo * (0.45 + j * 0.12), -0.58, 0.62 - j * 0.06))
            agregar_bigote(raiz, dvec, 0.032 + (j % 2) * 0.007, 0.005, 0.00032, signo, False)

        # 2 vibrisas genales en la mejilla
        for j in range(2):
            raiz = Vector((signo * 0.0385, -0.254 + j * 0.004, 0.287 - j * 0.003))
            dvec = Vector((signo * 0.88, 0.25, -0.18))
            agregar_bigote(raiz, dvec, 0.028, 0.006, 0.00030, signo, False)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    meta_idx = [(v.index, s, em, t) for v, s, em, t in meta_verts]

    mesh = bpy.data.meshes.new("Vibrisas_Hero")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(mat_vibrisa)
    obj = bpy.data.objects.new("Vibrisas_Hero", mesh)
    coleccion.objects.link(obj)
    return obj, meta_idx


def construir_media_cabeza_en_bmesh(bm: bmesh.types.BMesh) -> tuple[list, dict]:
    """Inserta la media cabeza (+X) con el anillo de cuello abierto para coserla al tronco en Fase 4."""
    anillos, idx = _construir_base_craneo(bm, cerrar_cuello=False)
    meta_parpados = _esculpir_orbita_y_parpados(bm, anillos, idx)
    _esculpir_anatomia_facial(bm)
    return anillos[0], meta_parpados


def construir_accesorios_cabeza(coleccion: bpy.types.Collection, encia: dict, materiales: dict) -> dict:
    """Construye orejas aisladas, ojos, nictitantes, 30 dientes, lengua y vibrisas para cabeza o cuerpo."""
    oreja_l, meta_oreja_l = _construir_oreja_hero(coleccion,  1, ".L", materiales["cabeza"])
    oreja_r, meta_oreja_r = _construir_oreja_hero(coleccion, -1, ".R", materiales["cabeza"])
    ojos = _crear_ojos_y_nictitantes(coleccion, materiales["ojo"], materiales["nictitante"])
    boca = _crear_boca_interna(coleccion, encia, materiales["diente"], materiales["lengua"])
    vibrisas, meta_vibrisas = _crear_vibrisas(coleccion, materiales["vibrisa"])
    return {
        "oreja_l":       oreja_l,
        "oreja_r":       oreja_r,
        "meta_oreja_l":  meta_oreja_l,
        "meta_oreja_r":  meta_oreja_r,
        "ojo_l":         ojos["ojo.L"],
        "ojo_r":         ojos["ojo.R"],
        "nict_l":        ojos["nict.L"],
        "nict_r":        ojos["nict.R"],
        "lengua":        boca["lengua"],
        "dientes_sup":   boca["dientes_sup"],
        "dientes_inf":   boca["dientes_inf"],
        "vibrisas":      vibrisas,
        "meta_vibrisas": meta_vibrisas,
    }


# ================================================================================================
# ENSAMBLAJE MAESTRO DEL MÓDULO CEFÁLICO (CAPA 4A)
# ================================================================================================
def construir_cabeza(coleccion: bpy.types.Collection, materiales: dict) -> dict:
    """Construye la cabeza felina de alta precisión y todos sus componentes en `coleccion`.

    `materiales` requiere las claves:
      - `cabeza`: lista de 7 materiales [0=Piel, 1=Trufa, 2=OrejaIn, 3=Extra, 4=Boca, 5=Delineado, 6=Narina_Int]
      - `ojo`: material del iris/córnea con pupila fotoreactiva
      - `nictitante`: material rosado translúcido del tercer párpado
      - `diente`: esmalte dental
      - `lengua`: mucosa lingual rosada
      - `vibrisa`: filamento claro translúcido
    """
    bm = bmesh.new()
    anillos, idx = _construir_base_craneo(bm)
    meta_parpados = _esculpir_orbita_y_parpados(bm, anillos, idx)
    _esculpir_anatomia_facial(bm)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Cabeza_Piel")
    bm.to_mesh(mesh)
    bm.free()
    for m in materiales["cabeza"]:
        mesh.materials.append(m)

    cabeza = bpy.data.objects.new("Cabeza_Piel", mesh)
    coleccion.objects.link(cabeza)

    bpy.context.view_layer.objects.active = cabeza
    cabeza.select_set(True)

    # 1. Mirror exacto en X
    mir = cabeza.modifiers.new("Mirror", "MIRROR")
    mir.use_axis = (True, False, False)
    mir.use_mirror_merge = True
    mir.merge_threshold = 0.0004
    mir.use_clip = True
    bpy.ops.object.modifier_apply(modifier=mir.name)

    # 2. Relajación sutil de volumen + Subdivisión Nivel 1 horneada (~5 500 quads limpios!)
    rel = cabeza.modifiers.new("Relajar", "CORRECTIVE_SMOOTH")
    rel.factor = 0.22
    rel.iterations = 2
    rel.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=rel.name)

    subd_base = cabeza.modifiers.new("Subd_Base", "SUBSURF")
    subd_base.levels = 1
    subd_base.render_levels = 1
    subd_base.boundary_smooth = "PRESERVE_CORNERS"
    bpy.ops.object.modifier_apply(modifier=subd_base.name)

    # 3. Narinas 3D huecas + boca anatómica cosida + UV_Cara y materiales finos
    _esculpir_narinas_3d(cabeza)
    encia = _abrir_boca_anatomica(cabeza)
    _asignar_materiales_cabeza(cabeza)

    for p in cabeza.data.polygons:
        p.use_smooth = True

    # Subdivisión viva nivel 1 para close-ups impecables
    subd_viva = cabeza.modifiers.new("Subdivision", "SUBSURF")
    subd_viva.levels = 1
    subd_viva.render_levels = 1
    subd_viva.boundary_smooth = "PRESERVE_CORNERS"

    # 4. Orejas 100 % aisladas del cráneo (hélix, concha, trago, Bolsa de Henry)
    oreja_l, meta_oreja_l = _construir_oreja_hero(coleccion,  1, ".L", materiales["cabeza"])
    oreja_r, meta_oreja_r = _construir_oreja_hero(coleccion, -1, ".R", materiales["cabeza"])

    # 5. Ojos + tercer párpado + dientes + lengua + vibrisas
    ojos = _crear_ojos_y_nictitantes(coleccion, materiales["ojo"], materiales["nictitante"])
    boca = _crear_boca_interna(coleccion, encia, materiales["diente"], materiales["lengua"])
    vibrisas, meta_vibrisas = _crear_vibrisas(coleccion, materiales["vibrisa"])

    return {
        "cabeza":        cabeza,
        "oreja_l":       oreja_l,
        "oreja_r":       oreja_r,
        "meta_oreja_l":  meta_oreja_l,
        "meta_oreja_r":  meta_oreja_r,
        "ojo_l":         ojos["ojo.L"],
        "ojo_r":         ojos["ojo.R"],
        "nict_l":        ojos["nict.L"],
        "nict_r":        ojos["nict.R"],
        "lengua":        boca["lengua"],
        "dientes_sup":   boca["dientes_sup"],
        "dientes_inf":   boca["dientes_inf"],
        "vibrisas":      vibrisas,
        "meta_vibrisas": meta_vibrisas,
        "meta_parpados": meta_parpados,
    }
