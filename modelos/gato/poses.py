"""Biblioteca de poses y ciclos de movimiento biomecánicos para `Rig_Gato`.

Cada pose parte desde `reposo(arm)` para ser 100 % determinista y libre de estado acumulado.
Los ciclos (`caminar`, `correr`, `saltar`, `expresiones`) siguen biomecánica felina real:
- Escápulas deslizantes en caminata, acecho y aterrizaje.
- Columna vertebral actuando como resorte en galope rotatorio y salto.
- Patas digitígradas con control independiente del corvejón (sentado, esfinge, carga de salto).
- Cola de 10 segmentos sin ciclos, orejas tipo radar / airplane, párpados geométricos reales,
  pupila vertical-a-redonda y garras retráctiles.
"""
import math
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

from . import anatomia as A

# Formas de cola predefinidas (10 direcciones en espacio del armature: +Y atrás, +Z arriba)
COLAS = {
    "relajada": [
        (0.0, 0.98, -0.15), (0.0, 0.95, -0.30), (0.0, 0.90, -0.42), (0.0, 0.88, -0.45),
        (0.0, 0.90, -0.40), (0.0, 0.95, -0.28), (0.0, 0.99, -0.10), (0.0, 0.98,  0.12),
        (0.0, 0.94,  0.30), (0.0, 0.88,  0.42),
    ],
    "arriba": [
        (0.0, 0.55, 0.83), (0.0, 0.25, 0.96), (0.0, 0.10, 0.99), (0.0, 0.04, 1.00),
        (0.0, 0.02, 1.00), (0.0, 0.00, 1.00), (0.0, -0.08, 0.99), (0.0, -0.28, 0.96),
        (0.0, -0.52, 0.85), (0.0, -0.72, 0.69),
    ],
    "atras": [
        (0.0, 0.99,  0.08), (0.0, 1.00,  0.04), (0.0, 1.00,  0.02), (0.0, 1.00,  0.00),
        (0.0, 1.00,  0.02), (0.0, 0.99,  0.06), (0.0, 0.98,  0.12), (0.0, 0.96,  0.20),
        (0.0, 0.93,  0.28), (0.0, 0.90,  0.36),
    ],
    "acecho": [
        (0.0, 0.88, -0.46), (0.0, 0.92, -0.38), (0.0, 0.96, -0.25), (0.0, 0.99, -0.10),
        (0.0, 1.00,  0.00), (0.05, 0.99, 0.05), (0.14, 0.98, 0.10), (0.25, 0.95, 0.15),
        (0.32, 0.92, 0.20), (0.35, 0.90, 0.25),
    ],
    "erizada": [
        (0.0, 0.30,  0.95), (0.0, 0.15,  0.98), (0.0, 0.35,  0.93), (0.0, 0.65,  0.76),
        (0.0, 0.88,  0.46), (0.0, 0.98,  0.05), (0.0, 0.92, -0.38), (0.0, 0.78, -0.62),
        (0.0, 0.62, -0.78), (0.0, 0.45, -0.89),
    ],
    "enroscada_L": [
        (0.15, 0.70, -0.68), (0.35, 0.75, -0.55), (0.65, 0.68, -0.30), (0.90, 0.40, -0.05),
        (0.98, -0.10, 0.0), (0.85, -0.52, 0.0), (0.60, -0.80, 0.0), (0.32, -0.94, 0.0),
        (0.05, -0.99, 0.0), (-0.20, -0.98, 0.0),
    ],
    "enroscada_R": [
        (-0.15, 0.70, -0.68), (-0.35, 0.75, -0.55), (-0.65, 0.68, -0.30), (-0.90, 0.40, -0.05),
        (-0.98, -0.10, 0.0), (-0.85, -0.52, 0.0), (-0.60, -0.80, 0.0), (-0.32, -0.94, 0.0),
        (-0.05, -0.99, 0.0), (0.20, -0.98, 0.0),
    ],
}

PROPS_ANIMABLES = (
    "ik_front_L", "ik_front_R", "ik_back_L", "ik_back_R",
    "eye_track_influence", "head_look_influence",
    "blink_L", "blink_R", "squint_L", "squint_R", "wide_eyes",
    "pupil_dilation", "snarl_hiss", "whiskers_mood",
    "erizado", "tail_puff",
    "claws_front_L", "claws_front_R", "claws_back_L", "claws_back_R",
)


def reposo(arm: bpy.types.Object):
    """Restaura todos los huesos y propiedades animables a reposo (conserva tuerta y contextura)."""
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    defaults = {
        "ik_front_L": 1.0, "ik_front_R": 1.0, "ik_back_L": 1.0, "ik_back_R": 1.0,
        "eye_track_influence": 1.0, "head_look_influence": 0.0,
        "blink_L": 0.0, "blink_R": 0.0, "squint_L": 0.0, "squint_R": 0.0, "wide_eyes": 0.0,
        "pupil_dilation": 0.35, "snarl_hiss": 0.0, "whiskers_mood": 0.0,
        "erizado": 0.0, "tail_puff": 0.0,
        "claws_front_L": 0.0, "claws_front_R": 0.0, "claws_back_L": 0.0, "claws_back_R": 0.0,
    }
    for k, v in defaults.items():
        if k in arm:
            arm[k] = float(v)
    arm.update_tag()
    bpy.context.view_layer.update()


