"""Harness de validación numérica y visual por fases para `modelos/gato_anatomico/`.

Renderiza por defecto en modo `--playblast` rápido (Matcap direccional sobre `Emission` en Cycles
CPU, 0 rebotes, 4 muestras, sin `libEGL`), generando 6 vistas ortográficas y una hoja de contacto
3x2 lista para revisión humana en cada Gate.

Uso:
    blender -b --factory-startup --python-exit-code 1 \
        --python modelos/gato_anatomico/probar_capas.py -- --fase 0
"""
from __future__ import annotations

import argparse
import math
import os
import shutil
import subprocess
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
RENDER_DIR = os.path.join(AQUI, "render")
REVISIONES_DIR = os.path.join(AQUI, "revisiones")
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from modelos.gato_anatomico import anatomia as A  # noqa: E402
from modelos.gato_anatomico import esqueleto as E  # noqa: E402
from modelos.gato_anatomico import musculos as M  # noqa: E402
from modelos.gato_anatomico import poses_esqueleto as P  # noqa: E402
from modelos.gato_anatomico import rig_esqueleto as R  # noqa: E402


# ================================================================================================
# UTILIDADES DE ESCENA Y PLAYBLAST MATCAP (HEADLESS SIN libEGL, BLENDER 5.x)
# ================================================================================================
def limpiar_escena():
    """Deja una escena limpia en metros, sin cubo/cámara/luz de fábrica."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0
    return s


def material_matcap(nombre: str, color_rgb: tuple[float, float, float],
                    especular: float = 0.25, fresnel: float = 0.18) -> bpy.types.Material:
    """Material Matcap rápido sobre `Emission` (Cycles 0 rebotes, nítido y sin ruido)."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 1.0

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    # Luz clave direccional superior-frontal-lateral en espacio mundo
    luz_dir = Vector((0.42, -0.58, 0.70)).normalized()
    dot_key = nt.nodes.new("ShaderNodeVectorMath")
    dot_key.operation = "DOT_PRODUCT"
    dot_key.inputs[1].default_value = tuple(luz_dir)

    map_key = nt.nodes.new("ShaderNodeMapRange")
    map_key.inputs["From Min"].default_value = -1.0
    map_key.inputs["From Max"].default_value = 1.0
    map_key.inputs["To Min"].default_value = 0.28
    map_key.inputs["To Max"].default_value = 1.05

    # Rim / Fresnel suave para leer siluetas y curvaturas
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35

    mul_rim = nt.nodes.new("ShaderNodeMath")
    mul_rim.operation = "MULTIPLY"
    mul_rim.inputs[1].default_value = fresnel

    # Brillo especular falso (dot^8) para leer aristas óseas
    clamp_spec = nt.nodes.new("ShaderNodeMath")
    clamp_spec.operation = "MAXIMUM"
    clamp_spec.inputs[1].default_value = 0.0

    pow_spec = nt.nodes.new("ShaderNodeMath")
    pow_spec.operation = "POWER"
    pow_spec.inputs[1].default_value = 8.0

    mul_spec = nt.nodes.new("ShaderNodeMath")
    mul_spec.operation = "MULTIPLY"
    mul_spec.inputs[1].default_value = especular

    add_light = nt.nodes.new("ShaderNodeMath")
    add_light.operation = "ADD"

    add_total = nt.nodes.new("ShaderNodeMath")
    add_total.operation = "ADD"

    base_col = nt.nodes.new("ShaderNodeRGB")
    base_col.outputs[0].default_value = (*color_rgb, 1.0)

    mix_shade = nt.nodes.new("ShaderNodeVectorMath")
    mix_shade.operation = "SCALE"

    nt.links.new(geom.outputs["Normal"], dot_key.inputs[0])
    nt.links.new(dot_key.outputs["Value"], map_key.inputs["Value"])
    nt.links.new(dot_key.outputs["Value"], clamp_spec.inputs[0])
    nt.links.new(clamp_spec.outputs["Value"], pow_spec.inputs[0])
    nt.links.new(pow_spec.outputs["Value"], mul_spec.inputs[0])
    nt.links.new(lw.outputs["Facing"], mul_rim.inputs[0])

    nt.links.new(map_key.outputs["Result"], add_light.inputs[0])
    nt.links.new(mul_rim.outputs["Value"], add_light.inputs[1])
    nt.links.new(add_light.outputs["Value"], add_total.inputs[0])
    nt.links.new(mul_spec.outputs["Value"], add_total.inputs[1])

    nt.links.new(base_col.outputs["Color"], mix_shade.inputs[0])
    nt.links.new(add_total.outputs["Value"], mix_shade.inputs["Scale"])
    nt.links.new(mix_shade.outputs["Vector"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


def material_musculo_fibras(nombre: str = "Mat_Musculo") -> bpy.types.Material:
    """Matcap de músculo rojo carmesí con estrías de fibras orientadas a lo largo de UV.V."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 1.0

    # Iluminación Matcap idéntica para cohesión visual con huesos
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    luz_dir = Vector((0.42, -0.58, 0.70)).normalized()
    dot_key = nt.nodes.new("ShaderNodeVectorMath")
    dot_key.operation = "DOT_PRODUCT"
    dot_key.inputs[1].default_value = tuple(luz_dir)

    map_key = nt.nodes.new("ShaderNodeMapRange")
    map_key.inputs["From Min"].default_value = -1.0
    map_key.inputs["From Max"].default_value = 1.0
    map_key.inputs["To Min"].default_value = 0.25
    map_key.inputs["To Max"].default_value = 1.05

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mul_rim = nt.nodes.new("ShaderNodeMath")
    mul_rim.operation = "MULTIPLY"
    mul_rim.inputs[1].default_value = 0.22

    clamp_spec = nt.nodes.new("ShaderNodeMath")
    clamp_spec.operation = "MAXIMUM"
    clamp_spec.inputs[1].default_value = 0.0
    pow_spec = nt.nodes.new("ShaderNodeMath")
    pow_spec.operation = "POWER"
    pow_spec.inputs[1].default_value = 10.0
    mul_spec = nt.nodes.new("ShaderNodeMath")
    mul_spec.operation = "MULTIPLY"
    mul_spec.inputs[1].default_value = 0.28

    add_l = nt.nodes.new("ShaderNodeMath")
    add_l.operation = "ADD"
    add_tot = nt.nodes.new("ShaderNodeMath")
    add_tot.operation = "ADD"

    # Estrías longitudinales de fibras musculares usando UV (bandas paralelas a V)
    uv = nt.nodes.new("ShaderNodeTexCoord")
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 18.0
    wave.inputs["Distortion"].default_value = 2.2
    wave.inputs["Detail"].default_value = 3.0

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.inputs["A"].default_value = (0.48, 0.10, 0.09, 1.0)  # surco de fibra oscuro
    mix_col.inputs["B"].default_value = (0.76, 0.22, 0.19, 1.0)  # haz muscular rojo vivo

    scale_sh = nt.nodes.new("ShaderNodeVectorMath")
    scale_sh.operation = "SCALE"

    nt.links.new(geom.outputs["Normal"], dot_key.inputs[0])
    nt.links.new(dot_key.outputs["Value"], map_key.inputs["Value"])
    nt.links.new(dot_key.outputs["Value"], clamp_spec.inputs[0])
    nt.links.new(clamp_spec.outputs["Value"], pow_spec.inputs[0])
    nt.links.new(pow_spec.outputs["Value"], mul_spec.inputs[0])
    nt.links.new(lw.outputs["Facing"], mul_rim.inputs[0])
    nt.links.new(map_key.outputs["Result"], add_l.inputs[0])
    nt.links.new(mul_rim.outputs["Value"], add_l.inputs[1])
    nt.links.new(add_l.outputs["Value"], add_tot.inputs[0])
    nt.links.new(mul_spec.outputs["Value"], add_tot.inputs[1])

    nt.links.new(uv.outputs["UV"], wave.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], mix_col.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], scale_sh.inputs[0])
    nt.links.new(add_tot.outputs["Value"], scale_sh.inputs["Scale"])
    nt.links.new(scale_sh.outputs["Vector"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


def configurar_playblast(s: bpy.types.Scene, ancho: int = 800, alto: int = 450, muestras: int = 4):
    """Configura Cycles CPU ultra-rápido con 0 rebotes para playblast headless."""
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = muestras
    s.cycles.use_adaptive_sampling = False
    s.cycles.max_bounces = 0
    s.cycles.diffuse_bounces = 0
    s.cycles.glossy_bounces = 0
    s.cycles.transmission_bounces = 0
    s.cycles.volume_bounces = 0
    s.cycles.transparent_max_bounces = 2
    s.cycles.use_denoising = False

    s.render.resolution_x = ancho
    s.render.resolution_y = alto
    s.render.resolution_percentage = 100
    s.render.use_compositing = False
    s.compositing_node_group = None
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"

    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.view_settings.exposure = 0.0

    if s.world is None:
        s.world = bpy.data.worlds.new("Fondo_Estudio")
    s.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
    s.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0


def agregar_piso_grilla(coleccion: bpy.types.Collection):
    """Piso de referencia en Z = 0 con cuadrícula cada 5 cm para leer proporciones reales."""
    mat_piso = material_matcap("Mat_Piso", (0.20, 0.22, 0.25), especular=0.05, fresnel=0.04)
    mat_linea = material_matcap("Mat_Grilla", (0.34, 0.37, 0.42), especular=0.0, fresnel=0.0)
    mat_eje = material_matcap("Mat_Eje", (0.52, 0.56, 0.62), especular=0.0, fresnel=0.0)

    # Plano del suelo ligeramente bajo Z=0 (-0.0005) para no hacer z-fighting con líneas
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.65)
    for v in bm.verts:
        v.co.z = -0.0008
    mesh = bpy.data.meshes.new("Piso_Estudio")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_piso)
    obj = bpy.data.objects.new("Piso_Estudio", mesh)
    coleccion.objects.link(obj)

    # Líneas cada 5 cm en X e Y (regla métrica visual)
    bm_g = bmesh.new()
    r = 0.0007
    for k in range(-10, 11):
        c = k * 0.05
        # Línea paralela a Y
        v0 = bm_g.verts.new((c - r, -0.50, -0.0002))
        v1 = bm_g.verts.new((c + r, -0.50, -0.0002))
        v2 = bm_g.verts.new((c + r,  0.55, -0.0002))
        v3 = bm_g.verts.new((c - r,  0.55, -0.0002))
        f = bm_g.faces.new((v0, v1, v2, v3))
        f.material_index = 1 if k == 0 else 0
        # Línea paralela a X
        v4 = bm_g.verts.new((-0.50, c - r, -0.0002))
        v5 = bm_g.verts.new(( 0.50, c - r, -0.0002))
        v6 = bm_g.verts.new(( 0.50, c + r, -0.0002))
        v7 = bm_g.verts.new((-0.50, c + r, -0.0002))
        f2 = bm_g.faces.new((v4, v5, v6, v7))
        f2.material_index = 1 if k == 0 else 0

    mesh_g = bpy.data.meshes.new("Grilla_5cm")
    bm_g.to_mesh(mesh_g)
    bm_g.free()
    mesh_g.materials.append(mat_linea)
    mesh_g.materials.append(mat_eje)
    obj_g = bpy.data.objects.new("Grilla_5cm", mesh_g)
    coleccion.objects.link(obj_g)


def renderizar_hoja_6up(s: bpy.types.Scene, prefijo: str, vistas: list[tuple[str, Vector, Vector, float]],
                        etiquetas: list[str] | None = None) -> str:
    """Renderiza 6 vistas ortográficas y las compone en una hoja de contacto 3x2."""
    os.makedirs(RENDER_DIR, exist_ok=True)
    cam_data = bpy.data.cameras.new("Cam_Validacion")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 10.0
    cam = bpy.data.objects.new("Cam_Validacion", cam_data)
    s.collection.objects.link(cam)
    s.camera = cam

    rutas = []
    for idx, (nombre, centro, direccion, escala_ortho) in enumerate(vistas, start=1):
        if etiquetas is not None:
            _configurar_estampa(s, etiquetas[idx - 1])
        else:
            s.render.use_stamp = False
        d = Vector(direccion).normalized()
        cam.location = centro + d * 1.6
        cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_data.ortho_scale = escala_ortho
        ruta = os.path.join(RENDER_DIR, f"{prefijo}_{idx:02d}_{nombre}.png")
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        rutas.append(ruta)

    s.render.use_stamp = False
    hoja = os.path.join(RENDER_DIR, f"{prefijo}_hoja.png")
    hoja_sh = os.path.join(RAIZ, "hoja.sh")
    subprocess.run([hoja_sh, hoja, *rutas], check=True)
    return hoja


def _configurar_estampa(s: bpy.types.Scene, texto: str):
    """Activa estampa limpia con el título de la pose y ángulo en la imagen."""
    r = s.render
    r.use_stamp = True
    r.use_stamp_date = False
    r.use_stamp_time = False
    r.use_stamp_render_time = False
    r.use_stamp_frame = False
    r.use_stamp_frame_range = False
    r.use_stamp_memory = False
    r.use_stamp_hostname = False
    r.use_stamp_camera = False
    r.use_stamp_lens = False
    r.use_stamp_scene = False
    r.use_stamp_marker = False
    r.use_stamp_filename = False
    r.use_stamp_note = True
    r.stamp_note_text = texto
    r.stamp_font_size = 20
    r.stamp_foreground = (0.96, 0.96, 0.94, 1.0)
    r.stamp_background = (0.08, 0.09, 0.11, 0.78)


def _bbox_evaluada(objetos: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    """Calcula `(min_v, max_v)` en coordenadas mundo de todos los huesos evaluados."""
    deps = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for obj in objetos:
        if obj.type != "MESH":
            continue
        ev = obj.evaluated_get(deps)
        mw = ev.matrix_world
        for v in ev.data.vertices:
            p = mw @ v.co
            mn.x, mn.y, mn.z = min(mn.x, p.x), min(mn.y, p.y), min(mn.z, p.z)
            mx.x, mx.y, mx.z = max(mx.x, p.x), max(mx.y, p.y), max(mx.z, p.z)
    return mn, mx


def _archivar_revision(subcarpeta: str, ruta_origen: str) -> str:
    """Copia una hoja de revisión aprobable a `revisiones/<subcarpeta>/` (versionada en git)."""
    dest_dir = os.path.join(REVISIONES_DIR, subcarpeta)
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(ruta_origen))
    shutil.copy2(ruta_origen, dest)
    return dest


def _componer_grilla(salida: str, rutas: list[str], cols: int, w: int = 640, h: int = 360):
    """Compone `rutas` en una grilla `cols × filas` usando ffmpeg."""
    entradas = []
    filtros = []
    capas = []
    layout = []
    for i, ruta in enumerate(rutas):
        entradas.extend(["-i", os.path.abspath(ruta)])
        filtros.append(f"[{i}]scale={w}:{h}[v{i}];")
        capas.append(f"[v{i}]")
        layout.append(f"{(i % cols) * w}_{(i // cols) * h}")
    cmd = [
        "ffmpeg", "-loglevel", "error", "-y", *entradas,
        "-filter_complex", "".join(filtros) + "".join(capas) + f"xstack=inputs={len(rutas)}:layout={'|'.join(layout)}:fill=black",
        os.path.abspath(salida),
    ]
    subprocess.run(cmd, check=True)


# ================================================================================================
# FASE 0: VISUALIZACIÓN ESQUEMÁTICA DE HITOS BIOMÉTRICOS (GATE 0)
# ================================================================================================
def _agregar_esfera(bm: bmesh.types.BMesh, centro: Vector, radio: float, mat_idx: int):
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radio,
                                     matrix=Matrix.Translation(centro))
    for v in ret["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True


def _agregar_segmento(bm: bmesh.types.BMesh, a: Vector, b: Vector, radio: float, mat_idx: int):
    v = b - a
    largo = v.length
    if largo < 1e-6:
        return
    centro = (a + b) * 0.5
    rot = Vector((0, 0, 1)).rotation_difference(v.normalized()).to_matrix().to_4x4()
    mat = Matrix.Translation(centro) @ rot
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10,
                                radius1=radio, radius2=radio, depth=largo, matrix=mat)
    for vert in ret["verts"]:
        for f in vert.link_faces:
            f.material_index = mat_idx
            f.smooth = True


def construir_esquema_fase0(coleccion: bpy.types.Collection):
    """Construye la maqueta geométrica de hitos biométricos para verificar Gate 0."""
    paleta = [
        ("M_Cervical",   (0.25, 0.85, 0.95)),  # 0: C1-C7
        ("M_Toracica",   (0.30, 0.58, 0.96)),  # 1: T1-T13 + costillas
        ("M_Lumbar",     (0.32, 0.88, 0.52)),  # 2: L1-L7
        ("M_Pelvis",     (0.96, 0.72, 0.25)),  # 3: Sacro + pelvis
        ("M_Cola",       (0.68, 0.72, 0.78)),  # 4: Cd1-Cd18
        ("M_Escapula",   (0.95, 0.35, 0.35)),  # 5: Escápula + clavícula
        ("M_Delantera",  (0.95, 0.55, 0.30)),  # 6: Pata delantera
        ("M_Trasera",    (0.82, 0.42, 0.92)),  # 7: Pata trasera
        ("M_Craneo",     (0.94, 0.90, 0.78)),  # 8: Cráneo + mandíbula
        ("M_OjoOreja",   (0.45, 0.95, 0.45)),  # 9: Ojos + oreja + escutiforme
    ]
    mats = [material_matcap(n, c, especular=0.22, fresnel=0.20) for n, c in paleta]

    bm = bmesh.new()

    # 1. Columna por regiones
    regiones = [
        (A.VERTEBRAS_CERVICALES, 0, 0.0045),
        (A.VERTEBRAS_TORACICAS,  1, 0.0048),
        (A.VERTEBRAS_LUMBARES,   2, 0.0052),
        (A.VERTEBRAS_SACRAS,     3, 0.0050),
        (A.VERTEBRAS_CAUDALES,   4, 0.0028),
    ]
    for pts, mi, r in regiones:
        for p in pts:
            _agregar_esfera(bm, p, r, mi)
        for p0, p1 in zip(pts, pts[1:]):
            _agregar_segmento(bm, p0, p1, r * 0.55, mi)

    # Esternón y arcos costales esquemáticos
    _agregar_segmento(bm, A.ESTERNON["manubrium"], A.ESTERNON["mid"], 0.0030, 1)
    _agregar_segmento(bm, A.ESTERNON["mid"], A.ESTERNON["xiphoid"], 0.0028, 1)
    for par, rx, z_v, es_est, dy_v in A.COSTILLAS_PERFIL:
        vt = A.VERTEBRAS_TORACICAS[par - 1]
        for signo in (1, -1):
            p_lat = Vector((signo * rx, vt.y + dy_v * 0.55, (vt.z + z_v) * 0.5))
            p_ven = Vector((signo * (0.005 if es_est else rx * 0.65), vt.y + dy_v, z_v))
            _agregar_segmento(bm, vt, p_lat, 0.0016, 1)
            _agregar_segmento(bm, p_lat, p_ven, 0.0015, 1)

    # 2. Cráneo, arcos cigomáticos, mandíbula, ojos y orejas
    C = A.CRANEO
    cadena_craneo = [C["occiput"], C["inion"], C["crown"], C["forehead"], C["nasal_bridge"], C["rhinarium_tip"], C["premaxilla"]]
    for p0, p1 in zip(cadena_craneo, cadena_craneo[1:]):
        _agregar_segmento(bm, p0, p1, 0.0028, 8)
    _agregar_segmento(bm, C["premaxilla"], C["palate_back"], 0.0024, 8)
    _agregar_segmento(bm, C["palate_back"], C["occiput"], 0.0024, 8)

    M = A.MANDIBULA
    for signo in (1, -1):
        CL = A.lado(A.CRANEO_L, signo)
        _agregar_segmento(bm, CL["zygomatic_post"], CL["zygomatic_mid"], 0.0024, 8)
        _agregar_segmento(bm, CL["zygomatic_mid"], CL["zygomatic_ant"], 0.0024, 8)
        _agregar_segmento(bm, CL["zygomatic_ant"], C["nasal_bridge"], 0.0020, 8)

        cond = M["condyle_L"] if signo > 0 else A.espejo_x(M["condyle_L"])
        coro = M["coronoid_L"] if signo > 0 else A.espejo_x(M["coronoid_L"])
        ang = M["angular_L"] if signo > 0 else A.espejo_x(M["angular_L"])
        mid = M["body_mid_L"] if signo > 0 else A.espejo_x(M["body_mid_L"])
        for a, b in ((cond, coro), (cond, ang), (ang, mid), (mid, M["chin_symphysis"])):
            _agregar_segmento(bm, a, b, 0.0022, 8)
        _agregar_esfera(bm, cond, 0.0036, 5)  # TMJ pivot resaltado

        # Ojo y oreja (+ cartílago escutiforme)
        ojo = A.OJO_L["center"].copy()
        ojo.x *= signo
        _agregar_esfera(bm, ojo, A.OJO_L["radius"], 9)

        E = A.lado(A.OREJA_L, signo)
        _agregar_esfera(bm, E["scutiform"], 0.0038, 5)  # pivote escutiforme aislado
        _agregar_segmento(bm, E["scutiform"], E["base"], 0.0018, 9)
        _agregar_segmento(bm, E["base"], E["mid"], 0.0024, 9)
        _agregar_segmento(bm, E["mid"], E["tip"], 0.0018, 9)
        _agregar_esfera(bm, E["henrys_pocket"], 0.0026, 3)

    # 3. Pelvis, escápula y extremidades bilaterales con dedos
    for signo in (1, -1):
        PL = A.lado(A.PELVIS_L, signo)
        for a, b in (
            (PL["iliac_crest"], PL["sacroiliac"]),
            (PL["iliac_crest"], PL["acetabulum"]),
            (PL["acetabulum"], PL["ischial_tub"]),
            (PL["acetabulum"], PL["pubic_symph"]),
            (PL["ischial_tub"], PL["pubic_symph"]),
        ):
            _agregar_segmento(bm, a, b, 0.0030, 3)
        _agregar_esfera(bm, PL["acetabulum"], 0.0055, 3)

        P = A.lado(A.PATA_DEL_L, signo)
        _agregar_segmento(bm, P["scapula_dorsal"], P["shoulder"], 0.0042, 5)
        _agregar_segmento(bm, P["scapula_dorsal"], P["scapula_spine"], 0.0028, 5)
        _agregar_segmento(bm, P["scapula_spine"], P["acromion"], 0.0028, 5)
        _agregar_segmento(bm, P["clavicle_med"], P["clavicle_lat"], 0.0018, 5)
        for k in ("scapula_dorsal", "shoulder", "elbow", "carpus", "paw_ball"):
            _agregar_esfera(bm, P[k], 0.0052 if k in ("shoulder", "elbow") else 0.0042, 6)
        _agregar_segmento(bm, P["shoulder"], P["elbow"], 0.0038, 6)
        _agregar_segmento(bm, P["elbow"], P["olecranon"], 0.0028, 6)
        _agregar_segmento(bm, P["elbow"], P["carpus"], 0.0034, 6)
        _agregar_segmento(bm, P["carpus"], P["carpus_accessory"], 0.0022, 6)
        _agregar_segmento(bm, P["carpus"], P["paw_ball"], 0.0028, 6)
        for _, dx_b, dy_b, dx_m, largo_d, apoyo in A.DEDOS_DEL_L:
            base_d = P["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0 if apoyo else 0.012))
            tip_d = base_d + Vector((signo * dx_m * 0.25, -largo_d, -0.005 if apoyo else -0.004))
            _agregar_segmento(bm, P["carpus"], base_d, 0.0015, 6)
            _agregar_segmento(bm, base_d, tip_d, 0.0016, 6)
            _agregar_esfera(bm, tip_d, 0.0020, 6)

        H = A.lado(A.PATA_TRAS_L, signo)
        for k in ("hip", "knee", "hock", "paw_ball"):
            _agregar_esfera(bm, H[k], 0.0054 if k in ("hip", "knee") else 0.0044, 7)
        _agregar_segmento(bm, H["hip"], H["knee"], 0.0040, 7)
        _agregar_esfera(bm, H["patella"], 0.0032, 7)
        _agregar_segmento(bm, H["knee"], H["hock"], 0.0036, 7)
        _agregar_segmento(bm, H["hock"], H["calcaneus"], 0.0030, 7)
        _agregar_segmento(bm, H["hock"], H["paw_ball"], 0.0030, 7)
        for _, dx_b, dy_b, dx_m, largo_d, _ in A.DEDOS_TRAS_L:
            base_d = H["paw_ball"] + Vector((signo * dx_b, dy_b, 0.0))
            tip_d = base_d + Vector((signo * dx_m * 0.25, -largo_d, -0.005))
            _agregar_segmento(bm, H["hock"], base_d, 0.0015, 7)
            _agregar_segmento(bm, base_d, tip_d, 0.0016, 7)
            _agregar_esfera(bm, tip_d, 0.0020, 7)

    mesh = bpy.data.meshes.new("Esquema_Fase0")
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new("Esquema_Fase0", mesh)
    coleccion.objects.link(obj)
    return obj


def ejecutar_fase0():
    print("=" * 72)
    print("GATE 0 · VALIDACIÓN BIOMÉTRICA (anatomia.py)")
    print("=" * 72)
    A.validar_anatomia(verbose=True)
    print("\nTodas las aserciones biométricas pasaron OK.")

    s = limpiar_escena()
    configurar_playblast(s, ancho=800, alto=450, muestras=4)

    col = bpy.data.collections.new("00_Fase0_Hitos")
    s.collection.children.link(col)
    agregar_piso_grilla(col)
    construir_esquema_fase0(col)

    centro_cuerpo = Vector((0.0, 0.03, 0.175))
    centro_cabeza = Vector((0.0, -0.240, 0.312))
    centro_pata = Vector((0.026, -0.105, 0.072))
    vistas = [
        ("lado_izq",     centro_cuerpo, Vector((1.0,  0.0,  0.0)),  0.90),
        ("tres_cuartos", centro_cuerpo, Vector((0.72,-0.68, 0.32)), 0.88),
        ("frente",       Vector((0.0, 0.0, 0.185)), Vector((0.0, -1.0, 0.0)), 0.56),
        ("arriba",       Vector((0.0, 0.04, 0.18)), Vector((0.0,  0.0,  1.0)), 0.96),
        ("cabeza_34",    centro_cabeza, Vector((0.72,-0.68, 0.18)), 0.25),
        ("pata_del",     centro_pata,   Vector((0.75,-0.55, 0.25)), 0.24),
    ]
    hoja = renderizar_hoja_6up(s, "fase0_hitos", vistas)
    rev = _archivar_revision("fase_00_biometria", hoja)
    print(f"\nHoja de contacto Gate 0 generada en: {hoja}")
    print(f"Archivada en revisiones: {rev}")


def ejecutar_fase1(solo: str = "todo", filtro_poses: list[str] | None = None):
    print("=" * 72)
    print("GATE 1 · ESQUELETO 3D REAL + RIG BIOMECÁNICO + 16 POSES FELINAS")
    print("=" * 72)
    A.validar_anatomia(verbose=False)

    s = limpiar_escena()
    configurar_playblast(s, ancho=800, alto=450, muestras=4)

    col_entorno = bpy.data.collections.new("00_Entorno")
    col_rig = bpy.data.collections.new("00_Rig")
    col_esq = bpy.data.collections.new("01_Esqueleto")
    for c in (col_entorno, col_rig, col_esq):
        s.collection.children.link(c)

    agregar_piso_grilla(col_entorno)

    # Paleta de estudio anatómico (0=Hueso marfil, 1=Cartílago/garras, 2=Dientes, 3=Ojos ref)
    mats = [
        material_matcap("Mat_Hueso",     (0.88, 0.84, 0.74), especular=0.30, fresnel=0.22),
        material_matcap("Mat_Cartilago", (0.62, 0.78, 0.85), especular=0.20, fresnel=0.25),
        material_matcap("Mat_Diente",    (0.97, 0.96, 0.93), especular=0.45, fresnel=0.18),
        material_matcap("Mat_Ojo_Ref",   (0.42, 0.82, 0.48), especular=0.35, fresnel=0.25),
    ]

    por_hueso = E.construir_esqueleto(col_esq, mats)
    todos_objs = [o for lst in por_hueso.values() for o in lst]
    arm = R.construir_rig_esqueleto(col_rig, por_hueso)
    print(f"Esqueleto construido: {len(todos_objs)} mallas óseas en {len(por_hueso)} segmentos rígidos.")
    print(f"Rig construido: {len(arm.data.bones)} huesos (verificado sin deriva IK).")

    # Guardar .blend inspeccionable del esqueleto + rig en reposo
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "gato_fase1_esqueleto.blend"))

    # 1. Hoja de contacto del Esqueleto en Reposo (6 vistas + close-ups cráneo y patas)
    if solo in ("todo", "esqueleto"):
        P.reposo(arm)
        P.asentar_en_piso(arm, todos_objs, 0.002)
        c_cuerpo = Vector((0.0, 0.03, 0.175))
        c_craneo = Vector((0.0, -0.244, 0.298))
        c_pata = Vector((0.028, -0.105, 0.068))
        vistas_esq = [
            ("lado_izq",     c_cuerpo, Vector((1.0,  0.0,  0.0)),  0.90),
            ("tres_cuartos", c_cuerpo, Vector((0.72,-0.68, 0.32)), 0.86),
            ("frente",       Vector((0.0, 0.0, 0.195)), Vector((0.0, -1.0, 0.0)), 0.66),
            ("arriba",       Vector((0.0, 0.04, 0.18)), Vector((0.0,  0.0,  1.0)), 0.96),
            ("craneo_34",    c_craneo, Vector((0.72,-0.68, 0.18)), 0.22),
            ("patas_del",    c_pata,   Vector((0.75,-0.55, 0.24)), 0.22),
        ]
        etq_esq = [
            "Esqueleto Reposo · Perfil Izquierdo",
            "Esqueleto Reposo · 3/4 Frontal",
            "Esqueleto Reposo · Frente",
            "Esqueleto Reposo · Dorsal (Arriba)",
            "Esqueleto · Close-up Craneo y Mandibula",
            "Esqueleto · Close-up Radio/Ulna, Carpo y Dedos",
        ]
        hoja_esq = renderizar_hoja_6up(s, "fase1_esqueleto", vistas_esq, etiquetas=etq_esq)
        _archivar_revision("fase_01_esqueleto", hoja_esq)
        print(f"Hoja esqueleto reposo: {hoja_esq}")

    # 2. Catálogo de las 16 poses felinas en 3 ángulos cada una
    if solo in ("todo", "poses"):
        cam_data = bpy.data.cameras.new("Cam_Poses")
        cam_data.type = "ORTHO"
        cam_data.clip_start = 0.005
        cam_data.clip_end = 10.0
        cam = bpy.data.objects.new("Cam_Poses", cam_data)
        s.collection.objects.link(cam)
        s.camera = cam

        poses_a_correr = P.CATALOGO_16_POSES
        if filtro_poses:
            poses_a_correr = [it for it in poses_a_correr if any(it[0].startswith(f) for f in filtro_poses)]

        rutas_por_pose = []
        rutas_hero_34 = []

        for pid, titulo, fn_pose, modo_cam3 in poses_a_correr:
            fn_pose(arm, todos_objs)
            mn, mx = _bbox_evaluada(todos_objs)
            centro = (mn + mx) * 0.5
            ext = mx - mn
            # Escala ortográfica holgada según el plano proyectado (aspecto 16:9)
            esc_lado = max(ext.y * 1.24, ext.z * 2.15, 0.58)
            esc_34 = max(max(ext.x, ext.y) * 1.28, ext.z * 2.05, 0.58)
            if modo_cam3 == "cenital":
                cam3_dir = Vector((0.10, -0.05, 1.0))
                cam3_etq = "Cenital (Arriba)"
                esc_3 = max(ext.x * 2.15, ext.y * 1.32, 0.56)
            elif modo_cam3 == "frente":
                cam3_dir = Vector((0.20, -1.0, 0.18))
                cam3_etq = "Frente / 3/4"
                esc_3 = max(ext.x * 1.95, ext.z * 2.10, 0.52)
            else:
                cam3_dir = Vector((-0.74, 0.66, 0.34))
                cam3_etq = "3/4 Trasero-Der"
                esc_3 = esc_34

            angulos = [
                ("lado", centro, Vector((1.0, 0.0, 0.0)),   esc_lado, f"{titulo} · Perfil"),
                ("34",   centro, Vector((0.76,-0.66, 0.34)), esc_34,   f"{titulo} · 3/4 Frontal"),
                ("ang3", centro, cam3_dir,                   esc_3,    f"{titulo} · {cam3_etq}"),
            ]
            imgs_pose = []
            for suf_a, ctr, dvec, esc, etq in angulos:
                _configurar_estampa(s, etq)
                d = dvec.normalized()
                cam.location = ctr + d * 1.8
                cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
                cam_data.ortho_scale = esc
                ruta = os.path.join(RENDER_DIR, f"fase1_pose_{pid}_{suf_a}.png")
                s.render.filepath = ruta
                bpy.ops.render.render(write_still=True)
                imgs_pose.append(ruta)

            rutas_por_pose.append((pid, imgs_pose))
            rutas_hero_34.append(imgs_pose[1])
            print(f"  [OK] {titulo} (min_z={mn.z:.3f} m, max_z={mx.z:.3f} m)")

        s.render.use_stamp = False

        # Componer hojas 3x2 (2 poses x 3 ángulos por hoja)
        for i in range(0, len(rutas_por_pose), 2):
            bloque = rutas_por_pose[i:i + 2]
            imgs = [img for _, lst in bloque for img in lst]
            n_ini = bloque[0][0][:2]
            n_fin = bloque[-1][0][:2]
            hoja_b = os.path.join(RENDER_DIR, f"fase1_poses_{n_ini}_{n_fin}_hoja.png")
            _componer_grilla(hoja_b, imgs, cols=3, w=640, h=360)
            _archivar_revision("fase_01_esqueleto", hoja_b)
            print(f"Hoja poses {n_ini}-{n_fin}: {hoja_b}")

        # Mosaico resumen 4x4 con las 16 poses (vista 3/4) si se corrieron las 16
        if len(rutas_hero_34) == 16:
            mosaico = os.path.join(RENDER_DIR, "fase1_catalogo_16_poses.png")
            _componer_grilla(mosaico, rutas_hero_34, cols=4, w=480, h=270)
            _archivar_revision("fase_01_esqueleto", mosaico)
            print(f"Mosaico catálogo 16 poses: {mosaico}")


def ejecutar_fase2(solo: str = "todo"):
    print("=" * 72)
    print("GATE 2 · CAPA MUSCULAR (ÉCORCHÉ VIVO · 24+ GRUPOS BILATERALES)")
    print("=" * 72)
    A.validar_anatomia(verbose=False)

    s = limpiar_escena()
    configurar_playblast(s, ancho=800, alto=450, muestras=4)

    col_entorno = bpy.data.collections.new("00_Entorno")
    col_rig = bpy.data.collections.new("00_Rig")
    col_esq = bpy.data.collections.new("01_Esqueleto")
    col_mus = bpy.data.collections.new("02_Musculos")
    for c in (col_entorno, col_rig, col_esq, col_mus):
        s.collection.children.link(c)

    agregar_piso_grilla(col_entorno)

    mats_esq = [
        material_matcap("Mat_Hueso",     (0.88, 0.84, 0.74), especular=0.30, fresnel=0.22),
        material_matcap("Mat_Cartilago", (0.62, 0.78, 0.85), especular=0.20, fresnel=0.25),
        material_matcap("Mat_Diente",    (0.97, 0.96, 0.93), especular=0.45, fresnel=0.18),
        material_matcap("Mat_Ojo_Ref",   (0.42, 0.82, 0.48), especular=0.35, fresnel=0.25),
    ]
    mats_mus = [
        material_musculo_fibras("Mat_Musculo"),
        material_matcap("Mat_Tendon", (0.86, 0.83, 0.77), especular=0.38, fresnel=0.28),
    ]

    por_hueso = E.construir_esqueleto(col_esq, mats_esq)
    objs_esq = [o for lst in por_hueso.values() for o in lst]
    arm = R.construir_rig_esqueleto(col_rig, por_hueso)
    info_mus = M.construir_musculos(col_mus, arm, mats_mus)
    todos_objs = objs_esq + [info_mus["malla"]]

    print(f"Esqueleto: {len(objs_esq)} mallas · Rig total: {len(arm.data.bones)} huesos")
    print(f"Músculos: {info_mus['n_musculos_fusiformes']} origen->inserción (STRETCH_TO) + {info_mus['n_bandas_tronco']} bandas de tronco")
    pct_masa = (info_mus["masa_g"] / (A.MASA_REF_KG * 1000.0)) * 100.0
    print(f"Volumen muscular modelado: {info_mus['volumen_cm3']:.1f} cm³ -> {info_mus['masa_g']:.0f} g ({pct_masa:.1f} % de {A.MASA_REF_KG:.1f} kg)")

    # Guardar .blend inspeccionable del Écorché completo
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "gato_fase2_ecorche.blend"))

    # Validación numérica de preservación de volumen en poses activas
    musculos_clave = ("m_triceps_long.L", "m_quadriceps.L", "m_biceps_femoris.L", "m_gastrocnemius.L", "m_masseter.L")
    print("\nPreservación dinámica de volumen (escala transversal de vientre muscular):")
    for nom_p, fn_p in (
        ("Reposo",           P.pose_01_parado_alerta),
        ("Sentado clasico",  P.pose_02_sentado_clasico),
        ("Salto carga",      P.pose_11_salto_carga),
        ("Salto vuelo",      P.pose_12_salto_vuelo),
        ("Arco / bufido",    P.pose_13_arco_defensivo),
    ):
        fn_p(arm, objs_esq)
        res = []
        for hm in musculos_clave:
            sx = arm.pose.bones[hm].matrix.to_scale().x
            assert 0.65 <= sx <= 1.60, f"Escala muscular fuera de rango en {nom_p}/{hm}: {sx:.3f}"
            res.append(f"{hm[2:-2]}={sx:.2f}x")
        print(f"  {nom_p:16s}: " + ", ".join(res))

    # 1. Hoja de contacto del Écorché en Reposo (6 vistas + close-ups anatómicos)
    if solo in ("todo", "reposo"):
        P.reposo(arm)
        P.asentar_en_piso(arm, objs_esq, 0.002)
        c_cuerpo = Vector((0.0, 0.03, 0.175))
        c_hombro = Vector((0.02, -0.165, 0.225))
        c_muslo = Vector((0.02,  0.135, 0.155))
        vistas_rep = [
            ("lado_izq",     c_cuerpo, Vector((1.0,  0.0,  0.0)),  0.90),
            ("tres_cuartos", c_cuerpo, Vector((0.72,-0.68, 0.32)), 0.86),
            ("frente",       Vector((0.0, 0.0, 0.195)), Vector((0.0, -1.0, 0.0)), 0.66),
            ("arriba",       Vector((0.0, 0.04, 0.18)), Vector((0.0,  0.0,  1.0)), 0.96),
            ("cabeza_hombro",c_hombro, Vector((0.78,-0.62, 0.16)), 0.34),
            ("muslo_aquiles",c_muslo,  Vector((0.88, 0.42, 0.12)), 0.32),
        ]
        etq_rep = [
            "Ecorche Reposo · Perfil Izquierdo",
            "Ecorche Reposo · 3/4 Frontal",
            "Ecorche Reposo · Frente (Pectorales / Cuello)",
            "Ecorche Reposo · Dorsal (Erector / Escapulas)",
            "Ecorche · Close-up Cabeza, Cuello y Hombro",
            "Ecorche · Close-up Muslo, Gluteos y Tendon Aquiles",
        ]
        hoja_rep = renderizar_hoja_6up(s, "fase2_ecorche_reposo", vistas_rep, etiquetas=etq_rep)
        _archivar_revision("fase_02_musculos", hoja_rep)
        print(f"\nHoja Écorché reposo: {hoja_rep}")

    # 2. Catálogo 4x4 de las 16 poses en modo Écorché + hojas multi-ángulo de 12 poses clave
    if solo in ("todo", "poses"):
        cam_data = bpy.data.cameras.new("Cam_Ecorche")
        cam_data.type = "ORTHO"
        cam_data.clip_start = 0.005
        cam_data.clip_end = 10.0
        cam = bpy.data.objects.new("Cam_Ecorche", cam_data)
        s.collection.objects.link(cam)
        s.camera = cam

        pares_detalle = {
            "02_sentado_clasico", "04_esfinge_pan",
            "06_durmiendo_enroscado", "07_panza_arriba",
            "08_estiramiento_delantero", "10_acecho_agazapado",
            "11_salto_carga", "12_salto_vuelo",
            "13_arco_defensivo", "14_caminata_paso",
            "09_estiramiento_vertical", "15_frotamiento_bunting",
        }
        rutas_por_id = {}
        rutas_hero_34 = []

        for pid, titulo, fn_pose, modo_cam3 in P.CATALOGO_16_POSES:
            fn_pose(arm, objs_esq)
            mn, mx = _bbox_evaluada(todos_objs)
            centro = (mn + mx) * 0.5
            ext = mx - mn
            esc_lado = max(ext.y * 1.24, ext.z * 2.15, 0.58)
            esc_34 = max(max(ext.x, ext.y) * 1.28, ext.z * 2.05, 0.58)
            if modo_cam3 == "cenital":
                cam3_dir, cam3_etq = Vector((0.10, -0.05, 1.0)), "Cenital"
                esc_3 = max(ext.x * 2.15, ext.y * 1.32, 0.56)
            elif modo_cam3 == "frente":
                cam3_dir, cam3_etq = Vector((0.20, -1.0, 0.18)), "Frente / 3/4"
                esc_3 = max(ext.x * 1.95, ext.z * 2.10, 0.52)
            else:
                cam3_dir, cam3_etq = Vector((-0.74, 0.66, 0.34)), "3/4 Trasero-Der"
                esc_3 = esc_34

            angulos = [("34", centro, Vector((0.76, -0.66, 0.34)), esc_34, f"Ecorche · {titulo} · 3/4")]
            if pid in pares_detalle:
                angulos = [
                    ("lado", centro, Vector((1.0, 0.0, 0.0)),    esc_lado, f"Ecorche · {titulo} · Perfil"),
                    ("34",   centro, Vector((0.76, -0.66, 0.34)), esc_34,  f"Ecorche · {titulo} · 3/4"),
                    ("ang3", centro, cam3_dir,                    esc_3,   f"Ecorche · {titulo} · {cam3_etq}"),
                ]

            imgs = {}
            for suf_a, ctr, dvec, esc, etq in angulos:
                _configurar_estampa(s, etq)
                d = dvec.normalized()
                cam.location = ctr + d * 1.8
                cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
                cam_data.ortho_scale = esc
                ruta = os.path.join(RENDER_DIR, f"fase2_pose_{pid}_{suf_a}.png")
                s.render.filepath = ruta
                bpy.ops.render.render(write_still=True)
                imgs[suf_a] = ruta

            rutas_por_id[pid] = imgs
            rutas_hero_34.append(imgs["34"])
            print(f"  [OK] Ecorche {titulo}")

        s.render.use_stamp = False

        # Mosaico 4x4 con las 16 poses
        mosaico = os.path.join(RENDER_DIR, "fase2_ecorche_16_poses.png")
        _componer_grilla(mosaico, rutas_hero_34, cols=4, w=480, h=270)
        _archivar_revision("fase_02_musculos", mosaico)
        print(f"Mosaico Écorché 16 poses: {mosaico}")

        # 6 hojas multi-ángulo de las 12 poses biomecánicas clave
        bloques = [
            ("A_sentado_esfinge",       "02_sentado_clasico",        "04_esfinge_pan"),
            ("B_enroscado_panza",       "06_durmiendo_enroscado",    "07_panza_arriba"),
            ("C_estiramiento_acecho",   "08_estiramiento_delantero", "10_acecho_agazapado"),
            ("D_salto_carga_vuelo",     "11_salto_carga",            "12_salto_vuelo"),
            ("E_arco_caminata",         "13_arco_defensivo",         "14_caminata_paso"),
            ("F_vertical_frotamiento",  "09_estiramiento_vertical",  "15_frotamiento_bunting"),
        ]
        for suf_b, id_a, id_b in bloques:
            imgs_b = [
                rutas_por_id[id_a]["lado"], rutas_por_id[id_a]["34"], rutas_por_id[id_a]["ang3"],
                rutas_por_id[id_b]["lado"], rutas_por_id[id_b]["34"], rutas_por_id[id_b]["ang3"],
            ]
            hoja_b = os.path.join(RENDER_DIR, f"fase2_ecorche_{suf_b}_hoja.png")
            _componer_grilla(hoja_b, imgs_b, cols=3, w=640, h=360)
            _archivar_revision("fase_02_musculos", hoja_b)
            print(f"Hoja Écorché {suf_b}: {hoja_b}")


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Validación por fases de modelos/gato_anatomico/")
    parser.add_argument("--fase", type=int, default=0, help="Número de fase a validar (0..6)")
    parser.add_argument("--solo", type=str, default="todo", help="Subconjunto: todo|esqueleto|reposo|poses")
    parser.add_argument("--poses", type=str, default="", help="Prefijos de pose separados por coma (ej: 02,06,12)")
    args = parser.parse_args(argv)

    if args.fase == 0:
        ejecutar_fase0()
    elif args.fase == 1:
        filtro = [x.strip() for x in args.poses.split(",") if x.strip()] if args.poses else None
        ejecutar_fase1(solo=args.solo, filtro_poses=filtro)
    elif args.fase == 2:
        ejecutar_fase2(solo=args.solo)
    else:
        raise NotImplementedError(f"La fase {args.fase} todavía no está implementada; aprueba primero la fase anterior.")


if __name__ == "__main__":
    main()
