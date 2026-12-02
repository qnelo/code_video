"""Anatomía métrica de un gato doméstico adulto (Felis catus, ~4,5 kg).

Escala real 1:1 en metros:
- Frente: -Y (hocico hacia -Y, cola hacia +Y)
- Arriba: +Z (suelo / plantas de las patas en Z = 0.0)
- Lados:  +X izquierda (.L), -X derecha (.R)

Espacio de referencia: las regiones afinadas a mano en `malla`, `pesos`, `pelo` y `materiales`
(máscaras de cara, nariz, boca, orejas, patrón del manto) están escritas con las coordenadas del
gato v1. `ref(p)` lleva un punto en reposo del gato actual a ese espacio y `cab()` lleva un punto de
la cabeza v1 a la cabeza actual, así esas regiones siguen valiendo al cambiar las proporciones.
"""
from mathutils import Vector

# --- Cabeza: transformación del espacio v1 al actual --------------------------------------------
CAB_ORIGEN_REF = Vector((0.0, -0.200, 0.303))   # occipucio del gato v1
CAB_ORIGEN = Vector((0.0, -0.208, 0.280))       # occipucio actual: el cuello arranca bajo (C7 a la
                                                # altura del hombro) y sube a ~60°
CAB_ESCALA = Vector((1.04, 1.07, 1.05))         # escala por eje (ancho, largo, alto)
HOCICO_Y_REF = -0.2515                          # delante de los ojos se comprime el hocico...
HOCICO_K = 0.75                                 # ...para que ojo-trufa sea ~30 % de la cabeza


def _v(x, y=None, z=None) -> Vector:
    return Vector(x) if y is None else Vector((x, y, z))


def cab(x, y=None, z=None) -> Vector:
    """Lleva un punto de la cabeza v1 a la cabeza actual."""
    q = _v(x, y, z)
    if q.y < HOCICO_Y_REF:
        q.y = HOCICO_Y_REF + (q.y - HOCICO_Y_REF) * HOCICO_K
    d = q - CAB_ORIGEN_REF
    return CAB_ORIGEN + Vector((d.x * CAB_ESCALA.x, d.y * CAB_ESCALA.y, d.z * CAB_ESCALA.z))


def cab_inv(p: Vector) -> Vector:
    """Inversa de `cab()`: lleva un punto de la cabeza actual al espacio v1."""
    d = p - CAB_ORIGEN
    q = CAB_ORIGEN_REF + Vector((d.x / CAB_ESCALA.x, d.y / CAB_ESCALA.y, d.z / CAB_ESCALA.z))
    if q.y < HOCICO_Y_REF:
        q.y = HOCICO_Y_REF + (q.y - HOCICO_Y_REF) / HOCICO_K
    return q


def cab_dir(d: Vector) -> Vector:
    """Dirección v1 llevada a la cabeza actual (normalizada)."""
    return Vector((d.x * CAB_ESCALA.x, d.y * CAB_ESCALA.y, d.z * CAB_ESCALA.z)).normalized()


# --- Cuerpo: correspondencia en Y (actual -> v1), tramos lineales ------------------------------
# Pares (y_actual, y_v1): base de la cola, cadera, hombro. Fuera de los extremos, pendiente 1.
CUERPO_Y = [(-0.155, -0.136), (0.135, 0.116), (0.168, 0.148)]


def _cuerpo_y_ref(y: float) -> float:
    pares = CUERPO_Y
    if y <= pares[0][0]:
        return pares[0][1] + (y - pares[0][0])
    if y >= pares[-1][0]:
        return pares[-1][1] + (y - pares[-1][0])
    for (a0, b0), (a1, b1) in zip(pares, pares[1:]):
        if y <= a1:
            return b0 + (y - a0) * (b1 - b0) / (a1 - a0)
    return y


