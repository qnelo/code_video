# Aprendizajes y registro de correcciones del modelo de Dragón Chino

Registro cronológico de los problemas detectados al comparar cada avance contra las imágenes de
referencia reales en `referencias/` (`ref_01_muro_nueve_dragones.jpg`,
`ref_02_estatua_dragon_chino.jpg`, `ref_03_dragon_puente_longmen.jpg`, `ref_04_cixi_dragon.jpg`,
`ref_05_boca.jpg`), su causa raíz y la corrección aplicada.

---

## Iteración 1 → Iteración 2: Malla base, cráneo, ojos, cuernos y manitos

### Problemas detectados en `malla_hoja.png` (v1)
1. **Ojos completamente tapados por la piel del cráneo:** al esculpir la cuenca hundiendo vértices
   sin abrir un hueco topológico, la malla del cráneo cubría el globo ocular (`OJO_L.x = 0.128`
   quedaba dentro de `rx = 0.188`). En las referencias (`ref_01`, `ref_02`, `ref_04`, `ref_05`) los
   ojos del dragón chino son grandes, prominentes y enmarcados por párpados gruesos bajo arcos
   superciliares muy marcados.
2. **Hendidura negra en la línea central del cráneo y hocico (`X = 0`):** los desplazamientos
   gaussianos de escultura (`p.x += ...`) movieron los vértices del plano sagital fuera de `X = 0`,
   impidiendo que `Mirror` con `merge_threshold` fundiera la costura central.
3. **Hocico demasiado liso y redondeado; narinas apenas legibles:** faltaba el *stop* craneal
   marcado entre frente y puente nasal, el bulbo nasal bilobulado elevado y el anillo nasal abierto
   que distinguen al dragón chino (`ref_01`, `ref_02`, `ref_05`).
4. **Cuernos demasiado delgados y rectos; orejas como palillos:** en `ref_02` y `ref_04` los
   cuernos de ciervo (*lùjiǎo*) tienen base gruesa anillada y curva elegante en S, y las orejas son
   aletas anchas y lanceoladas.
5. **Cuello y cuerpo demasiado rectos/tubulares:** en `ref_02` el cuello sube erguido en S con una
   cresta dorsal alta y dramática.
6. **Manitos en forma de "tenedor" plano:** los dedos salían demasiado paralelos y rectos. En
   `ref_02` y `ref_04` la mano imperial de 5 dedos se abre en abanico radial con pulgar oponible
   bien separado hacia atrás-adentro, nudillos marcados y garras curvas tipo águila.
7. **Error de API Blender 5.x en `mesh.attributes.new()`:** guardar una referencia Python a un
   atributo y crear nuevos atributos después invalida el bloque CustomData (`sequence length mismatch
   needed 0` en `foreach_set`).

### Correcciones aplicadas en Iteración 2
- **Órbita ocular abierta + párpados reales (`_abrir_orbita_y_parpados`):** se eliminan las caras
  sobre el globo, se modela el borde almendrado con la capa `parpado` (`+1` superior / `-1` inferior)
  y se extruyen dos anillos hacia adentro para formar el labio del párpado y el fondo de cuenca.
- **Bloqueo hermético de simetría (`verts_centro`):** todos los vértices creados en `X = 0` se
  re-clavan a `p.x = 0.0` al terminar la escultura analítica.
- **Escultura craneal fiera:** stop pronunciado, arcos superciliares altos (`+0.072 m`) con valle
  interocular, bulbo nasal bilobulado elevado y anillo/cavidad profunda de narinas.
- **Cuello erguido en S (`Z = 1.62 m`), espinas dorsales más altas, cuernos más robustos y manitos
  imperiales en abanico radial (`-96°` a `+58°`) con garras curvas en gancho.**
- **CustomData seguro en Blender 5.x:** crear todos los atributos primero y re-obtener por nombre
  `mesh.attributes[nombre].data.foreach_set(...)`.

---

## Iteración 2 → Iteración 3: Narinas abiertas, CustomData en Blender 5.x, signos del rig, boca y parpadeo

### Problemas detectados en `malla_hoja.png` (v2) y `rig_hoja.png` (v1–v3)
1. **Narinas cerradas tras Subsurf (v2):** un desplazamiento analítico sin hueco topológico es
   absorbido por `Corrective Smooth` + `Subsurf`. Además, filtrar caras con un radio estricto desde
   un punto estimado dejó 0 caras seleccionadas cuando el bulbo nasal subió con la escultura.
