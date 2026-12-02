"""Anatomía métrica y esquelética de un Dragón Chino clásico realista (Lóng / 龍) - Iteración 2.

Calibrado contra referencias reales de esculturas imperiales chinas (`referencias/`):
- Cabeza con stop pronunciado, arcos superciliares agresivos, cuencas oculares abiertas y grandes,
  bulbo nasal bilobulado con narinas prominentes, mandíbula poderosa y cuernos de ciervo robustos.
- Cuello serpentino erguido en S (como `ref_02_estatua_dragon_chino.jpg`).
- Manitos chiquititas imperiales de 5 dedos prensiles en abanico radial con pulgar oponible y
  garras curvas tipo águila (como `ref_04_cixi_dragon.jpg`).

Convenciones de espacio (escala 1:1 en metros, igual que `modelos/gato`):
- Frente: -Y (hocico hacia -Y, cola hacia +Y)
- Arriba: +Z (suelo / plantas de las 4 manitos en Z = 0.0)
- Lados:  +X izquierda (.L), -X derecha (.R), simetría exacta en X = 0.0
"""
import math
from mathutils import Vector

# ================================================================================================
# 1. COLUMNA SERPENTINA (pelvis -> base del cuello C7, 8 segmentos, ~2,15 m)
# ================================================================================================
COLUMNA_PUNTOS = [
    Vector((0.0,  1.36, 0.60)),   # 0: pelvis / sacro (base de la cola)
    Vector((0.0,  1.10, 0.62)),   # 1: lumbar_1 (arqueo firme sobre la cadera)
    Vector((0.0,  0.82, 0.56)),   # 2: lumbar_2
    Vector((0.0,  0.52, 0.51)),   # 3: lumbar_3 (valle serpentino de la cintura)
    Vector((0.0,  0.22, 0.52)),   # 4: thoracic_1
    Vector((0.0, -0.08, 0.57)),   # 5: thoracic_2
    Vector((0.0, -0.38, 0.64)),   # 6: thoracic_3 (pecho sube hacia los hombros)
    Vector((0.0, -0.66, 0.72)),   # 7: chest (hombros potentes)
    Vector((0.0, -0.88, 0.80)),   # 8: neck_base (C7)
]

# ================================================================================================
# 2. CUELLO SERPENTINO ERGUIDO EN S (7 vértebras cervicales, ~1,45 m)
# ================================================================================================
CUELLO_PUNTOS = [
    Vector((0.0, -0.88, 0.80)),   # neck_01 (C7)
    Vector((0.0, -1.04, 0.92)),   # neck_02: sube con fuerza desde el pecho
    Vector((0.0, -1.16, 1.09)),   # neck_03
    Vector((0.0, -1.28, 1.28)),   # neck_04: punto de inflexión en S
    Vector((0.0, -1.44, 1.45)),   # neck_05
    Vector((0.0, -1.64, 1.56)),   # neck_06: arco superior orgulloso
    Vector((0.0, -1.84, 1.61)),   # neck_07
    Vector((0.0, -2.02, 1.62)),   # occiput (pivote de la cabeza)
]

# ================================================================================================
# 3. CABEZA, HOCICO, MANDÍBULA, OJOS, CUERNOS, OREJAS Y BIGOTES
# ================================================================================================
# Cabeza de ~0,75 m de largo (occipucio Y=-2.02 -> punta hocico Y=-2.77) a altura Z≈1.62
CABEZA = {
    "occiput":          Vector((0.0, -2.02, 1.620)),  # articulación atlas-occipital
    "skull_center":     Vector((0.0, -2.18, 1.640)),  # centro del cráneo
    "brow_mid":         Vector((0.0, -2.29, 1.755)),  # entrecejo / arcos superciliares
    "snout_bridge":     Vector((0.0, -2.49, 1.610)),  # puente del hocico (stop marcado!)
    "snout_tip":        Vector((0.0, -2.77, 1.545)),  # punta del hocico (bulbo nasal)
    "jaw_pivot":        Vector((0.0, -2.14, 1.495)),  # cóndilo mandibular (bisagra +X abre)
    "jaw_mid":          Vector((0.0, -2.44, 1.445)),  # cuerpo mandibular
    "jaw_tip":          Vector((0.0, -2.72, 1.435)),  # mentón poderoso
    "mouth_corner_y":   -2.195,                       # comisura labial profunda (como ref_04/ref_05)
    "mouth_fire_orig":  Vector((0.0, -2.36, 1.470)),  # centro exacto de la boca abierta al escupir fuego
    "throat_glow_pos":  Vector((0.0, -2.14, 1.510)),  # luz interna de garganta
    # Lengua larga articulada (4 segmentos)
    "tongue_01":        Vector((0.0, -2.20, 1.475)),
    "tongue_02":        Vector((0.0, -2.34, 1.473)),
    "tongue_03":        Vector((0.0, -2.48, 1.474)),
    "tongue_04":        Vector((0.0, -2.60, 1.476)),
    "tongue_tip":       Vector((0.0, -2.69, 1.480)),
}

