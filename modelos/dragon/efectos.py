"""Sistema procedural integrado de Fuego por la boca y Humo por las narinas del Dragón Chino.

100 % determinista, sin simulaciones externas ni cachés de disco, compatible con EEVEE y Cycles:
- **Humo por las fosas nasales (`Dragon_Humo_Narina.L/.R`):** volúmenes procedurales con ruido 3D
  animado por `#frame`, anclados a los huesos `nostril.L` y `nostril.R`, controlados por
  `arm["smoke_nostril_L"]` y `arm["smoke_nostril_R"]`.
- **Chorro de fuego volumétrico (`Dragon_Fuego_Volumen`):** llamarada multicapa (núcleo
  blanco-amarillo incandescente -> llama naranja-roja -> volutas de humo oscuro en bordes/cola)
  anclada a `mouth_fire_emitter`, controlada por `arm["fire_intensity"]` y `arm["fire_reach"]`.
- **Chispas y brasas (`Dragon_Fuego_Chispas`):** 90 brasas emisivas a lo largo de la trayectoria.
- **Iluminación dinámica (`Luz_Fuego_Dragon`, `Luz_Garganta_Dragon`):** ilumina colmillos, lengua,
  hocico y escamas cuando el dragón carga y lanza fuego (`throat_glow`, `fire_intensity`).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import anatomia as A
from .rig import agregar_driver_prop


def _colgar_de_hueso(obj: bpy.types.Object, arm_obj: bpy.types.Object, hueso_nombre: str,
                     offset_local: Vector = Vector((0, 0, 0))):
    """Emparenta un objeto FX a un hueso en su origen exacto (sin salto en reposo)."""
    b = arm_obj.data.bones[hueso_nombre]
    # Posicionar el objeto alineado con el eje +Y del hueso (su dirección de disparo!)
    m_head = arm_obj.matrix_world @ b.matrix_local @ Matrix.Translation(offset_local)
    m_punta = arm_obj.matrix_world @ b.matrix_local @ Matrix.Translation((0.0, b.length, 0.0))
    obj.matrix_world = m_head
    obj.parent = arm_obj
    obj.parent_type = "BONE"
    obj.parent_bone = hueso_nombre
    obj.matrix_parent_inverse = m_punta.inverted()
    obj.matrix_world = m_head


def _driver_frame(destino, prop: str, expr: str, index: int = -1):
    fc = destino.driver_add(prop, index) if index >= 0 else destino.driver_add(prop)
    drv = fc.driver
    drv.type = "SCRIPTED"
    drv.expression = expr
    return fc


def _crear_malla_cono_organico(nombre: str, largo: float, r_ini: float, r_fin: float,
                               elevacion_z: float = 0.0, n_anillos: int = 12,
                               n_lados: int = 16) -> bpy.types.Mesh:
    """Cono tubular a lo largo de +Y local (de y=0 a y=largo) con suave flotabilidad en +Z."""
    mesh = bpy.data.meshes.new(nombre)
    bm = bmesh.new()
    anillos = []
    for i in range(n_anillos):
        t = i / (n_anillos - 1)
        y = largo * t
        # Radio crece con suavidad y se redondea ligeramente en la punta
        r = (r_ini + (r_fin - r_ini) * (t ** 0.78)) * (1.0 - 0.12 * (t ** 4.0))
        z_curv = elevacion_z * (t ** 1.7)
        ring = []
        for k in range(n_lados):
            ang = 2.0 * math.pi * k / n_lados
            ring.append(bm.verts.new(Vector((r * math.cos(ang), y, z_curv + r * math.sin(ang)))))
        anillos.append(ring)
    for r0, r1 in zip(anillos, anillos[1:]):
        for k in range(n_lados):
            k2 = (k + 1) % n_lados
            bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
    c0 = bm.verts.new(Vector((0.0, 0.0, 0.0)))
    c1 = bm.verts.new(Vector((0.0, largo, elevacion_z)))
    for k in range(n_lados):
        k2 = (k + 1) % n_lados
        bm.faces.new((c0, anillos[0][k2], anillos[0][k]))
        bm.faces.new((c1, anillos[-1][k], anillos[-1][k2]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    return mesh


def _crear_mat_humo_narina(arm_obj: bpy.types.Object, prop_smoke: str, largo: float,
                           r_fin: float, elev_z: float) -> bpy.types.Material:
    """Volumen procedural de humo saliendo por una narina con ruido 3D animado por frame."""
    m = bpy.data.materials.new(f"Mat_{prop_smoke}")
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.58, 0.56, 0.53, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.35

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    def _m(op, a=None, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        if a is not None:
            if isinstance(a, (int, float)):
                n.inputs[0].default_value = float(a)
            else:
                nt.links.new(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = float(b)
            else:
                nt.links.new(b, n.inputs[1])
        return n.outputs["Value"]

    # t = y / largo en [0..1]
    t = _m("DIVIDE", sep.outputs["Y"], largo, clamp=True)
    # Centro curvo del penacho en Z: elev_z * t^1.7
    z_c = _m("MULTIPLY", _m("POWER", t, 1.7), elev_z)
    dz = _m("SUBTRACT", sep.outputs["Z"], z_c)
    r_local = _m("SQRT", _m("ADD", _m("MULTIPLY", sep.outputs["X"], sep.outputs["X"]),
                            _m("MULTIPLY", dz, dz)))
    r_max = _m("ADD", 0.032, _m("MULTIPLY", _m("POWER", t, 0.78), r_fin - 0.032))
    r_norm = _m("DIVIDE", r_local, r_max, clamp=True)

    # Envolvente suave radial y longitudinal (0 en todos los bordes -> cero cortes de malla!)
    env_r = _m("POWER", _m("SUBTRACT", 1.0, r_norm, clamp=True), 1.8)
    env_in = _m("DIVIDE", t, 0.08, clamp=True)
    env_out = _m("POWER", _m("SUBTRACT", 1.0, t, clamp=True), 1.2)
    env = _m("MULTIPLY", env_r, _m("MULTIPLY", env_in, env_out))

    # Ruido turbulento orgánico que rompe cualquier silueta cónica en volutas rizadas de humo
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.1, 0.95, 2.1)
    _driver_frame(mp.inputs["Location"], "default_value", "frame * -0.11", index=1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 5.5
    ruido.inputs["Detail"].default_value = 7.0
    ruido.inputs["Roughness"].default_value = 0.68
    ruido.inputs["Distortion"].default_value = 1.45
    nt.links.new(mp.outputs["Vector"], ruido.inputs["Vector"])

    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = 0.42
    mr.inputs["From Max"].default_value = 0.80
    mr.inputs["To Min"].default_value = 0.0
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(ruido.outputs["Fac"], mr.inputs["Value"])

    # Intensidad controlada por `arm[prop_smoke]`
    v_int = nt.nodes.new("ShaderNodeValue")
    v_int.outputs[0].default_value = float(arm_obj.get(prop_smoke, 0.0))
    agregar_driver_prop(arm_obj, v_int.outputs[0], "default_value", prop_smoke)

    dens = _m("MULTIPLY", _m("MULTIPLY", env, mr.outputs["Result"]), _m("MULTIPLY", v_int.outputs[0], 11.0))
    nt.links.new(dens, vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return m


def _crear_mat_fuego(arm_obj: bpy.types.Object, largo: float, r_fin: float) -> bpy.types.Material:
    """Llamarada de fuego volumétrica multicapa (núcleo blanco-oro -> naranja -> rojo -> humo oscuro)."""
    m = bpy.data.materials.new("Mat_Fuego_Dragon")
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    out = nt.nodes["Material Output"]
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.08, 0.07, 0.065, 1.0)  # humo oscuro envolviendo las llamas
    vol.inputs["Anisotropy"].default_value = 0.25

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    def _m(op, a=None, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, clamp
        if a is not None:
            if isinstance(a, (int, float)):
                n.inputs[0].default_value = float(a)
            else:
                nt.links.new(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = float(b)
            else:
                nt.links.new(b, n.inputs[1])
        return n.outputs["Value"]

    t = _m("DIVIDE", sep.outputs["Y"], largo, clamp=True)
    r_local = _m("SQRT", _m("ADD", _m("MULTIPLY", sep.outputs["X"], sep.outputs["X"]),
                            _m("MULTIPLY", sep.outputs["Z"], sep.outputs["Z"])))
    r_max = _m("ADD", 0.065, _m("MULTIPLY", _m("POWER", t, 0.78), r_fin - 0.065))
    r_norm = _m("DIVIDE", r_local, r_max, clamp=True)

    # Envolvente espacial orgánica del chorro
    env_r = _m("POWER", _m("SUBTRACT", 1.0, r_norm, clamp=True), 1.45)
    env_in = _m("DIVIDE", t, 0.06, clamp=True)
    env_out = _m("POWER", _m("SUBTRACT", 1.0, t, clamp=True), 0.95)
    env = _m("MULTIPLY", env_r, _m("MULTIPLY", env_in, env_out))

    # Turbulencia intensa del fuego: rompe el cono en lenguas turbulentas orgánicas (nada de borde recto!)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.9, 0.58, 1.9)
    _driver_frame(mp.inputs["Location"], "default_value", "frame * -0.26", index=1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 2.6
    ruido.inputs["Detail"].default_value = 8.0
    ruido.inputs["Roughness"].default_value = 0.72
    ruido.inputs["Distortion"].default_value = 1.65
    nt.links.new(mp.outputs["Vector"], ruido.inputs["Vector"])

    # Recorte de borde turbulento: resta ruido a la envolvente radial para esculpir lenguas de fuego!
    env_turb = _m("SUBTRACT", env, _m("MULTIPLY", _m("SUBTRACT", 0.72, ruido.outputs["Fac"]), 0.75), clamp=True)
    temp_base = _m("MULTIPLY", env_turb, _m("SUBTRACT", 1.35, _m("MULTIPLY", t, 0.55), clamp=True))
    temp_turb = _m("MULTIPLY", temp_base, _m("ADD", 0.35, _m("MULTIPLY", ruido.outputs["Fac"], 1.85)), clamp=True)

    # Rampa de color de fuego cinematográfica (rojo brasa -> naranja vivo -> amarillo -> blanco núcleo)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.10, (0.55, 0.025, 0.001, 1.0)
    el[1].position, el[1].color = 0.82, (1.00, 0.94, 0.65, 1.0)
    el.new(0.28).color = (1.00, 0.20, 0.008, 1.0)
    el.new(0.54).color = (1.00, 0.56, 0.040, 1.0)
    nt.links.new(temp_turb, ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], vol.inputs["Emission Color"])

    v_int = nt.nodes.new("ShaderNodeValue")
    v_int.outputs[0].default_value = float(arm_obj.get("fire_intensity", 0.0))
    agregar_driver_prop(arm_obj, v_int.outputs[0], "default_value", "fire_intensity")

    mr_em = nt.nodes.new("ShaderNodeMapRange")
    mr_em.clamp = True
    mr_em.inputs["From Min"].default_value = 0.08
    mr_em.inputs["From Max"].default_value = 0.78
    mr_em.inputs["To Min"].default_value = 0.0
    mr_em.inputs["To Max"].default_value = 1.0
    nt.links.new(temp_turb, mr_em.inputs["Value"])

    em_str = _m("MULTIPLY", _m("POWER", mr_em.outputs["Result"], 1.30), _m("MULTIPLY", v_int.outputs[0], 72.0))
    nt.links.new(em_str, vol.inputs["Emission Strength"])

    # Humo oscuro denso en las volutas externas y la cola de la llama
    humo_mask = _m("MULTIPLY", env_turb, _m("ADD", 0.35, _m("MULTIPLY", t, 1.15)))
    dens_humo = _m("MULTIPLY", _m("MULTIPLY", humo_mask, ruido.outputs["Fac"]), _m("MULTIPLY", v_int.outputs[0], 9.5))
    nt.links.new(dens_humo, vol.inputs["Density"])

    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])
    return m


def _crear_chispas_fuego(coleccion, arm_obj: bpy.types.Object, largo: float, r_fin: float) -> bpy.types.Object:
    """90 brasas/chispas incandescentes a lo largo del chorro de fuego."""
    rng = random.Random(777)
    mesh = bpy.data.meshes.new("Dragon_Fuego_Chispas")
    bm = bmesh.new()
    for _ in range(90):
        t = rng.uniform(0.08, 1.05)
        y = largo * t
        r_max = (0.06 + (r_fin - 0.06) * (t ** 0.8)) * 1.15
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = r_max * math.sqrt(rng.random())
        p = Vector((rad * math.cos(ang), y, rad * math.sin(ang) + 0.15 * t * t))
        s_r = rng.uniform(0.005, 0.015) * (1.1 - 0.4 * t)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s_r)
        for v in ret["verts"]:
            v.co.y *= rng.uniform(1.8, 3.6)  # estela estirada de chispa veloz
            v.co += p
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("Mat_Chispas_Dragon")
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (1.0, 0.55, 0.08, 1.0)
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.52, 0.06, 1.0)
    v_int = nt.nodes.new("ShaderNodeValue")
    v_int.outputs[0].default_value = float(arm_obj.get("fire_intensity", 0.0))
    agregar_driver_prop(arm_obj, v_int.outputs[0], "default_value", "fire_intensity")
    em = nt.nodes.new("ShaderNodeMath")
    em.operation = "MULTIPLY"
    em.inputs[1].default_value = 26.0
    nt.links.new(v_int.outputs[0], em.inputs[0])
    nt.links.new(em.outputs["Value"], bsdf.inputs["Emission Strength"])
    mesh.materials.append(mat)

    obj = bpy.data.objects.new("Dragon_Fuego_Chispas", mesh)
    coleccion.objects.link(obj)
    obj.visible_shadow = False
    _colgar_de_hueso(obj, arm_obj, "mouth_fire_emitter")
    # Ocultar/encoger a 0 cuando no hay fuego
    for ax in (0, 2):
        agregar_driver_prop(arm_obj, obj, "scale", "fire_intensity",
                            expr="1.0 if v > 0.01 else 0.0", index=ax)
    # Eje Y sigue `fire_reach` cuando `fire_intensity > 0`
    fc = obj.driver_add("scale", 1)
    drv = fc.driver
    drv.type = "SCRIPTED"
    for var_n, prop_n in (("fi", "fire_intensity"), ("fr", "fire_reach")):
        var = drv.variables.new()
        var.name = var_n
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "OBJECT"
        var.targets[0].id = arm_obj
        var.targets[0].data_path = f'["{prop_n}"]'
    drv.expression = "fr if fi > 0.01 else 0.0"
    return obj


def construir_efectos(coleccion, arm_obj: bpy.types.Object) -> dict:
    """Construye los volúmenes de humo nasal, llamarada de fuego, chispas y luces dinámicas."""
    fx = {}

    # 1. Humo por ambas fosas nasales
    largo_humo = 1.05
    r_fin_humo = 0.24
    elev_humo = 0.26
    for suf, prop in ((".L", "smoke_nostril_L"), (".R", "smoke_nostril_R")):
        m_h = _crear_malla_cono_organico(f"Dragon_Humo_Narina{suf}", largo_humo, 0.028, r_fin_humo, elev_humo)
        o_h = bpy.data.objects.new(f"Dragon_Humo_Narina{suf}", m_h)
        coleccion.objects.link(o_h)
        o_h.visible_shadow = False
        o_h.data.materials.append(_crear_mat_humo_narina(arm_obj, prop, largo_humo, r_fin_humo, elev_humo))
        _colgar_de_hueso(o_h, arm_obj, f"nostril{suf}")
        # Escalar a 0 si el humo está apagado para coste nulo de volumen en render
        for ax in range(3):
            agregar_driver_prop(arm_obj, o_h, "scale", prop,
                                expr="(0.55 + 0.55 * v) if v > 0.01 else 0.0", index=ax)
        fx[f"humo{suf}"] = o_h

    # 2. Volumen principal de la llamarada de fuego por la boca
    largo_fuego = 3.10
    r_fin_fuego = 0.56
    m_f = _crear_malla_cono_organico("Dragon_Fuego_Volumen", largo_fuego, 0.065, r_fin_fuego, elevacion_z=0.12)
    o_f = bpy.data.objects.new("Dragon_Fuego_Volumen", m_f)
    coleccion.objects.link(o_f)
    o_f.visible_shadow = False
    o_f.data.materials.append(_crear_mat_fuego(arm_obj, largo_fuego, r_fin_fuego))
    _colgar_de_hueso(o_f, arm_obj, "mouth_fire_emitter")
    for ax in (0, 2):
        agregar_driver_prop(arm_obj, o_f, "scale", "fire_intensity",
                            expr="(0.65 + 0.45 * v) if v > 0.01 else 0.0", index=ax)
    fc_fy = o_f.driver_add("scale", 1)
    drv = fc_fy.driver
    drv.type = "SCRIPTED"
    for var_n, prop_n in (("fi", "fire_intensity"), ("fr", "fire_reach")):
        var = drv.variables.new()
        var.name = var_n
        var.type = "SINGLE_PROP"
        var.targets[0].id_type = "OBJECT"
        var.targets[0].id = arm_obj
        var.targets[0].data_path = f'["{prop_n}"]'
    drv.expression = "fr if fi > 0.01 else 0.0"
    fx["fuego_volumen"] = o_f

    # 3. Chispas / brasas incandescentes
    fx["fuego_chispas"] = _crear_chispas_fuego(coleccion, arm_obj, largo_fuego, r_fin_fuego)

    # 4. Luz dinámica del fuego (baña dientes, hocico y entorno en naranja)
    ld_f = bpy.data.lights.new("Luz_Fuego_Dragon", "POINT")
    ld_f.color = (1.0, 0.44, 0.09)
    ld_f.shadow_soft_size = 0.28
    ld_f.energy = 0.0
    agregar_driver_prop(arm_obj, ld_f, "energy", "fire_intensity", expr="v * 2200.0")
    lo_f = bpy.data.objects.new("Luz_Fuego_Dragon", ld_f)
    coleccion.objects.link(lo_f)
    _colgar_de_hueso(lo_f, arm_obj, "mouth_fire_emitter", offset_local=Vector((0.0, 0.95, 0.0)))
    fx["luz_fuego"] = lo_f

    # 5. Luz interna de garganta al cargar el aliento de fuego (`throat_glow`)
    ld_g = bpy.data.lights.new("Luz_Garganta_Dragon", "POINT")
    ld_g.color = (1.0, 0.34, 0.05)
    ld_g.shadow_soft_size = 0.08
    ld_g.energy = 0.0
    agregar_driver_prop(arm_obj, ld_g, "energy", "throat_glow", expr="v * 180.0")
    lo_g = bpy.data.objects.new("Luz_Garganta_Dragon", ld_g)
    coleccion.objects.link(lo_g)
    _colgar_de_hueso(lo_g, arm_obj, "mouth_fire_emitter", offset_local=Vector((0.0, -0.05, 0.0)))
    fx["luz_garganta"] = lo_g

    return fx


def disparar_resoplido(arm_obj: bpy.types.Object, frame_inicio: int,
                       intensidad: float = 0.95, duracion: int = 24):
    """Inserta keyframes de un resoplido de humo por ambas fosas nasales + dilatación nasal."""
    curva = [
        (0, 0.0, 0.0),
        (3, intensidad, 0.85 * intensidad),
        (duracion // 2, 0.65 * intensidad, 0.45 * intensidad),
        (duracion, 0.0, 0.0),
    ]
    for df, sm, fl in curva:
        f = frame_inicio + df
        arm_obj["smoke_nostril_L"] = sm
        arm_obj["smoke_nostril_R"] = sm
        arm_obj["nostril_flare"] = fl
        arm_obj.keyframe_insert('["smoke_nostril_L"]', frame=f)
        arm_obj.keyframe_insert('["smoke_nostril_R"]', frame=f)
        arm_obj.keyframe_insert('["nostril_flare"]', frame=f)
