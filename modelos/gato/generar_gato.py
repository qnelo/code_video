"""Generador principal y API pública del modelo genérico de gato doméstico (`gato_generico.blend`).

Uso desde CLI para generar/regenerar el archivo .blend reutilizable:
    blender -b --factory-startup --python-exit-code 1 --python modelos/gato/generar_gato.py -- \
        [--preset ATIGRADO_NARANJA] [--pelos 56000] [--largo-pelo 1.0] [--salida modelos/gato/gato_generico.blend]

Uso desde Python en cualquier proyecto de Blender 5.x (ej. las-gatas-y-el-dragon):
    from modelos.gato.generar_gato import crear_gato, cambiar_apariencia
    gato = crear_gato(coleccion, nombre="Negra", preset="NEGRA")
    arm = gato["armature"]
"""
import os
import sys
import time
import bpy

if __package__ in (None, ""):
    RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if RAIZ not in sys.path:
        sys.path.insert(0, RAIZ)
    from modelos.gato import anatomia as A
    from modelos.gato.malla import construir_mallas
    from modelos.gato.rig import construir_rig
    from modelos.gato.pesos import aplicar_pesos_y_shapekeys
    from modelos.gato.materiales import PRESETS, aplicar_materiales
    from modelos.gato.pelo import construir_pelaje, construir_bigotes
    from modelos.gato.poses import hornear_acciones_biblioteca, pose_reposo
else:
    from . import anatomia as A
    from .malla import construir_mallas
    from .rig import construir_rig
    from .pesos import aplicar_pesos_y_shapekeys
    from .materiales import PRESETS, aplicar_materiales
    from .pelo import construir_pelaje, construir_bigotes
    from .poses import hornear_acciones_biblioteca, pose_reposo


def crear_gato(coleccion=None, nombre: str = "Gato", preset: str = "ATIGRADO_NARANJA",
               overrides: dict | None = None, cantidad_pelo: int = 64000,
               largo_pelo: float = 1.0, contextura: float = 0.0,
               hornear_acciones: bool = True, semilla: int = 42) -> dict:
    """Construye una instancia completa del modelo genérico de gato en `coleccion`.

    Devuelve un dict con: `coleccion`, `armature`, `partes`, `materiales`, `pelaje`, `bigotes`, `acciones`.
    """
    if coleccion is None:
        coleccion = bpy.data.collections.new(nombre)
        bpy.context.scene.collection.children.link(coleccion)

    partes = construir_mallas(coleccion)
    arm = construir_rig(coleccion, partes)
    aplicar_pesos_y_shapekeys(partes, arm)

    if contextura != 0.0:
        arm["contextura"] = float(contextura)
        arm.update_tag()

    mats = aplicar_materiales(partes, arm, preset=preset, overrides=overrides)
    pelaje = construir_pelaje(coleccion, partes["cuerpo"], arm, mats["pelaje"],
                              cantidad=cantidad_pelo, largo_pelo=largo_pelo, semilla=semilla,
                              tuerta=mats["cfg"].get("tuerta"))
    bigotes = construir_bigotes(coleccion, partes["cuerpo"], arm, mats["bigotes"], semilla=semilla + 59)

    # Desactivar temporalmente el deformador de Hair Curves en viewport al hornear acciones
    # para que cientos de `view_layer.update()` corran en milisegundos en vez de minutos.
    if hornear_acciones:
        for obj_h in (pelaje, bigotes):
            for m in obj_h.modifiers:
                m.show_viewport = False
        acciones = hornear_acciones_biblioteca(arm)
        for obj_h in (pelaje, bigotes):
            for m in obj_h.modifiers:
                m.show_viewport = True
    else:
        acciones = {}
    pose_reposo(arm)

    # Renombrar objetos con prefijo si se crean varias instancias en una misma escena
    if nombre != "Gato":
        arm.name = f"{nombre}_Rig"
        partes["cuerpo"].name = f"{nombre}_Cuerpo"
        partes["ojo_l"].name = f"{nombre}_Ojo.L"
        partes["ojo_r"].name = f"{nombre}_Ojo.R"
        partes["lengua"].name = f"{nombre}_Lengua"
        partes["dientes"].name = f"{nombre}_Dientes"
        partes["dientes_inf"].name = f"{nombre}_Dientes_Inf"
        pelaje.name = f"{nombre}_Pelaje"
        bigotes.name = f"{nombre}_Bigotes"
        for k, g in partes["garras"].items():
            g.name = f"{nombre}_{k}"

    bpy.context.view_layer.update()
    return {
        "coleccion": coleccion,
        "armature": arm,
        "partes": partes,
        "materiales": mats,
        "pelaje": pelaje,
        "bigotes": bigotes,
        "acciones": acciones,
    }


def cambiar_apariencia(gato: dict, preset: str = "ATIGRADO_NARANJA", overrides: dict | None = None):
    """Cambia dinámicamente el manto, ojos, trufa, almohadillas y opción tuerta de un gato ya creado."""
    mats = aplicar_materiales(gato["partes"], gato["armature"], preset=preset, overrides=overrides)
    gato["pelaje"].data.materials[0] = mats["pelaje"]
    gato["bigotes"].data.materials[0] = mats["bigotes"]
    gato["materiales"] = mats
    gato["armature"].update_tag()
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
    preset = "ATIGRADO_NARANJA"
    cantidad_pelo = 64000
    largo_pelo = None
    contextura = None
    salida = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gato_generico.blend")

    i = 0
    while i < len(args):
        if args[i] == "--preset" and i + 1 < len(args):
            preset = args[i + 1]
            i += 2
        elif args[i] == "--pelos" and i + 1 < len(args):
            cantidad_pelo = int(args[i + 1])
            i += 2
        elif args[i] == "--largo-pelo" and i + 1 < len(args):
            largo_pelo = float(args[i + 1])
            i += 2
        elif args[i] == "--contextura" and i + 1 < len(args):
            contextura = float(args[i + 1])
            i += 2
        elif args[i] == "--salida" and i + 1 < len(args):
            salida = os.path.abspath(args[i + 1])
            i += 2
        else:
            i += 1

    if largo_pelo is None:
        largo_pelo = 1.12 if preset == "CAFE" else 1.0
    if contextura is None:
        contextura = 0.25 if preset == "CAFE" else 0.0

    t0 = time.time()
    _limpiar_escena_fabrica()
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.fps = 30
    s.frame_start, s.frame_end = 1, 48
    s["bigotes"] = 1.0

    col = bpy.data.collections.new("Gato_Generico")
    s.collection.children.link(col)
    gato = crear_gato(coleccion=col, nombre="Gato", preset=preset,
                      cantidad_pelo=cantidad_pelo, largo_pelo=largo_pelo,
                      contextura=contextura, hornear_acciones=True)

    # Marcar la colección principal como Asset de Blender 5.x para drag-and-drop en Asset Browser!
    col.asset_mark()
    col.asset_data.description = (
        "Modelo genérico de gato doméstico (Felis catus), escala 1:1 en metros, "
        "rig biomecánico de 76 huesos sin ciclos de dependencia, Hair Curves peinado, "
        "párpados reales, pupila vertical-redonda animable y acciones biomecánicas."
    )

    bpy.ops.wm.save_as_mainfile(filepath=salida, compress=True)
    arm = gato["armature"]
    print(f"Guardado {salida} en {time.time() - t0:.2f}s | "
          f"huesos={len(arm.data.bones)} | "
          f"acciones={list(gato['acciones'].keys())} | "
          f"preset={preset} | pelos={cantidad_pelo}")


if __name__ == "__main__":
    main()
