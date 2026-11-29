"""Suite integral de validación visual del modelo genérico de gato (`gato_generico.blend`).

Carga directamente `gato_generico.blend` (probando así la apertura real del activo empaquetado!)
y genera:
1. Hoja de poses biomecánicas (`render/poses_hoja.png`):
   esfinge dormida, sentado, acecho (escápulas), arco erizado + bufido, estiramiento y rampante (zarpazo).
2. Hoja de locomoción y salto (`render/movimiento_hoja.png`):
   4 fases del salto biomecánico (carga, despegue, vuelo aéreo, aterrizaje amortiguado) +
   2 fases clave del galope (recogido vs suspendido).
3. Hoja de expresiones faciales y articulación de cabeza/orejas (`render/expresiones_hoja.png`):
   pupila rendija vertical, pupila dilatada, parpadeo real cerrado, entrecerrar afectuoso,
   orejas radar asimétricas y bufido completo (orejas airplane + boca abierta + colmillos).
4. Opcional (`--video`): clip MP4 demostrativo (turntable + salto + caminata).

Uso:
    blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_gato.py -- [--video]
"""
import math
import os
import subprocess
import sys

import bpy
from mathutils import Vector

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
from modelos.gato import anatomia as A  # noqa: E402
from modelos.gato import materiales as M  # noqa: E402
from modelos.gato import poses as P  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(CARPETA, "gato_generico.blend")
SALIDA = os.path.join(CARPETA, "render")
os.makedirs(SALIDA, exist_ok=True)


def configurar_estudio(s, ancho=640, alto=480, muestras=20):
    s.render.engine = "CYCLES"
    s.cycles.samples = muestras
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 4
    s.render.resolution_x, s.render.resolution_y = ancho, alto
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    s["bigotes"] = 1.0

    w = bpy.data.worlds.new("Estudio_Validacion")
    s.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.26, 0.29, 0.34, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85

    for nombre, pos, rot, energia, tam, col in [
        ("Key",  ( 0.90, -0.95, 1.00), (math.radians(52), 0, math.radians(40)),  48.0, 0.70, (1.0, 0.96, 0.90)),
        ("Fill", (-0.95, -0.55, 0.55), (math.radians(65), 0, math.radians(-55)), 22.0, 1.00, (0.85, 0.92, 1.0)),
        # Rim lateral-trasera nítida para esculpir silueta y pelaje (especialmente en manto negro)
        ("Rim",  ( 0.25,  1.05, 0.85), (math.radians(58), 0, math.radians(168)), 42.0, 0.55, (0.96, 0.97, 1.0)),
        ("Rim2", (-0.75,  0.80, 0.70), (math.radians(60), 0, math.radians(-135)), 26.0, 0.55, (1.0, 0.95, 0.90)),
    ]:
        ld = bpy.data.lights.new(nombre, "AREA")
        ld.energy, ld.size, ld.color = energia, tam, col
        lo = bpy.data.objects.new(nombre, ld)
        s.collection.objects.link(lo)
        lo.location, lo.rotation_euler = pos, rot

    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
    piso = bpy.context.object
    mp = bpy.data.materials.new("Piso_Val")
    mp.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.20, 0.21, 0.24, 1.0)
    mp.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.86
    piso.data.materials.append(mp)

    cam_d = bpy.data.cameras.new("Cam_Val")
    cam = bpy.data.objects.new("Cam_Val", cam_d)
    s.collection.objects.link(cam)
    s.camera = cam
    cam_d.lens = 65.0
    return cam


def encuadrar(cam, centro, direccion, dist):
    cam.location = Vector(centro) + Vector(direccion).normalized() * dist
    cam.rotation_euler = (Vector(centro) - cam.location).to_track_quat("-Z", "Y").to_euler()


def refrescar(arm, s, frame_dummy):
    arm.update_tag()
    s.frame_set(frame_dummy)
    bpy.context.view_layer.update()


