"""Biblioteca de poses y ciclos de movimiento para `Rig_Gato`, basada en cinemática felina medida.

Cada pose parte de `reposo(arm)`: es determinista y no arrastra estado entre cuadros. Fuentes de los
números: Gálvez-López 2011 y Maas 2007 (caminata), Rahmati 2025 (pata delantera), Zubair 2016
(cabeza), Zajac 1981 y Wu 2019 (salto), Humphrey 2020 (parpadeo lento), Beaver (posturas).

Convenciones (espacio del armature: frente -Y, arriba +Z, izquierda +X):
- `rotar_armature(..., "X", +g)` baja lo que está delante del hueso: en la columna es FLEXIÓN
  (lomo redondo); negativo es extensión. En `cog`, `rot_x_deg` negativo levanta el pecho.
- `rotar_armature(..., "Z", +g)` lleva hacia la izquierda (+X) lo que está delante del hueso.
- `ctrl_hock_pivot` en X negativo acuesta el metatarso hacia atrás (sentado, esfinge); positivo
  lo verticaliza (talón arriba al empujar). `ctrl_wrist_pivot` en X negativo baja el carpo al piso.
- Las acciones son ciclos en el lugar a 30 fps; su avance está en `accion["velocidad_mps"]`.
"""
import math
import bpy
from mathutils import Euler, Matrix, Vector

from . import anatomia as A

FPS = 30

