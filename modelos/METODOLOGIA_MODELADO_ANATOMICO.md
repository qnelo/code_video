# Metodología Genérica de Modelado Anatómico por Código (Blender 5.x)

Esta guía define el flujo estándar de este repositorio para construir **modelos orgánicos de alta fidelidad 100 % por código en Blender 5.x** (animales cuadrúpedos, humanos, aves o criaturas fantásticas) usando el pipeline de capas anatómicas de la industria VFX (*Écorché*), adaptado a un flujo **determinista, auditable y sin simulaciones físicas inestables**.

> **Principio rector:** *La forma y el movimiento de la superficie nacen de la mecánica interna.*  
> Nunca se esculpe ni se riggea la piel "adivinando" volúmenes sobre un cilindro; se construye de adentro hacia afuera (**Esqueleto → Rig biomecánico → Músculos → Cabeza/FACS → Fascia/Piel Hero → Mecánicas → Pelaje/Superficie**) validando cada capa con compuertas visuales antes de pasar a la siguiente.

---

## 1. Arquitectura por capas (Pipeline Écorché Procedural)

```text
Capa 1: Esqueleto 3D real     (huesos rígidos, hitos óseos, articulaciones medidas)
   │
   ▼
Capa 2: Rig Biomecánico       (DAG acíclico, IK/FK, articulaciones reales, pivotes de apoyo)
   │
   ▼
Capa 3: Sistema Muscular      (monoarticulares + biarticulares con B-Bones, via-points y wrapping óseo)
   │
   ▼
Capa 4: Cabeza y FACS         (topología facial por loops, mandíbula, ojos, orejas aisladas, AU/EAD)
   │
   ▼
Capa 5: Fascia y Piel Hero    (malla quad conformada al Écorché + Skin-Slide GeoNodes + PSD + Smooth)
   │
   ▼
Capa 6: Motor de Mecánicas    (locomoción, transiciones, posturas extremas, interacción con entorno)
   │
   ▼
Capa 7: Superficie / Groom    (Hair Curves / plumas / escamas, shaders PBR, presets de personaje)
   │
   ▼
Capa 8: Integración en Escena (adaptador limpio hacia proyectos/<video>/escena.py)
```

### Por qué este enfoque híbrido y no simulación física pura

| Aspecto | Simulación física (Cloth / Soft Body) | Híbrido Écorché + GeoNodes + PSD (Este estándar) |
|---|---|---|
| **Determinismo (`--cuadro N`)** | ❌ Requiere caché secuencial desde cuadro 1 | ✅ Salto directo a cualquier cuadro, resultado bit-a-bit idéntico |
| **Velocidad en CPU / Colab** | ❌ Lenta, propensa a explosiones en movimientos rápidos | ✅ Rápida y estable en Orange Pi ARM64, Pop!_OS y Colab L4 |
| **Inspección de capas** | ❌ Difícil aislar causas de deformación | ✅ Cada capa vive en su colección (`01_Esqueleto`, `02_Musculos`, `03_Piel`, `04_Pelo`) |
| **Mantenibilidad por código** | ❌ Sensible a topología y escala | ✅ Paramétrico, modular y testeable con aserciones automáticas |

---

## 2. Estructura estándar de un proyecto de modelo (`modelos/<criatura>/`)

Cada modelo nuevo vive aislado en su propia carpeta bajo `modelos/` hasta que supera todas sus compuertas y está listo para integrarse en un cortometraje:

