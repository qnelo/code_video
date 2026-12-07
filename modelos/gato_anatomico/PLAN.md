# Plan Maestro: Modelo Anatómico de Gato Doméstico (`modelos/gato_anatomico/`)

Este proyecto construye desde cero un modelo anatómico hiper-detallado de gato doméstico (*Felis catus*, ~4,5 kg) 100 % por código en **Blender 5.x**, siguiendo la plantilla genérica de capas VFX definida en [METODOLOGIA_MODELADO_ANATOMICO.md](../METODOLOGIA_MODELADO_ANATOMICO.md).

> **Regla obligatoria de trabajo:**  
> **Hay revisión e intervención humana al término de cada fase.** Al cerrar una fase, se corren las pruebas numéricas, se generan los renders de validación (hoja de contacto / `--playblast`), se actualiza este archivo y **no se comienza la siguiente fase hasta recibir aprobación o feedback explícito del usuario**.

---

## 1. Objetivo y brechas a resolver respecto a `modelos/gato/` (v1/v2)

El modelo anterior ([../gato/README.md](../gato/README.md)) se generó con un tubo *lofted* de superelipses + gaussianas estáticas y rig sin capa muscular activa. Este nuevo proyecto resuelve de raíz todas sus limitaciones:

1. **Estructura ósea real:** cráneo con arcos cigomáticos y órbitas, mandíbula con cóndilo/coronoides, columna por regiones reales (C7 / T13 / L7 / S3 / Cd18), caja torácica (13 pares de costillas + esternón), **escápula flotante que desliza sobre el elipsoide torácico**, pelvis anatómica (ilion/isquion/pubis) y patas con **4 dedos articulados + almohadillas 3D**.
2. **Estructura muscular viva (Écorché):** ~24 grupos musculares primarios bilaterales ligados origen→inserción (`Stretch To` + `Maintain Volume` + drivers de contracción) visibles como capa inspeccionable y usados para empujar y deslizar la piel.
3. **Cabeza, mandíbula y orejas (estándar CatFACS):**
   - Módulo cefálico con topología facial dedicada (loops concéntricos en ojos + tercer párpado, narinas 3D huecas, *whisker pads* en "W", labios gruesos sin efecto "trampilla").
   - Orejas con hélix, concha profunda, **bolsa de Henry** y **hueso ancla escutiforme aislado** (`0.0` peso en el cráneo → **cero deformación craneal** al rotar 180° o aplanar) controlando los **7 Ear Action Descriptors (`EAD101–107`)**.
4. **Fascia, Piel Hero y *Skin Sliding*:** malla quad conformada sobre el molde Écorché + `Geometry Nodes` (`Skin_Slide_Musculos`) + Shape Keys correctivos (PSD) para sentado/axila/boca/bolsa de Henry + `Corrective Smooth` (100 % determinista, compatible con `--cuadro N`, ARM64 y Colab L4).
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
| **Fase 1** | Capa Ósea (Esqueleto 3D) + Rig Biomecánico + 16 Poses | `esqueleto.py`, `rig_esqueleto.py`, `poses_esqueleto.py` | ✅ Aprobada | ✅ Gate 1 aprobado (2026-12-04) |
| **Fase 2** | Capa Muscular (Écorché Vivo) | `musculos.py` | ✅ Aprobada | ✅ Gate 2 aprobado (2026-12-05) |
| **Fase 3** | Cabeza, Mandíbula, Ojos y Orejas (CatFACS) | `cabeza.py`, `rig_facial.py` | 🔄 En curso | ⏳ Pendiente Gate 3 |
| **Fase 4** | Fascia, Piel Hero y *Skin Sliding* | `piel.py`, `deformacion.py` | ⬜ Pendiente | ⏳ Pendiente Gate 4 |
| **Fase 5** | Motor de Mecánicas Felinas | `mecanicas.py` | ⬜ Pendiente | ⏳ Pendiente Gate 5 |
| **Fase 6** | Pelaje (Hair Curves), Vibrisas y Shaders | `pelo.py`, `materiales.py`, `generar_gato.py` | ⬜ Pendiente | ⏳ Pendiente Gate 6 |
| **Fase 7** | Integración en `proyectos/las-gatas-y-el-dragon` | Adaptador + pruebas de escenas | ⬜ Pendiente | ⏳ Pendiente Gate 7 |

---

## 3. Criterios detallados de cada Gate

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
- [x] **Aprobación humana de Gate 1.** (Aprobado 2026-12-04; hojas de revisión archivadas en `revisiones/fase_01_esqueleto/`).

