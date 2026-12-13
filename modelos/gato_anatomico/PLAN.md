# Plan Maestro: Modelo Anatómico de Gato Doméstico (`modelos/gato_anatomico/`)

Este proyecto construye desde cero un modelo anatómico hiper-detallado de gato doméstico (*Felis catus*, ~4,5 kg) 100 % por código en **Blender 5.x**, siguiendo la plantilla genérica de capas VFX definida en [METODOLOGIA_MODELADO_ANATOMICO.md](../METODOLOGIA_MODELADO_ANATOMICO.md).

> **Regla obligatoria de trabajo:**  
> **Hay revisión e intervención humana al término de cada fase.** Al cerrar una fase, se corren las pruebas numéricas, se generan los renders de validación (hoja de contacto / `--playblast`), se actualiza este archivo y **no se comienza la siguiente fase hasta recibir aprobación o feedback explícito del usuario**.

---

## 1. Objetivo y brechas a resolver respecto a `modelos/gato/` (v1/v2)

El modelo anterior ([../gato/README.md](../gato/README.md)) se generó con un tubo *lofted* de superelipses + gaussianas estáticas y rig sin capa muscular activa. Este nuevo proyecto resuelve de raíz todas sus limitaciones:

1. **Estructura ósea real:** cráneo con arcos cigomáticos y órbitas, mandíbula con cóndilo/coronoides, columna por regiones reales (C7 / T13 / L7 / S3 / Cd18), caja torácica (13 pares de costillas + esternón), **escápula flotante que desliza sobre el elipsoide torácico**, pelvis anatómica (ilion/isquion/pubis) y patas con **4 dedos articulados + almohadillas 3D**.
2. **Estructura muscular viva (Écorché):** 25+ grupos musculares bilaterales + bandas de tronco (separando monoarticulares, biarticulares/periarticulares con Bendy Bones + *via-points* + *wrapping* sobre cápsulas óseas + volumen por longitud de arco real, y láminas envolventes) visibles como capa inspeccionable y usados para empujar y deslizar la piel.
3. **Cabeza, mandíbula y orejas (estándar CatFACS):**
   - Módulo cefálico con topología facial dedicada (loops concéntricos en ojos + tercer párpado, narinas 3D huecas, *whisker pads* en "W", labios gruesos sin efecto "trampilla").
   - Orejas con hélix, concha profunda, **bolsa de Henry** y **hueso ancla escutiforme aislado** (`0.0` peso en el cráneo → **cero deformación craneal** al rotar 180° o aplanar) controlando los **7 Ear Action Descriptors (`EAD101–107`)**.
4. **Fascia, Piel Hero y *Skin Sliding*:** malla quad conformada sobre el molde Écorché + Shape Keys correctivos (PSD) para cadera/ingle, escápula, hombro/axila, codo, rodilla, corvejón y boca + `Corrective Smooth` en pliegues + `Geometry Nodes` (`Skin_Slide_Musculos` sobre `01_Esqueleto` + `02_Musculos`, 100 % determinista, compatible con `--cuadro N`, ARM64 y Colab L4).
5. **Mecánicas felinas completas:**
   - **Caminata** (*Direct Register Walk* con deslizamiento escapular alterno y contrafase pélvica).
   - **Sentado** (descenso de pelvis sobre isquiones, gran curva lumbar en "J", tarsos plegados, pliegue inguinal/muslo real, escápulas altas).
   - **Salto** (4 fases: carga elástica en Z → extensión explosiva → vuelo balístico → aterrizaje con amortiguación escapular).
   - **Frotamiento (*Bunting / Allorubbing*)** (rotación de cabeza + curva lateral en "C" mejilla→oreja→hombro→flanco→base de cola + cola en `?`).
   - Poses adicionales del cortometraje (esfinge, enroscado, acecho, arco erizado, estiramiento, rampante).

---

## 2. Tablero de Fases y Compuertas (Gates con Revisión Humana)