# Formas de cola (10 direcciones en espacio del armature: +Y atrás, +Z arriba)
COLAS = {
    "relajada": [
        (0.0, 0.98, -0.15), (0.0, 0.95, -0.30), (0.0, 0.90, -0.42), (0.0, 0.88, -0.45),
        (0.0, 0.90, -0.40), (0.0, 0.95, -0.28), (0.0, 0.99, -0.10), (0.0, 0.98,  0.12),
        (0.0, 0.94,  0.30), (0.0, 0.88,  0.42),
    ],
    # Saludo: base perpendicular al lomo y punta en gancho hacia adelante (signo de interrogación)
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
    # Sentado: baja al piso detrás y rodea el costado izquierdo hasta las manos
    "enroscada_L": [
        (0.55, 0.75, -0.36), (0.85, 0.45, -0.20), (0.98, 0.08, -0.06), (0.86, -0.50, 0.0),
        (0.62, -0.78, 0.0), (0.35, -0.94, 0.0), (0.08, -1.00, 0.0), (-0.20, -0.98, 0.0),
        (-0.45, -0.89, 0.0), (-0.65, -0.76, 0.0),
    ],
    "enroscada_R": [
        (-0.55, 0.75, -0.36), (-0.85, 0.45, -0.20), (-0.98, 0.08, -0.06), (-0.86, -0.50, 0.0),
        (-0.62, -0.78, 0.0), (-0.35, -0.94, 0.0), (-0.08, -1.00, 0.0), (0.20, -0.98, 0.0),
        (0.45, -0.89, 0.0), (0.65, -0.76, 0.0),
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

LADOS = ((".L", 1), (".R", -1))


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


def rotar_armature(arm: bpy.types.Object, hueso: str, eje: str, grados: float):
    """Rota un hueso alrededor de su cabeza usando un eje del espacio del armature ('X','Y','Z')."""
    if not grados:
        return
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


def doblar_columna(arm: bpy.types.Object, flexion: float = 0.0, lateral: float = 0.0):
    """Curva la columna repartiendo los grados 40 % lumbar, 30 % unión toracolumbar y 30 % torácica.

    `flexion` > 0 redondea el lomo (galope recogido, sentado), < 0 lo extiende. `lateral` > 0 curva
    hacia la izquierda. La flexión lateral real es de 5° o menos por vértebra (Macpherson & Ye 1998).
    """
    for hueso, parte in (("spine_lumbar_1", 0.20), ("spine_lumbar_2", 0.20),
                         ("spine_thoracic_1", 0.30), ("spine_thoracic_2", 0.18), ("spine_chest", 0.12)):
        rotar_armature(arm, hueso, "X", flexion * parte)
        rotar_armature(arm, hueso, "Z", lateral * parte)


def mirar_cuello(arm: bpy.types.Object, dirs: tuple):
    """Orienta neck_1, neck_2, neck_3 y head (4 direcciones en espacio del armature)."""
    for h, d in zip(("neck_1", "neck_2", "neck_3", "head"), dirs):
        apuntar(arm, h, Vector(d))


def poner_cola(arm: bpy.types.Object, estilo_o_dirs="relajada", puff: float = 0.0,
               onda_lat: float = 0.0, fase: float = 0.0, retraso: float = 0.45):
    """Orienta los 10 segmentos de la cola. La onda lateral crece hacia la punta y cada segmento va
    `retraso` radianes detrás del anterior (acción superpuesta)."""
    dirs = COLAS[estilo_o_dirs] if isinstance(estilo_o_dirs, str) else estilo_o_dirs
    for i, d in enumerate(dirs, start=1):
        v = Vector(d)
        if onda_lat != 0.0:
            v.x += onda_lat * ((i / 10.0) ** 1.3) * math.sin(fase - i * retraso)
        apuntar(arm, f"tail_{i:02d}", v)
    arm["tail_puff"] = float(puff)
    arm.update_tag()
    bpy.context.view_layer.update()


def poner_orejas(arm: bpy.types.Object, atras: float = 0.0, giro_l: float = 0.0, giro_r: float = 0.0):
    """Orejas independientes: `atras` (0..1 = "avión" y aplanadas) y giro de la abertura en grados
    (positivo = hacia afuera). Las dos orejas se mueven por separado para localizar sonidos."""
    for suf, signo, giro in ((".L", 1, giro_l), (".R", -1, giro_r)):
        pb_b = arm.pose.bones[f"ear_base{suf}"]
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
    rotar_armature(arm, "jaw", "X", 45.0 * boca)  # X positivo baja la mandíbula; bufido ~40-45°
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


def _cuerpo(arm: bpy.types.Object):
    return next(c for c in arm.children if c.type == "MESH" and c.modifiers.get("Armature"))


def apoyar_en_piso(arm: bpy.types.Object, holgura: float = 0.001, _pasada: int = 0):
    """Sube o baja `cog` para que el punto más bajo del cuerpo quede en el piso (Z = 0 del armature).

    Solo cuenta el tronco (columna, pelvis, cuello, cabeza y muslos): las patas apoyan por sus
    objetivos IK, que no se mueven, y la cola se posa aparte.
    """
    cuerpo = _cuerpo(arm)
    tronco = {vg.index for vg in cuerpo.vertex_groups
              if vg.name.startswith(("pelvis", "spine_", "breathing", "neck_", "head", "jaw", "thigh"))}
    subd = cuerpo.modifiers.get("Subdivision")
    antes = subd.show_viewport if subd else None
    if subd:
        subd.show_viewport = False  # así los índices coinciden con la malla base
    a_arm = arm.matrix_world.inverted() @ cuerpo.matrix_world
    deps = bpy.context.evaluated_depsgraph_get()
    ev = cuerpo.evaluated_get(deps)
    me = ev.to_mesh()
    base = cuerpo.data.vertices
    zmin = min((a_arm @ v.co).z for v, b in zip(me.vertices, base)
               if b.groups and max(b.groups, key=lambda g: g.weight).group in tronco)
    ev.to_mesh_clear()
    if subd:
        subd.show_viewport = antes
    pb = arm.pose.bones["cog"]
    m = pb.matrix.copy()
    m.translation.z += holgura - zmin
    pb.matrix = m
    bpy.context.view_layer.update()
    if _pasada == 0 and abs(holgura - zmin) > 0.002:  # el IK reacomodó los muslos: otra pasada
        apoyar_en_piso(arm, holgura, _pasada=1)


def _pata(nombre: str, signo: int) -> dict:
    return A.lado(A.PATA_DEL_L if nombre == "front" else A.PATA_TRAS_L, signo)


def _cog_reposo() -> Vector:
    return Vector((0.0, -0.010, 0.215))


# --- POSES --------------------------------------------------------------------------------------

def pose_reposo(arm: bpy.types.Object):
    """De pie, relajado, sobre las cuatro patas."""
    reposo(arm)
    poner_cola(arm, "relajada")


def pose_sentado(arm: bpy.types.Object, lado: int = 1):
    """Sentado de gato: pelvis casi vertical y lumbar flexionada (lomo redondo continuo con las ancas),
    metatarsos planos en el piso con las patas traseras junto a las manos, delanteras verticales y
    juntas, escápulas altas, cuello corto y la cola rodeando las patas."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.040, 0.200)), rot_x_deg=-60.0)
    doblar_columna(arm, flexion=22.0)
    for paso in range(2):  # las manos van bajo los hombros; al apoyar el cuerpo, se reubican
        hombro = arm.pose.bones["humerus.L"].head
        y_manos = hombro.y + 0.010
        for suf, s in LADOS:
            mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.021, y_manos, 0.012)))
            mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.040, y_manos + 0.024, 0.012)), rot_z_deg=-8.0 * s)
            if paso == 0:
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -66.0)
        if paso == 0:
            apoyar_en_piso(arm)
    # Cuello corto, cabeza baja entre escápulas altas (no erguida como un perro)
    mirar_cuello(arm, ((0, -0.58, 0.81), (0, -0.66, 0.75), (0, -0.82, 0.57), (0, -0.98, -0.18)))
    poner_expresion(arm, pupila=0.35)
    poner_cola(arm, "enroscada_L" if lado >= 0 else "enroscada_R")


def pose_esfinge(arm: bpy.types.Object, lado: int = 1, dormido: bool = True):
    """Echado en esfinge: pecho y vientre en el piso, antebrazos apoyados hacia adelante y patas
    traseras plegadas al costado con el metatarso plano apuntando adelante."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.005, 0.110)), rot_x_deg=-4.0)
    doblar_columna(arm, flexion=6.0)
    for suf, s in LADOS:
        cadera = arm.pose.bones[f"thigh{suf}"].head
        mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.062, cadera.y - 0.085, 0.012)), rot_z_deg=-12.0 * s)
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -66.0)
    apoyar_en_piso(arm)
    for suf, s in LADOS:
        # Codo en el piso ~8 cm detrás del hombro y antebrazo apoyado hacia adelante
        hombro = arm.pose.bones[f"humerus{suf}"].head
        mover_a(arm, f"ik_paw_front{suf}", Vector((s * 0.030, hombro.y - 0.045, 0.012)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -60.0)
    if dormido:
        mirar_cuello(arm, ((0, -0.90, 0.43), (0, -0.96, 0.27), (0, -0.98, 0.12), (0, -0.95, -0.32)))
        poner_expresion(arm, blink=1.0, pupila=0.25)
    else:
        mirar_cuello(arm, ((0, -0.62, 0.78), (0, -0.60, 0.80), (0, -0.80, 0.60), (0, -0.99, -0.08)))
        poner_expresion(arm, pupila=0.45)
    poner_cola(arm, "enroscada_L" if lado >= 0 else "enroscada_R")


def pose_enroscado(arm: bpy.types.Object, lado: int = 1):
    """Dormido en rosquilla: columna curvada de lado, patas recogidas bajo el cuerpo, nariz junto a
    la base de la cola y la cola cubriendo la nariz."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.005, 0.100)), rot_x_deg=-2.0)
    doblar_columna(arm, flexion=8.0, lateral=64.0 * lado)
    for h, g in (("neck_1", 26), ("neck_2", 24), ("neck_3", 20), ("head", 16)):
        rotar_armature(arm, h, "Z", g * lado)
    rotar_armature(arm, "head", "X", 18.0)
    # Patas recogidas junto a sus articulaciones ya curvadas (no quedan atrás en el mundo)
    for suf, s in LADOS:
        hombro = arm.pose.bones[f"humerus{suf}"].head
        mover_a(arm, f"ik_paw_front{suf}", Vector((hombro.x + 0.02 * lado, hombro.y - 0.035, 0.012)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -60.0)
        cadera = arm.pose.bones[f"thigh{suf}"].head
        mover_a(arm, f"ik_paw_back{suf}", Vector((cadera.x + 0.03 * lado, cadera.y - 0.075, 0.012)),
                rot_z_deg=40.0 * lado)
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -66.0)
    apoyar_en_piso(arm)
    poner_expresion(arm, blink=1.0, pupila=0.25)
    poner_cola(arm, [(0.25 * lado, 0.70, -0.66), (0.60 * lado, 0.60, -0.50), (0.90 * lado, 0.25, -0.25),
                     (0.98 * lado, -0.15, -0.05), (0.80 * lado, -0.60, 0.0), (0.50 * lado, -0.86, 0.0),
                     (0.15 * lado, -0.99, 0.0), (-0.18 * lado, -0.98, 0.0), (-0.45 * lado, -0.89, 0.0),
                     (-0.68 * lado, -0.73, 0.0)])


def pose_echado_lado(arm: bpy.types.Object, lado: int = 1):
    """Echado de costado (lado=+1 apoya el izquierdo): columna en C suave, patas sueltas y algo
    flexionadas, la de arriba sobre la de abajo, y la cabeza apoyada."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.020 * lado, -0.010, 0.080)), rot_y_deg=84.0 * lado)
    doblar_columna(arm, flexion=12.0)
    for suf, s in LADOS:
        arriba = 0.035 if s != lado else 0.0
        hombro = arm.pose.bones[f"humerus{suf}"].head
        cadera = arm.pose.bones[f"thigh{suf}"].head
        mover_a(arm, f"ik_paw_front{suf}", Vector((hombro.x - 0.150 * lado, hombro.y - 0.060, 0.015 + arriba)),
                rot_y_deg=84.0 * lado)
        mover_a(arm, f"ik_paw_back{suf}", Vector((cadera.x - 0.160 * lado, cadera.y + 0.060, 0.015 + arriba)),
                rot_y_deg=84.0 * lado)
    apoyar_en_piso(arm)
    mirar_cuello(arm, ((-0.10 * lado, -0.99, -0.05), (-0.10 * lado, -0.99, -0.05), (-0.08 * lado, -0.99, -0.06),
                       (-0.05 * lado, -0.99, -0.10)))
    poner_expresion(arm, squint=0.7, pupila=0.3)
    poner_cola(arm, [(-0.30 * lado, 0.95, 0.0)] * 3 + [(-0.55 * lado, 0.83, 0.0)] * 3
               + [(-0.75 * lado, 0.66, 0.0)] * 4)


def pose_acecho(arm: bpy.types.Object):
    """Acecho agachado: cuerpo bajo, rodilla y tobillo muy flexionados, escápulas sobresaliendo del
    lomo, cabeza baja en línea con la espalda fija en la presa y cola baja."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.005, 0.135)), rot_x_deg=4.0)
    doblar_columna(arm, flexion=-6.0)
    for suf, s in LADOS:
        arm.pose.bones[f"scapula{suf}"].location = Vector((0.0, -0.012, 0.0))  # sube la escápula
        mover_a(arm, f"ik_paw_front{suf}", _pata("front", s)["paw_ball"] + Vector((0, -0.035, 0)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -18.0)
        mover_a(arm, f"ik_paw_back{suf}", _pata("back", s)["paw_ball"] + Vector((0, 0.005, 0)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -34.0)
    apoyar_en_piso(arm, holgura=0.030)  # vientre a ~3 cm del piso
    mirar_cuello(arm, ((0, -0.95, 0.30), (0, -0.97, 0.22), (0, -0.98, 0.14), (0, -0.99, -0.05)))
    poner_orejas(arm, atras=0.0, giro_l=-12.0, giro_r=-12.0)
    poner_expresion(arm, wide=0.45, pupila=0.88, bigotes=0.95)
    poner_cola(arm, "acecho")


def pose_arco_erizado(arm: bpy.types.Object):
    """Defensa ("gato de Halloween"): patas rectas y juntas, lomo en U invertida, pelo y cola
    erizados, orejas aplanadas y bufido."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.0, 0.250)))
    rotar_armature(arm, "pelvis", "X", -26.0)
    doblar_columna(arm, flexion=78.0)
    for suf, s in LADOS:
        mover_a(arm, f"ik_paw_front{suf}", _pata("front", s)["paw_ball"] + Vector((0, 0.040, 0)))
        mover_a(arm, f"ik_paw_back{suf}", _pata("back", s)["paw_ball"] + Vector((0, -0.045, 0)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 12.0)
    mirar_cuello(arm, ((0, -0.92, 0.38), (0, -0.90, 0.42), (0, -0.94, 0.33), (0, -0.98, -0.18)))
    arm["erizado"] = 1.0
    poner_orejas(arm, atras=1.0)
    poner_expresion(arm, wide=0.6, pupila=0.95, boca=0.85, bufido=1.0, bigotes=-1.0, garras_del=0.7)
    poner_cola(arm, "erizada", puff=1.0)


def pose_estiramiento(arm: bpy.types.Object):
    """Estiramiento: pecho al piso, delanteras estiradas con el codo casi recto, cadera alta y cola
    arriba."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.020, 0.175)), rot_x_deg=24.0)
    doblar_columna(arm, flexion=-22.0)
    for suf, s in LADOS:
        mover_a(arm, f"ik_paw_front{suf}", _pata("front", s)["paw_ball"] + Vector((0, -0.150, 0)))
        rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -60.0)
        mover_a(arm, f"ik_paw_back{suf}", _pata("back", s)["paw_ball"] + Vector((0, 0.010, 0)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", 8.0)
    mirar_cuello(arm, ((0, -0.98, 0.16), (0, -0.97, 0.22), (0, -0.93, 0.36), (0, -0.98, -0.18)))
    poner_expresion(arm, squint=0.85, pupila=0.25, garras_del=0.55)
    poner_cola(arm, "arriba")


def pose_rampante(arm: bpy.types.Object):
    """De pie en las patas traseras lanzando un zarpazo con la derecha y las garras afuera."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.085, 0.300)), rot_x_deg=-62.0)
    doblar_columna(arm, flexion=8.0)
    for suf, s in LADOS:
        mover_a(arm, f"ik_paw_back{suf}", _pata("back", s)["paw_ball"] + Vector((s * 0.008, -0.030, 0)))
        rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -16.0)
    hombro = arm.pose.bones["humerus.L"].head
    # Izquierda en guardia frente al pecho; derecha lanzando el zarpazo adelante a la altura del hombro
    mover_a(arm, "ik_paw_front.L", Vector((0.045, hombro.y - 0.060, hombro.z - 0.070)), rot_x_deg=-45.0)
    mover_a(arm, "ik_paw_front.R", Vector((-0.045, hombro.y - 0.115, hombro.z - 0.010)),
            rot_x_deg=-35.0, rot_z_deg=18.0)
    mirar_cuello(arm, ((0, -0.42, 0.90), (0, -0.48, 0.88), (0, -0.64, 0.77), (0, -0.98, -0.16)))
    poner_orejas(arm, atras=0.75)
    poner_expresion(arm, wide=0.4, pupila=0.90, boca=0.65, bufido=0.8, bigotes=-0.6, garras_del=1.0)
    poner_cola(arm, "atras", puff=0.5)


# --- CICLOS (ACCIONES DE BLENDER 5.x) -----------------------------------------------------------

def _nueva_accion(arm: bpy.types.Object, nombre: str, ciclo: int | None = None,
                  velocidad: float = 0.0) -> bpy.types.Action:
    if nombre in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    act = bpy.data.actions.new(nombre)
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = act
    if ciclo:
        # Ciclo sin cuadro repetido: claves 1..N y rango 1..N+1 cíclico (N+1 == 1)
        act.use_frame_range = True
        act.frame_start, act.frame_end = 1, ciclo + 1
        act.use_cyclic = True
        act["ciclo_cuadros"] = ciclo
    act["velocidad_mps"] = velocidad
    act["fps"] = FPS
    return act


def _pie(u: float, duty: float, y_contacto: float, y_despegue: float, alto: float):
    """Trayectoria de un pie en un ciclo en el lugar (u = 0 al apoyar).

    Apoyo: va en línea recta de y_contacto a y_despegue (pegado al piso: con el avance del cuerpo
    queda quieto en el mundo). Vuelo: asimétrico, se pliega y sube al 30 % y después alcanza.
    Devuelve (y, z, t_apoyo o -1 en vuelo, t_vuelo o -1 en apoyo).
    """
    u %= 1.0
    if u < duty:
        t = u / duty
        return y_contacto + (y_despegue - y_contacto) * t, 0.0, t, -1.0
    t = (u - duty) / (1.0 - duty)
    s = t * t * t * (t * (6.0 * t - 15.0) + 10.0)  # smootherstep
    z = alto * math.sin(math.pi * min(1.0, t ** 0.75))
    return y_despegue + (y_contacto - y_despegue) * s, z, -1.0, t


def crear_accion_caminar(arm: bpy.types.Object, frames: int = 24) -> bpy.types.Action:
    """Caminata relajada (0,8 s, zancada 0,41 m, ~0,51 m/s; Gálvez-López 2011, Maas 2007).

    Secuencia lateral: LH 0, LF 0,21, RH 0,50, RF 0,71 (la delantera apoya ~21 % después de la trasera
    de su lado); 2/3 del ciclo en apoyo, alternando 3 y 2 patas; registro directo. Pelvis y hombros
    guiñan desfasados, la escápula acompaña la mano, la cabeza va estable con la nariz abajo y la cola
    copia la guiñada de la pelvis con retraso por segmento.
    """
    zancada, duty = 0.41, 2.0 / 3.0
    velocidad = zancada / (frames / FPS)
    act = _nueva_accion(arm, "Caminar", ciclo=frames, velocidad=velocidad)
    apoyo = velocidad * duty * frames / FPS
    fases = {("back", 1): 0.0, ("front", 1): 0.21, ("back", -1): 0.50, ("front", -1): 0.71}
    cog0 = _cog_reposo()
    for i in range(frames):
        u = i / frames
        fi = 2.0 * math.pi * u
        reposo(arm)
        # Dos bajadas por zancada (una por cada par de apoyo) y vaivén lateral de 1,5 cm
        z = cog0.z - 0.004 + 0.003 * math.cos(2.0 * fi - 0.6)
        mover_a(arm, "cog", Vector((0.0075 * math.sin(fi), cog0.y, z)), rot_x_deg=1.0)
        yaw_p = 4.0 * math.cos(fi)
        yaw_h = 4.0 * math.cos(fi - 2.0 * math.pi * 5.0 / 24.0)
        rotar_armature(arm, "pelvis", "Z", yaw_p)
        rotar_armature(arm, "pelvis", "Y", 2.5 * math.sin(fi))
        rotar_armature(arm, "spine_thoracic_1", "Z", yaw_h - yaw_p)
        rotar_armature(arm, "spine_thoracic_2", "Y", -2.0 * math.sin(fi - 1.3))
        for (pata, s), fase in fases.items():
            P = _pata(pata, s)
            base = P["paw_ball"]
            y_c = base.y - 0.11
            y, zp, t_ap, t_vu = _pie(u - fase, duty, y_c, y_c + apoyo, 0.030 if pata == "front" else 0.034)
            sufijo = ".L" if s > 0 else ".R"
            if pata == "front":
                pitch = -28.0 * math.sin(math.pi * t_vu) if t_vu >= 0 else 10.0 * max(0.0, t_ap - 0.8) / 0.2
                mover_a(arm, f"ik_paw_front{sufijo}", Vector((base.x, y, base.z + zp)), rot_x_deg=pitch)
                if t_ap >= 0:  # la escápula sube y carga el peso a mitad del apoyo
                    arm.pose.bones[f"scapula{sufijo}"].location = Vector((0.0, -0.005 * math.sin(math.pi * t_ap), 0.0))
                if t_vu >= 0:
                    rotar_armature(arm, f"ctrl_wrist_pivot{sufijo}", "X", 55.0 * math.sin(math.pi * min(1.0, t_vu * 1.4)))
            else:
                pitch = -22.0 * math.sin(math.pi * t_vu) if t_vu >= 0 else 0.0
                mover_a(arm, f"ik_paw_back{sufijo}", Vector((base.x, y, base.z + zp)), rot_x_deg=pitch)
                talon = 16.0 * max(0.0, t_ap - 0.6) / 0.4 if t_ap >= 0 else 30.0 * math.sin(math.pi * min(1.0, t_vu * 1.3))
                rotar_armature(arm, f"ctrl_hock_pivot{sufijo}", "X", talon)
        # Cabeza estable: nariz ~15° abajo y compensando la guiñada de los hombros
        rotar_armature(arm, "neck_1", "X", 10.0)
        rotar_armature(arm, "neck_1", "Z", -yaw_h * 0.8)
        rotar_armature(arm, "head", "X", 6.0 + 1.5 * math.sin(2.0 * fi + 1.0))
        poner_cola(arm, "relajada", onda_lat=0.20, fase=fi, retraso=0.26)
        clave_completa(arm, 1 + i)
    return act


def crear_accion_correr(arm: bpy.types.Object, frames: int = 10) -> bpy.types.Action:
    """Galope rotatorio (0,33 s, 3 Hz, ~3 m/s): LH 0, RH 0,11, RF 0,50, LF 0,75; cada pata apoya
    ~28 % del ciclo. La columna se flexiona al máximo con las traseras bajo el vientre y se extiende
    en el vuelo extendido (40 %); hay un vuelo recogido breve al final. La cabeza queda estable."""
    duty, zancada = 0.28, 1.0
    velocidad = zancada / (frames / FPS)
    act = _nueva_accion(arm, "Correr", ciclo=frames, velocidad=velocidad)
    apoyo = velocidad * duty * frames / FPS
    fases = {("back", 1): 0.0, ("back", -1): 0.11, ("front", -1): 0.50, ("front", 1): 0.75}
    cog0 = _cog_reposo()
    for i in range(frames):
        u = i / frames
        reposo(arm)
        flex = 5.0 + 17.0 * math.cos(2.0 * math.pi * (u + 0.05))  # +22° recogido, -12° extendido
        z = cog0.z - 0.012 + 0.025 * math.cos(2.0 * math.pi * (u - 0.40))
        # La columna se curva como un arco: cog gira la mitad hacia arriba para que caderas y pecho
        # bajen por igual (si no, toda la flexión hunde el pecho y la cabeza)
        pitch = -6.0 * math.sin(2.0 * math.pi * (u - 0.15)) - 0.5 * flex
        mover_a(arm, "cog", Vector((0.0, cog0.y, z)), rot_x_deg=pitch)
        doblar_columna(arm, flexion=flex)
        for (pata, s), fase in fases.items():
            P = _pata(pata, s)
            base = P["paw_ball"]
            y_c = base.y - (0.17 if pata == "front" else 0.20)
            y, zp, t_ap, t_vu = _pie(u - fase, duty, y_c, y_c + apoyo, 0.06 if pata == "front" else 0.07)
            sufijo = ".L" if s > 0 else ".R"
            if pata == "front":
                pitch_p = -35.0 * math.sin(math.pi * t_vu) if t_vu >= 0 else 0.0
                mover_a(arm, f"ik_paw_front{sufijo}", Vector((base.x, y, base.z + zp)), rot_x_deg=pitch_p)
                if t_vu >= 0:
                    rotar_armature(arm, f"ctrl_wrist_pivot{sufijo}", "X", 70.0 * math.sin(math.pi * min(1.0, t_vu * 1.3)))
            else:
                pitch_p = -30.0 * math.sin(math.pi * t_vu) if t_vu >= 0 else 0.0
                mover_a(arm, f"ik_paw_back{sufijo}", Vector((base.x, y, base.z + zp)), rot_x_deg=pitch_p)
                talon = 24.0 * t_ap if t_ap >= 0 else 40.0 * math.sin(math.pi * min(1.0, t_vu * 1.2))
                rotar_armature(arm, f"ctrl_hock_pivot{sufijo}", "X", talon)
        # Cabeza estable: el cuello compensa el cabeceo del tronco
        mirar_cuello(arm, ((0, -0.92, 0.38), (0, -0.95, 0.30), (0, -0.97, 0.20), (0, -0.99, -0.05)))
        poner_orejas(arm, atras=0.25)
        poner_expresion(arm, pupila=0.65, bigotes=0.5)
        poner_cola(arm, "atras", onda_lat=0.10, fase=2.0 * math.pi * u, retraso=0.35)
        clave_completa(arm, 1 + i)
    return act


def crear_accion_saltar(arm: bpy.types.Object, largo: float = 0.60, alto: float = 0.30) -> bpy.types.Action:
    """Salto hacia adelante y arriba (48 cuadros a 30 fps; Zajac 1981, Wu 2019).

    1-6 apuntar (cabeza fija en el destino) · 7-16 agachado con las traseras escalonadas · 17-21
    empuje de ~150 ms de la cadera hacia la pata, con las delanteras despegando primero · 22-37
    vuelo balístico (subida √(2h/g)) con la cola de contrapeso · 38 tocan las delanteras, 40 las
    traseras · 40-48 el codo absorbe el impacto y el gato se recompone.
    """
    act = _nueva_accion(arm, "Saltar", velocidad=0.0)
    act["avance_m"] = largo
    cog0 = _cog_reposo()
    t_subida = math.sqrt(2.0 * alto / 9.81)
    vuelo = 16  # cuadros entre despegue (21) y apoyo delantero (37)

    def piernas(dy_f, dz_f, dy_b, dz_b, rot_f=0.0, rot_b=0.0, desfase=0.0):
        for suf, s in LADOS:
            bf, bb = _pata("front", s)["paw_ball"], _pata("back", s)["paw_ball"]
            esc = desfase * s  # traseras escalonadas: una un poco delante de la otra
            mover_a(arm, f"ik_paw_front{suf}", Vector((bf.x, bf.y + dy_f, bf.z + dz_f)), rot_x_deg=rot_f)
            mover_a(arm, f"ik_paw_back{suf}", Vector((bb.x, bb.y + dy_b - esc, bb.z + dz_b)), rot_x_deg=rot_b)

    for f in range(1, 49):
        reposo(arm)
        if f <= 16:
            # Apuntar (1-6) y agacharse (7-16): peso atrás, corvejones y codos cargados
            t = max(0.0, (f - 6) / 10.0)
            c = 0.5 - 0.5 * math.cos(math.pi * t)
            mover_a(arm, "cog", Vector((0.0, cog0.y + 0.025 * c, cog0.z - 0.080 * c)), rot_x_deg=-4.0 * c)
            doblar_columna(arm, flexion=10.0 * c)
            piernas(0.0, 0.0, 0.0, 0.0, desfase=0.010 * c)
            for suf, s in LADOS:
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -34.0 * c)
                rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -12.0 * c)
            mirar_cuello(arm, ((0, -0.80, 0.60), (0, -0.82, 0.57), (0, -0.90, 0.44), (0, -0.96, 0.27)))
            poner_orejas(arm, giro_l=-10.0, giro_r=-10.0)
            poner_expresion(arm, wide=0.4 * c, pupila=0.40 + 0.5 * c, bigotes=0.9 * c)
            poner_cola(arm, "acecho")
        elif f <= 21:
            # Empuje (5 cuadros ≈ 150 ms): extensión de proximal a distal, el frente sube primero
            t = (f - 16) / 5.0
            mover_a(arm, "cog", Vector((0.0, cog0.y + 0.025 - 0.10 * t, cog0.z - 0.080 + 0.13 * t)),
                    rot_x_deg=-4.0 - 34.0 * t)
            doblar_columna(arm, flexion=10.0 - 22.0 * t)
            t_f = min(1.0, t * 1.6)  # las delanteras despegan antes
            piernas(-0.12 * t_f, 0.13 * t_f, 0.0, 0.03 * max(0.0, t - 0.8) / 0.2, rot_f=-30.0 * t_f, rot_b=40.0 * t)
            for suf, s in LADOS:
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -34.0 + 70.0 * t)
            mirar_cuello(arm, ((0, -0.70, 0.71), (0, -0.75, 0.66), (0, -0.88, 0.47), (0, -0.96, 0.27)))
            poner_expresion(arm, wide=0.5, pupila=0.90, bigotes=0.9)
            poner_cola(arm, "atras")
        elif f <= 37:
            # Vuelo balístico: el centro de masa sigue una parábola; la cabeza sigue al destino
            t = (f - 21) / float(vuelo)
            cuerpo = -0.075 - largo * t
            dz = 0.05 + alto * 4.0 * t * (1.0 - t) - 0.05 * t
            pitch = -38.0 * (1.0 - t) + 26.0 * t
            mover_a(arm, "cog", Vector((0.0, cog0.y + cuerpo, cog0.z + dz)), rot_x_deg=pitch)
            doblar_columna(arm, flexion=-12.0 * (1.0 - t) + 6.0 * t)
            # Patas relativas al cuerpo, continuas con el empuje y con el apoyo: las delanteras
            # alcanzan adelante y las traseras quedan atrás y se recogen para aterrizar
            seno = math.sin(math.pi * t)
            piernas(cuerpo - 0.045 * (1.0 - t) - 0.09 * seno, dz + 0.08 * (1.0 - t),
                    cuerpo + 0.075 * (1.0 - t) + 0.06 * seno, dz - 0.02 * (1.0 - t) + 0.05 * t + 0.04 * seno,
                    rot_f=-30.0 * (1.0 - t) + 15.0 * t, rot_b=40.0 * (1.0 - t) + 20.0 * t)
            mirar_cuello(arm, ((0, -0.95, 0.25 - 0.30 * t), (0, -0.96, 0.20 - 0.30 * t),
                               (0, -0.98, 0.10 - 0.25 * t), (0, -0.95, -0.30 * t)))
            poner_expresion(arm, wide=0.4, pupila=0.85, bigotes=0.8)
            # La cola corrige el cabeceo: sube cuando la nariz baja
            poner_cola(arm, [(0.0, 0.98, 0.18 - 0.5 * t)] * 4 + [(0.0, 0.96, 0.28 - 0.5 * t)] * 6)
        else:
            # Aterrizaje: delanteras en 38, traseras en 40; el codo absorbe y el cuerpo se recompone
            t = (f - 37) / 11.0
            amort = math.sin(math.pi * min(1.0, t / 0.6)) * (1.0 - t)
            y_fin = -largo - 0.075
            mover_a(arm, "cog", Vector((0.0, cog0.y + y_fin, cog0.z - 0.060 * amort)), rot_x_deg=10.0 * amort)
            doblar_columna(arm, flexion=8.0 * amort)
            z_b = 0.05 * max(0.0, 1.0 - (f - 37) / 3.0)
            piernas(y_fin, 0.0, y_fin, z_b, rot_b=20.0 * z_b / 0.05)
            for suf, s in LADOS:
                rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -20.0 * amort)
                rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -22.0 * amort)
            poner_expresion(arm, pupila=0.85 - 0.45 * t, bigotes=0.7 * (1.0 - t))
            poner_cola(arm, "relajada")
        clave_completa(arm, f)
    act["subida_s"] = t_subida
    return act


