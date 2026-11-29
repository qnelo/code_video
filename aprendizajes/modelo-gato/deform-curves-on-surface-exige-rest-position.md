# `GeometryNodeDeformCurvesOnSurface` no deforma el pelo si la malla no tiene el atributo `rest_position`

**Contexto:** al posar y animar `gato_generico.blend` (salto, esfinge, sentado, arco erizado), la
malla del cuerpo se movía correctamente con el `Armature`, pero las 56 000 hebras de `Hair Curves`
y los bigotes quedaban congelados en la pose de reposo como un "fantasma peludo".

**Causa:** en Blender 5.x, el nodo `GeometryNodeDeformCurvesOnSurface` compara las posiciones
evaluadas de la superficie contra un atributo de vértice `FLOAT_VECTOR` llamado `rest_position`
(que la interfaz agrega automáticamente al marcar "Add Rest Position" en la malla, pero que al
crear la malla por Python no existe). Sin ese atributo, el nodo no falla ni imprime aviso:
simplemente deja las curvas quietas.

**Cómo aplicarlo:** antes de vincular `Hair Curves` a una malla creada por código, agrega
explícitamente el atributo en espacio de reposo:

```python
if "rest_position" not in malla.data.attributes:
    attr = malla.data.attributes.new("rest_position", "FLOAT_VECTOR", "POINT")
    attr.data.foreach_set("vector", [c for v in malla.data.vertices for c in v.co])
```

Con esas 3 líneas, todas las hebras y bigotes acompañan el `Armature` y todos los `Shape Keys`
con precisión submilimétrica tanto en EEVEE como en Cycles.
