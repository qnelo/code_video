"""Capa 3 — Sistema Muscular Anatómico Vivo (Écorché v2 — Calibrado por Morfometría Felina).

Calibrado contra literatura científica de miología y biomecánica de *Felis catus* (~4,5 kg):
- Sacks & Roy (1982), *J. Morphol.*: arquitectura, PCSA y longitudes de fibra de 24 músculos
  del miembro posterior (extensores de tobillo ~6× PCSA de flexores; isquiotibiales largos para
  velocidad; cuádriceps compacto de fuerza).
- Burkholder & Nichols (2004), *J. Morphol.*: líneas de acción 3D del miembro posterior felino.
- Cuff et al. (2016), *J. Anat.*: escalado de músculos anteriores, cervicales y torácicos en Felidae
  (miembro anterior más ligero y estilizado que el tren trasero; *triceps* y *supraspinatus* como
  soporte antigravitatorio; *latissimus dorsi* en lámina triangular delgada).
- Grand (1977) / Hudson & Hamilton: masa muscular esquelética total ~40–45 % del peso corporal
  (~1 800–1 950 g en un gato de 4,5 kg; extensores axiales ~8 % del peso corporal).

Morfologías diferenciadas implementadas:
1. `lamina` / `abanico`: músculos planos y delgados (3–8 mm de espesor) que nacen anchos y convergen
   hacia un tendón estrecho, ceñidos al esqueleto (*latissimus dorsi*, 3 bandas del *trapezius*:
   *clavotrapezius*, *acromiotrapezius*, *spinotrapezius*, *pectoralis*, *biceps femoris*, *gluteus*,
   *tensor fasciae latae*, *temporalis*, *masseter*, *supraspinatus*, *infraspinatus*).
2. `fusiforme`: músculos alargados y esbeltos con tendones distales finos (*triceps*, *biceps brachii*,
   *extensores/flexores del antebrazo*, *quadriceps*, *semitendinosus*, *gastrocnemius* + tendón de
   Aquiles largo, *tibialis cranialis*, *sternocephalicus*).
3. `banda_tronco`: láminas continuas multi-segmento siguiendo cada vértebra y costilla (*erector
   spinae*, *obliquus externus* de 4–5 mm de espesor, *rectus abdominis* de 4–5 mm de espesor).

Todos los músculos origen->inserción operan con huesos `m_*` (`STRETCH_TO`, `VOLUME_XZX`, `SWING_Y`)
en colección `Muscles` de `Rig_Gato_Anatomico` con **0 ciclos de dependencia**.
"""
from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Vector

from . import anatomia as A
from . import esqueleto as E