### Gate 2 · Capa Muscular (Écorché Vivo)
- [x] 28 pares de músculos bilaterales (**56 músculos**: 50 origen→inserción con `STRETCH_TO` + `VOLUME_XZX` + `SWING_Y` + 6 láminas continuas de tronco), calibrados contra literatura científica (*Sacks & Roy 1982*, *Burkholder & Nichols 2004*, *Cuff et al. 2016*, *Grand 1977*, *Richmond & Abrahams 1975* / *Selbie et al. 1993*).
- [x] Morfologías diferenciadas: láminas/abanicos delgados (3–8 mm de espesor: *latissimus dorsi*, *trapezius*, *brachiocephalicus*, *sternocephalicus*, *splenius*, *pectoralis*, *biceps femoris*, *gluteus*, *tensor fasciae latae*, *obliquus externus*, *rectus abdominis*, *temporalis*, *masseter*) + fusiformes esbeltos (*triceps*, *biceps brachii*, extensores/flexores del antebrazo separados, *quadriceps*, *semitendinosus*, *gastrocnemius* + tendón de Aquiles largo, *tibialis cranialis*).
- [x] Validación física y dinámica: **`0 Dependency cycle detected`** (180 huesos totales), volumen muscular superficial **`790,8 cm³` → `838 g`** (`18,6 %` de `4,5 kg`), preservación de volumen verificada en 5 poses (`0,88×` a `1,14×`).
- [x] **Validación visual:** Hojas de revisión actualizadas en `revisiones/fase_02_musculos/` (reposo 6-up + mosaico 4×4 de las 16 poses + 6 hojas multi-ángulo de 12 poses clave) + `render/gato_fase2_ecorche.blend`.
- [x] **Aprobación humana de Gate 2.** (Aprobado 2026-12-05 tras recalibración científica de espesores y afinado del grupo cervical).

### Gate 3 · Cabeza, Mandíbula, Ojos y Orejas (CatFACS)
- [x] Topología facial por loops concéntricos (`Cabeza_Piel`, 3 532 caras pre-Subsurf con órbitas profundas de 5 anillos + tercer párpado `Nictitante.L/.R`, trufa SDF nítida + 2 narinas 3D huecas en coma, *whisker pads* en "W", boca cosida con paladar/rugae + 30 dientes + lengua articulada de 3 segmentos y vibrisas mistaciales/superciliares/genales).
- [x] Orejas independientes (`Oreja_Hero.L/.R`) con hélix, concha profunda, trago, bolsa de Henry y ancla escutiforme aislada (`0,000030 mm` de desplazamiento en la bóveda craneal ante todos los EADs extremos).
- [x] Controles CatFACS implementados y verificados en vivo (`0 Dependency cycle detected`): `EAD101–107` (.L/.R), `AU9/10/25/26/27`, `AD81`, `AU200–202`, `AU47/143`, `wide_eyes`, tercer párpado, pupila fotoreactiva (`1,60 → 5,37 mm`) y mirada binocular.
- [x] **Validación visual:** 4 hojas archivadas en `revisiones/fase_03_cabeza_facs/` (360° + close-up trufa/narinas 3D, matriz 7 EADs de orejas, matriz 6 expresiones CatFACS y close-ups de boca abierta) + `render/gato_fase3_cabeza.blend`.
- [ ] **Aprobación humana de Gate 3.**

### Gate 4 · Fascia, Piel Hero y *Skin Sliding*
- [ ] Molde Écorché unificado + malla quad hero (cuerpo + cabeza + 4 dedos + almohadillas 3D) con topología 100 % manifold y atlas `UVMap_Pelo` disjunto.
- [ ] Pila completa: `Armature` (Dual Quaternion) + Shape Keys PSD + `Geometry Nodes` (`Skin_Slide_Musculos`) + `Corrective Smooth` + `Subsurf` vivo.
- [ ] **Validación visual:** Hojas *clay* sin pelo en reposo y poses extremas (escápulas visibles, pliegue muslo-abdomen al sentarse, tendón de Aquiles, 0 estiramientos fuera de rango).
- [ ] **Aprobación humana de Gate 4.**

### Gate 5 · Motor de Mecánicas Felinas
- [ ] Controladores biomecánicos completos: **Caminar** (*Direct Register*), **Sentarse**, **Saltar** (4 fases), **Frotarse (*Bunting*)** y poses del cortometraje + capa de vida.
- [ ] **Validación visual:** Video `--playblast` multi-ángulo mostrando las 4 mecánicas y transiciones sobre la malla *clay* (con opción de vista lado-a-lado en modo Écorché).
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
- **Gate 3:** En revisión humana — iteración 3 completada: movimiento mandibular ajustado a bisagra TMJ pura (`<` en perfil y `"V"` en frente con cuerpo mandibular más fino y mejilla trasera fija al cuello) e incisivos entre colmillos remodelados a forma cuadrada plana manteniendo su largo (hojas archivadas en `revisiones/fase_03_cabeza_facs/`).
