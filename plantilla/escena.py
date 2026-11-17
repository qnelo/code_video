"""Plantilla de video generado por código con Blender.

Copia esta carpeta a proyectos/<nombre> y edita escena(). Se renderiza con:
    ./render.sh proyectos/<nombre>                   ->  proyectos/<nombre>/render/video.mp4
    ./render.sh proyectos/<nombre> --cuadro 30,90    ->  render/cuadro-30.png, render/cuadro-90.png
"""
import math
import os
import sys

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
FPS, SEGUNDOS = 30, 4
ANCHO, ALTO = 1920, 1080


def escena(s):
    """El contenido del video: es lo único que cambia entre proyectos."""
    bpy.ops.object.camera_add(location=(0, -16, 3), rotation=(math.radians(81), 0, 0))
    s.camera = bpy.context.object
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(40)))
    bpy.context.object.data.energy = 4

    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 1.2))
    cubo = bpy.context.object
    cubo.data.materials.append(material("Azul", (0.1, 0.45, 0.9, 1)))
    inclinacion = (math.radians(20), math.radians(35))
    cubo.rotation_euler = (*inclinacion, 0)
    cubo.keyframe_insert("rotation_euler", frame=s.frame_start)
    cubo.rotation_euler = (*inclinacion, 2 * math.pi)
    cubo.keyframe_insert("rotation_euler", frame=s.frame_end)

    bpy.ops.object.text_add(location=(0, -1.5, -1.6), rotation=(math.radians(90), 0, 0))
    texto = bpy.context.object
    texto.data.body = "Hola desde código"
    texto.data.align_x = "CENTER"
    texto.data.materials.append(material("Blanco", (1, 1, 1, 1)))


def material(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = color
    return m


def configurar_render(s):
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = ANCHO, ALTO
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, FPS * SEGUNDOS
    s.render.image_settings.media_type = "VIDEO"  # en Blender 5.x va antes de file_format
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format = "MPEG4"
    s.render.ffmpeg.codec = "H264"
    s.render.ffmpeg.constant_rate_factor = "HIGH"
    s.render.filepath = os.path.join(AQUI, "render", "video.mp4")


def renderizar_cuadros(s, cuadros):
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    for n in cuadros:
        s.frame_set(n)  # también cambia la cámara si hay marcadores con cámara
        s.render.filepath = os.path.join(AQUI, "render", f"cuadro-{n}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":  # se puede importar desde scripts de prueba sin renderizar
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    # --factory-startup trae la escena de ejemplo (cubo, cámara, luz): se parte de cero.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    s = bpy.context.scene
    configurar_render(s)
    escena(s)
    if "--cuadro" in args:
        renderizar_cuadros(s, [int(n) for n in args[args.index("--cuadro") + 1].split(",")])
    else:
        bpy.ops.render.render(animation=True)