| Fase | Nombre | Módulos principales | Estado | Revisión humana |
|---:|---|---|---|---|
| **Fase 0** | Especificación biométrica, plantilla genérica y harness | `anatomia.py`, `probar_capas.py`, `PLAN.md`, `README.md` | ✅ Aprobada | ✅ Gate 0 aprobado (2026-12-04) |
| **Fase 1** | Capa Ósea (Esqueleto 3D) + Rig Biomecánico + 16 Poses | `esqueleto.py`, `rig_esqueleto.py`, `poses_esqueleto.py` | ✅ Aprobada (base) | ✅ Gate 1 base aprobado (2026-12-04) |
| **Gate 1-ROM** | Remediación cinemática ósea, rig y barridos ROM | `esqueleto.py`, `rig_esqueleto.py`, `poses_esqueleto.py`, `rom_tests.py` | ✅ Aprobada | ✅ Gate 1-ROM aprobado (2026-12-09 · 10/10 PASS) |
| **Fase 2** | Capa Muscular (Écorché Vivo) | `musculos.py` | ✅ Aprobada (base) | ✅ Gate 2 base aprobado (2026-12-05) |
| **Gate 2-ROM** | Remediación cinemática muscular articular (`via-points` + *wrapping*) | `musculos.py`, `esqueleto.py`, `rom_tests.py` | ✅ Aprobada | ✅ Gate 2-ROM aprobado (2026-12-09 · 16/16 PASS) |
| **Fase 3** | Cabeza, Mandíbula, Ojos y Orejas (CatFACS) | `cabeza.py`, `rig_facial.py` | ✅ Aprobada | ✅ Gate 3 aprobado (2026-12-07) |
| **Fase 4** | Fascia, Piel Hero y *Skin Sliding* (v2) | `piel.py`, `deformacion.py` | ✅ Aprobada | ✅ Gate 4 aprobado (2026-12-10 · 21/21 PASS) |
| **Gate 4-ROM** | Remediación piel hero, `Skin_Slide`, PSD y regresión Gates 1–3 | `piel.py`, `deformacion.py`, `rom_tests.py` | ✅ Aprobada | ✅ Gate 4-ROM aprobado (2026-12-10 · 21/21 PASS) |
| **Fase 5** | Motor de Mecánicas Felinas | `mecanicas.py` | 🔄 En revisión humana | ⏳ Pendiente aprobación Gate 5 (25/25 PASS) |
| **Fase 6** | Pelaje (Hair Curves), Vibrisas y Shaders | `pelo.py`, `materiales.py`, `generar_gato.py` | ⬜ Pendiente | ⏳ Pendiente Gate 6 |
| **Fase 7** | Integración en `proyectos/las-gatas-y-el-dragon` | Adaptador + pruebas de escenas | ⬜ Pendiente | ⏳ Pendiente Gate 7 |

---

## 3. Criterios detallados de cada Gate

> **Regla de cierre obligatorio:** Ningún ítem de aprobación humana de un Gate (o sub-gate ROM) puede marcarse `[x]` sin contar con `revisiones/fase_XX_.../reporte_gate_X.json` en `"status": "PASS"` (con `0 Dependency cycle detected`), las hojas close-up ROM (`0%·50%·100%`) archivadas en `revisiones/fase_XX_.../` y el micro-clip `--playblast` (`render/fase{1,2,4}_rom_reel.mp4`) revisado.

### Gate 0 · Especificación Biométrica y Harness
- [x] Plantilla genérica guardada en [../METODOLOGIA_MODELADO_ANATOMICO.md](../METODOLOGIA_MODELADO_ANATOMICO.md) y referenciada en `AGENTS.md`.
- [x] `anatomia.py` define todas las coordenadas, longitudes óseas, proporciones craneales, fórmula dental, elipsoide torácico, articulación mandibular, cartílago escutiforme y rangos ROM con fuentes veterinarias.
- [x] Suite de aserciones `validar_anatomia()` pasa al 100 % (18/18 métricas en rango).
- [x] `probar_capas.py` corre en Blender 5.0.1 ARM64 en modo `--playblast` (Matcap sobre `Emission`) y produce `revisiones/fase_00_biometria/fase0_hitos_hoja.png` en ~6 s.
- [x] **Aprobación humana de Gate 0.** (Proporciones aprobadas; solicitud adicional para Gate 1: validar el esqueleto 3D en un catálogo amplio de 15–16 poses típicas de gato en múltiples ángulos).

### Gate 1 · Esqueleto 3D + Rig Biomecánico + Catálogo de 16 Poses
- [x] **1A (Esqueleto 3D):** 50 mallas óseas rígidas reales (cráneo con arcos cigomáticos/órbitas/narinas/dientes, mandíbula TMJ con coronoides, 7 cervicales, 13 torácicas + 13 pares de costillas + cartílagos + esternón, 7 lumbares, sacro + pelvis 3D con agujero obturador, 18 caudales, escápulas con espina/acromion + clavícula flotante, radio+ulna con olécranon, tibia+fíbula+rótula, calcáneo y 4 dedos + *dewclaw* por pata).
- [x] **1B (Rig):** `Rig_Gato_Anatomico` de 80 huesos con `0 Dependency cycle detected`, deriva IK en reposo `< 0,8 mm`, escápula deslizante sobre el tórax, columna de alta flexibilidad (flexión, lateral y torsión helicoidal), IK/FK limpio en 4 patas y orejas con ancla escutiforme aislada.
- [x] **Validación visual:** Hoja 6-up del esqueleto en reposo (`revisiones/fase_01_esqueleto/fase1_esqueleto_hoja.png`) + **16 poses felinas típicas en 3 ángulos cada una** (8 hojas 3×2 + mosaico 4×4 `revisiones/fase_01_esqueleto/fase1_catalogo_16_poses.png`) + `render/gato_fase1_esqueleto.blend`.
- [x] **Aprobación humana de Gate 1 (base).** (Aprobado 2026-12-04; hojas archivadas en `revisiones/fase_01_esqueleto/`).

