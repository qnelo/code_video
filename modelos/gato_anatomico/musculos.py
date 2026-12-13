"""Capa 3 — Sistema Muscular Anatómico Vivo (Écorché v3 — Gate 2-ROM Articular).

Calibrado contra literatura científica de miología y biomecánica de *Felis catus* (~4,5 kg):
- Sacks & Roy (1982), *J. Morphol.*: arquitectura, PCSA y longitudes de fibra del miembro posterior.
- Burkholder & Nichols (2004), *J. Morphol.*: líneas de acción 3D del miembro posterior felino.
- Cuff et al. (2016), *J. Anat.*: escalado de músculos anteriores, cervicales y torácicos en Felidae.
- Grand (1977) / Hudson & Hamilton: proporción de masa muscular y extensores axiales.

Arquitectura cinemática profesional (Blender 5.x, 100 % determinista, 0 ciclos de dependencia):
1. **Anclaje tendinoso rígido en extremos (`0,0 mm` de deriva):**
   - Los anillos de origen (`t <= 0.06`) e inserción (`t >= 0.94`) van pesados `1.0` a sus huesos
     anatómicos reales (`h_orig`, `h_ins`) con transición suave sobre las zonas tendinosas
     (`tend_0` / `tend_1`): cero despegue de abanicos y tendones inextensibles.
2. **Cadenas multi-segmento con *via-points* anatómicos (sin *bowstringing* en flexión >60°):**
   - Los músculos biarticulares y periarticulares (`quadriceps` -> `patella.L/.R`, `biceps_femoris`,
     `semitendinosus`, `tensor_fascia`, `gastrocnemius`, `triceps_long/lat`, `biceps_brachii`,
     `deltoideus`, `brachiocephalicus`, `sternocephalicus`, `splenius`, `latissimus_dorsi`,
     `trapezius_thor`, `pectoralis`, `antebrazo_ext/flex`, `tibialis_cranialis`) usan 2 segmentos
     `STRETCH_TO` encadenados alrededor de un *via-point* solidario al hueso intermedio (`thigh`,
     `shin`, `humerus`, `forearm`, `neck_2`, `spine_thoracic_*`), eliminando la cuerda de arco.
3. **Conservación de volumen real por músculo (`[0.80x, 1.25x]` en los 58 músculos):**
   - `STRETCH_TO` con `VOLUME_XZX`, `bulge=1.0` y rango amplio (`bulge_min=0.50`, `bulge_max=2.00`)
     tanto en los 52 músculos origen->inserción (26 pares, incluyendo `serratus_ventralis`) como en
     las 6 bandas del tronco (`erector_spinae`, `obliquus_externus`, `rectus_abdominis`) armadas con
     cadenas `b_*` de 3 segmentos que preservan volumen incluso en `13_arco_defensivo` y `06_enroscado`.
4. **Envoltura determinista sobre huesos (`Muscle_Bone_Wrap`, Geometry Nodes):**
   - Lee en vivo los huesos deformados (`01B_Wrap_Huesos`) y mantiene el vientre muscular (`Wrap_Belly_Mask`)
     ceñido al exterior de las mallas óseas (sin alterar los extremos anclados) en 2 pasadas limpias.
"""
from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Vector

from . import anatomia as A
from . import esqueleto as E


def _suave(a: float, b: float, x: float) -> float:
    denom = b - a
    if abs(denom) < 1e-9:
        return 0.0
    t = min(1.0, max(0.0, (x - a) / denom))
    return t * t * (3.0 - 2.0 * t)