def rotar_local(arm: bpy.types.Object, hueso: str, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0):
    """Aplica rotación Euler (en grados) en el espacio local del hueso."""
    pb = arm.pose.bones[hueso]
    pb.rotation_quaternion = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_quaternion()


def rotar_armature(arm: bpy.types.Object, hueso: str, eje: str, grados: float):
    """Rota un hueso alrededor de su cabeza usando un eje del espacio del armature ('X','Y','Z')."""
    pb = arm.pose.bones[hueso]
    h = pb.head.copy()
    giro = Matrix.Rotation(math.radians(grados), 4, eje)
    pb.matrix = Matrix.Translation(h) @ giro @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def mover_a(arm: bpy.types.Object, hueso: str, pos: Vector, rot_x_deg: float = 0.0,
            rot_y_deg: float = 0.0, rot_z_deg: float = 0.0):
    """Lleva la cabeza de un hueso al punto `pos` (espacio del armature) con orientación opcional."""
    pb = arm.pose.bones[hueso]
    b = arm.data.bones[hueso]
    m_rot = b.matrix_local.to_3x3().normalized()
    if rot_x_deg or rot_y_deg or rot_z_deg:
        eul = Euler((math.radians(rot_x_deg), math.radians(rot_y_deg), math.radians(rot_z_deg)), "XYZ").to_matrix()
        m_rot = eul @ m_rot
    m = m_rot.to_4x4()
    m.translation = Vector(pos)
    pb.matrix = m
    bpy.context.view_layer.update()