### Gate 1-ROM · Remediación de Cinemática Ósea y Rig *(Bloqueante antes de Fase 5)*

Disparado por la auditoría cuantitativa de cinemática ósea en Blender 5.0.1 (2026-12-08), que detectó 7 causas raíz ocultas en los renders de cuerpo entero:
- **Escápula sin superficie guía (`TORAX_ELIPSOIDE` sin usar):** en reposo ya solapa `86` caras con costillas (`32f` húmero↔costillas); en poses flota `26–51 mm` (`08_estiramiento`, `12_salto_vuelo`, `10_acecho`) o se clava profundamente (`175f` y `91/198` verts dentro del tórax en `14_caminata.R`, `102f` en `02_sentado`), agravado por `DAMPED_TRACK` (`Escapula_Sigue_Mano`, hasta `15.5 mm`). La clavícula vestigial soldada a `Hueso_Escapula` se despega hasta `+46.6 mm` del manubrio.
- **Rótula (`patella`) fusionada al fémur:** la distancia del ligamento rotuliano (`18.44 mm` en reposo) varía `20.6 mm` en barrido de rodilla (`+8.5 mm` / `+46 %` en flexión hasta `-12.1 mm` / `-65 %` colapsando dentro de la tibia).
- **Sin hueso *twist* de pronación/supinación (radio+ulna fusionados):** `apuntar()` tuerce antebrazo+olécranon fuera de plano (`Z = -17.4°..+12.4°`), y en `04_esfinge` / `06_enroscado` `carpus` dobla lateralmente `Z = +96.6°..+102.3°` (`max_pen = 11.5 mm`, manos `.L/.R` atravesándose `263–277f`).
- **Ejes locales (`roll`) desalineados y `0` `LIMIT_ROTATION` en todo el rig:** `shin` desalineado `10.18°` y `scapula→humerus` `13.74°` con signos de `local X` inconsistentes; las poses FK y articulaciones no-IK carecen por completo de límites.
- **Bug de brazo de palanca en `pole_elbow`, `pole_knee` y `ctrl_scapula_aim`:** colgados de `ik_paw_*` (`148.8–269.1 mm`), rotar `ik_paw_back` `+20°` dispara `pole_knee` `93.3 mm` (deriva de rodilla `19.8 mm`) y `pole_elbow` `69.0 mm`.
- **Desacople IK y fractura esternal:** `forearm.tail` queda a `31.2 mm` de `ik_wrist_target` en `08_estiramiento` (manos flotando `12.7 mm`); bloques rígidos de caja torácica + desajuste de dueño en Costilla 2 parten el esternón en escalones de `15.0–18.3 mm` (`08_estiramiento`, `13_arco`).
- **Tapas epifisarias (`_hueso_largo`):** generan solapes basales en reposo (`knee +4.0 mm / 5.08 mm`, `radial_head 4.18 mm`, `shoulder 3.46 mm`, coronoides `jaw -2.3 mm`).

**Criterios de cierre bloqueantes (Gate 1-ROM):**
- [x] Proxy torácico + `SHRINKWRAP` (`OUTSIDE_SURFACE`, `use_track_normal=True`) en escápula, ancho de reposo corregido y hueso independiente `clavicle.L/.R`.
- [x] Hueso y driver troclear propios para `patella.L/.R` (ligamento rotuliano `<= 3.5 mm`, medido `2.01 mm`), huesos *twist* en antebrazo y *bisectors* articulares (`bisector_elbow/knee/hock`).
- [x] `roll` normalizado a `(v_padre × v_hijo)`, `LIMIT_ROTATION` (Local Space, FK+IK) desde `A.ROM_ARTICULAR_DEG` en todas las articulaciones mayores, `pole_elbow`/`pole_knee`/`ctrl_scapula_aim` desacoplados de `ik_paw_*` (`0.0 mm` deriva), continuidad esternal `0.0 mm` y tapas epifisarias corregidas.
- [x] **Auditoría numérica (`--fase 1 --rom`):** **`10/10 PASS`** (`0 Dependency cycle detected`, rigidez `5.4e-05`, ROM `0.0°` exceso, IK/dislocación `0.0 mm`, escápula `0` caras solape / `[0.83, 9.79 mm]`, rótula `2.01 mm`, salto angular `15.48°` ROM / `10.85°` transición) → `revisiones/fase_01_esqueleto/reporte_gate_1.json` en `"status": "PASS"`.
- [x] **Validación visual + movimiento:** hojas close-up ROM (`0%·50%·100%`) archivadas en `revisiones/fase_01_esqueleto/` (`fase1_rom_delantera_hoja.png`, `fase1_rom_trasera_columna_hoja.png`, `fase1_rom_corvejon_columna_hoja.png`) + `render/fase1_rom_reel.mp4`.
- [x] **Aprobación humana de Gate 1-ROM.** (Aprobado 2026-12-09).

