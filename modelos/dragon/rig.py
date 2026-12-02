"""Rig biomecánico completo de Dragón Chino (`Rig_Dragon`) para Blender 5.x, libre de ciclos.

Características clave:
- Columna serpentina de 8 vértebras (`spine_01..08`) + hueso `breathing` para respiración y carga de fuego.
- Cuello serpentino de 7 vértebras (`neck_01..07`) con modo dual FK/IK (`head_ik_influence`,
  `ctrl_head_target` y `neck_stretch`) + `head.inherit_scale = "NONE"`.
- Cabeza facial completa: `jaw` (+X abre hasta 58°), `tongue_01..04`, `eye.L/R` con seguimiento
  (`ctrl_eye_target`), `nict.L/R`, `ear.L/R`, bigotes articulados `whisker_01..05.L/R`, y anclajes
  FX exactos `nostril.L/R` y `mouth_fire_emitter`.
- 4 extremidades cortas ("manitos chiquititas") con IK/FK, Pole Targets y 5 dedos imperiales de
  3 falanges cada uno + control de agarre aditivo (`grip_arm_L/R`, `grip_leg_L/R`).
- Cola serpentina de 15 segmentos (`tail_01..15`, `inherit_scale = "NONE"`).
"""
import math
import bpy
from mathutils import Vector

from . import anatomia as A

# Propiedades custom animables del rig
PROPS_DEFECTO = {
    # Switches IK/FK
    "head_ik_influence": 0.0,     # 0.0 = cuello FK libre, 1.0 = cuello IK hacia ctrl_head_target
    "neck_stretch": 0.35,         # estiramiento IK permitido en vértebras cervicales
    "ik_arm_L": 1.0,
    "ik_arm_R": 1.0,
    "ik_leg_L": 1.0,
    "ik_leg_R": 1.0,
    # Mirada y expresión ocular
    "eye_track_influence": 1.0,
    "blink_L": 0.0,               # 0.0 = abierto, 1.0 = parpadeo cerrado real
    "blink_R": 0.0,
    "squint_L": 0.0,              # entrecerrar fiero / concentrado
    "squint_R": 0.0,
    "wide_eyes": 0.0,             # ojos muy abiertos (sorpresa / furia)
    "nictitating_L": 0.0,         # 0.0 = retraída, 1.0 = membrana reptiliana cubriendo el ojo
    "nictitating_R": 0.0,
    "pupil_dilation": 0.25,       # 0.0 = rendija vertical afilada, 1.0 = pupila dilatada redonda
    # Expresión facial y cuello
    "brow_angry": 0.0,            # fruncir cejas óseas
    "brow_curious": 0.0,          # elevar cejas
    "snarl_roar": 0.0,            # retraer labio superior mostrando colmillos
    "nostril_flare": 0.0,         # dilatar fosas nasales al inhalar / resoplar
    "throat_inflate": 0.0,        # inflar garganta al cargar fuego
    # Agarre prensil de las 4 manitos (-0.5 abierto en abanico, 0.0 reposo, +1.0 puño/garra cerrada)
    "grip_arm_L": 0.0,
    "grip_arm_R": 0.0,
    "grip_leg_L": 0.0,
    "grip_leg_R": 0.0,
    # Efectos integrados de fuego y humo
    "fire_intensity": 0.0,        # 0.0 = apagado, 1.0 = llamarada completa
    "fire_reach": 1.0,            # alcance del chorro de fuego (0.4..1.8)
    "throat_glow": 0.0,           # 0.0 = apagado, 1.0 = brillo incandescente en garganta
    "smoke_nostril_L": 0.0,       # 0.0 = sin humo, 0.3 = hilito sutil, 1.0 = resoplido denso
    "smoke_nostril_R": 0.0,
}


def agregar_driver_prop(arm_obj, destino, prop_destino: str, prop_arm: str,
                        expr: str = "v", index: int = -1):
    """Conecta `destino.prop_destino` a la propiedad custom `arm_obj[prop_arm]`."""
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


def _crear_hueso(eb, nombre: str, head: Vector, tail: Vector,
                 padre=None, connect: bool = False, deform: bool = True,
                 roll_axis: Vector | None = None, coleccion=None,
                 inherit_scale: str = "FULL"):
    b = eb.new(nombre)
    b.head = head.copy()
    if (tail - head).length < 1e-5:
        b.tail = head + Vector((0.0, -0.05, 0.0))
    else:
        b.tail = tail.copy()
    b.use_deform = deform
    b.inherit_scale = inherit_scale
    if padre is not None:
        b.parent = padre
        b.use_connect = connect
    if roll_axis is not None:
        b.align_roll(roll_axis)
    if coleccion is not None:
        coleccion.assign(b)
    return b