def render_hoja_mantos(s, arm, cam):
    """6 vistas de lookdev comparando mantos (Atigrado, Negro con rim, Café tuerta, Siamés, Tuxedo)."""
    arm.animation_data_clear()
    P.pose_reposo(arm)
    partes = {
        "cuerpo": bpy.data.objects["Gato_Cuerpo"],
        "ojo_l":  bpy.data.objects["Ojo.L"],
        "ojo_r":  bpy.data.objects["Ojo.R"],
        "lengua": bpy.data.objects["Lengua"],
        "dientes": bpy.data.objects["Dientes"],
        "garras": {k: bpy.data.objects[k] for k in ("Garras_Del.L", "Garras_Del.R", "Garras_Tras.L", "Garras_Tras.R")},
    }
    pelaje = bpy.data.objects["Gato_Pelaje"]
    bigotes = bpy.data.objects["Gato_Bigotes"]
    cc = Vector((0.0, 0.02, 0.19))
    ch = A.CUELLO_CABEZA["head_center"] + Vector((0.0, -0.025, 0.002))

    shots = [
        ("01_negra_34",     "NEGRA",            0.78, cc, Vector((0.68, -0.72, 0.25)), 0.98),
        ("02_negra_cara",   "NEGRA",            0.65, ch, Vector((0.20, -0.98, 0.07)), 0.34),
        ("03_siames_34",    "SIAMES",           0.30, cc, Vector((0.68, -0.72, 0.25)), 0.98),
        ("04_siames_cara",  "SIAMES",           0.22, ch, Vector((0.18, -0.98, 0.07)), 0.34),
        ("05_cafe_tuerta",  "CAFE",             0.45, ch, Vector((-0.22, -0.97, 0.07)), 0.35),
        ("06_tuxedo_34",    "TUXEDO",           0.35, cc, Vector((0.68, -0.72, 0.25)), 0.98),
    ]
    rutas = []
    for idx, (nombre, preset, pup, centro, dir_, dist) in enumerate(shots, start=1):
        mats = M.aplicar_materiales(partes, arm, preset=preset)
        pelaje.data.materials[0] = mats["pelaje"]
        bigotes.data.materials[0] = mats["bigotes"]
        arm["pupil_dilation"] = pup
        refrescar(arm, s, 40 + idx)
        encuadrar(cam, centro, dir_, dist)
        ruta = os.path.join(SALIDA, f"manto_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)

    # Restaurar preset base atigrado
    mats = M.aplicar_materiales(partes, arm, preset="ATIGRADO_NARANJA")
    pelaje.data.materials[0] = mats["pelaje"]
    bigotes.data.materials[0] = mats["bigotes"]
    return rutas


def render_hoja_frentes(s, arm, cam):
    """6 vistas de varios frentes del modelo en reposo: frente, 3/4, perfil izq, perfil der, atrás/cola y arriba."""
    arm.animation_data_clear()
    P.pose_reposo(arm)
    refrescar(arm, s, 1)
    cc = Vector((0.0, 0.02, 0.19))
    ch = A.CUELLO_CABEZA["head_center"] + Vector((0.0, -0.025, 0.002))
    shots = [
        ("01_frente",       (0.0, -0.10, 0.21), (0.00, -1.00, 0.08), 0.85),
        ("02_tres_cuartos", cc,                 (0.72, -0.68, 0.26), 1.05),
        ("03_perfil_izq",   cc,                 (1.00,  0.00, 0.06), 1.15),
        ("04_perfil_der",   cc,                 (-1.00, 0.00, 0.06), 1.15),
        ("05_espalda_cola", (0.0,  0.14, 0.20), (0.42,  0.90, 0.30), 1.05),
        ("06_cara_detalle", ch,                 (0.18, -0.98, 0.07), 0.33),
    ]
    rutas = []
    for nombre, centro, dir_, dist in shots:
        encuadrar(cam, centro, dir_, dist)
        ruta = os.path.join(SALIDA, f"frente_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)
    return rutas


def render_hoja_poses(s, arm, cam):
    """6 poses biomecánicas clave del gato."""
    arm.animation_data_clear()
    shots = [
        ("01_esfinge",       lambda: P.pose_esfinge(arm, lado=1, dormido=True),
         (0.0, -0.02, 0.12), (0.78, -0.62, 0.30), 0.92),
        ("02_sentado",       lambda: P.pose_sentado(arm, lado=1),
         (0.0,  0.00, 0.19), (0.75, -0.65, 0.22), 0.96),
        ("03_acecho",        lambda: P.pose_acecho(arm),
         (0.0,  0.00, 0.14), (0.86, -0.50, 0.20), 1.05),
        ("04_arco_erizado",  lambda: P.pose_arco_erizado(arm),
         (0.0,  0.02, 0.22), (0.90, -0.42, 0.14), 1.08),
        ("05_estiramiento",  lambda: P.pose_estiramiento(arm),
         (0.0, -0.02, 0.18), (0.92, -0.38, 0.18), 1.12),
        ("06_rampante",      lambda: P.pose_rampante(arm),
         (0.0, -0.02, 0.25), (0.78, -0.62, 0.18), 1.12),
    ]
    rutas = []
    for idx, (nombre, fn, centro, dir_, dist) in enumerate(shots, start=1):
        fn()
        refrescar(arm, s, idx)
        encuadrar(cam, centro, dir_, dist)
        ruta = os.path.join(SALIDA, f"pose_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)
    return rutas


def render_hoja_movimiento(s, arm, cam):
    """4 fases del salto biomecánico + 2 fases clave del galope."""
    if not arm.animation_data:
        arm.animation_data_create()
    rutas = []

    # Salto: carga (f=9), despegue (f=14), cúspide aérea (f=20), aterrizaje amortiguado (f=29)
    arm.animation_data.action = bpy.data.actions["Saltar"]
    salto_shots = [
        ("01_salto_carga",      9,  (0.0,  0.00, 0.16), (0.95, -0.30, 0.16), 1.15),
        ("02_salto_despegue",  14,  (0.0, -0.08, 0.26), (0.95, -0.30, 0.14), 1.25),
        ("03_salto_vuelo",     20,  (0.0, -0.26, 0.48), (0.95, -0.30, 0.10), 1.35),
        ("04_salto_aterrizaje", 29, (0.0, -0.50, 0.18), (0.95, -0.30, 0.18), 1.15),
    ]
    for nombre, f, centro, dir_, dist in salto_shots:
        s.frame_set(f)
        encuadrar(cam, centro, dir_, dist)
        ruta = os.path.join(SALIDA, f"mov_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)

    # Galope: fase recogida (f=9) vs fase extendida en suspensión (f=1)
    arm.animation_data.action = bpy.data.actions["Correr"]
    for nombre, f in (("05_galope_recogido", 9), ("06_galope_extendido", 1)):
        s.frame_set(f)
        encuadrar(cam, (0.0, 0.02, 0.20), (0.96, -0.26, 0.14), 1.15)
        ruta = os.path.join(SALIDA, f"mov_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)

    return rutas


def render_hoja_expresiones(s, arm, cam):
    """6 primeros planos faciales: pupila rendija, dilatada, parpadeo, entrecerrar, orejas radar, bufido."""
    arm.animation_data_clear()
    ch = A.CUELLO_CABEZA["head_center"] + Vector((0.0, -0.025, 0.002))

    def setup_expr(orejas_kw, expr_kw, yaw=0.0):
        P.pose_reposo(arm)
        if yaw:
            P.rotar_armature(arm, "neck_2", "Z", yaw * 0.45)
            P.rotar_armature(arm, "head", "Z", yaw * 0.55)
        P.poner_orejas(arm, **orejas_kw)
        P.poner_expresion(arm, **expr_kw)

    shots = [
        ("01_pupila_rendija",  lambda: setup_expr({}, dict(pupila=0.08))),
        ("02_pupila_dilatada", lambda: setup_expr({}, dict(wide=0.5, pupila=0.95, bigotes=0.8))),
        ("03_parpadeo_real",   lambda: setup_expr({}, dict(blink=1.0, pupila=0.35))),
        ("04_entrecerrar",     lambda: setup_expr({}, dict(squint=0.90, pupila=0.25))),
        ("05_orejas_radar",    lambda: setup_expr(dict(giro_l=65, giro_r=-20), dict(pupila=0.45), yaw=18)),
        ("06_bufido_completo", lambda: setup_expr(dict(atras=1.0), dict(wide=0.45, pupila=0.95, boca=0.90, bufido=1.0, bigotes=-1.0))),
    ]
    rutas = []
    for idx, (nombre, fn) in enumerate(shots, start=1):
        fn()
        refrescar(arm, s, 20 + idx)
        cab = arm.matrix_world @ arm.pose.bones["head"].head + Vector((0.0, -0.045, 0.004))
        encuadrar(cam, cab, (0.20, -0.98, 0.08), 0.34)
        ruta = os.path.join(SALIDA, f"expr_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)
    return rutas


def render_video_demo(s, arm, cam):
    """Renderiza un clip MP4 corto (4.5 s a 24 fps = 108 frames):
    - 1..36: Salto biomecánico completo (4 fases)
    - 37..72: Ciclo de caminata en ángulo 3/4
    - 73..108: Giro turntable de expresiones faciales y arco erizado
    """
    frames_dir = os.path.join(SALIDA, "demo_frames")
    os.makedirs(frames_dir, exist_ok=True)
    s.cycles.samples = 12
    s.render.resolution_x, s.render.resolution_y = 640, 360

    if not arm.animation_data:
        arm.animation_data_create()

    idx_out = 0
    # 1. Salto biomecánico (36 frames)
    arm.animation_data.action = bpy.data.actions["Saltar"]
    for f in range(1, 37):
        s.frame_set(f)
        cog_w = arm.matrix_world @ arm.pose.bones["cog"].head
        encuadrar(cam, (0.0, cog_w.y, max(0.20, cog_w.z)), (0.92, -0.38, 0.16), 1.25)
        idx_out += 1
        s.render.filepath = os.path.join(frames_dir, f"frame_{idx_out:04d}.png")
        bpy.ops.render.render(write_still=True)

    # 2. Caminata felina (28 frames)
    arm.animation_data.action = bpy.data.actions["Caminar"]
    for f in range(1, 29):
        s.frame_set(f)
        ang = math.radians(32 + f * 1.2)
        encuadrar(cam, (0.0, 0.02, 0.19), (math.sin(ang), -math.cos(ang), 0.22), 1.05)
        idx_out += 1
        s.render.filepath = os.path.join(frames_dir, f"frame_{idx_out:04d}.png")
        bpy.ops.render.render(write_still=True)

    # 3. Expresiones cabeza/orejas (32 frames muestreados de Expresiones_Cabeza)
    arm.animation_data.action = bpy.data.actions["Expresiones_Cabeza"]
    for f in range(1, 49, 2):
        s.frame_set(f)
        cab = arm.matrix_world @ arm.pose.bones["head"].head + Vector((0.0, -0.045, 0.004))
        encuadrar(cam, cab, (0.20, -0.98, 0.08), 0.36)
        idx_out += 1
        s.render.filepath = os.path.join(frames_dir, f"frame_{idx_out:04d}.png")
        bpy.ops.render.render(write_still=True)

    mp4 = os.path.join(SALIDA, "demo_gato.mp4")
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y",
        "-framerate", "24",
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        mp4,
    ], check=True)
    print(f"Video demo guardado en {mp4} ({idx_out} cuadros)")


def armar_hoja(salida_png, entradas):
    hoja_sh = os.path.join(RAIZ, "hoja.sh")
    subprocess.run([hoja_sh, salida_png, *entradas], check=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    hacer_video = "--video" in args

    bpy.ops.wm.open_mainfile(filepath=BLEND)
    s = bpy.context.scene
    arm = bpy.data.objects["Rig_Gato"]
    cam = configurar_estudio(s, ancho=640, alto=480, muestras=20)

    # Apagar deformación de pelo en viewport durante cálculos de pose (el render usa show_render=True)
    for o in bpy.data.objects:
        if o.type == "CURVES":
            for m in o.modifiers:
                m.show_viewport = False

    r_frentes = render_hoja_frentes(s, arm, cam)
    armar_hoja(os.path.join(SALIDA, "frentes_hoja.png"), r_frentes)
    print("Hoja de frentes lista.")

    r_poses = render_hoja_poses(s, arm, cam)
    armar_hoja(os.path.join(SALIDA, "poses_hoja.png"), r_poses)
    print("Hoja de poses lista.")

    r_mov = render_hoja_movimiento(s, arm, cam)
    armar_hoja(os.path.join(SALIDA, "movimiento_hoja.png"), r_mov)
    print("Hoja de movimiento/salto lista.")

    r_expr = render_hoja_expresiones(s, arm, cam)
    armar_hoja(os.path.join(SALIDA, "expresiones_hoja.png"), r_expr)
    print("Hoja de expresiones faciales lista.")

    r_mantos = render_hoja_mantos(s, arm, cam)
    armar_hoja(os.path.join(SALIDA, "mantos_hoja.png"), r_mantos)
    print("Hoja de mantos lista.")

    if hacer_video:
        render_video_demo(s, arm, cam)

    print("VALIDACION COMPLETA OK")


if __name__ == "__main__":
    main()
