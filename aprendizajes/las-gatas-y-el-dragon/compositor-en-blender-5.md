# El compositor en Blender 5.3 usa `compositing_node_group` y sockets en `CompositorNodeGlare`

**Contexto:** se quiso agregar un bloom sutil en el compositor para suavizar las altas luces de la ventana. Al usar `s.use_nodes = True` y `s.node_tree` falló con `AttributeError: 'Scene' object has no attribute 'node_tree'`, y `CompositorNodeGlare` ya no expone `glare_type` ni `threshold` como atributos del nodo.

**Causa:** en Blender 5.x el árbol del compositor pasó a ser un `NodeGroup` asignado en `scene.compositing_node_group` (`CompositorNodeTree` con `NodeGroupOutput`), y los parámetros de los nodos de composición se configuran en `node.inputs[...]`.

**Cómo aplicarlo:**
```python
ng = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
s.compositing_node_group = ng
ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = ng.nodes.new("CompositorNodeRLayers")
glare = ng.nodes.new("CompositorNodeGlare")
glare.inputs["Type"].default_value = "Bloom"
glare.inputs["Quality"].default_value = "High"
glare.inputs["Threshold"].default_value = 1.25
glare.inputs["Strength"].default_value = 0.08
glare.inputs["Size"].default_value = 0.6
out = ng.nodes.new("NodeGroupOutput")
ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
ng.links.new(glare.outputs["Image"], out.inputs["Image"])
```
