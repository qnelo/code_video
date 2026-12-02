"""Sistema de melena, barba, mechones de codos y penacho caudal del Dragón Chino (Hair Curves 5.x).

Basado en esculturas imperiales chinas (`referencias/`):
- **Melena occipital y cervical:** mechones largos y fluidos (~0,36–0,56 m) brotando detrás de los
  cuernos, sienes y a lo largo de la cresta dorsal del cuello, barridos hacia atrás.
- **Barba y patillas mandibulares:** mechones bajo el mentón y el ángulo mandibular (~0,20–0,32 m).
- **Mechones de codo y rodilla:** penachos flameantes clásicos del Lóng en la cara posterior de las
  4 extremidades (`ref_02_estatua_dragon_chino.jpg`).
- **Penacho caudal:** abanico abundante en el extremo de la cola.

Usa `UVMap_Melena` (100 % disjunto) + `rest_position` + `GeometryNodeDeformCurvesOnSurface`,
garantizando CERO mechones flotantes en cualquier pose o animación.
"""
from array import array
import bisect
import math
import random

import bpy
from mathutils import Vector

from . import anatomia as A


def _asegurar_rest_position(cuerpo: bpy.types.Object):
    if "rest_position" in cuerpo.data.attributes:
        cuerpo.data.attributes.remove(cuerpo.data.attributes["rest_position"])
    attr = cuerpo.data.attributes.new("rest_position", "FLOAT_VECTOR", "POINT")
    coords = array("f", (c for v in cuerpo.data.vertices for c in (v.co.x, v.co.y, v.co.z)))
    attr.data.foreach_set("vector", coords)


