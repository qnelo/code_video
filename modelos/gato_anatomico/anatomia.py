"""Especificación biométrica completa de gato doméstico adulto (Felis catus, ~4,5 kg).

Escala real 1:1 en metros:
- Frente:    -Y (hocico hacia -Y, cola hacia +Y)
- Arriba:    +Z (suelo / almohadillas apoyadas en Z = 0.0)
- Izquierda: +X (sufijo `.L`), Derecha: -X (sufijo `.R`), simetría exacta en X = 0.

Fuentes anatómicas y biomecánicas:
- Macpherson & Ye (1998): postura neutra de columna vertebral felina, escápula y cuello.
- Prilutsky / Mutlu (2025), Poradowski (2024): longitudes óseas y proporciones de extremidades.
- Jaeger et al. (2007), Lascelles et al. (2012): goniometría articular y rangos ROM felinos.
- Caeiro, Burrows & Waller (2017): CatFACS (unidades de acción facial y 7 EADs auriculares).
- Nickel, Schummer & Seiferle / Hudson & Hamilton: osteología y miología veterinaria felina.

Este módulo es la fuente única de verdad para todas las capas:
- Capa 1 (esqueleto.py): posiciona cada hueso rígido directamente sobre estos hitos.
- Capa 2 (rig_esqueleto.py): deriva los pivotes, ejes y límites ROM desde estas constantes.
- Capa 3 (musculos.py): ancla origen e inserción muscular usando los puntos de los huesos.
- Capas 4-6: validan contacto al piso, proporciones y rangos contra `validar_anatomia()`.
"""
from __future__ import annotations

import math
from mathutils import Vector

# ================================================================================================
# 1. PROPORCIONES GLOBALES DE REFERENCIA (metros)
# ================================================================================================
MASA_REF_KG = 4.5
ALTURA_CRUZ_OBJ = (0.245, 0.270)          # borde dorsal de la escápula / cruz
LARGO_NARIZ_COLA_OBJ = (0.440, 0.485)     # trufa -> base de la cola (Cd1)
DIST_HOMBRO_CADERA_OBJ = (0.275, 0.315)   # articulación glenohumeral -> acetábulo
LARGO_CABEZA_OBJ = (0.086, 0.100)         # occipucio -> trufa
RATIO_HOCICO_CABEZA_OBJ = (0.26, 0.34)    # ojo -> trufa / largo total de cabeza

# ================================================================================================
# 2. COLUMNA VERTEBRAL REAL (C7 / T13 / L7 / S3 / Cd18) EN PLANO SAGITAL X = 0
# ================================================================================================
# Puntos clave de control (en metros) para muestrear cada vértebra con curvatura anatómica real:
# - Cervicales (C1..C7): C7 a la altura de la articulación del hombro (~20,5 cm); sube en "S" suave
#   a ~60° hasta el cóndilo occipital (atlas C1).
# - Torácicas (T1..T13): suben hacia la cruz (T3-T5) y siguen suavemente hacia T13.
# - Lumbares (L1..L7): región larga y muy flexible con leve cifosis natural.
# - Sacro (S1..S3): unido a la pelvis, inclinado suavemente hacia caudal-ventral.

COLUMNA_HITOS = {
    "occiput":       Vector((0.0, -0.205, 0.286)),  # articulación atlanto-occipital (C1)
    "c4_mid":        Vector((0.0, -0.184, 0.244)),  # mitad cervical
    "c7":            Vector((0.0, -0.156, 0.206)),  # base del cuello (C7, altura del hombro)
    "t3_withers":    Vector((0.0, -0.118, 0.232)),  # región de la cruz (espinosas altas hasta ~0.254)
    "t8_mid":        Vector((0.0, -0.056, 0.241)),  # mitad torácica
    "t13":           Vector((0.0,  0.006, 0.245)),  # última vértebra torácica (transición lumbar)
    "l4_mid":        Vector((0.0,  0.072, 0.251)),  # cúspide suave lumbar
    "l7":            Vector((0.0,  0.132, 0.245)),  # unión lumbosacra
    "sacrum_mid":    Vector((0.0,  0.150, 0.242)),  # cuerpo del sacro (unión iliosacra)
    "sacrum_end":    Vector((0.0,  0.168, 0.238)),  # fin del sacro / inicio de cola (Cd1)
}