def construir_rig(coleccion, partes: dict) -> bpy.types.Object:
    """Construye `Rig_Dragon`, enlaza las mallas auxiliares y configura restricciones sin ciclos."""
    arm_data = bpy.data.armatures.new("Rig_Dragon")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("Rig_Dragon", arm_data)
    coleccion.objects.link(arm_obj)

    bc_deform = arm_data.collections.new("Deform")
    bc_ctrl = arm_data.collections.new("Control")
    bc_ik = arm_data.collections.new("IK")
    bc_facial = arm_data.collections.new("Facial")
    bc_fx = arm_data.collections.new("FX")

    bpy.context.view_layer.objects.active = arm_obj
    arm_obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    # --- 1. Raíz y Centro de Masa ---
    root = _crear_hueso(eb, "root", Vector((0, 0, 0)), Vector((0, -0.45, 0)),
                        deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ctrl)
    cog = _crear_hueso(eb, "cog", Vector((0, 0.35, 0.56)), Vector((0, 0.05, 0.56)),
                       padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ctrl)

    # --- 2. Columna serpentina (8 vértebras desde pelvis hasta C7) ---
    spine_bones = []
    for i in range(len(A.COLUMNA_PUNTOS) - 1):
        p0, p1 = A.COLUMNA_PUNTOS[i], A.COLUMNA_PUNTOS[i + 1]
        padre = cog if i == 0 else spine_bones[-1]
        b = _crear_hueso(eb, f"spine_{i + 1:02d}", p0, p1,
                         padre=padre, connect=(i > 0), deform=True,
                         roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)
        spine_bones.append(b)

    # Hueso de respiración en la caja torácica
    _crear_hueso(eb, "breathing", Vector((0.0, -0.25, 0.52)), Vector((0.0, -0.25, 0.72)),
                 padre=spine_bones[5], deform=True, roll_axis=Vector((0, -1, 0)), coleccion=bc_deform)

    # --- 3. Cuello serpentino (7 vértebras cervicales) ---
    neck_bones = []
    for i in range(len(A.CUELLO_PUNTOS) - 1):
        p0, p1 = A.CUELLO_PUNTOS[i], A.CUELLO_PUNTOS[i + 1]
        padre = spine_bones[-1] if i == 0 else neck_bones[-1]
        b = _crear_hueso(eb, f"neck_{i + 1:02d}", p0, p1,
                         padre=padre, connect=True, deform=True,
                         roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)
        neck_bones.append(b)

    # Blanco IK de cabeza/cuello (hijo de root -> 0 ciclos!)
    occ = A.CABEZA["occiput"]
    snout = A.CABEZA["snout_tip"]
    _crear_hueso(eb, "ctrl_head_target", occ, occ + Vector((0.0, -0.45, 0.0)),
                 padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ik)

    # --- 4. Cabeza y sistema facial ---
    # inherit_scale="NONE" para que `ik_stretch` del cuello jamás estire el cráneo!
    head = _crear_hueso(eb, "head", occ, snout,
                        padre=neck_bones[-1], connect=False, deform=True,
                        roll_axis=Vector((0, 0, 1)), coleccion=bc_deform, inherit_scale="NONE")

    jaw = _crear_hueso(eb, "jaw", A.CABEZA["jaw_pivot"], A.CABEZA["jaw_tip"],
                       padre=head, connect=False, deform=True,
                       roll_axis=Vector((0, 0, 1)), coleccion=bc_facial, inherit_scale="NONE")

    # Lengua articulada (4 segmentos hijos de `jaw`)
    t_keys = ("tongue_01", "tongue_02", "tongue_03", "tongue_04", "tongue_tip")
    prev_t = jaw
    for i in range(4):
        prev_t = _crear_hueso(eb, f"tongue_{i + 1:02d}", A.CABEZA[t_keys[i]], A.CABEZA[t_keys[i + 1]],
                              padre=prev_t, connect=(i > 0), deform=True,
                              roll_axis=Vector((0, 0, 1)), coleccion=bc_facial, inherit_scale="NONE")

    # Ojos + targets de mirada + membranas nictitantes + orejas + bigotes articulados
    eye_tgt_pos = Vector((0.0, -4.60, A.OJO_L["center"].z))
    ctrl_eye_target = _crear_hueso(eb, "ctrl_eye_target", eye_tgt_pos, eye_tgt_pos + Vector((0, -0.25, 0)),
                                   padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_facial)

    for suf, signo in ((".L", 1), (".R", -1)):
        oc = Vector((A.OJO_L["center"].x * signo, A.OJO_L["center"].y, A.OJO_L["center"].z))
        yaw = math.radians(A.OJO_L["yaw_out_deg"])
        dm = Vector((signo * math.sin(yaw), -math.cos(yaw), 0.0)).normalized()
        _crear_hueso(eb, f"eye{suf}", oc, oc + dm * 0.14,
                     padre=head, deform=False, roll_axis=Vector((0, 0, 1)),
                     coleccion=bc_facial, inherit_scale="NONE")
        et_p = oc + dm * 2.20  # exactamente sobre el eje de mirada en reposo -> 0° de giro en reposo!
        _crear_hueso(eb, f"ctrl_eye{suf}", et_p, et_p + dm * 0.15,
                     padre=ctrl_eye_target, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_facial)
        _crear_hueso(eb, f"nict{suf}", oc, oc + dm * 0.10,
                     padre=head, deform=False, roll_axis=Vector((0, 0, 1)),
                     coleccion=bc_facial, inherit_scale="NONE")

        # Oreja / aleta auricular
        eo_b = Vector((A.OREJA_L["base"].x * signo, A.OREJA_L["base"].y, A.OREJA_L["base"].z))
        eo_t = Vector((A.OREJA_L["tip"].x * signo, A.OREJA_L["tip"].y, A.OREJA_L["tip"].z))
        _crear_hueso(eb, f"ear{suf}", eo_b, eo_t,
                     padre=head, deform=True, roll_axis=Vector((0, 0, 1)),
                     coleccion=bc_facial, inherit_scale="NONE")

        # Bigotes largos articulados (5 segmentos por lado)
        prev_w = head
        for k in range(len(A.BIGOTE_L_PUNTOS) - 1):
            wp0 = Vector((A.BIGOTE_L_PUNTOS[k].x * signo, A.BIGOTE_L_PUNTOS[k].y, A.BIGOTE_L_PUNTOS[k].z))
            wp1 = Vector((A.BIGOTE_L_PUNTOS[k + 1].x * signo, A.BIGOTE_L_PUNTOS[k + 1].y, A.BIGOTE_L_PUNTOS[k + 1].z))
            prev_w = _crear_hueso(eb, f"whisker_{k + 1:02d}{suf}", wp0, wp1,
                                  padre=prev_w, connect=(k > 0), deform=True,
                                  roll_axis=Vector((0, 0, 1)), coleccion=bc_facial, inherit_scale="NONE")

        # Anclaje FX exacto de cada fosa nasal
        nc = Vector((A.NARINA_L["center"].x * signo, A.NARINA_L["center"].y, A.NARINA_L["center"].z))
        nd = Vector((A.NARINA_L["dir"].x * signo, A.NARINA_L["dir"].y, A.NARINA_L["dir"].z)).normalized()
        _crear_hueso(eb, f"nostril{suf}", nc, nc + nd * 0.12,
                     padre=head, deform=False, roll_axis=Vector((0, 0, 1)),
                     coleccion=bc_fx, inherit_scale="NONE")

    # Anclaje FX exacto del emisor de fuego en el centro de la boca abierta (ligero descenso -10°)
    fo = A.CABEZA["mouth_fire_orig"]
    _crear_hueso(eb, "mouth_fire_emitter", fo, fo + Vector((0.0, -0.35, -0.06)),
                 padre=head, deform=False, roll_axis=Vector((0, 0, 1)),
                 coleccion=bc_fx, inherit_scale="NONE")

    # --- 5. Cola serpentina (15 segmentos, inherit_scale="NONE") ---
    prev_tail = cog
    for i in range(len(A.COLA_PUNTOS) - 1):
        p0, p1 = A.COLA_PUNTOS[i], A.COLA_PUNTOS[i + 1]
        prev_tail = _crear_hueso(eb, f"tail_{i + 1:02d}", p0, p1,
                                 padre=prev_tail, connect=(i > 0), deform=True,
                                 roll_axis=Vector((0, 0, 1)), coleccion=bc_deform,
                                 inherit_scale="NONE")

    # --- 6. 4 Extremidades cortas ("manitos chiquititas") con 5 dedos imperiales ---
    for suf, signo in ((".L", 1), (".R", -1)):
        # A. Brazo delantero
        b_d = A.lado(A.BRAZO_L, signo)
        clav = _crear_hueso(eb, f"clavicle{suf}", b_d["clavicle"], b_d["shoulder"],
                            padre=spine_bones[6], deform=True, roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)
        u_arm = _crear_hueso(eb, f"upper_arm{suf}", b_d["shoulder"], b_d["elbow"],
                             padre=clav, connect=True, deform=True, roll_axis=Vector((signo, 0, 0)), coleccion=bc_deform)
        f_arm = _crear_hueso(eb, f"forearm{suf}", b_d["elbow"], b_d["wrist"],
                             padre=u_arm, connect=True, deform=True, roll_axis=Vector((signo, 0, 0)), coleccion=bc_deform)
        hand = _crear_hueso(eb, f"hand{suf}", b_d["wrist"], b_d["palm"],
                            padre=f_arm, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)

        # Controles IK brazo y agarre de dedos (polo en el plano exacto de flexión hombro-codo-muñeca)
        _crear_hueso(eb, f"ctrl_ik_arm{suf}", b_d["wrist"], b_d["wrist"] + Vector((0, -0.16, 0)),
                     padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ik)
        mid_a = b_d["shoulder"].lerp(b_d["wrist"], 0.5)
        pole_a = b_d["elbow"] + (b_d["elbow"] - mid_a).normalized() * 0.45
        _crear_hueso(eb, f"ctrl_pole_arm{suf}", pole_a, pole_a + Vector((0, 0.12, 0)),
                     padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ik)
        _crear_hueso(eb, f"ctrl_grip_arm{suf}", b_d["palm"] + Vector((0, 0, 0.12)),
                     b_d["palm"] + Vector((0, -0.06, 0.12)),
                     padre=hand, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ctrl)

        for spec in A.dedos_lado(A.DEDOS_BRAZO_L, signo):
            prev_f = hand
            for k in range(3):
                prev_f = _crear_hueso(eb, f"arm_{spec['nombre']}_{k + 1:02d}{suf}",
                                      spec["puntos"][k], spec["puntos"][k + 1],
                                      padre=prev_f, connect=(k > 0), deform=True,
                                      roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)

        # B. Pierna trasera
        p_d = A.lado(A.PIERNA_L, signo)
        thigh = _crear_hueso(eb, f"thigh{suf}", p_d["hip"], p_d["knee"],
                             padre=spine_bones[0], deform=True, roll_axis=Vector((signo, 0, 0)), coleccion=bc_deform)
        shin = _crear_hueso(eb, f"shin{suf}", p_d["knee"], p_d["ankle"],
                            padre=thigh, connect=True, deform=True, roll_axis=Vector((signo, 0, 0)), coleccion=bc_deform)
        foot = _crear_hueso(eb, f"foot{suf}", p_d["ankle"], p_d["foot"],
                            padre=shin, connect=True, deform=True, roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)

        _crear_hueso(eb, f"ctrl_ik_leg{suf}", p_d["ankle"], p_d["ankle"] + Vector((0, -0.16, 0)),
                     padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ik)
        mid_l = p_d["hip"].lerp(p_d["ankle"], 0.5)
        pole_l = p_d["knee"] + (p_d["knee"] - mid_l).normalized() * 0.45
        _crear_hueso(eb, f"ctrl_pole_leg{suf}", pole_l, pole_l + Vector((0, -0.12, 0)),
                     padre=root, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ik)
        _crear_hueso(eb, f"ctrl_grip_leg{suf}", p_d["foot"] + Vector((0, 0, 0.12)),
                     p_d["foot"] + Vector((0, -0.06, 0.12)),
                     padre=foot, deform=False, roll_axis=Vector((0, 0, 1)), coleccion=bc_ctrl)

        for spec in A.dedos_lado(A.DEDOS_PIERNA_L, signo):
            prev_f = foot
            for k in range(3):
                prev_f = _crear_hueso(eb, f"leg_{spec['nombre']}_{k + 1:02d}{suf}",
                                      spec["puntos"][k], spec["puntos"][k + 1],
                                      padre=prev_f, connect=(k > 0), deform=True,
                                      roll_axis=Vector((0, 0, 1)), coleccion=bc_deform)

    bpy.ops.object.mode_set(mode="OBJECT")

    # --- 7. Propiedades custom del armature ---
    for k, val in PROPS_DEFECTO.items():
        arm_obj[k] = float(val)

    # --- 8. Restricciones en Pose Mode y drivers (0 ciclos de dependencia) ---
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    # A. Cuello IK + estiramiento opcional + orientación de cabeza en modo IK
    c_neck_ik = pb["neck_07"].constraints.new("IK")
    c_neck_ik.name = "IK_Cuello"
    c_neck_ik.target = arm_obj
    c_neck_ik.subtarget = "ctrl_head_target"
    c_neck_ik.chain_count = 7
    agregar_driver_prop(arm_obj, c_neck_ik, "influence", "head_ik_influence")
    for i in range(1, 8):
        agregar_driver_prop(arm_obj, pb[f"neck_{i:02d}"], "ik_stretch", "neck_stretch")

    c_head_rot = pb["head"].constraints.new("COPY_ROTATION")
    c_head_rot.name = "IK_Rot_Cabeza"
    c_head_rot.target = arm_obj
    c_head_rot.subtarget = "ctrl_head_target"
    agregar_driver_prop(arm_obj, c_head_rot, "influence", "head_ik_influence")

    # B. Límites anatómicos de mandíbula (-X baja el mentón y ABRE la boca hasta 58°)
    c_jaw = pb["jaw"].constraints.new("LIMIT_ROTATION")
    c_jaw.owner_space = "LOCAL"
    c_jaw.use_limit_x = True
    c_jaw.min_x = math.radians(-58.0)
    c_jaw.max_x = math.radians(4.0)
    c_jaw.use_limit_y = True
    c_jaw.min_y = c_jaw.max_y = 0.0
    c_jaw.use_limit_z = True
    c_jaw.min_z = math.radians(-6.0)
    c_jaw.max_z = math.radians(6.0)

    # C. Seguimiento ocular y membrana nictitante
    for suf, key_n in ((".L", "nictitating_L"), (".R", "nictitating_R")):
        c_eye = pb[f"eye{suf}"].constraints.new("DAMPED_TRACK")
        c_eye.target = arm_obj
        c_eye.subtarget = f"ctrl_eye{suf}"
        c_eye.track_axis = "TRACK_Y"
        agregar_driver_prop(arm_obj, c_eye, "influence", "eye_track_influence")

        # Membrana nictitante: oculta (escala 0) en reposo y barre el globo al subir `nictitating`
        signo = 1.0 if suf == ".L" else -1.0
        agregar_driver_prop(arm_obj, pb[f"nict{suf}"], "rotation_euler", key_n,
                            expr=f"{signo * math.radians(-55.0)} + {signo * math.radians(105.0)} * v", index=2)
        for ax in range(3):
            agregar_driver_prop(arm_obj, pb[f"nict{suf}"], "scale", key_n,
                                expr="1.0 if v > 0.02 else 0.0", index=ax)

    def _calc_pole_angle(b_base, b_mid, b_pole) -> float:
        """Calcula el pole_angle exacto para que la cadena IK de 2 huesos tenga 0° de salto en reposo."""
        v_pole = b_pole.head_local - b_base.head_local
        x_ax = b_base.matrix_local.to_3x3().col[0].normalized()
        y_ax = b_base.matrix_local.to_3x3().col[1].normalized()
        z_ax = b_base.matrix_local.to_3x3().col[2].normalized()
        vp = (v_pole - y_ax * v_pole.dot(y_ax)).normalized()
        return math.atan2(vp.dot(z_ax), vp.dot(x_ax))

    # D. IK de las 4 manitos + control aditivo de agarre prensil en cada falange
    db = arm_data.bones
    for suf, s_key in ((".L", "L"), (".R", "R")):
        # Brazo delantero
        c_aik = pb[f"forearm{suf}"].constraints.new("IK")
        c_aik.name = f"IK_Arm{suf}"
        c_aik.target = arm_obj
        c_aik.subtarget = f"ctrl_ik_arm{suf}"
        c_aik.pole_target = arm_obj
        c_aik.pole_subtarget = f"ctrl_pole_arm{suf}"
        c_aik.pole_angle = _calc_pole_angle(db[f"upper_arm{suf}"], db[f"forearm{suf}"], db[f"ctrl_pole_arm{suf}"])
        c_aik.chain_count = 2
        agregar_driver_prop(arm_obj, c_aik, "influence", f"ik_arm_{s_key}")

        # Control de agarre del brazo -> falanges (-X flexiona hacia la palma cerrando el puño!)
        agregar_driver_prop(arm_obj, pb[f"ctrl_grip_arm{suf}"], "rotation_euler", f"grip_arm_{s_key}",
                            expr=f"{-math.radians(46.0)} * v", index=0)
        for d_nom in ("thumb", "index", "middle", "ring", "pinky"):
            for k, factor in ((1, 0.75), (2, 1.0), (3, 0.90)):
                c_g = pb[f"arm_{d_nom}_{k:02d}{suf}"].constraints.new("COPY_ROTATION")
                c_g.target = arm_obj
                c_g.subtarget = f"ctrl_grip_arm{suf}"
                c_g.target_space = "LOCAL"
                c_g.owner_space = "LOCAL"
                c_g.mix_mode = "ADD"
                c_g.use_x, c_g.use_y, c_g.use_z = True, False, False
                c_g.influence = factor

        # Pierna trasera
        c_lik = pb[f"shin{suf}"].constraints.new("IK")
        c_lik.name = f"IK_Leg{suf}"
        c_lik.target = arm_obj
        c_lik.subtarget = f"ctrl_ik_leg{suf}"
        c_lik.pole_target = arm_obj
        c_lik.pole_subtarget = f"ctrl_pole_leg{suf}"
        c_lik.pole_angle = _calc_pole_angle(db[f"thigh{suf}"], db[f"shin{suf}"], db[f"ctrl_pole_leg{suf}"])
        c_lik.chain_count = 2
        agregar_driver_prop(arm_obj, c_lik, "influence", f"ik_leg_{s_key}")

        agregar_driver_prop(arm_obj, pb[f"ctrl_grip_leg{suf}"], "rotation_euler", f"grip_leg_{s_key}",
                            expr=f"{-math.radians(46.0)} * v", index=0)
        for d_nom in ("thumb", "index", "middle", "ring", "pinky"):
            for k, factor in ((1, 0.75), (2, 1.0), (3, 0.90)):
                c_g = pb[f"leg_{d_nom}_{k:02d}{suf}"].constraints.new("COPY_ROTATION")
                c_g.target = arm_obj
                c_g.subtarget = f"ctrl_grip_leg{suf}"
                c_g.target_space = "LOCAL"
                c_g.owner_space = "LOCAL"
                c_g.mix_mode = "ADD"
                c_g.use_x, c_g.use_y, c_g.use_z = True, False, False
                c_g.influence = factor

    bpy.ops.object.mode_set(mode="OBJECT")

    # --- 9. Emparentamiento de mallas al Armature ---
    # Mallas con deformación por pesos (Armature modifier antes de Subsurf!)
    for clave in ("cuerpo", "orejas", "bigotes", "espinas", "lengua", "garras"):
        obj = partes[clave]
        obj.parent = arm_obj
        mod = obj.modifiers.new("Armature", "ARMATURE")
        mod.object = arm_obj
        mod.use_deform_preserve_volume = True
        # Mover el Armature ANTES del modificador Subdivision
        if len(obj.modifiers) > 1:
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)

    # Mallas rígidas emparentadas directamente a su hueso (sin distorsión!)
    def _colgar_de_hueso(obj, hueso_nombre: str):
        b = arm_data.bones[hueso_nombre]
        m_punta = arm_obj.matrix_world @ b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))
        mw = obj.matrix_world.copy()
        obj.parent = arm_obj
        obj.parent_type = "BONE"
        obj.parent_bone = hueso_nombre
        obj.matrix_parent_inverse = m_punta.inverted()
        obj.matrix_world = mw

    from mathutils import Matrix
    _colgar_de_hueso(partes["cuernos"], "head")
    _colgar_de_hueso(partes["dientes_sup"], "head")
    _colgar_de_hueso(partes["dientes_inf"], "jaw")
    _colgar_de_hueso(partes["ojo_l"], "eye.L")
    _colgar_de_hueso(partes["ojo_r"], "eye.R")
    _colgar_de_hueso(partes["nict_l"], "nict.L")
    _colgar_de_hueso(partes["nict_r"], "nict.R")

    return arm_obj