def apuntar(arm: bpy.types.Object, hueso: str, direccion: Vector):
    """Orienta un hueso FK para que su eje head->tail apunte en `direccion` (espacio del armature)."""
    pb = arm.pose.bones[hueso]
    actual = (pb.tail - pb.head).normalized()
    objetivo = Vector(direccion).normalized()
    q = actual.rotation_difference(objetivo)
    pb.matrix = Matrix.Translation(pb.head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def poner_cola(arm: bpy.types.Object, estilo_o_dirs="relajada", puff: float = 0.0,
               onda_lat: float = 0.0, fase: float = 0.0):
    """Orienta los 10 segmentos de la cola con estilo predefinido u onda sinusoidal opcional."""
    dirs = COLAS[estilo_o_dirs] if isinstance(estilo_o_dirs, str) else estilo_o_dirs
    for i, d in enumerate(dirs, start=1):
        v = Vector(d)
        if onda_lat != 0.0:
            v.x += onda_lat * (i / 10.0) * math.sin(fase + i * 0.45)
        apuntar(arm, f"tail_{i:02d}", v)
    arm["tail_puff"] = float(puff)
    arm.update_tag()
    bpy.context.view_layer.update()


def poner_orejas(arm: bpy.types.Object, atras: float = 0.0, giro_l: float = 0.0, giro_r: float = 0.0):
    """Posiciona orejas independientes: `atras` (0..1 = airplane ears) y giro radar en grados."""
    for suf, signo, giro in ((".L", 1, giro_l), (".R", -1, giro_r)):
        # Abatimiento lateral/trasero (airplane ears) sobre ear_base + leve flexión en ear_mid
        pb_b = arm.pose.bones[f"ear_base{suf}"]
        # En reposo, +Y es hacia la punta; rotar en X/Z abate lateralmente hacia atrás-afuera
        rx = -52.0 * atras
        ry = giro * signo + 28.0 * atras * signo
        rz = -42.0 * atras * signo
        pb_b.rotation_quaternion = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_quaternion()
        pb_m = arm.pose.bones[f"ear_mid{suf}"]
        pb_m.rotation_quaternion = Euler((math.radians(-16.0 * atras), 0.0, 0.0), "XYZ").to_quaternion()
    bpy.context.view_layer.update()


def poner_expresion(arm: bpy.types.Object, blink: float = 0.0, squint: float = 0.0, wide: float = 0.0,
                    pupila: float = 0.35, boca: float = 0.0, bufido: float = 0.0, bigotes: float = 0.0,
                    garras_del: float = 0.0, garras_tras: float = 0.0):
    """Configura expresión facial completa: párpados, pupila, mandíbula, bufido, bigotes y garras."""
    arm["blink_L"] = float(blink)
    arm["blink_R"] = float(blink)
    arm["squint_L"] = float(squint)
    arm["squint_R"] = float(squint)
    arm["wide_eyes"] = float(wide)
    arm["pupil_dilation"] = float(pupila)
    arm["snarl_hiss"] = float(bufido)
    arm["whiskers_mood"] = float(bigotes)
    arm["claws_front_L"] = float(garras_del)
    arm["claws_front_R"] = float(garras_del)
    arm["claws_back_L"] = float(garras_tras)
    arm["claws_back_R"] = float(garras_tras)
    # Mandíbula: gira hacia abajo (abrir boca hasta ~36 grados)
    rotar_armature(arm, "jaw", "X", -36.0 * boca)
    arm.update_tag()
    bpy.context.view_layer.update()


def clave_completa(arm: bpy.types.Object, frame: int):
    """Inserta keyframes de todos los huesos del rig y propiedades custom en `frame`."""
    for pb in arm.pose.bones:
        pb.keyframe_insert("location", frame=frame)
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        pb.keyframe_insert("scale", frame=frame)
    for prop in PROPS_ANIMABLES:
        if prop in arm:
            arm.keyframe_insert(f'["{prop}"]', frame=frame)


# --- POSES BIOMECÁNICAS -------------------------------------------------------------------------

def pose_reposo(arm: bpy.types.Object):
    """De pie alerta y equilibrado en las cuatro patas."""
    reposo(arm)
    poner_cola(arm, "relajada")


def pose_esfinge(arm: bpy.types.Object, lado: int = 1, dormido: bool = True):
    """Echado en esfinge (pan): vientre en el piso, delanteras plegadas, corvejones apoyados."""
    reposo(arm)
    # Bajar el torso suavemente hasta apoyar pecho y vientre cerca del piso
    mover_a(arm, "cog", Vector((0.0, 0.02, 0.098)))
    # Ligero arco suave y natural de columna en descanso
    for h, deg in (("spine_lumbar_1", 4), ("spine_lumbar_2", 3), ("spine_thoracic_1", -3)):
        rotar_armature(arm, h, "X", deg)

    for suf, s in ((".L", 1), (".R", -1)):
        # Delanteras: patas recogidas delante y adentro bajo el pecho, muñecas bajadas al piso
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.030, -0.175, 0.014)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -58.0)
        # Traseras: pies adelante al costado y corvejones acostados atrás sobre el piso
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.056, 0.045, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -74.0)

    if dormido:
        # Cuello acostado y cabeza baja descansando, ojos cerrados
        for h, d in (("neck_1", (0, -0.92, 0.38)), ("neck_2", (0, -0.96, 0.25)),
                     ("neck_3", (0, -0.98, 0.10)), ("head", (0, -0.95, -0.32))):
            apuntar(arm, h, Vector(d))
        poner_expresion(arm, blink=1.0, pupila=0.25)
    else:
        # Esfinge alerta mirando adelante
        for h, d in (("neck_1", (0, -0.78, 0.62)), ("neck_2", (0, -0.72, 0.69)),
                     ("neck_3", (0, -0.85, 0.52)), ("head", (0, -0.99, -0.10))):
            apuntar(arm, h, Vector(d))
        poner_expresion(arm, blink=0.0, pupila=0.45)

    poner_cola(arm, "enroscada_L" if lado >= 0 else "enroscada_R")


def pose_sentado(arm: bpy.types.Object, lado: int = 1):
    """Sentado erguido: anca en el suelo, columna en J, delanteras rectas y corvejones apoyados."""
    reposo(arm)
    # Regla de mano derecha alrededor de +X (frente = -Y): rot_x NEGATIVO levanta el pecho/frente!
    mover_a(arm, "cog", Vector((0.0, 0.045, 0.145)), rot_x_deg=-44.0)
    # Suavizar la curva lumbar hacia arriba y erguir el tórax/hombros
    rotar_armature(arm, "spine_lumbar_1", "X", -6.0)
    rotar_armature(arm, "spine_lumbar_2", "X", -4.0)
    rotar_armature(arm, "spine_thoracic_1", "X", 8.0)
    rotar_armature(arm, "spine_thoracic_2", "X", 10.0)

    for suf, s in ((".L", 1), (".R", -1)):
        # Delanteras verticales y juntas delante del pecho
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.026, -0.090, 0.014)))
        # Traseras flexionadas con corvejones descansando sobre el suelo
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.052, 0.030, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -70.0)

    # Cuello vertical y cabeza nivelada mirando al horizonte
    for h, d in (("neck_1", (0, -0.40, 0.92)), ("neck_2", (0, -0.35, 0.94)),
                 ("neck_3", (0, -0.55, 0.84)), ("head", (0, -0.99, -0.08))):
        apuntar(arm, h, Vector(d))

    poner_expresion(arm, pupila=0.35)
    poner_cola(arm, "enroscada_L" if lado >= 0 else "enroscada_R")


