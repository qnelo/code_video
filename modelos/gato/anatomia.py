"""Anatomía métrica refinada de un gato doméstico adulto (Felis catus).

Escala real 1:1 en metros:
- Frente: -Y (hocico hacia -Y, cola hacia +Y)
- Arriba: +Z (suelo / plantas de las patas en Z = 0.0)
- Lados:  +X izquierda (.L), -X derecha (.R)

Iteración 2: proporciones craneales más estilizadas (triángulo felino equilibrado, sin pómulos
inflados), ojos más juntos y asentados en órbitas profundas con mirada binocular natural,
hocico/trufa/mentón definidos y extremidades atléticas.
"""
from mathutils import Vector

# Dimensiones generales de referencia
LARGO_CUERPO = 0.44       # nariz a base de cola (~44 cm)
ALTURA_CRUZ = 0.260       # altura a los hombros (~26 cm)
ALTURA_GRUPA = 0.268      # cadera levemente más alta que la cruz (~26.8 cm)
LARGO_COLA = 0.29         # ~66 % del largo corporal

# --- Columna vertebral y pelvis (plano medio X = 0) ---------------------------------------------
COLUMNA = {
    "pelvis_base":      Vector((0.0,  0.148, 0.242)),
    "pelvis":           Vector((0.0,  0.114, 0.238)),
    "lumbar_1":         Vector((0.0,  0.064, 0.238)),
    "lumbar_2":         Vector((0.0,  0.010, 0.235)),
    "thoracic_1":       Vector((0.0, -0.044, 0.232)),
    "thoracic_2":       Vector((0.0, -0.094, 0.232)),
    "chest":            Vector((0.0, -0.140, 0.238)),
}

# --- Cuello y cabeza (plano medio X = 0) --------------------------------------------------------
CUELLO_CABEZA = {
    "neck_1":           Vector((0.0, -0.140, 0.238)),
    "neck_2":           Vector((0.0, -0.165, 0.260)),
    "neck_3":           Vector((0.0, -0.185, 0.283)),
    "occiput":          Vector((0.0, -0.200, 0.303)),  # pivote cabeza
    "head_center":      Vector((0.0, -0.228, 0.308)),  # centro del cráneo
    "head_tip":         Vector((0.0, -0.278, 0.293)),  # punta del hocico
    "nose_tip":         Vector((0.0, -0.281, 0.294)),  # trufa (rhinarium)
    "jaw_pivot":        Vector((0.0, -0.220, 0.288)),  # articulación mandibular
    "jaw_tip":          Vector((0.0, -0.268, 0.274)),  # mentón compacto
    "tongue_root":      Vector((0.0, -0.232, 0.282)),
    "tongue_mid":       Vector((0.0, -0.250, 0.279)),
    "tongue_tip":       Vector((0.0, -0.264, 0.277)),
}

# --- Ojos y orejas (lado izquierdo +X; lado derecho es espejo -X) -------------------------------
# Ojos más juntos (3.4 cm entre centros), más profundos en órbita (-0.2515) y leve divergencia (8.5°)
OJO_L = {
    "center":           Vector((0.0172, -0.2515, 0.310)),
    "radius":           0.0103,  # ~20.6 mm: proporcionado al cráneo, no saltón
    "yaw_out_deg":      8.5,     # visión binocular felina natural
    "pitch_deg":        -2.5,
}

OREJA_L = {
    "base":             Vector((0.023, -0.220, 0.343)),
    "mid":              Vector((0.032, -0.223, 0.371)),
    "tip":              Vector((0.038, -0.226, 0.396)),  # triángulo elegante proporcionado al cráneo
}

# --- Extremidad delantera izquierda (+X; derecha es espejo -X) ----------------------------------
PATA_DEL_L = {
    "scapula_top":      Vector((0.024, -0.088, 0.254)),
    "shoulder":         Vector((0.037, -0.136, 0.192)),
    "elbow":            Vector((0.034, -0.100, 0.130)),
    "carpus":           Vector((0.030, -0.124, 0.044)),
    "paw_ball":         Vector((0.030, -0.138, 0.014)),
    "toe_tip":          Vector((0.030, -0.163, 0.008)),
    "pole_elbow":       Vector((0.035, -0.005, 0.130)),
}

# --- Extremidad trasera izquierda (+X; derecha es espejo -X) ------------------------------------
PATA_TRAS_L = {
    "hip":              Vector((0.037,  0.116, 0.222)),
    "knee":             Vector((0.040,  0.072, 0.154)),
    "hock":             Vector((0.033,  0.138, 0.076)),
    "paw_ball":         Vector((0.032,  0.132, 0.014)),
    "toe_tip":          Vector((0.032,  0.106, 0.008)),
    "pole_knee":        Vector((0.043, -0.015, 0.156)),
}

# --- Cola (10 segmentos, caída natural más suave y orgánica) ------------------------------------
COLA_PUNTOS = [
    Vector((0.0, 0.148, 0.242)),
    Vector((0.0, 0.178, 0.237)),
    Vector((0.0, 0.207, 0.227)),
    Vector((0.0, 0.235, 0.213)),
    Vector((0.0, 0.262, 0.197)),
    Vector((0.0, 0.289, 0.181)),
    Vector((0.0, 0.317, 0.167)),
    Vector((0.0, 0.346, 0.158)),
    Vector((0.0, 0.376, 0.155)),
    Vector((0.0, 0.406, 0.158)),
    Vector((0.0, 0.435, 0.167)),
]

COLA_RADIOS = [0.020, 0.0178, 0.0165, 0.0155, 0.0145, 0.0138, 0.0130, 0.0120, 0.0108, 0.0092, 0.0066]


def espejo_x(v: Vector) -> Vector:
    """Devuelve el punto reflejado respecto al plano sagital X = 0."""
    return Vector((-v.x, v.y, v.z))


def lado(d: dict, signo: int) -> dict:
    """Devuelve un diccionario de puntos para el lado izquierdo (signo=+1) o derecho (signo=-1)."""
    if signo >= 0:
        return {k: (v.copy() if isinstance(v, Vector) else v) for k, v in d.items()}
    return {k: (espejo_x(v) if isinstance(v, Vector) else v) for k, v in d.items()}
