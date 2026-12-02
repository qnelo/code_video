"""Suite integral de validación visual del modelo de Dragón Chino (`dragon_chino.blend`).

Carga directamente `dragon_chino.blend` (validando la apertura real del Asset empaquetado) y genera:
1. `render/frentes_hoja.png`: 6 vistas completas (3/4, perfil, frente, cola/espalda, arriba, cabeza).
2. `render/anatomia_detalle_hoja.png`: 6 close-ups (boca abierta 3/4 con dentadura completa, boca
   abierta frente, ojo + ceja + escamas, escamas imbricadas + placas ventrales, manito abierta,
   manito cerrando en garra prensil).
3. `render/poses_hoja.png`: 6 poses (reposo, vuelo serpentino, acecho con humo nasal, aliento de
   fuego completo, enroscado, cuello arriba).
4. `render/expresiones_hoja.png`: 6 expresiones y FX (alerta, parpadeo cerrado hermético, membrana
   nictitante, rugido fiero, carga de fuego con garganta brillante + humo nasal, llamarada primer plano).
5. `render/variantes_hoja.png`: 4 presets PBR (`IMPERIAL_ESMERALDA`, `OBSIDIANA_BRASA`,
   `CARMIN_IMPERIAL`, `AZUR_CELESTE`).
6. Opcional (`--video`): clip `render/demo_dragon.mp4` a 30 fps mostrando movimiento, expresiones,
   humo nasal y aliento de fuego.

Uso:
    blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/probar_dragon.py -- \
        [--solo frentes,detalles,poses,expresiones,variantes] [--video] [--muestras 24]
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

from modelos.dragon import anatomia as A  # noqa: E402
from modelos.dragon import materiales as M  # noqa: E402
from modelos.dragon import poses as P  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.join(CARPETA, "dragon_chino.blend")
SALIDA = os.path.join(CARPETA, "render")
os.makedirs(SALIDA, exist_ok=True)


def configurar_estudio(s, ancho=640, alto=480, muestras=24, penumbra=False):
    s.render.engine = "CYCLES"
    s.cycles.samples = muestras
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 4
    s.cycles.volume_bounces = 1
    s.cycles.volume_step_rate = 1.2
    s.render.resolution_x, s.render.resolution_y = ancho, alto
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"

    # Eliminar luces/cámaras previas si las hubiera
    for o in list(bpy.data.objects):
        if o.type in ("CAMERA", "LIGHT") and not o.name.startswith("Luz_"):
            bpy.data.objects.remove(o, do_unlink=True)
    if "Piso_Estudio" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["Piso_Estudio"], do_unlink=True)

    w = bpy.data.worlds.new("Estudio_Dragon")
    s.world = w
    if penumbra:
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.025, 0.032, 0.048, 1.0)
        w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.45
        escala_luz = 0.40
    else:
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.75
        escala_luz = 1.0

    luces = []
    for nombre, pos, rot, en, tam, col in [
        ("Key_Val",  ( 4.5, -5.8, 5.2), (math.radians(52), 0, math.radians(38)),  1800.0, 2.8, (1.0, 0.96, 0.90)),
        ("Fill_Val", (-4.8, -3.5, 3.2), (math.radians(62), 0, math.radians(-52)),  750.0, 4.0, (0.78, 0.88, 1.0)),
        ("Rim_Val",  ( 1.2,  6.2, 4.8), (math.radians(56), 0, math.radians(172)), 1600.0, 2.4, (0.95, 0.98, 1.0)),
        ("Rim2_Val", (-3.8,  2.5, 3.5), (math.radians(58), 0, math.radians(-125)), 950.0, 2.6, (1.0, 0.94, 0.86)),
    ]:
        ld = bpy.data.lights.new(nombre, "AREA")
        ld.energy, ld.size, ld.color = en * escala_luz, tam, col
        lo = bpy.data.objects.new(nombre, ld)
        s.collection.objects.link(lo)
        lo.location, lo.rotation_euler = pos, rot
        luces.append(lo)

    bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.6, 0.0))
    piso = bpy.context.object
    piso.name = "Piso_Estudio"
    mp = bpy.data.materials.new("Piso_Val")
    mp.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.15, 0.17, 1.0)
    mp.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.82
    piso.data.materials.append(mp)

    cam_d = bpy.data.cameras.new("Cam_Val")
    cam = bpy.data.objects.new("Cam_Val", cam_d)
    s.collection.objects.link(cam)
    s.camera = cam
    cam_d.lens = 55.0
    return cam, cam_d, luces


def set_modo_luz(s, luces, penumbra: bool):
    bg = s.world.node_tree.nodes["Background"]
    if penumbra:
        bg.inputs["Color"].default_value = (0.022, 0.028, 0.044, 1.0)
        bg.inputs["Strength"].default_value = 0.42
        mult = 0.36
    else:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
        bg.inputs["Strength"].default_value = 0.75
        mult = 1.0
    bases = (1800.0, 750.0, 1600.0, 950.0)
    for lo, base_e in zip(luces, bases):
        lo.data.energy = base_e * mult


def shot(s, arm, cam, cam_d, nombre, centro, direc, dist, lente=58.0, frame=15):
    arm.update_tag()
    s.frame_set(frame)
    bpy.context.view_layer.update()
    cam_d.lens = lente
    cam.location = Vector(centro) + Vector(direc).normalized() * dist
    cam.rotation_euler = (Vector(centro) - cam.location).to_track_quat("-Z", "Y").to_euler()
    ruta = os.path.join(SALIDA, f"{nombre}.png")
    s.render.filepath = ruta
    bpy.ops.render.render(write_still=True)
    return ruta


def _obtener_partes():
    return {
        "cuerpo": bpy.data.objects["Dragon_Cuerpo"],
        "cuernos": bpy.data.objects["Dragon_Cuernos"],
        "orejas": bpy.data.objects["Dragon_Orejas"],
        "bigotes": bpy.data.objects["Dragon_Bigotes"],
        "espinas": bpy.data.objects["Dragon_Espinas"],
        "dientes_sup": bpy.data.objects["Dragon_Dientes_Sup"],
        "dientes_inf": bpy.data.objects["Dragon_Dientes_Inf"],
        "lengua": bpy.data.objects["Dragon_Lengua"],
        "ojo_l": bpy.data.objects["Dragon_Ojo.L"],
        "ojo_r": bpy.data.objects["Dragon_Ojo.R"],
        "nict_l": bpy.data.objects["Dragon_Nictitante.L"],
        "nict_r": bpy.data.objects["Dragon_Nictitante.R"],
        "garras": bpy.data.objects["Dragon_Garras"],
    }


def render_frentes(s, arm, cam, cam_d, luces):
    set_modo_luz(s, luces, penumbra=False)
    arm.animation_data_clear()
    P.pose_reposo(arm, humo_sutil=0.35)
    cc = Vector((0.0, 0.45, 0.85))
    ch = Vector((0.0, -2.35, 1.62))
    rutas = [
        shot(s, arm, cam, cam_d, "frente_01_34",      cc, Vector((0.72, -0.68, 0.24)),  8.0, 48.0),
        shot(s, arm, cam, cam_d, "frente_02_perfil",  cc, Vector((1.00,  0.00, 0.08)),  9.2, 50.0),
        shot(s, arm, cam, cam_d, "frente_03_frente",  Vector((0.0, -1.9, 1.38)), Vector((0.0, -1.0, 0.08)), 3.1, 55.0),
        shot(s, arm, cam, cam_d, "frente_04_espalda", Vector((0.0,  1.2, 0.82)), Vector((-0.65, 0.72, 0.28)), 7.2, 48.0),
        shot(s, arm, cam, cam_d, "frente_05_arriba",  cc, Vector((0.12, -0.10, 1.00)), 10.2, 48.0),
        shot(s, arm, cam, cam_d, "frente_06_cabeza",  ch, Vector((0.64, -0.75, 0.14)),  1.52, 65.0),
    ]
    hoja = os.path.join(SALIDA, "frentes_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Guardada {hoja}")


def render_detalles(s, arm, cam, cam_d, luces):
    """6 close-ups de anatomía y detalle para comparar directo contra referencias imperiales."""
    set_modo_luz(s, luces, penumbra=False)
    arm.animation_data_clear()
    pb = arm.pose.bones
    rutas = []

    # 1 y 2. Boca abierta completa (48°) con 48 dientes, lengua bífida y garganta (3/4 y frente)
    P.reset_pose(arm)
    P.abrir_boca(arm, 48.0, snarl=0.88)
    pb["tongue_02"].rotation_euler.x = math.radians(14.0)
    pb["tongue_03"].rotation_euler.x = math.radians(-18.0)
    arm["brow_angry"] = 0.80
    arm["nostril_flare"] = 0.75
    arm["throat_glow"] = 0.35
    rutas.append(shot(s, arm, cam, cam_d, "det_01_boca_34",
                      Vector((0.0, -2.44, 1.48)), Vector((0.72, -0.68, 0.02)), 1.32, 68.0))
    rutas.append(shot(s, arm, cam, cam_d, "det_02_boca_frente",
                      Vector((0.0, -2.50, 1.46)), Vector((0.12, -0.99, -0.02)), 1.28, 68.0))

    # 3. Ojo reptiliano, pupila vertical, párpado, ceja ósea y cuerno
    P.reset_pose(arm)
    arm["pupil_dilation"] = 0.12
    rutas.append(shot(s, arm, cam, cam_d, "det_03_ojo_ceja",
                      Vector((0.10, -2.28, 1.65)), Vector((0.68, -0.72, 0.06)), 0.74, 80.0))

    # 4. Escamas imbricadas direccionales + placas ventrales + espinas dorsales del cuello/pecho
    rutas.append(shot(s, arm, cam, cam_d, "det_04_escamas_cuello",
                      Vector((0.0, -1.35, 1.15)), Vector((0.88, -0.45, 0.12)), 1.45, 72.0))

    # 5. Manito chiquitita imperial abierta (5 dedos + garras curvas)
    p_mano = A.BRAZO_L["palm"] + Vector((0.0, -0.02, 0.04))
    rutas.append(shot(s, arm, cam, cam_d, "det_05_manito_abierta",
                      p_mano, Vector((0.46, -0.68, 0.56)), 0.68, 68.0))

    # 6. Manito cerrando los 5 dedos en garra prensil (comparar contra ref_04_cixi_dragon.jpg!)
    arm["ik_arm_L"] = 0.0
    pb["upper_arm.L"].rotation_euler = (math.radians(42.0), 0.0, math.radians(-12.0))
    pb["forearm.L"].rotation_euler.x = math.radians(22.0)
    arm["grip_arm_L"] = 0.85
    arm.update_tag()
    bpy.context.view_layer.update()
    p_m2 = arm.matrix_world @ pb["hand.L"].tail
    rutas.append(shot(s, arm, cam, cam_d, "det_06_manito_garra",
                      p_m2, Vector((0.72, -0.66, 0.18)), 0.68, 68.0))

    hoja = os.path.join(SALIDA, "anatomia_detalle_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Guardada {hoja}")


def render_poses(s, arm, cam, cam_d, luces):
    arm.animation_data_clear()
    rutas = []

    set_modo_luz(s, luces, penumbra=False)
    P.pose_reposo(arm, humo_sutil=0.35)
    rutas.append(shot(s, arm, cam, cam_d, "pose_01_reposo",
                      Vector((0.0, 0.45, 0.85)), Vector((0.72, -0.68, 0.22)), 7.8, 48.0))

    P.pose_vuelo_serpentino(arm, fase=0.6)
    rutas.append(shot(s, arm, cam, cam_d, "pose_02_vuelo_serpentino",
                      Vector((0.0, 0.20, 1.40)), Vector((0.78, -0.60, 0.18)), 7.8, 48.0))

    set_modo_luz(s, luces, penumbra=True)
    P.pose_acecho_puerta(arm)
    rutas.append(shot(s, arm, cam, cam_d, "pose_03_acecho_humo",
                      Vector((0.0, -1.65, 0.95)), Vector((0.75, -0.64, 0.14)), 3.6, 52.0, frame=24))

    P.pose_aliento_fuego(arm, intensidad=1.0)
    arm.update_tag()
    s.frame_set(45)
    bpy.context.view_layer.update()
    pb_em = arm.pose.bones["mouth_fire_emitter"]
    p_em = arm.matrix_world @ pb_em.head
    dir_em = ((arm.matrix_world @ pb_em.tail) - p_em).normalized()
    rutas.append(shot(s, arm, cam, cam_d, "pose_04_aliento_fuego",
                      p_em + dir_em * 0.85, Vector((0.92, -0.36, 0.10)), 5.8, 44.0, frame=45))

    set_modo_luz(s, luces, penumbra=False)
    P.pose_enroscado(arm)
    arm.update_tag()
    bpy.context.view_layer.update()
    p_enr = arm.matrix_world @ arm.pose.bones["spine_04"].head
    rutas.append(shot(s, arm, cam, cam_d, "pose_05_enroscado",
                      p_enr + Vector((0.0, -0.35, 0.25)), Vector((0.68, -0.62, 0.55)), 6.2, 48.0))

    P.pose_cuello_arriba(arm)
    rutas.append(shot(s, arm, cam, cam_d, "pose_06_cuello_arriba",
                      Vector((0.0, -1.10, 1.60)), Vector((0.86, -0.48, 0.10)), 4.8, 50.0, frame=30))

    hoja = os.path.join(SALIDA, "poses_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Guardada {hoja}")


def render_expresiones(s, arm, cam, cam_d, luces):
    arm.animation_data_clear()
    pb = arm.pose.bones
    ch = Vector((0.0, -2.42, 1.56))
    rutas = []

    set_modo_luz(s, luces, penumbra=False)
    # 1. Alerta neutro (pupila afilada)
    P.reset_pose(arm)
    arm["pupil_dilation"] = 0.18
    rutas.append(shot(s, arm, cam, cam_d, "expr_01_alerta", ch, Vector((0.66, -0.74, 0.10)), 1.42, 68.0))

    # 2. Parpadeo cerrado 100 % hermético
    P.reset_pose(arm)
    arm["blink_L"] = 1.0
    arm["blink_R"] = 1.0
    rutas.append(shot(s, arm, cam, cam_d, "expr_02_parpadeo", ch, Vector((0.66, -0.74, 0.10)), 1.38, 70.0))

    # 3. Membrana nictitante reptiliana + mirada lateral
    P.reset_pose(arm)
    arm["nictitating_L"] = 0.85
    arm["nictitating_R"] = 0.85
    arm["brow_curious"] = 0.65
    rutas.append(shot(s, arm, cam, cam_d, "expr_03_nictitante",
                      Vector((0.08, -2.32, 1.62)), Vector((0.66, -0.74, 0.08)), 1.05, 75.0))

    # 4. Rugido fiero mostrando colmillos y lengua
    P.reset_pose(arm)
    P.abrir_boca(arm, 42.0, snarl=0.95)
    arm["brow_angry"] = 0.95
    arm["squint_L"] = 0.35
    arm["squint_R"] = 0.35
    arm["pupil_dilation"] = 0.08
    rutas.append(shot(s, arm, cam, cam_d, "expr_04_rugido", ch, Vector((0.66, -0.74, 0.04)), 1.40, 68.0))

    # 5. Carga de fuego en penumbra: garganta incandescente + humo denso por las narinas!
    set_modo_luz(s, luces, penumbra=True)
    P.reset_pose(arm)
    P.abrir_boca(arm, 24.0, snarl=0.70)
    arm["brow_angry"] = 0.85
    arm["nostril_flare"] = 1.0
    arm["throat_inflate"] = 1.0
    arm["throat_glow"] = 1.0
    arm["smoke_nostril_L"] = 1.0
    arm["smoke_nostril_R"] = 1.0
    rutas.append(shot(s, arm, cam, cam_d, "expr_05_humo_y_carga",
                      Vector((0.0, -2.62, 1.56)), Vector((0.72, -0.68, 0.08)), 1.85, 60.0, frame=26))

    # 6. Llamarada de fuego en primer plano (encuadre dinámico sobre mouth_fire_emitter!)
    P.pose_aliento_fuego(arm, intensidad=1.0)
    arm.update_tag()
    s.frame_set(48)
    bpy.context.view_layer.update()
    pb_em = arm.pose.bones["mouth_fire_emitter"]
    p_em = arm.matrix_world @ pb_em.head
    dir_em = ((arm.matrix_world @ pb_em.tail) - p_em).normalized()
    rutas.append(shot(s, arm, cam, cam_d, "expr_06_llamarada_closeup",
                      p_em + dir_em * 0.70, Vector((0.92, -0.38, 0.08)), 3.55, 48.0, frame=48))

    hoja = os.path.join(SALIDA, "expresiones_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Guardada {hoja}")


def render_variantes(s, arm, cam, cam_d, luces):
    set_modo_luz(s, luces, penumbra=False)
    arm.animation_data_clear()
    partes = _obtener_partes()
    melena = bpy.data.objects["Dragon_Melena"]
    P.pose_reposo(arm, humo_sutil=0.25)
    rutas = []
    for idx, preset in enumerate(("IMPERIAL_ESMERALDA", "OBSIDIANA_BRASA", "CARMIN_IMPERIAL", "AZUR_CELESTE"), 1):
        mats = M.aplicar_materiales(partes, arm, preset=preset)
        melena.data.materials.clear()
        melena.data.materials.append(mats["melena"])
        rutas.append(shot(s, arm, cam, cam_d, f"var_0{idx}_{preset.lower()}",
                          Vector((0.0, -1.75, 1.38)), Vector((0.72, -0.68, 0.14)), 2.95, 55.0))
    hoja = os.path.join(SALIDA, "variantes_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Guardada {hoja}")


def render_demo_video(s, arm, cam, cam_d, luces):
    """Renderiza clip demo MP4 (24 fps, 3,5 s: Aliento_De_Fuego + Ondulacion_Vuelo)."""
    dir_f = os.path.join(SALIDA, "demo_frames")
    os.makedirs(dir_f, exist_ok=True)
    for viejo in os.listdir(dir_f):
        if viejo.endswith(".png"):
            os.remove(os.path.join(dir_f, viejo))
    s.render.resolution_x, s.render.resolution_y = 640, 360
    s.cycles.samples = 10
    set_modo_luz(s, luces, penumbra=True)

    if not arm.animation_data:
        arm.animation_data_create()
    # Tramo 1 (48 cuadros = 2 s): Aliento_De_Fuego completo (muestreado cada ~1.85 cuadros de la acción de 90)
    arm.animation_data.action = bpy.data.actions["Aliento_De_Fuego"]
    idx_out = 1
    for i in range(48):
        f = 1 + int(round(i * 89.0 / 47.0))
        s.frame_set(f)
        bpy.context.view_layer.update()
        pb_em = arm.pose.bones["mouth_fire_emitter"]
        p_em = arm.matrix_world @ pb_em.head
        dir_em = ((arm.matrix_world @ pb_em.tail) - p_em).normalized()
        ang = math.radians(62.0 + 18.0 * (i / 47.0))
        centro = p_em + dir_em * 0.72
        cam_d.lens = 45.0
        cam.location = centro + Vector((math.sin(ang) * 5.2, -math.cos(ang) * 5.2, 0.45))
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(dir_f, f"f_{idx_out:04d}.png")
        bpy.ops.render.render(write_still=True)
        idx_out += 1

    # Tramo 2 (36 cuadros = 1,5 s): Ondulacion_Vuelo en estudio iluminado
    set_modo_luz(s, luces, penumbra=False)
    arm.animation_data.action = bpy.data.actions["Ondulacion_Vuelo"]
    for i in range(36):
        f = 1 + int(round(i * 59.0 / 35.0))
        s.frame_set(f)
        bpy.context.view_layer.update()
        ang = math.radians(44.0 + 24.0 * (i / 35.0))
        centro = Vector((0.0, 0.20, 1.35))
        cam_d.lens = 46.0
        cam.location = centro + Vector((math.sin(ang) * 7.8, -math.cos(ang) * 7.8, 1.35))
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        s.render.filepath = os.path.join(dir_f, f"f_{idx_out:04d}.png")
        bpy.ops.render.render(write_still=True)
        idx_out += 1

    mp4 = os.path.join(SALIDA, "demo_dragon.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-framerate", "24",
        "-i", os.path.join(dir_f, "f_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", mp4,
    ], check=True)
    print(f"Video demo guardado en {mp4}")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    solo = None
    hacer_video = "--video" in args
    muestras = 22
    i = 0
    while i < len(args):
        if args[i] == "--solo" and i + 1 < len(args):
            solo = set(args[i + 1].split(","))
            i += 2
        elif args[i] == "--muestras" and i + 1 < len(args):
            muestras = int(args[i + 1])
            i += 2
        else:
            i += 1

    bpy.ops.wm.open_mainfile(filepath=BLEND)
    s = bpy.context.scene
    arm = bpy.data.objects["Rig_Dragon"]
    cam, cam_d, luces = configurar_estudio(s, muestras=muestras)

    if solo is None or "frentes" in solo:
        render_frentes(s, arm, cam, cam_d, luces)
    if solo is None or "detalles" in solo:
        render_detalles(s, arm, cam, cam_d, luces)
    if solo is None or "poses" in solo:
        render_poses(s, arm, cam, cam_d, luces)
    if solo is None or "expresiones" in solo:
        render_expresiones(s, arm, cam, cam_d, luces)
    if solo is None or "variantes" in solo:
        render_variantes(s, arm, cam, cam_d, luces)
    if hacer_video:
        render_demo_video(s, arm, cam, cam_d, luces)


if __name__ == "__main__":
    main()
