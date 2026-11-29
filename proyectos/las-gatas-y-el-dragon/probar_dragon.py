"""Prueba de look del dragón (el look está en dragon.py). Se ilumina como en el guión: penumbra,
resplandor naranja y humo. Escribe render/dragon-<vista>.png.

    flatpak run org.blender.Blender -b --factory-startup --python "$PWD/probar_dragon.py"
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
