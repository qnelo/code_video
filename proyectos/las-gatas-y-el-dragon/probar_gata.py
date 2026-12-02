"""Una gata sola en el origen, mirando a -y, con vistas ortográficas (lado, frente, arriba, 3/4) y un
primer plano de la cara. Sirve para iterar la pose, el pelaje o los ojos sin renderizar el living:

    blender -b --factory-startup --python proyectos/las-gatas-y-el-dragon/probar_gata.py -- 165 [Negra]
    ./hoja.sh proyectos/las-gatas-y-el-dragon/render/hoja-gata.png proyectos/las-gatas-y-el-dragon/render/gata-café-165-*.png

Usa las funciones de escena.py (que no renderiza al importarse). Escribe en render/.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import escena as e  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
n, nombre_gata = int(args[0]), (args[1:] or ["Café"])[0]
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
s = bpy.context.scene
e.configurar_render(s, muestras=16)
s.render.resolution_x, s.render.resolution_y = 960, 540
s.render.image_settings.media_type, s.render.image_settings.file_format = "IMAGE", "PNG"
s.frame_start, s.frame_end = 1, e.FPS * e.SEGUNDOS
w = bpy.data.worlds.new("Gris")
s.world = w
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.52, 0.56, 1)
sol = e.luz("Sol", "SUN", (0, 0, 2), 2.5, (1, 1, 1))
sol.rotation_euler, sol.data.angle = (math.radians(40), 0, math.radians(30)), 0.2
e.caja("piso", (0, 0, -0.05), (1.2, 1.2, 0.1), e.color("Gris", (0.35, 0.33, 0.3, 1), 0.8))
preset = {"Café": "CAFE", "Negra": "NEGRA"}[nombre_gata]
gata = e.gata(nombre_gata, preset=preset, donde=(0, 0), giro=0, fase=0, lado=1, cantidad_pelo=32000,
              contextura=0.25 if preset == "CAFE" else 0.0,
              largo_pelo=1.12 if preset == "CAFE" else 1.0)
s.frame_set(n)

cam = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
s.collection.objects.link(cam)
s.camera, cam.data.type = cam, "ORTHO"
cuerpo, cabeza = Vector((0, 0, 0.12)), e.cabeza_de(gata)
vistas = {"lado": (cuerpo, (1, 0, 0), 0.75), "frente": (cuerpo, (0, -1, 0), 0.75), "arriba": (cuerpo, (0, 0, 1), 0.75),
          "tres-cuartos": (cuerpo, (0.7, -0.7, 0.35), 0.75), "cara": (cabeza, (0.25, -1, 0.1), 0.22)}
for nombre, (centro, direccion, ancho) in vistas.items():
    cam.location, cam.data.ortho_scale = centro + Vector(direccion) * 2, ancho
    cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
    s.render.filepath = os.path.join(AQUI, "render", f"gata-{nombre_gata.lower()}-{n}-{nombre}.png")
    bpy.ops.render.render(write_still=True)