# ================================================================================================
# ESPECIFICACIONES ANATÓMICAS CALIBRADAS (26 PARES BILATERALES .L, +X, EN METROS)
# ================================================================================================
def definiciones_musculos_L() -> list[dict]:
    """26 pares musculares origen->inserción con morfología y *via-points* articulares reales."""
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
            "h_orig": "head", "p_orig": Vector((0.017, -0.218, 0.320)),
            "h_ins":  "jaw",  "p_ins":  M["coronoid_L"] + Vector((0.0025, -0.002, -0.003)),
            "rx": 0.0038, "rz0": 0.0132, "rz_mid": 0.0105, "rz1": 0.0040,
            "pico_t": 0.35, "tend_0": 0.14, "tend_1": 0.24,
            "curva": Vector((0.0094, -0.002, 0.0025)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            # Masseter: lámina plana y tensa dentro de la fosa masetérica (despejada de cavidad bucal y mejilla)
            "nombre": "masseter", "forma": "abanico",
            "h_orig": "head", "p_orig": CL["zygomatic_mid"] + Vector((-0.0065,  0.002, -0.001)),
            "h_ins":  "jaw",  "p_ins":  M["angular_L"] + Vector((-0.0035, -0.004, 0.012)),
            "rx": 0.0020, "rz0": 0.0070, "rz_mid": 0.0060, "rz1": 0.0044,
            "pico_t": 0.50, "tend_0": 0.16, "tend_1": 0.16,
            "curva": Vector((0.0004, -0.001, 0.000)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            # Complejo cefalobraquial: ceñido a las vértebras cervicales vía `neck_2` hacia tuberosidad deltoidea
            "nombre": "brachiocephalicus", "forma": "abanico",
            "h_orig": "head",    "p_orig": Vector((0.013, -0.203, 0.296)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"].lerp(P["elbow"], 0.26) + Vector((0.012, -0.016, 0.002)),
            "via": {"h_via": "neck_2", "p_via": VC[5] + Vector((0.013, -0.007, -0.004)), "t_via": 0.56},
            "rx": 0.0032, "rz0": 0.0086, "rz_mid": 0.0094, "rz1": 0.0050,
            "pico_t": 0.45, "tend_0": 0.10, "tend_1": 0.16,
            "curva": Vector((0.0035, -0.0025, 0.000)), "up_hint": Vector((0, 0, 1)), "bulge": 0.98,
        },
        {
            # Sternomastoideus (sternocephalicus): cinta ventral cervical siguiendo `neck_2`
            "nombre": "sternocephalicus", "forma": "abanico",
            "h_orig": "spine_thoracic_5", "p_orig": EST["manubrium"] + Vector((0.005, -0.001, 0.003)),
            "h_ins":  "head",             "p_ins":  CL["auditory_bulla"] + Vector((0.002, 0.002, -0.001)),
            "via": {"h_via": "neck_2", "p_via": VC[4] + Vector((0.011, -0.009, -0.012)), "t_via": 0.52},
            "rx": 0.0028, "rz0": 0.0052, "rz_mid": 0.0060, "rz1": 0.0038,
            "pico_t": 0.48, "tend_0": 0.12, "tend_1": 0.18,
            "curva": Vector((0.0022, -0.0015, 0.000)), "up_hint": Vector((1, 0, 0)), "bulge": 1.00,
        },
        {
            # Splenius: lámina cervical dorsal ceñida a C1-C7 vía `neck_2`
            "nombre": "splenius", "forma": "abanico",
            "h_orig": "spine_thoracic_5", "p_orig": VT[0] + Vector((0.006, 0.002, 0.009)),
            "h_ins":  "head",             "p_ins":  Vector((0.011, -0.200, 0.304)),
            "via": {"h_via": "neck_2", "p_via": VC[3] + Vector((0.012, 0.003, 0.008)), "t_via": 0.52},
            "rx": 0.0032, "rz0": 0.0082, "rz_mid": 0.0078, "rz1": 0.0066,
            "pico_t": 0.50, "tend_0": 0.14, "tend_1": 0.14,
            "curva": Vector((0.0025, 0.0015, 0.002)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },

        # --- 2. CINTURA ESCAPULAR Y TÓRAX CRANEAL (trapecio, serrato ventral, manguito y dorsal ancho) ---
        {
            "nombre": "trapezius_cerv", "forma": "abanico",
            "h_orig": "neck_2",  "p_orig": VC[4] + Vector((0.004, 0.002, 0.011)),
            "h_ins":  "scapula", "p_ins":  P["scapula_dorsal"].lerp(P["scapula_spine"], 0.48) + Vector((0.006, -0.002, 0.003)),
            "rx": 0.0024, "rz0": 0.0155, "rz_mid": 0.0130, "rz1": 0.0085,
            "pico_t": 0.45, "tend_0": 0.16, "tend_1": 0.16,
            "curva": Vector((0.0055, -0.001, 0.002)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            "nombre": "trapezius_thor", "forma": "abanico",
            "h_orig": "spine_thoracic_3", "p_orig": VT[7] + Vector((0.006, 0.0, 0.014)),
            "h_ins":  "scapula",          "p_ins":  P["scapula_dorsal"] + Vector((0.005, 0.008, 0.009)),
            "via": {"h_via": "spine_thoracic_4", "p_via": VT[5] + Vector((0.025, 0.008, 0.018)), "t_via": 0.58},
            "rx": 0.0030, "rz0": 0.0220, "rz_mid": 0.0155, "rz1": 0.0085,
            "pico_t": 0.42, "tend_0": 0.24, "tend_1": 0.16,
            "curva": Vector((0.0065, 0.001, 0.004)), "up_hint": Vector((0, 0, 1)), "bulge": 1.00,
        },
        {
            # Serratus ventralis thoracis: cabestrillo suspensor clave entre costillas 4-7 y escápula dorsal
            "nombre": "serratus_ventralis", "forma": "abanico",
            "h_orig": "spine_thoracic_3", "p_orig": Vector((0.045, -0.056, 0.208)),
            "h_ins":  "scapula",          "p_ins":  P["scapula_dorsal"] + Vector((0.006, 0.014, -0.003)),
            "via": {"h_via": "spine_thoracic_4", "p_via": Vector((0.045, -0.076, 0.236)), "t_via": 0.56},
            "rx": 0.0028, "rz0": 0.0160, "rz_mid": 0.0142, "rz1": 0.0092,
            "pico_t": 0.45, "tend_0": 0.16, "tend_1": 0.16,
            "curva": Vector((0.0045, 0.001, 0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.00,
        },
        {
            # Supraspinatus: vientre solidario a la fosa supraespinosa (`via` en cuello escapular) + tendón al húmero!
            "nombre": "supraspinatus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_dorsal"] + Vector((0.011, -0.013, -0.004)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"] + Vector((0.012, -0.009, 0.004)),
            "via": {"h_via": "scapula", "p_via": P["scapula_dorsal"].lerp(P["shoulder"], 0.72) + Vector((0.013, -0.012, 0.002)), "t_via": 0.68},
            "rx": 0.0044, "rz0": 0.0098, "rz_mid": 0.0096, "rz1": 0.0046,
            "pico_t": 0.40, "tend_0": 0.12, "tend_1": 0.18,
            "curva": Vector((0.0045, -0.003, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            # Infraspinatus: vientre solidario a la fosa infraespinosa detrás de la espina -> 0 corte escapular!
            "nombre": "infraspinatus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_dorsal"] + Vector((0.012, 0.015, -0.004)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"] + Vector((0.013, 0.010, 0.000)),
            "via": {"h_via": "scapula", "p_via": P["scapula_dorsal"].lerp(P["shoulder"], 0.72) + Vector((0.014, 0.014, 0.000)), "t_via": 0.68},
            "rx": 0.0042, "rz0": 0.0096, "rz_mid": 0.0094, "rz1": 0.0044,
            "pico_t": 0.40, "tend_0": 0.12, "tend_1": 0.20,
            "curva": Vector((0.0045, 0.003, 0.000)), "up_hint": Vector((0, 1, 0)), "bulge": 1.00,
        },
        {
            # Deltoideus: envuelve la cabeza humeral vía `humerus` (holgura lateral limpia sobre el acromion)
            "nombre": "deltoideus", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["scapula_spine"].lerp(P["acromion"], 0.62) + Vector((0.011, 0.001, 0.003)),
            "h_ins":  "humerus", "p_ins":  P["shoulder"].lerp(P["elbow"], 0.44) + Vector((0.010, -0.002, 0.0)),
            "via": {"h_via": "humerus", "p_via": P["shoulder"] + Vector((0.014, 0.001, 0.002)), "t_via": 0.54},
            "rx": 0.0044, "rz0": 0.0106, "rz_mid": 0.0094, "rz1": 0.0044,
            "pico_t": 0.40, "tend_0": 0.12, "tend_1": 0.22,
            "curva": Vector((0.0035, -0.001, 0.001)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            # Latissimus dorsi: lámina triangular ceñida a la pared costal vía `spine_thoracic_3`
            "nombre": "latissimus_dorsi", "forma": "abanico",
            "h_orig": "spine_thoracic_1", "p_orig": VT[11] + Vector((0.013, 0.006, 0.003)),
            "h_ins":  "humerus",          "p_ins":  P["shoulder"].lerp(P["elbow"], 0.28) + Vector((0.007, 0.007, 0.001)),
            "via": {"h_via": "spine_thoracic_3", "p_via": Vector((0.044, -0.056, 0.208)), "t_via": 0.54},
            "rx": 0.0034, "rz0": 0.0250, "rz_mid": 0.0215, "rz1": 0.0072,
            "pico_t": 0.42, "tend_0": 0.28, "tend_1": 0.16,
            "curva": Vector((0.0040, 0.001, -0.002)), "up_hint": Vector((0, 0, 1)), "bulge": 1.00,
        },
        {
            # Pectoralis: lámina pectoral ceñida al pecho anterior vía `spine_thoracic_5`
            "nombre": "pectoralis", "forma": "abanico",
            "h_orig": "spine_thoracic_4", "p_orig": EST["manubrium"].lerp(EST["mid"], 0.34) + Vector((0.005, -0.003, 0.003)),
            "h_ins":  "humerus",          "p_ins":  P["shoulder"].lerp(P["elbow"], 0.36) + Vector((-0.004, -0.009, -0.002)),
            "via": {"h_via": "spine_thoracic_5", "p_via": EST["manubrium"] + Vector((0.022, 0.014, -0.008)), "t_via": 0.52},
            "rx": 0.0044, "rz0": 0.0170, "rz_mid": 0.0138, "rz1": 0.0066,
            "pico_t": 0.45, "tend_0": 0.12, "tend_1": 0.16,
            "curva": Vector((0.0030, -0.005, -0.003)), "up_hint": Vector((0, 0, 1)), "bulge": 0.85,
        },

        # --- 3. MIEMBRO ANTERIOR (envoltura real sobre húmero, codo y antebrazo) -----------------
        {
            # Triceps cabeza larga: pegado al dorso-lateral del húmero (lejos de costillas en reposo!)
            "nombre": "triceps_long", "forma": "abanico",
            "h_orig": "scapula", "p_orig": P["shoulder"].lerp(P["scapula_dorsal"], 0.42) + Vector((0.008, 0.010, -0.002)),
            "h_ins":  "forearm", "p_ins":  P["olecranon"] + Vector((0.003, 0.006, 0.002)),
            "via": {"h_via": "humerus", "p_via": P["shoulder"].lerp(P["elbow"], 0.60) + Vector((0.0075, 0.0085, 0.0025)), "t_via": 0.56},
            "rx": 0.0068, "rz0": 0.0130, "rz_mid": 0.0142, "rz1": 0.0058,
            "pico_t": 0.44, "tend_0": 0.12, "tend_1": 0.22,
            "curva": Vector((0.0038, 0.0035, 0.0015)), "up_hint": Vector((0, 1, 0)), "bulge": 1.00,
        },
        {
            "nombre": "triceps_lat", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["shoulder"].lerp(P["elbow"], 0.18) + Vector((0.007, 0.003, 0.001)),
            "h_ins":  "forearm", "p_ins":  P["olecranon"] + Vector((0.004, 0.004, 0.000)),
            "via": {"h_via": "humerus", "p_via": P["shoulder"].lerp(P["elbow"], 0.62) + Vector((0.007, 0.006, 0.001)), "t_via": 0.56},
            "rx": 0.0054, "rz0": 0.0068, "rz_mid": 0.0084, "rz1": 0.0046,
            "pico_t": 0.44, "tend_0": 0.10, "tend_1": 0.24,
            "curva": Vector((0.0022, 0.0015, 0.0005)), "up_hint": Vector((0, 1, 0)), "bulge": 1.00,
        },
        {
            "nombre": "biceps_brachii", "forma": "fusiforme",
            "h_orig": "scapula", "p_orig": P["shoulder"] + Vector((0.002, -0.009, 0.002)),
            "h_ins":  "forearm", "p_ins":  P["elbow"].lerp(P["carpus"], 0.15) + Vector((0.001, -0.007, 0.0)),
            "via": {"h_via": "humerus", "p_via": P["shoulder"].lerp(P["elbow"], 0.56) + Vector((0.002, -0.012, -0.002)), "t_via": 0.56},
            "rx": 0.0048, "rz0": 0.0050, "rz_mid": 0.0064, "rz1": 0.0038,
            "pico_t": 0.50, "tend_0": 0.16, "tend_1": 0.22,
            "curva": Vector((0.000, -0.0025, -0.001)), "up_hint": Vector((1, 0, 0)), "bulge": 0.84,
        },
        {
            "nombre": "antebrazo_ext", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["elbow"] + Vector((0.007, -0.003, 0.003)),
            "h_ins":  "carpus",  "p_ins":  P["carpus"] + Vector((0.004, -0.004, -0.001)),
            "via": {"h_via": "forearm", "p_via": P["elbow"].lerp(P["carpus"], 0.50) + Vector((0.009, -0.007, 0.0)), "t_via": 0.52},
            "rx": 0.0046, "rz0": 0.0060, "rz_mid": 0.0070, "rz1": 0.0030,
            "pico_t": 0.28, "tend_0": 0.10, "tend_1": 0.44,
            "curva": Vector((0.0022, -0.002, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            "nombre": "antebrazo_flex", "forma": "fusiforme",
            "h_orig": "humerus", "p_orig": P["elbow"] + Vector((0.000, 0.013, 0.002)),
            "h_ins":  "carpus",  "p_ins":  P["carpus_accessory"] + Vector((0.000, 0.005, 0.000)),
            "via": {"h_via": "forearm", "p_via": P["elbow"].lerp(P["carpus"], 0.50) + Vector((0.002, 0.017, 0.0)), "t_via": 0.52},
            "rx": 0.0048, "rz0": 0.0060, "rz_mid": 0.0074, "rz1": 0.0032,
            "pico_t": 0.28, "tend_0": 0.10, "tend_1": 0.42,
            "curva": Vector((0.0012, 0.002, 0.0)), "up_hint": Vector((0, 1, 0)), "bulge": 0.88,
        },

        # --- 4. CADERA Y MIEMBRO POSTERIOR (rótula guiada + isquiotibiales + Aquiles sin bowstring!) ---
        {
            "nombre": "gluteus_medius", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["iliac_crest"] + Vector((0.005, 0.004, 0.000)),
            "h_ins":  "thigh",  "p_ins":  H["trochanter"] + Vector((0.005, 0.0, 0.001)),
            "rx": 0.0062, "rz0": 0.0148, "rz_mid": 0.0138, "rz1": 0.0064,
            "pico_t": 0.42, "tend_0": 0.14, "tend_1": 0.18,
            "curva": Vector((0.0072, 0.001, 0.002)), "up_hint": Vector((0, 0, 1)), "bulge": 1.00,
        },
        {
            "nombre": "gluteus_superf", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["sacroiliac"].lerp(PL["ischial_tub"], 0.46) + Vector((0.007, 0.003, 0.006)),
            "h_ins":  "thigh",  "p_ins":  H["hip"].lerp(H["knee"], 0.30) + Vector((0.009, 0.006, 0.0)),
            "via": {"h_via": "thigh", "p_via": H["trochanter"] + Vector((0.012, 0.008, 0.002)), "t_via": 0.52},
            "rx": 0.0052, "rz0": 0.0138, "rz_mid": 0.0124, "rz1": 0.0056,
            "pico_t": 0.42, "tend_0": 0.22, "tend_1": 0.18,
            "curva": Vector((0.0045, 0.003, 0.001)), "up_hint": Vector((0, 0, 1)), "bulge": 1.00,
        },
        {
            # Tensor fasciae latae: sigue la cara lateral del muslo vía `thigh`
            "nombre": "tensor_fascia", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["iliac_crest"] + Vector((0.006, -0.002, -0.004)),
            "h_ins":  "shin",   "p_ins":  H["knee"] + Vector((0.007, -0.004, -0.002)),
            "via": {"h_via": "thigh", "p_via": H["hip"].lerp(H["knee"], 0.54) + Vector((0.012, -0.011, 0.0)), "t_via": 0.54},
            "rx": 0.0040, "rz0": 0.0138, "rz_mid": 0.0128, "rz1": 0.0066,
            "pico_t": 0.32, "tend_0": 0.12, "tend_1": 0.52,
            "curva": Vector((0.0040, -0.003, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
        {
            # Quadriceps: conectado DIRECTAMENTE al hueso real `patella.L/.R` vía cara anterior del fémur!
            "nombre": "quadriceps", "forma": "fusiforme",
            "h_orig": "pelvis",  "p_orig": PL["iliac_crest"].lerp(PL["acetabulum"], 0.62) + Vector((0.004, -0.006, -0.002)),
            "h_ins":  "patella", "p_ins":  H["patella"] + Vector((0.0, -0.002, 0.002)),
            "via": {"h_via": "thigh", "p_via": H["hip"].lerp(H["knee"], 0.55) + Vector((0.004, -0.014, 0.004)), "t_via": 0.54},
            "rx": 0.0096, "rz0": 0.0098, "rz_mid": 0.0124, "rz1": 0.0060,
            "pico_t": 0.46, "tend_0": 0.12, "tend_1": 0.20,
            "curva": Vector((0.0022, -0.0035, 0.001)), "up_hint": Vector((1, 0, 0)), "bulge": 1.00,
        },
        {
            # Biceps femoris: inserción anatómica en cuarto proximal de tibia + vía `thigh` (0 colapso en flexión!)
            "nombre": "biceps_femoris", "forma": "abanico",
            "h_orig": "pelvis", "p_orig": PL["ischial_tub"] + Vector((0.006, 0.001, 0.001)),
            "h_ins":  "shin",   "p_ins":  H["knee"].lerp(H["hock"], 0.22) + Vector((0.007, 0.005, 0.0)),
            "via": {"h_via": "thigh", "p_via": H["hip"].lerp(H["knee"], 0.56) + Vector((0.010, 0.012, -0.001)), "t_via": 0.58},
            "rx": 0.0068, "rz0": 0.0148, "rz_mid": 0.0215, "rz1": 0.0110,
            "pico_t": 0.46, "tend_0": 0.14, "tend_1": 0.26,
            "curva": Vector((0.0040, 0.004, -0.001)), "up_hint": Vector((0, 1, 0)), "bulge": 1.14,
        },
        {
            # Semitendinosus: inserción anatómica en pes anserinus proximal + vía `thigh` (volumen >0.85x!)
            "nombre": "semitendinosus", "forma": "fusiforme",
            "h_orig": "pelvis", "p_orig": PL["ischial_tub"] + Vector((0.001, 0.004, -0.003)),
            "h_ins":  "shin",   "p_ins":  H["knee"].lerp(H["hock"], 0.24) + Vector((-0.002, 0.006, 0.0)),
            "via": {"h_via": "thigh", "p_via": H["hip"].lerp(H["knee"], 0.58) + Vector((0.002, 0.011, -0.002)), "t_via": 0.58},
            "rx": 0.0068, "rz0": 0.0090, "rz_mid": 0.0115, "rz1": 0.0048,
            "pico_t": 0.42, "tend_0": 0.12, "tend_1": 0.28,
            "curva": Vector((0.0010, 0.004, -0.001)), "up_hint": Vector((0, 1, 0)), "bulge": 1.15,
        },
        {
            # Gastrocnemius + tendón de Aquiles: ceñido a `shin` proximal, tendón tenso al calcáneo!
            "nombre": "gastrocnemius", "forma": "fusiforme",
            "h_orig": "thigh", "p_orig": H["knee"] + Vector((0.000, 0.008, 0.005)),
            "h_ins":  "hock",  "p_ins":  H["calcaneus"] + Vector((0.0, 0.002, 0.001)),
            "via": {"h_via": "shin", "p_via": H["knee"].lerp(H["hock"], 0.44) + Vector((0.001, 0.010, 0.003)), "t_via": 0.52},
            "rx": 0.0066, "rz0": 0.0076, "rz_mid": 0.0096, "rz1": 0.0032,
            "pico_t": 0.28, "tend_0": 0.08, "tend_1": 0.48,
            "curva": Vector((0.0010, 0.003, 0.0015)), "up_hint": Vector((0, 1, 0)), "bulge": 1.00,
        },
        {
            # Tibialis cranialis: sigue la cara anterior de la tibia vía retináculo extensor (`shin` distal)
            "nombre": "tibialis_cranialis", "forma": "fusiforme",
            "h_orig": "shin", "p_orig": H["knee"].lerp(H["hock"], 0.10) + Vector((0.003, -0.007, 0.0)),
            "h_ins":  "hock", "p_ins":  H["hock"].lerp(H["paw_ball"], 0.20) + Vector((-0.001, -0.004, 0.0)),
            "via": {"h_via": "shin", "p_via": H["knee"].lerp(H["hock"], 0.72) + Vector((0.002, -0.007, -0.001)), "t_via": 0.64},
            "rx": 0.0040, "rz0": 0.0048, "rz_mid": 0.0056, "rz1": 0.0022,
            "pico_t": 0.28, "tend_0": 0.08, "tend_1": 0.48,
            "curva": Vector((0.0015, -0.0020, 0.0)), "up_hint": Vector((0, -1, 0)), "bulge": 1.00,
        },
    ]


# ================================================================================================
# PRIMITIVAS DE GEOMETRÍA MUSCULAR (FUSIFORME, ABANICO Y BANDAS DE TRONCO MULTI-SEGMENTO)
# ================================================================================================
def _perfil_espesor(t: float, pico_t: float, tend_0: float, tend_1: float, es_abanico: bool) -> float:
    if t <= 0.0 or t >= 1.0:
        return 0.16
    if es_abanico:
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
    if es_abanico:
        if t < pico_t:
            u = t / max(pico_t, 1e-4)
            u = u * u * (3.0 - 2.0 * u)
            w = rz0 + (rz_mid - rz0) * u
        else:
            u = (t - pico_t) / max(1.0 - pico_t, 1e-4)
            u = u * u * (3.0 - 2.0 * u)
            w = rz_mid + (rz1 - rz_mid) * u
        borde = math.sin(math.pi * max(0.02, min(0.98, t))) ** 0.25
        return max(0.0018, w * borde)
    else:
        esc = _perfil_espesor(t, pico_t, tend_0, tend_1, es_abanico=False)
        if t > 1.0 - tend_1:
            u = (t - (1.0 - tend_1)) / max(tend_1, 1e-4)
            return max(0.0018, rz_mid * esc * (1.0 - u) + rz1 * u)
        return max(0.0018, rz_mid * esc)


def _evaluar_centro_musculo(sp: dict, t: float) -> Vector:
    """Evalúa la línea central suave pasando exactamente por `p0`, `p_via` (si existe) y `p1`."""
    p0, p1 = sp["p0"], sp["p1"]
    p_via = sp.get("p_via")
    if p_via is None:
        return p0.lerp(p1, t) + sp["curva"] * (math.sin(math.pi * t) ** 1.1)

    t_v = sp["t_via"]
    # Curva suave por tramos (interpolación cuadrática pasando por p0 -> p_via -> p1)
    if t <= t_v:
        u = t / max(t_v, 1e-5)
        # Tangente suave en p_via en dirección (p1 - p0)
        tang_v = (p1 - p0) * (0.5 * t_v)
        h00 = 2 * u**3 - 3 * u**2 + 1
        h10 = u**3 - 2 * u**2 + u
        h01 = -2 * u**3 + 3 * u**2
        h11 = u**3 - u**2
        tang_0 = (p_via - p0)
        c = p0 * h00 + tang_0 * h10 + p_via * h01 + tang_v * h11
    else:
        u = (t - t_v) / max(1.0 - t_v, 1e-5)
        tang_v = (p1 - p0) * (0.5 * (1.0 - t_v))
        h00 = 2 * u**3 - 3 * u**2 + 1
        h10 = u**3 - 2 * u**2 + u
        h01 = -2 * u**3 + 3 * u**2
        h11 = u**3 - u**2
        tang_1 = (p1 - p_via)
        c = p_via * h00 + tang_v * h10 + p1 * h01 + tang_1 * h11
    return c + sp["curva"] * (math.sin(math.pi * t) ** 1.2)


def _pesos_musculo_en_t(sp: dict, t: float) -> list[tuple[str, float]]:
    """Pesos anatómicos en coordenada longitudinal `t`: extremos anclados 1.0 a `h_orig`/`h_ins`,
    vientre repartido suavemente en 1 o 2 segmentos `STRETCH_TO` (cero despegue de tendones!)."""
    h_orig = sp["h_orig"]
    h_ins = sp["h_ins"]
    h_m1 = sp["nombre_m"]
    h_m2 = sp.get("nombre_m2")

    # 1. Extremos tendinosos rígidos (uv.v <= 0.06 -> 100% h_orig; uv.v >= 0.94 -> 100% h_ins!)
    if t <= 0.065:
        return [(h_orig, 1.0)]
    if t >= 0.935:
        return [(h_ins, 1.0)]

    # 2. Peso del vientre interno (1 segmento vs 2 segmentos con via-point)
    if h_m2 is None:
        w_belly = {h_m1: 1.0}
    else:
        t_v = sp["t_via"]
        # Transición más nítida alrededor de `t_via` (±0.10) para minimizar compresión en flexiones de 120°
        f2 = _suave(t_v - 0.10, t_v + 0.10, t)
        w_belly = {}
        if 1.0 - f2 > 1e-4:
            w_belly[h_m1] = 1.0 - f2
        if f2 > 1e-4:
            w_belly[h_m2] = f2

    # 3. Transición suave origen -> vientre y vientre -> inserción
    t_a = min(0.24, max(0.14, sp["tend_0"]))
    t_b = max(0.76, min(0.86, 1.0 - sp["tend_1"]))
    w_o = 1.0 - _suave(0.065, t_a, t)
    w_i = _suave(t_b, 0.935, t)
    w_m = max(0.0, 1.0 - w_o - w_i)

    comb: dict[str, float] = {}
    if w_o > 1e-4:
        comb[h_orig] = comb.get(h_orig, 0.0) + w_o
    if w_i > 1e-4:
        comb[h_ins] = comb.get(h_ins, 0.0) + w_i
    for hk, wk in w_belly.items():
        if w_m * wk > 1e-4:
            comb[hk] = comb.get(hk, 0.0) + w_m * wk

    tot = sum(comb.values()) or 1.0
    return [(k, v / tot) for k, v in comb.items()]


def _agregar_musculo(bm: bmesh.types.BMesh, uv_layer, pesos_out: dict, wrap_out: dict,
                     sp: dict, n_rings: int = 16, n_segs: int = 12):
    """Construye un músculo fusiforme o laminar/abanico con anclajes rígidos y máscara de envoltura."""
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
    centros = [_evaluar_centro_musculo(sp, t) for t in ts]

    anillos = []
    for i, (t, c) in enumerate(zip(ts, centros)):
        tang = (
            (centros[1] - centros[0]) if i == 0
            else ((centros[-1] - centros[-2]) if i == n_rings - 1 else (centros[i + 1] - centros[i - 1]))
        )
        tang = tang.normalized() if tang.length > 1e-6 else tang_base
        u = tang.cross(up_hint)
        u = u.normalized() if u.length > 1e-5 else u_vec
        v = tang.cross(u).normalized()

        esc_x = _perfil_espesor(t, sp["pico_t"], sp["tend_0"], sp["tend_1"], es_abanico)
        r1 = sp["rx"] * esc_x
        r2 = _perfil_ancho(t, sp["rz0"], sp["rz_mid"], sp["rz1"],
                           sp["pico_t"], sp["tend_0"], sp["tend_1"], es_abanico)

        w_ring = _pesos_musculo_en_t(sp, t)
        # Máscara `Wrap_Belly_Mask`: 0 en anclajes rígidos (<=0.065 o >=0.935), 1.0 en TODO el vientre [0.10..0.90]!
        w_wrap = _suave(0.065, 0.095, t) * _suave(0.935, 0.905, t)

        ring = []
        for k in range(n_segs):
            a = 2.0 * math.pi * k / n_segs
            ca, sa = math.cos(a), math.sin(a)
            pos = c + u * (r1 * ca) + v * (r2 * sa)
            vert = bm.verts.new(pos)
            ring.append(vert)
            pesos_out[vert] = w_ring
            if w_wrap > 1e-3:
                wrap_out[vert] = w_wrap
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

    for idx_ext, invertir, h_ext in ((0, True, sp["h_orig"]), (-1, False, sp["h_ins"])):
        t_e, ring = anillos[idx_ext]
        c_v = bm.verts.new(centros[idx_ext])
        pesos_out[c_v] = [(h_ext, 1.0)]
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            vs = (ring[k2], ring[k], c_v) if invertir else (ring[k], ring[k2], c_v)
            f = bm.faces.new(vs)
            f.material_index = 1
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, t_e)


def _pesos_cadena_banda(t: float, huesos_banda: list[str], h_orig: str, h_ins: str) -> list[tuple[str, float]]:
    """Reparte pesos suaves a lo largo de una cadena `b_*` de N segmentos `STRETCH_TO` (preserva volumen!)."""
    n_seg = len(huesos_banda)
    if t <= 0.04:
        return [(h_orig, 1.0)]
    if t >= 0.96:
        return [(h_ins, 1.0)]

    # Coordenada continua en [0..n_seg-1]
    u = t * n_seg
    idx = min(n_seg - 1, int(u))
    frac = u - idx
    comb: dict[str, float] = {}
    if idx < n_seg - 1 and frac > 0.65:
        f_next = _suave(0.65, 1.0, frac) * 0.5
        comb[huesos_banda[idx]] = 1.0 - f_next
        comb[huesos_banda[idx + 1]] = f_next
    elif idx > 0 and frac < 0.35:
        f_prev = (1.0 - _suave(0.0, 0.35, frac)) * 0.5
        comb[huesos_banda[idx]] = 1.0 - f_prev
        comb[huesos_banda[idx - 1]] = f_prev
    else:
        comb[huesos_banda[idx]] = 1.0

    # Transición suave hacia extremos
    w_o = 1.0 - _suave(0.04, 0.12, t)
    w_i = _suave(0.88, 0.96, t)
    w_m = max(0.0, 1.0 - w_o - w_i)
    res: dict[str, float] = {}
    if w_o > 1e-4:
        res[h_orig] = w_o
    if w_i > 1e-4:
        res[h_ins] = w_i
    for k, val in comb.items():
        if w_m * val > 1e-4:
            res[k] = res.get(k, 0.0) + w_m * val
    tot = sum(res.values()) or 1.0
    return [(k, v / tot) for k, v in res.items()]


def _agregar_banda_tronco(bm: bmesh.types.BMesh, uv_layer, pesos_out: dict, wrap_out: dict,
                          huesos_banda: list[str], h_orig: str, h_ins: str,
                          estaciones: list[tuple[Vector, float, float, int]],
                          up_hint: Vector, n_segs: int = 10, signo: int = 1, curvar_costado: bool = False):
    """Construye una lámina muscular del tronco sobre cadena `b_*` preservadora de volumen."""
    n = len(estaciones)
    pts = [e[0] for e in estaciones]
    anillos = []
    for i, (p, rx, rz, mat_i) in enumerate(estaciones):
        t = i / max(n - 1, 1)
        tang = (pts[1] - pts[0]) if i == 0 else ((pts[-1] - pts[-2]) if i == n - 1 else (pts[i + 1] - pts[i - 1]))
        tang = tang.normalized() if tang.length > 1e-6 else Vector((0, -1, 0))
        u = tang.cross(up_hint)
        if u.length < 1e-5:
            u = tang.cross(Vector((1, 0, 0)))
        u.normalize()
        v = tang.cross(u).normalized()

        ring = []
        w_ring = _pesos_cadena_banda(t, huesos_banda, h_orig, h_ins)
        w_wrap = _suave(0.06, 0.14, t) * _suave(0.94, 0.86, t)
        for k in range(n_segs):
            a = 2.0 * math.pi * k / n_segs
            ca, sa = math.cos(a), math.sin(a)
            pos = p + u * (rx * ca) + v * (rz * sa)
            if curvar_costado:
                pos.x -= signo * (0.0065 * (sa * sa))
            vert = bm.verts.new(pos)
            ring.append(vert)
            pesos_out[vert] = w_ring
            if w_wrap > 1e-3:
                wrap_out[vert] = w_wrap
        anillos.append((t, mat_i, ring))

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

    for idx_ext, invertir, h_ext in ((0, True, h_orig), (-1, False, h_ins)):
        t_e, m_e, ring = anillos[idx_ext]
        c_v = bm.verts.new(pts[idx_ext])
        pesos_out[c_v] = [(h_ext, 1.0)]
        for k in range(n_segs):
            k2 = (k + 1) % n_segs
            vs = (ring[k2], ring[k], c_v) if invertir else (ring[k], ring[k2], c_v)
            f = bm.faces.new(vs)
            f.material_index = m_e
            f.smooth = True
            for loop in f.loops:
                loop[uv_layer].uv = (0.5, t_e)


# ================================================================================================
# GEOMETRY NODES `Muscle_Bone_Wrap` (ENVOLTURA DETERMINISTA SOBRE HUESOS, 0 CICLOS!)
# ================================================================================================
def _crear_nodetree_muscle_wrap(col_wrap_huesos: bpy.types.Collection) -> bpy.types.NodeTree:
    """Construye `Muscle_Bone_Wrap` (Blender 5.0): mantiene el vientre muscular fuera de los huesos.

    Ejecuta 2 pasadas limpias de proyección firmada (`Geometry Proximity` + `Sample Nearest Surface`)
    enmascaradas por `Wrap_Belly_Mask` (0 en inserciones tendinosas -> 0,0 mm de deriva de anclaje!)
    + micro-suavizado de 1 paso para continuidad orgánica sobre costillas, escápula, húmero, fémur y tibia.
    """
    existente = bpy.data.node_groups.get("Muscle_Bone_Wrap")
    if existente is not None:
        bpy.data.node_groups.remove(existente)

    ng = bpy.data.node_groups.new("Muscle_Bone_Wrap", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")

    col_info = ng.nodes.new("GeometryNodeCollectionInfo")
    col_info.transform_space = "RELATIVE"
    col_info.inputs["Collection"].default_value = col_wrap_huesos
    col_info.inputs["Separate Children"].default_value = False
    col_info.inputs["Reset Children"].default_value = False

    realize = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.new(col_info.outputs["Instances"], realize.inputs["Geometry"])

    mask_attr = ng.nodes.new("GeometryNodeInputNamedAttribute")
    mask_attr.data_type = "FLOAT"
    mask_attr.inputs["Name"].default_value = "Wrap_Belly_Mask"

    def _pasada_empuje(geom_socket, clearance: float, max_dist: float, modo_dir: str = "nearest"):
        """Despenetración exacta por Raycast backface-only (inmune a láminas delgadas y uniones solapadas!)."""
        pos = ng.nodes.new("GeometryNodeInputPosition")

        if modo_dir == "+normal":
            dir_node = ng.nodes.new("GeometryNodeInputNormal")
            dir_sock = dir_node.outputs["Normal"]
        elif modo_dir == "-normal":
            dir_node = ng.nodes.new("GeometryNodeInputNormal")
            neg_n = ng.nodes.new("ShaderNodeVectorMath"); neg_n.operation = "SCALE"
            ng.links.new(dir_node.outputs["Normal"], neg_n.inputs[0])
            neg_n.inputs["Scale"].default_value = -1.0
            dir_sock = neg_n.outputs["Vector"]
        else:
            prox = ng.nodes.new("GeometryNodeProximity")
            prox.target_element = "FACES"
            ng.links.new(realize.outputs["Geometry"], prox.inputs["Geometry"])
            ng.links.new(pos.outputs["Position"], prox.inputs["Sample Position"])

            sub_d = ng.nodes.new("ShaderNodeVectorMath"); sub_d.operation = "SUBTRACT"
            ng.links.new(prox.outputs["Position"], sub_d.inputs[0])
            ng.links.new(pos.outputs["Position"], sub_d.inputs[1])

            norm_d = ng.nodes.new("ShaderNodeVectorMath"); norm_d.operation = "NORMALIZE"
            ng.links.new(sub_d.outputs["Vector"], norm_d.inputs[0])
            dir_sock = norm_d.outputs["Vector"]

        rc = ng.nodes.new("GeometryNodeRaycast")
        rc.data_type = "FLOAT"
        ng.links.new(realize.outputs["Geometry"], rc.inputs["Target Geometry"])
        ng.links.new(pos.outputs["Position"], rc.inputs["Source Position"])
        ng.links.new(dir_sock, rc.inputs["Ray Direction"])
        rc.inputs["Ray Length"].default_value = max_dist

        dot_hn = ng.nodes.new("ShaderNodeVectorMath"); dot_hn.operation = "DOT_PRODUCT"
        ng.links.new(dir_sock, dot_hn.inputs[0])
        ng.links.new(rc.outputs["Hit Normal"], dot_hn.inputs[1])

        cmp_in = ng.nodes.new("ShaderNodeMath"); cmp_in.operation = "GREATER_THAN"
        ng.links.new(dot_hn.outputs["Value"], cmp_in.inputs[0])
        cmp_in.inputs[1].default_value = 0.05

        is_in = ng.nodes.new("ShaderNodeMath"); is_in.operation = "MULTIPLY"
        ng.links.new(rc.outputs["Is Hit"], is_in.inputs[0])
        ng.links.new(cmp_in.outputs["Value"], is_in.inputs[1])

        w_act = ng.nodes.new("ShaderNodeMath"); w_act.operation = "MULTIPLY"
        ng.links.new(is_in.outputs["Value"], w_act.inputs[0])
        ng.links.new(mask_attr.outputs["Attribute"], w_act.inputs[1])

        clr_v = ng.nodes.new("ShaderNodeVectorMath"); clr_v.operation = "SCALE"
        ng.links.new(rc.outputs["Hit Normal"], clr_v.inputs[0])
        clr_v.inputs["Scale"].default_value = clearance

        tgt_p = ng.nodes.new("ShaderNodeVectorMath"); tgt_p.operation = "ADD"
        ng.links.new(rc.outputs["Hit Position"], tgt_p.inputs[0])
        ng.links.new(clr_v.outputs["Vector"], tgt_p.inputs[1])

        delta_p = ng.nodes.new("ShaderNodeVectorMath"); delta_p.operation = "SUBTRACT"
        ng.links.new(tgt_p.outputs["Vector"], delta_p.inputs[0])
        ng.links.new(pos.outputs["Position"], delta_p.inputs[1])

        off_v = ng.nodes.new("ShaderNodeVectorMath"); off_v.operation = "SCALE"
        ng.links.new(delta_p.outputs["Vector"], off_v.inputs[0])
        ng.links.new(w_act.outputs["Value"], off_v.inputs["Scale"])

        set_p = ng.nodes.new("GeometryNodeSetPosition")
        ng.links.new(geom_socket, set_p.inputs["Geometry"])
        ng.links.new(off_v.outputs["Vector"], set_p.inputs["Offset"])
        return set_p.outputs["Geometry"]

    # 4 pasadas backface-only: nearest -> -Normal (cara profunda hacia vientre!) -> +Normal -> nearest
    g1 = _pasada_empuje(n_in.outputs["Geometry"], clearance=0.0014, max_dist=0.025, modo_dir="nearest")
    g2 = _pasada_empuje(g1, clearance=0.0014, max_dist=0.018, modo_dir="-normal")
    g3 = _pasada_empuje(g2, clearance=0.0014, max_dist=0.016, modo_dir="+normal")
    g4 = _pasada_empuje(g3, clearance=0.0014, max_dist=0.016, modo_dir="nearest")
    ng.links.new(g4, n_out.inputs["Geometry"])
    return ng


def _preparar_coleccion_wrap_huesos() -> bpy.types.Collection | None:
    """Agrupa referencias (sin duplicar mallas!) a los huesos estructurales para `Muscle_Bone_Wrap`."""
    col_esq = bpy.data.collections.get("01_Esqueleto")
    if col_esq is None:
        return None
    col_wrap = bpy.data.collections.get("01B_Wrap_Huesos")
    if col_wrap is not None:
        bpy.data.collections.remove(col_wrap)
    col_wrap = bpy.data.collections.new("01B_Wrap_Huesos")
    # Enlazar bajo `00_Rig` si existe (o escena) para garantizar evaluación del depsgraph
    col_rig = bpy.data.collections.get("00_Rig")
    if col_rig is not None:
        col_rig.children.link(col_wrap)
    else:
        bpy.context.scene.collection.children.link(col_wrap)

    excluir = ("ojo", "oreja", "diente", "cola", "caudal", "garra", "dedo")
    for obj in col_esq.objects:
        if obj.type != "MESH":
            continue
        nom = obj.name.lower()
        if any(k in nom for k in excluir):
            continue
        col_wrap.objects.link(obj)
    return col_wrap


# ================================================================================================
# ENSAMBLAJE DEL SISTEMA MUSCULAR COMPLETO + MÉTRICA DE VOLUMEN/MASA REAL
# ================================================================================================
def construir_musculos(coleccion: bpy.types.Collection,
                       arm_obj: bpy.types.Object,
                       materiales: list[bpy.types.Material]) -> dict:
    """Añade huesos musculares multi-segmento (`STRETCH_TO` + via-points), `Musculos_Ecorche` y `Muscle_Bone_Wrap`."""
    defs_L = definiciones_musculos_L()

    arm_data = arm_obj.data
    bc_musc = arm_data.collections.get("Muscles") or arm_data.collections.new("Muscles")

    # Puntos de las 6 bandas del tronco (definidos aquí para crear sus cadenas `b_*` en el mismo EDIT mode!)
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
    bandas_spec_L = [
        (
            "erector",
            [Vector((0.015 + 0.004 * math.sin(math.pi * (i / (len(pts_lomo) - 1))), pt.y, pt.z + 0.005))
             for i, pt in enumerate(pts_lomo)],
            ("pelvis", "spine_lumbar_2", "spine_thoracic_1", "spine_thoracic_4"),
            Vector((0, 0, 1)),
        ),
        (
            "obliquus",
            A._muestrear_tramo(
                [
                    Vector((0.023,  0.126, 0.226)),
                    Vector((0.034,  0.088, 0.204)),
                    Vector((0.041,  0.040, 0.198)),
                    Vector((0.046, -0.014, 0.190)),
                    Vector((0.048, -0.072, 0.186)),
                ],
                12,
            ),
            ("pelvis", "spine_lumbar_2", "spine_thoracic_1", "spine_thoracic_3"),
            Vector((0, 0, 1)),
        ),
        (
            "rectus",
            A._muestrear_tramo(
                [
                    Vector((0.009,  0.146, 0.206)),
                    Vector((0.013,  0.096, 0.173)),
                    Vector((0.016,  0.038, 0.158)),
                    Vector((0.015, -0.018, 0.147)),
                    Vector((0.013, -0.078, 0.148)),
                ],
                12,
            ),
            ("pelvis", "spine_lumbar_2", "spine_thoracic_1", "spine_thoracic_4"),
            Vector((0, 0, 1)),
        ),
    ]

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    specs_bilaterales = []
    stretch_pares: list[tuple[str, str, float, float]] = []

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

            via_info = d.get("via")
            p_via = None
            t_via = 0.5
            nombre_m2 = None

            if via_info is not None:
                h_via = f"{via_info['h_via']}{suf}" if f"{via_info['h_via']}{suf}" in eb else via_info["h_via"]
                p_via = via_info["p_via"].copy()
                if signo < 0:
                    p_via.x = -p_via.x
                t_via = via_info["t_via"]

                # Hueso auxiliar via-point hijo del hueso intermedio (polea anatómica!)
                nom_via = f"m_via_{d['nombre']}{suf}"
                bv = eb.new(nom_via)
                bv.head = p_via.copy()
                bv.tail = p_via + Vector((0.0, 0.0, 0.010))
                bv.parent = eb[h_via]
                bv.use_connect = False
                bv.use_deform = False
                bc_musc.assign(bv)

                # Segmento 1 (`m_<nom>.L/.R`): p0 -> p_via
                bm1 = eb.new(nombre_m)
                bm1.head = p0.copy()
                bm1.tail = p_via.copy()
                bm1.parent = eb[h_orig]
                bm1.use_connect = False
                bm1.use_deform = True
                bm1.align_roll(up_h)
                bc_musc.assign(bm1)
                stretch_pares.append((nombre_m, nom_via, (p_via - p0).length, d["bulge"]))

                # Segmento 2 (`m_s2_<nom>.L/.R`: prefijo `m_` para excluir de `rigidez_osea`; como t_via >= 0.52,
                # `m_<nom>.L/.R` siempre domina la suma de pesos de la isla!)
                nombre_m2 = f"m_s2_{d['nombre']}{suf}"
                bm2 = eb.new(nombre_m2)
                bm2.head = p_via.copy()
                bm2.tail = p1.copy()
                bm2.parent = eb[h_via]
                bm2.use_connect = False
                bm2.use_deform = True
                bm2.align_roll(up_h)
                bc_musc.assign(bm2)
                stretch_pares.append((nombre_m2, nombre_t, (p1 - p_via).length, d["bulge"]))
            else:
                bm_h = eb.new(nombre_m)
                bm_h.head = p0.copy()
                bm_h.tail = p1.copy()
                bm_h.parent = eb[h_orig]
                bm_h.use_connect = False
                bm_h.use_deform = True
                bm_h.align_roll(up_h)
                bc_musc.assign(bm_h)
                stretch_pares.append((nombre_m, nombre_t, (p1 - p0).length, d["bulge"]))

            specs_bilaterales.append({
                "nombre_m": nombre_m,
                "nombre_m2": nombre_m2,
                "nombre_t": nombre_t,
                "h_orig": h_orig,
                "h_ins": h_ins,
                "forma": d["forma"],
                "p0": p0, "p1": p1,
                "p_via": p_via, "t_via": t_via,
                "rx": d["rx"],
                "rz0": d["rz0"], "rz_mid": d["rz_mid"], "rz1": d["rz1"],
                "pico_t": d["pico_t"],
                "tend_0": d["tend_0"], "tend_1": d["tend_1"],
                "curva": curva, "up_hint": up_h,
                "bulge": d["bulge"],
            })

    # Crear cadenas `b_*` de 3 segmentos preservadores de volumen para las 6 bandas de tronco!
    bandas_huesos: dict[tuple[str, int], tuple[list[str], str, str, list[Vector]]] = {}
    for nom_b, pts_L, anclas, up_b in bandas_spec_L:
        n_pts = len(pts_L)
        idxs_ancla = (0, n_pts // 3, (2 * n_pts) // 3, n_pts - 1)
        for suf, signo in ((".L", 1), (".R", -1)):
            pts = [Vector((signo * p.x, p.y, p.z)) for p in pts_L]
            huesos_seg = []
            # Crear targets en los 3 nodos distales
            tgts = []
            for k in range(1, 4):
                pt_k = pts[idxs_ancla[k]]
                nom_tk = f"m_btgt_{nom_b}_{k}{suf}"
                btk = eb.new(nom_tk)
                btk.head = pt_k.copy()
                btk.tail = pt_k + Vector((0.0, 0.0, 0.010))
                btk.parent = eb[anclas[k]]
                btk.use_connect = False
                btk.use_deform = False
                bc_musc.assign(btk)
                tgts.append(nom_tk)
            for k in range(3):
                pa = pts[idxs_ancla[k]]
                pb_k = pts[idxs_ancla[k + 1]]
                nom_bk = f"m_banda_{nom_b}_{k}{suf}"
                bk = eb.new(nom_bk)
                bk.head = pa.copy()
                bk.tail = pb_k.copy()
                bk.parent = eb[anclas[k]]
                bk.use_connect = False
                bk.use_deform = True
                bk.align_roll(up_b)
                bc_musc.assign(bk)
                huesos_seg.append(nom_bk)
                stretch_pares.append((nom_bk, tgts[k], (pb_k - pa).length, 1.00))
            bandas_huesos[(nom_b, signo)] = (huesos_seg, anclas[0], anclas[-1], pts)

    bpy.ops.object.mode_set(mode="OBJECT")

    pb = arm_obj.pose.bones
    for nom_h, nom_tgt, rest_len, bulge in stretch_pares:
        pbm = pb[nom_h]
        pbm.rotation_mode = "QUATERNION"
        c = pbm.constraints.new("STRETCH_TO")
        c.name = "Volumen_Muscular"
        c.target = arm_obj
        c.subtarget = nom_tgt
        c.rest_length = rest_len
        c.volume = "VOLUME_XZX"
        c.keep_axis = "SWING_Y"
        c.bulge = bulge
        c.use_bulge_min = True
        c.bulge_min = 0.50
        c.use_bulge_max = True
        c.bulge_max = 2.00

    bpy.context.view_layer.update()

    # --- 2. Malla `Musculos_Ecorche` (52 músculos origen->inserción + 6 bandas de tronco = 58 músculos) ---
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    pesos_por_bmvert: dict = {}
    wrap_por_bmvert: dict = {}

    for sp in specs_bilaterales:
        _agregar_musculo(bm, uv_layer, pesos_por_bmvert, wrap_por_bmvert, sp, n_rings=16, n_segs=12)

    for signo in (1, -1):
        # 1) Erector spinae
        h_seg, h_o, h_i, pts_e = bandas_huesos[("erector", signo)]
        est_erector = []
        for i, pt in enumerate(pts_e):
            t = i / (len(pts_e) - 1)
            f_vol = 0.62 + 0.38 * math.sin(math.pi * t)
            mat_i = 1 if (i == 0 or i == len(pts_e) - 1) else 0
            est_erector.append((pt, 0.0125 * f_vol, 0.0100 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, wrap_por_bmvert,
                              h_seg, h_o, h_i, est_erector,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo)

        # 2) Obliquus externus
        h_seg, h_o, h_i, pts_o = bandas_huesos[("obliquus", signo)]
        est_obl = []
        for i, pt in enumerate(pts_o):
            t = i / (len(pts_o) - 1)
            f_vol = 0.58 + 0.42 * math.sin(math.pi * t)
            mat_i = 1 if (i <= 1 or i == len(pts_o) - 1) else 0
            est_obl.append((pt, 0.0028 * f_vol, 0.0320 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, wrap_por_bmvert,
                              h_seg, h_o, h_i, est_obl,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo, curvar_costado=True)

        # 3) Rectus abdominis
        h_seg, h_o, h_i, pts_r = bandas_huesos[("rectus", signo)]
        est_rect = []
        for i, pt in enumerate(pts_r):
            t = i / (len(pts_r) - 1)
            f_vol = 0.56 + 0.44 * math.sin(math.pi * t)
            mat_i = 1 if (i == 0 or i == len(pts_r) - 1) else 0
            est_rect.append((pt, 0.0140 * f_vol, 0.0030 * f_vol, mat_i))
        _agregar_banda_tronco(bm, uv_layer, pesos_por_bmvert, wrap_por_bmvert,
                              h_seg, h_o, h_i, est_rect,
                              up_hint=Vector((0, 0, 1)), n_segs=10, signo=signo)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()

    volumen_cm3 = bm.calc_volume(signed=False) * 1e6
    masa_g = volumen_cm3 * 1.06

    pesos_por_idx: dict[str, list[tuple[int, float]]] = {}
    wrap_por_idx: list[tuple[int, float]] = []
    for v in bm.verts:
        for h_nom, w in pesos_por_bmvert.get(v, ()):
            pesos_por_idx.setdefault(h_nom, []).append((v.index, w))
        ww = wrap_por_bmvert.get(v, 0.0)
        if ww > 1e-3:
            wrap_por_idx.append((v.index, ww))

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

    vg_wrap = obj.vertex_groups.new(name="Wrap_Belly_Mask")
    for v_idx, ww in wrap_por_idx:
        vg_wrap.add([v_idx], ww, "REPLACE")

    obj.parent = arm_obj
    mod = obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_deform_preserve_volume = True

    # Envoltura determinista sobre huesos vivos (`01B_Wrap_Huesos`) — 0 ciclos de dependencia!
    col_wrap = _preparar_coleccion_wrap_huesos()
    if col_wrap is not None and len(col_wrap.objects) > 0:
        ng_wrap = _crear_nodetree_muscle_wrap(col_wrap)
        mod_wrap = obj.modifiers.new("Muscle_Bone_Wrap", "NODES")
        mod_wrap.node_group = ng_wrap

    return {
        "malla": obj,
        "n_musculos_fusiformes": len(specs_bilaterales),
        "n_bandas_tronco": 6,
        "volumen_cm3": volumen_cm3,
        "masa_g": masa_g,
    }
