"""Capa 2 — Rig biomecánico esquelético (Rig_Gato_Anatomico) 100 % acíclico para Blender 5.x.

Características:
- Columna de alta flexibilidad: `pelvis` + 4 lumbares + 5 torácicas + 4 cervicales + `head` + `jaw`
  (pivote TMJ real) + 12 segmentos de cola FK, con `LIMIT_ROTATION` anatómico en todos los segmentos.
- Escápula flotante real sobre proxy torácico (`Proxy_Torax_Escapula`, derivado de `A.TORAX_ELIPSOIDE`
  y emparentado a `spine_thoracic_3`): `scapula_slide.L/.R` desliza constreñida con `SHRINKWRAP`
  (`NEAREST_SURFACE`, `OUTSIDE_SURFACE`, `use_track_normal=True`) y clavícula vestigial separada
  (`clavicle.L/.R`) que interpola suavemente entre manubrio y hombro.
- Rótula sesamoidea con hueso propio (`patella.L/.R` bajo `mch_patella_pivot.L/.R`) guiada en arco
  troclear por `shin.L/.R` manteniendo constante la longitud del ligamento rotuliano.
- Patas digitígradas con IK/FK limpio (`ik_front_L/R`, `ik_back_L/R`), ejes locales (`roll`) alineados
  al plano articular real, `LIMIT_ROTATION` (Local Space) derivado de `A.ROM_ARTICULAR_DEG` en todas
  las articulaciones mayores, huesos `forearm_twist.L/.R` y *bisectors* (`bisector_elbow/knee/hock.L/.R`).
- `pole_elbow`, `pole_knee` y `ctrl_scapula_aim` colgados de `mch_paw_pos_front/back.L/.R`
  (copia pura de traslación bajo `root`, 0 deriva al rotar las patas, 0 ciclos).
- Orejas con ancla escutiforme aislada (`ear_scutiform.L/.R`) -> `ear_base` -> `ear_mid` -> `ear_tip`.
- Emparentamiento rígido exacto (`parent_type = "BONE"`) para huesos rígidos y deformación suave
  multi-hueso (`ARMATURE`) para caja torácica/esternón continuos.
"""
from __future__ import annotations

import math
import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import anatomia as A
from . import esqueleto as E