def pose_acecho(arm: bpy.types.Object):
    """Acecho felino agachado: escápulas sobresaliendo sobre el lomo, corvejones cargados, fija en presa."""
    reposo(arm)
    # rot_x POSITIVO inclina ligeramente el pecho hacia abajo (más pegado al suelo que la cadera)
    mover_a(arm, "cog", Vector((0.0, 0.005, 0.130)), rot_x_deg=7.0)
    rotar_armature(arm, "spine_lumbar_1", "X", -5.0)
    rotar_armature(arm, "spine_thoracic_1", "X", 5.0)

    for suf, s in ((".L", 1), (".R", -1)):
        # Rasgo felino clave: las escápulas suben y rotan sobresaliendo sobre la cruz!
        pb_sc = arm.pose.bones[f"scapula{suf}"]
        pb_sc.location = Vector((0.0, 0.0, 0.016))
        rotar_armature(arm, f"scapula{suf}", "X", 14.0)
        # Delanteras cargadas adelante, traseras recogidas atrás
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.038, -0.165, 0.014)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -22.0)
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.038, 0.118, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -32.0)

    # Cuello estirado adelante, cabeza baja y fija
    for h, d in (("neck_1", (0, -0.95, 0.30)), ("neck_2", (0, -0.97, 0.22)),
                 ("neck_3", (0, -0.98, 0.14)), ("head", (0, -0.99, -0.05))):
        apuntar(arm, h, Vector(d))

    poner_orejas(arm, atras=0.0, giro_l=-12.0, giro_r=-12.0)
    poner_expresion(arm, wide=0.45, pupila=0.88, bigotes=0.95)
    poner_cola(arm, "acecho")


def pose_arco_erizado(arm: bpy.types.Object):
    """Defensa felina extrema: lomo arqueado al máximo, pelaje y cola erizados, orejas planas y bufido."""
    reposo(arm)
    # Elevar centro del torso y acercar patas para máximo arco dorsal en Omega
    mover_a(arm, "cog", Vector((0.0, 0.0, 0.242)))
    rotar_armature(arm, "pelvis", "X", -24.0)
    rotar_armature(arm, "spine_lumbar_1", "X", 16.0)
    rotar_armature(arm, "spine_lumbar_2", "X", 22.0)
    rotar_armature(arm, "spine_thoracic_1", "X", 20.0)
    rotar_armature(arm, "spine_thoracic_2", "X", 14.0)
    rotar_armature(arm, "spine_chest", "X", 8.0)

    for suf, s in ((".L", 1), (".R", -1)):
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.030, -0.105, 0.014)))
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.032, 0.102, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 10.0)

    # Cabeza tensa y baja enfrentando la amenaza
    for h, d in (("neck_1", (0, -0.90, 0.42)), ("neck_2", (0, -0.88, 0.46)),
                 ("neck_3", (0, -0.92, 0.36)), ("head", (0, -0.98, -0.18))):
        apuntar(arm, h, Vector(d))

    arm["erizado"] = 1.0
    poner_orejas(arm, atras=1.0)
    poner_expresion(arm, wide=0.6, pupila=0.95, boca=0.85, bufido=1.0, bigotes=-1.0, garras_del=0.7)
    poner_cola(arm, "erizada", puff=1.0)


def pose_estiramiento(arm: bpy.types.Object):
    """Estiramiento matutino clásico: pecho pegado al suelo, delanteras estiradas adelante, cadera alta."""
    reposo(arm)
    # rot_x POSITIVO baja el pecho hacia el suelo y deja la cadera bien alta!
    mover_a(arm, "cog", Vector((0.0, 0.01, 0.185)), rot_x_deg=26.0)
    rotar_armature(arm, "spine_lumbar_1", "X", -10.0)
    rotar_armature(arm, "spine_lumbar_2", "X", -12.0)
    rotar_armature(arm, "spine_thoracic_1", "X", -8.0)
    rotar_armature(arm, "spine_thoracic_2", "X", -4.0)

    for suf, s in ((".L", 1), (".R", -1)):
        # Delanteras muy estiradas hacia adelante en el suelo
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.034, -0.255, 0.014)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -46.0)
        # Traseras erguidas sosteniendo la cadera alta
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.034, 0.148, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 10.0)

    for h, d in (("neck_1", (0, -0.98, 0.16)), ("neck_2", (0, -0.97, 0.22)),
                 ("neck_3", (0, -0.93, 0.36)), ("head", (0, -0.98, -0.18))):
        apuntar(arm, h, Vector(d))

    poner_expresion(arm, squint=0.85, pupila=0.25, garras_del=0.55)
    poner_cola(arm, "arriba")


