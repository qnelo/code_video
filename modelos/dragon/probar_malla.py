"""Prueba rápida de la malla base del Dragón Chino (sin rig ni shaders finales).

Verifica métricas anatómicas (falla si alguna sale de rango) y renderiza una hoja de contacto
`render/malla_hoja.png` con 6 vistas:
1. Perfil completo
2. Tres cuartos cuerpo completo
3. Frente
4. Arriba (silueta serpentina y manitos)
5. Primer plano de cabeza (cuernos, arcos superciliares, narinas, bigotes, ojos)
6. Primer plano de manito delantera izquierda (5 dedos imperiales + garras)

Uso:
    blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/probar_malla.py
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
from modelos.dragon.malla import construir_mallas  # noqa: E402
from modelos.dragon.rig import construir_rig  # noqa: E402
from modelos.dragon.pesos import aplicar_pesos_y_shapekeys  # noqa: E402

CARPETA = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(CARPETA, "render")
os.makedirs(SALIDA, exist_ok=True)


def verificar_metricas(partes: dict):
    m = A.resumen_metricas()
    print("=== MÉTRICAS ANATÓMICAS DEL DRAGÓN CHINO ===")
    for k, v in m.items():
        print(f"  {k}: {v:.4f}")
    assert 0.65 <= m["largo_cabeza_m"] <= 0.85, f"Cabeza fuera de rango: {m['largo_cabeza_m']}"
    assert 1.25 <= m["largo_cuello_m"] <= 1.80, f"Cuello fuera de rango: {m['largo_cuello_m']}"
    assert 2.00 <= m["largo_tronco_m"] <= 2.80, f"Tronco fuera de rango: {m['largo_tronco_m']}"
    assert 2.80 <= m["largo_cola_m"] <= 3.60, f"Cola fuera de rango: {m['largo_cola_m']}"
    assert 0.08 <= m["ratio_brazo_cuerpo"] <= 0.14, f"Manito demasiado grande o chica: {m['ratio_brazo_cuerpo']}"

    cuerpo = partes["cuerpo"]
    n_v = len(cuerpo.data.vertices)
    n_p = len(cuerpo.data.polygons)
    print(f"  Dragon_Cuerpo: {n_v} vértices, {n_p} caras (pre-Subsurf vivo)")
    assert n_v > 2000, f"Malla demasiado pobre: {n_v} vértices"
    # Verificar apoyo en suelo
    min_z = min(v.co.z for v in cuerpo.data.vertices)
    assert min_z >= -0.005, f"Malla hundida bajo Z=0: min_z={min_z}"
    print("  OK: todas las métricas dentro de rango.")


def _material_arcilla(nombre, color, rug=0.55):
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rug
    return m


def render_hoja_malla(partes: dict, solo_rig: bool = False):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 14
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 3
    s.render.resolution_x, s.render.resolution_y = 640, 480
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"

    w = bpy.data.worlds.new("Estudio_Malla")
    s.world = w
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.28, 0.30, 0.34, 1.0)
    w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.85

    # Materiales arcilla diferenciados por región para inspección clara
    m_cuerpo = _material_arcilla("Arcilla_Cuerpo", (0.26, 0.44, 0.34), 0.45)
    m_vientre = _material_arcilla("Arcilla_Vientre", (0.72, 0.60, 0.36), 0.50)
    m_narina = _material_arcilla("Arcilla_Narina", (0.04, 0.04, 0.04), 0.80)
    m_boca = _material_arcilla("Arcilla_Boca", (0.50, 0.14, 0.14), 0.30)
    m_garg = _material_arcilla("Arcilla_Garganta", (0.75, 0.25, 0.06), 0.35)
    m_parp = _material_arcilla("Arcilla_Parpado", (0.14, 0.24, 0.18), 0.40)
    m_cuerno = _material_arcilla("Arcilla_Cuerno", (0.62, 0.56, 0.45), 0.38)
    m_diente = _material_arcilla("Arcilla_Diente", (0.90, 0.86, 0.74), 0.22)
    m_ojo = _material_arcilla("Arcilla_Ojo", (0.85, 0.55, 0.08), 0.08)
    m_garra = _material_arcilla("Arcilla_Garra", (0.12, 0.10, 0.09), 0.28)
    m_espina = _material_arcilla("Arcilla_Espina", (0.45, 0.35, 0.22), 0.40)
    m_bigote = _material_arcilla("Arcilla_Bigote", (0.78, 0.72, 0.58), 0.40)

    cuerpo = partes["cuerpo"]
    for idx, mat in enumerate((m_cuerpo, m_vientre, m_narina, m_boca, m_garg, m_parp)):
        cuerpo.data.materials[idx] = mat
    partes["cuernos"].data.materials.append(m_cuerno)
    partes["orejas"].data.materials.append(m_cuerpo)
    partes["bigotes"].data.materials.append(m_bigote)
    partes["espinas"].data.materials.append(m_espina)
    partes["dientes_sup"].data.materials.append(m_diente)
    partes["dientes_inf"].data.materials.append(m_diente)
    partes["lengua"].data.materials.append(m_boca)
    partes["ojo_l"].data.materials.append(m_ojo)
    partes["ojo_r"].data.materials.append(m_ojo)
    partes["nict_l"].hide_render = True
    partes["nict_r"].hide_render = True
    partes["garras"].data.materials.append(m_garra)

    # Piso de referencia
    bpy.ops.mesh.primitive_plane_add(size=20.0, location=(0.0, 0.6, 0.0))
    piso = bpy.context.object
    piso.data.materials.append(_material_arcilla("Piso", (0.20, 0.21, 0.24), 0.85))

    # Luces de estudio
    for nombre, pos, rot, en, tam in [
        ("Key",  ( 4.5, -5.5, 5.5), (math.radians(50), 0, math.radians(38)),  1400.0, 3.0),
        ("Fill", (-4.8, -3.0, 3.5), (math.radians(60), 0, math.radians(-52)),  650.0, 4.0),
        ("Rim",  ( 1.5,  6.5, 4.8), (math.radians(55), 0, math.radians(170)), 1100.0, 2.5),
    ]:
        ld = bpy.data.lights.new(nombre, "AREA")
        ld.energy, ld.size = en, tam
        lo = bpy.data.objects.new(nombre, ld)
        s.collection.objects.link(lo)
        lo.location, lo.rotation_euler = pos, rot

    cam_d = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_d)
    s.collection.objects.link(cam)
    s.camera = cam

    c_cuerpo = Vector((0.0, 0.55, 0.85))
    c_cabeza = Vector((0.0, -2.35, 1.62))
    c_manito = A.BRAZO_L["palm"] + Vector((0.0, -0.02, 0.06))

    vistas = [
        ("malla_01_perfil",  c_cuerpo, Vector((1.0,  0.0, 0.06)),  9.4, 50.0),
        ("malla_02_34",      c_cuerpo, Vector((0.72, -0.68, 0.26)), 8.2, 48.0),
        ("malla_03_frente",  Vector((0.0, -1.9, 1.35)), Vector((0.0, -1.0, 0.08)), 3.2, 55.0),
        ("malla_04_arriba",  c_cuerpo, Vector((0.08, -0.10, 1.0)), 10.2, 48.0),
        ("malla_05_cabeza",  c_cabeza, Vector((0.66, -0.74, 0.14)), 1.55, 65.0),
        ("malla_06_manito",  c_manito, Vector((0.42, -0.65, 0.62)), 0.72, 65.0),
    ]
    if not solo_rig:
        rutas = []
        for nombre, centro, direc, dist, lente in vistas:
            cam_d.lens = lente
            cam.location = centro + direc.normalized() * dist
            cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
            ruta = os.path.join(SALIDA, f"{nombre}.png")
            s.render.filepath = ruta
            bpy.ops.render.render(write_still=True)
            rutas.append(ruta)

        hoja = os.path.join(SALIDA, "malla_hoja.png")
        subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
        print(f"Hoja de malla guardada en {hoja}")
    return cam, cam_d


def render_hoja_rig(partes: dict, arm, cam, cam_d):
    """Prueba las deformaciones clave del rig: boca abierta + dentadura, parpadeo, cuello arriba/abajo y puño."""
    s = bpy.context.scene
    pb = arm.pose.bones

    def _reset():
        for b in pb:
            b.location = (0, 0, 0)
            b.rotation_euler = (0, 0, 0)
            b.scale = (1, 1, 1)
        for k in ("blink_L", "blink_R", "squint_L", "squint_R", "wide_eyes", "brow_angry",
                  "brow_curious", "snarl_roar", "nostril_flare", "throat_inflate",
                  "grip_arm_L", "grip_arm_R", "grip_leg_L", "grip_leg_R", "head_ik_influence"):
            arm[k] = 0.0
        arm.update_tag()
        bpy.context.view_layer.update()

    def _shot(nombre, centro, direc, dist, lente=65.0):
        arm.update_tag()
        s.frame_set(1)
        bpy.context.view_layer.update()
        cam_d.lens = lente
        cam.location = centro + direc.normalized() * dist
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        ruta = os.path.join(SALIDA, f"{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        return ruta

    rutas = []
    c_cab = Vector((0.0, -2.42, 1.58))

    # 1. Boca abierta 46° (-X abre!) + snarl_roar + dentadura completa (3/4 para comparar con ref_04 y ref_05!)
    _reset()
    pb["jaw"].rotation_euler.x = math.radians(-46.0)
    pb["tongue_02"].rotation_euler.x = math.radians(14.0)
    pb["tongue_03"].rotation_euler.x = math.radians(-18.0)
    arm["snarl_roar"] = 0.85
    arm["brow_angry"] = 0.85
    arm["nostril_flare"] = 0.80
    rutas.append(_shot("rig_01_boca_abierta_34", Vector((0.0, -2.42, 1.48)), Vector((0.72, -0.68, 0.02)), 1.42, 68.0))

    # 2. Boca abierta de frente (ver ambas arcadas completas, colmillos, lengua y narinas!)
    rutas.append(_shot("rig_02_boca_frente", Vector((0.0, -2.50, 1.46)), Vector((0.12, -0.99, -0.02)), 1.35, 68.0))

    # 3. Parpadeo completo cerrado (verificar 0 penetración de córnea!)
    _reset()
    arm["blink_L"] = 1.0
    arm["blink_R"] = 1.0
    rutas.append(_shot("rig_03_parpadeo_cerrado", Vector((0.06, -2.35, 1.62)), Vector((0.68, -0.72, 0.12)), 1.35, 70.0))

    # 4. Cuello mirando hacia ARRIBA (+X sube el cuello hacia el cielo!)
    _reset()
    for i, ang in enumerate((10, 12, 12, 10, 8, 6, 4), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
    pb["head"].rotation_euler.x = math.radians(14.0)
    pb["jaw"].rotation_euler.x = math.radians(-38.0)
    arm["throat_inflate"] = 0.85
    rutas.append(_shot("rig_04_cuello_arriba", Vector((0.0, -1.05, 1.55)), Vector((0.88, -0.45, 0.12)), 4.6, 50.0))

    # 5. Cuello bajando hacia ABAJO (-X baja el cuello hacia el suelo!)
    _reset()
    for i, ang in enumerate((-8, -10, -12, -12, -8, -4, 0), start=1):
        pb[f"neck_{i:02d}"].rotation_euler.x = math.radians(ang)
    pb["head"].rotation_euler.x = math.radians(24.0)
    rutas.append(_shot("rig_05_cuello_abajo", Vector((0.0, -1.65, 0.82)), Vector((0.85, -0.52, 0.14)), 4.4, 50.0))

    # 6. Manito cerrando los 5 dedos hacia la palma (`grip_arm_L = 0.85`)
    _reset()
    arm["ik_arm_L"] = 0.0
    pb["upper_arm.L"].rotation_euler.x = math.radians(42.0)
    pb["forearm.L"].rotation_euler.x = math.radians(22.0)
    arm["grip_arm_L"] = 0.85
    arm.update_tag()
    bpy.context.view_layer.update()
    p_mano = arm.matrix_world @ pb["hand.L"].tail
    rutas.append(_shot("rig_06_manito_garra", p_mano, Vector((0.70, -0.68, 0.18)), 0.72, 65.0))

    hoja = os.path.join(SALIDA, "rig_hoja.png")
    subprocess.run([os.path.join(RAIZ, "hoja.sh"), hoja, *rutas], check=True)
    print(f"Hoja de rig guardada en {hoja} | huesos={len(arm.data.bones)}")


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    probar_rig = "--rig" in args or "--solo-rig" in args
    solo_rig = "--solo-rig" in args
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    col = bpy.data.collections.new("Dragon_Prueba")
    bpy.context.scene.collection.children.link(col)
    partes = construir_mallas(col)
    verificar_metricas(partes)
    cam, cam_d = render_hoja_malla(partes, solo_rig=solo_rig)
    if probar_rig:
        arm = construir_rig(col, partes)
        aplicar_pesos_y_shapekeys(partes, arm)
        render_hoja_rig(partes, arm, cam, cam_d)


if __name__ == "__main__":
    main()