# Fosa nasal izquierda (+X): grande, abultada y abierta en el bulbo nasal (como ref_01/ref_02/ref_05)
NARINA_L = {
    "center":           Vector((0.072, -2.695, 1.605)),
    "dir":              Vector((0.35, -0.84, 0.42)).normalized(),
    "radius":           0.032,
}

# Ojo izquierdo (+X): grande, expresivo y saliente sobre la superficie del cráneo (sin hundirse!)
OJO_L = {
    "center":           Vector((0.168, -2.295, 1.662)),
    "radius":           0.056,
    "yaw_out_deg":      42.0,
    "pitch_deg":        -2.0,
}

# Oreja / aleta auricular izquierda (+X): más ancha y curvada como ref_02/ref_04
OREJA_L = {
    "base":             Vector((0.155, -2.10, 1.665)),
    "mid":              Vector((0.255, -1.97, 1.730)),
    "tip":              Vector((0.340, -1.80, 1.795)),
}

# Cuerno de ciervo (lùjiǎo) izquierdo (+X): base robusta con anillos y curvatura noble en S
CUERNO_L = {
    "tronco": [
        (Vector((0.092, -2.11, 1.740)), 0.048),
        (Vector((0.132, -2.01, 1.855)), 0.040),
        (Vector((0.185, -1.87, 1.975)), 0.033),
        (Vector((0.228, -1.70, 2.060)), 0.027),
        (Vector((0.245, -1.52, 2.115)), 0.021),
        (Vector((0.232, -1.36, 2.180)), 0.013),
        (Vector((0.212, -1.25, 2.255)), 0.004),
    ],
    "ramas": [
        # Rama 1 (frontal-alta, típica del ciervo imperial)
        [
            (Vector((0.145, -1.97, 1.890)), 0.026),
            (Vector((0.168, -2.05, 2.010)), 0.017),
            (Vector((0.172, -2.10, 2.115)), 0.005),
        ],
        # Rama 2 (media lateral-superior)
        [
            (Vector((0.205, -1.79, 2.015)), 0.023),
            (Vector((0.285, -1.71, 2.125)), 0.015),
            (Vector((0.335, -1.65, 2.225)), 0.005),
        ],
        # Rama 3 (superior trasera)
        [
            (Vector((0.238, -1.58, 2.095)), 0.018),
            (Vector((0.290, -1.46, 2.195)), 0.011),
            (Vector((0.312, -1.36, 2.280)), 0.004),
        ],
    ],
}

# Bigotes largos de dragón chino (lóngxū) lado izquierdo (+X): 5 segmentos articulables
BIGOTE_L_PUNTOS = [
    Vector((0.112, -2.635, 1.545)),   # raíz bajo el bulbo nasal
    Vector((0.275, -2.710, 1.520)),   # sale orgulloso adelante-afuera
    Vector((0.460, -2.600, 1.465)),   # curva sinuosa hacia atrás
    Vector((0.600, -2.400, 1.430)),
    Vector((0.685, -2.180, 1.470)),   # levanta en espiral elegante en la punta
    Vector((0.735, -2.000, 1.540)),
]
BIGOTE_L_RADIOS = [0.0165, 0.0130, 0.0098, 0.0070, 0.0045, 0.0016]

# Bigote secundario más corto debajo del principal
BIGOTE_SEC_L_PUNTOS = [
    Vector((0.118, -2.565, 1.515)),
    Vector((0.235, -2.575, 1.475)),
    Vector((0.365, -2.470, 1.425)),
    Vector((0.455, -2.330, 1.420)),
    Vector((0.515, -2.200, 1.455)),
]
BIGOTE_SEC_L_RADIOS = [0.0105, 0.0080, 0.0056, 0.0036, 0.0012]

