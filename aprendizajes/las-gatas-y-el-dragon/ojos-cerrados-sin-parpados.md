# Ojos cerrados en un modelo sin párpados: pintar el párpado sobre el globo y fundirlo al ojo abierto

**Contexto:** las gatas tenían que dormir con los ojos cerrados y abrirlos de golpe con el susto, y
Café es tuerta. El modelo no trae párpados (ni huesos ni shape keys), y su material de ojo se ve
pálido en EEVEE.

**Causa:**
- Un párpado pintado del color más oscuro del pelaje se ve como una cuenta que sobresale; uno del tono
  medio, como una moneda clara.
- La línea del cierre calculada con las coordenadas `Generated` de la esfera no aparecía, y la
  pupila, calculada como distancia al eje y de `Generated`, no se veía: el iris salía de un solo
  color. Los ejes locales de la esfera no son los del modelo. Aquí el frente del ojo es +z local, no
  −y, así que la pupila apuntaba hacia arriba.

**Cómo aplicarlo:**
- Reemplaza el material del globo por uno propio con dos capas mezcladas por un valor animado: un
  párpado y un ojo.
- **Ojo:** iris en rampa radial con anillo exterior oscuro, pupila redonda grande (susto), rugosidad
  0.04 y coat. El eje de la mirada se calcula en Python, no se supone: el adelante del modelo (−y del
  armature, un poco hacia afuera) llevado a los ejes del globo con
  `(ojo.matrix_parent_inverse @ ojo.matrix_basis).inverted().to_3x3()`. En el shader, el radio es el
  largo de `cross(Generated − 0.5, eje)`, la distancia de cada punto al eje.
- Revisa el ojo abierto en un primer plano (`probar_gata.py`, vista `cara`). En un plano general, un
  iris sin pupila pasa por bueno.
- **Párpado:** dibuja la línea del cierre con la normal en espacio del mundo (donde `normal.z` ≈ −0.1:
  el ecuador del globo, un poco bajo el centro). Usa un degradado oscuro hacia la línea, que se lee
  como pliegue, un tono del 35-60 % del pelaje medio, rugosidad 0.95 y relieve de ruido fino como
  vello.
- Para abrir: keyframe del valor de mezcla de 0 a 1 en 3 cuadros. Para la tuerta, ese ojo no se
  anima y la línea va rosada (cicatriz).
