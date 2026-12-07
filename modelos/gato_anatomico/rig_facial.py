"""Capa 4B — Rig Facial CatFACS completo (`rig_facial.py`) para `modelos/gato_anatomico/` (Blender 5.x).

Implementa el sistema científico **CatFACS** (Caeiro, Burrows & Waller 2017) sobre `Rig_Gato_Anatomico`
y el módulo cefálico de `cabeza.py`:

- **7 Ear Action Descriptors independientes `.L` / `.R`:** `EAD101` (adelante), `EAD102` (juntas),
  `EAD103` (aplanadas / *airplane ears* + Shape Key correctivo de Bolsa de Henry), `EAD104` (rotadas
  afuera / radar hasta ~140°), `EAD105` (caídas), `EAD106` (atrás), `EAD107` (comprimidas), con
  **0,000 mm de deformación en la bóveda craneal**.
- **Ojos y Párpados:** `AU143_blink_L/R` (cierre esférico seguro), `AU47_squint_L/R` (parpadeo lento),
  `wide_eyes`, `nictitating_L/R` (tercer párpado funcional), `pupil_dilation` (rendija -> dilatada),
  `eye_yaw` y `eye_pitch`.
- **Boca, Nariz y Lengua:** `AU25_lips_part`, `AU26_jaw_drop`, `AU27_mouth_stretch` (con retracción
  labial automática + volumen de mejilla), `AU9_10_snarl` (arruga nasal + labio superior), `AD81_chew`,
  `tongue_out`, `tongue_curl`.
- **Vibrisas (*Whisker Pads*):** `AU200_whiskers_retract`, `AU201_whiskers_protract`,
  `AU202_whiskers_raise` sincronizados en `Cabeza_Piel` y `Vibrisas_Hero`.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

from . import anatomia as A
from . import cabeza as C
from . import rig_esqueleto as R

# Propiedades CatFACS (todas animables por keyframes en el armature)
PROPS_CATFACS = {
    # Orejas — 7 Ear Action Descriptors (independientes .L y .R)
    "EAD101_L": 0.0, "EAD101_R": 0.0,   # Ears Forward
    "EAD102_L": 0.0, "EAD102_R": 0.0,   # Ear Adductor
    "EAD103_L": 0.0, "EAD103_R": 0.0,   # Ear Flattener (airplane ears)
    "EAD104_L": 0.0, "EAD104_R": 0.0,   # Ear Rotator (radar)
    "EAD105_L": 0.0, "EAD105_R": 0.0,   # Ears Downward
    "EAD106_L": 0.0, "EAD106_R": 0.0,   # Ears Backwards
    "EAD107_L": 0.0, "EAD107_R": 0.0,   # Ear Constrictor
    # Ojos y párpados
    "AU143_blink_L": 0.0, "AU143_blink_R": 0.0,
    "AU47_squint_L": 0.0, "AU47_squint_R": 0.0,
    "wide_eyes": 0.0,
    "nictitating_L": 0.0, "nictitating_R": 0.0,
    "pupil_dilation": 0.35,             # 0.0 = rendija vertical, 1.0 = redonda dilatada
    "eye_yaw": 0.0,                     # -1.0 derecha .. +1.0 izquierda
    "eye_pitch": 0.0,                   # -1.0 abajo .. +1.0 arriba
    # Boca, nariz y lengua
    "AU25_lips_part": 0.0,
    "AU26_jaw_drop": 0.0,
    "AU27_mouth_stretch": 0.0,
    "AU9_10_snarl": 0.0,
    "AD81_chew": 0.0,
    "tongue_out": 0.0,
    "tongue_curl": 0.0,
    # Almohadillas de vibrisas
    "AU200_whiskers_retract": 0.0,
    "AU201_whiskers_protract": 0.0,
    "AU202_whiskers_raise": 0.0,
}


def _suave(a: float, b: float, x: float) -> float:
    """Smoothstep estándar que soporta tanto bordes ascendentes (`a < b`) como descendentes (`a > b`)."""
    denom = b - a
    if abs(denom) < 1e-9:
        return 0.0
    t = min(1.0, max(0.0, (x - a) / denom))
    return t * t * (3.0 - 2.0 * t)


def registrar_props_catfacs(arm_obj: bpy.types.Object):
    """Registra las propiedades custom CatFACS en `arm_obj` (idempotente; llamar antes de shaders con drivers)."""
    for k, v in PROPS_CATFACS.items():
        arm_obj[k] = float(v)
        ui = arm_obj.id_properties_ui(k)
        if k in ("eye_yaw", "eye_pitch", "tongue_curl"):
            ui.update(min=-1.0, max=1.0, soft_min=-1.0, soft_max=1.0)
        else:
            ui.update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)
    # Obligatorio en Blender 5.x: sincronizar las nuevas IDProps al depsgraph antes de evaluar drivers!
    arm_obj.update_tag()
    bpy.context.view_layer.update()


def _driver_expr(arm_obj, destino, data_path: str, vars_props: dict[str, str], expr: str, index: int = -1):
    fc = destino.driver_add(data_path, index) if index >= 0 else destino.driver_add(data_path)
    drv = fc.driver
    drv.type = "SCRIPTED"
    for var_name, prop_name in vars_props.items():
        v = drv.variables.new()
        v.name = var_name
        v.type = "SINGLE_PROP"
        tgt = v.targets[0]
        tgt.id_type = "OBJECT"
        tgt.id = arm_obj
        tgt.data_path = f'["{prop_name}"]'
    drv.expression = expr
    return fc


# ================================================================================================
# 1. PESOS TOPOLÓGICOS DE CABEZA (0,000 % PESO DE OREJAS EN EL CRÁNEO) Y LENGUA
# ================================================================================================
def _asignar_pesos_cabeza(cabeza_obj: bpy.types.Object, arm_obj: bpy.types.Object):
    """Pesa `Cabeza_Piel` a `head`, `jaw` (100 % por topología) y `neck_3/4` (base del cuello)."""
    mesh = cabeza_obj.data
    n_v = len(mesh.vertices)

    # Leer atributos CustomData a listas Python ANTES de crear vertex_groups (regla Blender 5.x!)
    def _leer_attr(nombre: str) -> list[float]:
        attr = mesh.attributes.get(nombre)
        if attr is None:
            return [0.0] * n_v
        vals = [0.0] * n_v
        attr.data.foreach_get("value", vals)
        return vals

    mand = _leer_attr("mandibula")
    labio = _leer_attr("labio")
    prof = _leer_attr("boca_prof")

    vg_head = cabeza_obj.vertex_groups.new(name="head")
    vg_jaw = cabeza_obj.vertex_groups.new(name="jaw")
    vg_n4 = cabeza_obj.vertex_groups.new(name="neck_4")
    vg_n3 = cabeza_obj.vertex_groups.new(name="neck_3")
    vg_smooth = cabeza_obj.vertex_groups.new(name="Corrective_Mask")

    for v in mesh.vertices:
        vi = v.index
        p = v.co

        # 1. Peso mandibular de BISAGRA REAL sobre el pivote TMJ (`y = -0.222, z = 0.278`):
        #    - El cuerpo óseo de la mandíbula (`z <= z_lip - 0.007`) rota RÍGIDO (1.0) como una palanca
        #      de bisagra desde TMJ (-0.222) hasta el mentón (-0.283), cayendo a 0.0 exacto en TMJ/cuello!
        #    - El borde labial/comisura (`y = -0.256, z ~ z_lip`) se pliega elásticamente en vértice `<`
        #      (`w_comisura = 0.34`) conectando suavemente el labio superior (0.0) con la mandíbula rígida (1.0),
        #      sin dejar jamás salir la lengua por debajo ni bajar la garganta trasera!
        w_comisura = 0.34
        y_com = C.LABIO_COMISURA_Y
        z_lip = C.labio_z(p)
        t_lip = min(1.0, max(0.0, (y_com - p.y) / max(y_com - (-0.278), 1e-6)))
        w_lip = w_comisura + (1.0 - w_comisura) * (t_lip ** 0.90)
        # Transición vertical del borde labial (w_lip) al hueso mandibular rígido de abajo (1.0)
        w_hueso_z = _suave(z_lip, z_lip - 0.0085, p.z)
        w_mand_frente = w_lip + (1.0 - w_lip) * w_hueso_z

        w_jaw = 0.0
        if prof[vi] > 0.0:
            # Interior de la cavidad bucal: piso mandibular rota CON el hueso de la mandíbula
            if labio[vi] < -0.5:
                w_prof = 1.0 - 0.65 * _suave(0.68, 0.98, prof[vi])
                # Sigue al hueso rígido en el piso central y al labio en el borde de la comisura
                w_piso = max(w_lip, _suave(0.014, 0.007, abs(p.x)) * _suave(-0.244, -0.260, p.y))
                w_jaw = w_piso * w_prof
            elif abs(labio[vi]) < 0.25:  # vértice comisura
                w_jaw = w_comisura * (1.0 - 0.65 * prof[vi])
            elif prof[vi] > 0.95:       # vértice fondo de garganta
                w_jaw = 0.20
        elif mand[vi] > 0.5:
            # Piel del mentón y labio inferior: bisagra rígida en la quijada, vértice elástico en comisura!
            w_jaw = w_mand_frente
        elif p.y >= y_com - 0.002 and p.y < -0.218 and p.z > 0.246:
            # Mejilla trasera entre la comisura (-0.256) y el pivote TMJ (-0.222):
            # - arriba de z_lip+2mm (pómulo): 0.0 fijo al cráneo
            # - en el borde inferior óseo de la quijada: sigue rígidamente hasta TMJ y cae a 0.0 detrás de TMJ!
            w_vert = _suave(z_lip + 0.002, z_lip - 0.011, p.z)
            w_tmj = _suave(-0.218, -0.242, p.y)
            w_bot = _suave(0.246, 0.256, p.z)
            w_jaw = 0.96 * w_vert * w_tmj * w_bot

        # 2. Transición suave de la base del cuello (nuca/garganta baja) hacia neck_4 y neck_3
        w_neck = _suave(-0.206, -0.186, p.y) * _suave(0.284, 0.248, p.z)
        w_neck = min(w_neck, 1.0 - w_jaw)

        w_head = max(0.0, 1.0 - w_jaw - w_neck)
        if w_head > 1e-4:
            vg_head.add([vi], w_head, "REPLACE")
        if w_jaw > 1e-4:
            vg_jaw.add([vi], w_jaw, "REPLACE")
        if w_neck > 1e-4:
            frac_n3 = _suave(0.270, 0.248, p.z)
            if w_neck * (1.0 - frac_n3) > 1e-4:
                vg_n4.add([vi], w_neck * (1.0 - frac_n3), "REPLACE")
            if w_neck * frac_n3 > 1e-4:
                vg_n3.add([vi], w_neck * frac_n3, "REPLACE")

        # Máscara de Corrective Smooth solo en comisura/garganta/cuello (deja nítidos ojos/narinas/labios)
        d_comisura = Vector((abs(p.x) - 0.024, p.y - C.LABIO_COMISURA_Y, p.z - 0.278)).length
        w_sm = max(w_neck * 0.8, 0.55 * math.exp(-0.5 * (d_comisura / 0.012) ** 2))
        if w_sm > 0.05:
            vg_smooth.add([vi], min(1.0, w_sm), "REPLACE")

    # Conectar modificadores en orden exacto sin bpy.ops: Armature (DQ) -> Corrective Smooth -> Subdivision
    cabeza_obj.parent = arm_obj
    subd_prev = cabeza_obj.modifiers.get("Subdivision")
    subd_lvl = (subd_prev.levels, subd_prev.render_levels) if subd_prev else (1, 1)
    if subd_prev:
        cabeza_obj.modifiers.remove(subd_prev)

    mod_arm = cabeza_obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True

    mod_cs = cabeza_obj.modifiers.new("CorrectiveSmooth", "CORRECTIVE_SMOOTH")
    mod_cs.smooth_type = "LENGTH_WEIGHTED"
    mod_cs.factor = 0.45
    mod_cs.iterations = 3
    mod_cs.vertex_group = "Corrective_Mask"

    subd_new = cabeza_obj.modifiers.new("Subdivision", "SUBSURF")
    subd_new.levels, subd_new.render_levels = subd_lvl
    subd_new.boundary_smooth = "PRESERVE_CORNERS"


def _asignar_pesos_lengua(lengua_obj: bpy.types.Object, arm_obj: bpy.types.Object):
    """Pesa `Lengua_Hero` suavemente a `jaw`, `tongue_1` y `tongue_2`."""
    M = A.MANDIBULA
    y0, y1, y2 = M["tongue_root"].y, M["tongue_mid"].y, M["tongue_tip"].y
    vg_j = lengua_obj.vertex_groups.new(name="jaw")
    vg_1 = lengua_obj.vertex_groups.new(name="tongue_1")
    vg_2 = lengua_obj.vertex_groups.new(name="tongue_2")
    for v in lengua_obj.data.vertices:
        y = v.co.y
        if y >= y0:
            vg_j.add([v.index], 0.7, "REPLACE")
            vg_1.add([v.index], 0.3, "REPLACE")
        elif y >= y1:
            t = (y0 - y) / max(y0 - y1, 1e-6)
            vg_1.add([v.index], 1.0 - 0.5 * t, "REPLACE")
            vg_2.add([v.index], 0.5 * t, "REPLACE")
        else:
            t = min(1.0, (y1 - y) / max(y1 - y2, 1e-6))
            vg_1.add([v.index], 0.5 * (1.0 - t), "REPLACE")
            vg_2.add([v.index], 0.5 + 0.5 * t, "REPLACE")
    lengua_obj.parent = arm_obj
    mod = lengua_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


# ================================================================================================
# 2. SHAPE KEYS CATFACS EN CABEZA, OREJAS Y VIBRISAS
# ================================================================================================
def _crear_shape_keys_cabeza(partes: dict, arm_obj: bpy.types.Object):
    """Genera todos los Shape Keys anatómicos de `Cabeza_Piel` y sus drivers CatFACS."""
    obj = partes["cabeza"]
    mesh = obj.data
    n_v = len(mesh.vertices)

    # Leer atributos antes de crear shape keys
    def _attr(nom: str) -> list[float]:
        a = mesh.attributes.get(nom)
        vals = [0.0] * n_v
        if a is not None:
            a.data.foreach_get("value", vals)
        return vals

    mand = _attr("mandibula")
    labio = _attr("labio")
    prof = _attr("boca_prof")

    basis = obj.shape_key_add(name="Basis", from_mix=False)
    coords = [v.co.copy() for v in basis.data]

    def _nuevo_sk(nombre: str) -> bpy.types.ShapeKey:
        sk = obj.shape_key_add(name=nombre, from_mix=False)
        for i, p in enumerate(coords):
            sk.data[i].co = p.copy()
        return sk

    # --- A. Párpados por lado: AU143_blink_L/R, AU47_squint_L/R y wide_eyes ---
    ojo_r = A.OJO_L["radius"]
    r_seguro = ojo_r + 0.0022  # margen seguro bajo Subsurf (0 intersección con la córnea!)

    for suf, signo, prop_s in ((".L", 1, "L"), (".R", -1, "R")):
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        yaw = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        pitch = math.radians(A.OJO_L["pitch_deg"])
        eje_ojo = Vector((math.sin(yaw), -math.cos(yaw), math.sin(pitch))).normalized()
        eje_up = Vector((0, 0, 1))
        eje_lat = eje_ojo.cross(eje_up).normalized()
        if eje_lat.x * signo < 0:
            eje_lat = -eje_lat
        eje_up = eje_lat.cross(eje_ojo).normalized()
        if eje_up.z < 0:
            eje_up = -eje_up

        sk_blink = _nuevo_sk(f"AU143_blink_{prop_s}")
        sk_squint = _nuevo_sk(f"AU47_squint_{prop_s}")

        for i, p in enumerate(coords):
            if p.x * signo < 0.003:
                continue
            d = p - ojo_c
            dist = d.length
            if dist > 0.022 or d.dot(eje_ojo) < 0.001:
                continue
            u_lat = d.dot(eje_lat)
            u_up = d.dot(eje_up)
            # Influencia suave centrada en la abertura palpebral (1.0 en todo el borde, 0 en comisuras y arco)
            w_rad = _suave(0.0215, 0.0138, dist)
            w_hor = max(0.0, 1.0 - (abs(u_lat) / 0.0155) ** 2.8)
            w = w_rad * w_hor
            if w <= 1e-4:
                continue

            # Línea de cierre almendrada ligeramente por debajo del ecuador (párpado superior recorre ~74 %)
            z_cierre = -0.0014 + 0.0020 * (u_lat / 0.0110)
            es_exterior = dist >= (ojo_r + 0.0002)

            # 1) Blink completo (AU143): cierre hermético siguiendo el casquete esférico seguro (0 clipping!)
            u_up_blink = u_up + (z_cierre - u_up) * w
            p_b = ojo_c + eje_ojo * d.dot(eje_ojo) + eje_lat * u_lat + eje_up * u_up_blink
            dir_b = p_b - ojo_c
            if es_exterior:
                r_obj = max(dist, r_seguro)
                if dir_b.length < r_obj:
                    p_b = ojo_c + dir_b.normalized() * r_obj
            sk_blink.data[i].co = p_b

            # 2) Squint / parpadeo lento de confianza (AU47): cierra ~50 % arriba y sube ~60 % abajo
            frac_sq = 0.50 if u_up >= z_cierre else 0.62
            u_up_sq = u_up + (z_cierre - u_up) * frac_sq * w
            p_s = ojo_c + eje_ojo * d.dot(eje_ojo) + eje_lat * u_lat + eje_up * u_up_sq
            dir_s = p_s - ojo_c
            if es_exterior:
                r_obj = max(dist, r_seguro)
                if dir_s.length < r_obj:
                    p_s = ojo_c + dir_s.normalized() * r_obj
            sk_squint.data[i].co = p_s

        _driver_expr(arm_obj, sk_blink, "value", {"v": f"AU143_blink_{prop_s}"}, "v")
        _driver_expr(arm_obj, sk_squint, "value", {"v": f"AU47_squint_{prop_s}"}, "v")

    # Wide eyes bilateral (susto / caza)
    sk_wide = _nuevo_sk("wide_eyes")
    for i, p in enumerate(coords):
        for signo in (1, -1):
            ojo_c = Vector((signo * A.OJO_L["center"].x, A.OJO_L["center"].y, A.OJO_L["center"].z))
            d = p - ojo_c
            if d.length < 0.020 and d.z > 0.001 and d.y < -0.001:
                w = _suave(0.020, 0.011, d.length) * _suave(0.001, 0.006, d.z)
                sk_wide.data[i].co += Vector((0.0, 0.0008 * w, 0.0028 * w))
    _driver_expr(arm_obj, sk_wide, "value", {"v": "wide_eyes"}, "v")

    # --- B. Boca y Nariz: AU25_lips_part, labio_abre_auto y AU9_10_snarl ---
    sk_part = _nuevo_sk("AU25_lips_part")
    sk_abre = _nuevo_sk("labio_abre_auto")
    sk_snarl = _nuevo_sk("AU9_10_snarl")

    for i, p in enumerate(coords):
        ax = abs(p.x)
        # Zona del labio superior exterior (delante de comisura, excluyendo mandíbula y cavidad interna)
        es_labio_sup_ext = (mand[i] < 0.5) and (prof[i] <= 0.25) and (p.y < C.LABIO_COMISURA_Y + 0.004)
        dz_lab = p.z - C.labio_z(p)

        if es_labio_sup_ext and -0.002 <= dz_lab <= 0.014:
            # AU25: separación sutil del borde del labio superior
            w_p = _suave(0.008, 0.000, abs(dz_lab)) * _suave(C.LABIO_COMISURA_Y + 0.002, -0.286, p.y)
            sk_part.data[i].co += Vector((0.0, 0.0004 * w_p, 0.0014 * w_p))

            # labio_abre_auto: levanta el borde labial sobre los caninos preservando los whisker pads redondos (:3)
            w_up = _suave(0.011, 0.000, dz_lab) * _suave(C.LABIO_COMISURA_Y + 0.002, -0.280, p.y)
            sk_abre.data[i].co += Vector((0.0, 0.0014 * w_up, 0.0032 * w_up))

            # AU9_10_snarl: retracción agresiva del labio superior sobre los caninos + ligera elevación lateral
            w_can = math.exp(-0.5 * ((ax - 0.0095) / 0.0080) ** 2) * _suave(0.013, 0.000, dz_lab) * _suave(C.LABIO_COMISURA_Y, -0.282, p.y)
            sk_snarl.data[i].co += Vector((math.copysign(0.0012 * w_can, p.x) if ax > 0.002 else 0.0,
                                           0.0022 * w_can, 0.0046 * w_can))

        # Tensión elástica del labio inferior al abrir: afina suavemente los costados del mentón hacia
        # una silueta en "V" felina (ancho en las comisuras, estrecho y compacto en la barbilla!)
        if mand[i] > 0.5 and ax > 0.003:
            w_v = _suave(C.LABIO_COMISURA_Y + 0.002, -0.280, p.y) * _suave(0.003, 0.014, ax)
            sk_abre.data[i].co += Vector((-math.copysign(0.0028 * w_v, p.x), 0.0010 * w_v, 0.0))

        # Pliegue elástico de la comisura hacia adentro y ligeramente arriba/atrás al rotar la bisagra
        w_com_pinch = C._gauss(Vector((ax, p.y, p.z)), Vector((0.020, C.LABIO_COMISURA_Y + 0.001, 0.275)), 0.009, 0.009, 0.009)
        if w_com_pinch > 0.02 and ax > 0.008:
            sk_abre.data[i].co += Vector((-math.copysign(0.0016 * w_com_pinch, p.x), 0.0014 * w_com_pinch, 0.0014 * w_com_pinch))

        # Abultamiento orgánico sutil de la mejilla/masetero al abrir fuerte la mandíbula
        w_cheeks = C._gauss(Vector((ax, p.y, p.z)), Vector((0.036, -0.244, 0.282)), 0.012, 0.014, 0.012)
        if w_cheeks > 0.02 and ax > 0.015:
            sk_abre.data[i].co += Vector((math.copysign(0.0012 * w_cheeks, p.x), 0.0010 * w_cheeks, 0.0005 * w_cheeks))

        # Arruga del puente nasal en bufido (AU9_10_snarl)
        w_bridge = C._gauss(Vector((ax, p.y, p.z)), Vector((0.006, -0.280, 0.296)), 0.010, 0.010, 0.006)
        if w_bridge > 0.02:
            arruga = 0.0007 * math.sin(p.y * 650.0)
            sk_snarl.data[i].co += Vector((0.0, 0.0022 * w_bridge, (0.0024 + arruga) * w_bridge))

    _driver_expr(arm_obj, sk_part, "value", {"v": "AU25_lips_part"}, "v")
    _driver_expr(
        arm_obj, sk_abre, "value",
        {"d": "AU26_jaw_drop", "s": "AU27_mouth_stretch"},
        "min(1.0, 0.55 * d + 1.0 * s)",
    )
    _driver_expr(arm_obj, sk_snarl, "value", {"v": "AU9_10_snarl"}, "v")

    # --- C. Almohadillas de vibrisas: AU200 (atrás), AU201 (adelante), AU202 (arriba) ---
    sk_w_ret = _nuevo_sk("AU200_whiskers_retract")
    sk_w_pro = _nuevo_sk("AU201_whiskers_protract")
    sk_w_rai = _nuevo_sk("AU202_whiskers_raise")

    for i, p in enumerate(coords):
        if mand[i] > 0.5 or prof[i] > 0.15:
            continue
        ax = abs(p.x)
        w_pad = C._gauss(Vector((ax, p.y, p.z)), Vector((0.0135, -0.286, 0.2795)), 0.0105, 0.0105, 0.0078)
        if w_pad > 0.015:
            sgn = 1.0 if p.x >= 0.0 else -1.0
            sk_w_ret.data[i].co += Vector((-sgn * 0.0018 * w_pad,  0.0030 * w_pad, -0.0006 * w_pad))
            sk_w_pro.data[i].co += Vector(( sgn * 0.0022 * w_pad, -0.0036 * w_pad,  0.0004 * w_pad))
            sk_w_rai.data[i].co += Vector(( sgn * 0.0010 * w_pad,  0.0006 * w_pad,  0.0028 * w_pad))

    _driver_expr(arm_obj, sk_w_ret, "value", {"v": "AU200_whiskers_retract"}, "v")
    _driver_expr(arm_obj, sk_w_pro, "value", {"v": "AU201_whiskers_protract"}, "v")
    _driver_expr(arm_obj, sk_w_rai, "value", {"v": "AU202_whiskers_raise"}, "v")


def _crear_shape_keys_orejas(partes: dict, arm_obj: bpy.types.Object):
    """Shape Keys correctivos en `Oreja_Hero.L/.R`: Bolsa de Henry (`EAD103`) y constricción (`EAD107`)."""
    for suf, prop_s, clave_obj, clave_meta in (
        (".L", "L", "oreja_l", "meta_oreja_l"),
        (".R", "R", "oreja_r", "meta_oreja_r"),
    ):
        obj = partes[clave_obj]
        meta = partes[clave_meta]
        eje_lat, eje_fwd, eje_up = meta["eje_lat"], meta["eje_fwd"], meta["eje_up"]

        basis = obj.shape_key_add(name="Basis", from_mix=False)
        coords = [v.co.copy() for v in basis.data]

        sk_henry = obj.shape_key_add(name="EAD103_henry_flatten", from_mix=False)
        sk_const = obj.shape_key_add(name="EAD107_constrict", from_mix=False)

        for vi, w_h, t in meta["henry_idx"]:
            p = coords[vi]
            # 1) Al aplanar (EAD103), la Bolsa de Henry se estira/pliega suavemente evitando pinzamiento
            dp_h = Vector()
            if w_h > 0.01:
                dp_h += eje_lat * (-0.0026 * w_h) + eje_fwd * (0.0020 * w_h) - eje_up * (0.0015 * w_h)
            if 0.05 < t < 0.45:
                # Ligera compresión antero-posterior de la base cartilaginosa al pegarse a la sien
                dp_h += eje_fwd * (-0.0012 * math.sin(math.pi * (t - 0.05) / 0.40))
            sk_henry.data[vi].co = p + dp_h

            # 2) EAD107 Constrictor: estrecha la abertura de la concha hacia su eje central
            c_eje = A.lado(A.OREJA_L, 1 if suf == ".L" else -1)["base"].lerp(
                A.lado(A.OREJA_L, 1 if suf == ".L" else -1)["tip"], max(0.0, min(1.0, t))
            )
            lat_off = (p - c_eje).dot(eje_lat)
            w_c = math.sin(math.pi * max(0.0, min(1.0, t)))
            sk_const.data[vi].co = p - eje_lat * (0.22 * lat_off * w_c)

        _driver_expr(arm_obj, sk_henry, "value", {"v": f"EAD103_{prop_s}"}, "v")
        _driver_expr(arm_obj, sk_const, "value", {"v": f"EAD107_{prop_s}"}, "v")

        # Emparentar oreja al armature (Armature ANTES de Subdivision)
        obj.parent = arm_obj
        mod_arm = obj.modifiers.new("Armature", "ARMATURE")
        mod_arm.object = arm_obj
        mod_arm.use_deform_preserve_volume = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_move_to_index(modifier=mod_arm.name, index=0)


def _crear_shape_keys_vibrisas(partes: dict, arm_obj: bpy.types.Object):
    """Sincroniza `Vibrisas_Hero` con `AU200/201/202` y `AU9_10_snarl`."""
    obj = partes["vibrisas"]
    meta = partes["meta_vibrisas"]
    basis = obj.shape_key_add(name="Basis", from_mix=False)
    coords = [v.co.copy() for v in basis.data]

    sk_ret = obj.shape_key_add(name="AU200_retract", from_mix=False)
    sk_pro = obj.shape_key_add(name="AU201_protract", from_mix=False)
    sk_rai = obj.shape_key_add(name="AU202_raise", from_mix=False)
    sk_snr = obj.shape_key_add(name="AU9_10_snarl", from_mix=False)

    for vi, signo, es_mist, t in meta:
        p = coords[vi]
        if es_mist:
            # AU200: bigotes echados fuertemente atrás pegados a las mejillas (miedo / bufido / frote)
            sk_ret.data[vi].co = p + Vector((-signo * 0.016 * (t ** 1.2), 0.003 + 0.030 * (t ** 1.15), -0.005 * t))
            # AU201: bigotes proyectados en abanico hacia adelante (caza / curiosidad)
            sk_pro.data[vi].co = p + Vector((signo * 0.005 * t, -0.003 - 0.026 * (t ** 1.15), -0.002 * t))
            # AU202: bigotes elevados
            sk_rai.data[vi].co = p + Vector((0.0, 0.001, 0.0028 + 0.012 * t))
            # AU9_10: retracción + elevación en bufido
            sk_snr.data[vi].co = p + Vector((-signo * 0.008 * t, 0.018 * (t ** 1.1), 0.004 + 0.005 * t))
        else:
            sk_ret.data[vi].co = p.copy()
            sk_pro.data[vi].co = p.copy()
            sk_rai.data[vi].co = p.copy()
            sk_snr.data[vi].co = p.copy()

    _driver_expr(arm_obj, sk_ret, "value", {"v": "AU200_whiskers_retract"}, "v")
    _driver_expr(arm_obj, sk_pro, "value", {"v": "AU201_whiskers_protract"}, "v")
    _driver_expr(arm_obj, sk_rai, "value", {"v": "AU202_whiskers_raise"}, "v")
    _driver_expr(arm_obj, sk_snr, "value", {"v": "AU9_10_snarl"}, "v")

    R.colgar_malla_de_hueso(arm_obj, obj, "head")


# ================================================================================================
# 3. CONEXIÓN DE DRIVERS CATFACS EN HUESOS (OREJAS, MANDÍBULA, OJOS, NICTITANTE Y LENGUA)
# ================================================================================================
def conectar_rig_facial(arm_obj: bpy.types.Object, partes: dict):
    """Registra todas las propiedades CatFACS, pesa las mallas y conecta drivers sin ciclos."""
    # 1. Registrar propiedades custom CatFACS con rangos UI (idempotente)
    registrar_props_catfacs(arm_obj)

    # 2. Pesos de cabeza, lengua y Shape Keys faciales
    _asignar_pesos_cabeza(partes["cabeza"], arm_obj)
    _asignar_pesos_lengua(partes["lengua"], arm_obj)
    _crear_shape_keys_cabeza(partes, arm_obj)
    _crear_shape_keys_orejas(partes, arm_obj)
    _crear_shape_keys_vibrisas(partes, arm_obj)

    # 3. Colgar mallas rígidas (ojos, nictitantes, dientes)
    R.colgar_malla_de_hueso(arm_obj, partes["ojo_l"], "eye.L")
    R.colgar_malla_de_hueso(arm_obj, partes["ojo_r"], "eye.R")
    R.colgar_malla_de_hueso(arm_obj, partes["dientes_sup"], "head")
    R.colgar_malla_de_hueso(arm_obj, partes["dientes_inf"], "jaw")

    # Nictitantes colgadas de `head` con driver de rotación Z para deslizarse sobre el globo ocular
    for suf, signo, prop_s, clave_n in ((".L", 1, "L", "nict_l"), (".R", -1, "R", "nict_r")):
        nict = partes[clave_n]
        R.colgar_malla_de_hueso(arm_obj, nict, "head")
        # Rotación local Z alrededor del centro del ojo: reposo = yaw - signo*34° -> cubriendo = yaw + signo*16°
        yaw_base = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        ang_reposo = yaw_base - signo * math.radians(34.0)
        recorrido = signo * math.radians(44.0)
        _driver_expr(
            arm_obj, nict, "rotation_euler",
            {"n": f"nictitating_{prop_s}", "b": f"AU143_blink_{prop_s}", "s": f"AU47_squint_{prop_s}"},
            f"{ang_reposo:.6f} + {recorrido:.6f} * min(1.0, n + 0.45 * b + 0.35 * s)",
            index=2,
        )

    # 4. Drivers en huesos faciales (modo XYZ Euler para aditividad limpia de los 7 EADs)
    pb = arm_obj.pose.bones

    # 1. Mandíbula: en espacio local de `jaw` (head=-0.222 -> tail=-0.282, roll +Z),
    #    -X rota el mentón hacia ABAJO (abre la boca) y +X lo sube!
    #    Rangos anatómicos reales de Felis catus: Maullido ~14 deg, Bufido ~23-25 deg, Bostezo ~39 deg!
    pb_jaw = pb["jaw"]
    pb_jaw.rotation_mode = "XYZ"
    _driver_expr(
        arm_obj, pb_jaw, "rotation_euler",
        {"d": "AU26_jaw_drop", "s": "AU27_mouth_stretch", "c": "AD81_chew"},
        f"-min({math.radians(42.0):.5f}, {math.radians(15.0):.5f}*d + {math.radians(32.0):.5f}*s + {math.radians(8.0):.5f}*c)",
        index=0,
    )

    # Lengua (tongue_1 y tongue_2): local +Y = adelante (-Y mundo), +X = sube/arquea hacia paladar, -X = baja punta
    pb_t1 = pb["tongue_1"]
    pb_t2 = pb["tongue_2"]
    pb_t1.rotation_mode = "XYZ"
    pb_t2.rotation_mode = "XYZ"
    # tongue_1 avanza suavemente y se eleva ligeramente sobre el piso al abrir (nunca perfora el mentón!)
    _driver_expr(arm_obj, pb_t1, "location", {"o": "tongue_out"}, "0.0045 * o", index=1)
    _driver_expr(arm_obj, pb_t1, "location", {"o": "tongue_out"}, "0.0018 * o", index=2)
    _driver_expr(arm_obj, pb_t1, "rotation_euler", {"c": "tongue_curl", "o": "tongue_out"}, "0.28 * max(0.0, c) + 0.12 * o", index=0)
    # tongue_2 (punta): se proyecta adelante y se curva arriba (bufido) o abajo suavemente sobre los incisivos (bostezo)
    _driver_expr(arm_obj, pb_t2, "location", {"o": "tongue_out"}, "0.0055 * o", index=1)
    _driver_expr(arm_obj, pb_t2, "rotation_euler", {"c": "tongue_curl"}, "0.42 * c", index=0)

    # Mirada binocular de los ojos (`eye_yaw`, `eye_pitch`)
    for suf in (".L", ".R"):
        pbe = pb[f"eye{suf}"]
        pbe.rotation_mode = "XYZ"
        _driver_expr(arm_obj, pbe, "rotation_euler", {"p": "eye_pitch"}, f"{math.radians(20.0):.5f} * p", index=0)
        _driver_expr(arm_obj, pbe, "rotation_euler", {"y": "eye_yaw"},   f"{math.radians(26.0):.5f} * y", index=2)

    # 7 Ear Action Descriptors (CatFACS) independientes `.L` y `.R` sobre `ear_base` y `ear_mid`!
    # Ejes locales de `ear_base` (head->tail hacia arriba/afuera, roll hacia -Y frontal):
    # - local +Y: eje longitudinal de la oreja -> rotación Y gira la concha en radar (EAD104)!
    # - local X: inclina adelante/atrás (EAD101 adelante, EAD103/106 atrás)!
    # - local Z: abducción/aducción lateral (EAD102 juntas, EAD103/105 abatidas hacia los lados)!
    for suf, signo, p_s in ((".L", 1, "L"), (".R", -1, "R")):
        eb = pb[f"ear_base{suf}"]
        em = pb[f"ear_mid{suf}"]
        eb.rotation_mode = "XYZ"
        em.rotation_mode = "XYZ"
        vmap = {f"e{i}": f"EAD10{i}_{p_s}" for i in range(1, 8)}

        # Pitch (adelante/atrás)
        _driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{math.radians(-16.0):.5f}*e1 + {math.radians(26.0):.5f}*e3 + {math.radians(42.0):.5f}*e6",
            index=0,
        )
        # Yaw/Radar (giro de la concha alrededor de su eje longitudinal hasta ~135°!)
        _driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{signo} * ({math.radians(-18.0):.5f}*e1 + {math.radians(52.0):.5f}*e3 + {math.radians(135.0):.5f}*e4 + {math.radians(32.0):.5f}*e6)",
            index=1,
        )
        # Roll/Abatimiento lateral (EAD102 junta adentro, EAD103 airplane ears plano, EAD105 caídas)
        _driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{signo} * ({math.radians(16.0):.5f}*e2 + {math.radians(-58.0):.5f}*e3 + {math.radians(-42.0):.5f}*e5)",
            index=2,
        )
        # Flexión secundaria sutil en el cartílago medio (ear_mid) al aplanar o contraer
        _driver_expr(
            arm_obj, em, "rotation_euler", vmap,
            f"{math.radians(12.0):.5f}*e3 + {math.radians(10.0):.5f}*e6 + {math.radians(-8.0):.5f}*e7",
            index=0,
        )

    bpy.context.view_layer.update()


# ================================================================================================
# 4. PRESETS DE EXPRESIONES CATFACS Y VERIFICACIONES AUTOMÁTICAS (GATE 3)
# ================================================================================================
def _refrescar_drivers_escena(arm_obj: bpy.types.Object):
    """Fuerza reevaluación de drivers en armature, shape keys de mallas y node trees de materiales."""
    arm_obj.update_tag()
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.data.shape_keys is not None:
            obj.data.shape_keys.update_tag()
            obj.update_tag()
    for mat in bpy.data.materials:
        if mat.node_tree is not None:
            mat.node_tree.update_tag()
            mat.update_tag()
    bpy.context.view_layer.update()


def reset_facial(arm_obj: bpy.types.Object):
    """Restaura todas las unidades CatFACS a su valor neutro por defecto."""
    for k, v in PROPS_CATFACS.items():
        if k in arm_obj:
            arm_obj[k] = float(v)
    _refrescar_drivers_escena(arm_obj)


EXPRESIONES_CATFACS = {
    "neutra": {},
    "alerta_curiosa": {
        "EAD101_L": 0.9, "EAD101_R": 0.9, "EAD102_L": 0.4, "EAD102_R": 0.4,
        "pupil_dilation": 0.15, "AU201_whiskers_protract": 0.55,
    },
    "caza_pupila_dilatada": {
        "EAD101_L": 1.0, "EAD101_R": 1.0, "wide_eyes": 0.75,
        "pupil_dilation": 0.95, "AU201_whiskers_protract": 1.0, "AU202_whiskers_raise": 0.3,
    },
    "parpadeo_lento_confianza": {
        "AU47_squint_L": 0.85, "AU47_squint_R": 0.85, "nictitating_L": 0.25, "nictitating_R": 0.25,
        "EAD105_L": 0.25, "EAD105_R": 0.25, "pupil_dilation": 0.28,
    },
    "ojos_cerrados_siesta": {
        "AU143_blink_L": 1.0, "AU143_blink_R": 1.0, "EAD105_L": 0.35, "EAD105_R": 0.35,
    },
    "orejas_radar_asim": {
        "EAD101_L": 0.6, "EAD104_R": 1.0, "eye_yaw": -0.5, "pupil_dilation": 0.35,
    },
    "airplane_ears_miedo": {
        "EAD103_L": 1.0, "EAD103_R": 1.0, "wide_eyes": 0.6, "pupil_dilation": 0.92,
        "AU200_whiskers_retract": 0.9,
    },
    "maullido": {
        "AU26_jaw_drop": 0.88, "AU25_lips_part": 0.45, "tongue_out": 0.20, "tongue_curl": 0.15,
        "EAD101_L": 0.6, "EAD101_R": 0.6, "pupil_dilation": 0.45,
    },
    "bufido_defensivo": {
        "AU27_mouth_stretch": 0.74, "AU9_10_snarl": 1.0, "AU200_whiskers_retract": 1.0,
        "EAD103_L": 1.0, "EAD103_R": 1.0, "wide_eyes": 0.5, "pupil_dilation": 0.82,
        "tongue_out": 0.35, "tongue_curl": 0.45,
    },
    "bostezo": {
        "AU27_mouth_stretch": 1.0, "AU26_jaw_drop": 0.45, "AU143_blink_L": 0.88, "AU143_blink_R": 0.88,
        "tongue_out": 0.80, "tongue_curl": -0.25, "EAD106_L": 0.65, "EAD106_R": 0.65,
    },
}


def aplicar_expresion(arm_obj: bpy.types.Object, nombre_o_dict):
    """Aplica un preset de `EXPRESIONES_CATFACS` o un dict arbitrario de propiedades CatFACS."""
    reset_facial(arm_obj)
    valores = EXPRESIONES_CATFACS[nombre_o_dict] if isinstance(nombre_o_dict, str) else nombre_o_dict
    for k, v in valores.items():
        arm_obj[k] = float(v)
    _refrescar_drivers_escena(arm_obj)


def verificar_aislamiento_craneo(arm_obj: bpy.types.Object, cabeza_obj: bpy.types.Object) -> float:
    """Verifica que mover los 7 EADs de oreja produce **0,000 mm** de deformación en la bóveda craneal."""
    reset_facial(arm_obj)
    deps = bpy.context.evaluated_depsgraph_get()
    ev0 = cabeza_obj.evaluated_get(deps)
    pts0 = [v.co.copy() for v in ev0.data.vertices]

    # Activar al máximo los EADs más extremos (airplane ears + radar 135° + atrás)
    aplicar_expresion(arm_obj, {
        "EAD103_L": 1.0, "EAD104_L": 1.0, "EAD106_L": 1.0, "EAD107_L": 1.0,
        "EAD103_R": 1.0, "EAD104_R": 1.0, "EAD106_R": 1.0, "EAD107_R": 1.0,
    })
    deps = bpy.context.evaluated_depsgraph_get()
    ev1 = cabeza_obj.evaluated_get(deps)
    max_desv = max((v.co - p0).length for v, p0 in zip(ev1.data.vertices, pts0))
    reset_facial(arm_obj)
    assert max_desv < 1e-6, f"El movimiento de orejas deformó el cráneo en {max_desv * 1000:.4f} mm!"
    return max_desv


def verificar_boca_sin_penetraciones(arm_obj: bpy.types.Object, partes: dict) -> dict:
    """Comprueba con BVHTree que en bufido máximo ningún diente/lengua sobresale por detrás del mentón/mejilla."""
    aplicar_expresion(arm_obj, "bufido_defensivo")
    deps = bpy.context.evaluated_depsgraph_get()

    cab_ev = partes["cabeza"].evaluated_get(deps)
    mw_c = cab_ev.matrix_world
    verts_c = [mw_c @ v.co for v in cab_ev.data.vertices]
    polys_c = [tuple(p.vertices) for p in cab_ev.data.polygons]
    bvh = BVHTree.FromPolygons(verts_c, polys_c)

    # Comprobar que los dientes inferiores bajaron limpiamente respecto a los superiores (apertura real!)
    d_inf = partes["dientes_inf"].evaluated_get(deps)
    d_sup = partes["dientes_sup"].evaluated_get(deps)
    z_sup_canino = min((d_sup.matrix_world @ v.co).z for v in d_sup.data.vertices)
    z_inf_canino = max((d_inf.matrix_world @ v.co).z for v in d_inf.data.vertices)
    z_inf_menton = min((d_inf.matrix_world @ v.co).z for v in d_inf.data.vertices)
    apertura_mm = (z_sup_canino - z_inf_menton) * 1000.0
    assert apertura_mm > 16.0, f"La mandíbula no abrió lo suficiente en bufido: {apertura_mm:.1f} mm"

    # Contar vértices de lengua que caigan muy fuera de la envolvente facial o por debajo del mentón!
    leng_ev = partes["lengua"].evaluated_get(deps)
    z_min_menton = min(p.z for p in verts_c if p.y < -0.245)
    z_min_lengua = min((leng_ev.matrix_world @ v.co).z for v in leng_ev.data.vertices)
    assert z_min_lengua > z_min_menton + 0.001, (
        f"La lengua sobresalió por debajo del mentón: lengua={z_min_lengua:.4f}, mentón={z_min_menton:.4f}"
    )
    fuera_lengua = 0
    for v in leng_ev.data.vertices:
        pw = leng_ev.matrix_world @ v.co
        loc, norm, _, dist = bvh.find_nearest(pw)
        if loc is not None and dist > 0.015:
            fuera_lengua += 1

    reset_facial(arm_obj)
    return {"apertura_estimada_mm": apertura_mm, "verts_lengua_lejos": fuera_lengua}