# ================================================================================================
# 4. COLA SERPENTINA (15 segmentos, ~3,10 m con onda dramática)
# ================================================================================================
def _construir_cola():
    largos = [
        0.24, 0.23, 0.23, 0.22, 0.22,
        0.21, 0.21, 0.20, 0.20, 0.19,
        0.19, 0.18, 0.18, 0.17, 0.17,
    ]
    ang_z = [-12, -20, -22, -16, -6, 4, 10, 10, 4, -4, -6, 2, 14, 24, 20]
    pts = [COLUMNA_PUNTOS[0].copy()]
    for l, az in zip(largos, ang_z):
        r = math.radians(az)
        pts.append(pts[-1] + Vector((0.0, l * math.cos(r), l * math.sin(r))))
    radios = [
        0.190, 0.175, 0.160, 0.145, 0.132,
        0.118, 0.106, 0.094, 0.083, 0.072,
        0.062, 0.053, 0.044, 0.035, 0.027, 0.020,
    ]
    return pts, radios


COLA_PUNTOS, COLA_RADIOS = _construir_cola()

# ================================================================================================
# 5. MANITOS CHIQUITITAS IMPERIALES (5 DEDOS PRENSILES EN ABANICO RADIAL COMO ref_04)
# ================================================================================================
BRAZO_L = {
    "clavicle":     Vector((0.125, -0.68, 0.70)),
    "shoulder":     Vector((0.250, -0.70, 0.58)),
    "elbow":        Vector((0.315, -0.50, 0.37)),
    "wrist":        Vector((0.270, -0.65, 0.15)),
    "palm":         Vector((0.265, -0.74, 0.065)),
    "pole_elbow":   Vector((0.520, -0.15, 0.38)),
}

PIERNA_L = {
    "hip":          Vector((0.225,  1.24, 0.58)),
    "knee":         Vector((0.305,  1.04, 0.37)),
    "ankle":        Vector((0.265,  1.24, 0.15)),
    "foot":         Vector((0.260,  1.15, 0.065)),
    "pole_knee":    Vector((0.520,  0.65, 0.38)),
}


def _especificacion_dedos(palm_center: Vector, es_delantero: bool = True) -> list[dict]:
    """5 dedos imperiales robustos en abanico radial con curvatura prensil tipo águila (ref_04).

    - `thumb`: pulgar oponible bien separado hacia adentro y atrás (-95°), como espolón prensil.
    - `index`, `middle`, `ring`, `pinky`: abanico amplio (-34° a +56°) con arco de nudillos.
    """
    escala = 1.0 if es_delantero else 0.96
    specs = [
        # (nombre, offset_base, yaw_deg respecto a -Y (+X afuera), largos 3 falanges, radio base)
        ("thumb",  Vector((-0.044,  0.030, -0.008)), -96.0, (0.048, 0.038, 0.028), 0.0225),
        ("index",  Vector((-0.040, -0.038, -0.010)), -34.0, (0.056, 0.044, 0.032), 0.0210),
        ("middle", Vector((-0.006, -0.056, -0.010)),  -2.0, (0.064, 0.048, 0.034), 0.0225),
        ("ring",   Vector(( 0.030, -0.046, -0.010)),  28.0, (0.056, 0.043, 0.031), 0.0205),
        ("pinky",  Vector(( 0.052, -0.020, -0.010)),  58.0, (0.046, 0.036, 0.027), 0.0185),
    ]
    # Curvatura prensil: 1a falange ligeramente elevada, 2a arquea, 3a baja hacia el suelo
    pitches = (4.0, -22.0, -34.0)
    dedos = []
    for nombre, off, yaw_deg, largos, rad_base in specs:
        yaw = math.radians(yaw_deg)
        base = palm_center + off * escala
        pts = [base]
        rads = [rad_base * escala]
        for k, (l_seg, p_deg) in enumerate(zip(largos, pitches)):
            l_s = l_seg * escala
            pr = math.radians(p_deg)
            dx = math.sin(yaw) * math.cos(pr)
            dy = -math.cos(yaw) * math.cos(pr)
            dz = math.sin(pr)
            nxt = pts[-1] + Vector((dx, dy, dz)) * l_s
            nxt.z = max(0.018, nxt.z)
            pts.append(nxt)
            rads.append(rad_base * escala * (0.82, 0.66, 0.52)[k])
        dedos.append({
            "nombre": nombre,
            "puntos": pts,
            "radios": rads,
            "yaw_deg": yaw_deg,
        })
    return dedos