### Gate 2 · Capa Muscular (Écorché Vivo)
- [x] 28 pares de músculos bilaterales (**56 músculos**: 50 origen→inserción con `STRETCH_TO` + `VOLUME_XZX` + `SWING_Y` + 6 láminas continuas de tronco), calibrados contra literatura científica (*Sacks & Roy 1982*, *Burkholder & Nichols 2004*, *Cuff et al. 2016*, *Grand 1977*, *Richmond & Abrahams 1975* / *Selbie et al. 1993*).
- [x] Morfologías diferenciadas: láminas/abanicos delgados (3–8 mm de espesor: *latissimus dorsi*, *trapezius*, *brachiocephalicus*, *sternocephalicus*, *splenius*, *pectoralis*, *biceps femoris*, *gluteus*, *tensor fasciae latae*, *obliquus externus*, *rectus abdominis*, *temporalis*, *masseter*) + fusiformes esbeltos (*triceps*, *biceps brachii*, extensores/flexores del antebrazo separados, *quadriceps*, *semitendinosus*, *gastrocnemius* + tendón de Aquiles largo, *tibialis cranialis*).
- [x] Validación física y dinámica: **`0 Dependency cycle detected`** (180 huesos totales), volumen muscular superficial **`790,8 cm³` → `838 g`** (`18,6 %` de `4,5 kg`), preservación de volumen verificada en 5 poses (`0,88×` a `1,14×`).
- [x] **Validación visual:** Hojas de revisión actualizadas en `revisiones/fase_02_musculos/` (reposo 6-up + mosaico 4×4 de las 16 poses + 6 hojas multi-ángulo de 12 poses clave) + `render/gato_fase2_ecorche.blend`.
- [x] **Aprobación humana de Gate 2 (base).** (Aprobado 2026-12-05 tras recalibración científica de espesores y afinado del grupo cervical).

### Gate 2-ROM · Remediación de Cinemática Muscular Articular *(Bloqueante antes de Fase 5)*

Disparado por la auditoría cuantitativa de `musculos.py` en Blender 5.0.1 (2026-12-08):
- **Un único hueso recto `STRETCH_TO` para los 50 músculos origen→inserción:** `bulge_min=0.78 / bulge_max=1.32` acota el área transversal (`sx*sz`), rompiendo conservación de volumen cuando `L/L0 > 1.28×` (`pectoralis.L` sube a `198.1 %` en `12_salto` y `159.6 %` en `08_estiramiento`), estira tendones hasta `2.54×`, despega bordes de abanicos (hasta `8.3 mm` en isquiotibiales y `6.7 mm` en `pectoralis`) y gira axialmente láminas sin *up-target* (`96.4°` en `pectoralis`, `60.0°` en `quadriceps`, `59.1°` en `biceps_brachii`).
- ***Bowstringing* y penetración músculo→hueso en biarticulares/periarticulares:** `quadriceps` (target en `shin` mientras rótula estaba en `thigh` → despega `16.1 mm`, `20.8 %` verts dentro del fémur), isquiotibiales (`-33.6` a `-44.3 mm` detrás de rodilla), `gastrocnemius` (`-17.9 mm`, `20.8 %` en tibia), `triceps_long` (`+16.8 mm` al aire en extensión), `sternocephalicus` / `brachiocephalicus` (`16.7–25.0 mm` fuera del cuello), `latissimus_dorsi` (`19.2 mm` despegado de costillas).
- **Bandas de tronco sin conservación de volumen:** `obliquus_externus.L` colapsa a `68.8 %` en `06_enroscado`; `rectus_abdominis.L` oscila entre `83.4 %` y `122.5 %`.
- **Desincronización de contrato e inventario:** `anatomia.py` define 24 `GRUPOS_MUSCULARES` sin consumir y `musculos.py` documenta "26 pares / 48" pero construye 25 pares + 6 bandas = 56, faltando músculos clave de cintura (`serratus_ventralis`, etc.).

