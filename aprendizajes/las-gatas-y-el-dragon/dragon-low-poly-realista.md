# Un modelo low-poly con paleta de colores planos se acerca al realismo repintando la paleta por región

**Contexto:** el dragón de OpenGameArt tiene 1.452 vértices, un material toon y una paleta de 16 × 16
colores planos (cuerpo azul, vientre crema, ojo rojo...). La primera prueba, con subdivisión y escamas
de Voronoi grandes sobre esos colores, parecía un juguete de vinilo.

**Causa:**
- Los colores saturados de la paleta y las escamas grandes y regulares, que parecían baldosas o barro
  agrietado.
- El ojo es un disco rojo plano.
- `bpy.data.libraries.load` con `datos.objects` no trae las acciones: hay que pedirlas también en
  `datos.actions`, o `bpy.data.actions["Idle-loop"]` falla.

**Cómo aplicarlo** (en `proyectos/las-gatas-y-el-dragon/probar_dragon.py`):
- **Paleta:** cada cara toma su región por el color que cae en el centro de su UV. Para repintar, haz
  una imagen nueva del mismo tamaño con `float_buffer=True`, para que los colores sean lineales y no
  sRGB, y una segunda imagen con la rugosidad de cada región (Non-Color). Interpolación `Closest`.
- **Escamas:** dos Voronoi a escala 70 (en coordenadas de objeto, para un modelo de 9 unidades) sobre
  el mismo vector, deformado por un ruido de escala 4 con amplitud 0.02. `Distance to Edge` da el
  surco, que es más oscuro y más mate, y `F1` da el domo de cada escama. El relieve es el surco por el
  domo, más un ruido fino. Agrega manchas grandes de color (ruido de escala 1.5, entre 0.65 y 1.35).
- **Ojo nuevo:** una esfera en el centro de las caras rojas, hundida al 70 % de su radio según la
  normal media, con +z local hacia afuera, y colgada del hueso de la cabeza. Un hijo de hueso cuelga
  de la punta del hueso: `matrix_parent_inverse` es la inversa de
  `arm.matrix_world @ hueso.matrix_local @ Matrix.Translation((0, hueso.length, 0))`.
- El iris ámbar con albedo alto (1.0, 0.6, 0.1) y emisión 2 se quema a blanco bajo el resplandor.
  Usa albedo ~0.5 y emisión 0.25.
- Lo que no se arregla con material es la forma caricaturesca (dientes triangulares, cuernos): queda
  para el humo y el contraluz de la escena 2.
