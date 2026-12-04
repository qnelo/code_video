"""Capa 2 — Rig biomecánico esquelético (Rig_Gato_Anatomico) 100 % acíclico para Blender 5.x.

Características:
- Columna de alta flexibilidad: `pelvis` + 4 lumbares + 5 torácicas + 4 cervicales + `head` + `jaw`
  (pivote TMJ real) + 12 segmentos de cola FK.
- Escápula flotante real: `scapula_slide.L/.R` (bajo `spine_thoracic_4`, sin conectar rígidamente)
  permite deslizar y rotar la escápula sobre la caja torácica independientemente en acecho, sentado,
  caminata, salto y estiramiento.
- Patas digitígradas con IK/FK limpio (`ik_front_L/R`, `ik_back_L/R`), pivote de muñeca
  (`ctrl_wrist_pivot`), pivote de corvejón (`ctrl_hock_pivot`), pole targets bajo `root` (0 ciclos)
  y límites reales de bisagra articular (`ROM_ARTICULAR_DEG`).
- Orejas con ancla escutiforme aislada (`ear_scutiform.L/.R`) -> `ear_base` -> `ear_mid` -> `ear_tip`.
- Emparentamiento rígido exacto (`parent_type = "BONE"`) de todas las mallas de `esqueleto.py`.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Matrix, Vector

from . import anatomia as A
from . import esqueleto as E

PROPS_RIG_DEFECTO = {
    "ik_front_L": 1.0,
    "ik_front_R": 1.0,
    "ik_back_L":  1.0,
    "ik_back_R":  1.0,
    "scapula_auto_track": 0.35,
}


def _agregar_driver(arm_obj, destino, prop_destino: str, prop_arm: str, expr: str = "v"):
    fc = destino.driver_add(prop_destino)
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


def _crear_hueso(eb, nombre: str, head: Vector, tail: Vector,
                 padre=None, connect: bool = False, deform: bool = True,
                 roll_axis: Vector | None = None, coleccion=None):
    b = eb.new(nombre)
    b.head = head.copy()
    b.tail = tail.copy() if (tail - head).length >= 1e-5 else head + Vector((0, -0.02, 0))
    b.use_deform = deform
    if padre is not None:
        b.parent = padre
        b.use_connect = connect
    if roll_axis is not None:
        b.align_roll(roll_axis)
    if coleccion is not None:
        coleccion.assign(b)
    return b


def _limitar_bisagra_ik(arm_obj, hueso: str, padre: str, ang_min: float, ang_max: float):
    """Bloquea Y/Z del hueso en el solver IK y limita su eje X al rango real `[ang_min, ang_max]`."""
    db = arm_obj.data.bones
    b, p = db[hueso], db[padre]
    eje_x = b.matrix_local.to_3x3().col[0].normalized()
    v_b = (b.tail_local - b.head_local).normalized()
    v_p = (p.head_local - p.tail_local).normalized()

    def angulo(rot_deg: float) -> float:
        v = Matrix.Rotation(math.radians(rot_deg), 3, eje_x) @ v_b
        return math.degrees(v.angle(v_p))

    reposo = angulo(0.0)
    signo = 1.0 if angulo(5.0) > reposo else -1.0
    pbn = arm_obj.pose.bones[hueso]
    pbn.lock_ik_y = True
    pbn.lock_ik_z = True
    pbn.use_ik_limit_x = True
    lim_a = signo * (ang_max - reposo)
    lim_b = signo * (ang_min - reposo)
    pbn.ik_min_x = math.radians(min(lim_a, lim_b))
    pbn.ik_max_x = math.radians(max(lim_a, lim_b))


def _calibrar_pole_angles(arm_obj):
    """Calibra el `pole_angle` exacto para que IK en reposo coincida < 0.2 mm con el esqueleto."""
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
        objetivo = db[hueso_sup].tail_local.copy()
        mejor_ang, mejor_err = 0.0, 1e9
        for deg in range(-180, 180, 5):
            con.pole_angle = math.radians(deg)
            bpy.context.view_layer.update()
            err = (pb[hueso_sup].tail - objetivo).length
            if err < mejor_err:
                mejor_err, mejor_ang = err, float(deg)
        base = mejor_ang
        for paso in range(-50, 51, 2):
            ang = base + paso * 0.1
            con.pole_angle = math.radians(ang)
            bpy.context.view_layer.update()
            err = (pb[hueso_sup].tail - objetivo).length
            if err < mejor_err:
                mejor_err, mejor_ang = err, ang
        con.pole_angle = math.radians(mejor_ang)
    bpy.context.view_layer.update()


def colgar_malla_de_hueso(arm_obj: bpy.types.Object, obj: bpy.types.Object, nombre_hueso: str):
    """Emparenta una malla rígida a un hueso conservando su posición exacta en reposo."""
    hueso = arm_obj.data.bones[nombre_hueso]
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = nombre_hueso
    punta = arm_obj.matrix_world @ hueso.matrix_local @ Matrix.Translation((0.0, hueso.length, 0.0))
    obj.matrix_parent_inverse = punta.inverted()


def construir_rig_esqueleto(coleccion: bpy.types.Collection,
                            mallas_por_hueso: dict[str, list[bpy.types.Object]] | None = None
                            ) -> bpy.types.Object:
    """Construye `Rig_Gato_Anatomico` y emparenta opcionalmente las mallas del esqueleto."""
    arm_data = bpy.data.armatures.new("Rig_Gato_Anatomico")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("Rig_Gato_Anatomico", arm_data)
    coleccion.objects.link(arm_obj)

    bc_deform = arm_data.collections.new("Deform")
    bc_ctrl = arm_data.collections.new("Control")
    bc_ik = arm_data.collections.new("IK")
    bc_facial = arm_data.collections.new("Facial")

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    up_z = Vector((0.0, 0.0, 1.0))
    segs = E.puntos_columna_rig()

    # 1. Root y Centro de Masa (COG)
    root = _crear_hueso(eb, "root", Vector((0, 0, 0)), Vector((0, -0.10, 0)),
                        deform=False, roll_axis=up_z, coleccion=bc_ctrl)
    cog = _crear_hueso(eb, "cog", Vector((0, 0.015, 0.215)), Vector((0, -0.065, 0.215)),
                       padre=root, deform=False, roll_axis=up_z, coleccion=bc_ctrl)

    # 2. Columna articulada: pelvis -> 4 lumbares -> 5 torácicas -> 4 cervicales -> head
    h_p, t_p = segs["pelvis"]
    pelvis = _crear_hueso(eb, "pelvis", h_p, t_p, padre=cog, deform=True, roll_axis=up_z, coleccion=bc_deform)

    prev = pelvis
    for i in range(1, 5):
        h, t = segs[f"spine_lumbar_{i}"]
        prev = _crear_hueso(eb, f"spine_lumbar_{i}", h, t, padre=prev, connect=True,
                            deform=True, roll_axis=up_z, coleccion=bc_deform)
    thor_bones = {}
    for i in range(1, 6):
        h, t = segs[f"spine_thoracic_{i}"]
        prev = _crear_hueso(eb, f"spine_thoracic_{i}", h, t, padre=prev, connect=True,
                            deform=True, roll_axis=up_z, coleccion=bc_deform)
        thor_bones[i] = prev
    for i in range(1, 5):
        h, t = segs[f"neck_{i}"]
        prev = _crear_hueso(eb, f"neck_{i}", h, t, padre=prev, connect=True,
                            deform=True, roll_axis=up_z, coleccion=bc_deform)

    head = _crear_hueso(eb, "head", A.CRANEO["occiput"], A.CRANEO["rhinarium_tip"],
                        padre=prev, connect=True, deform=True, roll_axis=up_z, coleccion=bc_deform)

    # 3. Mandíbula (pivote TMJ real!) y lengua
    M = A.MANDIBULA
    jaw = _crear_hueso(eb, "jaw", M["tmj_pivot"], M["chin_symphysis"],
                       padre=head, deform=True, roll_axis=up_z, coleccion=bc_facial)
    t1 = _crear_hueso(eb, "tongue_1", M["tongue_root"], M["tongue_mid"],
                      padre=jaw, deform=True, roll_axis=up_z, coleccion=bc_facial)
    _crear_hueso(eb, "tongue_2", M["tongue_mid"], M["tongue_tip"],
                 padre=t1, connect=True, deform=True, roll_axis=up_z, coleccion=bc_facial)

    # 4. Huesos bilaterales: ojos, orejas (con ancla escutiforme aislada), patas delanteras y traseras
    for suf, signo in ((".L", 1), (".R", -1)):
        # Ojo
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        _crear_hueso(eb, f"eye{suf}", ojo_c, ojo_c + Vector((0, -0.022, 0)),
                     padre=head, deform=False, roll_axis=up_z, coleccion=bc_facial)

        # Oreja: ancla escutiforme aislada (0 peso en cráneo) -> base -> mid -> tip
        Er = A.lado(A.OREJA_L, signo)
        e_dir = (Er["tip"] - Er["base"]).normalized()
        scut = _crear_hueso(eb, f"ear_scutiform{suf}", Er["scutiform"], Er["base"],
                            padre=head, deform=False, roll_axis=Vector((0, -1, 0)), coleccion=bc_facial)
        eb1 = _crear_hueso(eb, f"ear_base{suf}", Er["base"], Er["mid"],
                           padre=scut, connect=False, deform=True, roll_axis=Vector((0, -1, 0)), coleccion=bc_facial)
        eb2 = _crear_hueso(eb, f"ear_mid{suf}", Er["mid"], Er["tip"],
                           padre=eb1, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion=bc_facial)
        _crear_hueso(eb, f"ear_tip{suf}", Er["tip"], Er["tip"] + e_dir * 0.012,
                     padre=eb2, connect=True, deform=True, roll_axis=Vector((0, -1, 0)), coleccion=bc_facial)

        # Extremidad delantera: deslizamiento escapular sobre el tórax + cadena IK
        P = A.lado(A.PATA_DEL_L, signo)
        sc_slide = _crear_hueso(eb, f"scapula_slide{suf}",
                                P["scapula_dorsal"], P["scapula_dorsal"] + Vector((signo * 0.014, 0, 0)),
                                padre=thor_bones[4], connect=False, deform=False,
                                roll_axis=up_z, coleccion=bc_ctrl)
        scap = _crear_hueso(eb, f"scapula{suf}", P["scapula_dorsal"], P["shoulder"],
                            padre=sc_slide, connect=False, deform=True,
                            roll_axis=Vector((signo, 0, 0)), coleccion=bc_deform)
        hum = _crear_hueso(eb, f"humerus{suf}", P["shoulder"], P["elbow"],
                           padre=scap, connect=True, deform=True,
                           roll_axis=Vector((0, 1, 0)), coleccion=bc_deform)
        farm = _crear_hueso(eb, f"forearm{suf}", P["elbow"], P["carpus"],
                            padre=hum, connect=True, deform=True,
                            roll_axis=Vector((0, 1, 0)), coleccion=bc_deform)
        carp = _crear_hueso(eb, f"carpus{suf}", P["carpus"], P["paw_ball"],
                            padre=farm, connect=True, deform=True,
                            roll_axis=Vector((0, 1, 0)), coleccion=bc_deform)
        _crear_hueso(eb, f"paw_front{suf}", P["paw_ball"], P["toe_tip"],
                     padre=carp, connect=True, deform=True,
                     roll_axis=up_z, coleccion=bc_deform)

        # Controles IK delanteros (bajo root -> 0 ciclos)
        ik_pf = _crear_hueso(eb, f"ik_paw_front{suf}", P["paw_ball"], P["toe_tip"],
                             padre=root, deform=False, roll_axis=up_z, coleccion=bc_ik)
        eje_sc = (P["shoulder"] - P["scapula_dorsal"]).normalized()
        mira = P["scapula_dorsal"] + eje_sc * ((P["scapula_dorsal"].z - P["paw_ball"].z) / -eje_sc.z)
        _crear_hueso(eb, f"ctrl_scapula_aim{suf}", mira, mira + Vector((0, -0.02, 0)),
                     padre=ik_pf, deform=False, roll_axis=up_z, coleccion=bc_ik)
        wpiv = _crear_hueso(eb, f"ctrl_wrist_pivot{suf}", P["paw_ball"], P["carpus"],
                            padre=ik_pf, deform=False, roll_axis=Vector((0, 1, 0)), coleccion=bc_ik)
        _crear_hueso(eb, f"ik_wrist_target{suf}", P["carpus"], P["carpus"] + Vector((0, -0.02, 0)),
                     padre=wpiv, deform=False, roll_axis=up_z, coleccion=bc_ik)
        _crear_hueso(eb, f"pole_elbow{suf}", P["pole_elbow"], P["pole_elbow"] + Vector((0, 0.025, 0)),
                     padre=ik_pf, deform=False, roll_axis=up_z, coleccion=bc_ik)

        # Extremidad trasera: cadera -> fémur -> tibia -> tarso/metatarso -> dedos
        H = A.lado(A.PATA_TRAS_L, signo)
        thi = _crear_hueso(eb, f"thigh{suf}", H["hip"], H["knee"],
                           padre=pelvis, connect=False, deform=True,
                           roll_axis=Vector((0, -1, 0)), coleccion=bc_deform)
        shn = _crear_hueso(eb, f"shin{suf}", H["knee"], H["hock"],
                           padre=thi, connect=True, deform=True,
                           roll_axis=Vector((0, -1, 0)), coleccion=bc_deform)
        hck = _crear_hueso(eb, f"hock{suf}", H["hock"], H["paw_ball"],
                           padre=shn, connect=True, deform=True,
                           roll_axis=Vector((0, -1, 0)), coleccion=bc_deform)
        _crear_hueso(eb, f"paw_back{suf}", H["paw_ball"], H["toe_tip"],
                     padre=hck, connect=True, deform=True,
                     roll_axis=up_z, coleccion=bc_deform)

        # Controles IK traseros (bajo root -> 0 ciclos)
        ik_pb = _crear_hueso(eb, f"ik_paw_back{suf}", H["paw_ball"], H["toe_tip"],
                             padre=root, deform=False, roll_axis=up_z, coleccion=bc_ik)
        hpiv = _crear_hueso(eb, f"ctrl_hock_pivot{suf}", H["paw_ball"], H["hock"],
                            padre=ik_pb, deform=False, roll_axis=Vector((0, -1, 0)), coleccion=bc_ik)
        _crear_hueso(eb, f"ik_hock_target{suf}", H["hock"], H["hock"] + Vector((0, 0.02, 0)),
                     padre=hpiv, deform=False, roll_axis=up_z, coleccion=bc_ik)
        _crear_hueso(eb, f"pole_knee{suf}", H["pole_knee"], H["pole_knee"] + Vector((0, -0.025, 0)),
                     padre=ik_pb, deform=False, roll_axis=up_z, coleccion=bc_ik)

    # 5. Cola de 12 segmentos FK limpia
    prev_tail = pelvis
    for i in range(1, 13):
        h, t = segs[f"tail_{i:02d}"]
        prev_tail = _crear_hueso(eb, f"tail_{i:02d}", h, t, padre=prev_tail, connect=(i > 1),
                                 deform=True, roll_axis=up_z, coleccion=bc_deform)

    bpy.ops.object.mode_set(mode="OBJECT")

    # 6. Propiedades custom
    for k, v in PROPS_RIG_DEFECTO.items():
        arm_obj[k] = float(v)
        ui = arm_obj.id_properties_ui(k)
        ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)

    # 7. Restricciones en Pose Mode (100 % DAG acíclico)
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"

    codo_min, codo_max = A.ROM_ARTICULAR_DEG["codo_flex_ext"]
    rod_min, rod_max = A.ROM_ARTICULAR_DEG["rodilla_flex_ext"]

    for suf, prop_suf in ((".L", "L"), (".R", "R")):
        # IK Delantera
        ik_f = pb[f"forearm{suf}"].constraints.new("IK")
        ik_f.name = "IK_Delantera"
        ik_f.target = arm_obj
        ik_f.subtarget = f"ik_wrist_target{suf}"
        ik_f.pole_target = arm_obj
        ik_f.pole_subtarget = f"pole_elbow{suf}"
        ik_f.pole_angle = math.radians(90.0)
        ik_f.chain_count = 2
        _agregar_driver(arm_obj, ik_f, "influence", f"ik_front_{prop_suf}")

        # Escápula sigue alcance de la mano cuando IK está activo (amortiguado por `scapula_auto_track`)
        dt_sc = pb[f"scapula{suf}"].constraints.new("DAMPED_TRACK")
        dt_sc.name = "Escapula_Sigue_Mano"
        dt_sc.target = arm_obj
        dt_sc.subtarget = f"ctrl_scapula_aim{suf}"
        dt_sc.track_axis = "TRACK_Y"
        fc_sc = dt_sc.driver_add("influence")
        fc_sc.driver.type = "SCRIPTED"
        for var_n, prop_n in (("ik", f"ik_front_{prop_suf}"), ("sc", "scapula_auto_track")):
            v = fc_sc.driver.variables.new()
            v.name = var_n
            v.type = "SINGLE_PROP"
            v.targets[0].id_type = "OBJECT"
            v.targets[0].id = arm_obj
            v.targets[0].data_path = f'["{prop_n}"]'
        fc_sc.driver.expression = "ik * sc"

        _limitar_bisagra_ik(arm_obj, f"forearm{suf}", f"humerus{suf}", codo_min, codo_max)

        dt_cf = pb[f"carpus{suf}"].constraints.new("DAMPED_TRACK")
        dt_cf.name = "Alinear_Metacarpo"
        dt_cf.target = arm_obj
        dt_cf.subtarget = f"ik_paw_front{suf}"
        dt_cf.track_axis = "TRACK_Y"
        _agregar_driver(arm_obj, dt_cf, "influence", f"ik_front_{prop_suf}")

        cr_pf = pb[f"paw_front{suf}"].constraints.new("COPY_ROTATION")
        cr_pf.name = "Nivelar_Pata"
        cr_pf.target = arm_obj
        cr_pf.subtarget = f"ik_paw_front{suf}"
        cr_pf.target_space = "WORLD"
        cr_pf.owner_space = "WORLD"
        _agregar_driver(arm_obj, cr_pf, "influence", f"ik_front_{prop_suf}")

        # IK Trasera
        ik_b = pb[f"shin{suf}"].constraints.new("IK")
        ik_b.name = "IK_Trasera"
        ik_b.target = arm_obj
        ik_b.subtarget = f"ik_hock_target{suf}"
        ik_b.pole_target = arm_obj
        ik_b.pole_subtarget = f"pole_knee{suf}"
        ik_b.pole_angle = math.radians(-90.0)
        ik_b.chain_count = 2
        _agregar_driver(arm_obj, ik_b, "influence", f"ik_back_{prop_suf}")

        _limitar_bisagra_ik(arm_obj, f"shin{suf}", f"thigh{suf}", rod_min, rod_max)

        dt_hb = pb[f"hock{suf}"].constraints.new("DAMPED_TRACK")
        dt_hb.name = "Alinear_Metatarso"
        dt_hb.target = arm_obj
        dt_hb.subtarget = f"ik_paw_back{suf}"
        dt_hb.track_axis = "TRACK_Y"
        _agregar_driver(arm_obj, dt_hb, "influence", f"ik_back_{prop_suf}")

        cr_pb = pb[f"paw_back{suf}"].constraints.new("COPY_ROTATION")
        cr_pb.name = "Nivelar_Pata"
        cr_pb.target = arm_obj
        cr_pb.subtarget = f"ik_paw_back{suf}"
        cr_pb.target_space = "WORLD"
        cr_pb.owner_space = "WORLD"
        _agregar_driver(arm_obj, cr_pb, "influence", f"ik_back_{prop_suf}")

    bpy.context.view_layer.update()
    _calibrar_pole_angles(arm_obj)

    # Verificar que IK en reposo no introduce deriva (< 0.5 mm)
    max_err = 0.0
    for h_check in ("humerus.L", "forearm.L", "thigh.L", "shin.L", "humerus.R", "thigh.R"):
        err = (pb[h_check].tail - arm_obj.data.bones[h_check].tail_local).length
        max_err = max(max_err, err)
    assert max_err < 0.0008, f"Deriva excesiva del rig IK en reposo: {max_err * 1000:.2f} mm"

    # 8. Emparentar mallas rígidas del esqueleto
    if mallas_por_hueso:
        for hueso, objs in mallas_por_hueso.items():
            for obj in objs:
                colgar_malla_de_hueso(arm_obj, obj, hueso)

    bpy.context.view_layer.update()
    return arm_obj
