# Los glTF con varios objetos raíz se agrupan bajo un `Empty`; los marcos de Poly Haven traen el lienzo metálico y opaco

**Contexto:** al importar `tea_set_01` y `book_encyclopedia_set_01` asignando `o.location = ubicacion` a cada objeto raíz, todas las piezas quedaban apiladas en un solo punto. Además, `hanging_picture_frame_01` y `02` se veían completamente negros aunque se les cambiara el `Base Color`.

**Causa:** esos `.gltf` exportan cada libro o taza como un objeto raíz distinto con su propio offset desde el origen; mover cada raíz a `ubicacion` borra su posición relativa. En los marcos, el material `*_artwork` trae un nodo conectado a `Metallic` (que convierte el lienzo en un espejo oscuro) y `*_glass` trae texturas conectadas a `Alpha` y `Base Color`.

**Cómo aplicarlo:**
- En `importar()`, crea un `Empty`, haz `o.parent = grupo` para todas las raíces importadas y mueve/gira/escala solo el `Empty`.
- Para reemplazar el arte de un marco de Poly Haven, elimina los `links` entrantes a `Base Color`, `Metallic`, `Roughness` y `Alpha` antes de asignar valores o nodos nuevos.