def pose_rampante(arm: bpy.types.Object):
    """Parado en patas traseras lanzando un zarpazo derecho con garras desplegadas."""
    reposo(arm)
    # rot_x NEGATIVO levanta el torso casi vertical sobre las patas traseras!
    mover_a(arm, "cog", Vector((0.0, 0.065, 0.255)), rot_x_deg=-54.0)
    rotar_armature(arm, "spine_lumbar_1", "X", 6.0)
    rotar_armature(arm, "spine_lumbar_2", "X", 6.0)
    rotar_armature(arm, "spine_thoracic_1", "X", 4.0)

    # Patas traseras firmes soportando el peso
    for suf, s in ((".L", 1), (".R", -1)):
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.042, 0.118, 0.014)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -12.0)

    # Delantera izquierda recogida en guardia; derecha extendida alto en zarpazo!
    mover_a(arm, "ik_paw_front.L", Vector((0.052, -0.095, 0.280)), rot_x_deg=-45.0)
    mover_a(arm, "ik_paw_front.R", Vector((-0.052, -0.185, 0.355)), rot_x_deg=-35.0, rot_z_deg=18.0)

    for h, d in (("neck_1", (0, -0.42, 0.90)), ("neck_2", (0, -0.48, 0.88)),
                 ("neck_3", (0, -0.64, 0.77)), ("head", (0, -0.98, -0.16))):
        apuntar(arm, h, Vector(d))

    poner_orejas(arm, atras=0.75)
    poner_expresion(arm, wide=0.4, pupila=0.90, boca=0.65, bufido=0.8, bigotes=-0.6, garras_del=1.0)
    poner_cola(arm, "atras", puff=0.5)


# --- CICLOS BIOMECÁNICOS (ACTIONS EN BLENDER 5.x) -----------------------------------------------

def _nueva_accion(arm: bpy.types.Object, nombre: str) -> bpy.types.Action:
    if nombre in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    act = bpy.data.actions.new(nombre)
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = act
    return act


def _evaluar_paso_pata(u: float, largo_paso: float, alto_paso: float):
    """Curva de ciclo de pata (u en [0,1]): 0.0..0.65 apoyo en piso, 0.65..1.0 vuelo en arco.
    Devuelve (dy_avance, dz_altura, pitch_pata_deg)."""
    u = u % 1.0
    if u < 0.65:
        t = u / 0.65  # 0 = aterrizaje adelante (-dy), 1 = empuje atrás (+dy)
        dy = (-0.5 + t) * largo_paso
        dz = 0.0
        pitch = 8.0 * max(0.0, (t - 0.75) / 0.25)  # despega el talón al empujar
    else:
        t = (u - 0.65) / 0.35
        # Paso suave hacia adelante levantando la pata
        dy = (0.5 - 0.5 * (1.0 - math.cos(math.pi * t))) * largo_paso
        dz = alto_paso * math.sin(math.pi * t)
        pitch = -18.0 * math.sin(math.pi * t)
    return dy, dz, pitch


def crear_accion_caminar(arm: bpy.types.Object, frames: int = 28) -> bpy.types.Action:
    """Ciclo de caminata felina real: secuencia lateral (RH->RF->LH->LF), escápulas deslizantes
    y flexión lateral en S de la columna."""
    act = _nueva_accion(arm, "Caminar")
    largo_paso = 0.135
    alto_paso = 0.032

    # Fases laterales reales de un gato: Trasera Der (0.0) -> Del Der (0.22) -> Tras Izq (0.50) -> Del Izq (0.72)
    fases = {
        "back.R":  0.00,
        "front.R": 0.22,
        "back.L":  0.50,
        "front.L": 0.72,
    }

    for i in range(frames + 1):
        u = i / frames
        f = 1 + i
        reposo(arm)

        # Oscilación vertical sutil (2 veces por ciclo) y balanceo lateral de cadera/pecho
        z_bob = 0.006 * math.sin(4.0 * math.pi * u)
        x_sway = 0.008 * math.sin(2.0 * math.pi * u)
        pitch_body = 2.0 * math.cos(4.0 * math.pi * u)
        mover_a(arm, "cog", Vector((x_sway, 0.01, 0.218 + z_bob)), rot_x_deg=pitch_body)

        # Flexión lateral en S de la columna (se acorta el lado cuya pata trasera avanza!)
        yaw_s = 5.5 * math.sin(2.0 * math.pi * u)
        rotar_armature(arm, "spine_lumbar_1", "Z", yaw_s)
        rotar_armature(arm, "spine_lumbar_2", "Z", yaw_s * 0.7)
        rotar_armature(arm, "spine_thoracic_1", "Z", -yaw_s * 0.6)
        rotar_armature(arm, "spine_thoracic_2", "Z", -yaw_s * 0.8)

        # Patas delanteras + deslizamiento vertical de escápulas (rasgo felino icónico!)
        for suf, s in ((".L", 1), (".R", -1)):
            dy_f, dz_f, pitch_f = _evaluar_paso_pata(u + fases[f"front{suf}"], largo_paso, alto_paso)
            base_f = A.lado(A.PATA_DEL_L, s)["paw_ball"]
            mover_a(arm, f"ik_paw_front{suf}", Vector((base_f.x, base_f.y + dy_f, base_f.z + dz_f)),
                    rot_x_deg=pitch_f)
            # La escápula sube suavemente cuando la pata apoya y soporta el peso
            apoyo_f = 1.0 if dz_f < 0.002 else 0.0
            arm.pose.bones[f"scapula{suf}"].location = Vector((0.0, 0.0, 0.008 * apoyo_f))
            rotar_armature(arm, f"scapula{suf}", "X", -10.0 * (dy_f / largo_paso))

            dy_b, dz_b, pitch_b = _evaluar_paso_pata(u + fases[f"back{suf}"], largo_paso, alto_paso)
            base_b = A.lado(A.PATA_TRAS_L, s)["paw_ball"]
            mover_a(arm, f"ik_paw_back{suf}", Vector((base_b.x, base_b.y + dy_b, base_b.z + dz_b)),
                    rot_x_deg=pitch_b)
            rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 14.0 * (dy_b / largo_paso))

        # Cabeza estabilizada (compensa el balanceo de columna) y cola ondulando suave
        rotar_armature(arm, "neck_2", "Z", -yaw_s * 0.5)
        rotar_armature(arm, "head", "X", -pitch_body * 0.7)
        poner_cola(arm, "relajada", onda_lat=0.22, fase=2.0 * math.pi * u)
        clave_completa(arm, f)

    return act


