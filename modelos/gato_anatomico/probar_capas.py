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
from modelos.gato_anatomico import cabeza as C  # noqa: E402
from modelos.gato_anatomico import deformacion as D  # noqa: E402
from modelos.gato_anatomico import esqueleto as E  # noqa: E402
from modelos.gato_anatomico import mecanicas as MEC  # noqa: E402
from modelos.gato_anatomico import musculos as M  # noqa: E402
from modelos.gato_anatomico import piel as PI  # noqa: E402
from modelos.gato_anatomico import poses_esqueleto as P  # noqa: E402
from modelos.gato_anatomico import rig_esqueleto as R  # noqa: E402
from modelos.gato_anatomico import rig_facial as F  # noqa: E402
from modelos.gato_anatomico import rom_tests as ROM  # noqa: E402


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


def material_ojo_catfacs(arm_obj: bpy.types.Object, nombre: str = "Mat_Ojo_Hero") -> bpy.types.Material:
    """Iris felino verde-ámbar con pupila vertical fotoreactiva guiada por `arm['pupil_dilation']`."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 1.0

    # Coordenadas locales del globo ocular (-Y es el frente de la pupila, X horizontal, Z vertical)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    # Radio iris: sqrt(x^2 + z^2) en la mitad frontal (y < 0)
    r_ojo = A.OJO_L["radius"]
    mul_x2 = nt.nodes.new("ShaderNodeMath"); mul_x2.operation = "MULTIPLY"
    mul_z2 = nt.nodes.new("ShaderNodeMath"); mul_z2.operation = "MULTIPLY"
    nt.links.new(sep.outputs["X"], mul_x2.inputs[0]); nt.links.new(sep.outputs["X"], mul_x2.inputs[1])
    nt.links.new(sep.outputs["Z"], mul_z2.inputs[0]); nt.links.new(sep.outputs["Z"], mul_z2.inputs[1])
    add_r2 = nt.nodes.new("ShaderNodeMath"); add_r2.operation = "ADD"
    nt.links.new(mul_x2.outputs["Value"], add_r2.inputs[0])
    nt.links.new(mul_z2.outputs["Value"], add_r2.inputs[1])
    sqrt_r = nt.nodes.new("ShaderNodeMath"); sqrt_r.operation = "SQRT"
    nt.links.new(add_r2.outputs["Value"], sqrt_r.inputs[0])

    # Pupila elíptica vertical: (x / a)^2 + (z / b)^2 < 1, donde `a` varía con pupil_dilation!
    val_a = nt.nodes.new("ShaderNodeValue")
    val_a.outputs[0].default_value = 0.0024
    # Driver directo sobre el semiancho X de la pupila: rendija 0.9 mm -> redonda 5.6 mm
    F._driver_expr(arm_obj, val_a.outputs[0], "default_value", {"d": "pupil_dilation"}, "0.0009 + 0.0047 * d")

    val_b = nt.nodes.new("ShaderNodeValue")
    val_b.outputs[0].default_value = 0.0056
    F._driver_expr(arm_obj, val_b.outputs[0], "default_value", {"d": "pupil_dilation"}, "0.0052 + 0.0007 * d")

    div_x = nt.nodes.new("ShaderNodeMath"); div_x.operation = "DIVIDE"
    div_z = nt.nodes.new("ShaderNodeMath"); div_z.operation = "DIVIDE"
    nt.links.new(sep.outputs["X"], div_x.inputs[0]); nt.links.new(val_a.outputs[0], div_x.inputs[1])
    nt.links.new(sep.outputs["Z"], div_z.inputs[0]); nt.links.new(val_b.outputs[0], div_z.inputs[1])

    px2 = nt.nodes.new("ShaderNodeMath"); px2.operation = "MULTIPLY"
    pz2 = nt.nodes.new("ShaderNodeMath"); pz2.operation = "MULTIPLY"
    nt.links.new(div_x.outputs["Value"], px2.inputs[0]); nt.links.new(div_x.outputs["Value"], px2.inputs[1])
    nt.links.new(div_z.outputs["Value"], pz2.inputs[0]); nt.links.new(div_z.outputs["Value"], pz2.inputs[1])
    p_dist = nt.nodes.new("ShaderNodeMath"); p_dist.operation = "ADD"
    nt.links.new(px2.outputs["Value"], p_dist.inputs[0]); nt.links.new(pz2.outputs["Value"], p_dist.inputs[1])

    # Máscara pupila (0 = pupila negra, 1 = fuera)
    ramp_pup = nt.nodes.new("ShaderNodeMapRange")
    ramp_pup.inputs["From Min"].default_value = 0.85
    ramp_pup.inputs["From Max"].default_value = 1.08
    nt.links.new(p_dist.outputs["Value"], ramp_pup.inputs["Value"])

    # Máscara limbo iris (0 = iris, 1 = esclerótica blanca)
    ramp_iris = nt.nodes.new("ShaderNodeMapRange")
    ramp_iris.inputs["From Min"].default_value = r_ojo * 0.72
    ramp_iris.inputs["From Max"].default_value = r_ojo * 0.84
    nt.links.new(sqrt_r.outputs["Value"], ramp_iris.inputs["Value"])

    # Color radial del iris (anillo interno dorado-ámbar -> iris verde esmeralda -> limbo oscuro)
    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp_col.color_ramp
    cr.elements[0].position = 0.25
    cr.elements[0].color = (0.76, 0.72, 0.22, 1.0)
    cr.elements[1].position = 0.78
    cr.elements[1].color = (0.28, 0.62, 0.24, 1.0)
    e_lim = cr.elements.new(0.95)
    e_lim.color = (0.10, 0.22, 0.10, 1.0)

    div_ir = nt.nodes.new("ShaderNodeMapRange")
    div_ir.inputs["From Min"].default_value = 0.0
    div_ir.inputs["From Max"].default_value = r_ojo * 0.82
    nt.links.new(sqrt_r.outputs["Value"], div_ir.inputs["Value"])
    nt.links.new(div_ir.outputs["Result"], ramp_col.inputs["Fac"])

    # Mezclar pupila negra -> iris -> esclerótica
    mix_pi = nt.nodes.new("ShaderNodeMix"); mix_pi.data_type = "RGBA"
    mix_pi.inputs["A"].default_value = (0.015, 0.015, 0.02, 1.0)
    nt.links.new(ramp_pup.outputs["Result"], mix_pi.inputs["Factor"])
    nt.links.new(ramp_col.outputs["Color"], mix_pi.inputs["B"])

    mix_escl = nt.nodes.new("ShaderNodeMix"); mix_escl.data_type = "RGBA"
    mix_escl.inputs["B"].default_value = (0.86, 0.85, 0.80, 1.0)
    nt.links.new(ramp_iris.outputs["Result"], mix_escl.inputs["Factor"])
    nt.links.new(mix_pi.outputs["Result"], mix_escl.inputs["A"])

    # Brillo especular corneal realista (highlight blanco que da vida a la mirada!)
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    luz = Vector((0.38, -0.78, 0.50)).normalized()
    dot_l = nt.nodes.new("ShaderNodeVectorMath"); dot_l.operation = "DOT_PRODUCT"
    dot_l.inputs[1].default_value = tuple(luz)
    nt.links.new(geom.outputs["Normal"], dot_l.inputs[0])

    spec_map = nt.nodes.new("ShaderNodeMapRange")
    spec_map.inputs["From Min"].default_value = 0.94
    spec_map.inputs["From Max"].default_value = 0.985
    nt.links.new(dot_l.outputs["Value"], spec_map.inputs["Value"])

    mix_spec = nt.nodes.new("ShaderNodeMix"); mix_spec.data_type = "RGBA"
    mix_spec.inputs["B"].default_value = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(spec_map.outputs["Result"], mix_spec.inputs["Factor"])
    nt.links.new(mix_escl.outputs["Result"], mix_spec.inputs["A"])

    nt.links.new(mix_spec.outputs["Result"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


def material_piel_facial_clay(nombre: str = "Mat_Piel_Clay") -> bpy.types.Material:
    """Clay facial matcap con trufa felina SDF ultra-nítida sobre `UV_Cara` (0 bordes escalonados)."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 1.0

    # Iluminación Matcap direccional + fresnel suave
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    luz_dir = Vector((0.42, -0.72, 0.55)).normalized()
    dot_key = nt.nodes.new("ShaderNodeVectorMath"); dot_key.operation = "DOT_PRODUCT"
    dot_key.inputs[1].default_value = tuple(luz_dir)
    nt.links.new(geom.outputs["Normal"], dot_key.inputs[0])

    map_key = nt.nodes.new("ShaderNodeMapRange")
    map_key.inputs["From Min"].default_value = -1.0
    map_key.inputs["From Max"].default_value = 1.0
    map_key.inputs["To Min"].default_value = 0.34
    map_key.inputs["To Max"].default_value = 1.04
    nt.links.new(dot_key.outputs["Value"], map_key.inputs["Value"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mul_rim = nt.nodes.new("ShaderNodeMath"); mul_rim.operation = "MULTIPLY"
    mul_rim.inputs[1].default_value = 0.22
    nt.links.new(lw.outputs["Facing"], mul_rim.inputs[0])

    clamp_sp = nt.nodes.new("ShaderNodeMath"); clamp_sp.operation = "MAXIMUM"
    clamp_sp.inputs[1].default_value = 0.0
    nt.links.new(dot_key.outputs["Value"], clamp_sp.inputs[0])
    pow_sp = nt.nodes.new("ShaderNodeMath"); pow_sp.operation = "POWER"
    pow_sp.inputs[1].default_value = 14.0
    nt.links.new(clamp_sp.outputs["Value"], pow_sp.inputs[0])
    mul_sp = nt.nodes.new("ShaderNodeMath"); mul_sp.operation = "MULTIPLY"
    mul_sp.inputs[1].default_value = 0.28
    nt.links.new(pow_sp.outputs["Value"], mul_sp.inputs[0])

    add_l = nt.nodes.new("ShaderNodeMath"); add_l.operation = "ADD"
    nt.links.new(map_key.outputs["Result"], add_l.inputs[0])
    nt.links.new(mul_rim.outputs["Value"], add_l.inputs[1])
    add_tot = nt.nodes.new("ShaderNodeMath"); add_tot.operation = "ADD"
    nt.links.new(add_l.outputs["Value"], add_tot.inputs[0])
    nt.links.new(mul_sp.outputs["Value"], add_tot.inputs[1])

    # Máscara SDF analítica de la trufa felina (triángulo invertido suave) sobre `UV_Cara`
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    uv_node.uv_map = "UV_Cara"
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_node.outputs["UV"], sep.inputs["Vector"])

    # du = |u - 0.5|, dv = v - 0.5
    sub_u = nt.nodes.new("ShaderNodeMath"); sub_u.operation = "SUBTRACT"
    sub_u.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["X"], sub_u.inputs[0])
    du = nt.nodes.new("ShaderNodeMath"); du.operation = "ABSOLUTE"
    nt.links.new(sub_u.outputs["Value"], du.inputs[0])

    dv = nt.nodes.new("ShaderNodeMath"); dv.operation = "SUBTRACT"
    dv.inputs[1].default_value = 0.5
    nt.links.new(sep.outputs["Y"], dv.inputs[0])

    # Borde superior suavemente arqueado: dv + 0.55 * du^2 < 0.175
    du2 = nt.nodes.new("ShaderNodeMath"); du2.operation = "MULTIPLY"
    nt.links.new(du.outputs["Value"], du2.inputs[0]); nt.links.new(du.outputs["Value"], du2.inputs[1])
    curv_top = nt.nodes.new("ShaderNodeMath"); curv_top.operation = "MULTIPLY_ADD"
    curv_top.inputs[1].default_value = 0.55
    nt.links.new(du2.outputs["Value"], curv_top.inputs[0])
    nt.links.new(dv.outputs["Value"], curv_top.inputs[2])
    m_top = nt.nodes.new("ShaderNodeMapRange"); m_top.interpolation_type = "SMOOTHSTEP"
    m_top.inputs["From Min"].default_value = 0.185
    m_top.inputs["From Max"].default_value = 0.145
    nt.links.new(curv_top.outputs["Value"], m_top.inputs["Value"])

    # Borde inferior suave: dv > -0.21
    m_bot = nt.nodes.new("ShaderNodeMapRange"); m_bot.interpolation_type = "SMOOTHSTEP"
    m_bot.inputs["From Min"].default_value = -0.225
    m_bot.inputs["From Max"].default_value = -0.185
    nt.links.new(dv.outputs["Value"], m_bot.inputs["Value"])

    # Costados en V invertida: w(dv) = 0.095 + 0.65 * max(0, dv + 0.21)
    dv_shift = nt.nodes.new("ShaderNodeMath"); dv_shift.operation = "ADD"
    dv_shift.inputs[1].default_value = 0.21
    nt.links.new(dv.outputs["Value"], dv_shift.inputs[0])
    dv_pos = nt.nodes.new("ShaderNodeMath"); dv_pos.operation = "MAXIMUM"
    dv_pos.inputs[1].default_value = 0.0
    nt.links.new(dv_shift.outputs["Value"], dv_pos.inputs[0])
    w_lat = nt.nodes.new("ShaderNodeMath"); w_lat.operation = "MULTIPLY_ADD"
    w_lat.inputs[1].default_value = 0.68
    w_lat.inputs[2].default_value = 0.095
    nt.links.new(dv_pos.outputs["Value"], w_lat.inputs[0])

    # Distancia lateral al contorno: du - w_lat < 0
    d_lat = nt.nodes.new("ShaderNodeMath"); d_lat.operation = "SUBTRACT"
    nt.links.new(du.outputs["Value"], d_lat.inputs[0])
    nt.links.new(w_lat.outputs["Value"], d_lat.inputs[1])
    m_lat = nt.nodes.new("ShaderNodeMapRange"); m_lat.interpolation_type = "SMOOTHSTEP"
    m_lat.inputs["From Min"].default_value = 0.025
    m_lat.inputs["From Max"].default_value = -0.015
    nt.links.new(d_lat.outputs["Value"], m_lat.inputs["Value"])

    m_tb = nt.nodes.new("ShaderNodeMath"); m_tb.operation = "MULTIPLY"
    nt.links.new(m_top.outputs["Result"], m_tb.inputs[0])
    nt.links.new(m_bot.outputs["Result"], m_tb.inputs[1])
    m_trufa = nt.nodes.new("ShaderNodeMath"); m_trufa.operation = "MULTIPLY"
    nt.links.new(m_tb.outputs["Value"], m_trufa.inputs[0])
    nt.links.new(m_lat.outputs["Result"], m_trufa.inputs[1])

    # Mezclar color piel clay con trufa rosada húmeda y almohadillas plantares (`pad_mask` suave!)
    mix_col = nt.nodes.new("ShaderNodeMix"); mix_col.data_type = "RGBA"
    mix_col.inputs["A"].default_value = (0.84, 0.78, 0.72, 1.0)  # Piel clay cálida
    mix_col.inputs["B"].default_value = (0.76, 0.44, 0.46, 1.0)  # Trufa rosada
    nt.links.new(m_trufa.outputs["Value"], mix_col.inputs["Factor"])

    attr_pad = nt.nodes.new("ShaderNodeAttribute")
    attr_pad.attribute_name = "pad_mask"
    map_pad = nt.nodes.new("ShaderNodeMapRange"); map_pad.interpolation_type = "SMOOTHSTEP"
    map_pad.inputs["From Min"].default_value = 0.28
    map_pad.inputs["From Max"].default_value = 0.62
    nt.links.new(attr_pad.outputs["Fac"], map_pad.inputs["Value"])

    mix_pad = nt.nodes.new("ShaderNodeMix"); mix_pad.data_type = "RGBA"
    mix_pad.inputs["B"].default_value = (0.34, 0.24, 0.26, 1.0)  # Almohadillas 3D oscuras nítidas
    nt.links.new(map_pad.outputs["Result"], mix_pad.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], mix_pad.inputs["A"])

    scale_sh = nt.nodes.new("ShaderNodeVectorMath"); scale_sh.operation = "SCALE"
    nt.links.new(mix_pad.outputs["Result"], scale_sh.inputs[0])
    nt.links.new(add_tot.outputs["Value"], scale_sh.inputs["Scale"])
    nt.links.new(scale_sh.outputs["Vector"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


def material_boca_mucosa(nombre: str = "Mat_Boca_Mucosa") -> bpy.types.Material:
    """Mucosa bucal con gradiente real de profundidad (`boca_prof`): encía rosada -> paladar -> garganta oscura."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Strength"].default_value = 1.0

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    luz_dir = Vector((0.35, -0.78, 0.52)).normalized()
    dot_k = nt.nodes.new("ShaderNodeVectorMath"); dot_k.operation = "DOT_PRODUCT"
    dot_k.inputs[1].default_value = tuple(luz_dir)
    nt.links.new(geom.outputs["Normal"], dot_k.inputs[0])

    map_k = nt.nodes.new("ShaderNodeMapRange")
    map_k.inputs["From Min"].default_value = -1.0
    map_k.inputs["From Max"].default_value = 1.0
    map_k.inputs["To Min"].default_value = 0.45
    map_k.inputs["To Max"].default_value = 1.15
    nt.links.new(dot_k.outputs["Value"], map_k.inputs["Value"])

    # Leer atributo `boca_prof` (0=borde labial/encía .. 1=garganta profunda en sombra)
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "boca_prof"

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.08
    cr.elements[0].color = (0.72, 0.34, 0.38, 1.0)    # encía y vestíbulo labial rosado
    # Modificar elements[-1] ANTES de insertar intermedios para no dejar un blanco en 1.0!
    cr.elements[1].position = 0.82
    cr.elements[1].color = (0.035, 0.008, 0.012, 1.0)  # faringe/garganta profunda oscura real!
    e1 = cr.elements.new(0.42)
    e1.color = (0.34, 0.09, 0.11, 1.0)                # paladar duro y piso medio en semisombra
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])

    scale_sh = nt.nodes.new("ShaderNodeVectorMath"); scale_sh.operation = "SCALE"
    nt.links.new(ramp.outputs["Color"], scale_sh.inputs[0])
    nt.links.new(map_k.outputs["Result"], scale_sh.inputs["Scale"])
    nt.links.new(scale_sh.outputs["Vector"], emi.inputs["Color"])
    nt.links.new(emi.outputs["Emission"], out.inputs["Surface"])
    return mat


def material_piel_rayosx(nombre: str = "Mat_Piel_RayosX") -> bpy.types.Material:
    """Material translúcido Fresnel para auditar el calce exacto de la piel sobre huesos y músculos."""
    mat = bpy.data.materials.new(nombre)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    trn = nt.nodes.new("ShaderNodeBsdfTransparent")
    emi = nt.nodes.new("ShaderNodeEmission")
    emi.inputs["Color"].default_value = (0.78, 0.90, 0.98, 1.0)
    emi.inputs["Strength"].default_value = 1.05

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.42
    map_a = nt.nodes.new("ShaderNodeMapRange")
    map_a.clamp = True
    map_a.inputs["From Min"].default_value = 0.0
    map_a.inputs["From Max"].default_value = 1.0
    map_a.inputs["To Min"].default_value = 0.18
    map_a.inputs["To Max"].default_value = 0.78
    nt.links.new(lw.outputs["Facing"], map_a.inputs["Value"])
    nt.links.new(map_a.outputs["Result"], mix.inputs["Fac"])
    nt.links.new(trn.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emi.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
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
    s.cycles.transparent_max_bounces = 6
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


def ejecutar_fase1(solo: str = "todo", filtro_poses: list[str] | None = None,
                   rom: bool = False, articulaciones: list[str] | None = None,
                   sin_video: bool = False, strict: bool = True):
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

    # 3. Validación articular ROM + métricas bloqueantes + reporte Gate 1
    if rom or solo == "rom":
        res_gate1 = {
            "ciclos_dependencia": ROM.verificar_cero_ciclos_dependencia(arm),
            "cinematica_osea": ROM.auditar_cinematica_osea(
                arm, por_hueso, articulaciones_rom=articulaciones,
            ),
        }
        _, rep1 = ROM.guardar_reporte_gate(1, "fase_01_esqueleto", res_gate1)
        ROM.generar_hojas_rom(s, arm, fase=1, subcarpeta="fase_01_esqueleto", articulaciones=articulaciones)
        if not sin_video:
            ROM.generar_reel_rom_mp4(s, arm, todos_objs, fase=1, articulaciones=articulaciones)
        if strict and rep1["status"] == "FAIL":
            raise RuntimeError(
                f"Gate 1 FAIL ({rep1['resumen']['failed']} checks fallados: "
                f"{', '.join(rep1['resumen']['checks_fallados'])})"
            )


def ejecutar_fase2(solo: str = "todo", rom: bool = False,
                   articulaciones: list[str] | None = None,
                   sin_video: bool = False, strict: bool = True):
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
            if strict or not rom:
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

    # 3. Validación articular ROM muscular + regresión Gate 1 + reporte Gate 2
    if rom or solo == "rom":
        res_gate2 = {
            "ciclos_dependencia": ROM.verificar_cero_ciclos_dependencia(arm),
            "regresion_gate1_osea": ROM.auditar_cinematica_osea(
                arm, por_hueso, articulaciones_rom=articulaciones,
            ),
            "cinematica_muscular": ROM.auditar_cinematica_muscular(
                arm, info_mus["malla"], por_hueso,
            ),
        }
        _, rep2 = ROM.guardar_reporte_gate(2, "fase_02_musculos", res_gate2)
        ROM.generar_hojas_rom(s, arm, fase=2, subcarpeta="fase_02_musculos", articulaciones=articulaciones)
        if not sin_video:
            ROM.generar_reel_rom_mp4(s, arm, objs_esq, fase=2, articulaciones=articulaciones)
        if strict and rep2["status"] == "FAIL":
            raise RuntimeError(
                f"Gate 2 FAIL ({rep2['resumen']['failed']} checks fallados: "
                f"{', '.join(rep2['resumen']['checks_fallados'])})"
            )


def ejecutar_fase3(solo: str = "todo"):
    print("=" * 72)
    print("GATE 3 · CABEZA, MANDÍBULA, OJOS Y OREJAS DE ALTA PRECISIÓN (CatFACS)")
    print("=" * 72)
    A.validar_anatomia(verbose=False)

    s = limpiar_escena()
    configurar_playblast(s, ancho=800, alto=450, muestras=4)

    col_rig = bpy.data.collections.new("00_Rig")
    col_cab = bpy.data.collections.new("03_Cabeza_Hero")
    s.collection.children.link(col_rig)
    s.collection.children.link(col_cab)

    arm = R.construir_rig_esqueleto(col_rig, None)
    # Registrar propiedades CatFACS ANTES de crear Mat_Ojo_Hero para que los drivers de pupila enlacen al instante!
    F.registrar_props_catfacs(arm)

    # Paleta clay anatómica nítida para auditar volúmenes faciales, narinas, orejas y boca
    mats_cab = {
        "cabeza": [
            material_piel_facial_clay("Mat_Piel_Clay"),                                             # 0: Piel clay + trufa SDF
            material_matcap("Mat_Trufa",        (0.76, 0.44, 0.46), especular=0.50, fresnel=0.25),  # 1: Trufa húmeda
            material_matcap("Mat_Oreja_In",     (0.86, 0.64, 0.62), especular=0.18, fresnel=0.20),  # 2: Concha auricular
            material_matcap("Mat_Extra",        (0.70, 0.65, 0.60), especular=0.20, fresnel=0.18),  # 3
            material_boca_mucosa("Mat_Boca_Mucosa"),                                                # 4: Encía/paladar/garganta
            material_matcap("Mat_Delineado",    (0.14, 0.12, 0.12), especular=0.28, fresnel=0.15),  # 5: Labio palpebral
            material_matcap("Mat_Narina_Int",   (0.14, 0.06, 0.07), especular=0.08, fresnel=0.04),  # 6: Narinas 3D huecas
        ],
        "ojo":        material_ojo_catfacs(arm, "Mat_Ojo_Hero"),
        "nictitante": material_matcap("Mat_Nictitante", (0.90, 0.74, 0.75), especular=0.35, fresnel=0.22),
        "diente":     material_matcap("Mat_Diente",     (0.97, 0.96, 0.92), especular=0.45, fresnel=0.18),
        "lengua":     material_matcap("Mat_Lengua",     (0.84, 0.42, 0.46), especular=0.35, fresnel=0.22),
        "vibrisa":    material_matcap("Mat_Vibrisa",    (0.95, 0.95, 0.93), especular=0.20, fresnel=0.15),
    }

    partes = C.construir_cabeza(col_cab, mats_cab)
    F.conectar_rig_facial(arm, partes)

    n_quads = len(partes["cabeza"].data.polygons)
    print(f"Cabeza_Piel: {n_quads} caras pre-Subsurf + Oreja_Hero.L/.R + Ojos + Nictitantes + 30 Dientes + Lengua + Vibrisas")

    # Pruebas automáticas bloqueantes de Gate 3
    desv_craneo = F.verificar_aislamiento_craneo(arm, partes["cabeza"])
    print(f"[OK] Aislamiento craneal bajo los 7 EADs extremos: desplazamiento máx. = {desv_craneo * 1000:.6f} mm (0,000 mm!)")
    info_boca = F.verificar_boca_sin_penetraciones(arm, partes)
    print(f"[OK] Boca en bufido máximo: apertura ~{info_boca['apertura_estimada_mm']:.1f} mm, verts lengua fuera = {info_boca['verts_lengua_lejos']}")

    # Verificar que los drivers de Shape Keys (AU143 blink + AU9_10 snarl) y pupila realmente evalúan en vivo!
    sks = partes["cabeza"].data.shape_keys.key_blocks
    b_co = [v.co.copy() for v in sks["Basis"].data]
    n_blink = sum(1 for i, p in enumerate(b_co) if (sks["AU143_blink_L"].data[i].co - p).length > 1e-4)
    d_blink = max((sks["AU143_blink_L"].data[i].co - p).length for i, p in enumerate(b_co)) * 1000.0
    d_snarl = max((sks["AU9_10_snarl"].data[i].co - p).length for i, p in enumerate(b_co)) * 1000.0
    assert n_blink >= 40 and d_blink >= 6.0, f"AU143_blink_L insuficiente: {n_blink} verts, {d_blink:.2f} mm"
    assert d_snarl >= 3.5, f"AU9_10_snarl insuficiente: {d_snarl:.2f} mm"

    mat_ojo = mats_cab["ojo"]
    F.aplicar_expresion(arm, {"pupil_dilation": 0.15})
    deps = bpy.context.evaluated_depsgraph_get()
    va_slit = [n for n in mat_ojo.evaluated_get(deps).node_tree.nodes if n.type == "VALUE"][0].outputs[0].default_value
    F.aplicar_expresion(arm, {"pupil_dilation": 0.95})
    deps = bpy.context.evaluated_depsgraph_get()
    va_wide = [n for n in mat_ojo.evaluated_get(deps).node_tree.nodes if n.type == "VALUE"][0].outputs[0].default_value
    assert va_slit < 0.0020 and va_wide > 0.0050, f"Driver pupila no evaluó: slit={va_slit:.5f}, wide={va_wide:.5f}"
    print(f"[OK] Drivers vivos verificados: AU143_blink ({n_blink} verts, {d_blink:.1f} mm), AU9_10_snarl ({d_snarl:.1f} mm), pupila ({va_slit*1000:.2f} -> {va_wide*1000:.2f} mm)")

    os.makedirs(RENDER_DIR, exist_ok=True)
    F.reset_facial(arm)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "gato_fase3_cabeza.blend"))

    # Helper para renderizar 6 estados/ángulos sobre una hoja 3x2
    cam_data = bpy.data.cameras.new("Cam_Facial")
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 5.0
    cam = bpy.data.objects.new("Cam_Facial", cam_data)
    s.collection.objects.link(cam)
    s.camera = cam

    def render_matriz_6(prefijo: str, paneles: list[tuple[str, str, dict | str, Vector, Vector, float]]):
        rutas = []
        for idx, (nom, etq, expr, ctr, dvec, esc) in enumerate(paneles, start=1):
            F.aplicar_expresion(arm, expr)
            _configurar_estampa(s, etq)
            d = dvec.normalized()
            cam.location = ctr + d * 0.9
            cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
            cam_data.ortho_scale = esc
            ruta = os.path.join(RENDER_DIR, f"{prefijo}_{idx:02d}_{nom}.png")
            s.render.filepath = ruta
            bpy.ops.render.render(write_still=True)
            rutas.append(ruta)
        s.render.use_stamp = False
        hoja = os.path.join(RENDER_DIR, f"{prefijo}_hoja.png")
        _componer_grilla(hoja, rutas, cols=3, w=640, h=360)
        _archivar_revision("fase_03_cabeza_facs", hoja)
        print(f"Hoja generada y archivada: {hoja}")
        return hoja

    c_cab = Vector((0.0, -0.246, 0.314))
    c_hoc = Vector((0.0, -0.286, 0.286))

    # 1. Hoja 360° de anatomía cefálica en reposo (incluyendo Bolsa de Henry y Narinas 3D)
    if solo in ("todo", "360"):
        render_matriz_6("fase3_cabeza_360", [
            ("frente",     "Cabeza 360 · Frente",                       "neutra", c_cab, Vector((0.0, -1.0,  0.04)), 0.205),
            ("34_izq",     "Cabeza 360 · 3/4 Frontal Izq",              "neutra", c_cab, Vector((0.68,-0.72, 0.14)), 0.210),
            ("perfil",     "Cabeza 360 · Perfil Izquierdo",             "neutra", c_cab, Vector((1.0,  0.0,  0.02)), 0.215),
            ("tras_oreja", "Cabeza 360 · 3/4 Trasero (Bolsa de Henry)", "neutra", c_cab + Vector((0, 0.008, 0.008)), Vector((0.76, 0.65, 0.20)), 0.205),
            ("dorsal",     "Cabeza 360 · Dorsal (Arcos / Orejas)",      "neutra", c_cab, Vector((0.0, -0.10, 1.00)), 0.205),
            ("narinas",    "Cabeza 360 · Close-up Trufa y Narinas 3D",  "neutra", c_hoc, Vector((0.22,-0.96, 0.08)), 0.068),
        ])

    # 2. Hoja matriz de los 7 Ear Action Descriptors (CatFACS) — 0,000 mm deformación craneal!
    if solo in ("todo", "orejas"):
        render_matriz_6("fase3_orejas_catfacs", [
            ("ead101", "EAD101 · Adelante (Alerta)",             {"EAD101_L": 1.0, "EAD101_R": 1.0}, c_cab, Vector((0.26,-0.95, 0.12)), 0.215),
            ("ead102", "EAD102 · Aductor (Juntas)",              {"EAD102_L": 1.0, "EAD102_R": 1.0}, c_cab, Vector((0.0, -1.0,  0.08)), 0.215),
            ("ead103", "EAD103 · Airplane Ears (Bolsa Henry)",   {"EAD103_L": 1.0, "EAD103_R": 1.0}, c_cab, Vector((0.20,-0.97, 0.12)), 0.215),
            ("ead104", "EAD104 · Radar 135 deg (Asimetrico .R)", {"EAD101_L": 0.6, "EAD104_R": 1.0}, c_cab, Vector((0.0, -1.0,  0.10)), 0.215),
            ("ead1056","EAD105+106 · Caidas / Atras",            {"EAD105_L": 0.7, "EAD106_L": 0.8, "EAD105_R": 0.7, "EAD106_R": 0.8}, c_cab, Vector((0.68,-0.72, 0.16)), 0.215),
            ("ead107", "EAD107 · Constrictor + Radar Trasero",   {"EAD104_L": 0.9, "EAD107_L": 1.0, "EAD103_R": 0.9}, c_cab, Vector((0.55, 0.82, 0.22)), 0.215),
        ])

    # 3. Hoja matriz de 6 expresiones completas CatFACS (ojos, pupila, tercer párpado, bigotes, boca)
    if solo in ("todo", "expresiones"):
        render_matriz_6("fase3_expresiones_catfacs", [
            ("alerta",  "Alerta · Pupila rendija + AU201",       "alerta_curiosa",           c_cab, Vector((0.22,-0.96, 0.08)), 0.210),
            ("caza",    "Caza · Pupila dilatada + AU201 max",    "caza_pupila_dilatada",     c_cab, Vector((0.22,-0.96, 0.08)), 0.210),
            ("squint",  "Confianza · AU47 + Tercer Parpado",     "parpadeo_lento_confianza", c_cab, Vector((0.22,-0.96, 0.08)), 0.210),
            ("siesta",  "Siesta · AU143 Parpadeo Completo",      "ojos_cerrados_siesta",     c_cab, Vector((0.26,-0.95, 0.08)), 0.210),
            ("maullido","Maullido · AU26 + Lengua",              "maullido",                 c_cab, Vector((0.35,-0.92, 0.06)), 0.210),
            ("bufido",  "Bufido · AU27 + AU9/10 + EAD103 + AU200","bufido_defensivo",        c_cab, Vector((0.32,-0.94, 0.06)), 0.210),
        ])

    # 4. Hoja close-ups de boca abierta (verificando 0 efecto trampilla, dientes, encías, paladar y lengua)
    if solo in ("todo", "boca"):
        c_boca = c_cab + Vector((0.0, -0.012, -0.030))
        render_matriz_6("fase3_boca_detalle", [
            ("buf_frente", "Bufido · Frente (Colmillos/Encia)",  "bufido_defensivo", c_boca, Vector((0.0, -1.0,  0.00)), 0.195),
            ("buf_34",     "Bufido · 3/4 (Comisura/Mejilla)",    "bufido_defensivo", c_boca, Vector((0.66,-0.74, 0.05)), 0.200),
            ("buf_perfil", "Bufido · Perfil (Mandibula TMJ)",    "bufido_defensivo", c_boca, Vector((1.0,  0.0,  0.00)), 0.205),
            ("bostezo_34", "Bostezo Maximo · AU27 + Lengua",     "bostezo",          c_boca + Vector((0, 0, -0.004)), Vector((0.55,-0.82, 0.04)), 0.210),
            ("maull_34",   "Maullido · AU26 Apertura Suave",     "maullido",         c_boca + Vector((0, 0,  0.008)), Vector((0.50,-0.86, 0.04)), 0.185),
            ("paladar",    "Interior Bucal · Paladar/Dientes",   "bostezo",          c_hoc + Vector((0,  0.005, -0.020)), Vector((0.18,-0.94,-0.22)), 0.130),
        ])


def ejecutar_fase4(solo: str = "todo", rom: bool = False,
                   articulaciones: list[str] | None = None,
                   sin_video: bool = False, strict: bool = True):
    print("=" * 72)
    print("GATE 4 · FASCIA, PIEL HERO UNIFICADA Y SKIN-SLIDING (CLAY SIN PELO)")
    print("=" * 72)
    A.validar_anatomia(verbose=False)

    s = limpiar_escena()
    configurar_playblast(s, ancho=800, alto=450, muestras=4)

    col_entorno = bpy.data.collections.new("00_Entorno")
    col_rig = bpy.data.collections.new("00_Rig")
    col_esq = bpy.data.collections.new("01_Esqueleto")
    col_mus = bpy.data.collections.new("02_Musculos")
    col_aux = bpy.data.collections.new("03_Cabeza_Aux")
    col_piel = bpy.data.collections.new("04_Piel")
    for c in (col_entorno, col_rig, col_esq, col_mus, col_aux, col_piel):
        s.collection.children.link(c)

    agregar_piso_grilla(col_entorno)

    # 1. Capas internas: Esqueleto (Fase 1) + Rig (Fase 1B) + 56 Músculos vivos (Fase 2)
    mats_esq = [
        material_matcap("Mat_Hueso",     (0.88, 0.84, 0.74), especular=0.30, fresnel=0.22),
        material_matcap("Mat_Cartilago", (0.62, 0.78, 0.85), especular=0.20, fresnel=0.25),
        material_matcap("Mat_Diente_Esq",(0.97, 0.96, 0.93), especular=0.45, fresnel=0.18),
        material_matcap("Mat_Ojo_Ref",   (0.42, 0.82, 0.48), especular=0.35, fresnel=0.25),
    ]
    mats_mus = [
        material_musculo_fibras("Mat_Musculo"),
        material_matcap("Mat_Tendon", (0.86, 0.83, 0.77), especular=0.38, fresnel=0.28),
    ]
    por_hueso = E.construir_esqueleto(col_esq, mats_esq)
    arm = R.construir_rig_esqueleto(col_rig, por_hueso)
    objs_esq = [o for lista in por_hueso.values() for o in lista]

    info_mus = M.construir_musculos(col_mus, arm, mats_mus)
    objs_mus = [info_mus["malla"]]
    objs_ecorche = objs_esq + objs_mus

    # 2. Registrar propiedades CatFACS antes de crear Mat_Ojo_Hero y construir Piel Hero unificada
    F.registrar_props_catfacs(arm)
    mats_piel = {
        "cabeza": [
            material_piel_facial_clay("Mat_Piel_Clay"),                                             # 0: Piel clay + trufa SDF
            material_matcap("Mat_Trufa",        (0.76, 0.44, 0.46), especular=0.50, fresnel=0.25),  # 1: Trufa
            material_matcap("Mat_Oreja_In",     (0.86, 0.64, 0.62), especular=0.18, fresnel=0.20),  # 2: Concha auricular
            material_matcap("Mat_Almohadilla",  (0.32, 0.24, 0.26), especular=0.30, fresnel=0.15),  # 3: Almohadillas 3D!
            material_boca_mucosa("Mat_Boca_Mucosa"),                                                # 4: Mucosa bucal
            material_matcap("Mat_Delineado",    (0.14, 0.12, 0.12), especular=0.28, fresnel=0.15),  # 5: Labio palpebral
            material_matcap("Mat_Narina_Int",   (0.14, 0.06, 0.07), especular=0.08, fresnel=0.04),  # 6: Narinas 3D
        ],
        "ojo":        material_ojo_catfacs(arm, "Mat_Ojo_Hero"),
        "nictitante": material_matcap("Mat_Nictitante", (0.90, 0.74, 0.75), especular=0.35, fresnel=0.22),
        "diente":     material_matcap("Mat_Diente",     (0.97, 0.96, 0.92), especular=0.45, fresnel=0.18),
        "lengua":     material_matcap("Mat_Lengua",     (0.84, 0.42, 0.46), especular=0.35, fresnel=0.22),
        "vibrisa":    material_matcap("Mat_Vibrisa",    (0.95, 0.95, 0.93), especular=0.20, fresnel=0.15),
    }

    partes = PI.construir_piel_hero(col_piel, col_aux, mats_piel, objs_ecorche=objs_ecorche)
    piel = partes["piel"]
    D.conectar_deformacion_completa(arm, partes, col_musculos=col_mus)

    # 3. Verificaciones automáticas bloqueantes de Gate 4
    topo = PI.validar_topologia_piel(piel)
    print(f"[OK] Topología Gato_Hero_Piel: {topo['n_faces']} caras ({topo['n_quads']} quads), "
          f"no_manifold={topo['no_manifold']}, sueltos={topo['sueltos']}, z_min={topo['z_min_mm']:.2f} mm, UVs={topo['uvs']}")

    desv_craneo = F.verificar_aislamiento_craneo(arm, piel)
    print(f"[OK] Aislamiento craneal en malla unificada (7 EADs): {desv_craneo * 1000:.6f} mm (0,000 mm!)")

    # Verificar estiramiento de aristas en 5 poses extremas (0 vértices explotados!)
    print("Validando estiramiento de aristas y PSD en poses extremas:")
    for nom_p, fn_p in (
        ("sentado",      P.pose_02_sentado_clasico),
        ("enroscado",    P.pose_06_durmiendo_enroscado),
        ("estiramiento", P.pose_08_estiramiento_delantero),
        ("acecho",       P.pose_10_acecho_agazapado),
        ("salto_vuelo",  P.pose_12_salto_vuelo),
    ):
        fn_p(arm, objs_esq)
        p99, mx = D.medir_estiramiento_aristas(piel)
        lim_p99 = 2.90 if nom_p == "salto_vuelo" else 2.35
        if strict or not rom:
            assert p99 < lim_p99 and mx < 10.0, f"Estiramiento excesivo en {nom_p}: p99={p99:.2f}x, max={mx:.2f}x"
        print(f"  {nom_p:14s}: p99={p99:.2f}x, max={mx:.2f}x")

    P.reposo(arm)
    F.reset_facial(arm)

    # Ocultar Esqueleto y Músculos del render (siguen activos en viewport/depsgraph para Skin_Slide_Musculos!)
    objs_vis_piel = [piel, partes["oreja_l"], partes["oreja_r"], partes["ojo_l"], partes["ojo_r"],
                     partes["nict_l"], partes["nict_r"], partes["lengua"], partes["dientes_sup"],
                     partes["dientes_inf"], partes["vibrisas"]]

    def _modo_render(mostrar_piel: bool, mostrar_ecorche: bool):
        for o in objs_vis_piel:
            o.hide_render = not mostrar_piel
        for o in objs_ecorche:
            o.hide_render = not mostrar_ecorche

    _modo_render(mostrar_piel=True, mostrar_ecorche=False)

    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(RENDER_DIR, "gato_fase4_piel.blend"))
    print(f"Escena guardada: {os.path.join(RENDER_DIR, 'gato_fase4_piel.blend')}")

    # 4. Hoja de contacto 6-up en reposo (clay sin pelo + close-ups escápula/patas/Aquiles/almohadillas)
    if solo in ("todo", "reposo"):
        P.reposo(arm)
        P.asentar_en_piso(arm, [piel], 0.0005)
        c_cuerpo = Vector((0.0, 0.03, 0.175))
        vistas_rep = [
            ("lado_izq",     c_cuerpo, Vector((1.0,  0.0,  0.0)),  0.90),
            ("tres_cuartos", c_cuerpo, Vector((0.72,-0.68, 0.30)), 0.86),
            ("frente",       Vector((0.0, 0.0, 0.190)), Vector((0.0, -1.0, 0.02)), 0.62),
            ("dorsal",       Vector((0.0, 0.04, 0.18)), Vector((0.0,  0.0,  1.0)), 0.96),
            ("hombro_pata",  Vector((0.025,-0.120, 0.130)), Vector((0.80,-0.58, 0.18)), 0.34),
            ("muslo_aquiles",Vector((0.028, 0.135, 0.130)), Vector((0.86, 0.48, 0.14)), 0.32),
        ]
        etq_rep = [
            "Piel Clay Reposo · Perfil Izquierdo",
            "Piel Clay Reposo · 3/4 Frontal",
            "Piel Clay Reposo · Frente",
            "Piel Clay Reposo · Dorsal (Escapulas / Cintura)",
            "Piel Clay · Close-up Hombro, Codo y Pata Delantera",
            "Piel Clay · Close-up Muslo, Tendon Aquiles y Pata Trasera",
        ]
        hoja_rep = renderizar_hoja_6up(s, "fase4_piel_reposo", vistas_rep, etiquetas=etq_rep)
        _archivar_revision("fase_04_piel", hoja_rep)
        print(f"Hoja piel reposo: {hoja_rep}")

        # 4B. Hoja de auditoría Rayos X (Piel translúcida encima del Esqueleto + 56 Músculos reales!)
        mat_rx = material_piel_rayosx("Mat_Piel_RayosX")
        mats_orig = list(piel.data.materials)
        for i_m in range(len(piel.data.materials)):
            piel.data.materials[i_m] = mat_rx
        for o in objs_vis_piel:
            o.hide_render = (o is not piel)
        for o in objs_ecorche:
            o.hide_render = False
        etq_rx = [
            "Calce Ecorche (Rayos X) · Perfil Izquierdo",
            "Calce Ecorche (Rayos X) · 3/4 Frontal",
            "Calce Ecorche (Rayos X) · Frente",
            "Calce Ecorche (Rayos X) · Dorsal",
            "Calce Ecorche (Rayos X) · Hombro y Pata Delantera",
            "Calce Ecorche (Rayos X) · Muslo, Aquiles y Pata Trasera",
        ]
        hoja_rx = renderizar_hoja_6up(s, "fase4_calce_ecorche", vistas_rep, etiquetas=etq_rx)
        _archivar_revision("fase_04_piel", hoja_rx)
        print(f"Hoja calce Ecorche (Rayos X): {hoja_rx}")
        for i_m, m_o in enumerate(mats_orig):
            piel.data.materials[i_m] = m_o
        _modo_render(mostrar_piel=True, mostrar_ecorche=False)

    # 5. Hoja diagnóstica Skin-Slide / Écorché lado a lado + almohadillas 3D
    if solo in ("todo", "reposo", "skinslide"):
        cam_data = bpy.data.cameras.new("Cam_SkinSlide")
        cam_data.type = "ORTHO"
        cam_data.clip_start = 0.005
        cam_data.clip_end = 10.0
        cam = bpy.data.objects.new("Cam_SkinSlide", cam_data)
        s.collection.objects.link(cam)
        s.camera = cam

        def _snap(nom: str, etq: str, ctr: Vector, dvec: Vector, esc: float) -> str:
            _configurar_estampa(s, etq)
            d = dvec.normalized()
            cam.location = ctr + d * 1.6
            cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
            cam_data.ortho_scale = esc
            ruta = os.path.join(RENDER_DIR, f"fase4_ss_{nom}.png")
            s.render.filepath = ruta
            bpy.ops.render.render(write_still=True)
            return ruta

        rutas_ss = []
        # Acecho (escápulas visibles): Clay vs Écorché
        P.pose_10_acecho_agazapado(arm, [piel])
        mn, mx = _bbox_evaluada([piel])
        ctr_a = (mn + mx) * 0.5
        _modo_render(True, False)
        rutas_ss.append(_snap("acecho_clay", "Acecho · Piel Clay (Escapulas / Skin-Slide)", ctr_a, Vector((0.76,-0.64, 0.36)), 0.72))
        _modo_render(False, True)
        rutas_ss.append(_snap("acecho_eco",  "Acecho · Ecorche Interno (Referencia)",       ctr_a, Vector((0.76,-0.64, 0.36)), 0.72))

        # Sentado clásico (pliegue muslo-abdomen): Clay vs Écorché
        P.pose_02_sentado_clasico(arm, [piel])
        mn, mx = _bbox_evaluada(objs_vis_piel)
        ctr_s = (mn + mx) * 0.5
        _modo_render(True, False)
        rutas_ss.append(_snap("sentado_clay", "Sentado · Piel Clay (Pliegue Muslo-Abdomen)", ctr_s, Vector((0.88,-0.45, 0.22)), 0.72))
        _modo_render(False, True)
        rutas_ss.append(_snap("sentado_eco",  "Sentado · Ecorche Interno (Referencia)",      ctr_s, Vector((0.88,-0.45, 0.22)), 0.72))

        # Salto vuelo (extensión tendón de Aquiles) + Close-up plantar almohadillas 3D (ocultando el piso!)
        P.pose_12_salto_vuelo(arm, [piel])
        mn, mx = _bbox_evaluada(objs_vis_piel)
        ctr_v = (mn + mx) * 0.5
        _modo_render(True, False)
        rutas_ss.append(_snap("vuelo_clay", "Salto Vuelo · Piel Clay (Extension / Aquiles)", ctr_v, Vector((0.92,-0.38, 0.16)), 1.08))

        # Close-up inferior de patas y almohadillas 3D en reposo (ocultando el suelo solo para esta toma!)
        P.reposo(arm)
        P.asentar_en_piso(arm, [piel], 0.0005)
        for o_ent in col_entorno.objects:
            o_ent.hide_render = True
        rutas_ss.append(_snap("pads", "Close-up Plantar · 4 Dedos y Almohadillas 3D",
                              Vector((0.026, -0.117, 0.006)), Vector((0.08, -0.05, -1.0)), 0.095))
        for o_ent in col_entorno.objects:
            o_ent.hide_render = False

        s.render.use_stamp = False
        hoja_ss = os.path.join(RENDER_DIR, "fase4_skinslide_detalle_hoja.png")
        _componer_grilla(hoja_ss, rutas_ss, cols=3, w=640, h=360)
        _archivar_revision("fase_04_piel", hoja_ss)
        print(f"Hoja Skin-Slide / detalle: {hoja_ss}")

    # 6. Catálogo 4x4 de las 16 poses en Piel Clay + 4 hojas multi-ángulo de 8 poses clave
    if solo in ("todo", "poses"):
        _modo_render(True, False)
        cam_data = bpy.data.cameras.new("Cam_Piel_Poses")
        cam_data.type = "ORTHO"
        cam_data.clip_start = 0.005
        cam_data.clip_end = 10.0
        cam = bpy.data.objects.new("Cam_Piel_Poses", cam_data)
        s.collection.objects.link(cam)
        s.camera = cam

        pares_detalle = {
            "02_sentado_clasico", "04_esfinge_pan",
            "06_durmiendo_enroscado", "07_panza_arriba",
            "08_estiramiento_delantero", "10_acecho_agazapado",
            "12_salto_vuelo", "14_caminata_paso",
        }
        rutas_por_id = {}
        rutas_hero_34 = []

        for pid, titulo, fn_pose, modo_cam3 in P.CATALOGO_16_POSES:
            fn_pose(arm, [piel])
            mn, mx = _bbox_evaluada(objs_vis_piel)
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

            angulos = [("34", centro, Vector((0.76, -0.66, 0.34)), esc_34, f"Clay · {titulo} · 3/4")]
            if pid in pares_detalle:
                angulos = [
                    ("lado", centro, Vector((1.0, 0.0, 0.0)),     esc_lado, f"Clay · {titulo} · Perfil"),
                    ("34",   centro, Vector((0.76, -0.66, 0.34)), esc_34,   f"Clay · {titulo} · 3/4"),
                    ("ang3", centro, cam3_dir,                    esc_3,    f"Clay · {titulo} · {cam3_etq}"),
                ]

            imgs = {}
            for suf_a, ctr, dvec, esc, etq in angulos:
                _configurar_estampa(s, etq)
                d = dvec.normalized()
                cam.location = ctr + d * 1.8
                cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
                cam_data.ortho_scale = esc
                ruta = os.path.join(RENDER_DIR, f"fase4_pose_{pid}_{suf_a}.png")
                s.render.filepath = ruta
                bpy.ops.render.render(write_still=True)
                imgs[suf_a] = ruta

            rutas_por_id[pid] = imgs
            rutas_hero_34.append(imgs["34"])
            print(f"  [OK] Clay {titulo}")

        s.render.use_stamp = False

        mosaico = os.path.join(RENDER_DIR, "fase4_piel_16_poses.png")
        _componer_grilla(mosaico, rutas_hero_34, cols=4, w=480, h=270)
        _archivar_revision("fase_04_piel", mosaico)
        print(f"Mosaico Piel Clay 16 poses: {mosaico}")

        bloques = [
            ("A_sentado_esfinge",     "02_sentado_clasico",        "04_esfinge_pan"),
            ("B_enroscado_panza",     "06_durmiendo_enroscado",    "07_panza_arriba"),
            ("C_estiramiento_acecho", "08_estiramiento_delantero", "10_acecho_agazapado"),
            ("D_salto_caminata",      "12_salto_vuelo",            "14_caminata_paso"),
        ]
        for suf_b, id_a, id_b in bloques:
            imgs_b = [
                rutas_por_id[id_a]["lado"], rutas_por_id[id_a]["34"], rutas_por_id[id_a]["ang3"],
                rutas_por_id[id_b]["lado"], rutas_por_id[id_b]["34"], rutas_por_id[id_b]["ang3"],
            ]
            hoja_b = os.path.join(RENDER_DIR, f"fase4_piel_{suf_b}_hoja.png")
            _componer_grilla(hoja_b, imgs_b, cols=3, w=640, h=360)
            _archivar_revision("fase_04_piel", hoja_b)
            print(f"Hoja Piel Clay {suf_b}: {hoja_b}")

    # 7. Validación articular ROM Piel + Rayos X + regresión acumulada Gates 1-3 + reporte Gate 4
    if rom or solo == "rom":
        res_gate4 = {
            "ciclos_dependencia": ROM.verificar_cero_ciclos_dependencia(arm),
            "regresion_gate1_osea": ROM.auditar_cinematica_osea(
                arm, por_hueso, articulaciones_rom=articulaciones,
            ),
            "regresion_gate2_muscular": ROM.auditar_cinematica_muscular(
                arm, info_mus["malla"], por_hueso,
            ),
            "regresion_gate3_facial": {
                "aislamiento_craneo_ead": ROM._check(
                    round(desv_craneo * 1000.0, 6), "< 0.01 mm", desv_craneo * 1000.0 < 0.01,
                    f"desv_max={desv_craneo * 1000.0:.6f} mm",
                ),
            },
            "piel_y_deformacion": ROM.auditar_piel_y_deformacion(
                arm, piel, info_mus["malla"], objs_esq,
            ),
        }
        _, rep4 = ROM.guardar_reporte_gate(4, "fase_04_piel", res_gate4)

        mat_rx_rom = bpy.data.materials.get("Mat_Piel_RayosX") or material_piel_rayosx("Mat_Piel_RayosX")
        mats_orig_rom = list(piel.data.materials)

        def _modo_clay_rx(usar_rx: bool):
            if usar_rx:
                for i_m in range(len(piel.data.materials)):
                    piel.data.materials[i_m] = mat_rx_rom
                for o in objs_vis_piel:
                    o.hide_render = (o is not piel)
                for o in objs_ecorche:
                    o.hide_render = False
            else:
                for i_m, m_o in enumerate(mats_orig_rom):
                    piel.data.materials[i_m] = m_o
                _modo_render(mostrar_piel=True, mostrar_ecorche=False)

        try:
            ROM.generar_hojas_rom(
                s, arm, fase=4, subcarpeta="fase_04_piel",
                articulaciones=articulaciones, modo_clay_rx=_modo_clay_rx,
            )
            if not sin_video:
                ROM.generar_reel_rom_mp4(
                    s, arm, [piel], fase=4,
                    articulaciones=articulaciones, modo_clay_rx=_modo_clay_rx,
                )
        finally:
            _modo_clay_rx(False)

        if strict and rep4["status"] == "FAIL":
            raise RuntimeError(
                f"Gate 4 FAIL ({rep4['resumen']['failed']} checks fallados: "
                f"{', '.join(rep4['resumen']['checks_fallados'])})"
            )


# ================================================================================================
# FASE 5 · MOTOR DE MECÁNICAS FELINAS (GATE 5: HOJAS CRONOLÓGICAS + PLAYBLAST CLAY|ÉCORCHÉ + AUDITORÍA)
# ================================================================================================
def ejecutar_fase5(solo: str = "todo",
                   sin_video: bool = False,
                   strict: bool = True,
                   bloque: str = "todos"):
    """Construye el gato completo + valida y renderiza las 16 mecánicas felinas (4 bloques) y capa de vida."""
    print("=" * 72)
    print("GATE 5 · MOTOR DE MECÁNICAS FELINAS (16 COMPORTAMIENTOS EN 4 BLOQUES)")
    print("=" * 72)

    s = limpiar_escena()
    col_rig = bpy.data.collections.new("00_Rig");           s.collection.children.link(col_rig)
    col_esq = bpy.data.collections.new("01_Esqueleto");     s.collection.children.link(col_esq)
    col_mus = bpy.data.collections.new("02_Musculos");      s.collection.children.link(col_mus)
    col_aux = bpy.data.collections.new("03_Cabeza_Aux");    s.collection.children.link(col_aux)
    col_piel = bpy.data.collections.new("04_Piel");         s.collection.children.link(col_piel)
    col_ref = bpy.data.collections.new("99_Referencias");   s.collection.children.link(col_ref)

    configurar_playblast(s, ancho=640, alto=360, muestras=3)
    agregar_piso_grilla(col_ref)
    for nm_p in ("Piso_Estudio", "Grilla_5cm"):
        ob_p = bpy.data.objects.get(nm_p)
        if ob_p is not None:
            ob_p.scale = (2.0, 3.6, 1.0)
            ob_p.location = (0.0, -0.75, 0.0)

    # Poste rascador de referencia visual (oculto por defecto; visible solo en `afilar_vertical`)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.032, depth=0.60, location=(0.0, -0.228, 0.30))
    rascador_ref = bpy.context.active_object
    rascador_ref.name = "Rascador_Ref"
    for c_old in list(rascador_ref.users_collection):
        c_old.objects.unlink(rascador_ref)
    col_ref.objects.link(rascador_ref)
    rascador_ref.data.materials.append(material_matcap("Mat_Rascador_Ref", (0.70, 0.60, 0.45), especular=0.10, fresnel=0.15))
    rascador_ref.hide_render = True
    rascador_ref.hide_viewport = True

    mats_esq = [
        material_matcap("Mat_Hueso",     (0.92, 0.89, 0.82), especular=0.32, fresnel=0.28),
        material_matcap("Mat_Cartilago", (0.62, 0.78, 0.85), especular=0.20, fresnel=0.25),
        material_matcap("Mat_Diente_Esq",(0.97, 0.96, 0.93), especular=0.45, fresnel=0.18),
        material_matcap("Mat_Ojo_Ref",   (0.42, 0.82, 0.48), especular=0.35, fresnel=0.25),
    ]
    mats_mus = [
        material_musculo_fibras("Mat_Musculo"),
        material_matcap("Mat_Tendon", (0.86, 0.83, 0.77), especular=0.38, fresnel=0.28),
    ]
    por_hueso = E.construir_esqueleto(col_esq, mats_esq)
    arm = R.construir_rig_esqueleto(col_rig, por_hueso)
    objs_esq = [o for lista in por_hueso.values() for o in lista]
    info_mus = M.construir_musculos(col_mus, arm, mats_mus)
    objs_ecorche = objs_esq + [info_mus["malla"]]

    F.registrar_props_catfacs(arm)
    mats_piel = {
        "cabeza": [
            material_piel_facial_clay("Mat_Piel_Clay"),
            material_matcap("Mat_Trufa",        (0.76, 0.44, 0.46), especular=0.50, fresnel=0.25),
            material_matcap("Mat_Oreja_In",     (0.86, 0.64, 0.62), especular=0.18, fresnel=0.20),
            material_matcap("Mat_Almohadilla",  (0.32, 0.24, 0.26), especular=0.30, fresnel=0.15),
            material_boca_mucosa("Mat_Boca_Mucosa"),
            material_matcap("Mat_Delineado",    (0.14, 0.12, 0.12), especular=0.28, fresnel=0.15),
            material_matcap("Mat_Narina_Int",   (0.14, 0.06, 0.07), especular=0.08, fresnel=0.04),
        ],
        "ojo":        material_ojo_catfacs(arm, "Mat_Ojo_Hero"),
        "nictitante": material_matcap("Mat_Nictitante", (0.90, 0.74, 0.75), especular=0.35, fresnel=0.22),
        "diente":     material_matcap("Mat_Diente",     (0.97, 0.96, 0.92), especular=0.45, fresnel=0.18),
        "lengua":     material_matcap("Mat_Lengua",     (0.84, 0.42, 0.46), especular=0.35, fresnel=0.22),
        "vibrisa":    material_matcap("Mat_Vibrisa",    (0.95, 0.95, 0.93), especular=0.20, fresnel=0.15),
    }
    partes = PI.construir_piel_hero(col_piel, col_aux, mats_piel, objs_ecorche=objs_ecorche)
    piel = partes["piel"]
    D.conectar_deformacion_completa(arm, partes, col_musculos=col_mus)

    desv_craneo = F.verificar_aislamiento_craneo(arm, piel)
    MEC.reiniciar_estado_completo(arm)

    objs_vis_piel = [piel, partes["oreja_l"], partes["oreja_r"], partes["ojo_l"], partes["ojo_r"],
                     partes["nict_l"], partes["nict_r"], partes["lengua"], partes["dientes_sup"],
                     partes["dientes_inf"], partes["vibrisas"]]

    def _modo_render(mostrar_piel: bool, mostrar_ecorche: bool):
        for o in objs_vis_piel:
            o.hide_render = not mostrar_piel
        for o in objs_ecorche:
            o.hide_render = not mostrar_ecorche

    _modo_render(mostrar_piel=True, mostrar_ecorche=False)

    os.makedirs(RENDER_DIR, exist_ok=True)
    blend_out = os.path.join(RENDER_DIR, "gato_fase5_mecanicas.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_out)
    print(f"Escena guardada: {blend_out}")

    cam_d = bpy.data.cameras.new("Cam_Fase5")
    cam_d.type = "ORTHO"
    cam_d.clip_start = 0.005
    cam_d.clip_end = 10.0
    cam_f5 = bpy.data.objects.new("Cam_Fase5", cam_d)
    s.collection.objects.link(cam_f5)
    s.camera = cam_f5

    def renderizar_vista(scn, centro: Vector, direccion: Vector, escala: float,
                         ruta: str, etiqueta: str, res=(640, 360), muestras: int = 3):
        scn.render.resolution_x = res[0]
        scn.render.resolution_y = res[1]
        scn.cycles.samples = muestras
        d = Vector(direccion).normalized()
        cam_f5.location = centro + d * 1.6
        cam_f5.rotation_euler = (centro - cam_f5.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.ortho_scale = escala
        _configurar_estampa(scn, etiqueta)
        scn.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
        scn.render.use_stamp = False

    # Especificación unificada de encuadre y fases clave para las 16 mecánicas (4 bloques temáticos)
    # (id, bloque, titulo, fn(u), ts_6, cam_dir, esc, z_fn(info), labels_6, n_frames_video)
    def _z_std(inf):   return inf.get("z_root", 0.0) + 0.175
    def _z_jump(inf):  return inf.get("z_root", 0.0) * 1.25 + 0.25
    def _z_vjump(inf): return inf.get("z_root", 0.0) * 1.32 + 0.29
    def _z_high(inf):  return 0.28
    def _z_vert(inf):  return 0.30
    def _z_low(inf):   return 0.20
    def _z_roll(inf):  return 0.15

    specs_16 = [
        # --- BLOQUE 1 · LOCOMOCIÓN Y GRANDES SALTOS ---
        ("caminar", "locomocion", "Caminata Direct Register",
         lambda u: MEC.mecanica_caminar(arm, fase_ciclo=u * 1.0, stride=0.22),
         (0.00, 0.20, 0.40, 0.60, 0.80, 1.00),
         Vector((0.88, -0.45, 0.26)), 0.78, _z_std,
         ("0% TR apoya", "20% DR alcanza", "40% TL avanza", "60% DL alcanza", "80% TR empuja", "100% Ciclo completo"), 20),
        ("galope", "locomocion", "Galope Rotatorio (Carrera)",
         lambda u: MEC.mecanica_galope(arm, fase_ciclo=u * 1.0, stride=0.28),
         (0.00, 0.18, 0.38, 0.54, 0.74, 0.92),
         Vector((0.92, -0.36, 0.20)), 0.96, _z_std,
         ("0% Recogida", "18% Empuje TR/TL", "38% Susp. extendida", "54% Apoyo DL/DR", "74% Recogida aerea", "92% Nuevo impulso"), 20),
        ("saltar", "locomocion", "Salto Largo Atletico (0.82 m)",
         lambda u: MEC.mecanica_saltar(arm, t=u, distancia=0.82, altura=0.34),
         (0.00, 0.24, 0.40, 0.56, 0.76, 0.92),
         Vector((0.94, -0.32, 0.18)), 1.48, _z_jump,
         ("0% Alerta", "24% Carga profunda", "40% Impulso 24 deg", "56% Gran vuelo 0.82m", "76% Aterrizaje manos", "92% Amortig. y recup."), 24),
        ("salto_vertical", "locomocion", "Salto Vertical Alto (0.54 m)",
         lambda u: MEC.mecanica_salto_vertical(arm, t=u, altura=0.54, avance=0.20),
         (0.00, 0.24, 0.42, 0.58, 0.76, 0.92),
         Vector((0.92, -0.36, 0.16)), 1.62, _z_vjump,
         ("0% Mira arriba", "24% Carga vertical", "42% Despegue 48 deg", "58% Apice 0.54 m", "76% Descenso manos", "92% Aterrizaje suave"), 24),

        # --- BLOQUE 2 · CAZA Y SIGILO ---
        ("acecho", "caza", "Acecho Sigiloso (Stalking)",
         lambda u: MEC.mecanica_acecho(arm, fase_ciclo=u * 1.0, stride=0.16),
         (0.00, 0.20, 0.40, 0.60, 0.80, 1.00),
         Vector((0.84, -0.52, 0.24)), 0.80, _z_low,
         ("0% Cuerpo raso", "20% Paso DR sigilo", "40% Escapula alta", "60% Paso DL sigilo", "80% Punta cola viva", "100% Ciclo acecho"), 20),
        ("meneo_ataque", "caza", "Meneo Caderas + Emboscada",
         lambda u: MEC.mecanica_meneo_ataque(arm, t=u, distancia=0.60, altura=0.26),
         (0.18, 0.32, 0.50, 0.68, 0.82, 0.96),
         Vector((0.86, -0.48, 0.24)), 1.38, _z_jump,
         ("18% Butt wiggle izq", "32% Butt wiggle der", "50% Congelamiento", "68% Salto Pounce", "82% Clava manos", "96% Presa sujeta"), 26),
        ("zarpazo", "caza", "Zarpazo / Batting de Caza",
         lambda u: MEC.mecanica_zarpazo(arm, t=u, lado=-1),
         (0.00, 0.26, 0.38, 0.62, 0.74, 0.96),
         Vector((-0.72, -0.68, 0.28)), 0.84, _z_std,
         ("0% Alerta", "26% Prepara gancho", "38% Zarpazo alto", "62% Abre barrido", "74% Batting lateral", "96% Regreso 4 patas"), 22),
        ("esconderse", "caza", "Esconderse y Asomarse (Peek)",
         lambda u: MEC.mecanica_esconderse(arm, t=u),
         (0.00, 0.24, 0.42, 0.52, 0.64, 0.96),
         Vector((0.68, -0.72, 0.30)), 0.78, _z_low,
         ("0% Inicio", "24% Repliegue bajo", "42% Asoma izq (Peek)", "52% Alerta centro", "64% Escanea der", "96% Escondido bola"), 20),

        # --- BLOQUE 3 · AFILADO DE GARRAS, ESTIRAMIENTO Y DESCANSO ---
        ("afilar_vertical", "garras", "Afilado Garras Vertical",
         lambda u: MEC.mecanica_afilar_vertical(arm, t=u),
         (0.00, 0.22, 0.36, 0.52, 0.68, 0.96),
         Vector((0.80, -0.58, 0.22)), 1.18, _z_vert,
         ("0% Frente poste", "22% Se yergue", "36% Zarpazo .L arriba", "52% Traccion .R/.L", "68% Zarpazo .R abajo", "96% Baja al suelo"), 24),
        ("afilar_horizontal", "garras", "Afilado Garras Horizontal",
         lambda u: MEC.mecanica_afilar_horizontal(arm, t=u),
         (0.00, 0.22, 0.38, 0.54, 0.70, 0.96),
         Vector((0.82, -0.56, 0.26)), 1.06, _z_high,
         ("0% Inicio", "22% Pecho bajo", "38% Rasga mano .L", "54% Alterna .R/.L", "70% Rasga mano .R", "96% Regreso"), 20),
        ("estiramiento", "garras", "Estiramiento (Bow -> Cat-Camel)",
         lambda u: MEC.mecanica_estiramiento(arm, t=u),
         (0.00, 0.20, 0.36, 0.56, 0.70, 0.96),
         Vector((0.92, -0.38, 0.22)), 1.16, _z_high,
         ("0% Inicio", "20% Extiende manos", "36% Bow Stretch max", "56% Transicion arco", "70% Cat-Camel max", "96% Relaja neutro"), 22),
        ("sentarse", "garras", "Sentarse (Transicion)",
         lambda u: MEC.mecanica_sentarse(arm, t=u),
         (0.00, 0.14, 0.30, 0.52, 0.76, 1.00),
         Vector((0.78, -0.62, 0.28)), 0.72, _z_std,
         ("0% Parado alerta", "14% Paso tras.L", "30% Paso tras.R", "52% Descenso pelvis", "76% Curva J + tarsos", "100% Sentado + cola"), 18),

        # --- BLOQUE 4 · FROTACIONES Y COMPORTAMIENTO SOCIAL ---
        ("frotarse", "social", "Frotacion Lateral (Allorubbing)",
         lambda u: MEC.mecanica_frotarse(arm, t=u, lado=1),
         (0.00, 0.22, 0.42, 0.60, 0.78, 0.95),
         Vector((0.74, -0.68, 0.28)), 1.12, _z_high,
         ("0% Inicio", "22% Cola en ?", "42% Roce mejilla/sien", "60% Onda C hombro/flanco", "78% Cadera + cola", "95% Cierre afectivo"), 18),
        ("cabezazo", "social", "Cabezazo Afectuoso (Head-bonk)",
         lambda u: MEC.mecanica_cabezazo(arm, t=u, lado=1),
         (0.00, 0.24, 0.34, 0.60, 0.78, 0.96),
         Vector((0.72, -0.68, 0.26)), 1.14, _z_high,
         ("0% Cola ?", "24% Head-bonk frente", "34% Elevator butt", "60% Roce mejilla", "78% Caricia menton", "96% Cierre suave"), 20),
        ("frotarse_suelo", "social", "Frotarse en el Suelo (Belly Roll)",
         lambda u: MEC.mecanica_frotarse_suelo(arm, t=u, lado=1),
         (0.00, 0.22, 0.40, 0.54, 0.70, 0.96),
         Vector((0.64, -0.66, 0.44)), 0.86, _z_roll,
         ("0% Inicio", "22% Recuesta costado", "40% Panza arriba izq", "54% Retuerce lomo", "70% Panza arriba der", "96% Se incorpora"), 24),
        ("amasar", "social", "Amasar / Hacer Pan (Kneading)",
         lambda u: MEC.mecanica_amasar(arm, t=u),
         (0.00, 0.20, 0.36, 0.52, 0.68, 0.96),
         Vector((0.68, -0.72, 0.28)), 0.96, _z_high,
         ("0% Inicio", "20% Mano .L levanta", "36% Presiona .L / sube .R", "52% Ritmo alterno", "68% AU47 + amasado", "96% Relaja"), 18),
    ]

    specs_activas = [sp for sp in specs_16 if bloque in ("todos", "todo", sp[1])]

    # 1. Hojas cronológicas 3x2 de cada mecánica (hasta 16 hojas + Clay vs Écorché)
    if solo in ("todo", "hojas"):
        _modo_render(mostrar_piel=True, mostrar_ecorche=False)
        for id_m, _blq, tit_m, fn_u, ts_6, cam_dir, esc_m, z_fn, labels, _nfr in specs_activas:
            rascador_ref.hide_render = (id_m != "afilar_vertical")
            imgs = []
            for k, (u_v, lbl) in enumerate(zip(ts_6, labels)):
                info = fn_u(u_v)
                y_c = info.get("y_root", 0.0)
                z_c = z_fn(info)
                f_out = os.path.join(RENDER_DIR, f"fase5_{id_m}_{k:02d}.png")
                renderizar_vista(s, Vector((0.0, y_c, z_c)), cam_dir, esc_m, f_out,
                                 f"{tit_m} · {lbl}", res=(640, 360), muestras=3)
                imgs.append(f_out)
            hoja = os.path.join(RENDER_DIR, f"fase5_mecanica_{id_m}_hoja.png")
            _componer_grilla(hoja, imgs, cols=3, w=640, h=360)
            _archivar_revision("fase_05_mecanicas", hoja)
            print(f"Hoja Mecanica {id_m}: {hoja}")
        rascador_ref.hide_render = True

        # Hoja comparativa Clay vs Écorché lado a lado (4 momentos icónicos = 8 paneles en grilla 2x4 -> o 3 pares destacados!)
        if bloque in ("todos", "todo"):
            pares_ce = [
                ("salto_largo",   "Salto Largo (t=56%)",   lambda: MEC.mecanica_saltar(arm, t=0.56, distancia=0.82, altura=0.34), Vector((0.94, -0.32, 0.18)), 1.48, _z_jump),
                ("salto_vert",    "Salto Vertical (t=58%)",lambda: MEC.mecanica_salto_vertical(arm, t=0.58, altura=0.54, avance=0.20), Vector((0.92, -0.36, 0.16)), 1.62, _z_vjump),
                ("afilar_vert",   "Afilado Vertical (t=36%)", lambda: MEC.mecanica_afilar_vertical(arm, t=0.36), Vector((0.80, -0.58, 0.22)), 1.18, _z_vert),
                ("belly_roll",    "Belly Roll Suelo (t=54%)", lambda: MEC.mecanica_frotarse_suelo(arm, t=0.54), Vector((0.64, -0.66, 0.44)), 0.86, _z_roll),
            ]
            imgs_ce = []
            for id_p, lbl_p, fn_p, cdir, cesc, z_fn in pares_ce:
                rascador_ref.hide_render = (id_p != "afilar_vert")
                info = fn_p()
                ctr = Vector((0.0, info.get("y_root", 0.0), z_fn(info)))
                _modo_render(mostrar_piel=True, mostrar_ecorche=False)
                fc = os.path.join(RENDER_DIR, f"fase5_ce_{id_p}_clay.png")
                renderizar_vista(s, ctr, cdir, cesc, fc, f"Clay · {lbl_p}", res=(640, 360), muestras=3)
                _modo_render(mostrar_piel=False, mostrar_ecorche=True)
                fe = os.path.join(RENDER_DIR, f"fase5_ce_{id_p}_eco.png")
                renderizar_vista(s, ctr, cdir, cesc, fe, f"Ecorche · {lbl_p}", res=(640, 360), muestras=3)
                imgs_ce.extend([fc, fe])
            rascador_ref.hide_render = True
            _modo_render(mostrar_piel=True, mostrar_ecorche=False)
            hoja_ce = os.path.join(RENDER_DIR, "fase5_clay_vs_ecorche_hoja.png")
            _componer_grilla(hoja_ce, imgs_ce, cols=2, w=640, h=360)
            _archivar_revision("fase_05_mecanicas", hoja_ce)
            print(f"Hoja Clay vs Ecorche: {hoja_ce}")

    # 2. Videos playblast Clay | Écorché por bloque temático + reel maestro concatenado
    if solo in ("todo", "video") and not sin_video:
        nombres_bloque = [
            ("locomocion", "fase5_bloque1_locomocion_saltos.mp4"),
            ("caza",       "fase5_bloque2_caza_sigilo.mp4"),
            ("garras",     "fase5_bloque3_garras_estiramiento.mp4"),
            ("social",     "fase5_bloque4_frotaciones_social.mp4"),
        ]
        mp4s_generados = []

        for blq_id, mp4_nom in nombres_bloque:
            if bloque not in ("todos", "todo", blq_id):
                continue
            items_blq = [sp for sp in specs_16 if sp[1] == blq_id]
            frames_dir = os.path.join(RENDER_DIR, f"_frames_f5_{blq_id}")
            if os.path.exists(frames_dir):
                shutil.rmtree(frames_dir)
            os.makedirs(frames_dir, exist_ok=True)

            f_idx = 0
            for id_m, _blq, tit_v, fn_v, _ts6, cam_dir, esc_v, z_fn, _lbls, n_fr in items_blq:
                rascador_ref.hide_render = (id_m != "afilar_vertical")
                for k in range(n_fr):
                    u = k / max(n_fr - 1, 1)
                    info = fn_v(u)
                    ctr = Vector((0.0, info.get("y_root", 0.0), z_fn(info)))
                    lbl = f"{tit_v} ({int(round(u * 100)):3d}%)"

                    f_c = os.path.join(frames_dir, f"_c_{f_idx:04d}.png")
                    f_e = os.path.join(frames_dir, f"_e_{f_idx:04d}.png")
                    f_out = os.path.join(frames_dir, f"f_{f_idx:04d}.png")

                    _modo_render(mostrar_piel=True, mostrar_ecorche=False)
                    renderizar_vista(s, ctr, cam_dir, esc_v, f_c, f"Clay | {lbl}", res=(480, 360), muestras=2)
                    _modo_render(mostrar_piel=False, mostrar_ecorche=True)
                    renderizar_vista(s, ctr, cam_dir, esc_v, f_e, f"Ecorche | {lbl}", res=(480, 360), muestras=2)

                    subprocess.run([
                        "ffmpeg", "-loglevel", "error", "-y",
                        "-i", f_c, "-i", f_e,
                        "-filter_complex", "[0][1]hstack=inputs=2",
                        f_out,
                    ], check=True)
                    os.unlink(f_c)
                    os.unlink(f_e)
                    f_idx += 1

            rascador_ref.hide_render = True
            _modo_render(mostrar_piel=True, mostrar_ecorche=False)
            mp4_b = os.path.join(RENDER_DIR, mp4_nom)
            subprocess.run([
                "ffmpeg", "-loglevel", "error", "-y",
                "-framerate", "16",
                "-i", os.path.join(frames_dir, "f_%04d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                mp4_b,
            ], check=True)
            shutil.rmtree(frames_dir, ignore_errors=True)
            mp4s_generados.append(mp4_b)
            print(f"Playblast Bloque {blq_id} generado ({f_idx} cuadros @ 16 fps): {mp4_b}")

        # Concatenar los 4 bloques en un reel maestro si existen todos
        todos_b = [os.path.join(RENDER_DIR, m) for _, m in nombres_bloque]
        if all(os.path.exists(p) for p in todos_b):
            lista_txt = os.path.join(RENDER_DIR, "_concat_fase5.txt")
            with open(lista_txt, "w", encoding="utf-8") as fh:
                for p in todos_b:
                    fh.write(f"file '{p}'\n")
            mp4_out = os.path.join(RENDER_DIR, "fase5_mecanicas_playblast.mp4")
            subprocess.run([
                "ffmpeg", "-loglevel", "error", "-y",
                "-f", "concat", "-safe", "0", "-i", lista_txt,
                "-c", "copy", mp4_out,
            ], check=True)
            os.unlink(lista_txt)
            print(f"Playblast Maestro Gate 5 MP4 (16 mecanicas): {mp4_out}")

    # 3. Auditoría numérica bloqueante Gate 5 + regresión acumulada Gates 1-4
    if solo in ("todo", "auditoria", "rom"):
        res_gate5 = {
            "ciclos_dependencia": ROM.verificar_cero_ciclos_dependencia(arm),
            "regresion_gate1_osea": ROM.auditar_cinematica_osea(arm, por_hueso),
            "regresion_gate2_muscular": ROM.auditar_cinematica_muscular(arm, info_mus["malla"], por_hueso),
            "regresion_gate3_facial": {
                "aislamiento_craneo_ead": ROM._check(
                    round(desv_craneo * 1000.0, 6), "< 0.01 mm", desv_craneo * 1000.0 < 0.01,
                    f"desv_max={desv_craneo * 1000.0:.6f} mm",
                ),
            },
            "regresion_gate4_piel": ROM.auditar_piel_y_deformacion(arm, piel, info_mus["malla"], objs_esq),
            "mecanicas_gate5": ROM.auditar_mecanicas_gate5(arm, piel, n_pasos=24),
        }
        _, rep5 = ROM.guardar_reporte_gate(5, "fase_05_mecanicas", res_gate5)
        if strict and rep5["status"] == "FAIL":
            raise RuntimeError(
                f"Gate 5 FAIL ({rep5['resumen']['failed']} checks fallados: "
                f"{', '.join(rep5['resumen']['checks_fallados'])})"
            )


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Validación por fases de modelos/gato_anatomico/")
    parser.add_argument("--fase", type=int, default=0, help="Número de fase a validar (0..6)")
    parser.add_argument("--solo", type=str, default=None, help="Subconjunto: todo|esqueleto|reposo|poses|360|orejas|expresiones|boca|skinslide|rom")
    parser.add_argument("--poses", type=str, default="", help="Prefijos de pose separados por coma (ej: 02,06,12)")
    parser.add_argument("--rom", action="store_true", help="Ejecuta auditorías ROM bloqueantes, hojas close-up ROM y reel MP4")
    parser.add_argument("--articulaciones", type=str, default="", help="Articulaciones ROM separadas por coma (default: todas)")
    parser.add_argument("--sin-video", action="store_true", help="Omite la compilación del micro-clip MP4 ROM")
    parser.add_argument("--no-strict", action="store_true", help="No aborta con exit code 1 si reporte_gate_X.json marca FAIL")
    parser.add_argument("--bloque", type=str, default="todos", help="Bloque de Fase 5: todos|locomocion|caza|garras|social")
    args = parser.parse_args(argv)

    usar_rom = bool(args.rom or args.solo == "rom")
    solo_eff = args.solo if args.solo is not None else ("rom" if args.rom else "todo")
    arts_lista = [x.strip() for x in args.articulaciones.split(",") if x.strip()] if args.articulaciones else None
    strict = not args.no_strict

    if args.fase == 0:
        ejecutar_fase0()
    elif args.fase == 1:
        filtro = [x.strip() for x in args.poses.split(",") if x.strip()] if args.poses else None
        ejecutar_fase1(
            solo=solo_eff, filtro_poses=filtro,
            rom=usar_rom, articulaciones=arts_lista,
            sin_video=args.sin_video, strict=strict,
        )
    elif args.fase == 2:
        ejecutar_fase2(
            solo=solo_eff,
            rom=usar_rom, articulaciones=arts_lista,
            sin_video=args.sin_video, strict=strict,
        )
    elif args.fase == 3:
        ejecutar_fase3(solo=solo_eff)
    elif args.fase == 4:
        ejecutar_fase4(
            solo=solo_eff,
            rom=usar_rom, articulaciones=arts_lista,
            sin_video=args.sin_video, strict=strict,
        )
    elif args.fase == 5:
        ejecutar_fase5(
            solo=solo_eff,
            sin_video=args.sin_video, strict=strict,
            bloque=args.bloque,
        )
    else:
        raise NotImplementedError(f"La fase {args.fase} todavía no está implementada; aprueba primero la fase anterior.")


if __name__ == "__main__":
    main()
