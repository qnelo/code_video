# `arm.update_tag()` + `view_layer.update()` sobreescribe `location`/`rotation_euler` en objetos ya animados

**Contexto:** En la Escena 4 (`4E`), después de que Negra aterrizaba en el piso (`1251–1274`) tras el estornudo del dragón, al insertar la pose siguiente en el cuadro `1284` (`pose_en(negra, 1284, parada, 0.08, 0.25, ...)`) Negra salía volando mágicamente de vuelta a la cabeza del dragón (`(-0.90, 0.68, 0.42)`, `rot_x = -30°`).

**Causa:** `animar_voltereta_y_caida()` dejó la línea de tiempo en `s.frame_current = 1233` (al medir `sobre_la_cabeza(drag, 1233)`). Después, `parada()` llamó a `ubicar(arm, 0.08, 0.25, 0, ...)` y luego a `poner_cola()`, que ejecutó `arm.update_tag()` seguido de `bpy.context.view_layer.update()`. En un objeto que ya tiene F-curves de animación sobre `location` y `rotation_euler`, `update_tag()` + `view_layer.update()` fuerza la reevaluación de las F-curves en `s.frame_current` (`1233`), sobreescribiendo silenciosamente `arm.location` y `arm.rotation_euler` con los valores del cuadro `1233` justo antes de llamar a `clave(negra, 1284)`.

**Cómo aplicarlo:**
- Siempre que un helper de pose llame a `arm.update_tag()` + `bpy.context.view_layer.update()` sobre un rig que ya tiene claves de objeto, guardar y restaurar `location` y `rotation_euler`:
  ```python
  loc, rot = arm.location.copy(), arm.rotation_euler.copy()
  arm.update_tag()
  bpy.context.view_layer.update()
  arm.location, arm.rotation_euler = loc, rot
  ```
- Alternativamente, mover el objeto (`ubicar()`) después de actualizar la pose de huesos y justo antes de `keyframe_insert()`.
