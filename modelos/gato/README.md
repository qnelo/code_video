# Modelo genérico de gato doméstico (`gato_generico.blend`)

Gato doméstico (*Felis catus*, ~4,5 kg) construido 100 % por código para **Blender 5.x**. Se genera
con Blender 5.0.1 (el nativo ARM64 de Ubuntu: blender.org no publica 5.3 para Linux ARM64), usa
solo API que existe en 5.0 y en 5.3, funciona en `BLENDER_EEVEE` y en `CYCLES` y no tiene
dependencias ni licencias de terceros.

## Qué incluye

- **Escala real 1:1 en metros:** mira hacia `-Y`, plantas en `Z = 0`, simetría exacta en `X = 0`
  (`+X` izquierda `.L`, `-X` derecha `.R`).
- **Anatomía medida** ([anatomia.py](anatomia.py)). `probar_malla.py` compara cada medida con un
  gato real y falla si alguna sale de rango:

  | Rasgo | Valor | Fuente |
  |---|---|---|
  | Cruz / nariz a base de cola / hombro a cadera | 25,6 / 45,5 / 29 cm | Poradowski 2024, Macpherson & Ye 1998 |
  | Húmero / radio / metacarpo | 102 / 95 / 35 mm | Prilutsky, Mutlu 2025 |
  | Fémur / tibia / tarso+metatarso | 105 / 115 / 72 mm | ídem |
  | Escápula | 75 mm a ~22° de la vertical | Macpherson & Ye 1998 |
  | Cuello | C7 a la altura del hombro (20 cm); sube a ~60° | ídem |
  | Cabeza | ojo-trufa = 30 % de la cabeza | estándar CFA |
  | Orejas | base ancha en el costado del cráneo; eje a ~30° de la vertical | Feline Grimace Scale |
  | Cola | 30 cm, punta roma | Wikipedia (*Cat*) |

- **Malla** ([malla.py](malla.py)):
  - 32 vértices por vuelta, una subdivisión aplicada y otra viva;
  - pecho redondo, cuello corto y grueso;
  - masas de tríceps, deltoides, isquiotibiales ("muslo de pollo") y pantorrilla;
  - corvejón angosto con talón;
  - hocico corto y romo;
  - **boca que abre como la de un gato**:
    - el labio se rasga a lo largo de una curva que va por el costado hasta la comisura, bajo el
      ojo (los labios cierran en reposo);
    - la cavidad está cosida al borde: labio interior pigmentado, encía, paladar, piso y garganta;
    - la dentadura va sobre la encía real (incisivos, caninos, premolares y carnicera);
    - la lengua apoya en el piso;
    - el labio superior se retrae al abrir (`labio_abre`, manejado por la mandíbula) y deja ver
      encía y caninos.

    Detalle en [APRENDIZAJES.md](APRENDIZAJES.md).
- **Rig de 78 huesos sin ciclos** ([rig.py](rig.py), [pesos.py](pesos.py)):
  - **Escápula flotante:** sigue el alcance de la mano con un Damped Track (40 %) hacia
    `ctrl_scapula_aim`.
  - **Codo y rodilla:** son bisagras del IK con su rango real (25°–165°), usando `ik_min_x`/`ik_max_x`.
  - **Patas digitígradas:** pivotes de muñeca (`ctrl_wrist_pivot`) y de corvejón (`ctrl_hock_pivot`).
  - **Pesos:** separan pata y tronco con la marca de malla `pata_del`/`pata_tras`, de modo que el
    vientre no se estira con las patas.
  - **Cola:** 10 segmentos sin escala heredada (el erizado no se multiplica).
  - **Shape keys:** 13, más Basis (entre ellos `labio_abre`).
- **Pelaje** ([pelo.py](pelo.py), [materiales.py](materiales.py)):
  - 64 000 Hair Curves: pelo de guarda de 24 mm con capa interna, gorguera, "pantalones",
    mejillas, mechones claros en la concha de la oreja y pelo corto en los párpados.
  - **Rayas:** siguen el atributo `franja`: caballa en el tronco, pulseras en las patas y anillos
    en la cola.
  - **Presets:** `ATIGRADO_NARANJA`, `NEGRA`, `CAFE` (tuerta del ojo derecho), `TUXEDO`, `SIAMES` y
    `GRIS_RUSO`.
- **Poses y acciones** ([poses.py](poses.py)):
  - **Poses:** `pose_reposo`, `pose_sentado`, `pose_esfinge`, `pose_enroscado`, `pose_echado_lado`,
    `pose_acecho`, `pose_arco_erizado`, `pose_estiramiento` y `pose_rampante`.
    `apoyar_en_piso(arm)` asienta el tronco en el piso.
  - **Acciones** (30 fps, ciclos en el lugar sin cuadro repetido; `accion["velocidad_mps"]` dice a
    qué velocidad mover el armature para que el pie no patine):
    - `Caminar`: 24 cuadros, secuencia lateral, zancada de 0,41 m, 0,51 m/s.
    - `Correr`: galope rotatorio de 10 cuadros, 3 m/s.
    - `Saltar`: 48 cuadros con vuelo balístico; avanza `accion["avance_m"]`.
    - `Expresiones_Cabeza`.
  - **`capa_vida(arm, f_ini, f_fin, semilla)`:** respiración, parpadeos, giros de oreja y
    sacudidas de la punta de la cola, todo determinista.

## Uso rápido

```sh
# Regenerar el .blend (cualquier preset o densidad); tarda ~10 s
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/generar_gato.py
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/generar_gato.py -- \
    --preset CAFE --salida modelos/gato/gato_cafe_pirata.blend

# Malla sin pelo + medidas anatómicas (sale con error si alguna está fuera de rango)
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_malla.py

# Hojas de validación (Cycles CPU, ~7 min todas) y video demo a 30 fps
blender -b --factory-startup --python-exit-code 1 --python modelos/gato/probar_gato.py -- \
    [--solo frentes,poses,movimiento,expresiones,mantos] [--video]
```

## Integración en `proyectos/las-gatas-y-el-dragon/escena.py` (pendiente)

```python
from modelos.gato.generar_gato import crear_gato
from modelos.gato import poses as G

negra = crear_gato(coleccion, nombre="Negra", preset="NEGRA", cantidad_pelo=45000)
cafe  = crear_gato(coleccion, nombre="Café",  preset="CAFE",  cantidad_pelo=45000)
G.pose_esfinge(negra["armature"], lado=1, dormido=True)
G.capa_vida(negra["armature"], 1, 420, semilla=1, dormido=True)
```

La escena todavía usa el gato CC-BY: hay que reemplazar sus nombres de huesos y su pelo de
partículas (ver `aprendizajes/las-gatas-y-el-dragon/posar-un-rig-ajeno.md`). También se puede enlazar
la colección `Gato_Generico` desde `gato_generico.blend`, que está marcada como Asset.

## Regiones en "espacio v1"

Las máscaras afinadas a mano (cara, nariz, boca, orejas, patrón del manto, pesos) están escritas con
las coordenadas del gato v1. `anatomia.ref(p)` lleva un punto del gato actual a ese espacio y
`anatomia.cab()` hace lo inverso en la cabeza. Así, cambiar proporciones en `anatomia.py`
(`CAB_ESCALA`, `HOCICO_K`, los puntos de las patas) no rompe esas regiones.