def _catmull_rom(p0: Vector, p1: Vector, p2: Vector, p3: Vector, t: float) -> Vector:
    """Interpolación spline Catmull-Rom uniforme entre p1 y p2."""
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )


def _muestrear_tramo(pts: list[Vector], n: int) -> list[Vector]:
    """Muestrea `n` puntos uniformemente en parámetro a lo largo de una polilínea suave."""
    if n <= 1:
        return [pts[0].copy()]
    ext = [pts[0] + (pts[0] - pts[1])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    n_seg = len(pts) - 1
    out = []
    for i in range(n):
        u = (i / (n - 1)) * n_seg
        seg = min(int(u), n_seg - 1)
        t = u - seg
        out.append(_catmull_rom(ext[seg], ext[seg + 1], ext[seg + 2], ext[seg + 3], t))
    return out


# Centros vertebrales (en orden craneal -> caudal dentro de cada región)
VERTEBRAS_CERVICALES = _muestrear_tramo(
    [COLUMNA_HITOS["occiput"], COLUMNA_HITOS["c4_mid"], COLUMNA_HITOS["c7"]], 7
)  # C1 .. C7

VERTEBRAS_TORACICAS = _muestrear_tramo(
    [
        COLUMNA_HITOS["c7"].lerp(COLUMNA_HITOS["t3_withers"], 0.28),
        COLUMNA_HITOS["t3_withers"],
        COLUMNA_HITOS["t8_mid"],
        COLUMNA_HITOS["t13"],
    ],
    13,
)  # T1 .. T13

VERTEBRAS_LUMBARES = _muestrear_tramo(
    [
        COLUMNA_HITOS["t13"].lerp(COLUMNA_HITOS["l4_mid"], 0.22),
        COLUMNA_HITOS["l4_mid"],
        COLUMNA_HITOS["l7"],
    ],
    7,
)  # L1 .. L7

VERTEBRAS_SACRAS = _muestrear_tramo(
    [
        COLUMNA_HITOS["l7"].lerp(COLUMNA_HITOS["sacrum_mid"], 0.45),
        COLUMNA_HITOS["sacrum_mid"],
        COLUMNA_HITOS["sacrum_end"],
    ],
    3,
)  # S1 .. S3


def _generar_cola_caudales() -> list[Vector]:
    """18 vértebras caudales (~0,30 m) en arco suave natural con leve gancho terminal."""
    largos = [
        0.018, 0.018, 0.018, 0.018, 0.018, 0.018,
        0.017, 0.017, 0.017, 0.016, 0.016, 0.016,
        0.015, 0.015, 0.014, 0.014, 0.013, 0.012,
    ]
    angulos_deg = [
        -10, -14, -19, -24, -28, -30,
        -31, -30, -27, -23, -18, -12,
        -6,   0,   5,   9,  12,  14,
    ]
    pts = [COLUMNA_HITOS["sacrum_end"].copy()]
    for largo, ang in zip(largos, angulos_deg):
        r = math.radians(ang)
        pts.append(pts[-1] + Vector((0.0, largo * math.cos(r), largo * math.sin(r))))
    return pts  # 19 puntos -> 18 vértebras Cd1..Cd18


VERTEBRAS_CAUDALES = _generar_cola_caudales()

# ================================================================================================
# 3. CAJA TORÁCICA (13 PARES DE COSTILLAS + ESTERNÓN) Y ELIPSOIDE GUÍA ESCAPULAR
# ================================================================================================
ESTERNON = {
    "manubrium":  Vector((0.0, -0.172, 0.174)),  # punta craneal del pecho (manubrio)
    "mid":        Vector((0.0, -0.100, 0.148)),  # cuerpo esternal (a la altura de los codos)
    "xiphoid":    Vector((0.0, -0.022, 0.142)),  # proceso xifoides caudal
}

# Ancho medio (semieje X en metros) y caída ventral (Z del borde inferior) por par de costillas (1..13)
# El tórax del gato es casi cilíndrico / levemente ovalado lateralmente (más angosto que un perro de
# pecho de barril, pero redondeado, alto/ancho ~ 1.05-1.15).
COSTILLAS_PERFIL = [
    # (par, semieje_x, z_ventral, es_esternal, avance_caudal_ventral)
    (1,  0.024, 0.174, True,  -0.018),
    (2,  0.030, 0.166, True,  -0.010),
    (3,  0.035, 0.158, True,  -0.002),
    (4,  0.039, 0.152, True,   0.005),
    (5,  0.042, 0.148, True,   0.011),
    (6,  0.044, 0.145, True,   0.016),
    (7,  0.046, 0.144, True,   0.020),
    (8,  0.046, 0.144, True,   0.024),
    (9,  0.045, 0.146, True,   0.027),
    (10, 0.044, 0.152, False,  0.030),  # arco costal (asternales)
    (11, 0.041, 0.161, False,  0.032),
    (12, 0.037, 0.173, False,  0.032),
    (13, 0.032, 0.188, False,  0.028),  # costilla flotante
]

# Elipsoide torácico guía sobre el que desliza la escápula flotante (espacio del tórax)
TORAX_ELIPSOIDE = {
    "centro": Vector((0.0, -0.088, 0.194)),
    "radios": Vector((0.046, 0.086, 0.052)),  # (rx, ry, rz) envolvente de costillas craneales
}

# ================================================================================================
# 4. PELVIS ANATÓMICA (LADO IZQUIERDO +X; DERECHO ES ESPEJO -X)
# ================================================================================================
PELVIS_L = {
    "iliac_crest":    Vector((0.021,  0.112, 0.260)),  # cresta ilíaca (ala del ilion, palpable en grupa)
    "sacroiliac":     Vector((0.014,  0.140, 0.247)),  # articulación sacroilíaca
    "acetabulum":     Vector((0.028,  0.142, 0.238)),  # cavidad acetabular (pivote real de la cadera)
    "ischial_tub":    Vector((0.019,  0.184, 0.222)),  # tuberosidad isquiática (apoyo al sentarse)
    "pubic_symph":    Vector((0.000,  0.156, 0.212)),  # sínfisis púbica (en plano medio X = 0)
    "obturator_mid":  Vector((0.016,  0.164, 0.220)),  # centro del agujero obturador
}

# ================================================================================================
# 5. CRÁNEO, MANDÍBULA, OJO Y OREJA (LADO IZQUIERDO +X)
# ================================================================================================
CRANEO = {
    "occiput":          COLUMNA_HITOS["occiput"].copy(),     # (0, -0.205, 0.286)
    "inion":            Vector((0.0, -0.195, 0.308)),        # protuberancia occipital externa
    "crown":            Vector((0.0, -0.226, 0.326)),        # bóveda parietal superior
    "forehead":         Vector((0.0, -0.251, 0.319)),        # hueso frontal entre órbitas
    "nasal_bridge":     Vector((0.0, -0.274, 0.302)),        # stop / puente nasal
    "rhinarium_tip":    Vector((0.0, -0.293, 0.290)),        # punta de la trufa / abertura piriforme
    "premaxilla":       Vector((0.0, -0.289, 0.277)),        # borde alveolar incisivo superior
    "palate_back":      Vector((0.0, -0.236, 0.279)),        # borde posterior del paladar duro
    "skull_width_max":  0.036,                               # semiancho cigomático (ancho total ~72 mm)
    "braincase_rx":     0.027,                               # semiancho del neurocráneo
    "braincase_rz":     0.024,                               # semialtura del neurocráneo
}

# Arco cigomático y órbita ósea izquierda (+X)
CRANEO_L = {
    "zygomatic_post":   Vector((0.034, -0.222, 0.289)),      # raíz posterior del arco cigomático
    "zygomatic_mid":    Vector((0.036, -0.244, 0.292)),      # máxima prominencia malar/cigomática
    "zygomatic_ant":    Vector((0.025, -0.264, 0.294)),      # borde infraorbitario
    "postorbital_sup":  Vector((0.024, -0.248, 0.315)),      # proceso postorbitario del frontal
    "auditory_bulla":   Vector((0.020, -0.214, 0.276)),      # bulla timpánica (conducto auditivo)
    "ear_canal":        Vector((0.025, -0.218, 0.284)),      # meato acústico externo
}

# Mandíbula inferior (articulación temporomandibular real)
MANDIBULA = {
    "tmj_pivot":        Vector((0.0,   -0.222, 0.278)),      # eje medio de giro mandibular (TMJ)
    "condyle_L":        Vector((0.025, -0.222, 0.278)),      # cóndilo mandibular izquierdo
    "coronoid_L":       Vector((0.023, -0.228, 0.298)),      # apófisis coronoides (inserción temporal)
    "angular_L":        Vector((0.023, -0.222, 0.268)),      # proceso angular (inserción masetero)
    "body_mid_L":       Vector((0.017, -0.256, 0.268)),      # cuerpo mandibular (bajo carnicera)
    "chin_symphysis":   Vector((0.0,   -0.282, 0.265)),      # sínfisis del mentón
    "tongue_root":      Vector((0.0,   -0.244, 0.274)),
    "tongue_mid":       Vector((0.0,   -0.262, 0.272)),
    "tongue_tip":       Vector((0.0,   -0.278, 0.270)),
}

# Globo ocular izquierdo (+X) — grande, frontalizado (visión binocular felina ~200°)
OJO_L = {
    "center":           Vector((0.0185, -0.266, 0.304)),
    "radius":           0.0108,                              # diámetro ~21,6 mm (real en gato: 20-22 mm)
    "yaw_out_deg":      9.5,                                 # divergencia lateral suave
    "pitch_deg":       -2.0,
}

# Oreja izquierda (+X): ancla escutiforme flotante + concha + bolsa de Henry
OREJA_L = {
    "scutiform":        Vector((0.027, -0.222, 0.317)),      # cartílago escutiforme (pivote aislado)
    "base":             Vector((0.030, -0.224, 0.324)),      # entrada de la concha auricular
    "mid":              Vector((0.041, -0.226, 0.348)),      # mitad de la pinna
    "tip":              Vector((0.050, -0.228, 0.371)),      # punta redondeada (~27° de la vertical)
    "henrys_pocket":    Vector((0.044, -0.214, 0.332)),      # bolsa marginal cutánea posterior
    "base_rx":          0.0165,                              # semiancho lateral de la base
    "base_ry":          0.0145,                              # semiprofundidad anteroposterior
}

# Fórmula dental felina real (30 dientes permanentes): I 3/3, C 1/1, P 3/2, M 1/1
FORMULA_DENTAL = {
    "superior_por_lado": {"I": 3, "C": 1, "P": 3, "M": 1},   # 8 por lado = 16
    "inferior_por_lado": {"I": 3, "C": 1, "P": 2, "M": 1},   # 7 por lado = 14
    "total": 30,
    "canino_sup_corona_m": 0.0075,
    "canino_inf_corona_m": 0.0062,
}

# ================================================================================================
# 6. EXTREMIDAD DELANTERA IZQUIERDA (+X) — DIGITÍGRADA CON ESCÁPULA FLOTANTE Y 4 DEDOS + PULGAR
# ================================================================================================
# Longitudes objetivo (Prilutsky, Mutlu 2025):
# - Escápula:   ~75-80 mm a ~25-28° de la vertical
# - Húmero:     ~98-105 mm (codo pegado al tórax a ~13 cm del piso)
# - Radio/Ulna: ~92-98 mm (antebrazo casi vertical, levemente inclinado atrás->adelante)
# - Metacarpo:  ~30-35 mm
PATA_DEL_L = {
    "scapula_dorsal":   Vector((0.022, -0.118, 0.256)),      # borde dorsal (cruz, pegado a caja torácica)
    "scapula_spine":    Vector((0.033, -0.134, 0.225)),      # espina escapular media
    "acromion":         Vector((0.037, -0.151, 0.194)),      # acromion (saliente lateral del hombro)
    "shoulder":         Vector((0.033, -0.156, 0.190)),      # cavidad glenoidea / cabeza humeral
    "clavicle_med":     Vector((0.012, -0.171, 0.186)),      # clavícula vestigial medial
    "clavicle_lat":     Vector((0.028, -0.165, 0.190)),      # clavícula vestigial lateral
    "elbow":            Vector((0.031, -0.077, 0.130)),      # articulación humerorradial (codo)
    "olecranon":        Vector((0.031, -0.064, 0.137)),      # punta del olécranon (inserción tríceps)
    "carpus":           Vector((0.027, -0.101, 0.040)),      # muñeca (carpo)
    "carpus_accessory": Vector((0.027, -0.089, 0.042)),      # hueso accesorio + almohadilla carpiana
    "paw_ball":         Vector((0.026, -0.114, 0.011)),      # nudillos metacarpofalángicos / almohadilla central
    "toe_tip":          Vector((0.026, -0.136, 0.006)),      # punta media de dedos (II-V)
    "pole_elbow":       Vector((0.031,  0.045, 0.130)),      # pole target posterior del codo
}

# 4 dedos de apoyo (II medial -> V lateral) + dedo I (dewclaw) en pata delantera izquierda
# Offsets relativos desde `paw_ball` (dx lateral, dy hacia adelante -, dz) y largo falángico
DEDOS_DEL_L = [
    # (nombre, dx_base, dy_base, largo_metacarpo_dx, largo_dedo, es_apoyo)
    ("D1_dewclaw", -0.0115,  0.010, -0.009, 0.011, False),   # pulgar medial elevado (no toca suelo)
    ("D2_medial",  -0.0088, -0.001, -0.007, 0.020, True),
    ("D3_centro_m",-0.0029, -0.004, -0.002, 0.023, True),
    ("D4_centro_l", 0.0029, -0.004,  0.002, 0.023, True),
    ("D5_lateral",  0.0088, -0.001,  0.007, 0.020, True),
]

# ================================================================================================
# 7. EXTREMIDAD TRASERA IZQUIERDA (+X) — DIGITÍGRADA CON CALCÁNEO Y 4 DEDOS
# ================================================================================================
# Longitudes objetivo:
# - Fémur:            ~100-108 mm
# - Tibia/Fíbula:     ~108-116 mm
# - Tarso+Metatarso:  ~68-76 mm (calcáneo saliente atrás)
PATA_TRAS_L = {
    "hip":              PELVIS_L["acetabulum"].copy(),       # (0.028, 0.142, 0.238)
    "trochanter":       Vector((0.037,  0.146, 0.241)),      # trocánter mayor del fémur (glúteos)
    "knee":             Vector((0.037,  0.092, 0.146)),      # rodilla (stifle)
    "patella":          Vector((0.037,  0.081, 0.150)),      # rótula anterior
    "hock":             Vector((0.030,  0.175, 0.077)),      # corvejón (articulación tarsocrural)
    "calcaneus":        Vector((0.030,  0.193, 0.089)),      # tuberosidad del calcáneo (tendón Aquiles)
    "paw_ball":         Vector((0.029,  0.155, 0.011)),      # nudillos metatarsofalángicos
    "toe_tip":          Vector((0.029,  0.130, 0.006)),      # punta media de dedos (II-V)
    "pole_knee":        Vector((0.042, -0.075, 0.150)),      # pole target anterior de la rodilla
}

DEDOS_TRAS_L = [
    ("D2_medial",  -0.0084, -0.001, -0.007, 0.022, True),
    ("D3_centro_m",-0.0028, -0.004, -0.002, 0.025, True),
    ("D4_centro_l", 0.0028, -0.004,  0.002, 0.025, True),
    ("D5_lateral",  0.0084, -0.001,  0.007, 0.022, True),
]

# ================================================================================================
# 8. RANGOS DE MOVIMIENTO ARTICULAR (ROM EN GRADOS — GONIOMETRÍA FELINA REAL)
# ================================================================================================
# Fuente: Jaeger et al. (2007) Am J Vet Res; Lascelles et al. (2012); Macpherson & Ye (1998)
ROM_ARTICULAR_DEG = {
    "hombro_flex_ext":      (32.0, 163.0),   # ángulo interno escápula-húmero
    "codo_flex_ext":        (22.0, 163.0),   # bisagra húmero-radio
    "carpo_flex_ext":       (22.0, 198.0),   # flexión palmar extrema (esfinge) a hiperextensión en apoyo
    "cadera_flex_ext":      (33.0, 164.0),   # pelvis-fémur
    "rodilla_flex_ext":     (24.0, 164.0),   # fémur-tibia
    "corvejon_flex_ext":    (21.0, 167.0),   # tibia-metatarso (muy agudo al sentarse, abierto al saltar)
    "mandibula_apertura":   (0.0,   65.0),   # 0° cerrada -> ~30° maullido -> ~55-65° bostezo/bufido
    "oreja_yaw_radar":      (-25.0, 155.0),  # rotación independiente ~180° totales (EAD101..106)
    "oreja_pitch_flatten":  (-15.0,  75.0),  # aplanamiento defensivo (EAD103 airplane ears)
    "columna_flex_lat_max": 5.5,             # grados máx. de flexión lateral por vértebra lumbar/torácica
}

# ================================================================================================
# 9. CATÁLOGO DE 24 GRUPOS MUSCULARES PRIMARIOS (FASE 2 — CONTRATO DE ORIGEN -> INSERCIÓN)
# ================================================================================================
GRUPOS_MUSCULARES = [
    # Cabeza y cuello (3 bilaterales)
    ("temporalis",       "craneo_fosa_temporal",   "mandibula_coronoides"),
    ("masseter",         "craneo_cigomatico",      "mandibula_angular"),
    ("brachiocephalicus","craneo_occiput_nuca",    "humero_cresta_distal"),
    # Cintura escapular y torso anterior (6 bilaterales)
    ("trapezius_cerv",   "cuello_lig_nucal",       "escapula_espina_sup"),
    ("trapezius_thor",   "torax_espinosas_t3_t9",  "escapula_espina_mid"),
    ("supraspinatus",    "escapula_fosa_supra",    "humero_tuberculo_mayor"),
    ("infraspinatus",    "escapula_fosa_infra",    "humero_tuberculo_lat"),
    ("deltoideus",       "escapula_acromion",      "humero_tuberosidad_delt"),
    ("latissimus_dorsi", "torax_lumbar_fascia",    "humero_medial_prox"),
    ("pectoralis",       "esternon_manubrio_mid",  "humero_cresta_anterior"),
    # Miembro anterior (3 bilaterales)
    ("triceps_long",     "escapula_borde_caudal",  "ulna_olecranon"),
    ("triceps_lat",      "humero_proximal_lat",    "ulna_olecranon"),
    ("biceps_brachii",   "escapula_supraglenoid",  "radio_proximal"),
    ("antebrazo_flex_ext","humero_epicondilos",    "carpo_metacarpo"),
    # Tronco y abdomen (3 bilaterales)
    ("erector_spinae",   "pelvis_ilion_sacro",     "torax_costillas_dorsal"),
    ("obliquus_externus","costillas_5_13",         "pelvis_pubis_linea_alba"),
    ("rectus_abdominis", "esternon_xifoides",      "pelvis_pubis"),
    # Cadera y miembro posterior (7 bilaterales)
    ("gluteus_medius",   "pelvis_cresta_iliaca",   "femur_trocanter_mayor"),
    ("gluteus_superf",   "sacro_ilion_caudal",     "femur_tercer_trocanter"),
    ("tensor_fascia",    "pelvis_ilion_ventral",   "rodilla_fascia_lata"),
    ("quadriceps",       "pelvis_femur_proximal",  "rodilla_rotula"),
    ("biceps_femoris",   "pelvis_isquion",         "tibia_calcaneo_lateral"),
    ("semitendinosus",   "pelvis_isquion_ventral", "tibia_medial_calcaneo"),
    ("gastrocnemius",    "femur_condilos_post",    "tarso_calcaneo_aquiles"),
]

# ================================================================================================
# 10. UTILIDADES DE SIMETRÍA Y VALIDACIÓN AUTOMÁTICA (GATE 0)
# ================================================================================================
def espejo_x(v: Vector) -> Vector:
    """Refleja un punto respecto al plano sagital X = 0."""
    return Vector((-v.x, v.y, v.z))


def lado(d: dict, signo: int) -> dict:
    """Devuelve copia del diccionario de puntos para `.L` (signo=+1) o `.R` (signo=-1)."""
    if signo >= 0:
        return {k: (v.copy() if isinstance(v, Vector) else v) for k, v in d.items()}
    return {k: (espejo_x(v) if isinstance(v, Vector) else v) for k, v in d.items()}


def angulo_interno_deg(a: Vector, vertice: Vector, b: Vector) -> float:
    """Ángulo interno en grados entre los segmentos vertice->a y vertice->b."""
    u = (a - vertice).normalized()
    v = (b - vertice).normalized()
    return math.degrees(u.angle(v))


def resumen_metrico() -> dict[str, tuple[float, tuple[float, float]]]:
    """Calcula todas las medidas anatómicas clave y sus rangos veterinarios válidos."""
    P, H = PATA_DEL_L, PATA_TRAS_L

    escapula_len = (P["shoulder"] - P["scapula_dorsal"]).length
    humero_len = (P["elbow"] - P["shoulder"]).length
    radio_len = (P["carpus"] - P["elbow"]).length
    metacarpo_len = (P["paw_ball"] - P["carpus"]).length

    femur_len = (H["knee"] - H["hip"]).length
    tibia_len = (H["hock"] - H["knee"]).length
    metatarso_len = (H["paw_ball"] - H["hock"]).length

    cruz_z = P["scapula_dorsal"].z
    largo_cuerpo = (COLUMNA_HITOS["sacrum_end"].y - CRANEO["rhinarium_tip"].y)
    hombro_cadera = (H["hip"].y - P["shoulder"].y)
    largo_cabeza = (CRANEO["occiput"].y - CRANEO["rhinarium_tip"].y)
    ojo_trufa = (OJO_L["center"].y - CRANEO["rhinarium_tip"].y)
    ratio_hocico = ojo_trufa / largo_cabeza
    largo_cola = sum((b - a).length for a, b in zip(VERTEBRAS_CAUDALES, VERTEBRAS_CAUDALES[1:]))

    ang_codo = angulo_interno_deg(P["shoulder"], P["elbow"], P["carpus"])
    ang_rodilla = angulo_interno_deg(H["hip"], H["knee"], H["hock"])
    ang_corvejon = angulo_interno_deg(H["knee"], H["hock"], H["paw_ball"])
    eje_escap = (P["shoulder"] - P["scapula_dorsal"]).normalized()
    incl_escap = math.degrees(math.acos(max(-1.0, min(1.0, -eje_escap.z))))
    eje_oreja = (OREJA_L["tip"] - OREJA_L["base"]).normalized()
    incl_oreja = math.degrees(math.acos(max(-1.0, min(1.0, eje_oreja.z))))

    return {
        "cruz_m":                 (cruz_z,        ALTURA_CRUZ_OBJ),
        "nariz_a_base_cola_m":    (largo_cuerpo,  LARGO_NARIZ_COLA_OBJ),
        "hombro_a_cadera_m":      (hombro_cadera, DIST_HOMBRO_CADERA_OBJ),
        "largo_cabeza_m":         (largo_cabeza,  LARGO_CABEZA_OBJ),
        "ratio_ojo_trufa":        (ratio_hocico,  RATIO_HOCICO_CABEZA_OBJ),
        "escapula_m":             (escapula_len,  (0.070, 0.084)),
        "inclinacion_escap_deg":  (incl_escap,    (18.0,  34.0)),
        "humero_m":               (humero_len,    (0.094, 0.108)),
        "radio_m":                (radio_len,     (0.088, 0.100)),
        "metacarpo_m":            (metacarpo_len, (0.028, 0.038)),
        "femur_m":                (femur_len,     (0.098, 0.112)),
        "tibia_m":                (tibia_len,     (0.104, 0.120)),
        "metatarso_m":            (metatarso_len, (0.062, 0.078)),
        "largo_cola_m":           (largo_cola,    (0.270, 0.325)),
        "angulo_codo_deg":        (ang_codo,      (110.0, 145.0)),
        "angulo_rodilla_deg":     (ang_rodilla,   (95.0,  125.0)),
        "angulo_corvejon_deg":    (ang_corvejon,  (105.0, 138.0)),
        "inclinacion_oreja_deg":  (incl_oreja,    (18.0,  34.0)),
    }


def validar_anatomia(verbose: bool = True) -> dict[str, tuple[float, tuple[float, float]]]:
    """Verifica todas las medidas, conteos vertebrales, fórmula dental y soporte en Z >= 0."""
    assert len(VERTEBRAS_CERVICALES) == 7, "Deben ser 7 vértebras cervicales"
    assert len(VERTEBRAS_TORACICAS) == 13, "Deben ser 13 vértebras torácicas"
    assert len(VERTEBRAS_LUMBARES) == 7, "Deben ser 7 vértebras lumbares"
    assert len(VERTEBRAS_SACRAS) == 3, "Deben ser 3 vértebras sacras"
    assert len(VERTEBRAS_CAUDALES) == 19, "Deben ser 18 segmentos caudales (19 puntos)"
    assert len(COSTILLAS_PERFIL) == 13, "Deben ser 13 pares de costillas"
    assert FORMULA_DENTAL["total"] == 30, "Fórmula dental felina = 30 piezas"
    assert len(GRUPOS_MUSCULARES) == 24, "Deben definirse los 24 grupos musculares primarios"

    # Ningún hito óseo bajo el piso Z = 0
    for nombre, d in (("PATA_DEL_L", PATA_DEL_L), ("PATA_TRAS_L", PATA_TRAS_L), ("PELVIS_L", PELVIS_L)):
        for k, v in d.items():
            if isinstance(v, Vector):
                assert v.z >= 0.0, f"{nombre}.{k} está bajo el piso (z={v.z:.4f})"

    metricas = resumen_metrico()
    fallos = []
    for k, (val, (lo, hi)) in metricas.items():
        ok = lo <= val <= hi
        if verbose:
            estado = "OK" if ok else "FUERA"
            print(f"  [{estado:5s}] {k:24s} = {val:8.4f}  (rango [{lo:.4f}, {hi:.4f}])")
        if not ok:
            fallos.append(f"{k}={val:.4f} fuera de [{lo:.4f}, {hi:.4f}]")

    if fallos:
        raise AssertionError("Validación biométrica fallida:\n  - " + "\n  - ".join(fallos))
    return metricas