**Criterios de cierre bloqueantes (Gate 2-ROM):**
- [x] `musculos.py` actualizado a Écorché v3 (26 pares bilaterales incluyendo `serratus_ventralis` + 6 bandas de tronco = **58 músculos**): extremos tendinosos rígidos (`1.0` a `h_orig`/`h_ins`), cadenas `STRETCH_TO` de 2 segmentos con *via-points* en huesos intermedios (`m_via_*`, `quadriceps → patella.L/.R`), cadenas `m_banda_*` de 3 segmentos con preservación de volumen en bandas de tronco, y modificador determinista `Muscle_Bone_Wrap` (4 pasadas Raycast *backface-only* sobre `01B_Wrap_Huesos`, `0` ciclos de dependencia).
- [x] **Auditoría numérica (`--fase 2 --rom`) + regresión Gate 1-ROM:** **`16/16 PASS`** (`0 Dependency cycle detected`, 10/10 regresión ósea Gate 1-ROM en `PASS`, volumen total `[0.975×, 1.000×]` en 58 músculos, volumen individual `[0.803×, 1.190×]` con `0` fuera y `0` inversiones, deriva de anclaje `0.05 mm <= 3.0 mm`, anti-*bowstringing* `6.72 mm <= 8.0 mm`, penetración músculo→hueso `0.11 %` verts y `1.60 mm <= 2.5 mm`) → `revisiones/fase_02_musculos/reporte_gate_2.json` en `"status": "PASS"`.
- [x] **Validación visual + movimiento:** hojas close-up ROM Écorché (`fase2_rom_delantera_hoja.png`, `fase2_rom_trasera_hoja.png`, `fase2_rom_corvejon_columna_hoja.png`) + reposo + 16 poses archivadas en `revisiones/fase_02_musculos/` + `render/fase2_rom_reel.mp4`.
- [x] **Aprobación humana de Gate 2-ROM.** (Aprobado 2026-12-09).

### Gate 3 · Cabeza, Mandíbula, Ojos y Orejas (CatFACS)
- [x] Topología facial por loops concéntricos (`Cabeza_Piel`, 3 532 caras pre-Subsurf con órbitas profundas de 5 anillos + tercer párpado `Nictitante.L/.R`, trufa SDF nítida + 2 narinas 3D huecas en coma, *whisker pads* en "W", boca cosida con paladar/rugae + 30 dientes + lengua articulada de 3 segmentos y vibrisas mistaciales/superciliares/genales).
- [x] Orejas independientes (`Oreja_Hero.L/.R`) con hélix, concha profunda, trago, bolsa de Henry y ancla escutiforme aislada (`0,000030 mm` de desplazamiento en la bóveda craneal ante todos los EADs extremos).
- [x] Controles CatFACS implementados y verificados en vivo (`0 Dependency cycle detected`): `EAD101–107` (.L/.R), `AU9/10/25/26/27`, `AD81`, `AU200–202`, `AU47/143`, `wide_eyes`, tercer párpado, pupila fotoreactiva (`1,60 → 5,37 mm`) y mirada binocular.
- [x] **Validación visual:** 4 hojas archivadas en `revisiones/fase_03_cabeza_facs/` (360° + close-up trufa/narinas 3D, matriz 7 EADs de orejas, matriz 6 expresiones CatFACS y close-ups de boca abierta) + `render/gato_fase3_cabeza.blend`.
- [x] **Aprobación humana de Gate 3.** (Aprobado 2026-12-07 tras recalibrar la boca en bisagra TMJ pura e incisivos pequeños cuadrados; hojas archivadas en `revisiones/fase_03_cabeza_facs/`).

### Gate 4 · Fascia, Piel Hero y *Skin Sliding*
- [x] Molde Écorché unificado (`BVHTree` sobre Esqueleto Fase 1 + 56 Músculos Fase 2) + malla quad hero unificada `Gato_Hero_Piel` (11 724 caras / 11 628 quads, **`0` aristas no-manifold**, `0` vértices sueltos, apoyo al suelo `z_min = 1,76 mm`, **`0,000000 mm` de desplazamiento craneal** bajo los 7 EADs) con 4 dedos articulados, almohadillas plantares 3D (`pad_mask` suave) y atlas `UVMap_Pelo` 100 % disjunto + `UV_Cara`.
- [x] Pila VFX completa sin ciclos (`0 Dependency cycle detected`): `Armature` (Dual Quaternion con pesos topológicos de extremidades/cola + escápula deslizante + 4 pasadas de difusión) + Shape Keys CatFACS + Shape Keys PSD (`PSD_sit_groin`, `PSD_scapula_protrude`, `PSD_elbow_flex`) + Geometry Nodes `Skin_Slide_Musculos` vivo sobre `02_Musculos` (`Collection Info` → `Geometry Proximity` → `Blur Attribute` 6 iteraciones) + `Corrective Smooth` (`LENGTH_WEIGHTED`) + `Subsurf` vivo.
- [x] **Validación visual (v2):** **8 hojas** archivadas en `revisiones/fase_04_piel/` (reposo 6-up, calce Écorché Rayos X `fase4_calce_ecorche_hoja.png`, comparativa *Skin-Slide* + almohadillas 3D, mosaico 4×4 de las 16 poses y 4 hojas multi-ángulo de 8 poses clave) + `render/gato_fase4_piel.blend`.
- [x] **Aprobación humana de Gate 4** *(aprobado 2026-12-10 junto con Gate 4-ROM).*

