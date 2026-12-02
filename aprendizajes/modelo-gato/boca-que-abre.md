# Boca que abre como la de un gato: rasgar el labio, cavidad cosida, comisura atrás y labio que se retrae

**Contexto:** en el bufido v1 solo asomaban las puntas de los colmillos. Los intentos siguientes
fallaron en orden:
- una ranura plana y negra;
- caninos que parecían salir de los labios y colgaban con la boca cerrada;
- el carrillo estirado como una membrana en la vista de perfil;
- el piso de la boca subiendo como un cerro;
- partes de la cavidad, la lengua y los dientes asomando por el mentón y la garganta.

**Causa:**
- `rotar_armature(arm, "jaw", "X", -g)` subía la mandíbula: X positivo baja lo que está delante.
- La línea del labio era una franja de material, así que la piel se estiraba sin abrir hueco.
- Borrar una banda de caras elegida por altura deja un borde en escalera.
- La comisura terminaba a 1,9 cm de la trufa; en el gato está bajo el ojo, cerca de la articulación.
- La cavidad convergía a un solo punto.
- La encía superior estaba pegada al labio, cuando en el gato queda ~5 mm arriba, cubierta por el
  labio superior.
- La garganta no seguía a la mandíbula.

**Cómo aplicarlo** (`malla._abrir_boca`, `pesos._peso_mandibula`, shape key `labio_abre`):
1. **Corte:** un camino de aristas por Dijkstra pegado a `labio_z(q)`, de comisura a comisura, con
   la comisura en y = -0,234 (espacio v1). Llévalo a la curva y sepáralo con `split_edges`, con
   `crease_edge = 1` en el borde. Marca cada lado con el atributo `labio` (+1 arriba, -1 abajo).
2. **Cavidad:** anillos desde el borde hacia la garganta. La altura de cada anillo se mide respecto
   de `labio_z` en su propio punto (piso ~5 mm abajo, paladar arriba). La mitad inferior va más
   angosta, porque la mandíbula lo es.
3. **Dientes:** por largo de arco sobre el anillo de la encía (superior +5 mm, inferior -1,6 mm),
   con la base hundida y a tamaño real; el canino inferior va delante del superior.
4. **Labio:** `labio_abre` (driver: giro X de `jaw`) retrae el labio superior 3 mm y baja el
   inferior 1,2 mm. Con la boca cerrada los dientes quedan tapados; al abrir se ven encía y caninos.
5. **Garganta:** la piel bajo la mandíbula sigue en parte a `jaw`.
6. **Arriba o abajo, por topología:** decide qué piel es mandíbula rellenando por aristas desde
   el borde inferior delante de la comisura (atributo `mandibula`). El borde del corte son dos
   cadenas enteras, una arriba y otra abajo. Decidirlo por altura, vértice a vértice, dejó aletas
   en la mandíbula y dientes de sierra en el labio superior. Además, relaja el camino del corte
   antes de separarlo, porque Dijkstra zigzaguea.
7. **Control:** un `BVHTree` de la piel que liste los puntos de cavidad, lengua y dientes que
   quedan fuera en reposo, y primeros planos con la cavidad pintada de un color llamativo para
   verla sin ambigüedad.
