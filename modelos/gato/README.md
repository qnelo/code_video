# Modelo genérico de gato doméstico (`gato_generico.blend`)

Modelo 3D propio y reutilizable de un gato doméstico (*Felis catus*) construido 100 % por código
para **Blender 5.x** (compatible con Blender 5.0–5.3+, tanto en `BLENDER_EEVEE` como en `CYCLES`,
sin dependencias externas ni licencias de terceros).

## Qué incluye

- **Escala real 1:1 en metros:** mirando hacia `-Y`, plantas de las patas en `Z = 0`, simetría
  exacta en `X = 0` (`+X` izquierda `.L`, `-X` derecha `.R`), sin factores de escala artificiales.
- **Malla orgánica quad continua** ([malla.py](malla.py)) con subdivisión Catmull-Clark nivel 2:
  cráneo abovedado con stop nasal, almohadillas de bigotes, trufa esculpida, orejas triangulares
  con concha hueca, órbitas y párpados geométricos reales, boca interna con lengua y colmillos,
  4 patas digitígradas con dedos y almohadillas, garras retráctiles y cola ahusada.
- **Rig biomecánico de 76 huesos y 0 ciclos de dependencia** ([rig.py](rig.py) y [pesos.py](pesos.py)):
  - Columna flexible de 6 segmentos + hueso `breathing` dedicado.
  - Cuello de 3 segmentos + `head` como padre directo de orejas (3 seg.), ojos, mandíbula y lengua.
  - **Escápulas flotantes** (`scapula.L/.R`), IK de cadena única con Pole Target detrás del codo y
    control de muñeca (`ctrl_wrist_pivot.L/.R`).
  - **Patas traseras digitígradas** con Pole Target delante de la rodilla y control independiente
    del corvejón (`ctrl_hock_pivot.L/.R`) para sentarse, echarse y cargar saltos.
  - Switch FK/IK por pata (`ik_front_L/R`, `ik_back_L/R`), cola de 10 segmentos en FK limpia y
    13 Shape Keys faciales/morfológicos conectados por drivers.
- **Pelaje moderno con Hair Curves + Geometry Nodes** ([pelo.py](pelo.py)) y materiales PBR
  multi-patrón ([materiales.py](materiales.py)):
  - 56 000 hebras peinadas en la dirección biológica de cada región, deformadas sobre la superficie
    con `GeometryNodeDeformCurvesOnSurface` y piloerección animable (`erizado`).
  - Bigotes (vibrisas mistaciales, superciliares y genales) compatibles con la opacidad sub-píxel
    `s["bigotes"]` usada en `las-gatas-y-el-dragon`.
  - Ojos procedurales con iris fibroso y **pupila vertical-a-redonda animable** (`pupil_dilation`).
  - Presets incluidos: `ATIGRADO_NARANJA`, `NEGRA`, `CAFE` (tuerta ojo derecho), `TUXEDO`,
    `SIAMES` y `GRIS_RUSO`.
- **Biblioteca de poses y acciones horneadas** ([poses.py](poses.py)):
  - Poses: `pose_reposo`, `pose_esfinge`, `pose_sentado`, `pose_acecho`, `pose_arco_erizado`,
    `pose_estiramiento`, `pose_rampante`.
  - Acciones en `gato_generico.blend`: `Caminar`, `Correr`, `Saltar` (4 fases) y `Expresiones_Cabeza`.

## Uso rápido

### 1. Regenerar `gato_generico.blend` (con cualquier preset o densidad)

```sh
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/generar_gato.py
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/generar_gato.py -- \
    --preset NEGRA --pelos 45000 --salida modelos/gato/gato_negro.blend
```

### 2. Validar visualmente (hojas de frentes, poses, movimiento/salto, expresiones y video demo)

```sh
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_gato.py
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_gato.py -- --video
```

### 3. Integración futura en `proyectos/las-gatas-y-el-dragon/escena.py`

```python
from modelos.gato.generar_gato import crear_gato
from modelos.gato import poses as G

negra = crear_gato(coleccion, nombre="Negra", preset="NEGRA", cantidad_pelo=45000)
cafe  = crear_gato(coleccion, nombre="Café",  preset="CAFE",  cantidad_pelo=45000)

G.pose_esfinge(negra["armature"], lado=1, dormido=True)
G.pose_esfinge(cafe["armature"],  lado=-1, dormido=True)
```

O bien enlazando la colección `Gato_Generico` directamente desde `modelos/gato/gato_generico.blend`
(marcada como Asset para el Asset Browser de Blender 5.x).
