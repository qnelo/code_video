"""Prueba de look del Dragón Chino en el estilo de la historia: penumbra, resplandor naranja y humo.
Escribe render/dragon-<vista>.png.

    blender -b --factory-startup --python proyectos/las-gatas-y-el-dragon/probar_dragon.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import escena as e  # noqa: E402
from dragon import dragon  # noqa: E402
from modelos.dragon import poses as DP  # noqa: E402


if __name__ == "__main__":
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    s = bpy.context.scene
    e.configurar_render(s, muestras=24)
    s.render.resolution_x, s.render.resolution_y = 1280, 720
    s.render.image_settings.media_type, s.render.image_settings.file_format = "IMAGE", "PNG"
    w = bpy.data.worlds.new("Penumbra")
    s.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.004, 0.005, 0.008, 1)
    datos = dragon()
    arm = datos["armature"]
    DP.pose_acecho_puerta(arm)
    s.frame_set(10)
    cabeza = arm.matrix_world @ arm.pose.bones["head"].head
    fuego = e.luz("Resplandor", "AREA", cabeza + Vector((0.5, -1.8, -0.6)), 600, (1.0, 0.42, 0.12))
    fuego.rotation_euler = (cabeza - fuego.location).to_track_quat("-Z", "Y").to_euler()
    contra = e.luz("Contraluz", "SPOT", cabeza + Vector((-1.8, 2.0, 1.8)), 2200, (0.55, 0.65, 1.0))
    contra.rotation_euler = (cabeza - contra.location).to_track_quat("-Z", "Y").to_euler()
    contra.data.spot_size = math.radians(40)
    cam = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    s.collection.objects.link(cam)
    s.camera = cam
    for nombre, desde, lente in (("cabeza", Vector((1.2, -1.6, 0.25)), 50), ("ojo", Vector((0.55, -0.75, 0.15)), 85),
                                 ("cuerpo", Vector((4.2, -5.0, 2.0)), 35)):
        cam.location, cam.data.lens = cabeza + desde, lente
        mira = cabeza + Vector((0, 1.8, -0.5)) if nombre == "cuerpo" else cabeza + Vector((0.1, -0.25, 0))
        cam.rotation_euler = (mira - cam.location).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(AQUI, "render", f"dragon-{nombre}.png")
        bpy.ops.render.render(write_still=True)