### Gate 4-ROM · Remediación de Piel Hero, `Skin_Slide`, PSD y Regresión Acumulada *(Bloqueante antes de Fase 5)*

Disparado por la auditoría cuantitativa de `piel.py` y `deformacion.py` en Blender 5.0.1 (2026-12-08):
- **`PSD_sit_groin_L/R` 100 % invertido (`deformacion.py:442-444`):** `ROTATION_DIFF(pelvis, thigh)` baja en flexión (`0.566–1.034 rad` → `PSD = 0.000` en sentado/esfinge/enroscado/acecho) y sube en extensión (`2.412 rad` → dispara `PSD = 1.000` en pleno `12_salto_vuelo`). Además solo existen 3 pares PSD (`PSD_scapula_protrude` con eje local inclinado `39°`), sin PSD para hombro/axila, rodilla, corvejón, pliegue interno de codo ni enroscado lumbar.
- **`Skin_Slide_Musculos` prácticamente inerte (`p50 = 0.000 mm`, `p95 = 0.14–0.28 mm`, `max = 0.44–0.78 mm`):** `map_push` limita el empuje a `2.4 mm`, `Blur Attribute` (`8` iteraciones, `Weight = 0.90`) lo aplana 3–4×, `map_dist` se apaga en `>= 9.0 mm`, ignora `01_Esqueleto` y carece de relajación tangencial. Deja pasar protrusiones masivas (`scapula +21.4 mm`, `latissimus_dorsi +19.4 mm`, `triceps_long +18.1 mm`, `tensor_fascia +16.7 mm`), además de `932` vértices musculares ya fuera en `00_reposo` (`piel.py:779-827`).
- **`CorrectiveSmooth` (`rest_source='ORCO'`) pelea contra PSD y `Skin_Slide`:** corre *después* de `Skin_Slide_Musculos` aplicando deltas de hasta `13.66 mm` (`12_salto`) que borran el relieve muscular.
- **Sangrado de pesos (6 pasadas de difusión):** produce colapsos de aristas (`min = 0.07×` en `10_acecho`) y estiramientos `max = 5.06×–7.23×`.

**Criterios de cierre bloqueantes (Gate 4-ROM):**
- [x] Reordenar stack de `Gato_Hero_Piel`: `Armature (DQ)` → `CorrectiveSmooth` (`0.56 × 6`, enmascarado en pliegues, *antes* de `Skin_Slide`) → `Skin_Slide_Musculos` (Dual-Ray anti-globo sobre `01C_Slide_Ecorche` = `01_Esqueleto` + `02_Musculos`, `N_smooth` + `Blur(FLOAT_VECTOR)`, `0` ciclos de dependencia) → `Subdivision`.
- [x] Invertir y verificar `PSD_sit_groin` (`0.669 > 0.3` en `sentado`, `0.000 == 0.0` en `salto_vuelo`), `PSD_elbow_flex` por `ROT_X` local, pesos anatómicos corregidos (`calcaneus → hock`, transición cervical `head → neck_4 → neck_3`, máscara central `capa_cola`), y envoltura inversa Écorché→Piel en reposo con relajación tangencial + salvaguarda de arista mínima (`2,2 mm`) y `0` vértices internos fuera en `00_reposo`.
- [x] **Auditoría numérica (`--fase 4 --rom`) + regresión acumulada Gates 1–3:** **`21/21 PASS`** (`0 Dependency cycle detected`, regresión Gate 1-ROM `9/9 PASS` + Gate 2-ROM `6/6 PASS` + aislamiento craneal Gate 3 `0.000000 mm`; `0` no-manifold, `0` sueltos, `z_min = 2.00 mm`; aristas `p01 = 0.500×`, `p99 = 1.812× <= 1.85×` normal / `1.564× <= 2.35×` salto vuelo, `max = 3.291× <= 4.0×`; **`0` verts de `01_Esqueleto` fuera** y `0.07 %` / `1.27 mm <= 1.5 mm` de `02_Musculos`; `PSD_sit_groin = 0.669 / 0.000`; `Skin_Slide` `p95 = 7.74 mm` en `[0.8, 15.0] mm`) → `revisiones/fase_04_piel/reporte_gate_4.json` en `"status": "PASS"` (y regresión `reporte_gate_2.json` confirmada en `16/16 PASS`).
- [x] **Validación visual + movimiento:** hojas close-up ROM **Clay | Rayos X** en flexión máxima (`fase4_rom_delantera_clay_rx_hoja.png`, `fase4_rom_trasera_clay_rx_hoja.png`, `fase4_rom_corvejon_columna_clay_rx_hoja.png`) + reposo, calce Rayos X, Skin-Slide y 16 poses archivadas en `revisiones/fase_04_piel/` + `render/fase4_rom_reel.mp4` (59 cuadros split Clay | Rayos X).
- [x] **Aprobación humana de Gate 4-ROM (habilita Fase 5).** (Aprobado 2026-12-10).

