"""Script de inspección rápida de la malla base (clay studio) desde 6 ángulos clave.

Uso:
    blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_malla.py
    ./hoja.sh modelos/gato/render/malla_hoja.png modelos/gato/render/malla_*.png
"""
import math
import os
import sys

import bpy
from mathutils import Vector

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, RAIZ)
from modelos.gato import anatomia as A  # noqa: E402
from modelos.gato.malla import construir_mallas  # noqa: E402

SALIDA = os.path.join(RAIZ, "modelos", "gato", "render")
os.makedirs(SALIDA, exist_ok=True)


def limpiar_escena():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def mat_simple(nombre, rgba, rough=0.55):
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    return m


def main():
    limpiar_escena()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 24
    s.cycles.use_denoising = False
    s.render.resolution_x, s.render.resolution_y = 640, 480
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"

    w = bpy.data.worlds.new("Estudio")
    s.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.28, 0.30, 0.34, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.7

    # Luces de estudio (clave, relleno y contraluz para leer bien la silueta y volúmenes)
    for nombre, pos, rot, energia, tam, col in [
        ("Key",  ( 0.8, -0.9,  0.9), (math.radians(52), 0, math.radians(40)),  35.0, 0.7, (1.0, 0.96, 0.90)),
        ("Fill", (-0.9, -0.5,  0.5), (math.radians(65), 0, math.radians(-55)), 14.0, 1.0, (0.82, 0.90, 1.0)),
        ("Rim",  ( 0.2,  1.0,  0.8), (math.radians(55), 0, math.radians(170)), 22.0, 0.6, (1.0, 0.95, 0.88)),
    ]:
        ld = bpy.data.lights.new(nombre, "AREA")
        ld.energy, ld.size, ld.color = energia, tam, col
        lo = bpy.data.objects.new(nombre, ld)
        s.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = rot

    # Piso de referencia en Z = 0
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
    piso = bpy.context.object
    piso.data.materials.append(mat_simple("Piso", (0.20, 0.21, 0.23, 1.0), 0.85))

    partes = construir_mallas(s.collection)
    cuerpo = partes["cuerpo"]
    # Clay diferenciado por regiones anatómicas
    mats = [
        mat_simple("Clay_Cuerpo",   (0.68, 0.64, 0.59, 1.0), 0.52),
        mat_simple("Clay_Trufa",    (0.22, 0.14, 0.14, 1.0), 0.30),
        mat_simple("Clay_OrejaIn",  (0.75, 0.56, 0.54, 1.0), 0.65),
        mat_simple("Clay_Almohad",  (0.20, 0.18, 0.18, 1.0), 0.70),
        mat_simple("Clay_Boca",     (0.55, 0.24, 0.24, 1.0), 0.35),
    ]
    for i, m in enumerate(mats):
        cuerpo.data.materials[i] = m

    mat_ojo = mat_simple("Clay_Ojo", (0.28, 0.55, 0.20, 1.0), 0.05)
    partes["ojo_l"].data.materials.append(mat_ojo)
    partes["ojo_r"].data.materials.append(mat_ojo)

    print(f"Malla base: {len(cuerpo.data.vertices)} verts, {len(cuerpo.data.polygons)} caras, "
          f"dim={tuple(round(d, 3) for d in cuerpo.dimensions)}")

    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d)
    s.collection.objects.link(cam)
    s.camera = cam
    cam_d.type = "ORTHO"

    centro_cuerpo = Vector((0.0, 0.05, 0.18))
    centro_cabeza = A.CUELLO_CABEZA["head_center"] + Vector((0.0, -0.012, 0.005))
    centro_pata = A.PATA_DEL_L["paw_ball"] + Vector((0.0, -0.005, 0.02))
    vistas = [
        ("01_lado",         centro_cuerpo, Vector((1.0,  0.0,  0.0)),  0.86),
        ("02_tres_cuartos", centro_cuerpo, Vector((0.72, -0.68, 0.28)), 0.76),
        ("03_frente",       Vector((0.0, -0.15, 0.20)), Vector((0.0, -1.0, 0.05)), 0.48),
        ("04_arriba",       centro_cuerpo, Vector((0.0,  0.0,  1.0)),  0.84),
        ("05_cara",         centro_cabeza, Vector((0.28, -0.96, 0.12)), 0.19),
        ("06_cara_lado",    centro_cabeza, Vector((1.0,  0.0,  0.0)),  0.20),
    ]
    for nombre, centro, direccion, escala in vistas:
        cam.location = centro + direccion.normalized() * 1.5
        cam_d.ortho_scale = escala
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(SALIDA, f"malla_{nombre}.png")
        bpy.ops.render.render(write_still=True)
    print("Renders de malla completados.")


if __name__ == "__main__":
    main()
