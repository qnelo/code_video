"""Generador principal y API pública del modelo de Dragón Chino realista (`dragon_chino.blend`).

Uso desde CLI para generar/regenerar el archivo `.blend` reutilizable:
    blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/generar_dragon.py -- \
        [--preset IMPERIAL_ESMERALDA] [--melena 9500] [--salida modelos/dragon/dragon_chino.blend]

Uso desde Python en cualquier proyecto de Blender 5.x (ej. `proyectos/las-gatas-y-el-dragon/escena.py`):
    from modelos.dragon.generar_dragon import crear_dragon, cambiar_apariencia
    from modelos.dragon import poses as D

    dragon = crear_dragon(coleccion, nombre="Dragon", preset="OBSIDIANA_BRASA")
    arm = dragon["armature"]
    D.pose_acecho_puerta(arm)
"""
import os
import sys
import time
import bpy

if __package__ in (None, ""):
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if RAIZ not in sys.path:
        sys.path.insert(0, RAIZ)
    from modelos.dragon.malla import construir_mallas
    from modelos.dragon.rig import construir_rig
    from modelos.dragon.pesos import aplicar_pesos_y_shapekeys
    from modelos.dragon.materiales import PRESETS, aplicar_materiales
    from modelos.dragon.melena import construir_melena
    from modelos.dragon.efectos import construir_efectos
    from modelos.dragon.poses import hornear_acciones_biblioteca, pose_reposo
else:
    from .malla import construir_mallas
    from .rig import construir_rig
    from .pesos import aplicar_pesos_y_shapekeys
    from .materiales import PRESETS, aplicar_materiales
    from .melena import construir_melena
    from .efectos import construir_efectos
    from .poses import hornear_acciones_biblioteca, pose_reposo


def crear_dragon(coleccion=None, nombre: str = "Dragon", preset: str = "IMPERIAL_ESMERALDA",
                 overrides: dict | None = None, cantidad_melena: int = 13500,
                 con_efectos: bool = True, hornear_acciones: bool = True,
                 semilla: int = 108) -> dict:
    """Construye una instancia completa del Dragón Chino (Lóng) en `coleccion`.

    Devuelve un dict con: `coleccion`, `armature`, `partes`, `materiales`, `melena`, `efectos`, `acciones`.
    """
    if coleccion is None:
        coleccion = bpy.data.collections.new(nombre)
        bpy.context.scene.collection.children.link(coleccion)

    partes = construir_mallas(coleccion)
    arm = construir_rig(coleccion, partes)
    aplicar_pesos_y_shapekeys(partes, arm)
    mats = aplicar_materiales(partes, arm, preset=preset, overrides=overrides)
    melena = construir_melena(coleccion, partes["cuerpo"], mats["melena"],
                              cantidad=cantidad_melena, semilla=semilla)
    efectos = construir_efectos(coleccion, arm) if con_efectos else {}

    # Desactivar temporalmente Hair Curves al hornear acciones (aprendizaje modelo-gato)
    if hornear_acciones:
        for m in melena.modifiers:
            m.show_viewport = False
        acciones = hornear_acciones_biblioteca(arm)
        for m in melena.modifiers:
            m.show_viewport = True
    else:
        acciones = {}
    pose_reposo(arm)

    if nombre != "Dragon":
        arm.name = f"{nombre}_Rig"
        for k, obj in partes.items():
            obj.name = f"{nombre}_{k}"
        melena.name = f"{nombre}_Melena"
        for k, obj in efectos.items():
            obj.name = f"{nombre}_{k}"

    bpy.context.view_layer.update()
    return {
        "coleccion": coleccion,
        "armature": arm,
        "partes": partes,
        "materiales": mats,
        "melena": melena,
        "efectos": efectos,
        "acciones": acciones,
    }


def cambiar_apariencia(dragon: dict, preset: str = "IMPERIAL_ESMERALDA",
                       overrides: dict | None = None) -> dict:
    """Cambia dinámicamente el preset de escamas, vientre, cuernos, melena y ojos."""
    mats = aplicar_materiales(dragon["partes"], dragon["armature"], preset=preset, overrides=overrides)
    if dragon.get("melena") is not None:
        dragon["melena"].data.materials.clear()
        dragon["melena"].data.materials.append(mats["melena"])
    dragon["materiales"] = mats
    dragon["armature"].update_tag()
    bpy.context.view_layer.update()
    return mats


def _limpiar_escena_fabrica():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for l in list(bpy.data.lights):
        bpy.data.lights.remove(l)
    for c in list(bpy.data.cameras):
        bpy.data.cameras.remove(c)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    preset = "IMPERIAL_ESMERALDA"
    cantidad_melena = 13500
    salida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dragon_chino.blend")

    i = 0
    while i < len(args):
        if args[i] == "--preset" and i + 1 < len(args):
            preset = args[i + 1]
            i += 2
        elif args[i] == "--melena" and i + 1 < len(args):
            cantidad_melena = int(args[i + 1])
            i += 2
        elif args[i] == "--salida" and i + 1 < len(args):
            salida = os.path.abspath(args[i + 1])
            i += 2
        else:
            i += 1

    t0 = time.time()
    _limpiar_escena_fabrica()
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.fps = 30
    s.frame_start, s.frame_end = 1, 90

    col = bpy.data.collections.new("Dragon_Chino")
    s.collection.children.link(col)
    dragon = crear_dragon(coleccion=col, nombre="Dragon", preset=preset,
                          cantidad_melena=cantidad_melena, con_efectos=True,
                          hornear_acciones=True)

    # Marcar la colección principal como Asset de Blender 5.x
    col.asset_mark()
    col.asset_data.description = (
        "Modelo realista de Dragón Chino (Lóng / 龍), escala 1:1 en metros (~7,6 m, cabeza ~0,75 m), "
        "escamas imbricadas PBR, placas ventrales, 4 manitos chiquititas imperiales de 5 dedos, "
        "dentadura completa de 48 piezas, boca abierta real, ojos con parpadeo y pupila dilatable, "
        "melena Hair Curves, rig biomecánico de 148 huesos sin ciclos, y efectos procedurales "
        "integrados de fuego por la boca y humo por las fosas nasales."
    )

    bpy.ops.wm.save_as_mainfile(filepath=salida, compress=True)
    arm = dragon["armature"]
    print(f"Guardado {salida} en {time.time() - t0:.2f}s | "
          f"huesos={len(arm.data.bones)} | "
          f"acciones={list(dragon['acciones'].keys())} | "
          f"preset={preset} | melena={cantidad_melena}")


if __name__ == "__main__":
    main()
