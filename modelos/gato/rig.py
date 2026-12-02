"""Rig biomecánico felino (Rig_Gato) para Blender 5.x, libre de ciclos de dependencia.

Características clave:
- Escala real 1:1 en metros, mirando hacia -Y, piso en Z = 0.
- Columna flexible de 6 segmentos + hueso `breathing` dedicado para respiración y jadeo.
- Cuello de 3 segmentos + `head` como padre directo de orejas (3 seg.), ojos, mandíbula y lengua.
- Patas delanteras con escápula flotante móvil (`scapula.L/.R`), IK de cadena única con Pole Target
  detrás del codo, control de muñeca y switch FK/IK limpio.
- Patas traseras con IK cuadrúpeda de 3 segmentos, Pole Target delante de la rodilla, control
  independiente del corvejón (`ctrl_hock_pivot.L/.R`) y switch FK/IK limpio.
- Cola de 10 segmentos en cadena FK limpia sin ciclos + control de erizado.
- Propiedades custom en el armature con drivers para parpadeo, entrecerrar, pupila, garras,
  expresión facial, contextura, erizado y switch FK/IK.
"""
import math
import bpy
from mathutils import Matrix, Vector

from . import anatomia as A

# Propiedades custom por defecto del rig (todas animables por keyframes)
PROPS_DEFECTO = {
    # Switches IK (1.0 = IK en pies apoyados, 0.0 = FK puro)
    "ik_front_L": 1.0,
    "ik_front_R": 1.0,
    "ik_back_L": 1.0,
    "ik_back_R": 1.0,
    # Seguimiento de mirada
    "eye_track_influence": 1.0,
    "head_look_influence": 0.0,
    # Expresión ocular y facial (conducen shape keys y shader del iris)
    "blink_L": 0.0,
    "blink_R": 0.0,
    "squint_L": 0.0,
    "squint_R": 0.0,
    "wide_eyes": 0.0,
    "tuerta_L": 0.0,
    "tuerta_R": 0.0,
    "pupil_dilation": 0.35,   # 0.0 = rendija vertical al sol, 1.0 = redonda dilatada
    "snarl_hiss": 0.0,        # 0.0 = neutro, 1.0 = bufido arrugando nariz y mostrando colmillos
    "whiskers_mood": 0.0,     # -1.0 = atrás (miedo/defensa), +1.0 = adelante (alerta/caza)
    # Morfología y defensa
    "contextura": 0.0,        # -1.0 = esbelto, 0.0 = doméstico medio, +1.0 = robusto
    "erizado": 0.0,           # 0.0 = pelaje liso, 1.0 = lomo y cola erizados (piloerección)
    "tail_puff": 0.0,         # 0.0 = cola normal, 1.0 = cola inflada
    # Garras retráctiles (0.0 = guardadas, 1.0 = extendidas para zarpazo)
    "claws_front_L": 0.0,
    "claws_front_R": 0.0,
    "claws_back_L": 0.0,
    "claws_back_R": 0.0,
}


def _agregar_driver_prop(arm_obj, destino, prop_destino: str, prop_arm: str,
                         expr: str = "v", index: int = -1):
    """Crea un driver en `destino.prop_destino` leído desde `arm_obj[prop_arm]`."""
    fc = destino.driver_add(prop_destino, index) if index >= 0 else destino.driver_add(prop_destino)
    drv = fc.driver
    drv.type = "SCRIPTED"
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    tgt = var.targets[0]
    tgt.id_type = "OBJECT"
    tgt.id = arm_obj
    tgt.data_path = f'["{prop_arm}"]'
    drv.expression = expr
    return fc


def _crear_hueso(edit_bones, nombre: str, head: Vector, tail: Vector,
                 padre=None, connect: bool = False, deform: bool = True,
                 roll_axis: Vector | None = None, coleccion_huesos=None):
    """Crea un EditBone alineado con head->tail y roll limpio."""
    b = edit_bones.new(nombre)
    b.head = head.copy()
    if (tail - head).length < 1e-5:
        b.tail = head + Vector((0.0, -0.02, 0.0))
    else:
        b.tail = tail.copy()
    b.use_deform = deform
    if padre is not None:
        b.parent = padre
        b.use_connect = connect
    if roll_axis is not None:
        b.align_roll(roll_axis)
    if coleccion_huesos is not None:
        coleccion_huesos.assign(b)
    return b