def crear_accion_correr(arm: bpy.types.Object, frames: int = 16) -> bpy.types.Action:
    """Ciclo de galope rotatorio felino: la columna se flexiona (recogida) y extiende (suspensión)."""
    act = _nueva_accion(arm, "Correr")
    for i in range(frames + 1):
        u = i / frames
        f = 1 + i
        reposo(arm)

        # c = +1: fase EXTENDIDA (suspensión aérea); c = -1: fase RECOGIDA (patas bajo vientre)
        c = math.cos(2.0 * math.pi * u)
        s_wave = math.sin(2.0 * math.pi * u)

        # Altura y cabeceo del centro de masa
        z_cog = 0.220 + 0.032 * max(0.0, c) - 0.018 * max(0.0, -c)
        pitch_cog = -10.0 * s_wave
        mover_a(arm, "cog", Vector((0.0, 0.0, z_cog)), rot_x_deg=pitch_cog)

        # Resorte lumbar: arqueado en recogida (c=-1: pelvis -X, lumbar +X), extendido en vuelo (c=+1)
        flex = max(0.0, -c)  # 1 en recogida
        ext = max(0.0, c)    # 1 en extensión
        rotar_armature(arm, "pelvis", "X", -14.0 * flex + 6.0 * ext)
        rotar_armature(arm, "spine_lumbar_1", "X", 12.0 * flex - 8.0 * ext)
        rotar_armature(arm, "spine_lumbar_2", "X", 14.0 * flex - 8.0 * ext)
        rotar_armature(arm, "spine_thoracic_1", "X", 10.0 * flex - 4.0 * ext)

        # Desfase asimétrico real del galope (pata líder ligeramente adelantada)
        for suf, sg, lead in ((".L", 1, 0.0), (".R", -1, 0.09)):
            uf = (u + lead) % 1.0
            cf, sf = math.cos(2.0 * math.pi * uf), math.sin(2.0 * math.pi * uf)
            base_f = A.lado(A.PATA_DEL_L, sg)["paw_ball"]
            # Delanteras: muy adelante en extensión (cf=+1), atrás bajo pecho en recogida (cf=-1)
            yf = base_f.y - 0.115 * cf
            zf = max(0.014, 0.014 + 0.065 * max(0.0, sf + 0.25))
            mover_a(arm, f"ik_paw_front{suf}", Vector((base_f.x, yf, zf)), rot_x_deg=-25.0 * cf)
            rotar_armature(arm, f"scapula{suf}", "X", -18.0 * cf)

            ub = (u + 0.48 + lead) % 1.0
            cb, sb = math.cos(2.0 * math.pi * ub), math.sin(2.0 * math.pi * ub)
            base_b = A.lado(A.PATA_TRAS_L, sg)["paw_ball"]
            # Traseras: se meten hacia adelante bajo el vientre en recogida y patean lejos atrás en vuelo!
            yb = base_b.y - 0.125 * cb
            zb = max(0.014, 0.014 + 0.070 * max(0.0, sb + 0.25))
            mover_a(arm, f"ik_paw_back{suf}", Vector((base_b.x, yb, zb)), rot_x_deg=28.0 * cb)
            rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -28.0 * cb)

        # Cabeza estable mirando adelante y cola estirada equilibrando el galope
        for h, d in (("neck_1", (0, -0.92, 0.38)), ("neck_2", (0, -0.95, 0.30)),
                     ("neck_3", (0, -0.97, 0.20)), ("head", (0, -0.99, -0.05))):
            apuntar(arm, h, Vector(d))
        poner_expresion(arm, pupila=0.65, bigotes=0.5)
        poner_cola(arm, "atras", onda_lat=0.10, fase=2.0 * math.pi * u)
        clave_completa(arm, f)

    return act


