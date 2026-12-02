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


def _angulo_vertical(v: Vector) -> float:
    return math.degrees(math.acos(abs(v.z) / v.length))


def medir(cuerpo) -> list:
    """Compara medidas en reposo con las de un gato real de ~4,5 kg y devuelve las que fallan.

    Rangos: Poradowski 2024, Fleming 2020, Macpherson & Ye 1998, Prilutsky, Mutlu 2025 y la Feline
    Grimace Scale (ver README).
    """
    P, H, N = A.PATA_DEL_L, A.PATA_TRAS_L, A.CUELLO_CABEZA
    vs = [v.co for v in cuerpo.data.vertices]

    def ancho(y0, y1, z0, z1=1.0):
        return 2.0 * max(abs(v.x) for v in vs if y0 < v.y < y1 and z0 < v.z < z1)

    E = A.OREJA_L
    eje_up = (E["tip"] - E["base"]).normalized()
    eje_lat = A.cab_dir(Vector((0.26, -0.96, 0.08))).cross(eje_up).normalized()
    esc = sum(A.CAB_ESCALA) / 3.0
    base_interna_x = E["base"].x - A.OREJA_ANCHO[0] * esc * abs(eje_lat.x)
    cola = sum((b - a).length for a, b in zip(A.COLA_PUNTOS, A.COLA_PUNTOS[1:]))
    cabeza = (N["occiput"] - N["nose_tip"]).length
    cuello = N["occiput"] - N["neck_1"]
    cruz = max(v.z for v in vs if abs(v.y - P["scapula_top"].y) < 0.015 and abs(v.x) < 0.03)
    ojos_z = A.OJO_L["center"].z
    cara = ancho(A.OJO_L["center"].y - 0.004, N["occiput"].y - 0.01, ojos_z - 0.02, ojos_z + 0.02)
    torax = ancho(-0.09, -0.05, 0.15)
    cadera = ancho(H["hip"].y - 0.02, H["hip"].y + 0.02, 0.18)

    filas = [
        ("escápula (mm)", (P["scapula_top"] - P["shoulder"]).length * 1000, 71, 76),
        ("escápula vs vertical (°)", _angulo_vertical(P["scapula_top"] - P["shoulder"]), 15, 25),
        ("húmero (mm)", (P["shoulder"] - P["elbow"]).length * 1000, 100, 105),
        ("radio (mm)", (P["elbow"] - P["carpus"]).length * 1000, 92, 97),
        ("metacarpo (mm)", (P["carpus"] - P["paw_ball"]).length * 1000, 33, 37),
        ("fémur (mm)", (H["hip"] - H["knee"]).length * 1000, 103, 108),
        ("tibia (mm)", (H["knee"] - H["hock"]).length * 1000, 112, 117),
        ("tarso+metatarso (mm)", (H["hock"] - H["paw_ball"]).length * 1000, 70, 74),
        ("cruz (cm)", cruz * 100, 25.0, 27.5),
        ("nariz a base de cola (cm)", (A.COLA_PUNTOS[0].y - N["nose_tip"].y) * 100, 44, 48),
        ("hombro a cadera (cm)", (H["hip"].y - P["shoulder"].y) * 100, 27, 31),
        ("C7 sobre el suelo (cm)", N["neck_1"].z * 100, 19, 20.5),
        ("cuello sobre la horizontal (°)", 90 - _angulo_vertical(cuello), 55, 75),
        ("occipucio-trufa (cm)", cabeza * 100, 7.6, 8.8),
        ("ojo-trufa / cabeza (%)", (A.OJO_L["center"].y - N["nose_tip"].y) / cabeza * 100, 27, 31),
        ("ancho de cara sin pelo (cm)", cara * 100, 7.5, 9.2),
        ("oreja: alto (cm)", (E["tip"] - E["base"]).length * 100, 4.0, 5.0),
        ("oreja: eje vs vertical (°)", _angulo_vertical(E["tip"] - E["base"]), 20, 35),
        ("oreja: puntas / bases internas", E["tip"].x / base_interna_x, 2.3, 3.2),
        ("tórax: ancho (cm)", torax * 100, 9.5, 11.0),
        ("cadera: ancho (cm)", cadera * 100, 9.0, 11.0),
        ("tórax / cadera", torax / cadera, 0.95, 1.15),
        ("cola (cm)", cola * 100, 28, 32),
        ("cola: radio punta / base", A.COLA_RADIOS[-1] / A.COLA_RADIOS[1], 0.45, 1.0),
    ]
    fallas = []
    print("\n--- Medidas en reposo (valor | rango real) ---")
    for nombre, valor, lo, hi in filas:
        ok = lo <= valor <= hi
        print(f"{'OK   ' if ok else 'FALLA'} {nombre:32s} {valor:8.2f} | {lo}–{hi}")
        if not ok:
            fallas.append(nombre)
    return fallas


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
    fallas = medir(cuerpo)
    if fallas:
        print(f"FALLAS: {len(fallas)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
