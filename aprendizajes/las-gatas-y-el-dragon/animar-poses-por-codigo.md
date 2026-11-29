# Para animar por código un rig ajeno: poses armadas desde el reposo, claves de todos los huesos y frame_set() con cuidado

**Contexto:** en las escenas 2 a 6 las gatas saltan del sofá, corren, se esconden, se paran en dos
patas, montan al dragón, empujan una puerta y se sientan. El modelo solo trae dos ciclos: `run`
(15 cuadros) y `Walk` (28).

**Causa:**
- En Blender 5 las acciones ya no tienen `action.fcurves`: las curvas están en
  `action.layers[].strips[].channelbags[].fcurves`.
- `scene.frame_set(f)` reescribe los huesos animados con su valor en f. Si se arma una pose, se llama
  a `frame_set()` para medir algo (la cabeza del dragón) y se agrega un cambio chico, ese cambio cae
  sobre la pose del otro cuadro.
- Entre dos claves, un hueso sin clave intermedia interpola todo el tramo. Si un hueso queda sin
  clave al empezar una acción nueva, se mueve lento durante la anterior.
- Un objeto que salta de lugar en un corte de cámara deja una estela con el desenfoque de movimiento:
  el obturador toma medio cuadro antes y después. El cambio de cámara por marcador no la deja
  (comprobado en la escena 1).
- Armar la animación evalúa la escena cientos de veces, y con el pelo encendido cada evaluación tarda.

**Cómo aplicarlo:**
- Cada pose (`esfinge`, `parada`, `carrera`, `sentada`, `rampante`) primero ubica el objeto, después
  pone todos los huesos en reposo y recién entonces los mueve. Así no depende de lo que había antes.
- La clave va siempre sobre todos los huesos y la transformación del objeto (`clave()`). Para mantener
  una pose, repite la clave al final del tramo.
- Los ciclos del modelo se hornean cuadro a cuadro: se evalúa cada F-curve del ciclo en su fase
  (`fc.evaluate(t)`) y el objeto avanza por una polilínea (`correr()`). Para el salto se usa la fase
  del ciclo con las patas más abiertas.
- Para sentarla, se busca la inclinación del cuerpo que deja los hombros a la altura de las
  delanteras estiradas, y los controladores de las patas van a puntos del piso. Su giro descuenta la
  inclinación del cuerpo: si no, los pies copian el giro y quedan torcidos (`nivelar()`).
- El rumbo de cada clave toma la vuelta corta respecto del anterior: si no, entre dos claves la gata
  gira 360°.
- Los teletransportes de un corte van con dos claves a 0,4 y 0,6 cuadros del corte, para que el
  obturador de cada cuadro vea una sola posición.
- Para que una gata vaya montada en otra cosa (el hocico del dragón), anima primero a la otra y clava
  la ubicación de la gata cuadro a cuadro, con la pose fija.
- Mientras se arma la animación, apaga el pelo en el viewport (`modifier.show_viewport = False`) y
  préndelo al final: el render usa `show_render`.