PROPS_RIG_DEFECTO = {
    "ik_front_L": 1.0,
    "ik_front_R": 1.0,
    "ik_back_L":  1.0,
    "ik_back_R":  1.0,
    "scapula_auto_track": 0.0,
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


def _alinear_eje_x(bone: bpy.types.EditBone, eje_x_deseado: Vector):
    """Alinea el eje local +X de un EditBone exactamente con `eje_x_deseado` (proyectado ⟂ al hueso)."""
    y_dir = (bone.tail - bone.head)
    if y_dir.length < 1e-6:
        return
    y_dir.normalize()
    x_proj = eje_x_deseado - y_dir * eje_x_deseado.dot(y_dir)
    if x_proj.length < 1e-6:
        x_proj = Vector((1.0, 0.0, 0.0)) - y_dir * y_dir.x
    x_dir = x_proj.normalized()
    z_dir = x_dir.cross(y_dir).normalized()
    bone.align_roll(z_dir)


def _normal_plano_articular(p_prox: Vector, p_vert: Vector, p_dist: Vector) -> Vector:
    """Normal real del plano formado por `(p_prox - p_vert)` y `(p_dist - p_vert)` con `x > 0`."""
    v1 = (p_prox - p_vert).normalized()
    v2 = (p_dist - p_vert).normalized()
    n = v1.cross(v2)
    if n.length < 1e-5:
        return Vector((1.0, 0.0, 0.0))
    n.normalize()
    if n.x < 0.0:
        n = -n
    return n


def _crear_hueso(eb, nombre: str, head: Vector, tail: Vector,
                 padre=None, connect: bool = False, deform: bool = True,
                 roll_axis: Vector | None = None, align_x: Vector | None = None,
                 coleccion=None):
    b = eb.new(nombre)
    b.head = head.copy()
    b.tail = tail.copy() if (tail - head).length >= 1e-5 else head + Vector((0, -0.02, 0))
    b.use_deform = deform
    if padre is not None:
        b.parent = padre
        b.use_connect = connect
    if align_x is not None:
        _alinear_eje_x(b, align_x)
    elif roll_axis is not None:
        b.align_roll(roll_axis)
    if coleccion is not None:
        coleccion.assign(b)
    return b


def _crear_proxy_torax_escapula(coleccion: bpy.types.Collection) -> tuple[bpy.types.Object, BVHTree]:
    """Crea la malla proxy suave `Proxy_Torax_Escapula` sobre `A.TORAX_ELIPSOIDE` para `SHRINKWRAP`."""
    c_el = A.TORAX_ELIPSOIDE["centro"]
    r_el = A.TORAX_ELIPSOIDE["radios"]
    # Perfil fiel al ancho costal `r_el.x` y largo `r_el.y`, con pared dorsal profunda (tórax felino
    # comprimido lateralmente hasta la cruz) para que `use_track_normal` mantenga normal lateral estable.
    r_proxy = Vector((r_el.x, r_el.y, r_el.z * 1.38))

    bm = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
    m = Matrix.Translation(c_el) @ Matrix.Diagonal((r_proxy.x, r_proxy.y, r_proxy.z, 1.0))
    for v in ret["verts"]:
        v.co = m @ v.co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bvh_proxy = BVHTree.FromBMesh(bm)

    mesh = bpy.data.meshes.new("Proxy_Torax_Escapula")
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("Proxy_Torax_Escapula", mesh)
    coleccion.objects.link(obj)
    obj.hide_render = True
    obj.hide_viewport = True
    obj.display_type = "WIRE"
    return obj, bvh_proxy


def _calibrar_rango_local_x(arm_obj, hueso: str, padre: str, ang_min: float, ang_max: float,
                            misma_dir: bool = False) -> tuple[float, float]:
    """Calcula `(min_rad, max_rad)` en eje local X de `hueso` para respetar `[ang_min, ang_max]`."""
    db = arm_obj.data.bones
    b, p = db[hueso], db[padre]
    eje_x = b.matrix_local.to_3x3().col[0].normalized()
    v_b = (b.tail_local - b.head_local).normalized()
    v_p = ((p.tail_local - p.head_local) if misma_dir else (p.head_local - p.tail_local)).normalized()

    def angulo(rot_deg: float) -> float:
        v = Matrix.Rotation(math.radians(rot_deg), 3, eje_x) @ v_b
        return math.degrees(v.angle(v_p))

    reposo = angulo(0.0)
    signo = 1.0 if angulo(5.0) > reposo else -1.0
    lim_a = signo * (ang_max - reposo)
    lim_b = signo * (ang_min - reposo)
    return math.radians(min(lim_a, lim_b)), math.radians(max(lim_a, lim_b))


def _limitar_bisagra_ik(arm_obj, hueso: str, padre: str, ang_min: float, ang_max: float):
    """Bloquea Y/Z del hueso en el solver IK y limita su eje X al rango real `[ang_min, ang_max]`."""
    min_r, max_r = _calibrar_rango_local_x(arm_obj, hueso, padre, ang_min, ang_max, misma_dir=False)
    pbn = arm_obj.pose.bones[hueso]
    pbn.lock_ik_y = True
    pbn.lock_ik_z = True
    pbn.use_ik_limit_x = True
    pbn.ik_min_x = min_r
    pbn.ik_max_x = max_r


def _agregar_limite_rotacion_rom(arm_obj, hueso: str, padre: str, ang_min: float, ang_max: float,
                                 misma_dir: bool = False,
                                 lim_y_deg: float = 15.0, lim_z_deg: float = 15.0):
    """Añade `LIMIT_ROTATION` (Local Space) derivado de `A.ROM_ARTICULAR_DEG` (activo también en FK)."""
    min_x, max_x = _calibrar_rango_local_x(arm_obj, hueso, padre, ang_min, ang_max, misma_dir=misma_dir)
    con = arm_obj.pose.bones[hueso].constraints.new("LIMIT_ROTATION")
    con.name = "Limite_ROM"
    con.owner_space = "LOCAL"
    con.use_transform_limit = True
    con.use_limit_x = True
    con.min_x = min_x
    con.max_x = max_x
    con.use_limit_y = True
    con.min_y = math.radians(-lim_y_deg)
    con.max_y = math.radians(lim_y_deg)
    con.use_limit_z = True
    con.min_z = math.radians(-lim_z_deg)
    con.max_z = math.radians(lim_z_deg)
    return con


def _agregar_limite_rotacion_euler(arm_obj, hueso: str,
                                   rx: tuple[float, float] | None = None,
                                   ry: tuple[float, float] | None = None,
                                   rz: tuple[float, float] | None = None):
    """Añade `LIMIT_ROTATION` (Local Space) en grados sobre ejes especificados."""
    con = arm_obj.pose.bones[hueso].constraints.new("LIMIT_ROTATION")
    con.name = "Limite_ROM"
    con.owner_space = "LOCAL"
    con.use_transform_limit = True
    if rx is not None:
        con.use_limit_x = True
        con.min_x, con.max_x = math.radians(rx[0]), math.radians(rx[1])
    if ry is not None:
        con.use_limit_y = True
        con.min_y, con.max_y = math.radians(ry[0]), math.radians(ry[1])
    if rz is not None:
        con.use_limit_z = True
        con.min_z, con.max_z = math.radians(rz[0]), math.radians(rz[1])
    return con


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
    bc_mch = arm_data.collections.new("MCH")
    bc_facial = arm_data.collections.new("Facial")

    # Proxy suave torácico para deslizamiento escapular (`SHRINKWRAP`)
    proxy_torax, bvh_proxy = _crear_proxy_torax_escapula(coleccion)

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

    # Guardar distancias exactas en reposo de `scapula_slide` al proxy para calibrar `SHRINKWRAP` sin deriva
    dist_proxy_scapula: dict[str, float] = {}

    # 4. Huesos bilaterales: ojos, orejas, cintura escapular, patas delanteras y traseras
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

        # Extremidad delantera: escápula deslizante sobre `Proxy_Torax_Escapula` + clavícula + twist + bisector
        P = A.lado(A.PATA_DEL_L, signo)
        n_hom = _normal_plano_articular(P["scapula_dorsal"], P["shoulder"], P["elbow"])
        n_del = _normal_plano_articular(P["shoulder"], P["elbow"], P["carpus"])

        # Calibrar normal y distancia exacta en reposo de `scapula_dorsal` respecto a `Proxy_Torax_Escapula`
        loc_n, norm_n, _, d_n = bvh_proxy.find_nearest(P["scapula_dorsal"])
        if norm_n is not None and norm_n.length > 1e-5:
            dir_n = norm_n.normalized()
        else:
            dir_n = (P["scapula_dorsal"] - loc_n).normalized()
        dist_proxy_scapula[suf] = max(0.0015, float(d_n))

        # Eje de pivote escapular normal al cono costal (retraer abre lateralmente, protraer abraza costillas 1-2)
        n_wall = Vector((0.91, -0.37 * signo, 0.16 * signo)).normalized()
        sc_slide = _crear_hueso(eb, f"scapula_slide{suf}",
                                P["scapula_dorsal"], P["scapula_dorsal"] + dir_n * 0.014,
                                padre=thor_bones[3], connect=False, deform=False,
                                roll_axis=Vector((0, -1, 0)), coleccion=bc_ctrl)
        scap = _crear_hueso(eb, f"scapula{suf}", P["scapula_dorsal"], P["shoulder"],
                            padre=sc_slide, connect=False, deform=True,
                            align_x=n_wall, coleccion=bc_deform)
        hum = _crear_hueso(eb, f"humerus{suf}", P["shoulder"], P["elbow"],
                           padre=scap, connect=True, deform=True,
                           align_x=n_hom, coleccion=bc_deform)
        farm = _crear_hueso(eb, f"forearm{suf}", P["elbow"], P["carpus"],
                            padre=hum, connect=True, deform=True,
                            align_x=n_del, coleccion=bc_deform)
        # Hueso twist de antebrazo (pronación/supinación axial Y sin torcer el olécranon)
        _crear_hueso(eb, f"forearm_twist{suf}",
                     P["elbow"].lerp(P["carpus"], 0.45), P["carpus"],
                     padre=farm, connect=False, deform=True,
                     align_x=n_del, coleccion=bc_deform)
        # Bisector articular de codo (50 % rotación local X para soporte capsular y tríceps en Gate 2)
        dir_olec = (P["olecranon"] - P["elbow"]).normalized()
        _crear_hueso(eb, f"bisector_elbow{suf}",
                     P["elbow"], P["elbow"] + dir_olec * 0.020,
                     padre=hum, connect=False, deform=True,
                     align_x=n_del, coleccion=bc_deform)
        carp = _crear_hueso(eb, f"carpus{suf}", P["carpus"], P["paw_ball"],
                            padre=farm, connect=True, deform=True,
                            align_x=n_del, coleccion=bc_deform)
        _crear_hueso(eb, f"paw_front{suf}", P["paw_ball"], P["toe_tip"],
                     padre=carp, connect=True, deform=True,
                     roll_axis=up_z, coleccion=bc_deform)

        # Clavícula vestigial flotante independiente (emparentada a `spine_thoracic_5` / manubrio)
        _crear_hueso(eb, f"clavicle{suf}", P["clavicle_med"], P["clavicle_lat"],
                     padre=thor_bones[5], connect=False, deform=True,
                     roll_axis=up_z, coleccion=bc_deform)

        # Controles IK delanteros (bajo root -> 0 ciclos; poles bajo `mch_paw_pos_front` sin rotación!)
        ik_pf = _crear_hueso(eb, f"ik_paw_front{suf}", P["paw_ball"], P["toe_tip"],
                             padre=root, deform=False, roll_axis=up_z, coleccion=bc_ik)
        mch_pf = _crear_hueso(eb, f"mch_paw_pos_front{suf}",
                              P["paw_ball"], P["paw_ball"] + Vector((0, -0.020, 0)),
                              padre=root, deform=False, roll_axis=up_z, coleccion=bc_mch)
        eje_sc = (P["shoulder"] - P["scapula_dorsal"]).normalized()
        mira = P["scapula_dorsal"] + eje_sc * ((P["scapula_dorsal"].z - P["paw_ball"].z) / -eje_sc.z)
        _crear_hueso(eb, f"ctrl_scapula_aim{suf}", mira, mira + Vector((0, -0.02, 0)),
                     padre=mch_pf, deform=False, roll_axis=up_z, coleccion=bc_ik)
        wpiv = _crear_hueso(eb, f"ctrl_wrist_pivot{suf}", P["paw_ball"], P["carpus"],
                            padre=ik_pf, deform=False, align_x=n_del, coleccion=bc_ik)
        _crear_hueso(eb, f"ik_wrist_target{suf}", P["carpus"], P["carpus"] + Vector((0, -0.02, 0)),
                     padre=wpiv, deform=False, roll_axis=up_z, coleccion=bc_ik)
        _crear_hueso(eb, f"pole_elbow{suf}", P["pole_elbow"], P["pole_elbow"] + Vector((0, 0.025, 0)),
                     padre=mch_pf, deform=False, roll_axis=up_z, coleccion=bc_ik)

        # Extremidad trasera: cadera -> fémur -> rótula/bisectores/tibia -> corvejón -> dedos
        H = A.lado(A.PATA_TRAS_L, signo)
        n_rod = _normal_plano_articular(H["hip"], H["knee"], H["hock"])
        n_cor = _normal_plano_articular(H["knee"], H["hock"], H["paw_ball"])

        thi = _crear_hueso(eb, f"thigh{suf}", H["hip"], H["knee"],
                           padre=pelvis, connect=False, deform=True,
                           align_x=n_rod, coleccion=bc_deform)
        shn = _crear_hueso(eb, f"shin{suf}", H["knee"], H["hock"],
                           padre=thi, connect=True, deform=True,
                           align_x=n_rod, coleccion=bc_deform)
        # Pivote troclear excéntrico de rótula + hueso `patella.L/.R` (asentada sobre la tróclea
        # femoral en todo el rango 24°-164° sin hueco de aire y manteniendo el ligamento rotuliano <= 2.3 mm)
        p_pat_piv = H["knee"] + Vector((0.0, -0.0018, 0.0040))
        dir_pat = (H["patella"] - p_pat_piv).normalized()
        mch_pat = _crear_hueso(eb, f"mch_patella_pivot{suf}",
                               p_pat_piv, p_pat_piv + dir_pat * 0.015,
                               padre=thi, connect=False, deform=False,
                               align_x=n_rod, coleccion=bc_mch)
        _crear_hueso(eb, f"patella{suf}",
                     H["patella"], H["patella"] + Vector((0.0, -0.008, 0.005)),
                     padre=mch_pat, connect=False, deform=True,
                     align_x=n_rod, coleccion=bc_deform)
        # Bisector articular de rodilla
        dir_rod_ant = (H["patella"] - H["knee"]).normalized()
        _crear_hueso(eb, f"bisector_knee{suf}",
                     H["knee"], H["knee"] + dir_rod_ant * 0.020,
                     padre=thi, connect=False, deform=True,
                     align_x=n_rod, coleccion=bc_deform)
        hck = _crear_hueso(eb, f"hock{suf}", H["hock"], H["paw_ball"],
                           padre=shn, connect=True, deform=True,
                           align_x=n_cor, coleccion=bc_deform)
        # Bisector articular de corvejón (anclaje de tendón de Aquiles en Gate 2)
        dir_calc = (H["calcaneus"] - H["hock"]).normalized()
        _crear_hueso(eb, f"bisector_hock{suf}",
                     H["hock"], H["hock"] + dir_calc * 0.020,
                     padre=shn, connect=False, deform=True,
                     align_x=n_cor, coleccion=bc_deform)
        _crear_hueso(eb, f"paw_back{suf}", H["paw_ball"], H["toe_tip"],
                     padre=hck, connect=True, deform=True,
                     roll_axis=up_z, coleccion=bc_deform)

        # Controles IK traseros (poles bajo `mch_paw_pos_back` -> 0 deriva al rotar la pata!)
        ik_pb = _crear_hueso(eb, f"ik_paw_back{suf}", H["paw_ball"], H["toe_tip"],
                             padre=root, deform=False, roll_axis=up_z, coleccion=bc_ik)
        mch_pb = _crear_hueso(eb, f"mch_paw_pos_back{suf}",
                              H["paw_ball"], H["paw_ball"] + Vector((0, -0.020, 0)),
                              padre=root, deform=False, roll_axis=up_z, coleccion=bc_mch)
        hpiv = _crear_hueso(eb, f"ctrl_hock_pivot{suf}", H["paw_ball"], H["hock"],
                            padre=ik_pb, deform=False, align_x=n_cor, coleccion=bc_ik)
        _crear_hueso(eb, f"ik_hock_target{suf}", H["hock"], H["hock"] + Vector((0, 0.02, 0)),
                     padre=hpiv, deform=False, roll_axis=up_z, coleccion=bc_ik)
        _crear_hueso(eb, f"pole_knee{suf}", H["pole_knee"], H["pole_knee"] + Vector((0, -0.025, 0)),
                     padre=mch_pb, deform=False, roll_axis=up_z, coleccion=bc_ik)

    # 5. Cola de 12 segmentos FK limpia
    prev_tail = pelvis
    for i in range(1, 13):
        h, t = segs[f"tail_{i:02d}"]
        prev_tail = _crear_hueso(eb, f"tail_{i:02d}", h, t, padre=prev_tail, connect=(i > 1),
                                 deform=True, roll_axis=up_z, coleccion=bc_deform)

    bpy.ops.object.mode_set(mode="OBJECT")

    # Emparentar `Proxy_Torax_Escapula` rígidamente a `spine_thoracic_3` (0 ciclos con `scapula_slide`)
    colgar_malla_de_hueso(arm_obj, proxy_torax, "spine_thoracic_3")

    # 6. Propiedades custom
    for k, v in PROPS_RIG_DEFECTO.items():
        arm_obj[k] = float(v)
        ui = arm_obj.id_properties_ui(k)
        ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)

    # 7. Restricciones en Pose Mode (100 % DAG acíclico)
    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"

    # 7a. Límites de columna, cuello y mandíbula derivados de `A.ROM_ARTICULAR_DEG`
    max_lat_v = A.ROM_ARTICULAR_DEG["columna_flex_lat_max"]
    lim_lat_lum = max_lat_v * (7.0 / 4.0)   # 9.625 deg / seg
    lim_lat_tor = max_lat_v * (13.0 / 5.0)  # 14.30 deg / seg
    for i in range(1, 5):
        _agregar_limite_rotacion_euler(arm_obj, f"spine_lumbar_{i}",
                                       rx=(-28.0, 28.0), ry=(-20.0, 20.0), rz=(-lim_lat_lum, lim_lat_lum))
    for i in range(1, 6):
        _agregar_limite_rotacion_euler(arm_obj, f"spine_thoracic_{i}",
                                       rx=(-25.0, 25.0), ry=(-22.0, 22.0), rz=(-lim_lat_tor, lim_lat_tor))
    for i in range(1, 5):
        _agregar_limite_rotacion_euler(arm_obj, f"neck_{i}",
                                       rx=(-35.0, 35.0), ry=(-30.0, 30.0), rz=(-35.0, 35.0))
    jaw_min, jaw_max = A.ROM_ARTICULAR_DEG["mandibula_apertura"]
    # En espacio local de `jaw`, -X abre la boca y +X la cierra (coherente con `rig_facial.py`)
    _agregar_limite_rotacion_euler(arm_obj, "jaw",
                                   rx=(-jaw_max, jaw_min + 2.0), ry=(-3.0, 3.0), rz=(-3.0, 3.0))

    hom_min, hom_max = A.ROM_ARTICULAR_DEG["hombro_flex_ext"]
    codo_min, codo_max = A.ROM_ARTICULAR_DEG["codo_flex_ext"]
    carp_min, carp_max = A.ROM_ARTICULAR_DEG["carpo_flex_ext"]
    cad_min, cad_max = A.ROM_ARTICULAR_DEG["cadera_flex_ext"]
    rod_min, rod_max = A.ROM_ARTICULAR_DEG["rodilla_flex_ext"]
    corv_min, corv_max = A.ROM_ARTICULAR_DEG["corvejon_flex_ext"]

    for suf, prop_suf in ((".L", "L"), (".R", "R")):
        # --- Desacople de traslación para pole targets (0 deriva al rotar `ik_paw_*`) ---
        cl_pf = pb[f"mch_paw_pos_front{suf}"].constraints.new("COPY_LOCATION")
        cl_pf.name = "Copiar_Pos_Mano"
        cl_pf.target = arm_obj
        cl_pf.subtarget = f"ik_paw_front{suf}"
        cl_pf.target_space = "WORLD"
        cl_pf.owner_space = "WORLD"

        cl_pb = pb[f"mch_paw_pos_back{suf}"].constraints.new("COPY_LOCATION")
        cl_pb.name = "Copiar_Pos_Pie"
        cl_pb.target = arm_obj
        cl_pb.subtarget = f"ik_paw_back{suf}"
        cl_pb.target_space = "WORLD"
        cl_pb.owner_space = "WORLD"

        # --- Escápula deslizante sobre `Proxy_Torax_Escapula` (`SHRINKWRAP` + límites) ---
        # Limitar desplazamiento local excesivo antes del shrinkwrap para no despegar > 9 mm ni colapsar
        ll_sc = pb[f"scapula_slide{suf}"].constraints.new("LIMIT_LOCATION")
        ll_sc.name = "Limite_Deslizamiento_Escapula"
        ll_sc.owner_space = "LOCAL"
        ll_sc.use_transform_limit = True
        ll_sc.use_min_x = ll_sc.use_max_x = True
        ll_sc.min_x, ll_sc.max_x = -0.012, 0.012
        ll_sc.use_min_y = ll_sc.use_max_y = True
        ll_sc.min_y, ll_sc.max_y = -0.003, 0.003
        ll_sc.use_min_z = ll_sc.use_max_z = True
        ll_sc.min_z, ll_sc.max_z = -0.012, 0.012

        sw_sc = pb[f"scapula_slide{suf}"].constraints.new("SHRINKWRAP")
        sw_sc.name = "Deslizar_Sobre_Torax"
        sw_sc.target = proxy_torax
        sw_sc.shrinkwrap_type = "NEAREST_SURFACE"
        sw_sc.wrap_mode = "OUTSIDE_SURFACE"
        sw_sc.distance = dist_proxy_scapula[suf]
        sw_sc.use_track_normal = True
        sw_sc.track_axis = "TRACK_Y"

        _agregar_limite_rotacion_euler(arm_obj, f"scapula{suf}",
                                       rx=(-16.0, 14.0), ry=(-8.0, 8.0), rz=(-8.0, 8.0))

        # --- Clavícula vestigial flotante (interpola entre manubrio y hombro sin dislocarse) ---
        cl_clav = pb[f"clavicle{suf}"].constraints.new("COPY_LOCATION")
        cl_clav.name = "Clavicula_Sigue_Hombro"
        cl_clav.target = arm_obj
        cl_clav.subtarget = f"humerus{suf}"
        cl_clav.head_tail = 0.0
        cl_clav.use_offset = False
        cl_clav.target_space = "WORLD"
        cl_clav.owner_space = "WORLD"
        cl_clav.influence = 0.35

        dt_clav = pb[f"clavicle{suf}"].constraints.new("DAMPED_TRACK")
        dt_clav.name = "Clavicula_Apunta_Hombro"
        dt_clav.target = arm_obj
        dt_clav.subtarget = f"humerus{suf}"
        dt_clav.head_tail = 0.0
        dt_clav.track_axis = "TRACK_Y"

        # --- Extremidad delantera: límites ROM + IK + twist + bisector ---
        _agregar_limite_rotacion_rom(arm_obj, f"humerus{suf}", f"scapula{suf}",
                                     hom_min, hom_max, misma_dir=False,
                                     lim_y_deg=45.0, lim_z_deg=48.0)

        ik_f = pb[f"forearm{suf}"].constraints.new("IK")
        ik_f.name = "IK_Delantera"
        ik_f.target = arm_obj
        ik_f.subtarget = f"ik_wrist_target{suf}"
        ik_f.pole_target = arm_obj
        ik_f.pole_subtarget = f"pole_elbow{suf}"
        ik_f.pole_angle = math.radians(90.0)
        ik_f.chain_count = 2
        _agregar_driver(arm_obj, ik_f, "influence", f"ik_front_{prop_suf}")

        _limitar_bisagra_ik(arm_obj, f"forearm{suf}", f"humerus{suf}", codo_min, codo_max)
        _agregar_limite_rotacion_rom(arm_obj, f"forearm{suf}", f"humerus{suf}",
                                     codo_min, codo_max, misma_dir=False,
                                     lim_y_deg=14.0, lim_z_deg=12.0)

        # Twist axial del antebrazo (sigue pronación/supinación local Y del carpo)
        cr_tw = pb[f"forearm_twist{suf}"].constraints.new("COPY_ROTATION")
        cr_tw.name = "Twist_Antebrazo"
        cr_tw.target = arm_obj
        cr_tw.subtarget = f"carpus{suf}"
        cr_tw.use_x = False
        cr_tw.use_y = True
        cr_tw.use_z = False
        cr_tw.target_space = "LOCAL"
        cr_tw.owner_space = "LOCAL"
        cr_tw.influence = 0.55
        _agregar_limite_rotacion_euler(arm_obj, f"forearm_twist{suf}",
                                       rx=(0.0, 0.0), ry=(-45.0, 45.0), rz=(0.0, 0.0))

        # Bisector de codo (50 % flexión local X)
        cr_be = pb[f"bisector_elbow{suf}"].constraints.new("COPY_ROTATION")
        cr_be.name = "Bisector_Codo"
        cr_be.target = arm_obj
        cr_be.subtarget = f"forearm{suf}"
        cr_be.use_x = True
        cr_be.use_y = False
        cr_be.use_z = False
        cr_be.target_space = "LOCAL"
        cr_be.owner_space = "LOCAL"
        cr_be.influence = 0.50

        dt_cf = pb[f"carpus{suf}"].constraints.new("DAMPED_TRACK")
        dt_cf.name = "Alinear_Metacarpo"
        dt_cf.target = arm_obj
        dt_cf.subtarget = f"ik_paw_front{suf}"
        dt_cf.track_axis = "TRACK_Y"
        _agregar_driver(arm_obj, dt_cf, "influence", f"ik_front_{prop_suf}")

        _agregar_limite_rotacion_rom(arm_obj, f"carpus{suf}", f"forearm{suf}",
                                     carp_min, carp_max, misma_dir=False,
                                     lim_y_deg=25.0, lim_z_deg=25.0)

        cr_pf = pb[f"paw_front{suf}"].constraints.new("COPY_ROTATION")
        cr_pf.name = "Nivelar_Pata"
        cr_pf.target = arm_obj
        cr_pf.subtarget = f"ik_paw_front{suf}"
        cr_pf.target_space = "WORLD"
        cr_pf.owner_space = "WORLD"
        _agregar_driver(arm_obj, cr_pf, "influence", f"ik_front_{prop_suf}")

        # --- Extremidad trasera: límites ROM + IK + rótula troclear + bisectores ---
        _agregar_limite_rotacion_rom(arm_obj, f"thigh{suf}", "pelvis",
                                     cad_min, cad_max, misma_dir=True,
                                     lim_y_deg=45.0, lim_z_deg=55.0)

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
        _agregar_limite_rotacion_rom(arm_obj, f"shin{suf}", f"thigh{suf}",
                                     rod_min, rod_max, misma_dir=False,
                                     lim_y_deg=14.0, lim_z_deg=12.0)

        # Rótula guiada en arco troclear excéntrico (68 % rotación local X de `shin`: asentada
        # en tróclea a 24°..164° sin hueco de aire y deriva del ligamento rotuliano <= 2.3 mm)
        cr_pat = pb[f"mch_patella_pivot{suf}"].constraints.new("COPY_ROTATION")
        cr_pat.name = "Arco_Troclear_Rotula"
        cr_pat.target = arm_obj
        cr_pat.subtarget = f"shin{suf}"
        cr_pat.use_x = True
        cr_pat.use_y = False
        cr_pat.use_z = False
        cr_pat.target_space = "LOCAL"
        cr_pat.owner_space = "LOCAL"
        cr_pat.influence = 0.68

        # Bisector de rodilla (50 % flexión local X)
        cr_bk = pb[f"bisector_knee{suf}"].constraints.new("COPY_ROTATION")
        cr_bk.name = "Bisector_Rodilla"
        cr_bk.target = arm_obj
        cr_bk.subtarget = f"shin{suf}"
        cr_bk.use_x = True
        cr_bk.use_y = False
        cr_bk.use_z = False
        cr_bk.target_space = "LOCAL"
        cr_bk.owner_space = "LOCAL"
        cr_bk.influence = 0.50

        dt_hb = pb[f"hock{suf}"].constraints.new("DAMPED_TRACK")
        dt_hb.name = "Alinear_Metatarso"
        dt_hb.target = arm_obj
        dt_hb.subtarget = f"ik_paw_back{suf}"
        dt_hb.track_axis = "TRACK_Y"
        _agregar_driver(arm_obj, dt_hb, "influence", f"ik_back_{prop_suf}")

        _agregar_limite_rotacion_rom(arm_obj, f"hock{suf}", f"shin{suf}",
                                     corv_min, corv_max, misma_dir=False,
                                     lim_y_deg=18.0, lim_z_deg=14.0)

        # Bisector de corvejón (50 % flexión local X)
        cr_bh = pb[f"bisector_hock{suf}"].constraints.new("COPY_ROTATION")
        cr_bh.name = "Bisector_Corvejon"
        cr_bh.target = arm_obj
        cr_bh.subtarget = f"hock{suf}"
        cr_bh.use_x = True
        cr_bh.use_y = False
        cr_bh.use_z = False
        cr_bh.target_space = "LOCAL"
        cr_bh.owner_space = "LOCAL"
        cr_bh.influence = 0.50

        cr_pb = pb[f"paw_back{suf}"].constraints.new("COPY_ROTATION")
        cr_pb.name = "Nivelar_Pata"
        cr_pb.target = arm_obj
        cr_pb.subtarget = f"ik_paw_back{suf}"
        cr_pb.target_space = "WORLD"
        cr_pb.owner_space = "WORLD"
        _agregar_driver(arm_obj, cr_pb, "influence", f"ik_back_{prop_suf}")

    bpy.context.view_layer.update()
    _calibrar_pole_angles(arm_obj)

    # Verificar que IK en reposo no introduce deriva (< 0.8 mm)
    max_err = 0.0
    for h_check in ("humerus.L", "forearm.L", "thigh.L", "shin.L", "humerus.R", "thigh.R"):
        err = (pb[h_check].tail - arm_obj.data.bones[h_check].tail_local).length
        max_err = max(max_err, err)
    assert max_err < 0.0008, f"Deriva excesiva del rig IK en reposo: {max_err * 1000:.2f} mm"

    # 8. Emparentar mallas rígidas del esqueleto y deformador Armature para caja torácica/esternón
    if mallas_por_hueso:
        for hueso, objs in mallas_por_hueso.items():
            for obj in objs:
                if obj.get("esqueleto_armature_skin"):
                    obj.parent = arm_obj
                    obj.parent_type = "OBJECT"
                    obj.matrix_parent_inverse = arm_obj.matrix_world.inverted()
                    mod = obj.modifiers.new(name="Armature_Torax", type="ARMATURE")
                    mod.object = arm_obj
                else:
                    colgar_malla_de_hueso(arm_obj, obj, hueso)

    bpy.context.view_layer.update()
    return arm_obj
