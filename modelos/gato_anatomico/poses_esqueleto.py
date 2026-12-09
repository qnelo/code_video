"""Catálogo de 16 poses felinas típicas sobre `Rig_Gato_Anatomico` (Fase 1 — Gate 1).

Cada pose parte siempre de `reposo(arm)` (100 % determinista, sin arrastrar estado) y respeta
la biomecánica ósea felina investigada (curvatura de columna C7/T13/L7, deslizamiento escapular
sobre la caja torácica, torsión espinal helicoidal, articulación de mandíbula y orejas).

Convenciones de ejes en espacio del armature (frente -Y, arriba +Z, izquierda +X):
- `rotar(arm, hueso, "X", +g)`: baja lo que está delante del hueso (en columna = flexión / lomo
  redondo; en `cog`, negativo levanta el pecho; en `jaw`, positivo abre la mandíbula).
- `rotar(arm, hueso, "Y", +g)`: roll hacia la derecha (costado derecho hacia abajo).
- `rotar(arm, hueso, "Z", +g)`: gira hacia la izquierda (+X) lo que está delante del hueso.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Euler, Matrix, Vector

from . import anatomia as A

# ================================================================================================
# UTILIDADES DE POSADO DETERMINISTA EN ESPACIO DEL ARMATURE
# ================================================================================================
def reposo(arm: bpy.types.Object):
    """Restaura todos los huesos y switches IK a postura neutra de pie."""
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    arm["ik_front_L"] = 1.0
    arm["ik_front_R"] = 1.0
    arm["ik_back_L"] = 1.0
    arm["ik_back_R"] = 1.0
    arm["scapula_auto_track"] = 0.0
    arm.update_tag()
    bpy.context.view_layer.update()


def set_ik(arm: bpy.types.Object, front_l: float = 1.0, front_r: float = 1.0,
           back_l: float = 1.0, back_r: float = 1.0, scapula_track: float = 0.0):
    arm["ik_front_L"] = float(front_l)
    arm["ik_front_R"] = float(front_r)
    arm["ik_back_L"] = float(back_l)
    arm["ik_back_R"] = float(back_r)
    arm["scapula_auto_track"] = float(scapula_track)
    arm.update_tag()
    bpy.context.view_layer.update()


def rotar(arm: bpy.types.Object, hueso: str, eje: str, grados: float):
    """Rota `hueso` alrededor de su `head` usando un eje del espacio del armature ('X','Y','Z')."""
    if abs(grados) < 1e-6:
        return
    pb = arm.pose.bones[hueso]
    h = pb.head.copy()
    giro = Matrix.Rotation(math.radians(grados), 4, eje)
    pb.matrix = Matrix.Translation(h) @ giro @ Matrix.Translation(-h) @ pb.matrix
    bpy.context.view_layer.update()


def rotar_local(arm: bpy.types.Object, hueso: str, rx: float = 0.0, ry: float = 0.0, rz: float = 0.0):
    """Aplica rotación Euler XYZ en espacio local del hueso."""
    pb = arm.pose.bones[hueso]
    q = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_quaternion()
    pb.rotation_quaternion = pb.rotation_quaternion @ q
    bpy.context.view_layer.update()


def mover_a(arm: bpy.types.Object, hueso: str, pos: Vector,
            rx: float = 0.0, ry: float = 0.0, rz: float = 0.0):
    """Lleva la cabeza de `hueso` al punto `pos` (espacio armature) con rotación opcional."""
    pb = arm.pose.bones[hueso]
    b = arm.data.bones[hueso]
    m_rot = b.matrix_local.to_3x3().normalized()
    if rx or ry or rz:
        eul = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ").to_matrix()
        m_rot = eul @ m_rot
    m = m_rot.to_4x4()
    m.translation = Vector(pos)
    pb.matrix = m
    bpy.context.view_layer.update()


def desplazar_armature(arm: bpy.types.Object, hueso: str, delta: Vector):
    """Traslada `hueso` un vector `delta` en espacio del armature preservando su orientación."""
    pb = arm.pose.bones[hueso]
    m = pb.matrix.copy()
    m.translation += Vector(delta)
    pb.matrix = m
    bpy.context.view_layer.update()


def apuntar(arm: bpy.types.Object, hueso: str, direccion: Vector):
    """Orienta un hueso FK para que su eje head->tail apunte en `direccion` (espacio armature)."""
    pb = arm.pose.bones[hueso]
    actual = (pb.tail - pb.head).normalized()
    obj = Vector(direccion).normalized()
    q = actual.rotation_difference(obj)
    pb.matrix = Matrix.Translation(pb.head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def curvar_columna(arm: bpy.types.Object,
                   flex_lum: float = 0.0, flex_tor: float = 0.0,
                   lat_lum: float = 0.0, lat_tor: float = 0.0,
                   twist_lum: float = 0.0, twist_tor: float = 0.0):
    """Reparte flexión (+ lomo redondo / - hundido), flexión lateral (+ izq) y torsión (+ der)."""
    pesos_lum = (0.28, 0.28, 0.24, 0.20)
    for i, w in enumerate(pesos_lum, start=1):
        h = f"spine_lumbar_{i}"
        rotar(arm, h, "X", flex_lum * w)
        rotar(arm, h, "Z", lat_lum * w)
        rotar(arm, h, "Y", twist_lum * w)

    pesos_tor = (0.24, 0.24, 0.22, 0.16, 0.14)
    for i, w in enumerate(pesos_tor, start=1):
        h = f"spine_thoracic_{i}"
        rotar(arm, h, "X", flex_tor * w)
        rotar(arm, h, "Z", lat_tor * w)
        rotar(arm, h, "Y", twist_tor * w)


def curvar_cuello_cabeza(arm: bpy.types.Object,
                         pitch_cuello: float = 0.0, yaw_cuello: float = 0.0, roll_cuello: float = 0.0,
                         pitch_cabeza: float = 0.0, yaw_cabeza: float = 0.0, roll_cabeza: float = 0.0):
    """Aplica ángulos repartidos en las 4 secciones cervicales y la cabeza."""
    for i, w in enumerate((0.28, 0.28, 0.24, 0.20), start=1):
        h = f"neck_{i}"
        rotar(arm, h, "X", pitch_cuello * w)
        rotar(arm, h, "Z", yaw_cuello * w)
        rotar(arm, h, "Y", roll_cuello * w)
    rotar(arm, "head", "X", pitch_cabeza)
    rotar(arm, "head", "Z", yaw_cabeza)
    rotar(arm, "head", "Y", roll_cabeza)


def mover_escapula(arm: bpy.types.Object, suf: str, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0,
                   rx: float = 0.0, ry: float = 0.0, rz: float = 0.0):
    """Desliza y rota la escápula flotante siguiendo la curvatura cónica del tórax."""
    if dx or dy or dz:
        desplazar_armature(arm, f"scapula_slide{suf}", Vector((dx, dy, dz)))
    if rx or ry or rz:
        # Local X está alineado a la normal del cono costal: retraer (+rx) abre sobre costillas 3-5,
        # protraer (-rx) abraza el frente estrecho de costillas 1-2 sin despegarse ni clavarse.
        rotar_local(arm, f"scapula{suf}", rx=rx, ry=ry, rz=rz)


def poner_orejas(arm: bpy.types.Object, yaw_out: float = 0.0, pitch_back: float = 0.0,
                 roll_flat: float = 0.0, asim: float = 0.0):
    """Control rápido de orejas vía `ear_base` (sin afectar el cráneo gracias a `ear_scutiform`)."""
    for suf, signo in ((".L", 1), (".R", -1)):
        h = f"ear_base{suf}"
        extra = asim if signo > 0 else -asim * 0.5
        rotar_local(arm, h, rx=pitch_back, ry=signo * (yaw_out + extra), rz=signo * roll_flat)


def poner_cola_curva(arm: bpy.types.Object, pitch_segs: list[float], yaw_segs: list[float] | None = None):
    """Aplica ángulos incrementales locales (o en espacio armature) a los 12 segmentos de la cola."""
    if yaw_segs is None:
        yaw_segs = [0.0] * 12
    for i in range(12):
        h = f"tail_{i + 1:02d}"
        rotar_local(arm, h, rx=pitch_segs[i], rz=yaw_segs[i])


def poner_cola_dirs(arm: bpy.types.Object, dirs_12: list[tuple[float, float, float]]):
    """Orienta cada uno de los 12 segmentos de cola según direcciones en espacio armature."""
    for i, d in enumerate(dirs_12, start=1):
        apuntar(arm, f"tail_{i:02d}", Vector(d))


def asentar_en_piso(arm: bpy.types.Object, objetos: list[bpy.types.Object], z_objetivo: float = 0.0,
                    mover_root: bool = True):
    """Mide el mínimo Z real de todas las mallas evaluadas y desplaza `root` (o `cog`) a `z_objetivo`."""
    deps = bpy.context.evaluated_depsgraph_get()
    min_z = 1e9
    for obj in objetos:
        if obj.type != "MESH" or obj.name.startswith("Ref_Ojo") or obj.name.startswith("Cartilago_"):
            continue
        ev = obj.evaluated_get(deps)
        mw = ev.matrix_world
        for v in ev.data.vertices:
            z = (mw @ v.co).z
            if z < min_z:
                min_z = z
    if min_z < 1e8:
        dz = z_objetivo - min_z
        desplazar_armature(arm, "root" if mover_root else "cog", Vector((0.0, 0.0, dz)))
        bpy.context.view_layer.update()


def _dir_cola_suave(p0, p1, n=12):
    return [Vector(p0).lerp(Vector(p1), i / (n - 1)) for i in range(n)]


# ================================================================================================
# CATÁLOGO DE LAS 16 POSES FELINAS TÍPICAS (ESTRUCTURA ÓSEA)
# ================================================================================================
def pose_01_parado_alerta(arm, objs):
    """01 · Parado neutro / alerta (postura de referencia anatómica)."""
    reposo(arm)
    curvar_cuello_cabeza(arm, pitch_cuello=-6, pitch_cabeza=4, yaw_cabeza=8)
    poner_orejas(arm, yaw_out=-8, pitch_back=-6)
    poner_cola_dirs(arm, [
        (0.0, 0.96, -0.25), (0.0, 0.92, -0.38), (0.0, 0.90, -0.44), (0.0, 0.92, -0.38),
        (0.0, 0.96, -0.24), (0.0, 0.99, -0.08), (0.0, 0.99,  0.10), (0.0, 0.96,  0.26),
        (0.0, 0.90,  0.42), (0.0, 0.82,  0.56), (0.0, 0.72,  0.68), (0.0, 0.62,  0.78),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_02_sentado_clasico(arm, objs):
    """02 · Sentado clásico (isquiones bajos, tarsos planos, torso erguido a ~52°, patas delanteras rectas)."""
    reposo(arm)
    # En un gato sentado real: pelvis baja atrás (z ~0.06), pecho alto (z ~0.23), patas delanteras verticales!
    mover_a(arm, "cog", Vector((0.0, 0.032, 0.162)), rx=-52.0)
    # Curva en "J": lumbar redondeada arriba (+26°), torácica alta verticalizada (-14°)
    curvar_columna(arm, flex_lum=26.0, flex_tor=-10.0)
    # Cuello sube recto y cabeza queda horizontal mirando al frente con leve gesto atento
    curvar_cuello_cabeza(arm, pitch_cuello=20.0, pitch_cabeza=22.0, yaw_cabeza=6.0)
    poner_orejas(arm, yaw_out=-8, pitch_back=-4)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Escápulas elevadas suavemente sobre la cruz sosteniendo el pecho erguido (pegadas al tórax)
        mover_escapula(arm, suf, dy=-0.003, dz=0.005, rx=6.0)
        # Patas delanteras rectas y casi juntas frente a los pies traseros
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.024, -0.092, 0.011)))
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.032, 0.060, 0.155)))
        # Patas traseras: metatarsos planos al piso, rodillas bajas y ligeramente abiertas al costado
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.044, 0.026, 0.011)), rz=signo * 12.0)
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", -68.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.090, -0.080, 0.085)))

    # Cola apoyada en el suelo rodeando el costado izquierdo hacia las manos
    poner_cola_dirs(arm, [
        (0.45, 0.86, -0.18), (0.76, 0.64, -0.08), (0.96, 0.24, -0.02), (0.96, -0.26, 0.0),
        (0.80, -0.60, 0.0),  (0.54, -0.84, 0.0),  (0.24, -0.97, 0.0),  (-0.08, -0.99, 0.0),
        (-0.36, -0.93, 0.0), (-0.60, -0.80, 0.0), (-0.78, -0.62, 0.0), (-0.88, -0.46, 0.0),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_03_sentado_patas_estiradas(arm, objs):
    """03 · Sentado con patas delanteras estiradas hacia adelante (inclinado curioso)."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.036, 0.148)), rx=-36.0)
    curvar_columna(arm, flex_lum=26.0, flex_tor=6.0)
    curvar_cuello_cabeza(arm, pitch_cuello=4.0, pitch_cabeza=14.0)
    poner_orejas(arm, yaw_out=-14, pitch_back=-10)

    for suf, signo in ((".L", 1), (".R", -1)):
        mover_escapula(arm, suf, dy=-0.003, dz=0.002, rx=-3.0)
        # Brazos estirados largo hacia adelante en el piso
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.026, -0.235, 0.011)))
        rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -22.0)
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.034, -0.040, 0.145)))
        # Patas traseras plegadas en sentado
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.044, 0.032, 0.011)), rz=signo * 12.0)
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", -68.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.090, -0.080, 0.085)))

    poner_cola_dirs(arm, [
        (-0.35, 0.92, -0.16), (-0.62, 0.78, -0.08), (-0.80, 0.60, -0.02), (-0.90, 0.42, 0.0),
        (-0.96, 0.24, 0.0),   (-0.99, 0.06, 0.0),   (-0.98, -0.14, 0.0),  (-0.94, -0.34, 0.0),
        (-0.86, -0.50, 0.0),  (-0.74, -0.66, 0.0),  (-0.60, -0.80, 0.0),  (-0.46, -0.88, 0.0),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_04_esfinge_pan(arm, objs):
    """04 · Esfinge / 'Pan' (Loaf — decúbito esternal nivelado, antebrazos y manos metidos bajo el pecho)."""
    reposo(arm)
    # FK limpio en las 4 patas para plegar tanto delanteras ("pan") como traseras pegadas a los flancos
    set_ik(arm, 0.0, 0.0, 0.0, 0.0, scapula_track=0.0)
    mover_a(arm, "cog", Vector((0.0, 0.010, 0.105)), rx=-4.0)
    curvar_columna(arm, flex_lum=10.0, flex_tor=4.0)
    curvar_cuello_cabeza(arm, pitch_cuello=14.0, pitch_cabeza=-12.0, yaw_cabeza=-6.0)
    poner_orejas(arm, yaw_out=6, pitch_back=4)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Escápulas abrazan el tórax; codo pegado a costillas, antebrazo dirigido al centro,
        # carpo en flexión palmar pura (local X, 0 desv. lateral Z) metiendo las manos sin cruzarse!
        mover_escapula(arm, suf, dx=signo * 0.002, dy=-0.002, dz=0.004, rx=4.0)
        apuntar(arm, f"humerus{suf}", Vector((signo * 0.18, 0.86, -0.46)))
        apuntar(arm, f"forearm{suf}", Vector((-signo * 0.24, -0.95, -0.18)))
        rotar_local(arm, f"carpus{suf}", rx=110.0, ry=signo * 12.0, rz=0.0)
        rotar_local(arm, f"paw_front{suf}", rx=32.0)

        # Patas traseras completamente recogidas junto al flanco (fémur adelante, tibia atrás, metatarso plano adelante)
        apuntar(arm, f"thigh{suf}", Vector((signo * 0.30, -0.90, -0.32)))
        apuntar(arm, f"shin{suf}",  Vector((-signo * 0.10, 0.90, -0.42)))
        apuntar(arm, f"hock{suf}",  Vector((signo * 0.08, -0.99, -0.06)))
        apuntar(arm, f"paw_back{suf}", Vector((signo * 0.08, -0.99, 0.0)))

    poner_cola_dirs(arm, [
        (0.48, 0.86, -0.14), (0.80, 0.58, -0.06), (0.97, 0.20, -0.02), (0.94, -0.32, 0.0),
        (0.76, -0.65, 0.0),  (0.48, -0.88, 0.0),  (0.18, -0.98, 0.0),  (-0.12, -0.99, 0.0),
        (-0.36, -0.93, 0.0), (-0.54, -0.84, 0.0), (-0.68, -0.73, 0.0), (-0.78, -0.62, 0.0),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_05_acostado_lado(arm, objs):
    """05 · Acostado de costado relajado (decúbito lateral derecho, extremidades sueltas)."""
    reposo(arm)
    set_ik(arm, 0.0, 0.0, 0.0, 0.0, scapula_track=0.0)
    # 1) Primero posamos la columna, cuello, patas y cola en el marco natural del gato (aún horizontal)
    curvar_columna(arm, flex_lum=20.0, flex_tor=16.0)
    curvar_cuello_cabeza(arm, pitch_cuello=16.0, yaw_cuello=-10.0, pitch_cabeza=6.0)
    poner_orejas(arm, yaw_out=14, pitch_back=8)

    for suf, signo, k in ((".L", 1, 1.0), (".R", -1, 0.72)):
        apuntar(arm, f"humerus{suf}", Vector((signo * 0.10, -0.25 * k, -0.96)))
        apuntar(arm, f"forearm{suf}", Vector((signo * 0.08, -0.62 * k, -0.78)))
        apuntar(arm, f"carpus{suf}",  Vector((signo * 0.06, -0.75 * k, -0.66)))
        apuntar(arm, f"paw_front{suf}", Vector((signo * 0.04, -0.65, -0.76)))

        apuntar(arm, f"thigh{suf}", Vector((signo * 0.12, -0.48 * k, -0.86)))
        apuntar(arm, f"shin{suf}",  Vector((signo * 0.08, 0.45 * k, -0.88)))
        apuntar(arm, f"hock{suf}",  Vector((signo * 0.06, -0.42 * k, -0.90)))
        apuntar(arm, f"paw_back{suf}", Vector((signo * 0.04, -0.62, -0.78)))

    poner_cola_dirs(arm, [
        (0.0, 0.96, -0.26), (0.0, 0.94, -0.34), (0.0, 0.92, -0.38), (0.0, 0.92, -0.38),
        (0.0, 0.94, -0.34), (0.0, 0.96, -0.26), (0.0, 0.98, -0.16), (0.0, 0.99, -0.06),
        (0.0, 0.99,  0.04), (0.0, 0.98,  0.14), (0.0, 0.96,  0.24), (0.0, 0.94,  0.34),
    ])
    # 2) AL FINAL volcamos todo el esqueleto 85° sobre su costado derecho
    mover_a(arm, "cog", Vector((0.0, 0.0, 0.065)), rx=0.0, ry=85.0, rz=0.0)
    asentar_en_piso(arm, objs, 0.002)


def pose_06_durmiendo_enroscado(arm, objs):
    """06 · Durmiendo enroscado ('Croissant' — ovillo plano cerrado con cabeza hacia la cola)."""
    reposo(arm)
    set_ik(arm, 0.0, 0.0, 0.0, 0.0, scapula_track=0.0)
    # 1) Patas recogidas planas bajo el cuerpo (en marco neutro antes de enroscar; carpo palmar puro)
    for suf, signo in ((".L", 1), (".R", -1)):
        mover_escapula(arm, suf, dx=signo * 0.002, dy=-0.002, dz=0.004, rx=4.0)
        apuntar(arm, f"humerus{suf}", Vector((signo * 0.18, 0.85, -0.48)))
        apuntar(arm, f"forearm{suf}", Vector((-signo * 0.22, -0.95, -0.18)))
        rotar_local(arm, f"carpus{suf}", rx=108.0, ry=signo * 10.0, rz=0.0)
        rotar_local(arm, f"paw_front{suf}", rx=30.0)

        apuntar(arm, f"thigh{suf}", Vector((signo * 0.30, -0.88, -0.36)))
        apuntar(arm, f"shin{suf}",  Vector((-signo * 0.10, 0.92, -0.36)))
        apuntar(arm, f"hock{suf}",  Vector((signo * 0.10, -0.99, -0.04)))
        apuntar(arm, f"paw_back{suf}", Vector((signo * 0.10, -0.99, 0.0)))

    # 2) Enroscar columna dentro de `columna_flex_lat_max` (<= 9.6°/lumbar, <= 14.3°/torácico)
    #    y completar el cierre del ovillo con cuello cervical muy flexible y cabeza apoyada
    curvar_columna(arm, flex_lum=12.0, flex_tor=14.0, lat_lum=32.0, lat_tor=56.0, twist_tor=10.0)
    for i, (dz, rx_loc) in enumerate(((24.0, 12.0), (24.0, 12.0), (22.0, 10.0), (20.0, 8.0)), start=1):
        rotar(arm, f"neck_{i}", "Z", dz)
        rotar_local(arm, f"neck_{i}", rx=-rx_loc)
    rotar(arm, "head", "Z", 26.0)
    rotar_local(arm, "head", rx=-10.0, ry=20.0)
    poner_orejas(arm, yaw_out=18, pitch_back=12)

    # 3) Cola rodeando el círculo por el lado izquierdo (+X) hasta abrazar la cara
    poner_cola_dirs(arm, [
        (0.45, 0.88, -0.14), (0.76, 0.64, -0.06), (0.96, 0.26, -0.02), (0.97, -0.22, 0.0),
        (0.82, -0.57, 0.0),  (0.54, -0.84, 0.0),  (0.18, -0.98, 0.0),  (-0.20, -0.98, 0.0),
        (-0.56, -0.83, 0.0), (-0.82, -0.57, 0.0), (-0.96, -0.28, 0.0), (-0.99, 0.06, 0.0),
    ])

    mover_a(arm, "cog", Vector((0.0, 0.0, 0.075)), rx=0.0, ry=8.0, rz=0.0)
    asentar_en_piso(arm, objs, 0.002)


def pose_07_panza_arriba(arm, objs):
    """07 · Durmiendo panza arriba ('Belly-up' — torsión helicoidal pelvis/tórax, patas relajadas al aire)."""
    reposo(arm)
    set_ik(arm, 0.0, 0.0, 0.0, 0.0, scapula_track=0.0)
    # Pelvis apoyada en 120° y columna tuerce +58° -> caja torácica y esternón boca arriba hacia el techo!
    mover_a(arm, "cog", Vector((0.0, 0.0, 0.068)), rx=0.0, ry=120.0, rz=0.0)
    curvar_columna(arm, flex_lum=-14.0, flex_tor=-12.0, lat_lum=-14.0, lat_tor=-16.0,
                   twist_lum=28.0, twist_tor=32.0)
    curvar_cuello_cabeza(arm, pitch_cuello=-12.0, yaw_cuello=-16.0, roll_cuello=14.0,
                         pitch_cabeza=-14.0, yaw_cabeza=-12.0)
    poner_orejas(arm, yaw_out=22, pitch_back=12)

    # Manitas dobladas sueltas al aire ("manitos de conejo") y patas traseras relajadas
    for suf, signo in ((".L", 1), (".R", -1)):
        rotar_local(arm, f"scapula{suf}", rx=-2.0)
        rotar_local(arm, f"humerus{suf}", rx=-38.0, rz=-signo * 24.0)
        rotar_local(arm, f"forearm{suf}", rx=96.0)
        rotar_local(arm, f"carpus{suf}", rx=74.0)
        rotar_local(arm, f"paw_front{suf}", rx=28.0)

        rotar_local(arm, f"thigh{suf}", rx=12.0, rz=signo * 28.0)
        rotar_local(arm, f"shin{suf}", rx=-28.0)
        rotar_local(arm, f"hock{suf}", rx=20.0)

    poner_cola_curva(arm,
                     pitch_segs=[-10, -8, -4, 0, 4, 8, 10, 10, 8, 6, 4, 2],
                     yaw_segs=[10, 12, 12, 10, 8, 6, 4, 2, 0, -2, -4, -4])
    asentar_en_piso(arm, objs, 0.002)


def pose_08_estiramiento_delantero(arm, objs):
    """08 · Estiramiento delantero ('Yoga' — esternón casi al piso, manos muy adelante, grupa y cola altas)."""
    reposo(arm)
    # Pecho muy bajo adelante, grupa bien alta atrás (alcance IK 0.0 mm con manos apoyadas en suelo)
    mover_a(arm, "cog", Vector((0.0, 0.012, 0.140)), rx=32.0)
    curvar_columna(arm, flex_lum=-22.0, flex_tor=-34.0)
    curvar_cuello_cabeza(arm, pitch_cuello=-16.0, pitch_cabeza=6.0)
    poner_orejas(arm, yaw_out=10, pitch_back=8)

    for suf, signo in ((".L", 1), (".R", -1)):
        mover_escapula(arm, suf, dy=-0.006, dz=0.004, rx=-8.0)
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.028, -0.312, 0.011)))
        rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -68.0)  # antebrazos descansando casi rasos al piso
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.036, -0.145, 0.045)))
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.032, 0.165, 0.011)))
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", 16.0)

    poner_cola_dirs(arm, [
        (0.0, 0.45, 0.89), (0.0, 0.25, 0.96), (0.0, 0.10, 0.99), (0.0, 0.02, 1.00),
        (0.0, 0.00, 1.00), (0.0, -0.05, 0.99), (0.0, -0.14, 0.99), (0.0, -0.24, 0.97),
        (0.0, -0.34, 0.94), (0.0, -0.44, 0.90), (0.0, -0.52, 0.85), (0.0, -0.58, 0.81),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_09_estiramiento_vertical(arm, objs):
    """09 · Estiramiento hacia arriba (bipedestación rascando/alcanzando una pared o puerta)."""
    reposo(arm)
    # Delanteras en FK estiradas hacia arriba; traseras en IK firmes en el suelo
    set_ik(arm, front_l=0.0, front_r=0.0, back_l=1.0, back_r=1.0, scapula_track=0.0)
    mover_a(arm, "cog", Vector((0.0, 0.088, 0.260)), rx=-66.0)
    curvar_columna(arm, flex_lum=-14.0, flex_tor=-12.0)  # columna bien estirada hacia el cielo
    curvar_cuello_cabeza(arm, pitch_cuello=10.0, pitch_cabeza=24.0)
    poner_orejas(arm, yaw_out=-6, pitch_back=-8)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Escápulas y brazos extendidos completamente hacia arriba-adelante
        mover_escapula(arm, suf, rx=-3.0)
        rotar(arm, f"humerus{suf}", "X", -78.0)
        rotar(arm, f"forearm{suf}", "X", -28.0)
        rotar(arm, f"carpus{suf}", "X", 18.0)
        rotar(arm, f"paw_front{suf}", "X", 22.0)

        # Patas traseras erguidas de puntillas / tarsos elevados
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.036, 0.132, 0.011)))
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", 22.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.052, -0.060, 0.170)))

    # Cola hacia atrás y abajo actuando de trípode / contrapeso
    poner_cola_dirs(arm, [
        (0.0, 0.82, -0.56), (0.0, 0.88, -0.46), (0.0, 0.94, -0.34), (0.0, 0.98, -0.18),
        (0.0, 1.00, -0.04), (0.0, 1.00,  0.04), (0.0, 0.99,  0.12), (0.0, 0.97,  0.22),
        (0.0, 0.94,  0.32), (0.0, 0.90,  0.42), (0.0, 0.85,  0.52), (0.0, 0.80,  0.60),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_10_acecho_agazapado(arm, objs):
    """10 · Acecho / agazapado (cuerpo raso, escápulas sobresaliendo muy por encima de la columna)."""
    reposo(arm)
    mover_a(arm, "cog", Vector((0.0, 0.012, 0.130)), rx=3.0)
    curvar_columna(arm, flex_lum=6.0, flex_tor=-4.0)
    # Cabeza baja en línea con el lomo, mirada fija al frente
    curvar_cuello_cabeza(arm, pitch_cuello=24.0, pitch_cabeza=-24.0)
    poner_orejas(arm, yaw_out=-16, pitch_back=-10)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Al acechar, las escápulas se elevan sobre la cruz manteniendo contacto deslizado sobre costillas
        mover_escapula(arm, suf, dx=signo * 0.003, dy=-0.003, dz=0.006, rx=8.0)
        dy_f = -0.025 if signo > 0 else 0.015  # un paso adelantado en sigilo
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.030, -0.135 + dy_f, 0.011)))
        rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -22.0)
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.046, 0.040, 0.140)))

        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.036, 0.118, 0.011)))
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", -36.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.068, -0.055, 0.125)))

    # Cola baja pegada al piso con la punta oscilando lateralmente
    poner_cola_dirs(arm, [
        (0.0, 0.90, -0.44), (0.0, 0.94, -0.34), (0.0, 0.98, -0.20), (0.0, 1.00, -0.06),
        (0.04, 0.99, 0.00), (0.12, 0.99, 0.02), (0.22, 0.97, 0.04), (0.32, 0.94, 0.06),
        (0.42, 0.90, 0.08), (0.48, 0.87, 0.12), (0.50, 0.85, 0.16), (0.48, 0.85, 0.22),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_11_salto_carga(arm, objs):
    """11 · Salto: carga e impulso (patas traseras en Z explosiva, tren delantero despegando)."""
    reposo(arm)
    set_ik(arm, front_l=0.0, front_r=0.0, back_l=1.0, back_r=1.0, scapula_track=0.0)
    # Cuerpo impulsándose hacia arriba-adelante a ~32° desde los cuartos traseros comprimidos (cadera >= 36°)
    mover_a(arm, "cog", Vector((0.0, 0.045, 0.178)), rx=-31.0)
    curvar_columna(arm, flex_lum=12.0, flex_tor=-10.0)
    curvar_cuello_cabeza(arm, pitch_cuello=14.0, pitch_cabeza=14.0)
    poner_orejas(arm, yaw_out=-10, pitch_back=-6)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Manos despegadas y plegadas bajo el pecho/hombro listas para estirarse en el salto
        mover_escapula(arm, suf, dy=-0.004, dz=0.004, rx=-4.0)
        apuntar(arm, f"humerus{suf}", Vector((signo * 0.08, 0.35, -0.92)))
        apuntar(arm, f"forearm{suf}", Vector((signo * 0.06, -0.92, 0.38)))
        apuntar(arm, f"carpus{suf}",  Vector((signo * 0.04, -0.86, -0.50)))
        apuntar(arm, f"paw_front{suf}", Vector((0.0, -0.78, -0.62)))
        # Patas traseras cargadas como resorte en Z empujando de puntillas
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.036, 0.148, 0.011)))
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", 8.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.058, -0.055, 0.135)))

    poner_cola_dirs(arm, [
        (0.0, 0.92, -0.38), (0.0, 0.96, -0.28), (0.0, 0.98, -0.18), (0.0, 0.99, -0.10),
        (0.0, 1.00, -0.04), (0.0, 1.00,  0.00), (0.0, 1.00,  0.04), (0.0, 0.99,  0.10),
        (0.0, 0.98,  0.16), (0.0, 0.96,  0.22), (0.0, 0.94,  0.28), (0.0, 0.92,  0.34),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_12_salto_vuelo(arm, objs):
    """12 · Salto: en el aire (vuelo balístico suspendido en IK continuo, columna extendida, manos al frente)."""
    reposo(arm)
    # IK continuo en las 4 patas -> transición 100 % suave desde acecho y hacia caminata (0 snap FK/IK!)
    mover_a(arm, "cog", Vector((0.0, -0.015, 0.345)), rx=-10.0)
    curvar_columna(arm, flex_lum=-20.0, flex_tor=-12.0)  # dorsiflexión elástica en vuelo
    curvar_cuello_cabeza(arm, pitch_cuello=18.0, pitch_cabeza=-6.0)
    poner_orejas(arm, yaw_out=6, pitch_back=8)

    for suf, signo in ((".L", 1), (".R", -1)):
        # Escápulas adelantadas siguiendo el tórax; manos estiradas adelante-abajo con 0.0 mm error IK
        mover_escapula(arm, suf, dy=-0.003, dz=0.002, rx=-4.0)
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.026, -0.315, 0.345)), rx=18.0)
        rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -44.0)
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.034, -0.095, 0.320)))

        # Patas traseras extendidas atrás tras el impulso balístico (0.0 mm error IK y transición <= 16°)
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.030, 0.265, 0.165)), rx=44.0)
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", 50.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.044, 0.025, 0.235)))

    # Cola estirada atrás como timón aerodinámico
    poner_cola_dirs(arm, [
        (0.0, 0.98, 0.16), (0.0, 0.99, 0.12), (0.0, 1.00, 0.08), (0.0, 1.00, 0.04),
        (0.0, 1.00, 0.00), (0.0, 1.00, -0.02), (0.0, 1.00, -0.04), (0.0, 1.00, -0.04),
        (0.0, 1.00, -0.02), (0.0, 1.00, 0.02), (0.0, 0.99, 0.06), (0.0, 0.99, 0.10),
    ])
    # Vuelo suspendido: ~16 cm libres entre las puntas más bajas y el suelo
    asentar_en_piso(arm, objs, 0.16)


