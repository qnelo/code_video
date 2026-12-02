# Las gatas y el dragón

Corto realista, horizontal 16:9 (1920×1080, 30 fps), de unos 80 s. Dos gatas, **Negra** y **Café**
(café atigrada, tuerta), duermen en un departamento pequeño. Un dragón enorme mete la cabeza por la
puerta: ellas huyen al baño, se dan ánimo, lo echan, cierran la puerta y esperan al dueño.

- La cámara va casi siempre a la altura de una gata.
- El dragón no cabe: solo asoman su cabeza y su cuello.
- Al dueño solo se le ven los zapatos, las piernas y una mano.

| # | Escena | Tiempo | Planos |
|---|--------|--------|--------|
| 1 | **Siesta** | 0:00–0:14 | **1A** (0–4 s) Plano general bajo: departamento chico de tarde, sol por la ventana, polvo en el aire. Las gatas duermen acurrucadas juntas sobre el sofá; respiran. **1B** (4–7 s) Primer plano de las caras dormidas; Café con su cicatriz. A Negra le tiembla una oreja. **1C** (7–11 s) Plano desde el suelo hacia la puerta principal: dos golpes y la puerta se abre de un portazo. Entra un resplandor naranja y una sombra enorme cruza el piso. **1D** (11–14 s) Las dos levantan la cabeza de golpe, con las pupilas dilatadas (Café con un solo ojo). |
| 2 | **Huida** | 0:14–0:22 | El hocico del dragón entra por la puerta, con humo en las narinas. Desde un plano por sobre su nuca, gira la cabeza de izquierda a derecha buscando por el living hasta ubicar a las gatas en el sofá. Ellas salen corriendo, patinan en el piso de madera y se meten al baño. La cabeza olfatea el sofá. |
| 3 | **Ánimo** | 0:22–0:32 | En el baño en penumbra, escondidas detrás del inodoro, se miran. Negra le hace a Café la caricia felina de marcaje de olor (deslizando desde la frente/sien, pasando por la base de la oreja y la mejilla, hasta terminar en el cuello) para darse ánimo y ponerse de acuerdo; el único ojo de Café se entrecierra decidido. Levantan la cola. |
| 4 | **Pelea** | 0:32–0:50 | Cortes rápidos con desenfoque de movimiento: Negra salta al hocico y Café le araña la nariz. Primer plano de las garras. El dragón parpadea, resopla, estornuda una nube de humo (el momento cómico) y retrocede. |
| 5 | **La puerta** | 0:50–0:58 | La cabeza sale. Las dos se paran sobre sus patas traseras y empujan la puerta juntas a la vez con ambas patas delanteras apoyadas en la hoja hasta que se cierra con un clic. Se sientan jadeando, con la cola esponjada. |
| 6 | **Espera** | 0:58–1:05 | Time-lapse: la luz del sol recorre el piso y pasa de naranja a azul. Ellas siguen sentadas mirando la puerta. |
| 7 | **El regreso** | 1:05–1:15 | Suenan llaves y se abre la puerta. Entran zapatos y piernas, las gatas se frotan contra ellas y baja una mano a acariciarlas. Remate: la mano se detiene sobre una marca de quemadura en la puerta, y las gatas ponen cara de inocentes. |
| 8 | **Créditos** | 1:15–1:20 | Atribución de los modelos (ver `CREDITOS.md`). |

## Estado

Las 8 escenas están en `escena.py` (0:00–1:20, 2.400 cuadros), una cámara por plano con cortes por
marcador:

| Escena | Cuadros | Planos |
|--------|---------|--------|
| 1 | 1–420 | 1A general, 1B caras, 1C la puerta, 1D el susto |
| 2 | 421–660 | 2A el hocico entra, 2B sobre la nuca buscando de izq. a der., 2C la huida, 2D olfatea el sofá |
| 3 | 661–960 | 3A el baño, 3B la caricia (frente → oreja → cuello), 3C el ojo de Café, 3D colas en alto |
| 4 | 961–1500 | 4A salen, 4B Negra salta al hocico, 4C el zarpazo, 4D el ojo, 4E el estornudo, 4F le bufan, 4G lo arrean |
| 5 | 1501–1740 | 5A la cabeza sale, 5B empujan la puerta en dos patas, 5C sentadas |
| 6 | 1741–1950 | 6A la tarde pasa, 6B anochece |
| 7 | 1951–2250 | 7A las llaves y la puerta, 7B se le frotan, 7C la caricia, 7D la quemadura, 7E inocentes |
| 8 | 2251–2400 | créditos |

```sh
./render.sh proyectos/las-gatas-y-el-dragon --escena 2              # -> render/escena-2.mp4 (~17 s por cuadro)
./render.sh proyectos/las-gatas-y-el-dragon --cuadro 500 --rapido   # revisar un cuadro en borrador
python3 proyectos/las-gatas-y-el-dragon/musica.py                  # -> render/musica.wav (2-3 s)
proyectos/las-gatas-y-el-dragon/unir.sh                             # escenas + música -> render/video.mp4
```

- El dragón (`dragon.py`, que carga el Dragón Chino de `modelos/dragon` en preset `OBSIDIANA_BRASA`)
  vive en el pasillo; solo se ven su cabeza, melena, bigotes y su cuello serpentino, que se estira
  por IK (`head_ik_influence`, `neck_stretch`). Incluye humo procedural en las fosas nasales y
  parpadeo con párpados reales y membrana nictitante. Está oculto en la escena 1 (allí es solo una
  sombra).
- Las gatas usan el nuevo modelo genérico de `modelos/gato` (Negra en preset `NEGRA` y Café en
  preset `CAFE` torbie tuerta), con Hair Curves, bigotes, párpados reales, pupila animable, garras
  retráctiles, cola erizable (`tail_puff` / `erizado`) y ciclos `Caminar` y `Correr`, sin ciclos de
  dependencia.
- El baño tiene un inodoro hecho por código (Poly Haven no tiene) y su propia sonda de luz.
- El dueño (`dueno.py`) son las piernas y la mano derecha de las "Human Base Meshes" (CC0),
  recortadas, vestidas (pantalón, zapatos, puño y manga) y armadas por código. Camina con IK y polos;
  la mano mueve el objeto y dobla la muñeca y los dedos. `probar_dueno.py` lo muestra solo.
- La quemadura es una calcomanía en la cara de la puerta que da al pasillo, visible desde la escena 7.
- En entornos Linux ARM64 sin `libEGL.so.1`, `escena.py` detecta automáticamente la falta de EGL y
  usa Cycles CPU (o puede forzarse con `--cycles --muestras N`).
- La música (`musica.py`) es orquestal y original: la canción de cuna en 6/8 (escenas 1, 3, 6, 7 y
  8), el motivo del dragón en la tuba, la carrera en pizzicato, el galope y la marcha de la pelea. Los
  golpes caen en el cuadro de la acción: los dos golpes en la puerta, el portazo, el susto, el salto,
  los zarpazos, el estornudo ("ah... ah... ¡chú!" con trombón cómico), el clic, las llaves
  (glockenspiel) y el "uh-oh" del fagot cuando la mano toca la quemadura. Lee los tiempos de
  módulo de `escena.py` con `ast`; los de dentro de funciones están copiados con su cuadro.
- Pendiente: efectos de sonido reales (llaves, la puerta, ronroneo); hoy la música los insinúa.