def crear_accion_saltar(arm: bpy.types.Object, frames: int = 36,
                        largo: float = 0.52, alto: float = 0.34) -> bpy.types.Action:
    """Salto felino completo en 4 fases biomecánicas:
    1. Carga/compresión (f 1..10)
    2. Despegue explosivo (f 11..15)
    3. Arco aéreo con seguimiento visual y timón de cola (f 16..26)
    4. Aterrizaje amortiguado por delanteras, escápulas y columna (f 27..36)
    """
    act = _nueva_accion(arm, "Saltar")
    for f in range(1, frames + 1):
        reposo(arm)
        if f <= 10:
            # Fase 1: Agachado cargando corvejones y escápulas (rot_x positivo = pecho bajo)
            t = (f - 1) / 9.0
            s_t = 0.5 - 0.5 * math.cos(math.pi * t)
            mover_a(arm, "cog", Vector((0.0, 0.02 * s_t, 0.218 - 0.088 * s_t)), rot_x_deg=8.0 * s_t)
            rotar_armature(arm, "spine_lumbar_1", "X", -6.0 * s_t)
            rotar_armature(arm, "spine_thoracic_1", "X", 6.0 * s_t)
            for suf, sg in ((".L", 1), (".R", -1)):
                arm.pose.bones[f"scapula{suf}"].location = Vector((0.0, 0.0, 0.015 * s_t))
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -40.0 * s_t)
                rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -22.0 * s_t)
            for h, d in (("neck_1", (0, -0.90, 0.42)), ("head", (0, -0.96, 0.25))):
                apuntar(arm, h, Vector(d))
            poner_expresion(arm, wide=0.4 * s_t, pupila=0.35 + 0.55 * s_t, bigotes=0.9 * s_t)
            poner_cola(arm, "acecho")

        elif f <= 15:
            # Fase 2: Despegue explosivo (rot_x NEGATIVO = nariz/pecho apuntando ARRIBA!)
            t = (f - 10) / 5.0
            dy = -largo * 0.14 * t
            dz = alto * 0.28 * (t ** 1.3)
            mover_a(arm, "cog", Vector((0.0, dy, 0.130 + 0.13 * t + dz)), rot_x_deg=8.0 - 44.0 * t)
            rotar_armature(arm, "spine_lumbar_1", "X", -6.0 * (1.0 - t))
            rotar_armature(arm, "spine_thoracic_1", "X", 6.0 * (1.0 - t))
            for suf, sg in ((".L", 1), (".R", -1)):
                bf = A.lado(A.PATA_DEL_L, sg)["paw_ball"]
                bb = A.lado(A.PATA_TRAS_L, sg)["paw_ball"]
                mover_a(arm, f"ik_paw_front{suf}", Vector((bf.x, bf.y + dy - 0.10 * t, bf.z + 0.17 * t)),
                        rot_x_deg=-30.0 * t)
                mover_a(arm, f"ik_paw_back{suf}", Vector((bb.x, bb.y + 0.02 * t, bb.z + 0.02 * (t ** 2))),
                        rot_x_deg=42.0 * t)
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -40.0 + 72.0 * t)
            for h, d in (("neck_1", (0, -0.82, 0.56)), ("head", (0, -0.96, 0.26))):
                apuntar(arm, h, Vector(d))
            poner_expresion(arm, wide=0.5, pupila=0.90, bigotes=0.9)
            poner_cola(arm, "atras")

        elif f <= 26:
            # Fase 3: Vuelo parabólico (despega -36° nariz arriba -> corona 0° -> baja +32° nariz abajo!)
            t = (f - 15) / 11.0
            dy = -largo * (0.14 + 0.76 * t)
            parab = 4.0 * t * (1.0 - t)
            dz = alto * (0.28 * (1.0 - t) + 0.18 * t + 0.77 * parab)
            pitch = -36.0 * (1.0 - t) + 30.0 * t
            mover_a(arm, "cog", Vector((0.0, dy, 0.238 + dz)), rot_x_deg=pitch)
            for suf, sg in ((".L", 1), (".R", -1)):
                bf = A.lado(A.PATA_DEL_L, sg)["paw_ball"]
                bb = A.lado(A.PATA_TRAS_L, sg)["paw_ball"]
                z_pf = max(0.014, dz + 0.12 * (1.0 - 0.85 * t))
                mover_a(arm, f"ik_paw_front{suf}", Vector((bf.x, bf.y + dy - 0.11 + 0.02 * t, z_pf)),
                        rot_x_deg=-25.0 * (1.0 - t) + 15.0 * t)
                y_pb = bb.y + dy + 0.13 * (1.0 - 1.3 * t)
                z_pb = max(0.014, dz + 0.09 + 0.05 * parab)
                mover_a(arm, f"ik_paw_back{suf}", Vector((bb.x, y_pb, z_pb)), rot_x_deg=32.0 * (1.0 - 1.5 * t))
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 32.0 * (1.0 - 1.5 * t))
            for h, d in (("neck_1", (0, -0.95, 0.25 - 0.35 * t)), ("head", (0, -0.95, -0.30 * t))):
                apuntar(arm, h, Vector(d))
            poner_expresion(arm, wide=0.4, pupila=0.85, bigotes=0.8)
            poner_cola(arm, "atras")

        else:
            # Fase 4: Aterrizaje amortiguado (sin aplastamiento: polos viajan con las patas!)
            t = (f - 26) / 10.0
            dy = -largo * (0.90 + 0.10 * t)
            amort = math.sin(math.pi * min(1.0, t / 0.75)) * (1.0 - t)
            mover_a(arm, "cog", Vector((0.0, dy, 0.218 - 0.072 * amort)), rot_x_deg=14.0 * amort)
            rotar_armature(arm, "spine_lumbar_1", "X", -8.0 * amort)
            rotar_armature(arm, "spine_thoracic_1", "X", 8.0 * amort)
            for suf, sg in ((".L", 1), (".R", -1)):
                bf = A.lado(A.PATA_DEL_L, sg)["paw_ball"]
                bb = A.lado(A.PATA_TRAS_L, sg)["paw_ball"]
                mover_a(arm, f"ik_paw_front{suf}", Vector((bf.x, bf.y - largo, 0.014)))
                rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -24.0 * amort)
                arm.pose.bones[f"scapula{suf}"].location = Vector((0.0, 0.0, 0.015 * amort))
                z_pb = 0.014 + 0.055 * max(0.0, 1.0 - t * 4.5)
                mover_a(arm, f"ik_paw_back{suf}", Vector((bb.x, bb.y - largo, z_pb)))
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -24.0 * amort)
            poner_expresion(arm, pupila=0.85 - 0.45 * t, bigotes=0.7 * (1.0 - t))
            poner_cola(arm, "relajada")

        clave_completa(arm, f)

    return act