def construir_rig(coleccion, partes_malla: dict) -> bpy.types.Object:
    """Construye `Rig_Gato`, emparenta las mallas auxiliares y configura restricciones sin ciclos."""
    arm_data = bpy.data.armatures.new("Rig_Gato")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("Rig_Gato", arm_data)
    coleccion.objects.link(arm_obj)

    # Colecciones de huesos (Blender 5.x Bone Collections) para organización limpia
    bc_deform = arm_data.collections.new("Deform")
    bc_ctrl = arm_data.collections.new("Control")
    bc_ik = arm_data.collections.new("IK")
    bc_facial = arm_data.collections.new("Facial")

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # --- 1. Raíz y Centro de Masa ---
    root = _crear_hueso(eb, "root", Vector((0, 0, 0)), Vector((0, -0.10, 0)),
                        deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ctrl)
    cog = _crear_hueso(eb, "cog", Vector((0, -0.010, 0.215)), Vector((0, -0.080, 0.215)),
                       padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ctrl)

    # --- 2. Columna vertebral felina flexible (6 segmentos + respiración) ---
    C = A.COLUMNA
    pelvis = _crear_hueso(eb, "pelvis", C["pelvis"], C["lumbar_1"],
                          padre=cog, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    lum1 = _crear_hueso(eb, "spine_lumbar_1", C["lumbar_1"], C["lumbar_2"],
                        padre=pelvis, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    lum2 = _crear_hueso(eb, "spine_lumbar_2", C["lumbar_2"], C["thoracic_1"],
                        padre=lum1, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    tho1 = _crear_hueso(eb, "spine_thoracic_1", C["thoracic_1"], C["thoracic_2"],
                        padre=lum2, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    tho2 = _crear_hueso(eb, "spine_thoracic_2", C["thoracic_2"], C["chest"],
                        padre=tho1, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    chest = _crear_hueso(eb, "spine_chest", C["chest"], A.CUELLO_CABEZA["neck_1"],
                         padre=tho2, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)

    # Hueso de respiración/jadeo independiente en el interior del tórax
    _crear_hueso(eb, "breathing", Vector((0, -0.065, 0.195)), Vector((0, -0.065, 0.145)),
                 padre=tho1, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_deform)

    # --- 3. Cuello (3 seg.) y Cabeza (padre directo de orejas, ojos y mandíbula) ---
    N = A.CUELLO_CABEZA
    neck1 = _crear_hueso(eb, "neck_1", N["neck_1"], N["neck_2"],
                         padre=chest, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    neck2 = _crear_hueso(eb, "neck_2", N["neck_2"], N["neck_3"],
                         padre=neck1, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    neck3 = _crear_hueso(eb, "neck_3", N["neck_3"], N["occiput"],
                         padre=neck2, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
    head = _crear_hueso(eb, "head", N["occiput"], N["head_tip"],
                        padre=neck3, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)

    # Blanco de mirada opcional de cabeza (en espacio de root, sin ciclos)
    z_ojos = A.OJO_L["center"].z
    _crear_hueso(eb, "ctrl_head_look", Vector((0, -0.65, z_ojos)), Vector((0, -0.71, z_ojos)),
                 padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ctrl)

    # Mandíbula y lengua (padres directos bajo head/jaw)
    jaw = _crear_hueso(eb, "jaw", N["jaw_pivot"], N["jaw_tip"],
                       padre=head, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)
    t1 = _crear_hueso(eb, "tongue_1", N["tongue_root"], N["tongue_mid"],
                      padre=jaw, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)
    _crear_hueso(eb, "tongue_2", N["tongue_mid"], N["tongue_tip"],
                 padre=t1, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)

    # Control binocular de ojos (bajo head)
    eye_tgt = _crear_hueso(eb, "ctrl_eye_target", Vector((0, -0.52, A.OJO_L["center"].z)),
                           Vector((0, -0.56, A.OJO_L["center"].z)),
                           padre=head, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)

    # --- 4. Huesos bilaterales (.L / .R): Ojos, Orejas, Patas Delanteras y Traseras ---
    for suf, signo in ((".L", 1), (".R", -1)):
        # Ojo y blanco individual de mirada
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        _crear_hueso(eb, f"eye{suf}", ojo_c, ojo_c + Vector((0, -0.024, 0)),
                     padre=head, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)
        _crear_hueso(eb, f"ctrl_eye{suf}", Vector((ojo_c.x, -0.52, ojo_c.z)),
                     Vector((ojo_c.x, -0.55, ojo_c.z)),
                     padre=eye_tgt, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_facial)

        # Oreja de 3 segmentos (colgada directamente de HEAD!)
        E = A.lado(A.OREJA_L, signo)
        e_dir = (E["tip"] - E["base"]).normalized()
        eb1 = _crear_hueso(eb, f"ear_base{suf}", E["base"], E["mid"],
                           padre=head, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_facial)
        eb2 = _crear_hueso(eb, f"ear_mid{suf}", E["mid"], E["tip"],
                           padre=eb1, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_facial)
        _crear_hueso(eb, f"ear_tip{suf}", E["tip"], E["tip"] + e_dir * 0.014,
                     padre=eb2, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_facial)

        # --- Extremidad delantera (escápula móvil + cadena IK limpia en antebrazo) ---
        P = A.lado(A.PATA_DEL_L, signo)
        scap = _crear_hueso(eb, f"scapula{suf}", P["scapula_top"], P["shoulder"],
                            padre=tho2, deform=True, roll_axis=Vector((signo, 0, 0)), coleccion_huesos=bc_deform)
        hum = _crear_hueso(eb, f"humerus{suf}", P["shoulder"], P["elbow"],
                           padre=scap, connect=True, deform=True, roll_axis=Vector((0, 1, 0)), coleccion_huesos=bc_deform)
        farm = _crear_hueso(eb, f"forearm{suf}", P["elbow"], P["carpus"],
                            padre=hum, connect=True, deform=True, roll_axis=Vector((0, 1, 0)), coleccion_huesos=bc_deform)
        carp = _crear_hueso(eb, f"carpus{suf}", P["carpus"], P["paw_ball"],
                            padre=farm, connect=True, deform=True, roll_axis=Vector((0, 1, 0)), coleccion_huesos=bc_deform)
        paw_f = _crear_hueso(eb, f"paw_front{suf}", P["paw_ball"], P["toe_tip"],
                             padre=carp, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
        _crear_hueso(eb, f"claws_front{suf}", P["toe_tip"], P["toe_tip"] + Vector((0, -0.015, 0)),
                     padre=paw_f, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ctrl)

        # Controles IK delanteros (bajo root -> cero ciclos!)
        ik_pf = _crear_hueso(eb, f"ik_paw_front{suf}", P["paw_ball"], P["toe_tip"],
                             padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)
        # Mira de la escápula: sobre su eje en reposo, a la altura del piso, y viaja con la pata.
        # Así la escápula (sin unión ósea) acompaña el alcance de la mano sin moverse en reposo.
        eje_sc = (P["shoulder"] - P["scapula_top"]).normalized()
        mira = P["scapula_top"] + eje_sc * ((P["scapula_top"].z - P["paw_ball"].z) / -eje_sc.z)
        _crear_hueso(eb, f"ctrl_scapula_aim{suf}", mira, mira + Vector((0, -0.02, 0)),
                     padre=ik_pf, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)
        # Pivote de muñeca hijo de ik_paw_front (permite flexionar carpo o bajar muñeca en esfinge)
        wpiv = _crear_hueso(eb, f"ctrl_wrist_pivot{suf}", P["paw_ball"], P["carpus"],
                            padre=ik_pf, deform=False, roll_axis=Vector((0, 1, 0)), coleccion_huesos=bc_ik)
        _crear_hueso(eb, f"ik_wrist_target{suf}", P["carpus"], P["carpus"] + Vector((0, -0.02, 0)),
                     padre=wpiv, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)
        _crear_hueso(eb, f"pole_elbow{suf}", P["pole_elbow"], P["pole_elbow"] + Vector((0, 0.025, 0)),
                     padre=ik_pf, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)

        # --- Extremidad trasera (cadera + muslo + tibia IK + pivote de corvejón independiente) ---
        H = A.lado(A.PATA_TRAS_L, signo)
        thi = _crear_hueso(eb, f"thigh{suf}", H["hip"], H["knee"],
                           padre=pelvis, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_deform)
        shn = _crear_hueso(eb, f"shin{suf}", H["knee"], H["hock"],
                           padre=thi, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_deform)
        hck = _crear_hueso(eb, f"hock{suf}", H["hock"], H["paw_ball"],
                           padre=shn, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_deform)
        paw_b = _crear_hueso(eb, f"paw_back{suf}", H["paw_ball"], H["toe_tip"],
                             padre=hck, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
        _crear_hueso(eb, f"claws_back{suf}", H["toe_tip"], H["toe_tip"] + Vector((0, -0.015, 0)),
                     padre=paw_b, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ctrl)

        # Controles IK traseros (bajo root -> cero ciclos!)
        ik_pb = _crear_hueso(eb, f"ik_paw_back{suf}", H["paw_ball"], H["toe_tip"],
                             padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)
        hpiv = _crear_hueso(eb, f"ctrl_hock_pivot{suf}", H["paw_ball"], H["hock"],
                            padre=ik_pb, deform=False, roll_axis=Vector((0, -1, 0)), coleccion_huesos=bc_ik)
        _crear_hueso(eb, f"ik_hock_target{suf}", H["hock"], H["hock"] + Vector((0, 0.02, 0)),
                     padre=hpiv, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)
        _crear_hueso(eb, f"pole_knee{suf}", H["pole_knee"], H["pole_knee"] + Vector((0, -0.025, 0)),
                     padre=ik_pb, deform=False, roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_ik)

    # --- 5. Cola de 10 segmentos (cadena FK limpia sin ciclos) ---
    prev_tail = pelvis
    for i in range(1, len(A.COLA_PUNTOS)):
        tb = _crear_hueso(eb, f"tail_{i:02d}", A.COLA_PUNTOS[i - 1], A.COLA_PUNTOS[i],
                          padre=prev_tail, connect=(i > 1), deform=True,
                          roll_axis=Vector((0, 0, 1)), coleccion_huesos=bc_deform)
        prev_tail = tb

    bpy.ops.object.mode_set(mode="OBJECT")

    # --- 6. Propiedades custom con rangos UI ---
    for k, v in PROPS_DEFECTO.items():
        arm_obj[k] = float(v)
        ui = arm_obj.id_properties_ui(k)
        if k in ("whiskers_mood", "contextura"):
            ui.update(min=-1.0, max=1.0, soft_min=-1.0, soft_max=1.0)
        else:
            ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)

    # --- 7. Restricciones en Pose Mode (100 % DAG acíclico!) ---
    pb = arm_obj.pose.bones
    # Todas las rotaciones de pose en QUATERNION por estabilidad gimbal-free
    for b in pb:
        b.rotation_mode = "QUATERNION"

    # Mirada opcional de cabeza
    c_hlook = pb["head"].constraints.new("DAMPED_TRACK")
    c_hlook.name = "Mirada_Cabeza"
    c_hlook.target = arm_obj
    c_hlook.subtarget = "ctrl_head_look"
    c_hlook.track_axis = "TRACK_Y"
    _agregar_driver_prop(arm_obj, c_hlook, "influence", "head_look_influence")

    for suf, prop_suf in ((".L", "L"), (".R", "R")):
        # Mirada binocular de cada ojo
        c_eye = pb[f"eye{suf}"].constraints.new("DAMPED_TRACK")
        c_eye.name = "Mirada_Ojo"
        c_eye.target = arm_obj
        c_eye.subtarget = f"ctrl_eye{suf}"
        c_eye.track_axis = "TRACK_Y"
        _agregar_driver_prop(arm_obj, c_eye, "influence", "eye_track_influence")

        # --- IK Pata Delantera (cadena de 2: humerus + forearm -> ik_wrist_target) ---
        ik_f = pb[f"forearm{suf}"].constraints.new("IK")
        ik_f.name = "IK_Delantera"
        ik_f.target = arm_obj
        ik_f.subtarget = f"ik_wrist_target{suf}"
        ik_f.pole_target = arm_obj
        ik_f.pole_subtarget = f"pole_elbow{suf}"
        ik_f.pole_angle = math.radians(90.0)
        ik_f.chain_count = 2
        _agregar_driver_prop(arm_obj, ik_f, "influence", f"ik_front_{prop_suf}")

        # Escápula flotante: rota ~40 % hacia donde va la mano (alcance y empuje)
        dt_sc = pb[f"scapula{suf}"].constraints.new("DAMPED_TRACK")
        dt_sc.name = "Escapula_Sigue_Mano"
        dt_sc.target = arm_obj
        dt_sc.subtarget = f"ctrl_scapula_aim{suf}"
        dt_sc.track_axis = "TRACK_Y"
        dt_sc.influence = 0.4

        # Codo y rodilla son bisagras: sin giro en Y/Z y con su rango de movimiento real
        # (el solver IK ignora el constraint Limit Rotation; se usan los límites IK del hueso)
        _limitar_bisagra(arm_obj, f"forearm{suf}", f"humerus{suf}", 25.0, 165.0)
        _limitar_bisagra(arm_obj, f"shin{suf}", f"thigh{suf}", 25.0, 165.0)

        # Metacarpo apunta siempre hacia la bola de la pata
        dt_cf = pb[f"carpus{suf}"].constraints.new("DAMPED_TRACK")
        dt_cf.name = "Alinear_Metacarpo"
        dt_cf.target = arm_obj
        dt_cf.subtarget = f"ik_paw_front{suf}"
        dt_cf.track_axis = "TRACK_Y"
        _agregar_driver_prop(arm_obj, dt_cf, "influence", f"ik_front_{prop_suf}")

        # Pata delantera copia orientación del suelo/controlador
        cr_pf = pb[f"paw_front{suf}"].constraints.new("COPY_ROTATION")
        cr_pf.name = "Nivelar_Pata"
        cr_pf.target = arm_obj
        cr_pf.subtarget = f"ik_paw_front{suf}"
        cr_pf.target_space = "WORLD"
        cr_pf.owner_space = "WORLD"
        _agregar_driver_prop(arm_obj, cr_pf, "influence", f"ik_front_{prop_suf}")

        # --- IK Pata Trasera (cadena de 2: thigh + shin -> ik_hock_target) ---
        ik_b = pb[f"shin{suf}"].constraints.new("IK")
        ik_b.name = "IK_Trasera"
        ik_b.target = arm_obj
        ik_b.subtarget = f"ik_hock_target{suf}"
        ik_b.pole_target = arm_obj
        ik_b.pole_subtarget = f"pole_knee{suf}"
        ik_b.pole_angle = math.radians(-90.0)
        ik_b.chain_count = 2
        _agregar_driver_prop(arm_obj, ik_b, "influence", f"ik_back_{prop_suf}")

        # Metatarso apunta hacia la bola de la pata trasera
        dt_hb = pb[f"hock{suf}"].constraints.new("DAMPED_TRACK")
        dt_hb.name = "Alinear_Metatarso"
        dt_hb.target = arm_obj
        dt_hb.subtarget = f"ik_paw_back{suf}"
        dt_hb.track_axis = "TRACK_Y"
        _agregar_driver_prop(arm_obj, dt_hb, "influence", f"ik_back_{prop_suf}")

        # Pata trasera nivelada al piso/controlador
        cr_pb = pb[f"paw_back{suf}"].constraints.new("COPY_ROTATION")
        cr_pb.name = "Nivelar_Pata"
        cr_pb.target = arm_obj
        cr_pb.subtarget = f"ik_paw_back{suf}"
        cr_pb.target_space = "WORLD"
        cr_pb.owner_space = "WORLD"
        _agregar_driver_prop(arm_obj, cr_pb, "influence", f"ik_back_{prop_suf}")

        # Drivers de despliegue de garras retráctiles (deslizan hacia adelante +Y local del hueso de garras)
        _agregar_driver_prop(arm_obj, pb[f"claws_front{suf}"], "location", f"claws_front_{prop_suf}",
                             expr="0.011 * v", index=1)
        _agregar_driver_prop(arm_obj, pb[f"claws_back{suf}"], "location", f"claws_back_{prop_suf}",
                             expr="0.011 * v", index=1)

    # Drivers de inflado de cola (tail_puff) sobre escala X/Z local de tail_02..tail_10. Sin heredar
    # escala: si no, el inflado se multiplica segmento a segmento hacia la punta.
    for i in range(2, len(A.COLA_PUNTOS)):
        arm_obj.data.bones[f"tail_{i:02d}"].inherit_scale = "NONE"
        tb = pb[f"tail_{i:02d}"]
        for ax in (0, 2):
            _agregar_driver_prop(arm_obj, tb, "scale", "tail_puff", expr="1.0 + 0.55 * v", index=ax)

    # Verificar el pole_angle exacto de cada IK en reposo (evita cualquier torsión de rodilla/codo en reposo!)
    bpy.context.view_layer.update()
    _calibrar_pole_angles(arm_obj)

    # --- 8. Emparentar cuerpo y objetos auxiliares al rig ---
    cuerpo = partes_malla["cuerpo"]
    cuerpo.parent = arm_obj
    mod_arm = cuerpo.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True  # Dual Quaternion evita colapso en flexiones extremas!
    # Poner Armature ANTES de Subdivision para deformación más rápida y suave
    bpy.context.view_layer.objects.active = cuerpo
    bpy.ops.object.modifier_move_to_index(modifier=mod_arm.name, index=0)

    def colgar_de_hueso(obj, nombre_hueso: str):
        """Emparenta un objeto rígido a un hueso conservando su posición exacta en reposo."""
        hueso = arm_obj.data.bones[nombre_hueso]
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = nombre_hueso
        # Según AGENTS.md: inversa de la punta del hueso en reposo
        punta = arm_obj.matrix_world @ hueso.matrix_local @ Matrix.Translation((0.0, hueso.length, 0.0))
        obj.matrix_parent_inverse = punta.inverted()

    colgar_de_hueso(partes_malla["ojo_l"], "eye.L")
    colgar_de_hueso(partes_malla["ojo_r"], "eye.R")
    colgar_de_hueso(partes_malla["dientes"], "head")
    colgar_de_hueso(partes_malla["dientes_inf"], "jaw")

    colgar_de_hueso(partes_malla["garras"]["Garras_Del.L"], "claws_front.L")
    colgar_de_hueso(partes_malla["garras"]["Garras_Del.R"], "claws_front.R")
    colgar_de_hueso(partes_malla["garras"]["Garras_Tras.L"], "claws_back.L")
    colgar_de_hueso(partes_malla["garras"]["Garras_Tras.R"], "claws_back.R")

    # Lengua con Armature modifier (weighted a tongue_1 y tongue_2 en pesos.py)
    lengua = partes_malla["lengua"]
    lengua.parent = arm_obj
    mod_l = lengua.modifiers.new("Armature", "ARMATURE")
    mod_l.object = arm_obj

    bpy.context.view_layer.update()
    return arm_obj


def _limitar_bisagra(arm_obj, hueso: str, padre: str, ang_min: float, ang_max: float):
    """Bloquea Y/Z del hueso en el IK y limita su eje X al rango articular [ang_min, ang_max]
    (ángulo interno entre hueso y padre, 180° = recta; Jaeger 2007, Lascelles 2012)."""
    db = arm_obj.data.bones
    b, p = db[hueso], db[padre]
    eje_x = b.matrix_local.to_3x3().col[0].normalized()
    v_b = (b.tail_local - b.head_local).normalized()
    v_p = (p.head_local - p.tail_local).normalized()

    def angulo(rot_deg):
        v = Matrix.Rotation(math.radians(rot_deg), 3, eje_x) @ v_b
        return math.degrees(v.angle(v_p))

    reposo = angulo(0.0)
    signo = 1.0 if angulo(5.0) > reposo else -1.0  # signo de X que abre la articulación
    pbn = arm_obj.pose.bones[hueso]
    pbn.lock_ik_y = True
    pbn.lock_ik_z = True
    pbn.use_ik_limit_x = True
    lim_a, lim_b = signo * (ang_max - reposo), signo * (ang_min - reposo)
    pbn.ik_min_x = math.radians(min(lim_a, lim_b))
    pbn.ik_max_x = math.radians(max(lim_a, lim_b))


def _calibrar_pole_angles(arm_obj):
    """Ajusta automáticamente el `pole_angle` de cada IK para que el codo/rodilla en reposo
    coincida al milímetro con la posición de reposo anatómica (sin giro ni salto al activar IK)."""
    pb = arm_obj.pose.bones
    db = arm_obj.data.bones
    pares = [
        ("forearm.L", "IK_Delantera", "humerus.L"),
        ("forearm.R", "IK_Delantera", "humerus.R"),
        ("shin.L",    "IK_Trasera",   "thigh.L"),
        ("shin.R",    "IK_Trasera",   "thigh.R"),
    ]
    for hueso_ik, nombre_c, hueso_sup in pares:
        con = pb[hueso_ik].constraints[nombre_c]
        objetivo_tail = db[hueso_sup].tail_local.copy()  # posición exacta de codo o rodilla en reposo
        mejor_ang, mejor_err = 0.0, 1e9
        for deg in range(-180, 180, 5):
            con.pole_angle = math.radians(deg)
            bpy.context.view_layer.update()
            err = (pb[hueso_sup].tail - objetivo_tail).length
            if err < mejor_err:
                mejor_err, mejor_ang = err, deg
        # Búsqueda fina de 1° alrededor del óptimo
        base = mejor_ang
        for deg10 in range(base * 10 - 50, base * 10 + 51, 5):
            ang = deg10 / 10.0
            con.pole_angle = math.radians(ang)
            bpy.context.view_layer.update()
            err = (pb[hueso_sup].tail - objetivo_tail).length
            if err < mejor_err:
                mejor_err, mejor_ang = err, ang
        con.pole_angle = math.radians(mejor_ang)
    bpy.context.view_layer.update()
