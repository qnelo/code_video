"""El dueño solo (piernas y mano), sin el living, para iterar la ropa, el esqueleto y el paso:

    flatpak run org.blender.Blender -b --factory-startup --python "$PWD/probar_dueno.py"
    ../../hoja.sh render/hoja-dueno.png render/dueno-*.png

Las piernas caminan hacia +x desde x = -1; la mano acaricia una caja a la altura del lomo de una gata.
Escribe en render/.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import dueno as d  # noqa: E402
import escena as e  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
s = bpy.context.scene
s.render.engine = "BLENDER_EEVEE"
s.render.resolution_x, s.render.resolution_y = 960, 540
s.render.image_settings.media_type, s.render.image_settings.file_format = "IMAGE", "PNG"
s.eevee.taa_render_samples = 16
s.frame_start, s.frame_end = 1, 200
w = bpy.data.worlds.new("Gris")
s.world = w
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.47, 0.5, 1)
sol = e.luz("Sol", "SUN", (0, 0, 2), 3, (1, 0.95, 0.9))
sol.rotation_euler, sol.data.angle = (math.radians(40), 0, math.radians(30)), 0.2
e.caja("piso", (0, 0, -0.05), (4, 3, 0.1), e.color("Madera", (0.3, 0.2, 0.12, 1), 0.6))
e.caja("lomo", (0.6, -0.6, 0.11), (0.4, 0.12, 0.22), e.color("Gris", (0.1, 0.1, 0.1, 1), 0.8))

piernas = d.piernas()
fin, cadera, pies = d.caminar(piernas, 1, (-1.0, 0.0), e.hacia(1, 0), [0.5, 0.55, 0.55])
mano = d.mano()
d.ubicar_mano(mano, 1, Vector((0.35, -0.6, 0.30)), Vector((1, 0, -0.5)), Vector((0, 0, -1)), doblar=25, cerrar=10)
print("FIN", fin, cadera, pies)

cam = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
s.collection.objects.link(cam)
s.camera = cam
tomas = [("lado", 1, (0, -2.6, 0.5), (0, 0, 0.45), 35), ("paso", 8, (-0.2, -1.6, 0.25), (-0.6, 0, 0.3), 28),
         ("paso2", 23, (0.0, -1.6, 0.25), (-0.3, 0, 0.3), 28), ("quieto", fin, (0.8, -1.4, 0.22), (cadera.x, 0, 0.3), 28),
         ("frente", fin, (cadera.x + 1.6, 0.0, 0.3), (cadera.x, 0, 0.35), 35), ("mano", 1, (0.35, -1.0, 0.45), (0.45, -0.6, 0.3), 50),
         ("canilla", 8, (-0.1, -0.7, 0.3), (-0.45, 0.1, 0.3), 50)]
for nombre, f, desde, hacia, lente in tomas:
    s.frame_set(f)
    cam.location, cam.data.lens = desde, lente
    cam.rotation_euler = (Vector(hacia) - Vector(desde)).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = os.path.join(AQUI, "render", f"dueno-{nombre}.png")
    bpy.ops.render.render(write_still=True)
