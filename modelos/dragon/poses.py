"""Poses biomecánicas, expresiones, `capa_vida()` y acciones horneadas del Dragón Chino (30 fps).

Convenciones verificadas de signos locales en `Rig_Dragon`:
- `spine_01..08`, `neck_01..07`, `head`: `+X` sube (+Z), `-X` baja (-Z), `+Z` gira a izquierda (+X).
- `jaw`: `-X` ABRE la boca hacia abajo (usar helper `abrir_boca(arm, grados)`).
- `tail_01..15` (apuntan a `+Y`): `-X` sube (+Z), `+X` baja (-Z), `Z` ondula lateralmente.
- `grip_arm_L/R`, `grip_leg_L/R`: `+0.85` cierra los 5 dedos en garra, `-0.35` los abre en abanico.
"""
import math
import random

import bpy
from mathutils import Vector

from .rig import PROPS_DEFECTO


# ================================================================================================
# HELPERS ERGONÓMICOS
# ================================================================================================
def reset_pose(arm: bpy.types.Object):
    """Restablece todos los huesos y propiedades custom a su estado neutro de reposo."""
    for b in arm.pose.bones:
        b.location = (0.0, 0.0, 0.0)
        b.rotation_euler = (0.0, 0.0, 0.0)
        b.scale = (1.0, 1.0, 1.0)
    for k, v in PROPS_DEFECTO.items():
        arm[k] = float(v)
    arm.update_tag()


def abrir_boca(arm: bpy.types.Object, grados: float, snarl: float = 0.0):
    """Abre la mandíbula `grados` (0..55°) y opcionalmente retrae el labio superior (`snarl`)."""
    g = max(-3.0, min(56.0, float(grados)))
    arm.pose.bones["jaw"].rotation_euler.x = -math.radians(g)
    if snarl > 0.0:
        arm["snarl_roar"] = float(snarl)


def mirar_a(arm: bpy.types.Object, punto_mundo: Vector):
    """Apunta `ctrl_eye_target` hacia `punto_mundo` (con `eye_track_influence = 1.0`)."""
    arm["eye_track_influence"] = 1.0
    pb = arm.pose.bones["ctrl_eye_target"]
    p_local = arm.matrix_world.inverted() @ Vector(punto_mundo)
    pb.location = p_local - pb.bone.head_local


def ondular_bigotes(arm: bpy.types.Object, fase: float = 0.0, amplitud_deg: float = 12.0):
    """Ondula de forma fluida los 5 segmentos de ambos bigotes largos (`lóngxū`)."""
    pb = arm.pose.bones
    for suf, signo in ((".L", 1.0), (".R", -1.0)):
        for k in range(1, 6):
            ang_z = math.radians(amplitud_deg * (0.4 + 0.22 * k) * math.sin(fase - k * 0.75)) * signo
            ang_x = math.radians(amplitud_deg * 0.55 * math.cos(fase * 0.8 - k * 0.65))
            pb[f"whisker_{k:02d}{suf}"].rotation_euler = (ang_x, 0.0, ang_z)


def _key_pose_completa(arm: bpy.types.Object, frame: int, props: list[str] | None = None):
    for b in arm.pose.bones:
        b.keyframe_insert("location", frame=frame)
        b.keyframe_insert("rotation_euler", frame=frame)
        b.keyframe_insert("scale", frame=frame)
    for k in (props or list(PROPS_DEFECTO.keys())):
        arm.keyframe_insert(f'["{k}"]', frame=frame)