### Gate 5 · Motor de Mecánicas Felinas (Catálogo Expandido: 16 Comportamientos en 4 Bloques)
- [x] Controladores biomecánicos completos (`mecanicas.py`, determinismo puro `0,00000 mm` sin estado acumulado y `0` snaps FK/IK) organizados en 4 bloques del etograma de *Felis catus*:
  - **Bloque 1 · Locomoción y Grandes Saltos:** **Caminar** (*Direct Register Walk*), **Galope Rotatorio** (acordeón espinal + suspensión), **Salto Largo Atlético (`0,82 m × 0,34 m`)** y **Salto Vertical Alto (`0,54 m`)**.
  - **Bloque 2 · Caza y Sigilo:** **Acecho Sigiloso** (*Stalking*, escápulas altas + pupilas dilatadas), **Meneo de Caderas + Emboscada** (*Butt Wiggle → Pounce* `0,60 m`), **Zarpazo / *Batting* de Caza** en trípode y **Esconderse y Asomarse** (*Hide & Peek* con `EAD103` → `EAD101`).
  - **Bloque 3 · Afilado de Garras, Estiramiento y Descanso:** **Afilado de Garras Vertical** (bipedestación sobre poste rascador + zarpazos alternos), **Afilado de Garras Horizontal** (rasgado alterno sobre piso/alfombra), **Estiramiento Felino Completo** (*Front Bow Stretch* → arco *Cat-Camel*) y **Sentarse** (curva en "J" + cola envolvente).
  - **Bloque 4 · Frotaciones y Comportamiento Social:** **Frotación Lateral** (*Allorubbing / Bunting* + cola `?`), **Cabezazo Afectuoso** (*Head-bonk* frente + *elevator butt* + mejilla/mentón), **Frotación en el Suelo** (*Social Roll* panza arriba amasando al aire) y **Amasar / "Hacer Pan"** (*Kneading* + `AU47`), más presets `POSES_CORTOMETRAJE` y capa de vida aditiva (`aplicar_capa_vida`).
- [x] **Auditoría numérica (`--fase 5`) + regresión acumulada Gates 1–4:** **`25/25 PASS`** sobre las 16 mecánicas (`0 Dependency cycle detected`, regresión Gate 1-ROM `9/9 PASS` + Gate 2-ROM `6/6 PASS` + Gate 3 `0,000000 mm` + Gate 4-ROM `4/4 PASS`; `foot_sliding_apoyo = 2,533 mm <= 3,0 mm`, `penetracion_piso = -1,54 mm >= -2,0 mm`, `continuidad_angular_mecanicas = 19,68° <= 20,0°/paso`, `determinismo_cuadro_directo = 0,00000 mm <= 0,01 mm`) → `revisiones/fase_05_mecanicas/reporte_gate_5.json` en `"status": "PASS"`.
- [x] **Validación visual:** **17 hojas** archivadas en `revisiones/fase_05_mecanicas/` (16 hojas cronológicas 3×2 + comparativa `fase5_clay_vs_ecorche_hoja.png`) + **4 videos `--playblast` Clay | Écorché por bloque** (`render/fase5_bloque{1..4}_*.mp4`) + **reel maestro concatenado** (`render/fase5_mecanicas_playblast.mp4`, 340 cuadros @ 16 fps) + `render/gato_fase5_mecanicas.blend`.
- [ ] **Aprobación humana de Gate 5.**