def pose_13_arco_defensivo(arm, objs):
    """13 · Arco defensivo / Halloween (cifosis extrema en puntillas, patas rígidas, bufido y orejas planas)."""
    reposo(arm)
    # Lomo muy alto en arco (Halloween) y las 4 patas rectas/tensas de puntillas (0.0 mm error IK)
    mover_a(arm, "cog", Vector((0.0, 0.022, 0.258)), rx=-36.0)
    curvar_columna(arm, flex_lum=44.0, flex_tor=38.0)
    curvar_cuello_cabeza(arm, pitch_cuello=-22.0, yaw_cuello=18.0,
                         pitch_cabeza=-16.0, yaw_cabeza=22.0, roll_cabeza=-8.0)
    rotar(arm, "jaw", "X", 42.0)
    poner_orejas(arm, yaw_out=48, pitch_back=32, roll_flat=42)

    for suf, signo in ((".L", 1), (".R", -1)):
        mover_escapula(arm, suf, dy=0.0, dz=-0.002, rx=5.5)
        mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.028, -0.095, 0.011)))
        rotar(arm, f"ctrl_wrist_pivot{suf}", "X", 14.0)
        mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.032, 0.055, 0.145)))
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.032, 0.115, 0.011)))
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", 22.0)

    # Cola en "U" invertida
    poner_cola_dirs(arm, [
        (0.0, 0.25,  0.96), (0.0, 0.12,  0.99), (0.0, 0.22,  0.97), (0.0, 0.45,  0.89),
        (0.0, 0.72,  0.69), (0.0, 0.92,  0.39), (0.0, 0.99,  0.06), (0.0, 0.94, -0.34),
        (0.0, 0.82, -0.57), (0.0, 0.68, -0.73), (0.0, 0.54, -0.84), (0.0, 0.42, -0.90),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_14_caminata_paso(arm, objs):
    """14 · Caminata a mitad de zancada (secuencia lateral, escápula adelantada, direct register)."""
    reposo(arm)
    # Ligero balanceo de peso hacia el lado derecho en apoyo y contrafase hombros/pelvis
    mover_a(arm, "cog", Vector((-0.006, 0.0, 0.212)), rx=1.0, ry=2.5, rz=-3.5)
    curvar_columna(arm, flex_lum=3.0, flex_tor=-2.0, lat_lum=7.0, lat_tor=-6.0, twist_tor=-5.0)
    curvar_cuello_cabeza(arm, pitch_cuello=-4.0, yaw_cuello=4.0, pitch_cabeza=4.0)
    poner_orejas(arm, yaw_out=-6, pitch_back=-4)

    # Pata delantera izquierda alcanza adelante (escápula desliza craneal abrazando costillas!)
    mover_escapula(arm, ".L", dy=-0.005, dz=0.002, rx=-5.0)
    mover_a(arm, "ik_paw_front.L", Vector((0.024, -0.195, 0.028)), rx=-18.0)
    rotar(arm, "ctrl_wrist_pivot.L", "X", -14.0)

    # Pata delantera derecha empujando atrás en contacto
    mover_escapula(arm, ".R", dx=-0.003, dy=0.002, dz=-0.001, rx=5.0)
    mover_a(arm, "ik_paw_front.R", Vector((-0.026, -0.055, 0.011)), rx=14.0)
    rotar(arm, "ctrl_wrist_pivot.R", "X", 18.0)

    # Pata trasera izquierda avanzando hacia la huella delantera izquierda (direct register)
    mover_a(arm, "ik_paw_back.L", Vector((0.024, 0.068, 0.016)), rx=-10.0)
    rotar(arm, "ctrl_hock_pivot.L", "X", -10.0)

    # Pata trasera derecha empujando atrás con corvejón extendido
    mover_a(arm, "ik_paw_back.R", Vector((-0.024, 0.218, 0.011)), rx=18.0)
    rotar(arm, "ctrl_hock_pivot.R", "X", 22.0)

    poner_cola_dirs(arm, [
        (-0.08, 0.95, 0.28), (-0.12, 0.94, 0.30), (-0.14, 0.94, 0.30), (-0.12, 0.95, 0.28),
        (-0.08, 0.96, 0.24), (-0.02, 0.98, 0.20), (0.04, 0.98, 0.18),  (0.10, 0.97, 0.18),
        (0.14, 0.96, 0.20),  (0.16, 0.95, 0.24),  (0.14, 0.94, 0.30),  (0.10, 0.92, 0.36),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_15_frotamiento_bunting(arm, objs):
    """15 · Frotamiento afectivo ('Bunting' — cabeza ladeada, columna en C lateral, cola en ?)."""
    reposo(arm)
    # Inclinación y desplazamiento de peso contra una superficie/pierna al costado izquierdo (+X)
    mover_a(arm, "cog", Vector((0.016, 0.0, 0.205)), rx=2.0, ry=-12.0, rz=6.0)
    # Gran curva lateral en "C" a lo largo de columna y cuello
    curvar_columna(arm, flex_lum=8.0, flex_tor=6.0, lat_lum=-16.0, lat_tor=-22.0, twist_tor=-10.0)
    # Cabeza gira y se ladea ofreciendo mejilla/sien/oreja al frote
    curvar_cuello_cabeza(arm, pitch_cuello=10.0, yaw_cuello=-18.0, roll_cuello=-14.0,
                         pitch_cabeza=-14.0, yaw_cabeza=-16.0, roll_cabeza=-28.0)
    poner_orejas(arm, yaw_out=22, pitch_back=18, roll_flat=16)

    # Pasos cortos con apoyo suave y ligera torsión
    mover_escapula(arm, ".L", dx=0.002, dy=-0.004, dz=0.004, rx=-3.0)
    mover_a(arm, "ik_paw_front.L", Vector((0.012, -0.142, 0.011)))
    mover_a(arm, "ik_paw_front.R", Vector((-0.032, -0.095, 0.011)))
    mover_a(arm, "ik_paw_back.L",  Vector((0.022,  0.125, 0.011)))
    mover_a(arm, "ik_paw_back.R",  Vector((-0.032, 0.168, 0.011)))

    # Cola erguida en signo de interrogación ("?") — saludo felino afectivo
    poner_cola_dirs(arm, [
        (0.0, 0.50, 0.86), (0.0, 0.24, 0.97), (0.0, 0.08, 0.99), (0.0, 0.02, 1.00),
        (0.0, 0.00, 1.00), (0.0, 0.00, 1.00), (0.0, -0.06, 0.99), (0.0, -0.22, 0.97),
        (0.0, -0.44, 0.89), (0.0, -0.64, 0.76), (0.0, -0.80, 0.60), (0.0, -0.88, 0.46),
    ])
    asentar_en_piso(arm, objs, 0.002)


def pose_16_acicalandose(arm, objs):
    """16 · Acicalándose ('Grooming' — sentado lamiendo pata delantera derecha levantada a la boca)."""
    reposo(arm)
    set_ik(arm, front_l=1.0, front_r=0.0, back_l=1.0, back_r=1.0, scapula_track=0.25)
    # Misma base erguida de sentado clásico, inclinando cuello y cabeza hacia la pata derecha levantada
    mover_a(arm, "cog", Vector((0.0, 0.034, 0.160)), rx=-50.0)
    curvar_columna(arm, flex_lum=26.0, flex_tor=-2.0, lat_tor=-10.0, twist_tor=8.0)
    curvar_cuello_cabeza(arm, pitch_cuello=34.0, yaw_cuello=-16.0, roll_cuello=10.0,
                         pitch_cabeza=26.0, yaw_cabeza=-12.0)
    rotar(arm, "jaw", "X", 16.0)
    poner_orejas(arm, yaw_out=14, pitch_back=8)

    # Pata delantera izquierda sostiene el cuerpo recta en el suelo
    mover_escapula(arm, ".L", dz=0.005, rx=6.0)
    mover_a(arm, "ik_paw_front.L", Vector((0.026, -0.094, 0.011)))
    mover_a(arm, "pole_elbow.L", Vector((0.038, 0.055, 0.155)))

    # Pata delantera derecha levantada y doblada frente a la boca en gesto clásico de lavado!
    mover_escapula(arm, ".R", dy=-0.004, dz=0.005, rx=-5.0)
    apuntar(arm, "humerus.R", Vector((-0.18, -0.45, -0.86)))
    apuntar(arm, "forearm.R", Vector((0.28, -0.68,  0.68)))
    apuntar(arm, "carpus.R",  Vector((0.36,  0.55,  0.75)))
    apuntar(arm, "paw_front.R", Vector((0.25, 0.78, 0.56)))

    for suf, signo in ((".L", 1), (".R", -1)):
        mover_a(arm, f"ik_paw_back{suf}", Vector((signo * 0.044, 0.028, 0.011)), rz=signo * 12.0)
        rotar(arm, f"ctrl_hock_pivot{suf}", "X", -68.0)
        mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.090, -0.080, 0.085)))

    poner_cola_dirs(arm, [
        (0.45, 0.86, -0.18), (0.76, 0.64, -0.08), (0.96, 0.24, -0.02), (0.96, -0.26, 0.0),
        (0.80, -0.60, 0.0),  (0.54, -0.84, 0.0),  (0.24, -0.97, 0.0),  (-0.08, -0.99, 0.0),
        (-0.36, -0.93, 0.0), (-0.60, -0.80, 0.0), (-0.78, -0.62, 0.0), (-0.88, -0.46, 0.0),
    ])
    asentar_en_piso(arm, objs, 0.002)


# Registro ordenado de todas las poses con sus metadatos de cámara para validación multi-ángulo
# cada entrada: (id, titulo_es, funcion, modo_camara_3)
# modo_camara_3: "trasera_34" | "cenital" | "frente"
CATALOGO_16_POSES = [
    ("01_parado_alerta",           "01 Parado alerta",            pose_01_parado_alerta,           "trasera_34"),
    ("02_sentado_clasico",         "02 Sentado clasico",          pose_02_sentado_clasico,         "frente"),
    ("03_sentado_patas_estiradas", "03 Sentado patas estiradas",  pose_03_sentado_patas_estiradas, "trasera_34"),
    ("04_esfinge_pan",             "04 Esfinge / Pan (Loaf)",     pose_04_esfinge_pan,             "frente"),
    ("05_acostado_lado",           "05 Acostado de costado",      pose_05_acostado_lado,           "cenital"),
    ("06_durmiendo_enroscado",     "06 Durmiendo enroscado",      pose_06_durmiendo_enroscado,     "cenital"),
    ("07_panza_arriba",            "07 Panza arriba (Belly-up)",  pose_07_panza_arriba,            "cenital"),
    ("08_estiramiento_delantero",  "08 Estiramiento delantero",   pose_08_estiramiento_delantero,  "trasera_34"),
    ("09_estiramiento_vertical",   "09 Estiramiento vertical",    pose_09_estiramiento_vertical,   "frente"),
    ("10_acecho_agazapado",        "10 Acecho agazapado",         pose_10_acecho_agazapado,        "frente"),
    ("11_salto_carga",             "11 Salto: carga / impulso",   pose_11_salto_carga,             "trasera_34"),
    ("12_salto_vuelo",             "12 Salto: en el aire",        pose_12_salto_vuelo,             "trasera_34"),
    ("13_arco_defensivo",          "13 Arco defensivo / bufido",  pose_13_arco_defensivo,          "frente"),
    ("14_caminata_paso",           "14 Caminata (paso medio)",    pose_14_caminata_paso,           "trasera_34"),
    ("15_frotamiento_bunting",     "15 Frotamiento (Bunting)",    pose_15_frotamiento_bunting,     "frente"),
    ("16_acicalandose",            "16 Acicalandose (Grooming)",  pose_16_acicalandose,            "frente"),
]