# --- Columna vertebral y pelvis (plano medio X = 0) ---------------------------------------------
# Lumbar levemente arqueada; la torácica baja hacia adelante (máximo en T12-T13) hasta C7, que
# queda a la altura de la articulación del hombro (Macpherson & Ye 1998).
COLUMNA = {
    "pelvis":           Vector((0.0,  0.150, 0.248)),
    "lumbar_1":         Vector((0.0,  0.098, 0.252)),
    "lumbar_2":         Vector((0.0,  0.045, 0.250)),
    "thoracic_1":       Vector((0.0, -0.008, 0.242)),
    "thoracic_2":       Vector((0.0, -0.062, 0.232)),
    "chest":            Vector((0.0, -0.115, 0.220)),
}

# --- Cuello y cabeza (plano medio X = 0) --------------------------------------------------------
CUELLO_CABEZA = {
    "neck_1":           Vector((0.0, -0.163, 0.200)),   # C7
    "neck_2":           Vector((0.0, -0.180, 0.228)),
    "neck_3":           Vector((0.0, -0.196, 0.255)),
    "occiput":          cab(0.0, -0.200, 0.303),   # pivote cabeza
    "head_center":      cab(0.0, -0.228, 0.308),   # centro del cráneo
    "head_tip":         cab(0.0, -0.278, 0.293),   # punta del hocico
    "nose_tip":         cab(0.0, -0.281, 0.294),   # trufa (rhinarium)
    "jaw_pivot":        cab(0.0, -0.220, 0.288),   # articulación mandibular
    "jaw_tip":          cab(0.0, -0.268, 0.274),   # mentón
    "tongue_root":      cab(0.0, -0.246, 0.2795),  # lengua apoyada sobre el piso de la boca, que
    "tongue_mid":       cab(0.0, -0.258, 0.2768),  # sube hacia la garganta
    "tongue_tip":       cab(0.0, -0.270, 0.2752),
}

# Zona de transición cuello -> cabeza para `ref()`: de C7 (t=0) al occipucio (t=1)
_CUELLO_T = (0.55, 0.95)

# --- Ojos y orejas (lado izquierdo +X; lado derecho es espejo -X) -------------------------------
OJO_REF = Vector((0.0172, -0.2515, 0.310))
OJO_L = {
    "center":           cab(OJO_REF),
    "radius":           0.0103,
    "yaw_out_deg":      8.5,     # visión binocular felina
    "pitch_deg":        -2.5,
}

# Oreja en el espacio v1 (las máscaras de la concha la usan así) y en el actual
# Base ancha en el costado del cráneo, eje abierto ~28° hacia afuera y punta redondeada
# (Feline Grimace Scale: puntas ~2,8 veces más separadas que las bases internas).
OREJA_REF = {
    "base":             Vector((0.031, -0.2235, 0.3355)),
    "mid":              Vector((0.040, -0.2255, 0.355)),
    "tip":              Vector((0.0475, -0.2275, 0.374)),
}
OREJA_ANCHO = (0.0175, 0.0150)  # semiejes de la base (lateral, adelante), espacio v1
OREJA_L = {k: cab(v) for k, v in OREJA_REF.items()}

# --- Extremidad delantera izquierda (+X; derecha es espejo -X) ----------------------------------
# Escápula 75 mm a ~22° de la vertical, húmero 102, radio 93, metacarpo 35 (Prilutsky, Mutlu 2025).
# Codo a la mitad de la cruz (~13 cm), pegado a las costillas, y antebrazo casi vertical.
PATA_DEL_L = {
    "scapula_top":      Vector((0.018, -0.127, 0.261)),
    "shoulder":         Vector((0.032, -0.155, 0.193)),
    "elbow":            Vector((0.029, -0.0718, 0.134)),
    "carpus":           Vector((0.025, -0.099, 0.045)),
    "paw_ball":         Vector((0.024, -0.112, 0.012)),
    "toe_tip":          Vector((0.024, -0.134, 0.008)),
    "pole_elbow":       Vector((0.029,  0.050, 0.134)),
}

# --- Extremidad trasera izquierda (+X; derecha es espejo -X) ------------------------------------
# Fémur 105 mm, tibia 115, tarso+metatarso 72, dedos 28: pata agachada en paralelogramo, rodilla
# 5 cm delante de la cadera (~102°), corvejón a 8 cm (~107°) y talón 1,8 cm detrás.
PATA_TRAS_L = {
    "hip":              Vector((0.026,  0.135, 0.245)),
    "knee":             Vector((0.036,  0.085, 0.153)),
    "hock":             Vector((0.031,  0.1725, 0.078)),
    "heel":             Vector((0.031,  0.190, 0.084)),
    "paw_ball":         Vector((0.029,  0.144, 0.012)),
    "toe_tip":          Vector((0.029,  0.116, 0.008)),
    "pole_knee":        Vector((0.042, -0.080, 0.155)),
}