def _crear_modificador_deformacion(hair_obj: bpy.types.Object):
    ng = bpy.data.node_groups.new(f"GN_{hair_obj.name}", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    n_def = ng.nodes.new("GeometryNodeDeformCurvesOnSurface")
    ng.links.new(n_in.outputs["Geometry"], n_def.inputs["Curves"])
    ng.links.new(n_def.outputs["Curves"], n_out.inputs["Geometry"])
    mod = hair_obj.modifiers.new("Deformar_Sobre_Cuerpo", "NODES")
    mod.node_group = ng
    return mod


def _clasificar_zona_melena(c: Vector, n: Vector) -> tuple[float, Vector, float, float]:
    """Devuelve `(peso_densidad, dir_flujo, largo_m, radio_raiz_m)` para un triángulo de la superficie.

    Si `peso_densidad <= 0`, no crece melena en ese triángulo (mantiene las escamas 100 % limpias!).
    """
    sx = 1.0 if c.x >= 0.0 else -1.0

    # 1. Melena craneal (detrás de cejas/cuernos/orejas: retrasada a y > -2.18 para no invadir el ojo!)
    if -2.18 < c.y < -1.94 and c.z > 1.54:
        if c.z > 1.66 or abs(c.x) > 0.145:
            flujo = Vector((sx * 0.22, 0.94, 0.18)).normalized()
            return 4.5, flujo, 0.46, 0.00145

    # 2. Barba y patillas bajo la quijada (retrasada a y > -2.44 para mantener 100 % limpios labios y colmillos!)
    if -2.44 < c.y < -2.06 and c.z < 1.465 and n.z < 0.05:
        t_front = max(0.0, min(1.0, (-2.06 - c.y) / 0.38))
        flujo = Vector((sx * 0.16, 0.72, -0.68)).normalized()
        largo = 0.22 + 0.14 * (1.0 - abs(t_front - 0.50))
        return 3.2, flujo, largo, 0.00130

    # 3. Crin dorsal a lo largo del cuello (junto a las espinas dorsales, sedosa y fluida)
    if -2.04 <= c.y <= -0.82 and abs(c.x) < 0.095 and n.z > 0.30:
        t_n = (-0.82 - c.y) / 1.22
        flujo = Vector((sx * 0.26, 0.91, 0.22)).normalized()
        largo = 0.32 + 0.24 * t_n
        return 3.2, flujo, largo, 0.00140

    # 4. Mechones flameantes en codos delanteros y rodillas traseras
    for signo in (1.0, -1.0):
        codo = Vector((A.BRAZO_L["elbow"].x * signo, A.BRAZO_L["elbow"].y, A.BRAZO_L["elbow"].z))
        if (c - codo).length < 0.14 and n.y > 0.20:
            flujo = Vector((signo * 0.20, 0.95, 0.18)).normalized()
            return 2.4, flujo, 0.25, 0.00115
        rod = Vector((A.PIERNA_L["knee"].x * signo, A.PIERNA_L["knee"].y, A.PIERNA_L["knee"].z))
        if (c - rod).length < 0.14 and n.y > 0.20:
            flujo = Vector((signo * 0.20, 0.95, 0.15)).normalized()
            return 2.0, flujo, 0.22, 0.00110

    # 5. Penacho caudal flameante (últimos 0,48 m de la cola)
    p_tip = A.COLA_PUNTOS[-1]
    if c.y > p_tip.y - 0.48:
        t_c = max(0.0, min(1.0, (c.y - (p_tip.y - 0.48)) / 0.48))
        flujo = Vector((sx * 0.25, 0.92, 0.24)).normalized()
        largo = 0.26 + 0.30 * t_c
        return 3.8 * (0.4 + 0.6 * t_c), flujo, largo, 0.00130

    return 0.0, Vector((0, 1, 0)), 0.0, 0.0


def construir_melena(coleccion, cuerpo: bpy.types.Object, mat_melena: bpy.types.Material,
                     cantidad: int = 13500, semilla: int = 108) -> bpy.types.Object:
    """Genera las Hair Curves de melena, barba, mechones de codos y penacho caudal."""
    _asegurar_rest_position(cuerpo)
    rng = random.Random(semilla)

    # Evaluar en verdadero reposo sobre la malla base + Subsurf
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = cuerpo.evaluated_get(deps)
    eval_mesh = eval_obj.to_mesh()
    eval_mesh.calc_loop_triangles()

    uv_name = "UVMap_Melena" if "UVMap_Melena" in eval_mesh.uv_layers else eval_mesh.uv_layers.active.name
    uv_data = eval_mesh.uv_layers[uv_name].data
    verts = [v.co.copy() for v in eval_mesh.vertices]
    uvs_loop = [(d.uv.x, d.uv.y) for d in uv_data]

    tris_validos = []
    cdf = []
    acum = 0.0

    for tri in eval_mesh.loop_triangles:
        if tri.material_index in (2, 3, 4, 5):  # nunca melena dentro de narinas, boca ni párpados
            continue
        v0, v1, v2 = verts[tri.vertices[0]], verts[tri.vertices[1]], verts[tri.vertices[2]]
        e1, e2 = v1 - v0, v2 - v0
        cr = e1.cross(e2)
        area2 = cr.length
        if area2 < 1e-8:
            continue
        normal = cr / area2
        c = (v0 + v1 + v2) * (1.0 / 3.0)
        peso_z, flujo, largo, rad = _clasificar_zona_melena(c, normal)
        if peso_z <= 0.0:
            continue

        l0, l1, l2 = tri.loops[0], tri.loops[1], tri.loops[2]
        uv0, uv1, uv2 = uvs_loop[l0], uvs_loop[l1], uvs_loop[l2]
        uv_a = abs((uv1[0] - uv0[0]) * (uv2[1] - uv0[1]) - (uv2[0] - uv0[0]) * (uv1[1] - uv0[1]))
        if uv_a < 1e-9:
            continue

        peso = area2 * peso_z
        acum += peso
        cdf.append(acum)
        tris_validos.append((v0, v1, v2, normal, uv0, uv1, uv2, flujo, largo, rad))

    eval_obj.to_mesh_clear()

    n_pts = 7
    pts = array("f")
    radios = array("f")
    uvs_out = array("f")

    if tris_validos and acum > 0.0:
        for _ in range(cantidad):
            u_cdf = rng.random() * acum
            idx = min(len(tris_validos) - 1, bisect.bisect_left(cdf, u_cdf))
            v0, v1, v2, nrm, uv0, uv1, uv2, flujo, largo, rad = tris_validos[idx]

            r1 = math.sqrt(rng.random())
            r2 = rng.random()
            # Margen baricéntrico 6 % para garantizar 0 misses UV en bordes de celda
            w0 = 0.06 + 0.84 * (1.0 - r1)
            w1 = 0.06 + 0.84 * (r1 * (1.0 - r2))
            w2 = 1.0 - w0 - w1

            p0 = v0 * w0 + v1 * w1 + v2 * w2
            uvx = w0 * uv0[0] + w1 * uv1[0] + w2 * uv2[0]
            uvy = w0 * uv0[1] + w1 * uv1[1] + w2 * uv2[1]
            uvs_out.extend((uvx, uvy))

            l_eff = largo * rng.uniform(0.68, 1.25)
            r_eff = rad * rng.uniform(0.75, 1.25)
            # Pequeña ondulación orgánica en S estilo flama de melena imperial china
            fase = rng.uniform(0.0, 2.0 * math.pi)
            amp_lat = l_eff * rng.uniform(0.06, 0.14)
            dir_v = (flujo + Vector((rng.gauss(0, 0.14), rng.gauss(0, 0.10), rng.gauss(0, 0.14)))).normalized()
            lat = dir_v.cross(Vector((0, 0, 1)))
            if lat.length < 1e-4:
                lat = Vector((1, 0, 0))
            else:
                lat.normalize()

            for k in range(n_pts):
                t = k / (n_pts - 1)
                elev = nrm * (l_eff * 0.16 * math.sin(math.pi * min(1.0, t * 1.15)))
                onda = lat * (amp_lat * (t ** 1.4) * math.sin(fase + t * 4.2))
                caida = Vector((0.0, 0.0, -l_eff * 0.12 * (t ** 2.0)))
                pk = p0 + dir_v * (l_eff * t) + elev + onda + caida
                pts.extend((pk.x, pk.y, max(0.005, pk.z)))
                radios.append(r_eff * ((1.0 - 0.88 * t) ** 0.85))

    n_curvas = len(uvs_out) // 2
    hc = bpy.data.hair_curves.new("Dragon_Melena")
    if n_curvas > 0:
        hc.add_curves([n_pts] * n_curvas)
        hc.points.foreach_set("position", pts)
        attr_r = hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT")
        attr_r.data.foreach_set("value", radios)
        hc.surface = cuerpo
        hc.surface_uv_map = uv_name
        attr_uv = hc.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE")
        attr_uv.data.foreach_set("vector", uvs_out)

    hc.materials.append(mat_melena)
    obj = bpy.data.objects.new("Dragon_Melena", hc)
    coleccion.objects.link(obj)
    obj.parent = cuerpo
    _crear_modificador_deformacion(obj)
    return obj