def crear_accion_expresiones(arm: bpy.types.Object, frames: int = 48) -> bpy.types.Action:
    """Demostración de articulación facial y cervical: orejas radar, parpadeo, mirada, pupila y bufido."""
    act = _nueva_accion(arm, "Expresiones_Cabeza")
    secuencia = [
        # (frame, yaw_cuello, pitch_cuello, orejas_kw, expr_kw)
        (1,   0,   0, dict(atras=0.0, giro_l=0,   giro_r=0),   dict(pupila=0.12)),
        (10, 22,   5, dict(atras=0.0, giro_l=55,  giro_r=-15), dict(pupila=0.18, bigotes=0.6)),
        (16, 22,   5, dict(atras=0.0, giro_l=55,  giro_r=-15), dict(blink=1.0, pupila=0.20)),
        (22,  0,  -4, dict(atras=0.0, giro_l=0,   giro_r=0),   dict(squint=0.85, pupila=0.25)),
        (32, -20,  6, dict(atras=0.35, giro_l=-30, giro_r=50), dict(wide=0.55, pupila=0.92, bigotes=0.8)),
        (40,  0,  -8, dict(atras=1.0, giro_l=0,   giro_r=0),   dict(wide=0.45, pupila=0.95, boca=0.85, bufido=1.0, bigotes=-1.0)),
        (48,  0,   0, dict(atras=0.0, giro_l=0,   giro_r=0),   dict(pupila=0.35)),
    ]
    for f, yaw, pitch, o_kw, e_kw in secuencia:
        reposo(arm)
        rotar_armature(arm, "neck_2", "Z", yaw * 0.45)
        rotar_armature(arm, "head", "Z", yaw * 0.55)
        rotar_armature(arm, "head", "X", pitch)
        poner_orejas(arm, **o_kw)
        poner_expresion(arm, **e_kw)
        poner_cola(arm, "relajada")
        clave_completa(arm, f)
    return act


def hornear_acciones_biblioteca(arm: bpy.types.Object) -> dict:
    """Genera y guarda todas las acciones biomecánicas de biblioteca dentro del archivo .blend."""
    acciones = {
        "Caminar":            crear_accion_caminar(arm, frames=28),
        "Correr":             crear_accion_correr(arm, frames=16),
        "Saltar":             crear_accion_saltar(arm, frames=36),
        "Expresiones_Cabeza": crear_accion_expresiones(arm, frames=48),
    }
    # Marcar fake user para que todas las acciones sobrevivan al guardar/enlazar el .blend
    for act in acciones.values():
        act.use_fake_user = True
    # Dejar el rig limpio en reposo al terminar
    arm.animation_data_clear()
    pose_reposo(arm)
    return acciones