# --- Cola (10 segmentos, ~0,30 m): cae en arco suave y la punta se recoge hacia arriba ----------
def _cola():
    import math
    largos = [0.033, 0.033, 0.032, 0.031, 0.030, 0.030, 0.029, 0.028, 0.027, 0.026]
    angulos = [-8, -15, -24, -30, -32, -30, -24, -15, -5, 5]   # grados sobre la horizontal
    pts = [Vector((0.0, 0.168, 0.249))]
    for l, a in zip(largos, angulos):
        r = math.radians(a)
        pts.append(pts[-1] + Vector((0.0, l * math.cos(r), l * math.sin(r))))
    return pts


COLA_PUNTOS = _cola()
# Radio de la malla sin pelo: casi sin ahusar y punta roma (el pelo de 25 mm da el volumen)
COLA_RADIOS = [0.016, 0.0125, 0.0108, 0.0098, 0.0092, 0.0087, 0.0082, 0.0078, 0.0074, 0.0070, 0.0066]


def ref(p: Vector) -> Vector:
    """Lleva un punto en reposo del gato actual al espacio de referencia v1.

    En la cabeza usa `cab_inv`; en el cuerpo, la correspondencia en Y por tramos. En el cuello
    mezcla ambas según la posición entre C7 y el occipucio.
    """
    q_cuerpo = Vector((p.x, _cuerpo_y_ref(p.y), p.z))
    c7 = CUELLO_CABEZA["neck_1"]
    eje = CUELLO_CABEZA["occiput"] - c7
    t = (p - c7).dot(eje) / eje.length_squared
    t0, t1 = _CUELLO_T
    w = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
    w = w * w * (3.0 - 2.0 * w)
    if w <= 0.0:
        return q_cuerpo
    q_cab = cab_inv(p)
    return q_cuerpo.lerp(q_cab, w) if w < 1.0 else q_cab


def espejo_x(v: Vector) -> Vector:
    """Devuelve el punto reflejado respecto al plano sagital X = 0."""
    return Vector((-v.x, v.y, v.z))


def lado(d: dict, signo: int) -> dict:
    """Devuelve un diccionario de puntos para el lado izquierdo (signo=+1) o derecho (signo=-1)."""
    if signo >= 0:
        return {k: (v.copy() if isinstance(v, Vector) else v) for k, v in d.items()}
    return {k: (espejo_x(v) if isinstance(v, Vector) else v) for k, v in d.items()}


def _suave(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def franja(p: Vector) -> float:
    """Coordenada que siguen las rayas del manto, en unidades del eje Y v1.

    En el tronco es la Y v1 (rayas caballa perpendiculares al lomo), en las patas avanza hacia abajo
    (pulseras) y en la cola sigue el largo de arco (anillos).
    """
    q = ref(p)
    # Cola: largo de arco desde la base, si el punto cae sobre la cadena de la cola
    mejor_d, s_cola, acum = 1e9, 0.0, 0.0
    for a, b in zip(COLA_PUNTOS, COLA_PUNTOS[1:]):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        d = (p - (a + ab * t)).length
        if d < mejor_d:
            mejor_d, s_cola = d, acum + ab.length * t
        acum += ab.length
    if mejor_d < 0.03 and s_cola > 0.0:
        w = _suave(0.0, 0.02, s_cola)
        return q.y + (_cuerpo_y_ref(COLA_PUNTOS[0].y) + s_cola - q.y) * w
    # Patas: bajo el pecho y el vientre la coordenada pasa a correr a lo largo de la pata
    w = _suave(0.150, 0.118, q.z)
    if w <= 0.0:
        return q.y
    centro = -0.10 if q.y < -0.01 else 0.125
    return q.y + (centro + (0.150 - q.z) - q.y) * w