2. **Parche dentado alrededor del ojo (v2):** asignar `Borde_Parpado` a caras tocadas por el anillo
   externo de la órbita creaba un recorte en diente de sierra.
3. **Explosión de pesos en `Dragon_Cuerpo` al usar `vertex_groups.add()` (rig v1):** cachear
   `parte_attr = mesh.attributes.get("parte")` y luego mutar `cuerpo.vertex_groups` dentro del bucle
   en Blender 5.0.1 reasignó el bloque de `CustomData`, haciendo que la punta del hocico leyera
   basura (`parte = 1.0`) y se pegara a `hand.R`.
4. **Salto de brazos/piernas (71°/104°) y ojos (328°) en reposo (rig v1):**
   - `pole_angle` fijo en ±90° no coincidía con el roll local de `upper_arm`/`thigh`.
   - `ctrl_eye.L/R` en `-Y` recto chocaba con `yaw_out_deg = 32°`.
5. **Signo invertido en mandíbula, cuello y agarre de dedos (rig v2):** los huesos que apuntan a
   `-Y` con `roll_axis = +Z` tienen su eje `+X` local apuntando hacia `-X` mundo (`Y × Z = X`), por
   lo que `+X` sube/cierra y `-X` baja/abre (mandíbula abre con `-X`, dedos cierran puño con `-X`,
   cuello sube con `+X` y baja con `-X`).
6. **Cortina colgante en la punta del hocico al abrir la boca a 46° (rig v3):** los vértices del
   borde labial superior quedaron en `z ≈ labio_z`, recibiendo peso ~0.5 de `jaw` y bajando a mitad
   de camino delante de los dientes superiores.
7. **Media luna de córnea asomando en parpadeo cerrado (rig v3):** Catmull-Clark Subsurf contrae la
   esfera del párpado superior hacia adentro al bajarlo sobre el globo.

### Correcciones aplicadas
- **Narinas topológicas reales (`_abrir_narinas`):** selecciona las 2 caras superficiales más
  cercanas del bulbo nasal mirando hacia `nar_dir`, forma el ala nasal abultada y extruye 2 anillos
  hacia adentro con fondo cerrado y material `Narinas_Oscuras`.
- **Delineado fino del párpado:** solo los anillos internos extruidos (`|parpado| ≈ 2`) llevan
  `Borde_Parpado`. Línea labial alineada a `A.labio_z(v.co)` antes de `split_edges`.
- **Lectura segura de atributos (`_leer_attr_float`):** copiar todos los atributos a listas Python
  con `foreach_get` antes de tocar `vertex_groups` o `shape_keys`.
- **Error de reposo = `0.000004 m` y `0 ciclos de dependencia`:** `pole_angle` calculado
  analíticamente con `atan2(vp.dot(z_ax), vp.dot(x_ax))`, polos en el plano exacto de flexión y
  `ctrl_eye.L/R` colocado sobre el rayo exacto `oc + dir_mira * 2.2`.
- **Signos biomecánicos unificados:** `Limit Rotation` de `jaw` en `[-58°, +4°]`, driver de
  `ctrl_grip` en `-46° * v` (cierre natural hacia la palma).
- **Aislamiento neto de labios:** `cad_sup` y su anillo adyacente marcados explícitamente con
  `boca_parte = +1.0` (100 % `head`) y `cad_inf` con `-1.0` (100 % `jaw`) en `_abrir_boca_y_cavidad`.
- **Parpadeo 100 % hermético:** `r_seguro = ojo_r * 1.18` con solape de 8 mm compensando Subsurf.

---

## Iteración 3 → Iteración 4: Lookdev de escamas cefálicas, membrana nictitante, melena sedosa y fuego

### Problemas detectados en `anatomia_detalle_hoja.png` y `expresiones_hoja.png` (v1)
1. **Membrana nictitante tapando medio ojo en reposo:** el casquete semiesférico cubría la mitad
   interna de la córnea cuando `nictitating = 0.0`.
2. **Melena tipo "escoba/palillos" y barba sobre los labios:** radio de raíz `0.0042 m` (8,4 mm de
   diámetro) resultaba rígido en primer plano, y la barba se extendía demasiado hacia el mentón
   frontal cruzando delante de los dientes inferiores.
3. **Convergencia polar de escamas en la punta del hocico:** el patrón imbricado `(dragon_s,
   dragon_theta)` se ve excelente en el cuello/cuerpo (`det_04`), pero converge en líneas finas
   sobre el extremo del hocico (`reg = 1`).