def crear_accion_expresiones(arm: bpy.types.Object) -> bpy.types.Action:
    """Demostración de cuello, orejas independientes, parpadeo, mirada, pupila y bufido."""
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


def capa_vida(arm: bpy.types.Object, f_ini: int, f_fin: int, semilla: int = 7,
              respiraciones_min: float = 22.0, dormido: bool = False):
    """Señales de vida deterministas sobre cualquier pose ya clavada (claves en f_ini..f_fin).

    Respiración en el hueso `breathing` (15-30 resp/min en reposo), parpadeos ~4/min (Humphrey 2020),
    giros de oreja que se sostienen 0,5-3 s y sacudidas de la punta de la cola cada 2-8 s. Usa un
    generador con semilla: el mismo cuadro da siempre el mismo resultado.
    """
    import random
    rng = random.Random(semilla)
    periodo = FPS * 60.0 / respiraciones_min
    br = arm.pose.bones["breathing"]
    for f in range(f_ini, f_fin + 1):
        br.location = Vector((0.0, -0.0025 * (0.5 - 0.5 * math.cos(2.0 * math.pi * (f - f_ini) / periodo)), 0.0))
        br.keyframe_insert("location", frame=f)

    if not dormido:
        f = f_ini + rng.randint(10, 60)
        while f + 6 < f_fin:
            for df, v in ((0, 0.0), (2, 1.0), (4, 1.0), (7, 0.0)):
                for k in ("blink_L", "blink_R"):
                    arm[k] = v
                    arm.keyframe_insert(f'["{k}"]', frame=f + df)
            f += int(FPS * 60.0 / 4.0 * rng.uniform(0.5, 1.5))

    f = f_ini + rng.randint(20, 90)
    while f + 30 < f_fin:
        suf = rng.choice((".L", ".R"))
        pb = arm.pose.bones[f"ear_base{suf}"]
        base = pb.rotation_quaternion.copy()
        signo = 1 if suf == ".L" else -1
        giro = Euler((0.0, math.radians(rng.uniform(25, 60) * signo), 0.0), "XYZ").to_quaternion()
        sost = int(FPS * rng.uniform(0.5, 3.0))
        for df, q in ((0, base), (4, base @ giro), (4 + sost, base @ giro), (4 + sost + 9, base)):
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=f + df)
        pb.rotation_quaternion = base
        f += int(FPS * rng.uniform(3.0, 9.0))

    f = f_ini + rng.randint(30, 120)
    while f + 12 < f_fin:
        for i in (8, 9, 10):
            pb = arm.pose.bones[f"tail_{i:02d}"]
            base = pb.rotation_quaternion.copy()
            q = base @ Euler((0.0, 0.0, math.radians(18.0 * (i - 7))), "XYZ").to_quaternion()
            for df, val in ((0, base), (4, q), (11, base)):
                pb.rotation_quaternion = val
                pb.keyframe_insert("rotation_quaternion", frame=f + df + (i - 8))
            pb.rotation_quaternion = base
        f += int(FPS * rng.uniform(2.0, 8.0))


def hornear_acciones_biblioteca(arm: bpy.types.Object) -> dict:
    """Genera y guarda todas las acciones de biblioteca dentro del archivo .blend."""
    acciones = {
        "Caminar":            crear_accion_caminar(arm),
        "Correr":             crear_accion_correr(arm),
        "Saltar":             crear_accion_saltar(arm),
        "Expresiones_Cabeza": crear_accion_expresiones(arm),
    }
    for act in acciones.values():
        act.use_fake_user = True
    arm.animation_data_clear()
    pose_reposo(arm)
    return acciones
