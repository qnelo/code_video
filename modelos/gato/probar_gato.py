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
4. Opcional (`--video`): clip MP4 a 30 fps (salto, caminata y galope avanzando, expresiones).

Uso:
    blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_gato.py -- \
        [--video] [--solo frentes,poses,movimiento,expresiones,mantos]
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
        "dientes_inf": bpy.data.objects["Dientes_Inf"],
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
    """9 poses clave del gato (la última es el sentado de perfil)."""
    arm.animation_data_clear()
    shots = [
        ("01_esfinge",       lambda: P.pose_esfinge(arm, lado=1, dormido=False),
         (0.0, -0.04, 0.08), (0.80, -0.55, 0.28), 0.95),
        ("02_sentado",       lambda: P.pose_sentado(arm, lado=1),
         (0.0,  0.00, 0.19), (1.00, -0.15, 0.12), 1.00),
        ("03_acecho",        lambda: P.pose_acecho(arm),
         (0.0, -0.04, 0.12), (0.86, -0.50, 0.20), 1.10),
        ("04_arco_erizado",  lambda: P.pose_arco_erizado(arm),
         (0.0,  0.02, 0.22), (0.90, -0.42, 0.14), 1.08),
        ("05_estiramiento",  lambda: P.pose_estiramiento(arm),
         (0.0, -0.02, 0.18), (0.92, -0.38, 0.18), 1.12),
        ("06_rampante",      lambda: P.pose_rampante(arm),
         (0.0,  0.02, 0.28), (0.78, -0.62, 0.18), 1.25),
        ("07_enroscado",     lambda: P.pose_enroscado(arm, lado=1),
         (0.0,  0.00, 0.08), (0.55, -0.55, 0.62), 0.95),
        ("08_echado_lado",   lambda: P.pose_echado_lado(arm, lado=1),
         (-0.02, 0.02, 0.06), (0.30, -0.45, 0.85), 1.05),
        ("09_sentado_frente", lambda: P.pose_sentado(arm, lado=1),
         (0.0, -0.06, 0.18), (0.25, -0.97, 0.12), 0.95),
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

    # Salto (48 cuadros): agachado (14), empuje (19), vuelo en la cima (29) y aterrizaje (40)
    arm.animation_data.action = bpy.data.actions["Saltar"]
    salto_shots = [
        ("01_salto_agachado",   14, (0.0,  0.00, 0.16), (0.95, -0.30, 0.16), 1.15),
        ("02_salto_empuje",     19, (0.0, -0.08, 0.24), (0.95, -0.30, 0.14), 1.20),
        ("03_salto_vuelo",      29, (0.0, -0.35, 0.40), (0.95, -0.30, 0.10), 1.35),
        ("04_salto_aterrizaje", 40, (0.0, -0.62, 0.16), (0.95, -0.30, 0.18), 1.15),
    ]
    for nombre, f, centro, dir_, dist in salto_shots:
        s.frame_set(f)
        encuadrar(cam, centro, dir_, dist)
        ruta = os.path.join(SALIDA, f"mov_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)

    # Galope (10 cuadros): vuelo extendido (5) y patas recogidas bajo el vientre (1)
    arm.animation_data.action = bpy.data.actions["Correr"]
    for nombre, f in (("05_galope_recogido", 1), ("06_galope_extendido", 5)):
        s.frame_set(f)
        encuadrar(cam, (0.0, 0.0, 0.20), (0.96, -0.26, 0.14), 1.20)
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
    """Clip MP4 a 30 fps: salto completo, caminata y galope avanzando a su velocidad real (el pie
    apoyado no debe patinar) y expresiones de cabeza y orejas."""
    frames_dir = os.path.join(SALIDA, "demo_frames")
    os.makedirs(frames_dir, exist_ok=True)
    for viejo in os.listdir(frames_dir):
        os.remove(os.path.join(frames_dir, viejo))
    s.cycles.samples = 12
    s.render.resolution_x, s.render.resolution_y = 640, 360
    if not arm.animation_data:
        arm.animation_data_create()
    n = 0

    def cuadro(centro, direccion, dist):
        nonlocal n
        encuadrar(cam, centro, direccion, dist)
        n += 1
        s.render.filepath = os.path.join(frames_dir, f"frame_{n:04d}.png")
        bpy.ops.render.render(write_still=True)

    # 1. Salto completo
    arm.animation_data.action = bpy.data.actions["Saltar"]
    for f in range(1, 49):
        s.frame_set(f)
        cog_w = arm.matrix_world @ arm.pose.bones["cog"].head
        cuadro((0.0, cog_w.y, max(0.20, cog_w.z)), (0.92, -0.38, 0.16), 1.30)

    # 2. Caminata y 3. galope: dos ciclos cada uno, el armature avanza a la velocidad de la acción
    for nombre, dist in (("Caminar", 1.10), ("Correr", 1.40)):
        act = bpy.data.actions[nombre]
        arm.animation_data.action = act
        ciclo, v = int(act["ciclo_cuadros"]), float(act["velocidad_mps"])
        for i in range(2 * ciclo):
            s.frame_set(1 + i % ciclo)
            arm.location.y = -v * i / 30.0
            bpy.context.view_layer.update()
            cuadro((0.0, arm.location.y, 0.19), (0.95, -0.22, 0.18), dist)
        arm.location.y = 0.0

    # 4. Expresiones de cabeza y orejas
    arm.animation_data.action = bpy.data.actions["Expresiones_Cabeza"]
    for f in range(1, 49, 2):
        s.frame_set(f)
        cab = arm.matrix_world @ arm.pose.bones["head"].head + Vector((0.0, -0.045, 0.004))
        cuadro(cab, (0.20, -0.98, 0.08), 0.36)

    mp4 = os.path.join(SALIDA, "demo_gato.mp4")
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y",
        "-framerate", "30",  # las acciones están hechas a 30 fps
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        mp4,
    ], check=True)
    print(f"Video demo guardado en {mp4} ({n} cuadros)")


