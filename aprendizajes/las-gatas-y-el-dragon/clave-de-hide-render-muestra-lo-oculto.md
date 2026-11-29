# Una clave de `hide_render` en False vuelve visible un objeto que estaba oculto a propósito

**Contexto:** para que el pelo no se calculara durante los créditos, oculté todas las mallas desde el
primer cuadro de créditos: una clave en False en el cuadro anterior y otra en True. Después, en la
escena 7 aparecieron cajas grises lisas delante de la puerta. Una cámara quedó, además, dentro de
una de ellas.

**Causa:**
- Los huecos de las puertas se cortan con booleanos. El cortador es una caja de 1 m de grosor con
  `hide_render = True`.
- La clave en False lo dejó visible en todos los cuadros anteriores a los créditos.
- `scene.ray_cast` no lo delató directamente, porque choca también con los objetos ocultos en el
  render.

**Cómo aplicarlo:**
- Antes de animar `hide_render`, sáltate los objetos que ya tienen `hide_render = True` sin
  animación.
- A los que ya lo tienen animado (por ejemplo, con `ocultar()`), agrégales solo la clave final.
- Para saber qué tapa una cámara, lanza `scene.ray_cast(depsgraph, origen, dirección)` desde ella.
  Si choca con algo oculto en el render, sigue el rayo desde el punto de choque.
