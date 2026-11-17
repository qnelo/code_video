"""Lista lo que trae un modelo (.blend, .gltf o .glb): objetos, rig, animaciones, pelo y materiales.

    flatpak run org.blender.Blender -b --factory-startup --python "$PWD/inspeccionar.py" -- "$PWD/<archivo>"

Flatpak arranca en /app/blender: las rutas tienen que ser absolutas.
"""
import sys

import bpy

ruta = sys.argv[sys.argv.index("--") + 1]
if ruta.endswith(".blend"):
    bpy.ops.wm.open_mainfile(filepath=ruta)
else:
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    bpy.ops.import_scene.gltf(filepath=ruta)

print(f"\n=== {ruta}")
s = bpy.context.scene
print(f"escena {s.name}: motor {s.render.engine}, frames {s.frame_start}-{s.frame_end}, fps {s.render.fps}")
for o in bpy.data.objects:
    print(f"- {o.type:9} {o.name!r} dim={tuple(round(d, 3) for d in o.dimensions)} "
          f"loc={tuple(round(v, 3) for v in o.location)} padre={o.parent and o.parent.name!r}")
    for m in o.modifiers:
        print(f"    mod {m.type} {m.name!r}")
    for p in getattr(o, "particle_systems", []):
        st = p.settings
        print(f"    pelo {p.name!r}: tipo={st.type} n={st.count} hijos={st.child_type}/{st.rendered_child_count} "
              f"largo={st.hair_length:.3f} material={st.material_slot!r}")
    if o.type == "MESH":
        print(f"    vertices={len(o.data.vertices)} materiales={[m and m.name for m in o.data.materials]}")
        if o.data.shape_keys:
            print(f"    shape keys={[k.name for k in o.data.shape_keys.key_blocks]}")
    if o.type == "ARMATURE":
        print(f"    huesos ({len(o.data.bones)}): {[b.name for b in o.data.bones]}")
        if o.animation_data and o.animation_data.action:
            print(f"    acción activa: {o.animation_data.action.name!r}")
for a in bpy.data.actions:
    print(f"acción {a.name!r}: frames {tuple(round(f) for f in a.frame_range)}")
for m in bpy.data.materials:
    if m.node_tree:
        print(f"material {m.name!r}: nodos {sorted({n.bl_idname for n in m.node_tree.nodes})}")
