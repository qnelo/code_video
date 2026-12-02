"""Carga el modelo realista de Dragón Chino (`modelos/dragon`) configurado para
`las-gatas-y-el-dragon`. Lo usan escena.py y probar_dragon.py."""
import os
import sys

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

from modelos.dragon.generar_dragon import crear_dragon  # noqa: E402

DRAGON_PRESET = "OBSIDIANA_BRASA"


def dragon(preset=DRAGON_PRESET, cantidad_melena=11000, con_efectos=True, coleccion=None):
    """Construye el Dragón Chino con sus escamas PBR, melena Hair Curves y efectos integrados.

    Devuelve el dict completo de `crear_dragon()` (`armature`, `partes`, `melena`, `efectos`,
    `materiales`, `coleccion`).
    """
    if coleccion is None:
        coleccion = bpy.context.scene.collection
    datos = crear_dragon(
        coleccion=coleccion,
        nombre="Dragon",
        preset=preset,
        cantidad_melena=cantidad_melena,
        con_efectos=con_efectos,
        hornear_acciones=False,
    )
    datos["armature"].name = "Dragón"
    return datos


def objetos_dragon(datos):
    """Devuelve todos los objetos visibles/renderizables del dragón (mallas, melena y FX)."""
    objs = list(datos["partes"].values())
    if datos.get("melena") is not None:
        objs.append(datos["melena"])
    objs.extend(datos.get("efectos", {}).values())
    return objs
