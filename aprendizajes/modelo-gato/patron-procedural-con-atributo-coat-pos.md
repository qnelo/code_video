# Sincronizar patrones procedurales entre malla y Hair Curves usando un atributo `coat_pos` de reposo

**Contexto:** un gato con rayas atigradas, manchas de calicó o máscara siamesa necesita que el color
de la piel y el de las 56 000 hebras de `Hair Curves` coincidan exactamente y no se deslicen al
animar poses extremas (salto, arco erizado, esfinge).

**Causa:** las coordenadas `Object` o `Generated` sobre curvas deformadas por
`GeometryNodeDeformCurvesOnSurface` pueden diferir de las de la malla deformada por el `Armature`,
desfasando rayas y manchas cuando el personaje se mueve.

**Cómo aplicarlo:** guarda las coordenadas 3D en reposo como un atributo `FLOAT_VECTOR` llamado
`coat_pos` tanto en los vértices de la malla (`domain="POINT"`) como en las curvas de pelo
(`domain="CURVE"`, con la posición de cada raíz en reposo). Ambos materiales leen
`ShaderNodeAttribute(attribute_name="coat_pos")`: el patrón queda soldado al pelaje en cualquier
pose y funciona igual en EEVEE y Cycles, sin depender de texturas externas ni de `numpy` (el
Blender 5.0.1 empaquetado por Ubuntu ARM64 no incluye `numpy` en su Python).