```text
modelos/<criatura>/
├── README.md                 # Resumen del modelo, comandos de validación y estado de fases
├── PLAN.md                   # Plan específico de la especie, checklist de Fases y Gates
├── APRENDIZAJES.md           # Registro corto de hallazgos propios (detalle en aprendizajes/)
├── __init__.py
├── anatomia.py               # Tabla métrica real (1:1 en metros), hitos óseos y rangos ROM
├── esqueleto.py              # Capa 1: mallas rígidas de huesos (cráneo, columna, costillas, extremidades)
├── rig_esqueleto.py          # Capa 2: armature biomecánico sin ciclos (IK/FK, pivotes, límites reales)
├── musculos.py               # Capa 3: músculos mono/biarticulares (B-Bones, via-points, wrapping, volumen)
├── cabeza.py                 # Capa 4A: topología facial por loops (ojos, narinas, boca, orejas)
├── rig_facial.py             # Capa 4B: controles FACS / EAD, drivers y shape keys faciales
├── piel.py                   # Capa 5A: molde Écorché + malla quad hero unificada + UVs disjuntos
├── deformacion.py            # Capa 5B: pesos anatómicos, Geometry Nodes Skin-Slide, PSD, Corrective Smooth
├── mecanicas.py              # Capa 6: ciclos de locomoción, poses, transiciones e interacción
├── pelo.py                   # Capa 7A: Hair Curves / grooming direccional / vibrisas (o escamas/plumas)
├── materiales.py             # Capa 7B: shaders PBR, ojos, mucosas, presets de apariencia
├── generar_<criatura>.py     # Ensamblador maestro -> exporta <criatura>.blend con capas organizadas
├── poses_esqueleto.py        # Catálogo de poses canónicas de la especie para validación multi-ángulo
├── rom_tests.py              # Barridos ROM aislados (t ∈ [0,1]), transiciones continuas y auditorías bloqueantes
├── probar_capas.py           # Harness de validación: tests métricos + hojas 6-up/ROM + reporte JSON + reels MP4
├── revisiones/               # Hojas PNG y reportes JSON de cada Gate (VERSIONADOS en git como referencia)
│   ├── fase_00_biometria/
│   ├── fase_01_esqueleto/    # Incluye hojas close-up ROM y reporte_gate_1.json
│   ├── fase_02_musculos/     # Incluye hojas close-up ROM Écorché y reporte_gate_2.json
│   └── ...                   # fase_04_piel/ incluye hojas Clay|Rayos X ROM y reporte_gate_4.json
└── render/                   # Salidas intermedias, logs y .blend de trabajo (ignorado por git)
```

---

## 3. Convenciones obligatorias de espacio y Blender 5.x

1. **Escala real 1:1 en metros:** suelo en `Z = 0`, frente hacia `-Y`, atrás `+Y`, arriba `+Z`, izquierda `.L` en `+X`, derecha `.R` en `-X` (simetría exacta en `X = 0`).
2. **Colecciones por capa:** cada capa se agrupa en su colección dedicada (`01_Esqueleto`, `02_Musculos`, `03_Cabeza_Hero`, `04_Piel`, `05_Pelo`, `00_Rig`) para encender/apagar visibilidad en renders de diagnóstico.
3. **Cero ciclos de dependencia:** verificar el `stderr` real de Blender tras construir el rig y ejecutar `depsgraph.update()` (`Dependency cycle detected` es fallo bloqueante verificado automáticamente por el harness). Todos los targets IK y poles cuelgan de `root` o controles `MCH` independientes, nunca de huesos deformadores hijos ni de controles rotatorios distales.
4. **Invariantes de Blender 5.x (ver también `AGENTS.md`):**
   - `Material.use_nodes` está deprecado; crear nodos sobre el árbol por defecto.
   - Crear todas las capas de BMesh (`bm.verts.layers.*`) antes de añadir vértices.
   - Re-obtener referencias de `mesh.attributes` por nombre tras crear atributos o mutar `vertex_groups`.
   - `arm.update_tag()` + `view_layer.update()` sobreescribe transforms no claveados en objetos animados; guardar/restaurar si aplica.
   - Para colgar mallas rígidas de un hueso (`parent_type = "BONE"`), asignar `matrix_parent_inverse` a la inversa de la punta del hueso en reposo.
   - En headless sin `libEGL`, usar **Matcap sobre `Emission`** en Cycles CPU (`max_bounces = 0`, `samples = 2–4`, `use_compositing = False`) para previsualizaciones `--playblast` rápidas y sin ruido.

---

## 3.5. Invariantes Biomecánicos y de Rigging Profesional en Blender 5.x

Todo modelo anatómico debe cumplir estos estándares de producción VFX (100 % deterministas y sin simulación física inestable) desde la construcción de Capa 1B y Capa 3:

