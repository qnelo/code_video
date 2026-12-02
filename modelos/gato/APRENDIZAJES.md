# Aprendizajes del modelo de gato

Este es el registro del modelo: una entrada corta por aprendizaje, en el orden en que aparecieron. El
detalle (contexto, causa y cómo aplicarlo) está en `aprendizajes/modelo-gato/`. Lo que vale para
cualquier video también está en "Trampas de la API" de `AGENTS.md`.

## Anatomía y proporciones

- **Un gato se ve zorro por los huesos de arriba de las patas cortos y por el cuello alto, no por
  el largo del torso.** Usa húmero y fémur de 100-108 mm, con C7 a la altura del hombro.
  `probar_malla.py` compara 24 medidas con su rango real.
  → `zorro-por-huesos-cortos-y-cuello-alto.md`
- **El pecho del gato es casi redondo** (alto/ancho ~0,9). Ensancharlo, no profundizarlo: el pecho
  profundo es de cánido.
- **En el gato el húmero queda dentro del tronco y la pata delantera sale a la altura del codo.**
  Si la extruyes desde el hombro hacia atrás, el tubo corre pegado al costado y se cruza consigo
  mismo.
- **Para cambiar proporciones sin reajustar cada región**, evalúa las regiones en el espacio v1 con
  `A.ref(p)` y construye la cabeza con `A.cab()`. Para comprobar que un refactor no cambia nada,
  compara una huella numérica antes y después.
  → `espacio-de-referencia-para-cambiar-proporciones.md`

## Pesos

- **Separar pata y tronco con un umbral de altura rompe al cambiar proporciones**: el vientre se
  pesaba al muslo y el talón caía en la región "cola".
  - Marca en la malla los tubos de las patas (`pata_del` / `pata_tras`), mezcla los pesos con esa
    marca y usa rampas en vez de cortes.
  - Detecta estos errores midiendo el estiramiento de aristas en poses extremas.
    `probar_gato.py` lo hace y falla si alguna arista se estira más de 10 cm.

  → `pesos-por-umbral-de-altura.md`

## Poses y movimiento

- **`u + fase` invierte la secuencia de pisadas** y la caminata sale diagonal: usa `u - fase`.
  Haz los ciclos en el lugar y guarda `velocidad_mps` en la acción.
  → `fase-de-pisada-con-signo-invertido.md`
- **En el galope, compensa la flexión de la columna** girando `cog` la mitad hacia arriba. Si no,
  toda la flexión se acumula hacia adelante y hunde el pecho y la cabeza.
- **Para apoyar una pose echada, mide solo el tronco**: la cola y el talón levantaban el cuerpo
  25 cm. → `apoyar-en-piso-solo-con-el-tronco.md`

## Boca

- **La mandíbula se abre con X positivo** en el espacio del armature. La v1 tenía el signo
  invertido. → `boca-que-abre.md`
- **No cortes la boca borrando una banda de caras elegida por altura.** Queda una escalera que se
  toca en las esquinas. Usa un camino de aristas (Dijkstra) pegado a la línea del labio y sepáralo
  con `split_edges`: deja una ranura de ancho cero, con los labios juntos en reposo.
- **La ranura necesita pliegue (`crease_edge = 1`)** en cuanto la cavidad se cose al borde: si no,
  la subdivisión viva separa los labios ~1 mm.
- **La cavidad bucal va cosida al borde de la ranura**, en anillos: labio interior, encía,
  paladar/piso y garganta. Si la reemplazas con medias esferas sueltas, al abrir se ve un hueco
  negro.
- **La comisura del gato está muy atrás, bajo el ángulo externo del ojo**, cerca de la
  articulación. Si la ranura termina adelante, el carrillo se estira como una membrana al abrir.
  En el gato los labios se separan en todo ese largo.
- **El piso y el paladar se miden respecto de la línea del labio en cada punto.** Si todos los
  anillos convergen a un punto de garganta, el piso sube como un cerro sobre el labio inferior.
- **La mandíbula del gato es más angosta que el hocico.** La mitad inferior de la cavidad y la
  encía inferior van más adentro; si no, asoman por el costado del mentón.
- **La encía superior va ~5 mm sobre el borde del labio.** El labio superior cubre caninos y encía
  con la boca cerrada y se retrae al abrir: `labio_abre`, manejado por el giro de la mandíbula, más
  el `snarl_hiss` del bufido. Con la encía pegada al labio, los caninos cuelgan por fuera con la
  boca cerrada y parecen salir del labio.
- **Coloca los dientes por largo de arco sobre la encía real**, con su base hundida en ella, a
  tamaño real (canino superior ~7,5 mm, inferior ~6,2 mm) y premolares en forma de cuchilla. El
  canino inferior va delante del superior.
- **Decide por topología, nunca por altura, qué piel es labio superior y qué es mandíbula.**
  Junto al corte los vértices quedan a fracciones de milímetro de la curva del labio; comparar
  alturas arrastraba piel del labio superior con la mandíbula y formaba aletas y dientes de
  sierra al abrir.
  - Marca la mandíbula (atributo `mandibula`) rellenando por aristas desde el borde inferior todo
    lo que está delante de la comisura. El corte impide que el relleno cruce.
  - El lazo del corte son dos cadenas entre las dos comisuras: una cadena entera es el labio de
    arriba y la otra el de abajo. Clasificar vértice a vértice dejaba vértices "a media altura",
    cuya columna de la cavidad formaba una membrana.
- **Relaja el camino del corte** (promedio con sus vecinos sobre la curva) antes de separarlo.
  Dijkstra sigue aristas en zigzag y, con pliegue, cada quiebre se vuelve una punta.
- **La piel bajo la mandíbula sigue en parte a la mandíbula.** Si no, al abrir, la mandíbula
  atraviesa la garganta y el interior asoma por debajo.
- **Para encontrar partes que asoman**, prueba cada punto de la cavidad, la lengua y los dientes
  contra la piel con un `BVHTree`. En los primeros planos, baja `camera.clip_start`: con el valor
  por defecto (0,1 m), una cámara a 11 cm corta la cara y aparece una "mancha negra" falsa.

## Entorno

- **Crear una capa de BMesh después de crear vértices invalida las referencias `BMVert`.** Crea
  las capas antes de construir (en `AGENTS.md`).
- **`pkill -f algo.py` mata también al shell cuya línea de comandos contiene ese texto.** Busca el
  PID con `pgrep` y mátalo por número.
