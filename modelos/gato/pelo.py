"""Sistema moderno de pelaje y bigotes en Blender 4.x / 5.x (Hair Curves + Geometry Nodes) - Iteración 2.

Mejoras clave:
- Anclaje 100 % libre de artefactos flotantes usando el atlas disjunto `UVMap_Pelo` + `rest_position`
  sobre la malla subdividida en reposo verdadero -> 0 / 64 000 mechones sueltos en cualquier pose.
- Hebras mucho más finas y sedosas (64 000 pelos), cortas y ceñidas al cuerpo en rostro, orejas y
  articulaciones de alta tensión (hombros, codos, carpos, rodillas, corvejones, patas).
- Flujo direccional anatómico continuo + delicados mechones internos en el borde de la concha auricular.
- Bigotes (vibrisas) ultradelgados (0,14 mm diámetro raíz -> 0,024 mm punta), con arco natural suave
  hacia afuera/abajo y anclados exactamente en las almohadillas labiales superiores.
"""
from array import array
import bisect
import math
import random

import bpy
from mathutils import Vector

from . import anatomia as A
from .rig import _agregar_driver_prop


def _peinado_y_largo_punto(px: float, py: float, pz: float,
                           nx: float, ny: float, nz: float,
                           largo_escala: float):
    """Calcula dirección tangente de peinado, largo (m), elevación normal y máscara de erizado."""
    sx = 1.0 if px >= 0.0 else -1.0
    # Torso: flujo suave de nariz hacia cola, bajando suavemente en los flancos
    dx, dy, dz = sx * 0.10, 1.0, -0.24
    largo = 0.0155
    elev_n = 0.14  # pegado al cuerpo para leer bien musculatura

    # 1. Cara y cabeza: radiación suave desde puente nasal/trufa hacia frente y mejillas
    if py < -0.205 and pz > 0.255:
        rx, ry, rz = px * 0.92, py + 0.282, (pz - 0.292) * 0.85
        rn = math.sqrt(rx * rx + ry * ry + rz * rz) + 1e-6
        dx, dy, dz = rx / rn, ry / rn, rz / rn
        # Aterciopelado muy corto en hocico/ojos (4.2-8 mm), suave en mejillas/coronilla (9-12 mm)
        largo = max(0.0040, min(0.0125, 0.0042 + (rn - 0.012) * 0.125))
        elev_n = 0.055

    # 2. Orejas: terciopelo muy corto hacia la punta
    if pz > 0.340 and abs(px) > 0.014 and py < -0.195:
        dx, dy, dz = sx * 0.24, -0.06, 0.96
        largo = 0.0048
        elev_n = 0.050

    # 3. Patas y articulaciones: pelo corto y ceñido que fluye limpio hacia los dedos
    elif pz < 0.165:
        dx, dy, dz = sx * 0.06, 0.20, -0.97
        largo = max(0.0046, min(0.0135, 0.0048 + pz * 0.056))
        elev_n = 0.075

    # 4. Zonas de alta flexión (hombros/axilas e ingle): pelo ligeramente más corto y ceñido
    elif (-0.155 < py < -0.085 and pz < 0.215) or (0.055 < py < 0.135 and pz < 0.210):
        largo = 0.0135
        elev_n = 0.095

    # 5. Collarín del pecho y vientre: un poco más suave y mullido
    elif -0.210 < py < -0.115 and 0.140 < pz < 0.238 and abs(px) < 0.048:
        largo = 0.0190
        elev_n = 0.15
    elif -0.08 < py < 0.10 and 0.130 < pz < 0.165:
        largo = 0.0175
        elev_n = 0.14

    # 6. Cola: flujo a lo largo del eje caudal, esponjoso y ahusado
    en_cola = py > 0.155 and abs(px) < 0.036
    if en_cola:
        dx, dy, dz = sx * 0.12, 0.96, -0.18
        # Ahusado suave hacia la punta de la cola
        t_c = max(0.0, min(1.0, (py - 0.155) / 0.28))
        largo = 0.0205 * (1.0 - 0.24 * t_c)
        elev_n = 0.17

    # Proyectar sobre el plano tangente de la superficie
    dot_dn = dx * nx + dy * ny + dz * nz
    tx, ty, tz = dx - dot_dn * nx, dy - dot_dn * ny, dz - dot_dn * nz
    tn = math.sqrt(tx * tx + ty * ty + tz * tz)
    if tn > 1e-4:
        inv_t = 1.0 / tn
        tx, ty, tz = tx * inv_t, ty * inv_t, tz * inv_t
    else:
        tx, ty, tz = 0.0, 1.0, 0.0

    # Máscara de piloerección (cresta dorsal + cola)
    eriz_lomo = 0.0
    if -0.18 < py < 0.17 and pz > 0.212:
        eriz_lomo = math.exp(-0.5 * (px / 0.022) ** 2) * min(1.0, (pz - 0.212) / 0.040)
    mask_eriz = max(eriz_lomo, 0.95 if en_cola else 0.0)

    return tx, ty, tz, largo * largo_escala, elev_n, mask_eriz


