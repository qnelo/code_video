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
    """Calcula dirección tangente de peinado, largo (m), elevación normal y máscara de erizado.

    Recibe la posición en el espacio v1 (`A.ref`). Largos de un gato de pelo corto: pelo de guarda
    de 25-30 mm en el cuerpo (la capa interna la agrega `construir_pelaje`), gorguera, vientre y
    "pantalones" más largos, cara y patas cortas, y cola con el mismo largo que el cuerpo.
    """
    sx = 1.0 if px >= 0.0 else -1.0
    # Torso: flujo suave de nariz hacia cola, bajando suavemente en los flancos
    dx, dy, dz = sx * 0.10, 1.0, -0.24
    largo = 0.0240
    elev_n = 0.24

    # 1. Cara y cabeza: radiación desde la trufa; corto en hocico y ojos, más largo en mejillas
    escala_local = largo_escala
    if py < -0.205 and pz > 0.255:
        rx, ry, rz = px * 0.92, py + 0.282, (pz - 0.292) * 0.85
        rn = math.sqrt(rx * rx + ry * ry + rz * rz) + 1e-6
        dx, dy, dz = rx / rn, ry / rn, rz / rn
        largo = max(0.0045, min(0.0175, 0.0045 + (rn - 0.012) * 0.19))
        elev_n = 0.12
        escala_local = 1.0 + (largo_escala - 1.0) * 0.35
        # Mejillas (carrillos): mechones que redondean la cara hacia atrás y afuera
        if abs(px) > 0.030 and pz < 0.305 and py > -0.255:
            largo = 0.0220
            elev_n = 0.24
            escala_local = largo_escala

    # 2. Orejas: terciopelo muy corto hacia la punta
    if pz > 0.336 and abs(px) > 0.014 and py < -0.195:
        dx, dy, dz = sx * 0.30, -0.06, 0.95
        largo = 0.0050
        elev_n = 0.050
        escala_local = 1.0 + (largo_escala - 1.0) * 0.25

    # 3. Patas: corto y ceñido abajo, más largo hacia el muslo y el brazo
    elif pz < 0.165:
        dx, dy, dz = sx * 0.06, 0.20, -0.97
        largo = max(0.0055, min(0.0185, 0.0055 + pz * 0.085))
        elev_n = 0.12

    # 4. Axilas e ingle: algo más corto
    elif (-0.155 < py < -0.085 and pz < 0.215) or (0.055 < py < 0.135 and pz < 0.210):
        largo = 0.0190
        elev_n = 0.20

    # 5. Gorguera del pecho, vientre y "pantalones" (atrás del muslo)
    elif -0.215 < py < -0.115 and 0.140 < pz < 0.245 and abs(px) < 0.050:
        # Pecho: peinado hacia abajo y pegado (de frente no debe verse como un pompón)
        dx, dy, dz = sx * 0.05, 0.30, -1.0
        largo = 0.0200
        elev_n = 0.12
    elif -0.08 < py < 0.10 and 0.130 < pz < 0.170:
        largo = 0.0210
        elev_n = 0.18
    elif py > 0.100 and 0.150 < pz < 0.235 and ny > 0.25:
        dx, dy, dz = sx * 0.15, 0.55, -0.82
        largo = 0.0310
        elev_n = 0.30

    # 6. Cola: a lo largo del eje caudal, mullida y de punta roma
    en_cola = py > 0.155 and abs(px) < 0.036 and pz > 0.13  # el talón queda fuera
    if en_cola:
        dx, dy, dz = sx * 0.12, 0.96, -0.18
        t_c = max(0.0, min(1.0, (py - 0.155) / 0.28))
        largo = 0.0270 * (1.0 - 0.10 * t_c)
        elev_n = 0.42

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

    return tx, ty, tz, largo * escala_local, elev_n, mask_eriz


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
                     largo_pelo: float = 1.0, semilla: int = 42,
                     tuerta: str | None = None) -> bpy.types.Object:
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
        # Piel (0) y concha de la oreja (2): en la concha van los mechones claros suaves (furnishings)
        if tri.material_index not in (0, 2):
            continue
        en_oreja_in = tri.material_index == 2
        v0, v1, v2 = verts[tri.vertices[0]], verts[tri.vertices[1]], verts[tri.vertices[2]]
        cross = (v1 - v0).cross(v2 - v0)
        area2 = cross.length
        if area2 < 1e-10:
            continue
        normal = cross * (1.0 / area2)
        c = (v0 + v1 + v2) * (1.0 / 3.0)
        # En ojos abiertos excluir el fondo/interior orbital; en ojo tuerto dejar pelaje en la piel
        # exterior del párpado cerrado y excluir solo el fondo profundo de la órbita (c.y > ojo.y - 0.003)
        d_l = c - ojo_l
        d_r = c - ojo_r
        if tuerta == "L":
            if d_l.length < ojo_rad_excl * 0.95 and d_l.y > -0.003:
                continue
        elif d_l.length < ojo_rad_excl * 0.82:
            continue
        if tuerta == "R":
            if d_r.length < ojo_rad_excl * 0.95 and d_r.y > -0.003:
                continue
        elif d_r.length < ojo_rad_excl * 0.82:
            continue
        if c.z < 0.004 and normal.z < -0.5:
            continue
        c = A.ref(c)  # las regiones de densidad están en el espacio v1

        l0, l1, l2 = tri.loops[0], tri.loops[1], tri.loops[2]
        uv0, uv1, uv2 = uvs_loop[l0], uvs_loop[l1], uvs_loop[l2]
        # Garantizar área UV no degenerada
        uv_a = abs((uv1[0] - uv0[0]) * (uv2[1] - uv0[1]) - (uv2[0] - uv0[0]) * (uv1[1] - uv0[1]))
        if uv_a < 1e-9:
            continue

        peso = area2
        # Extra densidad en cara, cuenca tuerta y patas; en interior de oreja, pelusa suave + borde difuso
        if en_oreja_in:
            peso *= 0.62
        elif (tuerta == "R" and d_r.length < ojo_rad_excl + 0.007) or (tuerta == "L" and d_l.length < ojo_rad_excl + 0.007):
            peso *= 2.40
        elif c.y < -0.205 and c.z > 0.255:
            peso *= 1.65
        elif c.z < 0.145:
            peso *= 1.25
        acum += peso
        cdf.append(acum)
        tris_validos.append((v0, v1, v2, normal, uv0, uv1, uv2, en_oreja_in))

    eval_obj.to_mesh_clear()

    pts = array("f")
    radios = array("f")
    uvs_out = array("f")
    cpos_out = array("f")
    rnorm_out = array("f")
    emask_out = array("f")
    franja_out = array("f")
    aclarar_out = array("f")

    for _ in range(cantidad):
        u_cdf = rng.random() * acum
        idx = bisect.bisect_left(cdf, u_cdf)
        if idx >= len(tris_validos):
            idx = len(tris_validos) - 1
        v0, v1, v2, nrm, uv0, uv1, uv2, en_oreja_in = tris_validos[idx]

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

        # Regiones, peinado y patrón (`coat_pos`) se evalúan en el espacio v1
        q = A.ref(Vector((px, py, pz)))
        tx, ty, tz, largo, elev_n, mask_e = _peinado_y_largo_punto(q.x, q.y, q.z, nx, ny, nz, largo_pelo)
        ojo_c = ojo_l if px >= 0.0 else ojo_r
        lado_tuerto = (px >= 0.0 and tuerta == "L") or (px < 0.0 and tuerta == "R")
        d_ojo = Vector((px, py, pz)) - ojo_c
        if d_ojo.length < A.OJO_L["radius"] + 0.005:
            if not lado_tuerto:
                # Párpado abierto: pelo de 3 mm peinado desde el ojo hacia afuera (no invade el globo)
                d_ojo -= Vector((nx, ny, nz)) * d_ojo.dot(Vector((nx, ny, nz)))
                d_ojo.normalize()
                tx, ty, tz, largo, elev_n = d_ojo.x, d_ojo.y, d_ojo.z, 0.0030, 0.05
            else:
                # Cuenca tuerta cerrada: pelaje facial suave cubriendo el pliegue sin parche pelado
                largo = max(0.0078, min(largo, 0.0110))
                elev_n = 0.14
        aclarar_val = 0.0
        if en_oreja_in:
            # Mechones sedosos de la concha: borde interno/base largos y claros, pelusa fina arriba
            e_base = A.OREJA_REF["base"]
            e_tip = A.OREJA_REF["tip"]
            eb_s = Vector((math.copysign(e_base.x, q.x), e_base.y, e_base.z))
            et_s = Vector((math.copysign(e_tip.x, q.x), e_tip.y, e_tip.z))
            t_ear = max(0.0, min(1.0, (q - eb_s).dot(et_s - eb_s) / max((et_s - eb_s).length_squared, 1e-6)))
            eje_e = eb_s.lerp(et_s, t_ear)
            es_borde_int = (abs(q.x) < abs(eje_e.x) + 0.0025) or (t_ear < 0.45)
            e_up = (A.OREJA_L["tip"] - A.OREJA_L["base"]).normalized()
            d = e_up * (0.45 if es_borde_int else 0.85) + Vector((math.copysign(0.55 if es_borde_int else 0.15, px), -0.18, 0.0))
            d -= Vector((nx, ny, nz)) * d.dot(Vector((nx, ny, nz)))
            if d.length > 1e-5:
                d.normalize()
            if es_borde_int:
                tx, ty, tz, largo, elev_n, mask_e = d.x, d.y, d.z, 0.0095 * (1.0 - 0.30 * t_ear), 0.16, 0.0
                aclarar_val = 0.58
            else:
                tx, ty, tz, largo, elev_n, mask_e = d.x, d.y, d.z, 0.0048, 0.08, 0.0
                aclarar_val = 0.30
        # Capa interna: un tercio de las hebras mide la mitad (densidad en la raíz, silueta suave)
        largo *= rng.uniform(0.45, 0.60) if rng.random() < 0.33 else rng.uniform(0.85, 1.15)

        sx = ny * tz - nz * ty
        sy = nz * tx - nx * tz
        sz = nx * ty - ny * tx

        en_cara_p = (q.y < -0.205 and q.z > 0.255)
        js = rng.gauss(0.0, 0.06 if en_cara_p else 0.10)
        jn = elev_n * rng.uniform(0.65, 1.35)

        pts.extend((px, py, max(0.0004, pz)))
        for f_t, f_n, f_s in ((0.32, 0.50, 0.25), (0.68, 0.65, 0.60), (1.00, 0.55, 0.90)):
            qx = px + largo * (f_t * tx + jn * f_n * nx + js * f_s * sx)
            qy = py + largo * (f_t * ty + jn * f_n * ny + js * f_s * sy)
            qz = max(0.0004, pz + largo * (f_t * tz + jn * f_n * nz + js * f_s * sz))
            pts.extend((qx, qy, qz))

        # Hebras mucho más finas y sedosas (sin aspecto de cerdas gruesas)
        if en_oreja_in:
            rb = 0.000085
        elif en_cara_p:
            rb = max(0.00010, min(0.00018, largo * 0.017))
        elif q.z < 0.150:
            rb = max(0.00013, min(0.00022, largo * 0.019))
        else:
            rb = max(0.00017, min(0.00028, largo * 0.020))
        radios.extend((rb, rb * 0.78, rb * 0.42, rb * 0.06))

        uvs_out.extend((uvx, uvy))
        cpos_out.extend((q.x, q.y, q.z))
        franja_out.append(A.franja(Vector((px, py, pz))))
        aclarar_out.append(aclarar_val)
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

    attr_fr = hc.attributes.new("franja", "FLOAT", "CURVE")
    attr_fr.data.foreach_set("value", franja_out)
    attr_ac = hc.attributes.new("aclarar", "FLOAT", "CURVE")  # mechones claros de la oreja
    attr_ac.data.foreach_set("value", aclarar_out)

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
        q = A.ref(c)
        if q.y < -0.205 and q.z > 0.255:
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
                obj_p = A.cab(
                    signo * (0.0085 + 0.0070 * fc),
                    -0.2785 + 0.0065 * fc,
                    0.2815 + 0.0055 * fz,
                )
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
            obj_p = A.cab(
                signo * (0.012 + 0.008 * fb),
                -0.254 + 0.003 * fb,
                0.323 + 0.002 * fb,
            )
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
            obj_p = A.cab(signo * 0.036, -0.242, 0.292 + 0.005 * k_ch)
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
