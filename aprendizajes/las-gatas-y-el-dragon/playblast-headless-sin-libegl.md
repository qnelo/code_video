# Playblast headless 55× más rápido sin `libEGL.so.1` emulando Workbench con Matcap sobre `Emission`

**Contexto:** Al querer validar rápidamente animación e interacciones en escenas largas (8–18 s), tanto `BLENDER_EEVEE` como `BLENDER_WORKBENCH` fallaron en Linux ARM64 headless con `Couldn't open libEGL.so.1`. El primer intento de playblast en Cycles salió negro con solo los ojos encendidos y tardó 4,3 s/cuadro.

**Causa:**
1. `BLENDER_WORKBENCH` requiere contexto OpenGL/EGL igual que EEVEE; no corre en CPU headless sin `libEGL`.
2. En Blender 5.0 el flag para apagar el compositor es `s.render.use_compositing = False` (no `s.use_compositing`) junto con `s.compositing_node_group = None`.
3. Al final de `escena()`, `creditos()` deja `obj.hide_render = True` en todos los meshes (para ocultarlos en el frame de créditos). Si `activar_playblast()` filtra `if obj.hide_render: continue`, se salta todos los muros, muebles y personajes, dejándolos con `Principled BSDF` oscuro y sin luces.

**Cómo aplicarlo:**
- Usar el modo `--playblast` de `escena.py` (`./render.sh proyectos/las-gatas-y-el-dragon --escena N --playblast`), que usa `BLENDER_WORKBENCH` si hay EGL y, en headless sin EGL, configura Cycles CPU a `640×360`, `2` muestras, `max_bounces = 0`, sin pelo (`CURVES`), sin luces, sin volúmenes, sin DOF y con un `NodeGroup` Matcap direccional + Fresnel conectado directo a `ShaderNodeEmission` (conservando el `Base Color` procedural de los ojos para leer iris/pupila) y estampa `Frame / Camera`.
- Al reemplazar materiales en modo playblast, llevar un `set()` propio con los objetos ocultados a propósito (curvas, luces, volúmenes, cortadores booleanos) en vez de leer `obj.hide_render`.
- Resultado medido en ARM64 CPU: ~1,9 s/cuadro (~55× más rápido que Cycles normal a ~110 s/cuadro) y cero ruido.