1. **Arquitectura `CTRL / MCH / DEF`:** separar explícitamente controles de animación (`CTRL`), huesos mecánicos internos (`MCH`) y deformadores (`DEF`). Los `pole_target` y objetivos de seguimiento nunca cuelgan de controles distales que rotan (como `ik_paw_*`, lo que crea brazos de palanca de decenas de centímetros): cuelgan de `root` o de un `MCH` que copie solo traslación.
2. **Ejes locales y *bone roll* normalizados + pre-flexión anatómica:** en toda bisagra, alinear el eje primario de flexión (`local X`) exactamente a la normal del plano articular `(v_padre × v_hijo)` con convención de signo consistente entre lados y cadenas, manteniendo pre-flexión anatómica en reposo para evitar singularidades IK a `180°`.
3. **Límites biológicos `LIMIT_ROTATION` (FK + IK) derivados de `anatomia.py`:** obligatorios en **todas** las articulaciones mayores (hombro, codo, carpo, cadera, rodilla, corvejón, columna, mandíbula y orejas) en espacio local, activos tanto en FK (`LIMIT_ROTATION`) como en IK (`use_ik_limit_*` + bloqueo de ejes no-bisagra). Nunca limitar solo las bisagras IK.
4. **Huesos *twist* (descomposición swing-twist) y *bisectors* (media rotación):**
   - Añadir huesos `DEF_twist` (`COPY_ROTATION` en eje axial `Y` escalonado o `B-Bone` con `bbone_rollin/out`) en segmentos con pronación/supinación o rotación axial (húmero, radio-ulna, fémur, tibia) para evitar efecto *candy-wrapper* y permitir supinación distal sin torcer la bisagra proximal.
   - Añadir *bisector bones* (`COPY_ROTATION` Local Space, `influence = 0.5`) en bisagras mayores (codo, rodilla, carpo, corvejón) como soporte capsular y anclaje de *via-points*.
5. **Escápula / cintura escapular constreñida a superficie torácica:** crear un proxy suave del tórax (`Proxy_Torax` derivado del elipsoide torácico en `anatomia.py`) y aplicar constraint `SHRINKWRAP` (`NEAREST_SURFACE`, `OUTSIDE_SURFACE`, `use_track_normal = True`, margen subescapular positivo) al deslizamiento escapular. Prohibido trasladar la escápula libremente en espacio armature o enfrentar `DAMPED_TRACK` sin límite contra el tórax. Si la especie tiene clavícula (real o vestigial), darle hueso propio amortiguado.
6. **Rótula, sesamoideos e hitos guiados:** nunca fusionar sesamoideos al hueso proximal. La rótula (`patella.L/.R`) vive en un hueso propio guiado en trayectoria curva sobre la tróclea femoral (`ACTION` constraint o `TRANSFORM` + `SHRINKWRAP` troclear) conservando constante la longitud del ligamento rotuliano. En extremidades digitígradas/ungulígradas, emplear cadena *reverse-paw* / Double-IK con *paw-roll* y control explícito de carpo/corvejón.
7. **Capa 3 (Sistema Muscular) — separación obligatoria entre músculos monoarticulares y biarticulares/periarticulares:**
   - **Monoarticulares cortos (flexión ≤ 60°):** pueden usar `STRETCH_TO` solo si los anillos tendinosos extremos pesan `1.0` a `h_orig`/`h_ins` (tendones inextensibles, cero despegue de bordes) y existe *up-target* explícito (sin torsión axial descontrolada).
   - **Biarticulares, periarticulares (flexión > 60°) y láminas envolventes:** prohibido depender de un único hueso recto `STRETCH_TO`. Deben implementarse con **Bendy Bones (`bbone_segments = 6..12`) + *Custom Start/End Handles*** anclados a `h_orig`/`h_ins`, **huesos *via-point* (poleas)** hijos de *bisectors* articulares, ***wrapping* determinista sobre cápsulas óseas (`Proxy_Capsulas_Oseas`)** mediante `SHRINKWRAP` (`OUTSIDE_SURFACE`, `offset > 0`) o Geometry Nodes (`Sample Nearest Surface` + empuje + `Blur Attribute`), y **preservación de volumen calculada sobre longitud de arco real** (`scale_radial = clamp(1 / sqrt(L_arc / L0))` en perfil de campana sobre el vientre, `0` en tendones).
   - **Bandas de tronco:** incluir B-Bones de fascia o compensación de espesor por estiramiento longitudinal para preservar volumen en flexión extrema y enroscado.
