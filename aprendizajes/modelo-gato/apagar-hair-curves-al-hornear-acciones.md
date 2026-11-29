# Al hornear acciones con Hair Curves activos, apaga el modificador en viewport

**Contexto:** al generar `gato_generico.blend` con 56 000 hebras en `bpy.data.hair_curves` y el
modificador `GeometryNodeDeformCurvesOnSurface`, hornear las 4 acciones biomecánicas (`Caminar`,
`Correr`, `Saltar`, `Expresiones_Cabeza`) llamando `view_layer.update()` cientos de veces tardaba
más de un minuto.

**Causa:** cada `view_layer.update()` evalúa el grafo de Geometry Nodes de todas las curvas activas
en el viewport, aunque durante el horneado de keyframes solo importe la cinemática del armature.

**Cómo aplicarlo:** antes de posar o hornear animaciones por código, pon
`mod.show_viewport = False` en todos los modificadores de objetos `CURVES` (el render usa
`show_render`, y al guardar el `.blend` se restauran a `True`). El tiempo total bajó de >60 s a
**5,9 s** para construir la malla, rig, 56 000 pelos y 4 acciones completas.