def revisar_estiramiento(arm, limite: float = 0.10) -> float:
    """Mide cuánto se estira la arista más estirada del cuerpo, respecto del reposo, en cada pose y
    en los cuadros de las acciones. Un peso mal asignado (vientre que sigue a una pata, talón pesado
    a la columna) estira aristas 10-25 cm; las axilas e ingles normales, menos de ~9 cm."""
    cuerpo = bpy.data.objects["Gato_Cuerpo"]
    subd = cuerpo.modifiers["Subdivision"]
    subd.show_viewport = False  # índices de la malla base
    base = cuerpo.data
    aristas = [(e.vertices[0], e.vertices[1], (base.vertices[e.vertices[0]].co - base.vertices[e.vertices[1]].co).length)
               for e in base.edges]

    def peor(nombre):
        deps = bpy.context.evaluated_depsgraph_get()
        ev = cuerpo.evaluated_get(deps)
        me = ev.to_mesh()
        d = max((me.vertices[a].co - me.vertices[b].co).length - l0 for a, b, l0 in aristas)
        ev.to_mesh_clear()
        print(f"Estiramiento máx. {nombre:24s} {d * 100:5.1f} cm")
        return d

    maximo = 0.0
    arm.animation_data_clear()
    for nombre in ("pose_sentado", "pose_esfinge", "pose_enroscado", "pose_echado_lado", "pose_acecho",
                   "pose_arco_erizado", "pose_estiramiento", "pose_rampante"):
        getattr(P, nombre)(arm)
        maximo = max(maximo, peor(nombre))
    arm.animation_data_create()
    for accion, cuadros in (("Caminar", range(1, 25, 4)), ("Correr", range(1, 11, 2)), ("Saltar", range(4, 49, 6))):
        arm.animation_data.action = bpy.data.actions[accion]
        for f in cuadros:
            bpy.context.scene.frame_set(f)
            maximo = max(maximo, peor(f"{accion}@{f}"))
    arm.animation_data_clear()
    P.pose_reposo(arm)
    subd.show_viewport = True
    assert maximo < limite, f"Hay aristas estiradas {maximo * 100:.1f} cm: revisar pesos ({limite * 100:.0f} cm máx.)"
    return maximo


def armar_hoja(salida_png, entradas):
    hoja_sh = os.path.join(RAIZ, "hoja.sh")
    subprocess.run([hoja_sh, salida_png, *entradas], check=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    hacer_video = "--video" in args
    solo = args[args.index("--solo") + 1].split(",") if "--solo" in args else None

    def toca(hoja):
        return solo is None or hoja in solo

    bpy.ops.wm.open_mainfile(filepath=BLEND)
    s = bpy.context.scene
    arm = bpy.data.objects["Rig_Gato"]
    cam = configurar_estudio(s, ancho=640, alto=480, muestras=20)

    # Apagar deformación de pelo en viewport durante cálculos de pose (el render usa show_render=True)
    for o in bpy.data.objects:
        if o.type == "CURVES":
            for m in o.modifiers:
                m.show_viewport = False

    revisar_estiramiento(arm)

    if toca("frentes"):
        r_frentes = render_hoja_frentes(s, arm, cam)
        armar_hoja(os.path.join(SALIDA, "frentes_hoja.png"), r_frentes)
        print("Hoja de frentes lista.")

    if toca("poses"):
        r_poses = render_hoja_poses(s, arm, cam)
        armar_hoja(os.path.join(SALIDA, "poses_hoja.png"), r_poses)
        print("Hoja de poses lista.")

    if toca("movimiento"):
        r_mov = render_hoja_movimiento(s, arm, cam)
        armar_hoja(os.path.join(SALIDA, "movimiento_hoja.png"), r_mov)
        print("Hoja de movimiento/salto lista.")

    if toca("expresiones"):
        r_expr = render_hoja_expresiones(s, arm, cam)
        armar_hoja(os.path.join(SALIDA, "expresiones_hoja.png"), r_expr)
        print("Hoja de expresiones faciales lista.")

    if toca("mantos"):
        r_mantos = render_hoja_mantos(s, arm, cam)
        armar_hoja(os.path.join(SALIDA, "mantos_hoja.png"), r_mantos)
        print("Hoja de mantos lista.")

    if hacer_video:
        render_video_demo(s, arm, cam)

    print("VALIDACION COMPLETA OK")


if __name__ == "__main__":
    main()