8. **Capa 5 (Orden del stack de Piel Hero):** `Armature` (Dual Quaternion) → `Corrective Smooth` (`rest_source = 'ORCO'`, enmascarado en pliegues para limpiar el skinning *antes* de empujar el relieve muscular) → `Skin_Slide_Musculos` (Geometry Nodes leyendo **ambas** colecciones `01_Esqueleto` + `02_Musculos`, usando normal del Écorché / `Raycast` sin apagarse ante penetraciones grandes y con relajación tangencial) → `Subdivision Surface` vivo. Todo driver PSD debe validarse con signo y eje medidos en flexión real vs extensión.

---

## 4. Proceso paso a paso y Compuertas de Calidad (Gates)

> **Regla de oro (Revisión e intervención humana obligatoria):**  
> **Nunca se avanza automáticamente a la fase siguiente.** Al concluir cada fase, se ejecutan sus pruebas numéricas bloqueantes, se archiva `reporte_gate_X.json`, se generan los renders y reels de validación, se actualiza `PLAN.md` y **el flujo se detiene para revisión, feedback e intervención humana**. Solo tras `reporte_gate_X.json` en `"status": "PASS"` y aprobación explícita del usuario se inicia la siguiente fase.

### 4.0. Regla de Validación en 3 Niveles + Regresión Acumulada (Gates 1, 2 y 4)

Las fotos estáticas de cuerpo entero ocultan dislocaciones de 5–20 mm, *bowstringing*, *pole flips* y protrusiones internas. Por ello, **Gates 1, 2 y 4** deben pasar obligatoriamente los **3 niveles de validación** antes de solicitar aprobación humana:

1. **Nivel 1 · Auditoría numérica bloqueante + `0 Dependency cycle detected` + `reporte_gate_X.json`:**
   - El harness captura el `stderr` real de Blender (fd 2 durante construcción + `depsgraph.update()`) y verifica exactamente **`0` ocurrencias de `Dependency cycle detected`**.
   - Todas las métricas y umbrales del Gate se guardan en `revisiones/fase_XX_.../reporte_gate_X.json` (versionado en git) con timestamp, detalle por articulación/músculo y `"status": "PASS" | "FAIL"`. En modo `--strict` (por defecto), cualquier fallo bloqueante termina con código de salida `1`.
   - **Regresión acumulada obligatoria:** Gate `N` re-ejecuta automáticamente las auditorías numéricas de Gates `1..N-1` (Gate 2 re-corre Gate 1; Gate 4 re-corre Gates 1, 2 y 3).
2. **Nivel 2 · Hojas close-up ROM (`0% · 50% · 100%`) por articulación:**
   - Barridos aislados por articulación (`0% Extensión · 50% Neutro · 100% Flexión` sobre `ROM_ARTICULAR_DEG`) en plano cerrado centrado en el pivote (`ortho_scale = 0.18–0.26 m` en articulaciones, `0.45–0.50 m` en columna), con ángulo real y estado estampados, archivados en `revisiones/fase_XX_.../`.
   - En Gate 4, los close-ups ROM se presentan en pares **Clay | Rayos X** en flexión máxima (nunca Rayos X solo en reposo).
3. **Nivel 3 · Micro-clip `--playblast` ROM continuo (`render/fase{1,2,4}_rom_reel.mp4`):**
   - Micro-clip continuo (`640×360`, Matcap 2 muestras) recorriendo cada articulación `0 → 1 → 0` más una secuencia de transición continua entre poses clave para detectar *pole flips*, *gimbal snaps*, desacople escapular o *popping* muscular en ángulos intermedios (`30°–70°`) **antes de cerrar Gate 1, Gate 2 y Gate 4** (nunca diferido hasta Gate 5).

