# Para cambiar proporciones sin reajustar a mano cada región, evalúa las regiones en el espacio viejo

**Contexto:** máscaras de cara, nariz, boca, orejas, pelo, pesos y patrón del manto tenían decenas
de coordenadas literales afinadas para las proporciones del gato v1.
**Causa:** al mover la cabeza y alargar el cuerpo, todas esas regiones caían fuera de lugar sin
avisar.
**Cómo aplicarlo:**
- `anatomia.ref(p)` lleva un punto del gato nuevo al espacio v1. En la cabeza es la inversa de una
  traslación más escala por eje (más la compresión del hocico); en el cuerpo, un mapa por tramos en
  Y; en el cuello mezcla ambos.
- `anatomia.cab()` hace lo inverso para construir.
- Las pruebas de región usan `q = ref(p)`, las distancias a huesos usan `p`, y `coat_pos` guarda
  `ref(p)`.
- Para comprobar que el refactor no cambia nada, compara una huella numérica antes y después, con
  los parámetros en identidad: vértices, sumas de pesos y shape keys.