4. **Encías/lengua pálidas bajo la luz interna y tirita residual en parpadeo:** el párpado superior
   aún dejaba ver ~4 mm en la esquina superior del globo tras Catmull-Clark, y las encías se veían
   demasiado rosadas claras.
5. **Encuadre y luminosidad de la llamarada de fuego:** al arquear el cuello en `pose_aliento_fuego`,
   la boca sube a `Z ≈ 2.1 m` y la cámara fija en `Z = 1.48 m` cortaba el chorro; además, el umbral
   de ignición volumétrico (`0.14`) atenuaba demasiado las lenguas externas de la llama.

### Correcciones aplicadas en Iteración 4
- **Membrana nictitante retraída:** driver de escala `1.0 if v > 0.02 else 0.0` + barrido angular
  de `-55°` a `+50°`; en reposo se ve el 100 % del iris ámbar y pupila vertical.
- **Melena 3× más fina y sedosa:** 13 500 Hair Curves con radio `0.0011–0.00145 m`, sien retrasada
  a `y > -2.18` (despeja los ojos) y barba a `y > -2.44` (despeja los dientes).
- **Placas cefálicas 3D en la cabeza:** la cabeza (`reg = 1`) y manitos (`reg = 2`) usan placas
  Voronoi orgánicas 3D sobre `rest_position`, mientras cuello/cuerpo/cola mantienen las escamas
  imbricadas estilo carpa *koi*.
- **Parpadeo 100 % sellado (`r_seguro = ojo_r * 1.26`), boca/lengua carmesí profundo y llamarada
  volumétrica más viva (`em_str` hasta 88, umbral 0.06) con encuadre dinámico sobre
  `mouth_fire_emitter`.**

---

## Iteración 4 → Iteración 5: Fuego turbulento orgánico y humo rizado

### Ajuste detectado en `expresiones_hoja.png` (v2)
- En `expr_06_llamarada_closeup` la llamarada ya se veía luminosa y bien encuadrada, pero su
  contorno cónico lucía demasiado recto ("soplete/láser") y el origen (`Z = 1.515`) salía
  ligeramente pegado al labio superior.

### Corrección aplicada
- **Origen centrado en la boca abierta:** `mouth_fire_orig = (0.0, -2.36, 1.470)` inclinado `-10°`
  hacia abajo para brotar limpiamente entre ambas arcadas dentales.
- **Recorte turbulento del volumen (`env_turb`):** restar ruido 3D distorsionado (`Distortion =
  1.65`) a la envolvente radial del fuego y del humo nasal (`Distortion = 1.45`) rompe los bordes
  cónicos en lenguas de fuego y volutas de humo orgánicas.

---

## Iteración 5 → Iteración 6: Cráneo rígido bajo `neck_stretch` y ojos salientes

### Problemas detectados en producción (`proyectos/las-gatas-y-el-dragon`, Escena 2)
1. Al activar `neck_stretch` en el cuello IK (`neck_07` escalado a `1.37×`–`1.88×`), las cuencas
   oculares heredaban hasta **52 % de peso de `neck_07`** vía `_pesar_por_cadena`, inflando el
   cráneo y desplazando los párpados hasta **11 cm** respecto a `Dragon_Ojo_L/R` (rígidos en
   `head` con `inherit_scale = "NONE"`).
2. Geométricamente, `OJO_L` (`X = 0.140`, `r = 0.049`) quedaba 3–5 cm por detrás del saliente
   lateral de la ceja (`X ≈ 0.212`) y el pómulo (`X ≈ 0.220`), generando un efecto de ojos
   hundidos en planos laterales y 3/4.

### Correcciones aplicadas
- **Cráneo 100 % rígido (`pesos.py`):** `_suave(-1.92, -2.12, p.y)` aísla completamente cuencas,
  cejas, cuernos y hocico en `head` (y `jaw` en mandíbula) con `0 %` fuga de `neck_*`.
- **Ojos prominentes y reborde orbital convexo (`anatomia.py` y `malla.py`):** `OJO_L` movido a
  `(0.168, -2.295, 1.662)`, `radius = 0.056`, `yaw_out_deg = 42°`; borde del párpado pegado al
  ecuador (`+0.16 * r`), 1-ring vecino nivelado sin cráter y salientes laterales de ceja/pómulo
  moderados (`0.030` / `0.024`). Parpadeo (`blink = 1.0`) verificado hermético (`min_r = 0.086 m`).