### Fase 0 · Especificación Biométrica y Harness de Validación
- **Qué se hace:** Recopilar medidas reales de la especie/personaje (longitudes óseas, proporciones craneales, ángulos articulares en reposo y rangos ROM mínimos/máximos, fórmula dental, tipo de pisada: plantígrado/digitígrado/ungulígrado). Escribir `anatomia.py`, `rom_tests.py` y `probar_capas.py`.
- **Gate 0:** Las aserciones métricas sobre `anatomia.py` pasan al 100 % y `probar_capas.py --fase 0` genera la hoja de hitos sin errores.

### Fase 1 · Capa Ósea (Esqueleto 3D) + Rig Biomecánico
- **Qué se hace:**
  - **1A (`esqueleto.py`):** Modelar mallas rígidas reconocibles y proporcionadas de cada hueso mayor (cráneo con órbitas y arcos cigomáticos, mandíbula con cóndilo, vértebras diferenciadas por región, caja torácica continua sin fracturas esternales, cintura escapular/pélvica, huesos largos con epífisis recortadas para evitar solapes basales, rótula/clavícula independientes, manos/patas con dedos reales).
  - **1B (`rig_esqueleto.py`):** Construir el armature cumpliendo §3.5 (`CTRL/MCH/DEF`, *roll* normalizado, `LIMIT_ROTATION` FK+IK en todas las articulaciones, *twist* + *bisectors*, escápula con `SHRINKWRAP` sobre proxy torácico, rótula guiada y `pole_target` desacoplado de rotaciones distales).
- **Gate 1 (3 Niveles — Umbrales bloqueantes):**
  - `0 Dependency cycle detected` (captura real de `stderr`).
  - Rigidez ósea: `max(|scale - 1.0|) < 1e-3` en todos los huesos del esqueleto.
  - `LIMIT_ROTATION` activo (FK+IK) en todas las articulaciones mayores; ángulos reales en poses dentro de `ROM_ARTICULAR_DEG ± 3°`.
  - Dislocación articular y error IK: `<= 2.0 mm` en bisagras (codo, rodilla, corvejón, carpo) y `<= 3.5 mm` en esféricas (hombro, cadera).
  - Deslizamiento escapular sobre tórax/costillas: distancia firmada en `[1.0 mm, 9.0 mm]` (ni clavada `< 0 mm` ni flotando `> 10 mm`) y `0` caras de escápula dentro de costillas.
  - Penetración hueso-hueso (`BVHTree.overlap` excluyendo esfera articular): `<= 1.5 mm`; continuidad esternal `<= 3.0 mm` entre segmentos consecutivos.
  - Seguimiento de rótula/sesamoideos: deriva del ligamento rotuliano `<= 3.5 mm` respecto al reposo.
  - Continuidad ROM: salto angular entre pasos consecutivos del barrido `<= 20°` (cero *pole flips*).
  - **Entregables:** hoja reposo 6-up, catálogo de poses, hojas close-up ROM (`0%·50%·100%`), `revisiones/fase_01_esqueleto/reporte_gate_1.json` (`"status": "PASS"`) y `render/fase1_rom_reel.mp4`.

### Fase 2 · Capa Muscular (Écorché Vivo)
- **Qué se hace:** Modelar los 20–30 grupos musculares primarios que definen la silueta y la potencia mecánica, siguiendo §3.5.7: separación entre monoarticulares, biarticulares/periarticulares (Bendy Bones + *via-points* en *bisectors* + *wrapping* sobre cápsulas óseas + volumen por longitud de arco real) y láminas/bandas de tronco con inserciones tendinosas inextensibles.
- **Gate 2 (3 Niveles + Regresión Gate 1 — Umbrales bloqueantes):**
  - Regresión acumulada: auditoría ósea de Gate 1 en `PASS` + `0 Dependency cycle detected`.
  - Volumen real de malla evaluada (`bm.calc_volume()`): volumen total en `[0.88×, 1.12×]` del reposo; por músculo individual (100 % de los músculos, incluidas bandas de tronco) en `[0.80×, 1.25×]`; `0` caras invertidas (*candy-wrapper*).
  - Anclaje tendinoso origen/inserción: deriva de extremos respecto a `h_orig`/`h_ins` `<= 3.0 mm` en el 100 % de los músculos.
  - Anti-*bowstringing* (biarticulares/periarticulares): variación máxima de distancia del vientre medio al esqueleto subyacente en flexión/extensión `<= 8.0 mm` respecto al reposo.
  - Penetración músculo→hueso (`BVHTree`, excluyendo `8–10 %` proximal/distal de inserción tendinosa): `< 2.5 %` de vértices dentro de mallas óseas y profundidad máxima `<= 2.5 mm`.
  - **Entregables:** hojas *Écorché* en reposo y poses extremas, hojas close-up ROM Écorché (`0%·50%·100%`), `revisiones/fase_02_musculos/reporte_gate_2.json` (`"status": "PASS"`) y `render/fase2_rom_reel.mp4`.

