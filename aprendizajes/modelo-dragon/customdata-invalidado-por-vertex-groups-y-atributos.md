# En Blender 5.x, crear atributos o mutar `vertex_groups` invalida referencias previas a `mesh.attributes`

**Contexto:** al construir `modelos/dragon/`, primero falló `attr_s.data.foreach_set(...)` con
`TypeError: sequence length mismatch given 15237, needed 0` tras crear varios atributos seguidos;
más tarde, al asignar pesos leyendo un `parte_attr = mesh.attributes.get("parte")` cacheado antes
de llamar a `vertex_groups[h].add(...)`, vértices de la punta del hocico leyeron basura y quedaron
asignados a `hand.R`.

**Causa:** en Blender 5.0.1, `mesh.attributes.new()` y el primer `vertex_groups.add()` reasignan el
bloque subyacente de `CustomData` en memoria, invalidando cualquier referencia Python previa a
`Attribute` o a su `.data`.

**Cómo aplicarlo:**
- Para escribir atributos: créalos todos primero y re-obtenlos por nombre justo antes de
  `foreach_set`: `mesh.attributes["dragon_s"].data.foreach_set("value", vals)`.
- Para leer atributos antes de mutar `vertex_groups` o `shape_keys`: cópialos primero a listas
  Python planas con `foreach_get("value", buf)`.