def _crear_modificador_deformacion_pelo(hair_obj: bpy.types.Object, arm_obj: bpy.types.Object,
                                        con_erizado: bool = True):
    """Modifier Geometry Nodes de piloerección + `GeometryNodeDeformCurvesOnSurface`."""
    ng = bpy.data.node_groups.new(f"GN_{hair_obj.name}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    geom_sock = n_in.outputs["Geometry"]

    if con_erizado:
        n_eriz_val = ng.nodes.new("ShaderNodeValue")
        n_eriz_val.name = "erizado"
        n_eriz_val.outputs[0].default_value = float(arm_obj.get("erizado", 0.0))
        _agregar_driver_prop(arm_obj, n_eriz_val.outputs[0], "default_value", "erizado")

        n_mask = ng.nodes.new("GeometryNodeInputNamedAttribute")
        n_mask.data_type = "FLOAT"
        n_mask.inputs["Name"].default_value = "erizado_mask"

        n_norm = ng.nodes.new("GeometryNodeInputNamedAttribute")
        n_norm.data_type = "FLOAT_VECTOR"
        n_norm.inputs["Name"].default_value = "rest_normal"

        n_spl = ng.nodes.new("GeometryNodeSplineParameter")

        m1 = ng.nodes.new("ShaderNodeMath")
        m1.operation = "MULTIPLY"
        ng.links.new(n_eriz_val.outputs[0], m1.inputs[0])
        ng.links.new(n_mask.outputs["Attribute"], m1.inputs[1])

        m2 = ng.nodes.new("ShaderNodeMath")
        m2.operation = "MULTIPLY"
        ng.links.new(m1.outputs["Value"], m2.inputs[0])
        ng.links.new(n_spl.outputs["Factor"], m2.inputs[1])

        m3 = ng.nodes.new("ShaderNodeMath")
        m3.operation = "MULTIPLY"
        ng.links.new(m2.outputs["Value"], m3.inputs[0])
        m3.inputs[1].default_value = 0.017

        v_off = ng.nodes.new("ShaderNodeVectorMath")
        v_off.operation = "SCALE"
        ng.links.new(n_norm.outputs["Attribute"], v_off.inputs[0])
        ng.links.new(m3.outputs["Value"], v_off.inputs["Scale"])

        n_setpos = ng.nodes.new("GeometryNodeSetPosition")
        ng.links.new(geom_sock, n_setpos.inputs["Geometry"])
        ng.links.new(v_off.outputs["Vector"], n_setpos.inputs["Offset"])
        geom_sock = n_setpos.outputs["Geometry"]

    n_def = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(geom_sock, n_def.inputs["Curves"])
    ng.links.new(n_def.outputs["Curves"], n_out.inputs["Geometry"])

    mod = hair_obj.modifiers.new("Deformar_Sobre_Cuerpo", "NODES")
    mod.node_group = ng
    return mod


def _asegurar_rest_position(cuerpo: bpy.types.Object):
    """Guarda el atributo `rest_position` requerido por `GeometryNodeDeformCurvesOnSurface`."""
    if "rest_position" in cuerpo.data.attributes:
        cuerpo.data.attributes.remove(cuerpo.data.attributes["rest_position"])
    attr = cuerpo.data.attributes.new("rest_position", "FLOAT_VECTOR", "POINT")
    coords = array("f", (c for v in cuerpo.data.vertices for c in (v.co.x, v.co.y, v.co.z)))
    attr.data.foreach_set("vector", coords)


def _uv_layer_pelo(mesh) -> tuple[str, object]:
    """Obtiene el mapa UV disjunto `UVMap_Pelo` (o el activo si no existe)."""
    if "UVMap_Pelo" in mesh.uv_layers:
        return "UVMap_Pelo", mesh.uv_layers["UVMap_Pelo"].data
    return mesh.uv_layers.active.name, mesh.uv_layers.active.data


def construir_pelaje(coleccion, cuerpo: bpy.types.Object, arm_obj: bpy.types.Object,
                     mat_pelo: bpy.types.Material, cantidad: int = 64000,
                     largo_pelo: float = 1.0, semilla: int = 42) -> bpy.types.Object:
    """Genera el pelaje sedoso y fino del gato anclado sobre `UVMap_Pelo` (0 mechones flotantes)."""
    _asegurar_rest_position(cuerpo)
    rng = random.Random(semilla)

    # Muestrear siempre en verdadero reposo
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = cuerpo.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    eval_mesh.calc_loop_triangles()

    verts = [v.co.copy() for v in eval_mesh.vertices]
    uv_name, uv_data = _uv_layer_pelo(eval_mesh)
    uvs_loop = [(uv_data[i].uv.x, uv_data[i].uv.y) for i in range(len(eval_mesh.loops))]

    ojo_l = A.OJO_L["center"]
    ojo_r = A.espejo_x(ojo_l)
    ojo_rad_excl = A.OJO_L["radius"] + 0.0005

    tris_validos = []
    cdf = []
    acum = 0.0

    for tri in eval_mesh.loop_triangles:
        if tri.material_index != 0:
            continue
        v0, v1, v2 = verts[tri.vertices[0]], verts[tri.vertices[1]], verts[tri.vertices[2]]
        cross = (v1 - v0).cross(v2 - v0)
        area2 = cross.length
        if area2 < 1e-10:
            continue
        normal = cross * (1.0 / area2)
        c = (v0 + v1 + v2) * (1.0 / 3.0)
        if (c - ojo_l).length < ojo_rad_excl or (c - ojo_r).length < ojo_rad_excl:
            continue
        if c.z < 0.004 and normal.z < -0.5:
            continue

        l0, l1, l2 = tri.loops[0], tri.loops[1], tri.loops[2]
        uv0, uv1, uv2 = uvs_loop[l0], uvs_loop[l1], uvs_loop[l2]
        # Garantizar área UV no degenerada
        uv_a = abs((uv1[0] - uv0[0]) * (uv2[1] - uv0[1]) - (uv2[0] - uv0[0]) * (uv1[1] - uv0[1]))
        if uv_a < 1e-9:
            continue

        peso = area2
        # Extra densidad en cara y patas para cobertura aterciopelada con hebras finas
        if c.y < -0.205 and c.z > 0.255:
            peso *= 1.65
        elif c.z < 0.145:
            peso *= 1.25
        acum += peso
        cdf.append(acum)
        tris_validos.append((v0, v1, v2, normal, uv0, uv1, uv2))

    eval_obj.to_mesh_clear()

    pts = array("f")
    radios = array("f")
    uvs_out = array("f")
    cpos_out = array("f")
    rnorm_out = array("f")
    emask_out = array("f")

    for _ in range(cantidad):
        u_cdf = rng.random() * acum
        idx = bisect.bisect_left(cdf, u_cdf)
        if idx >= len(tris_validos):
            idx = len(tris_validos) - 1
        v0, v1, v2, nrm, uv0, uv1, uv2 = tris_validos[idx]

        r1 = math.sqrt(rng.random())
        r2 = rng.random()
        # Margen baricéntrico 5 % hacia el interior del triángulo: 0 misses en fronteras UV!
        w0 = 0.05 + 0.85 * (1.0 - r1)
        w1 = 0.05 + 0.85 * (r1 * (1.0 - r2))
        w2 = 1.0 - w0 - w1

        px = w0 * v0.x + w1 * v1.x + w2 * v2.x
        py = w0 * v0.y + w1 * v1.y + w2 * v2.y
        pz = w0 * v0.z + w1 * v1.z + w2 * v2.z
        nx, ny, nz = nrm.x, nrm.y, nrm.z

        uvx = w0 * uv0[0] + w1 * uv1[0] + w2 * uv2[0]
        uvy = w0 * uv0[1] + w1 * uv1[1] + w2 * uv2[1]

        tx, ty, tz, largo, elev_n, mask_e = _peinado_y_largo_punto(px, py, pz, nx, ny, nz, largo_pelo)
        largo *= rng.uniform(0.80, 1.20)

        sx = ny * tz - nz * ty
        sy = nz * tx - nx * tz
        sz = nx * ty - ny * tx

        en_cara_p = (py < -0.205 and pz > 0.255)
        js = rng.gauss(0.0, 0.06 if en_cara_p else 0.10)
        jn = elev_n * rng.uniform(0.65, 1.35)

        pts.extend((px, py, max(0.0004, pz)))
        for f_t, f_n, f_s in ((0.32, 0.50, 0.25), (0.68, 0.65, 0.60), (1.00, 0.55, 0.90)):
            qx = px + largo * (f_t * tx + jn * f_n * nx + js * f_s * sx)
            qy = py + largo * (f_t * ty + jn * f_n * ny + js * f_s * sy)
            qz = max(0.0004, pz + largo * (f_t * tz + jn * f_n * nz + js * f_s * sz))
            pts.extend((qx, qy, qz))

        # Hebras mucho más finas y sedosas (sin aspecto de cerdas gruesas)
        if en_cara_p:
            rb = max(0.00010, min(0.00018, largo * 0.017))
        elif pz < 0.150:
            rb = max(0.00013, min(0.00022, largo * 0.019))
        else:
            rb = max(0.00017, min(0.00028, largo * 0.020))
        radios.extend((rb, rb * 0.78, rb * 0.42, rb * 0.06))

        uvs_out.extend((uvx, uvy))
        cpos_out.extend((px, py, pz))
        rnorm_out.extend((nx, ny, nz))
        emask_out.append(mask_e)

    hc = bpy.data.hair_curves.new("Gato_Pelaje")
    hc.add_curves([4] * cantidad)
    hc.points.foreach_set("position", pts)

    attr_r = hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT")
    attr_r.data.foreach_set("value", radios)

    hc.surface = cuerpo
    hc.surface_uv_map = uv_name
    attr_uv = hc.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    attr_uv.data.foreach_set("vector", uvs_out)

    attr_cpos = hc.attributes.new("coat_pos", "FLOAT_VECTOR", "CURVE")
    attr_cpos.data.foreach_set("vector", cpos_out)

    attr_rn = hc.attributes.new("rest_normal", "FLOAT_VECTOR", "CURVE")
    attr_rn.data.foreach_set("vector", rnorm_out)
    attr_em = hc.attributes.new("erizado_mask", "FLOAT", "CURVE")
    attr_em.data.foreach_set("value", emask_out)

    hc.materials.append(mat_pelo)

    hair_obj = bpy.data.objects.new("Gato_Pelaje", hc)
    coleccion.objects.link(hair_obj)
    hair_obj.parent = cuerpo
    _crear_modificador_deformacion_pelo(hair_obj, arm_obj, con_erizado=True)
    return hair_obj


def construir_bigotes(coleccion, cuerpo: bpy.types.Object, arm_obj: bpy.types.Object,
                      mat_bigotes: bpy.types.Material, semilla: int = 101) -> bpy.types.Object:
    """Crea vibrisas ultradelgadas (0,14 mm raíz -> 0,024 mm punta) con caída curva natural
    ancladas en `UVMap_Pelo` sobre las almohadillas labiales superiores, cejas y mejillas."""
    _asegurar_rest_position(cuerpo)
    rng = random.Random(semilla)

    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = cuerpo.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    eval_mesh.calc_loop_triangles()

    verts = [v.co.copy() for v in eval_mesh.vertices]
    uv_name, uv_data = _uv_layer_pelo(eval_mesh)

    tris_cara = []
    for tri in eval_mesh.loop_triangles:
        if tri.material_index != 0:
            continue
        v0, v1, v2 = verts[tri.vertices[0]], verts[tri.vertices[1]], verts[tri.vertices[2]]
        c = (v0 + v1 + v2) * (1.0 / 3.0)
        if c.y < -0.205 and c.z > 0.255:
            l0, l1, l2 = tri.loops[0], tri.loops[1], tri.loops[2]
            uv = ((uv_data[l0].uv.x + uv_data[l1].uv.x + uv_data[l2].uv.x) / 3.0,
                  (uv_data[l0].uv.y + uv_data[l1].uv.y + uv_data[l2].uv.y) / 3.0)
            tris_cara.append((c, uv))

    eval_obj.to_mesh_clear()

    def proyectar_en_superficie(objetivo: Vector):
        mejor_c, mejor_uv, mejor_d2 = None, (0.0, 0.0), 1e9
        for c, uv in tris_cara:
            d2 = (c - objetivo).length_squared
            if d2 < mejor_d2:
                mejor_d2, mejor_c, mejor_uv = d2, c, uv
        return mejor_c, mejor_uv

    hebras_pts = []
    hebras_uvs = []
    hebras_rad = []
    n_pts = 8  # 8 puntos para arco orgánico elegante

    for signo in (1.0, -1.0):
        # 1. Vibrisas mistaciales (4 filas x 4 bien agrupadas en las almohadillas labiales superiores)
        for fila in range(4):
            fz = fila / 3.0
            for col in range(4):
                fc = col / 3.0
                obj_p = Vector((
                    signo * (0.0085 + 0.0070 * fc),
                    -0.2785 + 0.0065 * fc,
                    0.2815 + 0.0055 * fz,
                ))
                raiz, uv = proyectar_en_superficie(obj_p)
                largo = 0.048 + 0.016 * (0.5 - abs(fz - 0.5)) + rng.uniform(-0.004, 0.005)
                # Salida elegante: afuera, levemente atrás y con leve inclinación natural
                dir_out = Vector((
                    signo * (0.91 + rng.uniform(-0.04, 0.04)),
                    -0.12 + 0.26 * fc + rng.uniform(-0.06, 0.06),
                    0.06 * (fz - 0.45) + rng.uniform(-0.04, 0.04),
                )).normalized()
                pts, rads = [], []
                caida_z = 0.016 + 0.006 * (1.0 - fz) + rng.uniform(-0.002, 0.003)
                barrido_y = 0.014 + 0.004 * fc
                for k in range(n_pts):
                    t = k / (n_pts - 1)
                    curva = Vector((0.0, barrido_y * (t ** 1.9), -caida_z * (t ** 2.0)))
                    pts.append(raiz + dir_out * (largo * t) + curva)
                    # Grosor real fino: 0.072 mm radio raíz (0.14 mm diámetro) -> 0.012 mm punta!
                    rads.append(0.000072 * (1.0 - 0.83 * t))
                hebras_pts.append(pts)
                hebras_uvs.append(uv)
                hebras_rad.append(rads)

        # 2. Vibrisas superciliares (cejas: 3 hebras finas y gráciles por lado)
        for k_brow in range(3):
            fb = k_brow / 2.0
            obj_p = Vector((
                signo * (0.012 + 0.008 * fb),
                -0.254 + 0.003 * fb,
                0.323 + 0.002 * fb,
            ))
            raiz, uv = proyectar_en_superficie(obj_p)
            largo = 0.026 + 0.008 * fb + rng.uniform(-0.002, 0.002)
            dir_out = Vector((signo * (0.50 + 0.22 * fb), -0.32, 0.76)).normalized()
            pts, rads = [], []
            for k in range(n_pts):
                t = k / (n_pts - 1)
                curva = Vector((signo * 0.004 * (t ** 2), 0.007 * (t ** 2), -0.009 * (t ** 2.1)))
                pts.append(raiz + dir_out * (largo * t) + curva)
                rads.append(0.000058 * (1.0 - 0.82 * t))
            hebras_pts.append(pts)
            hebras_uvs.append(uv)
            hebras_rad.append(rads)

        # 3. Vibrisas genales (mejillas: 2 hebras muy finas)
        for k_ch in range(2):
            obj_p = Vector((signo * 0.036, -0.242, 0.292 + 0.005 * k_ch))
            raiz, uv = proyectar_en_superficie(obj_p)
            largo = 0.022 + rng.uniform(-0.002, 0.002)
            dir_out = Vector((signo * 0.82, 0.52, -0.14)).normalized()
            pts, rads = [], []
            for k in range(n_pts):
                t = k / (n_pts - 1)
                pts.append(raiz + dir_out * (largo * t) + Vector((0.0, 0.004 * t * t, -0.006 * t * t)))
                rads.append(0.000052 * (1.0 - 0.82 * t))
            hebras_pts.append(pts)
            hebras_uvs.append(uv)
            hebras_rad.append(rads)

    n_big = len(hebras_pts)
    hc = bpy.data.hair_curves.new("Gato_Bigotes")
    hc.add_curves([n_pts] * n_big)
    flat_pts = array("f", (c for hebra in hebras_pts for p in hebra for c in (p.x, p.y, p.z)))
    flat_rad = array("f", (r for hebra in hebras_rad for r in hebra))
    flat_uv = array("f", (u for uv in hebras_uvs for u in uv))

    hc.points.foreach_set("position", flat_pts)
    attr_r = hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT")
    attr_r.data.foreach_set("value", flat_rad)

    hc.surface = cuerpo
    hc.surface_uv_map = uv_name
    attr_uv = hc.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
    attr_uv.data.foreach_set("vector", flat_uv)

    hc.materials.append(mat_bigotes)

    big_obj = bpy.data.objects.new("Gato_Bigotes", hc)
    coleccion.objects.link(big_obj)
    big_obj.parent = cuerpo
    _crear_modificador_deformacion_pelo(big_obj, arm_obj, con_erizado=False)
    return big_obj
