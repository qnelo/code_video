# Modelo realista de Dragón Chino (*Lóng* / 龍 — `dragon_chino.blend`)

Dragón de la mitología china construido 100 % por código para **Blender 5.x** (compatible con
`BLENDER_EEVEE` y `CYCLES`), sin dependencias ni licencias de terceros. Diseñado y validado
visualmente contra esculturas imperiales chinas en `referencias/`.

## Qué incluye

- **Escala real 1:1 en metros:** mira hacia `-Y`, plantas en `Z = 0`, simetría exacta en `X = 0`
  (`+X` izquierda `.L`, `-X` derecha `.R`).
  - Longitud total (punta del hocico a punta de cola): **~7,56 m**.
  - Cabeza: **~0,75 m** de largo (calibrada para que al integrarse en `las-gatas-y-el-dragon` pase
    justa por la puerta de 0,90 m sin escalados extremos).
  - Cuello serpentino erguido en S: **~1,48 m** (7 vértebras cervicales).
  - Tronco musculoso sin alas: **~2,29 m** (8 segmentos torácico-lumbares).
  - Cola serpentina: **~3,04 m** (15 segmentos) terminada en penacho caudal.
  - **4 manitos chiquititas imperiales** (~0,84 m, ~11 % del largo total) con **5 dedos prensiles
    articulados** (pulgar oponible + 4 dedos en abanico radial, 3 falanges por dedo) y 20 garras
    curvas tipo águila.

- **Malla anatómica esculpida** ([malla.py](malla.py), [anatomia.py](anatomia.py)):
  - Cabeza fiera de dragón chino: *stop* craneal marcado, arcos superciliares óseos altos,
    órbitas oculares realmente abiertas con párpados superior e inferior, bulbo nasal bilobulado con
    **fosas nasales abiertas y profundas**, espolones faciales, cuernos ramificados de ciervo
    (*lùjiǎo*), orejas/aletas auriculares anchas y bigotes largos articulados (*lóngxū*).
  - **Boca abierta real y dentadura completa de 48 piezas:** ranura labial separada hasta la
    comisura profunda, paladar y encías superiores (`head`), piso bucal y encías inferiores (`jaw`),
    garganta profunda incandescente (`Garganta_Fuego`), 26 dientes superiores + 22 dientes inferiores
    (colmillos curvos, incisivos y molares serrados) y lengua larga bífida articulada en 4 segmentos.
  - **Cresta dorsal de 46 espinas** queratinosas desde la nuca hasta la cola y placas ventrales
    segmentadas (*scutes*).

- **Rig biomecánico `Rig_Dragon` de 148 huesos con 0 ciclos de dependencia** ([rig.py](rig.py),
  [pesos.py](pesos.py)):
  - Columna serpentina (`spine_01..08`) + hueso `breathing`.
  - Cuello de 7 vértebras (`neck_01..07`) con **modo dual FK / IK** (`head_ik_influence`,
    `ctrl_head_target`, `neck_stretch`) y `head.inherit_scale = "NONE"`.
  - Mandíbula (`jaw`, `-X` abre hasta 58°), lengua (`tongue_01..04`), ojos con seguimiento
    (`ctrl_eye_target`), membrana nictitante (`nictitating_L/R`), orejas (`ear.L/R`) y bigotes
    (`whisker_01..05.L/R`).
  - 4 extremidades con IK/FK, Pole Targets exactos (0,000004 m de error en reposo) y 5 dedos × 3
    falanges por extremidad con control aditivo de agarre (`grip_arm_L/R`, `grip_leg_L/R`).
  - **10 Shape Keys faciales y corporales** con drivers: `blink.L/R`, `squint.L/R`, `wide_eyes`,
    `brow_angry`, `brow_curious`, `snarl_roar`, `nostril_flare` y `throat_inflate`.

- **Escamas PBR, melena y presets** ([materiales.py](materiales.py), [melena.py](melena.py)):
  - **Escamas imbricadas direccionales** estilo carpa *koi* / dragón chino sobre atributos continuos
    `dragon_s` y `dragon_theta`, con domo convexo, iridiscencia especular sutil y surcos oscuros
    mate; **placas ventrales** transversales; ojo reptiliano con **pupila vertical dilatable**
    (`pupil_dilation`).
  - **Melena, barba, mechones de codos/rodillas y penacho caudal** con 9 500 Hair Curves de Blender
    5.x anclados en `UVMap_Melena` disjunto + `rest_position` (0 mechones flotantes).
  - **4 Presets PBR:** `IMPERIAL_ESMERALDA` *(por defecto)*, `OBSIDIANA_BRASA` *(paleta pensada
    para `las-gatas-y-el-dragon`)*, `CARMIN_IMPERIAL` y `AZUR_CELESTE`.

- **Efectos procedurales integrados de Fuego y Humo** ([efectos.py](efectos.py)):
  - **Humo por las fosas nasales (`smoke_nostril_L`, `smoke_nostril_R`):** volúmenes 3D animados por
    `#frame` anclados a `nostril.L/R` con flotabilidad vertical, más helper `disparar_resoplido()`.
  - **Llamarada de fuego por la boca (`fire_intensity`, `fire_reach`, `throat_glow`):** volumen
    multicapa (núcleo blanco-oro → naranja → rojo → humo oscuro), 90 chispas incandescentes y luces
    dinámicas `Luz_Fuego_Dragon` + `Luz_Garganta_Dragon`.

- **Poses y acciones horneadas a 30 fps** ([poses.py](poses.py)):
  - Poses: `pose_reposo`, `pose_vuelo_serpentino`, `pose_acecho_puerta`, `pose_aliento_fuego`,
    `pose_enroscado`, `pose_cuello_arriba`, `pose_cuello_abajo`.
  - Acciones horneadas en `dragon_chino.blend`: `Ondulacion_Vuelo`, `Caminata_Serpentina`,
    `Aliento_De_Fuego`, `Expresiones_Cabeza`.
  - `capa_vida(arm, f_ini, f_fin, semilla)`: respiración, parpadeos naturales y hilitos de humo.

## Uso rápido

```sh
# Regenerar dragon_chino.blend (tarda ~10 s)
blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/generar_dragon.py
blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/generar_dragon.py -- \
    --preset OBSIDIANA_BRASA --salida modelos/dragon/dragon_obsidiana.blend

# Verificar métricas de malla y pruebas del rig
blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/probar_malla.py -- --rig

# Suite completa de hojas de validación visual + video demo MP4 (Cycles CPU)
blender -b --factory-startup --python-exit-code 1 --python modelos/dragon/probar_dragon.py -- \
    [--solo frentes,detalles,poses,expresiones,variantes] [--video]
```

## Registro de correcciones y aprendizajes

Todas las iteraciones de mejora y comparaciones contra las referencias reales de dragones chinos
están documentadas en [APRENDIZAJES.md](APRENDIZAJES.md).

## Integración futura en `proyectos/las-gatas-y-el-dragon/escena.py`

```python
from modelos.dragon.generar_dragon import crear_dragon
from modelos.dragon import poses as D
from modelos.dragon.efectos import disparar_resoplido

dragon = crear_dragon(coleccion, nombre="Dragon", preset="OBSIDIANA_BRASA")
arm = dragon["armature"]
arm["head_ik_influence"] = 1.0   # usar ctrl_head_target con ik_stretch igual que el rig anterior
arm["neck_stretch"] = 0.5
D.abrir_boca(arm, 25.0, snarl=0.5)
disparar_resoplido(arm, frame_inicio=445, intensidad=0.9)
```