### Gate 6 · Pelaje (Hair Curves), Vibrisas y Shaders
- [ ] Hair Curves direccionales siguiendo remolinos anatómicos, vibrisas ancladas a *whisker pads* (`AU200–202`), shaders PBR (trufa húmeda, iris/córnea, SSS en orejas) y presets (`ATIGRADO`, `NEGRA`, `CAFE` tuerta).
- [ ] **Validación visual:** Hojas de mantos, close-ups faciales, 0 mechones flotantes en poses extremas y prueba de tiempo de render.
- [ ] **Aprobación humana de Gate 6.**

### Gate 7 · Integración en `proyectos/las-gatas-y-el-dragon`
- [ ] Integración limpia en [../../proyectos/las-gatas-y-el-dragon/escena.py](../../proyectos/las-gatas-y-el-dragon/escena.py) y playblast comparativo de escenas clave (Escena 3 Ánimo, Escena 4 Pelea, Escena 7 Regreso).
- [ ] **Aprobación humana de Gate 7.**

---

## 4. Registro de revisiones humanas

*(Se completará al cerrar cada Gate con el feedback y los ajustes acordados.)*

- **Gate 0 (2026-12-04):** Aprobado por el usuario. Se incorporó al Gate 1 el requisito de replicar 15–16 posturas típicas de gato vistas desde múltiples ángulos mostrando la estructura ósea completa.
- **Gate 1 (2026-12-04):** Aprobado por el usuario. Se incorporó la carpeta versionada `revisiones/fase_XX_.../` para archivar todas las hojas de revisión por fase dentro del repo.
- **Gate 2 (2026-12-05):** Aprobado por el usuario tras dos iteraciones: (1) recalibración científica de espesores/formas (`lamina` vs `fusiforme`, `871 g`) y (2) afinado del grupo cervical (*sternocephalicus*, *brachiocephalicus*, *trapezius cervical*, *splenius*, `838 g`).
- **Gate 3 (2026-12-07):** Aprobado por el usuario tras iterar la anatomía bucal contra referencias fotográficas y cráneo real de *Felis catus* (comisura adelantada, movimiento mandibular de bisagra TMJ pura, lengua visible sobre el piso bucal e incisivos pequeños cuadrados).
- **Gate 4 v2 (2026-12-07):** En revisión humana (**8 hojas** archivadas en `revisiones/fase_04_piel/`, incluyendo `fase4_calce_ecorche_hoja.png`).
- **Auditoría articular y de harness (2026-12-08):** Auditoría cuantitativa headless en Blender 5.0.1 sobre rig, músculos, piel y harness detectó fallas biomecánicas reales (escápula flotante/clavada, rótula fusionada, `0` `LIMIT_ROTATION`, `pole_knee` con error de palanca, *bowstringing* muscular por `STRETCH_TO` recto, `PSD_sit_groin` invertido y `Skin_Slide_Musculos` inerte). Se actualizó la metodología a validación en 3 niveles + regresión acumulada y se abrieron los sub-gates bloqueantes **Gate 1-ROM**, **Gate 2-ROM** y **Gate 4-ROM** antes de iniciar Fase 5.
- **Gate 1-ROM y Gate 2-ROM (2026-12-09):** Aprobados por el usuario (`10/10 PASS` y `16/16 PASS`, `0 Dependency cycle detected`).
- **Gate 4-ROM (2026-12-10):** Aprobado por el usuario (`21/21 PASS` en [reporte_gate_4.json](revisiones/fase_04_piel/reporte_gate_4.json), `0` ciclos, `0` huesos fuera, `0,07 % / 1,27 mm` músculos, `p99 = 1,812×`, `max = 3,291×`, regresión Gate 2-ROM `16/16 PASS`). Habilita **Fase 5: Motor de Mecánicas Felinas**.
- **Gate 5 (2026-12-10):** En revisión humana tras expandir a **16 mecánicas felinas** en 4 bloques a pedido del usuario (grandes saltos `0,82 m` y vertical `0,54 m`, galope, acecho, *butt wiggle* + emboscada, zarpazo, esconderse/asomarse, afilado de garras vertical y horizontal, estiramiento *Bow→Cat-Camel*, sentado, 3 tipos de frotaciones —lateral, cabezazo y *belly roll* en suelo— y amasado). **`25/25 PASS`** en [reporte_gate_5.json](revisiones/fase_05_mecanicas/reporte_gate_5.json) (`0` ciclos, `foot_sliding = 2,533 mm <= 3,0 mm`, `piso = -1,54 mm >= -2,0 mm`, `continuidad = 19,68°/paso <= 20,0°`, `determinismo = 0,00000 mm`), **17 hojas** archivadas en `revisiones/fase_05_mecanicas/` y **4 videos playblast Clay | Écorché + reel maestro** en `render/`. Pendiente aprobación explícita del usuario para iniciar Fase 6.