# ================================================================================================
# POSES ESTÁTICAS PRINCIPALES
# ================================================================================================
def pose_reposo(arm: bpy.types.Object, humo_sutil: float = 0.0):
    """Postura noble y alerta apoyada en las 4 manitos, con leve ondulación serpentina natural."""
    reset_pose(arm)
    pb = arm.pose.bones
    # Leve S horizontal sutil para romper la rigidez simétrica
    for i, gz in enumerate((2, 3, 2, 0, -2, -3, -2, 0), start=1):
        pb[f"spine_{i:02d}"].rotation_euler.z = math.radians(gz)
    for i, gz in enumerate((2, 3, 2, 0, -2, -2, -1), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(gz)
    for i in range(1, 16):
        pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(6.5 * math.sin(i * 0.42))
    ondular_bigotes(arm, fase=0.4, amplitud_deg=6.0)
    arm["pupil_dilation"] = 0.25
    if humo_sutil > 0.0:
        arm["smoke_nostril_L"] = humo_sutil
        arm["smoke_nostril_R"] = humo_sutil
    arm.update_tag()


def pose_vuelo_serpentino(arm: bpy.types.Object, fase: float = 0.0):
    """Pose clásica de dragón chino volando en S en 3D (como `ref_01_muro_nueve_dragones.jpg`)."""
    reset_pose(arm)
    pb = arm.pose.bones
    for k in ("ik_arm_L", "ik_arm_R", "ik_leg_L", "ik_leg_R"):
        arm[k] = 0.0
    pb["cog"].location = (0.0, 0.0, 0.72)

    # Ondulación sinuosa vertical y lateral de columna, cuello y cola
    for i in range(1, 9):
        t = i / 8.0
        pb[f"spine_{i:02d}"].rotation_euler.x = math.radians(15.0 * math.sin(fase + t * 2.0 * math.pi))
        pb[f"spine_{i:02d}"].rotation_euler.z = math.radians(16.0 * math.cos(fase + t * 2.0 * math.pi))
    for i in range(1, 8):
        t = i / 7.0
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(6.0 + 10.0 * math.sin(fase + 1.8 + t * 1.6 * math.pi))
        pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(-14.0 * math.sin(fase + t * 1.4 * math.pi))
    pb["head"].rotation_euler = (math.radians(-8.0), 0.0, math.radians(10.0))
    abrir_boca(arm, 26.0, snarl=0.55)
    arm["brow_angry"] = 0.55
    arm["smoke_nostril_L"] = 0.45
    arm["smoke_nostril_R"] = 0.45

    # Manitos recogidas con garras imperiales listas para atrapar la perla!
    for suf, signo, s_g in ((".L", 1.0, "L"), (".R", -1.0, "R")):
        pb[f"upper_arm{suf}"].rotation_euler = (math.radians(38.0), 0.0, math.radians(-18.0 * signo))
        pb[f"forearm{suf}"].rotation_euler = (math.radians(32.0), 0.0, 0.0)
        pb[f"hand{suf}"].rotation_euler = (math.radians(-18.0), 0.0, 0.0)
        arm[f"grip_arm_{s_g}"] = 0.62 if signo > 0 else 0.45

        pb[f"thigh{suf}"].rotation_euler = (math.radians(-26.0), 0.0, math.radians(-14.0 * signo))
        pb[f"shin{suf}"].rotation_euler = (math.radians(28.0), 0.0, 0.0)
        pb[f"foot{suf}"].rotation_euler = (math.radians(-15.0), 0.0, 0.0)
        arm[f"grip_leg_{s_g}"] = 0.55

    for i in range(1, 16):
        pb[f"tail_{i:02d}"].rotation_euler.x = math.radians(12.0 * math.sin(fase - i * 0.48))
        pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(17.0 * math.cos(fase - i * 0.45))

    ondular_bigotes(arm, fase=fase + 0.8, amplitud_deg=16.0)
    arm.update_tag()


def pose_acecho_puerta(arm: bpy.types.Object):
    """Cuello extendido hacia adelante y abajo husmeando con humo en las narinas (para puertas/interiores)."""
    reset_pose(arm)
    pb = arm.pose.bones
    pb["cog"].location = (0.0, -0.08, -0.10)
    for i, ang in enumerate((-7, -9, -10, -8, -5, -2, 2), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
        pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(3.0 * math.sin(i * 0.7))
    pb["head"].rotation_euler = (math.radians(22.0), 0.0, math.radians(-12.0))
    abrir_boca(arm, 8.0, snarl=0.15)
    arm["brow_curious"] = 0.70
    arm["nostril_flare"] = 0.85
    arm["smoke_nostril_L"] = 0.85
    arm["smoke_nostril_R"] = 0.85
    arm["pupil_dilation"] = 0.55
    for i in range(1, 16):
        pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(8.0 * math.sin(i * 0.38))
    ondular_bigotes(arm, fase=1.2, amplitud_deg=9.0)
    arm.update_tag()


def pose_aliento_fuego(arm: bpy.types.Object, intensidad: float = 1.0):
    """Postura dramática escupiendo una gran llamarada de fuego por la boca con garganta encendida."""
    reset_pose(arm)
    pb = arm.pose.bones
    pb["cog"].location = (0.0, 0.05, 0.06)
    # Pecho arqueado y cuello tenso proyectando la cabeza hacia adelante-arriba
    for i, ang in enumerate((3, 4, 4, 2, 0, -2, -4, -3), start=1):
        pb[f"spine_{i:02d}"].rotation_euler.x = math.radians(ang)
    for i, ang in enumerate((6, 8, 5, 0, -5, -7, -6), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
        pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(2.5 * math.sin(i * 0.8))
    pb["head"].rotation_euler = (math.radians(10.0), 0.0, math.radians(-6.0))
    abrir_boca(arm, 48.0, snarl=0.95)
    pb["tongue_02"].rotation_euler.x = math.radians(12.0)
    pb["tongue_03"].rotation_euler.x = math.radians(-16.0)
    pb["breathing"].scale = (1.14, 1.08, 1.14)

    # Manito izquierda ligeramente levantada en tensión fiera
    arm["ik_arm_L"] = 0.0
    pb["upper_arm.L"].rotation_euler = (math.radians(28.0), 0.0, math.radians(-12.0))
    pb["forearm.L"].rotation_euler = (math.radians(22.0), 0.0, 0.0)
    arm["grip_arm_L"] = 0.78
    arm["grip_arm_R"] = 0.35

    arm["brow_angry"] = 0.95
    arm["squint_L"] = 0.35
    arm["squint_R"] = 0.35
    arm["pupil_dilation"] = 0.10   # pupila rendija afilada por el brillo del fuego!
    arm["nostril_flare"] = 0.90
    arm["throat_inflate"] = 0.90
    arm["throat_glow"] = intensidad
    arm["fire_intensity"] = intensidad
    arm["fire_reach"] = 1.05
    arm["smoke_nostril_L"] = 0.35 * intensidad
    arm["smoke_nostril_R"] = 0.35 * intensidad
    for i in range(1, 16):
        pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(11.0 * math.sin(i * 0.45))
    ondular_bigotes(arm, fase=2.4, amplitud_deg=18.0)
    arm.update_tag()


def pose_enroscado(arm: bpy.types.Object):
    """Cuerpo enrollado en espiral protectora con cabeza erguida vigilante en el centro."""
    reset_pose(arm)
    pb = arm.pose.bones
    for k in ("ik_arm_L", "ik_arm_R", "ik_leg_L", "ik_leg_R"):
        arm[k] = 0.0
    pb["cog"].location = (0.0, 0.0, -0.26)
    for i in range(1, 9):
        pb[f"spine_{i:02d}"].rotation_euler.z = math.radians(18.0)
    for i, gz in enumerate((12, 8, 2, -6, -12, -14, -10), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(gz)
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(4.0 if i <= 4 else -2.0)
    pb["head"].rotation_euler = (math.radians(-6.0), 0.0, math.radians(-14.0))
    for i in range(1, 16):
        pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(-20.0)
        pb[f"tail_{i:02d}"].rotation_euler.x = math.radians(-3.0 if i < 6 else 1.5)
    for suf, signo, s_g in ((".L", 1.0, "L"), (".R", -1.0, "R")):
        pb[f"upper_arm{suf}"].rotation_euler = (math.radians(16.0), 0.0, math.radians(-10.0 * signo))
        pb[f"forearm{suf}"].rotation_euler = (math.radians(18.0), 0.0, 0.0)
        arm[f"grip_arm_{s_g}"] = 0.35
        pb[f"thigh{suf}"].rotation_euler = (math.radians(-18.0), 0.0, 0.0)
        pb[f"shin{suf}"].rotation_euler = (math.radians(22.0), 0.0, 0.0)
    arm["smoke_nostril_L"] = 0.35
    arm["smoke_nostril_R"] = 0.35
    ondular_bigotes(arm, fase=0.2, amplitud_deg=10.0)
    arm.update_tag()


def pose_cuello_arriba(arm: bpy.types.Object):
    """Cuello erguido rugiendo hacia el cielo (prueba de articulación cervical superior)."""
    reset_pose(arm)
    pb = arm.pose.bones
    for i, ang in enumerate((9, 11, 12, 11, 9, 7, 5), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
    pb["head"].rotation_euler.x = math.radians(14.0)
    abrir_boca(arm, 40.0, snarl=0.75)
    arm["throat_inflate"] = 0.80
    arm["throat_glow"] = 0.55
    arm["smoke_nostril_L"] = 0.60
    arm["smoke_nostril_R"] = 0.60
    ondular_bigotes(arm, fase=1.6, amplitud_deg=14.0)
    arm.update_tag()


def pose_cuello_abajo(arm: bpy.types.Object):
    """Cuello doblado hacia abajo examinando el suelo con mirada atenta."""
    reset_pose(arm)
    pb = arm.pose.bones
    for i, ang in enumerate((-8, -11, -12, -11, -8, -4, 0), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
    pb["head"].rotation_euler.x = math.radians(26.0)
    arm["brow_curious"] = 0.65
    arm["smoke_nostril_L"] = 0.40
    arm["smoke_nostril_R"] = 0.40
    ondular_bigotes(arm, fase=0.6, amplitud_deg=8.0)
    arm.update_tag()


# ================================================================================================
# CAPA DE VIDA DETERMINISTA
# ================================================================================================
def capa_vida(arm: bpy.types.Object, f_ini: int, f_fin: int, semilla: int = 1):
    """Agrega respiración torácica, parpadeos naturales, micro-ondulación de bigotes y humo sutil."""
    rng = random.Random(semilla)
    pb = arm.pose.bones

    # Respiración lenta cada ~75 cuadros (2,5 s) + hilitos sutiles de humo al exhalar
    for f in range(f_ini, f_fin + 1, 12):
        fase = (f - f_ini) * (2.0 * math.pi / 75.0)
        inh = 0.5 + 0.5 * math.sin(fase)
        pb["breathing"].scale = (1.0 + 0.06 * inh, 1.0 + 0.03 * inh, 1.0 + 0.06 * inh)
        pb["breathing"].keyframe_insert("scale", frame=f)
        # Al exhalar (sin(fase) < -0.2), sale un hilito suave de humo por las narinas
        exh = max(0.0, -math.sin(fase))
        arm["smoke_nostril_L"] = 0.28 * exh
        arm["smoke_nostril_R"] = 0.28 * exh
        arm.keyframe_insert('["smoke_nostril_L"]', frame=f)
        arm.keyframe_insert('["smoke_nostril_R"]', frame=f)

    # Parpadeos naturales cada 70–130 cuadros
    f = f_ini + rng.randint(25, 65)
    while f < f_fin - 8:
        for df, val in ((-1, 0.0), (2, 1.0), (3, 1.0), (6, 0.0)):
            arm["blink_L"] = val
            arm["blink_R"] = val
            arm.keyframe_insert('["blink_L"]', frame=f + df)
            arm.keyframe_insert('["blink_R"]', frame=f + df)
        f += rng.randint(70, 130)


# ================================================================================================
# HORNEADO DE BIBLIOTECA DE ACCIONES (30 fps)
# ================================================================================================
def _crear_accion(arm: bpy.types.Object, nombre: str) -> bpy.types.Action:
    if nombre in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[nombre])
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = act
    return act


def hornear_acciones_biblioteca(arm: bpy.types.Object) -> dict:
    """Hornea las 4 acciones principales del dragón en el `.blend` (30 fps)."""
    acciones = {}

    # 1. Ondulacion_Vuelo (60 cuadros, ciclo perfecto 2 s)
    act_v = _crear_accion(arm, "Ondulacion_Vuelo")
    for f in range(1, 61, 3):
        fase = 2.0 * math.pi * ((f - 1) / 60.0)
        pose_vuelo_serpentino(arm, fase=fase)
        _key_pose_completa(arm, f)
    pose_vuelo_serpentino(arm, fase=2.0 * math.pi)
    _key_pose_completa(arm, 61)
    act_v["fps"] = 30
    act_v["ciclo"] = True
    acciones["Ondulacion_Vuelo"] = act_v

    # 2. Caminata_Serpentina (48 cuadros, marcha reptiliana lateral-ondulante con las 4 manitos)
    act_c = _crear_accion(arm, "Caminata_Serpentina")
    pb = arm.pose.bones
    for f in range(1, 50, 3):
        u = ((f - 1) % 48) / 48.0
        th = 2.0 * math.pi * u
        reset_pose(arm)
        pb["cog"].location = (0.04 * math.sin(th), 0.0, 0.02 * math.cos(2.0 * th))
        # Flexión lateral de columna sincronizada con el alcance diagonal de las manitos
        for i in range(1, 9):
            pb[f"spine_{i:02d}"].rotation_euler.z = math.radians(6.5 * math.sin(th - i * 0.45))
        for i in range(1, 8):
            pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(-5.0 * math.sin(th - 0.8 + i * 0.25))
            pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(1.5 * math.sin(2.0 * th))
        for i in range(1, 16):
            pb[f"tail_{i:02d}"].rotation_euler.z = math.radians(11.0 * math.sin(th - i * 0.42))

        # Ciclo de 4 patas en fase reptiliana (arm.L=0, leg.R=0.25, arm.R=0.5, leg.L=0.75)
        for ctrl, phi, g_key in (
            ("ctrl_ik_arm.L", 0.00, "grip_arm_L"),
            ("ctrl_ik_leg.R", 0.25, "grip_leg_R"),
            ("ctrl_ik_arm.R", 0.50, "grip_arm_R"),
            ("ctrl_ik_leg.L", 0.75, "grip_leg_L"),
        ):
            p = (u + phi) % 1.0
            if p < 0.35:  # fase aérea (levanta manito y avanza)
                q = p / 0.35
                dy = 0.24 * (0.5 - q)
                dz = 0.12 * math.sin(math.pi * q)
                arm[g_key] = 0.35 * math.sin(math.pi * q)
            else:  # fase apoyo (empuja hacia atrás)
                q = (p - 0.35) / 0.65
                dy = -0.12 + 0.24 * q
                dz = 0.0
                arm[g_key] = 0.0
            pb[ctrl].location = (0.0, dy, dz)

        ondular_bigotes(arm, fase=th, amplitud_deg=10.0)
        arm["smoke_nostril_L"] = 0.20 + 0.15 * max(0.0, math.sin(th))
        arm["smoke_nostril_R"] = 0.20 + 0.15 * max(0.0, math.sin(th))
        _key_pose_completa(arm, f)
    act_c["fps"] = 30
    act_c["velocidad_mps"] = 0.55
    act_c["ciclo"] = True
    acciones["Caminata_Serpentina"] = act_c

    # 3. Aliento_De_Fuego (90 cuadros: inhalación + brillo garganta -> llamarada -> humo residual)
    act_f = _crear_accion(arm, "Aliento_De_Fuego")
    sec_fuego = [
        # (frame, neck_pitch, jaw_deg, snarl, throat_inf, throat_gl, fire_int, fire_r, smoke, blink)
        (1,   0.0,  0.0, 0.00, 0.00, 0.00, 0.00, 0.4, 0.20, 0.0),
        (18,  7.0,  6.0, 0.25, 0.85, 0.55, 0.00, 0.4, 0.85, 0.0),  # inhala profundo + hincha garganta
        (26,  9.0, 14.0, 0.65, 1.00, 1.00, 0.00, 0.5, 0.95, 0.2),  # carga incandescente
        (33, -3.0, 48.0, 0.95, 0.85, 1.00, 0.95, 0.9, 0.70, 0.0),  # ¡IGNICIÓN!
        (48, -4.0, 50.0, 1.00, 0.75, 1.00, 1.00, 1.15, 0.65, 0.0), # llamarada máxima sostenida
        (64, -2.0, 44.0, 0.90, 0.60, 0.85, 0.90, 1.05, 0.75, 0.0),
        (74,  1.0, 16.0, 0.35, 0.25, 0.35, 0.15, 0.6, 0.95, 0.0),  # apaga fuego, sale humo denso
        (82,  2.0,  0.0, 0.00, 0.00, 0.05, 0.00, 0.4, 0.80, 1.0),  # parpadeo satisfecho
        (90,  0.0,  0.0, 0.00, 0.00, 0.00, 0.00, 0.4, 0.30, 0.0),
    ]
    for f, np_deg, j_deg, sn, ti, tg, fi, fr, sm, bl in sec_fuego:
        reset_pose(arm)
        for i in range(1, 8):
            pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(np_deg * (0.6 + 0.1 * i))
            pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(3.0 * math.sin(f * 0.15 + i * 0.4))
        pb["head"].rotation_euler.x = math.radians(-np_deg * 0.6)
        pb["breathing"].scale = (1.0 + 0.14 * ti, 1.0 + 0.08 * ti, 1.0 + 0.14 * ti)
        abrir_boca(arm, j_deg, snarl=sn)
        pb["tongue_02"].rotation_euler.x = math.radians(10.0 * (j_deg / 50.0))
        pb["tongue_03"].rotation_euler.x = math.radians(-14.0 * (j_deg / 50.0))
        arm["brow_angry"] = sn
        arm["nostril_flare"] = sm
        arm["throat_inflate"] = ti
        arm["throat_glow"] = tg
        arm["fire_intensity"] = fi
        arm["fire_reach"] = fr
        arm["smoke_nostril_L"] = sm
        arm["smoke_nostril_R"] = sm
        arm["blink_L"] = bl
        arm["blink_R"] = bl
        arm["pupil_dilation"] = 0.10 if fi > 0.2 else 0.30
        ondular_bigotes(arm, fase=f * 0.22, amplitud_deg=10.0 + 10.0 * fi)
        _key_pose_completa(arm, f)
    act_f["fps"] = 30
    acciones["Aliento_De_Fuego"] = act_f

    # 4. Expresiones_Cabeza (120 cuadros: cuello arriba/abajo/giros, parpadeo, nictitante, boca, lengua)
    act_e = _crear_accion(arm, "Expresiones_Cabeza")
    sec_expr = [
        # (frame, neck_x, neck_z, head_x, head_z, jaw, snarl, blink, nict, pupil, brow_a, brow_c, smoke)
        (1,    0,   0,   0,   0,  0, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0, 0.15),
        (16,   9,   0,  12,   0,  6, 0.0, 0.0, 0.0, 0.20, 0.0, 0.7, 0.25),  # cuello arriba curioso
        (32,  -9,   0,  20,   0,  0, 0.0, 0.0, 0.0, 0.45, 0.0, 0.5, 0.65),  # cuello abajo olfateando
        (46,   0,  10,   0,  16,  0, 0.0, 1.0, 0.0, 0.30, 0.0, 0.0, 0.20),  # giro izq + parpadeo
        (52,   0,  10,   0,  16,  0, 0.0, 0.0, 0.0, 0.30, 0.0, 0.0, 0.20),
        (68,   0, -10,   0, -18, 12, 0.7, 0.0, 0.9, 0.15, 0.8, 0.0, 0.85),  # giro der + nictitante + resoplido
        (86,   3,   0,  -4,   0, 48, 0.95, 0.0, 0.0, 0.08, 0.95, 0.0, 0.50), # rugido mostrando dentadura!
        (102,  2,   0,  -2,   0, 32, 0.5, 0.0, 0.0, 0.65, 0.3, 0.0, 0.90),  # lengua afuera + pupila dilatada
        (120,  0,   0,   0,   0,  0, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0, 0.15),
    ]
    for f, nx, nz, hx, hz, jw, sn, bl, nc, pu, ba, bc, sm in sec_expr:
        reset_pose(arm)
        for i in range(1, 8):
            pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(nx)
            pb[f"neck_{i:02d}"].rotation_euler.z = math.radians(nz * 0.7)
        pb["head"].rotation_euler = (math.radians(hx), 0.0, math.radians(hz))
        abrir_boca(arm, jw, snarl=sn)
        if f == 102:
            pb["tongue_01"].location = (0.0, -0.06, 0.0)
            pb["tongue_02"].rotation_euler.x = math.radians(-14.0)
            pb["tongue_03"].rotation_euler.x = math.radians(-16.0)
        arm["blink_L"] = bl
        arm["blink_R"] = bl
        arm["nictitating_L"] = nc
        arm["nictitating_R"] = nc
        arm["pupil_dilation"] = pu
        arm["brow_angry"] = ba
        arm["brow_curious"] = bc
        arm["nostril_flare"] = sm
        arm["smoke_nostril_L"] = sm
        arm["smoke_nostril_R"] = sm
        ondular_bigotes(arm, fase=f * 0.14, amplitud_deg=11.0)
        _key_pose_completa(arm, f)
    act_e["fps"] = 30
    acciones["Expresiones_Cabeza"] = act_e

    arm.animation_data_clear()
    pose_reposo(arm)
    return acciones
