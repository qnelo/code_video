"""Prueba de look del dragón (escena 2). El modelo de OpenGameArt es low-poly, con material toon y
una paleta de 16 x 16 colores planos. Se le pone subdivisión, la paleta se repinta con colores y
rugosidades realistas, lleva escamas procedurales y un ojo de reptil propio (el del modelo es un disco
rojo plano). Se ilumina como en el guión: penumbra, resplandor naranja y humo.
Escribe render/dragon-<vista>.png.

    flatpak run org.blender.Blender -b --factory-startup --python "$PWD/probar_dragon.py"
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import escena as e  # noqa: E402

DRAGON = os.path.join(AQUI, "recursos", "dragon", "dragon.blend")
OJO_ORIGINAL = (0.94, 0.11, 0.04)
CUERPO = (0.2, 0.31, 0.69)
# Color de la paleta original (sRGB, a 2 decimales) -> color realista (lineal) y rugosidad.
REGIONES = {
    CUERPO: ((0.03, 0.035, 0.026), 0.5),  # gris oliva oscuro
    (0.16, 0.18, 0.46): ((0.014, 0.016, 0.012), 0.45),  # lomo, más oscuro
    (0.77, 0.85, 0.96): ((0.22, 0.15, 0.08), 0.6),  # vientre y garganta: ocre
    (1.0, 1.0, 1.0): ((0.5, 0.44, 0.32), 0.25),  # dientes: marfil
    (0.87, 0.41, 0.51): ((0.16, 0.025, 0.02), 0.15),  # boca: carne húmeda
    (0.23, 0.24, 0.25): ((0.05, 0.04, 0.03), 0.35),  # cuernos y garras
    OJO_ORIGINAL: ((0.01, 0.008, 0.006), 0.5),  # el disco del ojo queda tapado por el ojo nuevo
}


def clave(px, i):
    return tuple(round(v, 2) for v in px[i:i + 3])


def dragon():
    with bpy.data.libraries.load(DRAGON) as (_, datos):
        datos.objects = ["Armature", "Dragon"]
        datos.actions = ["Idle-loop"]  # las acciones no vienen con el objeto: se cargan aparte
    for o in datos.objects:
        bpy.context.collection.objects.link(o)
    arm, cuerpo = datos.objects
    arm.animation_data_create().action = datos.actions[0]
    toon = cuerpo.data.materials[0]
    paleta = next(n.image for n in toon.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage")
    ojos(arm, cuerpo, paleta)
    sub = cuerpo.modifiers.new("Suavizado", "SUBSURF")  # va después del armature: suaviza la malla deformada
    sub.levels = sub.render_levels = 2
    for p in cuerpo.data.polygons:
        p.use_smooth = True
    cuerpo.data.materials[0] = escamas(*repintar(paleta))
    return arm, cuerpo


def repintar(original):
    """Dos imágenes del tamaño de la paleta: color (lineal) y rugosidad, según REGIONES."""
    w, h = original.size
    px = list(original.pixels)
    color = bpy.data.images.new("Paleta realista", w, h, float_buffer=True)  # lineal, no sRGB
    rugosidad = bpy.data.images.new("Paleta rugosidad", w, h, float_buffer=True)
    rugosidad.colorspace_settings.name = "Non-Color"
    cpx, rpx = [], []
    for i in range(0, len(px), 4):
        rgb, r = REGIONES.get(clave(px, i), REGIONES[CUERPO])
        cpx += [*rgb, 1]
        rpx += [r, r, r, 1]
    color.pixels[:], rugosidad.pixels[:] = cpx, rpx
    return color, rugosidad


def escamas(color, rugosidad):
    """Principled sobre la paleta repintada, con escamas de Voronoi deformadas por ruido (sin ruido
    parecen baldosas), surcos oscuros y mate entre ellas, manchas grandes de color y un relieve fino."""
    m = bpy.data.materials.new("Escamas")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    def nodo(tipo, **entradas):
        n = nt.nodes.new(tipo)
        for k, v in entradas.items():
            if k in n.inputs:
                n.inputs[k].default_value = v
            else:
                setattr(n, k, v)
        return n

    def imagen(img):
        t = nodo("ShaderNodeTexImage", interpolation="Closest")  # paleta: sin mezclar colores vecinos
        t.image = img
        return t

    coord = nodo("ShaderNodeTexCoord").outputs["Object"]
    ondas = nodo("ShaderNodeTexNoise", Scale=4.0)
    nt.links.new(coord, ondas.inputs["Vector"])
    deformar = nodo("ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    nt.links.new(ondas.outputs["Color"], deformar.inputs[0])
    deformar.inputs[1].default_value = (0.02, 0.02, 0.02)
    nt.links.new(coord, deformar.inputs[2])
    celdas = nodo("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE", Scale=70.0)
    nt.links.new(deformar.outputs["Vector"], celdas.inputs["Vector"])
    borde = nodo("ShaderNodeMapRange", **{"From Max": 0.1})  # 0 en el surco, 1 al centro de la escama
    nt.links.new(celdas.outputs["Distance"], borde.inputs["Value"])
    centros = nodo("ShaderNodeTexVoronoi", feature="F1", Scale=70.0)  # mismas celdas: distancia al centro
    nt.links.new(deformar.outputs["Vector"], centros.inputs["Vector"])
    domo = nodo("ShaderNodeMapRange", **{"From Max": 0.7, "To Min": 1.0, "To Max": 0.0})  # escama abombada
    nt.links.new(centros.outputs["Distance"], domo.inputs["Value"])
    altura = nodo("ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(borde.outputs["Result"], altura.inputs[0])
    nt.links.new(domo.outputs["Result"], altura.inputs[1])

    manchas = nodo("ShaderNodeTexNoise", Scale=1.5, Detail=4.0)
    nt.links.new(coord, manchas.inputs["Vector"])
    tono = nodo("ShaderNodeMapRange", **{"To Min": 0.65, "To Max": 1.35})
    nt.links.new(manchas.outputs["Fac"], tono.inputs["Value"])
    surco = nodo("ShaderNodeMapRange", **{"To Min": 0.45})
    nt.links.new(borde.outputs["Result"], surco.inputs["Value"])
    oscurecer = nodo("ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(tono.outputs["Result"], oscurecer.inputs[0])
    nt.links.new(surco.outputs["Result"], oscurecer.inputs[1])
    base = nodo("ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(imagen(color).outputs["Color"], base.inputs[0])
    nt.links.new(oscurecer.outputs["Value"], base.inputs["Scale"])
    nt.links.new(base.outputs["Vector"], bsdf.inputs["Base Color"])

    rug = nodo("ShaderNodeMath", operation="ADD")
    nt.links.new(imagen(rugosidad).outputs["Color"], rug.inputs[0])
    mate = nodo("ShaderNodeMapRange", **{"To Min": 0.25, "To Max": 0.0})  # +0.25 en el surco
    nt.links.new(borde.outputs["Result"], mate.inputs["Value"])
    nt.links.new(mate.outputs["Result"], rug.inputs[1])
    nt.links.new(rug.outputs["Value"], bsdf.inputs["Roughness"])

    relieve = nodo("ShaderNodeBump", Strength=0.35, Distance=0.01)
    nt.links.new(altura.outputs["Value"], relieve.inputs["Height"])
    piel = nodo("ShaderNodeTexNoise", Scale=180.0, Detail=6.0)
    nt.links.new(coord, piel.inputs["Vector"])
    fino = nodo("ShaderNodeBump", Strength=0.15, Distance=0.005)
    nt.links.new(piel.outputs["Fac"], fino.inputs["Height"])
    nt.links.new(relieve.outputs["Normal"], fino.inputs["Normal"])
    nt.links.new(fino.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Subsurface Weight"].default_value = 0.05
    bsdf.inputs["Coat Weight"].default_value = 0.15
    return m


def ojos(arm, cuerpo, paleta):
    """Un globo por ojo donde el modelo tiene el disco rojo (las caras cuyo UV cae en ese color de la
    paleta), hundido a medias en la cabeza y colgado del hueso Head para que siga a la animación."""
    w, h = paleta.size
    px = list(paleta.pixels)
    uv = cuerpo.data.uv_layers.active.data
    rojas = []
    for p in cuerpo.data.polygons:
        u = sum((uv[i].uv for i in p.loop_indices), Vector((0, 0))) / p.loop_total
        if clave(px, (min(h - 1, int(u.y * h)) * w + min(w - 1, int(u.x * w))) * 4) == OJO_ORIGINAL:
            rojas.append(p)
    hueso = arm.data.bones["Head"]
    # Un hijo de hueso cuelga de la punta del hueso: esta es la matriz del padre en reposo.
    padre = arm.matrix_world @ hueso.matrix_local @ Matrix.Translation((0, hueso.length, 0))
    material = ojo_de_reptil()
    for lado in (1, -1):
        caras = [p for p in rojas if p.center.x * lado > 0]
        centro = cuerpo.matrix_world @ (sum((p.center for p in caras), Vector()) / len(caras))
        normal = (cuerpo.matrix_world.to_3x3() @ sum((p.normal for p in caras), Vector())).normalized()
        radio = max((cuerpo.matrix_world @ p.center - centro).length for p in caras) * 1.15
        malla = bpy.data.meshes.new("Ojo dragón")
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=radio)
        bm.to_mesh(malla)
        bm.free()
        for p in malla.polygons:
            p.use_smooth = True
        malla.materials.append(material)
        o = bpy.data.objects.new(f"Ojo dragón {'izq' if lado > 0 else 'der'}", malla)
        bpy.context.collection.objects.link(o)
        # +z local mira hacia afuera del ojo e +y queda hacia arriba: la pupila es una ranura vertical.
        giro = normal.to_track_quat("Z", "Y").to_matrix().to_4x4()
        o.matrix_basis = Matrix.Translation(centro - normal * radio * 0.7) @ giro  # asoma un casquete
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", "Head"
        o.matrix_parent_inverse = padre.inverted()


def ojo_de_reptil():
    """Iris ámbar que brilla un poco en la penumbra, con vetas, pupila de ranura vertical y una capa
    húmeda. Usa las coordenadas del objeto: el frente del globo es +z y arriba es +y."""
    m = bpy.data.materials.new("Ojo de reptil")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    d = nt.nodes.new("ShaderNodeVectorMath")
    d.operation = "NORMALIZE"
    nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], d.inputs[0])
    xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(d.outputs["Vector"], xyz.inputs["Vector"])

    def largo(fx, fy):
        """Distancia al eje de la mirada, con x e y estiradas: (6, 0.85) da la ranura vertical."""
        c = nt.nodes.new("ShaderNodeCombineXYZ")
        for eje, f in (("X", fx), ("Y", fy)):
            mul = nt.nodes.new("ShaderNodeMath")
            mul.operation, mul.inputs[1].default_value = "MULTIPLY", f
            nt.links.new(xyz.outputs[eje], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], c.inputs[eje])
        n = nt.nodes.new("ShaderNodeVectorMath")
        n.operation = "LENGTH"
        nt.links.new(c.outputs["Vector"], n.inputs[0])
        return n.outputs["Value"]

    iris = nt.nodes.new("ShaderNodeValToRGB")  # del centro al borde: ámbar, naranja, anillo oscuro
    el = iris.color_ramp.elements
    el[0].position, el[0].color = 0.0, (0.5, 0.26, 0.02, 1)  # albedo bajo: bajo el resplandor, más se quema
    el[1].position, el[1].color = 0.95, (0.02, 0.008, 0.0, 1)
    el.new(0.6).color = (0.32, 0.1, 0.006, 1)
    el.new(0.85).color = (0.1, 0.025, 0.002, 1)
    nt.links.new(largo(1, 1), iris.inputs["Fac"])
    estrias = nt.nodes.new("ShaderNodeTexNoise")
    estrias.inputs["Scale"].default_value = 25.0
    nt.links.new(d.outputs["Vector"], estrias.inputs["Vector"])
    vetas = nt.nodes.new("ShaderNodeMix")
    vetas.data_type, vetas.blend_type = "RGBA", "MULTIPLY"
    vetas.inputs["Factor"].default_value = 0.5
    nt.links.new(iris.outputs["Color"], vetas.inputs["A"])
    nt.links.new(estrias.outputs["Color"], vetas.inputs["B"])
    pupila = nt.nodes.new("ShaderNodeMapRange")  # 1 dentro de la ranura, 0 fuera, con borde suave
    pupila.inputs["From Min"].default_value, pupila.inputs["From Max"].default_value = 0.3, 0.36
    pupila.inputs["To Min"].default_value, pupila.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(largo(6, 0.85), pupila.inputs["Value"])
    ojo = nt.nodes.new("ShaderNodeMix")
    ojo.data_type = "RGBA"
    nt.links.new(pupila.outputs["Result"], ojo.inputs["Factor"])
    nt.links.new(vetas.outputs["Result"], ojo.inputs["A"])
    ojo.inputs["B"].default_value = (0, 0, 0, 1)
    nt.links.new(ojo.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(ojo.outputs["Result"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.25  # con 2 se quema a blanco
    bsdf.inputs["Roughness"].default_value = 0.3
    bsdf.inputs["Coat Weight"].default_value, bsdf.inputs["Coat Roughness"].default_value = 1.0, 0.03
    return m


def humo():
    o = e.caja("humo", (0, -3, 2), (8, 8, 5))
    m = bpy.data.materials.new("Humo")
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 0.6
    dens = nt.nodes.new("ShaderNodeMapRange")
    dens.inputs["From Min"].default_value, dens.inputs["To Max"].default_value = 0.45, 0.12
    nt.links.new(ruido.outputs["Fac"], dens.inputs["Value"])
    nt.links.new(dens.outputs["Result"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
    o.data.materials.append(m)


if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = 1280, 720
    s.render.image_settings.media_type, s.render.image_settings.file_format = "IMAGE", "PNG"
    s.eevee.taa_render_samples = 64
    s.eevee.use_volumetric_shadows = True
    w = bpy.data.worlds.new("Penumbra")
    s.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.005, 0.008, 1)
    arm, cuerpo = dragon()
    s.frame_set(10)
    humo()
    cabeza = arm.matrix_world @ arm.pose.bones["Head"].head
    fuego = e.luz("Resplandor", "AREA", cabeza + Vector((0.5, -2.5, -1.2)), 900, (1.0, 0.42, 0.12))
    fuego.rotation_euler = (cabeza - fuego.location).to_track_quat("-Z", "Y").to_euler()
    contra = e.luz("Contraluz", "SPOT", cabeza + Vector((-2.5, 3.0, 2.5)), 3000, (0.55, 0.65, 1.0))
    contra.rotation_euler = (cabeza - contra.location).to_track_quat("-Z", "Y").to_euler()
    contra.data.spot_size = math.radians(40)
    cam = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    s.collection.objects.link(cam)
    s.camera = cam
    for nombre, desde, lente in (("cabeza", Vector((2.2, -3.0, 0.4)), 50), ("ojo", Vector((0.9, -1.2, 0.25)), 85),
                                 ("cuerpo", Vector((7.5, -9.0, 3.5)), 35)):
        cam.location, cam.data.lens = cabeza + desde, lente
        mira = cabeza + Vector((0, 3.5, -0.8)) if nombre == "cuerpo" else cabeza + Vector((0.25, -0.45, 0))
        cam.rotation_euler = (mira - cam.location).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(AQUI, "render", f"dragon-{nombre}.png")
        bpy.ops.render.render(write_still=True)