### Fase 3 · Cabeza, Mandíbula, Ojos y Orejas (Sistema FACS)
- **Qué se hace:** Diseñar el módulo cefálico con **topología de loops faciales reales** (nunca extruido desde el tubo del tronco):
  - Loops concéntricos en órbitas (párpados con grosor + tercer párpado si aplica), narinas 3D huecas, boca con labios gruesos, cavidad bucal cosida, dentadura apoyada en encía real y lengua articulada.
  - Si la especie tiene orejas móviles, montar un **hueso ancla basal aislado** (0 peso en el cráneo) para permitir rotación/aplanado completo con **cero deformación craneal**.
  - Mapear controles de alto nivel según el estándar FACS de la especie (*Human FACS*, *CatFACS*, *DogFACS*, *EquiFACS*, etc.).
- **Gate 3 (Umbrales bloqueantes):**
  - `0 Dependency cycle detected`, `0` aristas no-manifold en la malla facial, `0` penetraciones de dientes/lengua fuera de mejillas (`BVHTree`), y `<= 0.05 mm` (objetivo `0.00 mm`) de deformación en la bóveda craneal ante todos los descriptores auriculares extremos (`EAD`).
  - **Entregables:** close-ups 360° en *clay* y sombreado, matriz de expresiones FACS, matriz de movilidad auricular, detalle de boca abierta (bisagra TMJ pura sin efecto "trampilla") y `reporte_gate_3.json` (`"status": "PASS"`).

### Fase 4 · Fascia, Piel Hero y *Skin Sliding*
- **Qué se hace:**
  - Generar un **molde Écorché unificado** (Esqueleto + Músculos + tejido blando/grasa) como superficie guía garantizando `0` vértices internos fuera de la piel ya en reposo.
  - Construir la **malla quad hero unificada** (tronco + cuello + módulo facial + extremidades con dedos y almohadillas/uñas) con loops articulares (3–4 loops en bisagras, radiales en hombros/caderas) y conformarla al molde Écorché.
  - Configurar la pila de deformación en el orden de §3.5.8:
    1. `Armature` (Dual Quaternion `preserve_volume = True`) con pesos graduados sin sangrado entre segmentos adyacentes.
    2. **Shape Keys correctivos (PSD)** con signo verificado en flexión vs extensión para cadera/ingle, escápula, hombro/axila, codo, rodilla, corvejón y columna.
    3. `Corrective Smooth` (`LENGTH_WEIGHTED`, `rest_source = 'ORCO'`) enmascarado en pliegues articulares (corre *antes* del relieve muscular).
    4. **Geometry Nodes `Skin_Slide_Musculos`:** lee `01_Esqueleto` + `02_Musculos`, resuelve penetraciones con normal del Écorché / `Raycast` sin apagarse ante distancias grandes y aplica relajación tangencial suave.
    5. `Subdivision Surface` vivo (`uv_smooth = "NONE"`) + atlas `UVMap_Pelo` 100 % disjunto.