DEDOS_BRAZO_L = _especificacion_dedos(BRAZO_L["palm"], es_delantero=True)
DEDOS_PIERNA_L = _especificacion_dedos(PIERNA_L["foot"], es_delantero=False)


# ================================================================================================
# 6. UTILIDADES DE SIMETRÍA Y EJE LONGITUDINAL
# ================================================================================================
def espejo_x(v: Vector) -> Vector:
    return Vector((-v.x, v.y, v.z))


def lado(d: dict, signo: int) -> dict:
    if signo >= 0:
        return {k: (v.copy() if isinstance(v, Vector) else v) for k, v in d.items()}
    return {k: (espejo_x(v) if isinstance(v, Vector) else v) for k, v in d.items()}


def dedos_lado(dedos_l: list[dict], signo: int) -> list[dict]:
    if signo >= 0:
        return [
            {
                "nombre": d["nombre"],
                "puntos": [p.copy() for p in d["puntos"]],
                "radios": list(d["radios"]),
                "yaw_deg": d["yaw_deg"],
            }
            for d in dedos_l
        ]
    return [
        {
            "nombre": d["nombre"],
            "puntos": [espejo_x(p) for p in d["puntos"]],
            "radios": list(d["radios"]),
            "yaw_deg": -d["yaw_deg"],
        }
        for d in dedos_l
    ]


def linea_central_completa() -> list[Vector]:
    pts = [
        CABEZA["snout_tip"],
        CABEZA["snout_bridge"],
        CABEZA["skull_center"],
        CABEZA["occiput"],
    ]
    pts.extend(reversed(CUELLO_PUNTOS[:-1]))
    pts.extend(reversed(COLUMNA_PUNTOS[:-1]))
    pts.extend(COLA_PUNTOS[1:])
    return pts


def labio_z(p: Vector) -> float:
    """Altura Z de la ranura bucal entre labio superior e inferior en reposo.

    Línea ondulada característica del dragón chino: sube suavemente sobre los colmillos frontales
    y desciende hacia la comisura bajo el ojo.
    """
    y0 = CABEZA["mouth_corner_y"]   # -2.195
    y1 = CABEZA["snout_tip"].y      # -2.770
    t = max(0.0, min(1.0, (p.y - y0) / (y1 - y0)))
    onda = -0.015 * math.sin(math.pi * t) + 0.010 * math.sin(2.0 * math.pi * t)
    return 1.512 + (1.490 - 1.512) * t + onda


def resumen_metricas() -> dict:
    largo_cabeza = (CABEZA["snout_tip"] - CABEZA["occiput"]).length
    largo_cuello = sum((b - a).length for a, b in zip(CUELLO_PUNTOS, CUELLO_PUNTOS[1:]))
    largo_tronco = sum((b - a).length for a, b in zip(COLUMNA_PUNTOS, COLUMNA_PUNTOS[1:]))
    largo_cola = sum((b - a).length for a, b in zip(COLA_PUNTOS, COLA_PUNTOS[1:]))
    largo_brazo = (
        (BRAZO_L["elbow"] - BRAZO_L["shoulder"]).length
        + (BRAZO_L["wrist"] - BRAZO_L["elbow"]).length
        + (BRAZO_L["palm"] - BRAZO_L["wrist"]).length
        + sum((b - a).length for a, b in zip(DEDOS_BRAZO_L[2]["puntos"], DEDOS_BRAZO_L[2]["puntos"][1:]))
    )
    largo_total = largo_cabeza + largo_cuello + largo_tronco + largo_cola
    return {
        "largo_cabeza_m": largo_cabeza,
        "largo_cuello_m": largo_cuello,
        "largo_tronco_m": largo_tronco,
        "largo_cola_m": largo_cola,
        "largo_brazo_m": largo_brazo,
        "largo_total_m": largo_total,
        "ratio_brazo_cuerpo": largo_brazo / largo_total,
        "ratio_cabeza_cuerpo": largo_cabeza / largo_total,
    }
