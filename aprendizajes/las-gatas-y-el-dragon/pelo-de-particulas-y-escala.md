# Al achicar un modelo con pelo de partículas hay que escalar también los parámetros de las hebras hijas

**Contexto:** el gato de BlendSwap mide ~8 unidades de nariz a anca y se lleva a 46 cm escalando su
armature a 0.058. El pelo salió como un manojo de fideos blancos en zigzag que tapaba el cuerpo.

**Causa:** el grosor (`radius_scale`), el rizo (`kink_amplitude`) y la rugosidad (`roughness_1`,
`roughness_2`, `roughness_endpoint`, `child_radius`) de las hebras hijas se miden en el mundo y no se
achican con el objeto. A escala 0.058, un rizo de 0.2 equivale a 20 cm en una gata de 46 cm. Se aisló
renderizando la misma gata con un cambio a la vez (escala, pose, material): a escala 1 todo se veía
bien.

**Cómo aplicarlo:**
- Multiplica esos seis parámetros por la escala del objeto.
- Apaga la simulación (`use_hair_dynamics = False`): su caché solo cubre los cuadros que se
  hornearon con el modelo original (aquí, 1 a 45), y fuera de ellos el pelo se desordena. Sin
  simulación queda el peinado original, que es el más limpio.
- Revisa `child_length_threshold`: con 0.1, un 10 % de las hijas queda a largo completo y se ve como
  pelos erizados. Con 0, todas usan `child_length`.
- Para pelo corto de gata doméstica: `kink = "NO"`, `clump_factor` 0.25 y unas 450 hijas por guía.
- Un sistema de pelo nuevo, sin peinar (los bigotes), también mide `hair_length` en el mundo: con
  1.0 salieron bigotes de un metro. Multiplícalo por la escala. El pelo peinado del modelo no lo
  necesita, porque sus hebras están guardadas en el espacio del objeto.
- No actives `use_advanced_hair` para dar dirección: con él, el largo sale de la velocidad de emisión
  e ignora `hair_length`. Sin él, la hebra sale según la normal de la cara.
- Cuando algo se ve roto, aísla la causa con una escena mínima (`probar_gata.py`) antes de tocar la
  escena completa: cada prueba tarda segundos.