# ================================================================================================
# ESPECIFICACIONES ANATÓMICAS CALIBRADAS (LADO IZQUIERDO .L, +X, EN METROS)
# ================================================================================================
def definiciones_musculos_L() -> list[dict]:
    """26 pares musculares origen->inserción con formas (`fusiforme` / `abanico`) y espesores reales.

    Campos:
      - forma: `"fusiforme"` | `"abanico"`
      - rx: semiespesor (profundidad perpendicular a la superficie ósea; delgado en láminas!)
      - rz0, rz_mid, rz1: semiancho en origen, vientre e inserción (en `abanico`, ancho en origen -> estrecho en tendón)
      - pico_t: fracción [0..1] donde el vientre es más lleno
      - tend_0, tend_1: fracción de aponeurosis/tendón nacarado en origen e inserción
      - curva: desplazamiento suave del arco para abrazar el hueso sin penetrar ni despegarse
      - bulge: factor de preservación de volumen en `STRETCH_TO` (1.0–1.18)
    """
    CL = A.CRANEO_L
    M = A.MANDIBULA
    P = A.PATA_DEL_L
    H = A.PATA_TRAS_L
    PL = A.PELVIS_L
    VT = A.VERTEBRAS_TORACICAS
    VC = A.VERTEBRAS_CERVICALES
    EST = A.ESTERNON

    return [
        # --- 1. CABEZA Y CUELLO (ceñidos a la fosa temporal, arco cigomático y curva cervical) ---
        {
            "nombre": "temporalis", "forma": "abanico",
            "h_orig": "head", "p_orig": Vector((0.011, -0.218, 0.316)),
            "h_ins":  "jaw",  "p_ins":  M["coronoid_L"] + Vector((0.000, -0.002, -0.004)),
            "rx": 0.0052, "rz0": 0.0145, "rz_mid": 0.0115, "rz1": 0.0042,
            "pico_t": 0.35, "tend_0": 0.14, "tend_1": 0.24,
            "curva": Vector((0.0055, -0.002, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.06,
        },
        {
            "nombre": "masseter", "forma": "abanico",
            "h_orig": "head", "p_orig": CL["zygomatic_mid"] + Vector((-0.002, -0.003, -0.002)),
            "h_ins":  "jaw",  "p_ins":  M["angular_L"] + Vector((0.001, -0.009, 0.001)),
            "rx": 0.0050, "rz0": 0.0105, "rz_mid": 0.0095, "rz1": 0.0068,
            "pico_t": 0.50, "tend_0": 0.16, "tend_1": 0.16,
            "curva": Vector((0.0025, -0.001, -0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.10,
        },
        {
            # Complejo cefalobraquial (clavotrapezius + clavobrachialis): cinta plana muy delgada y ceñida
            "nombre": "brachiocephalicus", "forma": "abanico",
            "h_orig": "head",    "p_orig": Vector((0.010, -0.203, 0.296)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"].lerp(P["elbow"], 0.44) + Vector((0.001, -0.004, 0.0)),
            "rx": 0.0032, "rz0": 0.0092, "rz_mid": 0.0102, "rz1": 0.0052,
            "pico_t": 0.45, "tend_0": 0.10, "tend_1": 0.16,
            "curva": Vector((0.0038, -0.0025, 0.000)), "up_hint": Vector((0, 0, 1)), "bulge": 1.05,
        },
        {
            # Sternomastoideus (sternocephalicus): cinta plana y fina en V desde manubrio a mastoides/bulla
            "nombre": "sternocephalicus", "forma": "abanico",
            "h_orig": "spine_thoracic_5", "p_orig": EST["manubrium"] + Vector((0.004, 0.002, 0.003)),
            "h_ins":  "head",             "p_ins":  CL["auditory_bulla"] + Vector((0.001, 0.002, -0.001)),
            "rx": 0.0028, "rz0": 0.0052, "rz_mid": 0.0062, "rz1": 0.0038,
            "pico_t": 0.48, "tend_0": 0.12, "tend_1": 0.18,
            "curva": Vector((0.0028, -0.0020, 0.000)), "up_hint": Vector((1, 0, 0)), "bulge": 1.04,
        },
        {
            # Splenius: lámina cervical dorsal ceñida a las vértebras C1-C7 (Richmond & Abrahams 1975)
            "nombre": "splenius", "forma": "abanico",
            "h_orig": "spine_thoracic_5", "p_orig": VT[0] + Vector((0.005, 0.002, 0.008)),
            "h_ins":  "head",             "p_ins":  Vector((0.010, -0.200, 0.304)),
            "rx": 0.0032, "rz0": 0.0085, "rz_mid": 0.0080, "rz1": 0.0068,
            "pico_t": 0.50, "tend_0": 0.14, "tend_1": 0.14,
            "curva": Vector((0.0030, 0.0015, 0.002)), "up_hint": Vector((0, -1, 0)), "bulge": 1.04,
        },

        # --- 2. CINTURA ESCAPULAR Y TÓRAX CRANEAL (bandas finas del trapecio + láminas escapulares) ---
        {
            # Acromiotrapezius: lámina muy fina (4 mm) desde C4-T1 a la espina escapular
            "nombre": "trapezius_cerv", "forma": "abanico",
            "h_orig": "neck_2",  "p_orig": VC[4] + Vector((0.002, 0.002, 0.010)),
            "h_ins":  "scapula", "p_ins":  P["scapula_dorsal"].lerp(P["scapula_spine"], 0.48) + Vector((0.002, -0.002, 0.001)),
            "rx": 0.0022, "rz0": 0.0160, "rz_mid": 0.0135, "rz1": 0.0085,
            "pico_t": 0.45, "tend_0": 0.16, "tend_1": 0.16,
            "curva": Vector((0.0040, -0.001, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.04,
        },
        {
            # Spinotrapezius: lámina triangular muy fina desde T4-T9 hasta la espina escapular
            "nombre": "trapezius_thor", "forma": "abanico",
            "h_orig": "spine_thoracic_3", "p_orig": VT[7] + Vector((0.003, 0.0, 0.011)),
            "h_ins":  "scapula",          "p_ins":  P["scapula_dorsal"].lerp(P["scapula_spine"], 0.52) + Vector((0.003, 0.004, 0.001)),
            "rx": 0.0030, "rz0": 0.0240, "rz_mid": 0.0165, "rz1": 0.0085,
            "pico_t": 0.42, "tend_0": 0.24, "tend_1": 0.16,
            "curva": Vector((0.0105, 0.002, 0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.04,
        },
        {
            # Supraspinatus: al ras de la fosa supraespinosa (estabilizador clave en felinos)
            "nombre": "supraspinatus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_dorsal"] + Vector((0.002, -0.009, -0.006)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"] + Vector((0.003, -0.006, 0.003)),
            "rx": 0.0056, "rz0": 0.0115, "rz_mid": 0.0110, "rz1": 0.0052,
            "pico_t": 0.40, "tend_0": 0.10, "tend_1": 0.18,
            "curva": Vector((0.0038, -0.004, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.08,
        },
        {
            # Infraspinatus: al ras de la fosa infraespinosa, dejando visible la espina escapular
            "nombre": "infraspinatus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_dorsal"] + Vector((0.002, 0.008, -0.007)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"] + Vector((0.005, 0.004, -0.002)),
            "rx": 0.0054, "rz0": 0.0115, "rz_mid": 0.0110, "rz1": 0.0050,
            "pico_t": 0.40, "tend_0": 0.10, "tend_1": 0.20,
            "curva": Vector((0.0042, 0.004, 0.000)), "up_hint": Vector((0, 1, 0)), "bulge": 1.08,
        },
        {
            # Deltoideus (acromial + espinoso): compacto y delgado sobre el hombro
            "nombre": "deltoideus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_spine"].lerp(P["acromion"], 0.62) + Vector((0.002, 0.001, 0.002)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"].lerp(P["elbow"], 0.42) + Vector((0.004, -0.002, 0.0)),
            "rx": 0.0048, "rz0": 0.0115, "rz_mid": 0.0095, "rz1": 0.0045,
            "pico_t": 0.40, "tend_0": 0.12, "tend_1": 0.22,
            "curva": Vector((0.0045, -0.001, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.10,
        },
        {
            # Latissimus dorsi: LÁMINA TRIANGULAR DELGADA (5 mm) ceñida a las costillas sin despegarse
            "nombre": "latissimus_dorsi", "forma": "abanico",
            "h_orig": "spine_thoracic_1", "p_orig": VT[11] + Vector((0.011, 0.006, 0.002)),
            "h_ins":  "humerus",          "p_ins":  P["shoulder"].lerp(P["elbow"], 0.28) + Vector((0.001, 0.006, 0.001)),
            "rx": 0.0034, "rz0": 0.0270, "rz_mid": 0.0225, "rz1": 0.0075,
            "pico_t": 0.40, "tend_0": 0.30, "tend_1": 0.16,
            "curva": Vector((0.0205, 0.001, -0.008)), "up_hint": Vector((0, 0, 1)), "bulge": 1.04,
        },
        {
            # Pectoralis (superficial + profundo): lámina plana ceñida al esternón (sin bolitas colgando)
            "nombre": "pectoralis", "forma": "abanico",
            "h_orig": "spine_thoracic_4", "p_orig": EST["manubrium"].lerp(EST["mid"], 0.34) + Vector((0.004, 0.0, 0.005)),
            "h_ins":  "humerus",          "p_ins":  P["shoulder"].lerp(P["elbow"], 0.36) + Vector((-0.001, -0.004, 0.000)),
            "rx": 0.0048, "rz0": 0.0185, "rz_mid": 0.0145, "rz1": 0.0070,
            "pico_t": 0.45, "tend_0": 0.10, "tend_1": 0.16,
            "curva": Vector((0.0045, -0.005, -0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.06,
        },

        # --- 3. MIEMBRO ANTERIOR (esbelto, aplanado lateralmente, Cuff et al. 2016) --------------
        {
            # Triceps cabeza larga: potente pero aplanado lateralmente detrás del húmero
            "nombre": "triceps_long", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["shoulder"].lerp(P["scapula_dorsal"], 0.44) + Vector((0.002, 0.010, -0.002)),
            "h_ins":  "forearm", "p_ins":  P["olecranon"] + Vector((0.000, 0.001, 0.001)),
            "rx": 0.0078, "rz0": 0.0140, "rz_mid": 0.0155, "rz1": 0.0062,
            "pico_t": 0.42, "tend_0": 0.12, "tend_1": 0.22,
            "curva": Vector((0.0050, 0.006, 0.002)), "up_hint": Vector((0, 1, 0)), "bulge": 1.16,
        },
        {
            "nombre": "triceps_lat", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["shoulder"].lerp(P["elbow"], 0.18) + Vector((0.004, 0.002, 0.000)),
            "h_ins":  "forearm", "p_ins":  P["olecranon"] + Vector((0.003, 0.000, -0.001)),
            "rx": 0.0062, "rz0": 0.0075, "rz_mid": 0.0092, "rz1": 0.0050,
            "pico_t": 0.42, "tend_0": 0.10, "tend_1": 0.24,
            "curva": Vector((0.0048, 0.002, 0.0)), "up_hint": Vector((0, 1, 0)), "bulge": 1.14,
        },
        {
            "nombre": "biceps_brachii", "forma": "fusiforme",
            "h_orig": "scapula", "p_orig": P["shoulder"] + Vector((-0.001, -0.005, 0.002)),
            "h_ins":  "forearm", "p_ins":  P["elbow"].lerp(P["carpus"], 0.16) + Vector((-0.002, -0.004, 0.0)),
            "rx": 0.0055, "rz0": 0.0055, "rz_mid": 0.0070, "rz1": 0.0040,
            "pico_t": 0.50, "tend_0": 0.16, "tend_1": 0.22,
            "curva": Vector((-0.001, -0.005, -0.001)), "up_hint": Vector((1, 0, 0)), "bulge": 1.14,
        },
        {
            # Antebrazo extensores (craneo-lateral): fino, vientre alto, tendón largo hacia el carpo
            "nombre": "antebrazo_ext", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["elbow"] + Vector((0.004, -0.002, 0.003)),
            "h_ins":  "carpus",  "p_ins":  P["carpus"] + Vector((0.002, -0.003, -0.001)),
            "rx": 0.0052, "rz0": 0.0065, "rz_mid": 0.0076, "rz1": 0.0030,
            "pico_t": 0.26, "tend_0": 0.08, "tend_1": 0.44,
            "curva": Vector((0.0028, -0.003, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.08,
        },
        {
            # Antebrazo flexores (caudo-medial): fino, pegado a ulna/radio hacia hueso accesorio
            "nombre": "antebrazo_flex", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["elbow"] + Vector((-0.001, 0.004, 0.002)),
            "h_ins":  "carpus",  "p_ins":  P["carpus_accessory"] + Vector((0.000, 0.000, 0.000)),
            "rx": 0.0054, "rz0": 0.0065, "rz_mid": 0.0080, "rz1": 0.0032,
            "pico_t": 0.28, "tend_0": 0.08, "tend_1": 0.42,
            "curva": Vector((0.0010, 0.004, 0.0)), "up_hint": Vector((0, 1, 0)), "bulge": 1.08,
        },

        # --- 4. CADERA Y MIEMBRO POSTERIOR (Sacks & Roy 1982 / Burkholder & Nichols 2004) -------
        {
            # Gluteus medius: lámina compacta sobre el ala del ilion hacia el trocánter mayor
            "nombre": "gluteus_medius", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["iliac_crest"] + Vector((0.002, 0.004, -0.001)),
            "h_ins":  "thigh",  "p_ins":  H["trochanter"] + Vector((0.002, 0.0, 0.000)),
            "rx": 0.0068, "rz0": 0.0155, "rz_mid": 0.0145, "rz1": 0.0068,
            "pico_t": 0.42, "tend_0": 0.14, "tend_1": 0.18,
            "curva": Vector((0.0055, 0.001, 0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.10,
        },
        {
            # Gluteus superficialis: lámina delgada sobre el sacro/cadera
            "nombre": "gluteus_superf", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["sacroiliac"].lerp(PL["ischial_tub"], 0.46) + Vector((0.004, 0.002, 0.005)),
            "h_ins":  "thigh",  "p_ins":  H["hip"].lerp(H["knee"], 0.30) + Vector((0.005, 0.005, 0.0)),
            "rx": 0.0058, "rz0": 0.0145, "rz_mid": 0.0130, "rz1": 0.0060,
            "pico_t": 0.42, "tend_0": 0.22, "tend_1": 0.18,
            "curva": Vector((0.0060, 0.004, 0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.08,
        },
        {
            # Tensor fasciae latae: vientre corto triangular + amplia fascia lata nacarada hacia la rodilla
            "nombre": "tensor_fascia", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["iliac_crest"] + Vector((0.003, -0.002, -0.005)),
            "h_ins":  "shin",   "p_ins":  H["knee"] + Vector((0.004, -0.004, -0.002)),
            "rx": 0.0042, "rz0": 0.0145, "rz_mid": 0.0135, "rz1": 0.0072,
            "pico_t": 0.30, "tend_0": 0.10, "tend_1": 0.54,  # mitad inferior = fascia lata nacarada!
            "curva": Vector((0.0062, -0.006, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.06,
        },
        {
            # Quadriceps (rectus femoris + vastus lateralis): fuerza de salto, ceñido al fémur anterior
            "nombre": "quadriceps", "forma": "fusiforme",
            "h_orig": "pelvis", "p_orig": PL["iliac_crest"].lerp(PL["acetabulum"], 0.62) + Vector((0.003, -0.005, -0.003)),
            "h_ins":  "shin",   "p_ins":  H["patella"] + Vector((0.0, -0.001, -0.003)),
            "rx": 0.0108, "rz0": 0.0105, "rz_mid": 0.0132, "rz1": 0.0065,
            "pico_t": 0.46, "tend_0": 0.12, "tend_1": 0.20,
            "curva": Vector((0.0038, -0.0075, 0.0)), "up_hint": Vector((1, 0, 0)), "bulge": 1.18,
        },
        {
            # Biceps femoris: LÁMINA ANCHA Y APLANADA (no balón!) cubriendo el lateral del muslo
            "nombre": "biceps_femoris", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["ischial_tub"] + Vector((0.004, 0.000, 0.001)),
            "h_ins":  "shin",   "p_ins":  H["knee"].lerp(H["hock"], 0.40) + Vector((0.005, 0.003, 0.0)),
            "rx": 0.0072, "rz0": 0.0155, "rz_mid": 0.0235, "rz1": 0.0125,
            "pico_t": 0.46, "tend_0": 0.14, "tend_1": 0.26,
            "curva": Vector((0.0078, 0.006, -0.002)), "up_hint": Vector((0, 1, 0)), "bulge": 1.16,
        },
        {
            # Semitendinosus + semimembranosus (borde caudal curvo esbelto del muslo)
            "nombre": "semitendinosus", "forma": "fusiforme",
            "h_orig": "pelvis", "p_orig": PL["ischial_tub"] + Vector((0.000, 0.003, -0.003)),
            "h_ins":  "shin",   "p_ins":  H["knee"].lerp(H["hock"], 0.48) + Vector((-0.003, 0.005, 0.0)),
            "rx": 0.0074, "rz0": 0.0095, "rz_mid": 0.0122, "rz1": 0.0052,
            "pico_t": 0.42, "tend_0": 0.12, "tend_1": 0.28,
            "curva": Vector((0.0015, 0.0085, -0.003)), "up_hint": Vector((0, 1, 0)), "bulge": 1.14,
        },
        {
            # Gastrocnemius + Soleus: vientre compacto alto + largo tendón de Aquiles al calcáneo!
            "nombre": "gastrocnemius", "forma": "fusiforme",
            "h_orig": "thigh", "p_orig": H["knee"] + Vector((0.000, 0.007, 0.004)),
            "h_ins":  "hock",  "p_ins":  H["calcaneus"] + Vector((0.0, 0.001, 0.001)),
            "rx": 0.0072, "rz0": 0.0080, "rz_mid": 0.0102, "rz1": 0.0032,
            "pico_t": 0.28, "tend_0": 0.08, "tend_1": 0.48,  # tendón de Aquiles largo y tenso
            "curva": Vector((0.0010, 0.0065, 0.003)), "up_hint": Vector((0, 1, 0)), "bulge": 1.18,
        },
        {
            # Tibialis cranialis: 6x menor PCSA que extensores (Sacks & Roy 1982) -> muy estilizado
            "nombre": "tibialis_cranialis", "forma": "fusiforme",
            "h_orig": "shin", "p_orig": H["knee"].lerp(H["hock"], 0.10) + Vector((0.002, -0.005, 0.0)),
            "h_ins":  "hock", "p_ins":  H["hock"].lerp(H["paw_ball"], 0.22) + Vector((-0.001, -0.003, 0.0)),
            "rx": 0.0042, "rz0": 0.0050, "rz_mid": 0.0058, "rz1": 0.0022,
            "pico_t": 0.28, "tend_0": 0.08, "tend_1": 0.48,
            "curva": Vector((0.0018, -0.004, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.08,
        },
    ]


# ================================================================================================
# PRIMITIVAS DE GEOMETRÍA MUSCULAR (FUSIFORME Y ABANICO/LÁMINA CON UV DE FIBRAS Y TENDONES)
# ================================================================================================
def _perfil_espesor(t: float, pico_t: float, tend_0: float, tend_1: float, es_abanico: bool) -> float:
    """Factor de espesor `rx` en [0..1]: plano y uniforme en láminas, abultado en fusiformes."""
    if t <= 0.0 or t >= 1.0:
        return 0.16
    if es_abanico:
        # Lámina muscular plana con bordes suaves (sin panza de balón!)
        base = math.sin(math.pi * t) ** 0.42
    else:
        if t < pico_t:
            u = t / max(pico_t, 1e-4)
            base = math.sin(u * math.pi * 0.5) ** 0.80
        else:
            u = (1.0 - t) / max(1.0 - pico_t, 1e-4)
            base = math.sin(u * math.pi * 0.5) ** 0.90
    if t < tend_0:
        base *= 0.45 + 0.55 * (t / max(tend_0, 1e-4))
    elif t > 1.0 - tend_1:
        base *= 0.34 + 0.66 * ((1.0 - t) / max(tend_1, 1e-4))
    return max(0.16, base)


def _perfil_ancho(t: float, rz0: float, rz_mid: float, rz1: float, pico_t: float,
                  tend_0: float, tend_1: float, es_abanico: bool) -> float:
    """Semiancho `rz(t)`: en `abanico` interpola suavemente de origen ancho a inserción estrecha."""
    if es_abanico:
        # Curva cuadrática suave pasando por rz0 (en t=0.08), rz_mid (en pico_t) y rz1 (en t=0.92)
        if t < pico_t:
            u = t / max(pico_t, 1e-4)
            u = u * u * (3.0 - 2.0 * u)
            w = rz0 + (rz_mid - rz0) * u
        else:
            u = (t - pico_t) / max(1.0 - pico_t, 1e-4)
            u = u * u * (3.0 - 2.0 * u)
            w = rz_mid + (rz1 - rz_mid) * u
        # Suavizar las puntas extremas (t=0 y t=1) para no quedar cuadrado
        borde = math.sin(math.pi * max(0.02, min(0.98, t))) ** 0.25
        return max(0.0018, w * borde)
    else:
        esc = _perfil_espesor(t, pico_t, tend_0, tend_1, es_abanico=False)
        if t > 1.0 - tend_1:
            u = (t - (1.0 - tend_1)) / max(tend_1, 1e-4)
            return max(0.0018, rz_mid * esc * (1.0 - u) + rz1 * u)
        return max(0.0018, rz_mid * esc)


def _agregar_musculo(bm: bmesh.types.BMesh, uv_layer, pesos_out: dict,
                     hueso_musculo: str, sp: dict, n_rings: int = 12, n_segs: int = 12):
    """Construye un músculo fusiforme o laminar/abanico con UVs de fibras y tendones nacarados."""
    p0, p1 = sp["p0"], sp["p1"]
    eje = p1 - p0
    if eje.length < 1e-5:
        return
    tang_base = eje.normalized()
    up_hint = sp["up_hint"]
    u_vec = tang_base.cross(up_hint)
    if u_vec.length < 1e-5:
        u_vec = tang_base.cross(Vector((0, 0, 1)))
    u_vec.normalize()

    es_abanico = (sp["forma"] == "abanico")
    ts = [i / (n_rings - 1) for i in range(n_rings)]
    centros = [p0.lerp(p1, t) + sp["curva"] * (math.sin(math.pi * t) ** 1.1) for t in ts]

    anillos = []
    for i, (t, c) in enumerate(zip(ts, centros)):
        tang = (centros[1] - centros[0]) if i == 0 else ((centros[-1] - centros[-2]) if i == n_rings - 1 else (centros[i + 1] - centros[i - 1]))
        tang = tang.normalized() if tang.length > 1e-6 else tang_base
        u = tang.cross(up_hint)
        u = u.normalized() if u.length > 1e-5 else u_vec
        v = tang.cross(u).normalized()

        esc_x = _perfil_espesor(t, sp["pico_t"], sp["tend_0"], sp["tend_1"], es_abanico)
        r1 = sp["rx"] * esc_x
        r2 = _perfil_ancho(t, sp["rz0"], sp["rz_mid"], sp["rz1"],
                           sp["pico_t"], sp["tend_0"], sp["tend_1"], es_abanico)

        ring = []
        for k in range(n_segs):
            a = 2.0 * math.pi * k / n_segs
            ca, sa = math.cos(a), math.sin(a)
            # En láminas, añadir una sutil concavidad interna para abrazar el hueso/costillas
            conc = -0.18 * r1 * (sa * sa) if es_abanico else 0.0
            pos = c + u * (r1 * ca + conc) + v * (r2 * sa)
            vert = bm.verts.new(pos)
            ring.append(vert)
            pesos_out[vert] = [(hueso_musculo, 1.0)]
        anillos.append((t, ring))

    for i in range(n_rings - 1):
        t0, r0 = anillos[i]
        t1, r1 = anillos[i + 1]
        tm = 0.5 * (t0 + t1)
        mat_i = 1 if (tm < sp["tend_0"] or tm > 1.0 - sp["tend_1"]) else 0
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = mat_i
            f.smooth = True
            u0, u1 = k / n_segs, (k + 1) / n_segs
            for loop, uv in zip(f.loops, ((u0, t0), (u1, t0), (u1, t1), (u0, t1))):
                loop[uv_layer].uv = uv

    for idx_ext, invertir in ((0, True), (-1, False)):
        t_e, ring = anillos[idx_ext]
        c_v = bm.verts.new(centros[idx_ext])
        pesos_out[c_v] = [(hueso_musculo, 1.0)]
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            vs = (ring[k2], ring[k], c_v) if invertir else (ring[k], ring[k2], c_v)
            f = bm.faces.new(vs)
            f.material_index = 1
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, t_e)


def _pesos_espina_para_punto(p: Vector, cadena: list[tuple[str, Vector, Vector]]) -> list[tuple[str, float]]:
    """Pesos suaves (2 huesos vecinos) a lo largo de la cadena `pelvis -> T1`."""
    centros_y = [0.5 * (a.y + b.y) for _, a, b in cadena]
    if p.y >= centros_y[0]:
        return [(cadena[0][0], 1.0)]
    if p.y <= centros_y[-1]:
        return [(cadena[-1][0], 1.0)]
    for i in range(len(cadena) - 1):
        y0, y1 = centros_y[i], centros_y[i + 1]
        if y0 >= p.y >= y1:
            t = (y0 - p.y) / max(y0 - y1, 1e-6)
            t = t * t * (3.0 - 2.0 * t)
            return [(cadena[i][0], 1.0 - t), (cadena[i + 1][0], t)]
    return [(cadena[-1][0], 1.0)]


def _agregar_banda_tronco(bm: bmesh.types.BMesh, uv_layer, pesos_out: dict,
                          cadena_espina: list[tuple[str, Vector, Vector]],
                          estaciones: list[tuple[Vector, float, float, int]],
                          up_hint: Vector, n_segs: int = 10, signo: int = 1, curvar_costado: bool = False):
    """Construye una lámina muscular multi-segmento del tronco ceñida a costillas y columna."""
    n = len(estaciones)
    pts = [e[0] for e in estaciones]
    anillos = []
    for i, (p, rx, rz, mat_i) in enumerate(estaciones):
        tang = (pts[1] - pts[0]) if i == 0 else ((pts[-1] - pts[-2]) if i == n - 1 else (pts[i + 1] - pts[i - 1]))
        tang = tang.normalized() if tang.length > 1e-6 else Vector((0, -1, 0))
        u = tang.cross(up_hint)
        if u.length < 1e-5:
            u = tang.cross(Vector((1, 0, 0)))
        u.normalize()
        v = tang.cross(u).normalized()

        ring = []
        w_ring = _pesos_espina_para_punto(p, cadena_espina)
        for k in range(n_segs):
            a = 2.0 * math.pi * k / n_segs
            ca, sa = math.cos(a), math.sin(a)
            pos = p + u * (rx * ca) + v * (rz * sa)
            if curvar_costado:
                # Abraza el contorno curvo de la pared abdominal hacia la línea media (X=0) arriba y abajo
                pos.x -= signo * (0.0085 * (sa * sa))
            vert = bm.verts.new(pos)
            ring.append(vert)
            pesos_out[vert] = w_ring
        anillos.append((i / max(n - 1, 1), mat_i, ring))

    for i in range(n - 1):
        t0, m0, r0 = anillos[i]
        t1, m1, r1 = anillos[i + 1]
        mat_f = 1 if (m0 == 1 and m1 == 1) else 0
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.material_index = mat_f
            f.smooth = True
            u0, u1 = k / n_segs, (k + 1) / n_segs
            for loop, uv in zip(f.loops, ((u0, t0), (u1, t0), (u1, t1), (u0, t1))):
                loop[uv_layer].uv = uv

    for idx_ext, invertir in ((0, True), (-1, False)):
        t_e, m_e, ring = anillos[idx_ext]
        c_v = bm.verts.new(pts[idx_ext])
        pesos_out[c_v] = _pesos_espina_para_punto(pts[idx_ext], cadena_espina)
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            vs = (ring[k2], ring[k], c_v) if invertir else (ring[k], ring[k2], c_v)
            f = bm.faces.new(vs)
            f.material_index = m_e
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, t_e)


# ================================================================================================
# ENSAMBLAJE DEL SISTEMA MUSCULAR COMPLETO + MÉTRICA DE VOLUMEN/MASA REAL
# ================================================================================================
def construir_musculos(coleccion: bpy.types.Collection,
                       arm_obj: bpy.types.Object,
                       materiales: list[bpy.types.Material]) -> dict:
    """Añade huesos musculares (`STRETCH_TO` + `VOLUME_XZX`) y construye `Musculos_Ecorche`."""
    defs_L = definiciones_musculos_L()

    arm_data = arm_obj.data
    bc_musc = arm_data.collections.get("Muscles") or arm_data.collections.new("Muscles")

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    specs_bilaterales = []
    for d in defs_L:
        for suf, signo in ((".L", 1), (".R", -1)):
            h_orig = f"{d['h_orig']}{suf}" if f"{d['h_orig']}{suf}" in eb else d["h_orig"]
            h_ins = f"{d['h_ins']}{suf}" if f"{d['h_ins']}{suf}" in eb else d["h_ins"]

            p0 = d["p_orig"].copy()
            p1 = d["p_ins"].copy()
            curva = d["curva"].copy()
            up_h = d["up_hint"].copy()
            if signo < 0:
                p0.x, p1.x, curva.x = -p0.x, -p1.x, -curva.x
                if abs(up_h.x) > 0.5:
                    up_h.x = -up_h.x

            nombre_m = f"m_{d['nombre']}{suf}"
            nombre_t = f"m_tgt_{d['nombre']}{suf}"

            bt = eb.new(nombre_t)
            bt.head = p1.copy()
            bt.tail = p1 + Vector((0.0, 0.0, 0.010))
            bt.parent = eb[h_ins]
            bt.use_connect = False
            bt.use_deform = False
            bc_musc.assign(bt)

            bm_h = eb.new(nombre_m)
            bm_h.head = p0.copy()
            bm_h.tail = p1.copy()
            bm_h.parent = eb[h_orig]
            bm_h.use_connect = False
            bm_h.use_deform = True
            bm_h.align_roll(up_h)
            bc_musc.assign(bm_h)

            specs_bilaterales.append({
                "nombre_m": nombre_m,
                "nombre_t": nombre_t,
                "forma": d["forma"],
                "p0": p0, "p1": p1,
                "rx": d["rx"],
                "rz0": d["rz0"], "rz_mid": d["rz_mid"], "rz1": d["rz1"],
                "pico_t": d["pico_t"],
                "tend_0": d["tend_0"], "tend_1": d["tend_1"],
                "curva": curva, "up_hint": up_h,
                "bulge": d["bulge"],
            })

    bpy.ops.object.mode_set(mode="OBJECT")

    pb = arm_obj.pose.bones
    for sp in specs_bilaterales:
        pbm = pb[sp["nombre_m"]]
        pbm.rotation_mode = "QUATERNION"
        c = pbm.constraints.new("STRETCH_TO")
        c.name = "Volumen_Muscular"
        c.target = arm_obj
        c.subtarget = sp["nombre_t"]
        c.rest_length = (sp["p1"] - sp["p0"]).length
        c.volume = "VOLUME_XZX"
        c.keep_axis = "SWING_Y"
        c.bulge = sp["bulge"]
        c.use_bulge_min = True
        c.bulge_min = 0.78
        c.use_bulge_max = True
        c.bulge_max = 1.32

    bpy.context.view_layer.update()

    # --- 2. Malla `Musculos_Ecorche` (48 músculos origen->inserción + 6 láminas de tronco) ---
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    pesos_por_bmvert: dict = {}

    for sp in specs_bilaterales:
        _agregar_musculo(bm, uv_layer, pesos_por_bmvert, sp["nombre_m"], sp, n_rings=12, n_segs=12)

    segs = E.puntos_columna_rig()
    orden_espina = (
        ["pelvis"]
        + [f"spine_lumbar_{i}" for i in range(1, 5)]
        + [f"spine_thoracic_{i}" for i in range(1, 6)]
    )
    cadena_espina = [(h, segs[h][0], segs[h][1]) for h in orden_espina]

    pts_lomo = A._muestrear_tramo(
        [
            A.COLUMNA_HITOS["sacrum_mid"],
            A.COLUMNA_HITOS["l7"],
            A.COLUMNA_HITOS["l4_mid"],
            A.COLUMNA_HITOS["t13"],
            A.COLUMNA_HITOS["t8_mid"],
            A.COLUMNA_HITOS["t3_withers"],
        ],
        14,
    )

    for signo in (1, -1):
        # 1) Erector spinae (~8 % masa corporal total -> compacto junto a las apófisis espinosas)
        est_erector = []
        for i, pt in enumerate(pts_lomo):
            t = i / (len(pts_lomo) - 1)
            f_vol = 0.62 + 0.38 * math.sin(math.pi * t)
            c = Vector((signo * (0.013 + 0.004 * math.sin(math.pi * t)), pt.y, pt.z + 0.001))
            mat_i = 1 if (i == 0 or i == len(pts_lomo) - 1) else 0
            est_erector.append((c, 0.0135 * f_vol, 0.0105 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, cadena_espina, est_erector,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo)

        # 2) Obliquus externus: lámina abdominal fina (~5 mm espesor total, rx=2.8 mm) ceñida a costillas y cintura
        pts_flanco = A._muestrear_tramo(
            [
                Vector((signo * 0.021,  0.126, 0.226)),  # cresta ilíaca
                Vector((signo * 0.032,  0.088, 0.204)),  # cintura lumbar esbelta!
                Vector((signo * 0.038,  0.040, 0.198)),  # flanco medio
                Vector((signo * 0.044, -0.014, 0.190)),  # borde costal
                Vector((signo * 0.045, -0.072, 0.186)),  # costillas medias
            ],
            12,
        )
        est_obl = []
        for i, pt in enumerate(pts_flanco):
            t = i / (len(pts_flanco) - 1)
            f_vol = 0.58 + 0.42 * math.sin(math.pi * t)
            mat_i = 1 if (i <= 1 or i == len(pts_flanco) - 1) else 0
            est_obl.append((pt, 0.0028 * f_vol, 0.0340 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, cadena_espina, est_obl,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo, curvar_costado=True)

        # 3) Rectus abdominis: cinta ventral delgada (~5 mm espesor total) desde pubis hasta esternón
        pts_vientre = A._muestrear_tramo(
            [
                Vector((signo * 0.008,  0.146, 0.208)),  # pubis
                Vector((signo * 0.013,  0.096, 0.175)),  # abdomen caudal (cintura recogida)
                Vector((signo * 0.016,  0.038, 0.160)),  # abdomen medio
                Vector((signo * 0.015, -0.018, 0.150)),  # xifoides
                Vector((signo * 0.013, -0.078, 0.152)),  # cartílagos esternales
            ],
            12,
        )
        est_rect = []
        for i, pt in enumerate(pts_vientre):
            t = i / (len(pts_vientre) - 1)
            f_vol = 0.56 + 0.44 * math.sin(math.pi * t)
            mat_i = 1 if (i == 0 or i == len(pts_vientre) - 1) else 0
            est_rect.append((pt, 0.0145 * f_vol, 0.0030 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, cadena_espina, est_rect,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()

    # Volumen real (m^3 -> cm^3) y masa muscular equivalente (rho = 1.06 g/cm^3)
    volumen_cm3 = bm.calc_volume(signed=False) * 1e6
    masa_g = volumen_cm3 * 1.06

    pesos_por_idx: dict[str, list[tuple[int, float]]] = {}
    for v in bm.verts:
        for h_nom, w in pesos_por_bmvert.get(v, ()):
            pesos_por_idx.setdefault(h_nom, []).append((v.index, w))

    mesh = bpy.data.meshes.new("Musculos_Ecorche")
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True
    for m in materiales:
        mesh.materials.append(m)

    obj = bpy.data.objects.new("Musculos_Ecorche", mesh)
    coleccion.objects.link(obj)

    for h_nom, pares in pesos_por_idx.items():
        vg = obj.vertex_groups.new(name=h_nom)
        for v_idx, w in pares:
            vg.add([v_idx], w, "REPLACE")

    obj.parent = arm_obj
    mod_arm = obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True

    bpy.context.view_layer.update()

    return {
        "malla": obj,
        "huesos_musculares": [sp["nombre_m"] for sp in specs_bilaterales],
        "n_musculos_fusiformes": len(specs_bilaterales),
        "n_bandas_tronco": 6,
        "volumen_cm3": volumen_cm3,
        "masa_g": masa_g,
    }
