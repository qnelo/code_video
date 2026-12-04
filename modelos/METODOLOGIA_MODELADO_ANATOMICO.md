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
Capa 3: Sistema Muscular      (grupos musculares origen→inserción, Stretch To + Maintain Volume)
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
├── musculos.py               # Capa 3: grupos musculares origen→inserción + preservación de volumen
├── cabeza.py                 # Capa 4A: topología facial por loops (ojos, narinas, boca, orejas)
├── rig_facial.py             # Capa 4B: controles FACS / EAD, drivers y shape keys faciales
├── piel.py                   # Capa 5A: molde Écorché + malla quad hero unificada + UVs disjuntos
├── deformacion.py            # Capa 5B: pesos anatómicos, Geometry Nodes Skin-Slide, PSD, Corrective Smooth
├── mecanicas.py              # Capa 6: ciclos de locomoción, poses, transiciones e interacción
├── pelo.py                   # Capa 7A: Hair Curves / grooming direccional / vibrisas (o escamas/plumas)
├── materiales.py             # Capa 7B: shaders PBR, ojos, mucosas, presets de apariencia
├── generar_<criatura>.py     # Ensamblador maestro -> exporta <criatura>.blend con capas organizadas
├── probar_capas.py           # Harness de validación: tests métricos + hojas 6-up + playblast ROM
├── revisiones/               # Hojas de revisión de cada Gate (VERSIONADAS en git como referencia)
│   ├── fase_00_biometria/
│   ├── fase_01_esqueleto/
│   ├── fase_02_musculos/
│   └── ...
└── render/                   # Salidas intermedias, logs y .blend de trabajo (ignorado por git)
```

---

## 3. Convenciones obligatorias de espacio y Blender 5.x

1. **Escala real 1:1 en metros:** suelo en `Z = 0`, frente hacia `-Y`, atrás `+Y`, arriba `+Z`, izquierda `.L` en `+X`, derecha `.R` en `-X` (simetría exacta en `X = 0`).
2. **Colecciones por capa:** cada capa se agrupa en su colección dedicada (`01_Esqueleto`, `02_Musculos`, `03_Cabeza_Aux`, `04_Piel`, `05_Pelo`, `00_Rig`) para encender/apagar visibilidad en renders de diagnóstico.
3. **Cero ciclos de dependencia:** verificar el log de Blender tras construir el rig (`Dependency cycle detected` es fallo bloqueante). Todos los targets IK y poles cuelgan de `root` o controles independientes, nunca de huesos deformadores hijos.
4. **Invariantes de Blender 5.x (ver también `AGENTS.md`):**
   - `Material.use_nodes` está deprecado; crear nodos sobre el árbol por defecto.
   - Crear todas las capas de BMesh (`bm.verts.layers.*`) antes de añadir vértices.
   - Re-obtener referencias de `mesh.attributes` por nombre tras crear atributos o mutar `vertex_groups`.
   - `arm.update_tag()` + `view_layer.update()` sobreescribe transforms no claveados en objetos animados; guardar/restaurar si aplica.
   - Para colgar mallas rígidas de un hueso (`parent_type = "BONE"`), asignar `matrix_parent_inverse` a la inversa de la punta del hueso en reposo.
   - En headless sin `libEGL`, usar **Matcap sobre `Emission`** en Cycles CPU (`max_bounces = 0`, `samples = 2–4`, `use_compositing = False`) para previsualizaciones `--playblast` rápidas y sin ruido.

---

## 4. Proceso paso a paso y Compuertas de Calidad (Gates)

> **Regla de oro (Revisión e intervención humana obligatoria):**  
> **Nunca se avanza automáticamente a la fase siguiente.** Al concluir cada fase, se ejecutan sus pruebas numéricas y se generan sus renders de validación (hojas de contacto / `--playblast`), se actualiza el checklist en `PLAN.md` y **el flujo se detiene para revisión, feedback e intervención humana**. Solo tras la aprobación explícita del usuario (o después de iterar los ajustes que pida) se inicia la siguiente fase.

### Fase 0 · Especificación Biométrica y Harness de Validación
- **Qué se hace:** Recopilar medidas reales de la especie/personaje (longitudes óseas, proporciones craneales, ángulos articulares en reposo y rangos ROM mínimos/máximos, fórmula dental, tipo de pisada: plantígrado/digitígrado/ungulígrado). Escribir `anatomia.py` y `probar_capas.py`.
- **Gate 0:** Las aserciones métricas sobre `anatomia.py` pasan al 100 % y `probar_capas.py` genera una imagen de prueba sin errores.

### Fase 1 · Capa Ósea (Esqueleto 3D) + Rig Biomecánico
- **Qué se hace:**
  - **1A (`esqueleto.py`):** Modelar mallas rígidas reconocibles y proporcionadas de cada hueso mayor (cráneo con órbitas y arcos cigomáticos, mandíbula con cóndilo, vértebras diferenciadas por región, costillas + esternón, cintura escapular/pélvica, huesos largos con cóndilos/olécranon/calcáneo, manos/patas con dedos reales).
  - **1B (`rig_esqueleto.py`):** Construir el armature con grados de libertad biológicos reales (ej.: escápula flotante deslizante en cuadrúpedos o clavícula/escápula en humanos; columna flexible; IK/FK con foot-roll y toe-splay).
- **Gate 1 (Visual + Numérico):**
  - Hoja de contacto 6 vistas del esqueleto en reposo (lateral, 3/4, frente, dorsal, close-up cráneo, close-up extremidad/dedos).
  - Cero `Dependency cycle detected` en el log de Blender.
  - Playblast de prueba ROM (movimientos clave **solo con el esqueleto**) confirmando que los huesos no se dislocan ni colisionan absurdamente.

### Fase 2 · Capa Muscular (Écorché Vivo)
- **Qué se hace:** Modelar los 20–30 grupos musculares primarios que definen la silueta y la potencia mecánica. Conectar cada músculo de **origen a inserción** sobre los huesos rígidos usando `Stretch To` (`VOLUME_XZX`) + drivers de contracción por ángulo articular.
- **Gate 2:**
  - Hoja de contacto estilo *Écorché* (hueso marfil + músculo rojo + tendón nacarado) en reposo y en 4–6 poses extremas.
  - Verificación visual de abultamiento en flexión y tensión en extensión sin atravesar huesos rígidos.

### Fase 3 · Cabeza, Mandíbula, Ojos y Orejas (Sistema FACS)
- **Qué se hace:** Diseñar el módulo cefálico con **topología de loops faciales reales** (nunca extruido desde el tubo del tronco):
  - Loops concéntricos en órbitas (párpados con grosor + tercer párpado si aplica), narinas 3D huecas, boca con labios gruesos, cavidad bucal cosida, dentadura apoyada en encía real y lengua articulada.
  - Si la especie tiene orejas móviles, montar un **hueso ancla basal aislado** (0 peso en el cráneo) para permitir rotación/aplanado completo con **cero deformación craneal**.
  - Mapear controles de alto nivel según el estándar FACS de la especie (*Human FACS*, *CatFACS*, *DogFACS*, *EquiFACS*, etc.).
- **Gate 3:**
  - Close-ups 360° de la cabeza en *clay* y sombreado.
  - Matriz de expresiones FACS y movilidad auricular verificando: boca abierta sin efecto "trampilla", dientes/lengua sin atravesar mejilla (test `BVHTree`), y **0,0 mm de deformación en la bóveda craneal** al mover orejas.

### Fase 4 · Fascia, Piel Hero y *Skin Sliding*
- **Qué se hace:**
  - Generar un **molde Écorché unificado** (Esqueleto + Músculos + tejido blando/grasa) como superficie guía.
  - Construir la **malla quad hero unificada** (tronco + cuello + módulo facial + extremidades con dedos y almohadillas/uñas) con loops articulares (3–4 loops en bisagras, radiales en hombros/caderas) y conformarla al molde Écorché.
  - Configurar la pila de deformación:
    1. `Armature` (Dual Quaternion `preserve_volume = True`) con pesos graduados en zonas de piel suelta (axila, ingle).
    2. **Shape Keys correctivos (PSD)** guiados por ángulo articular en poses extremas.
    3. **Geometry Nodes `Skin_Slide_Musculos`:** empuje y deslizamiento suave leyendo el Écorché activo (`Geometry Proximity` / `Sample Nearest Surface` + `Blur Attribute`).
    4. `Corrective Smooth` (`LENGTH_WEIGHTED`) enmascarado en articulaciones.
    5. `Subdivision Surface` vivo (`uv_smooth = "NONE"`) + atlas `UVMap_Pelo` 100 % disjunto.
- **Gate 4:**
  - Hojas de contacto *clay* (sin pelo) en reposo y en poses extremas.
  - Pruebas automáticas: 0 caras no-manifold, 0 vértices bajo `Z = 0` en reposo, estiramiento máximo de aristas bajo umbral en poses extremas, silueta ósea/muscular legible bajo la piel.

### Fase 5 · Motor de Mecánicas (Locomoción, Posturas e Interacción)
- **Qué se hace:** Programar controladores biomecánicos deterministas para las acciones propias de la especie (caminar, trotar/correr, sentarse/acostarse, saltar con carga/vuelo/aterrizaje, interacciones con objetos o personajes, capa de vida/respiración).
- **Gate 5:**
  - Video `--playblast` multi-ángulo sobre la malla *clay* (y opcionalmente en modo *Écorché* al lado) validando peso, transferencia de centro de masa, apoyo sin patinaje, amortiguación y continuidad de curvas.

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
2. Mantén exactamente la misma estructura de módulos (`anatomia.py` → `esqueleto.py` → `rig_esqueleto.py` → `musculos.py` → `cabeza.py` / `rig_facial.py` → `piel.py` / `deformacion.py` → `mecanicas.py` → `pelo.py` / `materiales.py`) y el mismo principio de **compuertas visuales por fase**.