- **Gate 4 (3 Niveles + Regresión Gates 1–3 — Umbrales bloqueantes):**
  - Regresión acumulada: auditorías numéricas de Gate 1 (ósea), Gate 2 (muscular) y Gate 3 (aislamiento craneal `<= 0.05 mm`) en `PASS` + `0 Dependency cycle detected`.
  - Topología y piso: `0` aristas no-manifold, `0` vértices sueltos, apoyo `z_min >= -2.0 mm` en todas las poses con apoyo.
  - Estiramiento y compresión de aristas: `p99 <= 1.85×` (poses normales) / `<= 2.35×` (salto vuelo extremo), `max <= 4.0×` y compresión `p01 >= 0.30×` (objetivo `>= 0.35×`).
  - Cero protrusión interna: `0` vértices de `01_Esqueleto` fuera de la piel hero; `< 0.5 %` de vértices de `02_Musculos` fuera (y profundidad `<= 1.5 mm`).
  - Calce dinámico (anti-globo) y pliegues: distancia `p95` piel→Écorché en pose `<= 12.0 mm` en extremidades/hombro/cadera; auto-intersección de piel `< 0.5 %` en axila, ingle, codo, rodilla y corvejón.
  - Eficacia viva de `Skin_Slide_Musculos` y PSD: delta `p95` ON vs OFF en máscaras activas dentro de `[0.8 mm, 15.0 mm]`; cada driver PSD verificado activo (`> 0.3`) en su pose objetivo y `== 0.0` en la pose antagonista.
  - **Entregables:** hojas *clay* y Rayos X en reposo y poses, hojas close-up ROM **Clay | Rayos X** en flexión máxima por articulación, `revisiones/fase_04_piel/reporte_gate_4.json` (`"status": "PASS"`) y `render/fase4_rom_reel.mp4` (split Clay | Rayos X).

### Fase 5 · Motor de Mecánicas (Locomoción, Posturas e Interacción)
- **Qué se hace:** Programar controladores biomecánicos deterministas para las acciones propias de la especie (caminar, trotar/correr, sentarse/acostarse, saltar con carga/vuelo/aterrizaje, interacciones con objetos o personajes, capa de vida/respiración).
- **Gate 5 (Umbrales bloqueantes):**
  - Regresión acumulada: Gate 4 en `PASS` + `0 Dependency cycle detected`.
  - Deslizamiento de apoyo (*foot sliding*) `<= 3.0 mm` durante fases de contacto, penetración bajo el suelo `z_min >= -2.0 mm`, continuidad articular sin saltos ni *pole flips* (`<= 20°`/paso entre cuadros consecutivos).
  - **Entregables:** video `--playblast` multi-ángulo sobre la malla *clay* (con vista lado-a-lado opcional en modo *Écorché*) validando peso, transferencia de centro de masa, amortiguación y transiciones + `reporte_gate_5.json` (`"status": "PASS"`).

### Fase 6 · Superficie Final (Pelaje / Plumas / Piel), Detalles y Shaders
- **Qué se hace:** Grooming direccional con *Hair Curves* (anclado por `rest_position` y `UVMap_Pelo`), vibrisas/cejas/pestañas ancladas a zonas animables, shaders PBR (SSS en orejas/nariz, córnea refractiva + iris con pupila animable) y presets de personajes.
- **Gate 6:**
  - Hojas de mantos/pieles y close-ups en Cycles, validación de 0 mechones flotantes en poses extremas, y benchmark de tiempo de render.

### Fase 7 · Integración en Producción
- **Qué se hace:** Adaptar o reemplazar el personaje en `proyectos/<video>/escena.py`, manteniendo presets y API limpia, y verificar en `--playblast` de escenas clave antes del render final.

---

## 5. Cómo adaptar esta plantilla a otra especie o personaje

Al iniciar un modelo nuevo (por ejemplo `modelos/humano_anatomico/` o `modelos/perro_anatomico/`):

1. Copia este archivo como referencia y crea `modelos/<nuevo>/PLAN.md` rellenando:
   - **Tabla biométrica** específica (huesos, alturas, ángulos articulares, tipo de pisada).
   - **Lista de los 20–30 músculos primarios** visibles en la silueta de esa especie.
   - **Estándar FACS** correspondiente (Human FACS, DogFACS, EquiFACS, etc.).
   - **Las 4–6 mecánicas prioritarias** que deben validarse en el Gate 1 y Gate 5.
2. Mantén exactamente la misma estructura de módulos (`anatomia.py` → `esqueleto.py` → `rig_esqueleto.py` → `musculos.py` → `cabeza.py` / `rig_facial.py` → `piel.py` / `deformacion.py` → `mecanicas.py` → `pelo.py` / `materiales.py`, más `rom_tests.py` y `probar_capas.py`) y el mismo principio de **compuertas en 3 niveles con regresión acumulada y aprobación humana por fase**.
