# Aprendizajes del Modelo Anatómico de Gato (`modelos/gato_anatomico/`)

Registro conciso de los hallazgos técnicos, anatómicos y de validación descubiertos en Fases 0–4 y en la auditoría articular cuantitativa de Blender 5.0.1 (2026-12-08). Para trampas generales de la API de Blender 5.x, ver `AGENTS.md`.

---

## 1. Validación, Harness y Prevención de Falsos Verdes

- **Las vistas de cuerpo entero ocultan fallas articulares de 5–20 mm:** renderizar las 16 poses a cuerpo entero (`ortho_scale = 0.56–1.08 m`) reducidas a `640×360` (~1–1.5 mm/px) dejó pasar escápulas flotando `40–50 mm`, clavículas despegadas `46 mm`, *bowstringing* muscular de `20–44 mm` y protrusiones de `21 mm` fuera de la piel. **Regla:** todo Gate articular (1, 2 y 4) exige 3 niveles: auditoría numérica bloqueante (`reporte_gate_X.json`), hojas close-up ROM (`0%·50%·100%`) y micro-clip playblast continuo (`--rom`).
- **`0 Dependency cycle detected` debe verificarse capturando `stderr` real:** declararlo en el plan sin inspeccionar el descriptor de archivo 2 (`fd 2`) durante `depsgraph.update()` permitió aprobar fases sin comprobarlo automáticamente.
- **No validar volumen leyendo la escala del hueso `STRETCH_TO`:** muestrear `bone.matrix.to_scale().x` en 5 músculos ocultó músculos al `198 %` y bandas de tronco al `68.8 %`. El volumen debe medirse siempre sobre la **malla evaluada** (`bm.calc_volume()`) en el 100 % de los músculos.
- **Rayos X en reposo no prueba calce dinámico:** la hoja Rayos X solo en reposo ocultó protrusiones de hasta `21.4 mm` en poses de flexión (`10_acecho`, `04_esfinge`). En Gate 4 los close-ups ROM deben incluir siempre pares **Clay | Rayos X** en flexión máxima.

## 2. Cinemática Ósea y Rigging Biomecánico (Fase 1)

- **Escápula felina (synsarcosis) requiere superficie guía torácica:** trasladar `scapula_slide` libremente en espacio *armature* sin usar `TORAX_ELIPSOIDE` produjo solapes de `86` caras en reposo y `175` caras dentro de las costillas en `14_caminata.R`, mientras flotaba `43–51 mm` en estiramiento/salto. Además, un `DAMPED_TRACK` hacia la mano compite con el deslizamiento (`15.5 mm` de desvío). Usar `SHRINKWRAP` (`OUTSIDE_SURFACE`, `use_track_normal=True`) sobre un proxy torácico suave y separar la clavícula vestigial en un hueso propio.
- **Nunca emparentar `pole_target` a un control rotatorio distal (`ik_paw_*`):** con brazos de palanca de `149–269 mm`, rotar la pata `20°` dispara `pole_knee` `93.3 mm` (desviando la rodilla `19.8 mm`) y `pole_elbow` `69.0 mm`. Colgar siempre `pole_elbow`, `pole_knee` y `ctrl_scapula_aim` de `root` o de un `MCH` que copie únicamente traslación.
- **Rótula y sesamoideos deben tener hueso y driver propio:** fusionar `patella` a `Hueso_Femur` hizo variar el ligamento rotuliano `20.6 mm` (`+46 %` a `-65 %`) durante el barrido de rodilla y despegó el cuádriceps `16.1 mm`. Guiar `patella.L/.R` en arco sobre la tróclea femoral (`ACTION` o `TRANSFORM` + `SHRINKWRAP`).
- **Radio+ulna sin hueso *twist* rompen la supinación y el carpo:** aplicar `rotation_difference()` sobre un antebrazo rígido tuerce el olécranon fuera de plano y empuja al carpo a doblarse lateralmente (`Z = +96.6°..+102.3°` en `04_esfinge`/`06_enroscado`). Separar pronación/supinación en huesos `DEF_twist`.
- **Normalizar `bone roll` al plano articular y aplicar `LIMIT_ROTATION` en FK + IK:** forzar `roll_axis = (0, -1, 0)` desalineó el eje de bisagra `10.18°` en rodilla y `13.74°` en hombro; y los límites IK (`use_ik_limit_*`) no protegen las poses FK. Alinear `local X` exactamente a `(v_padre × v_hijo)` y colocar `LIMIT_ROTATION` (Local Space) derivado de `anatomia.py` en todas las articulaciones mayores.
- **Caja torácica en bloques rígidos fractura el esternón:** dividir 13 costillas y 8 esternebras en 5 bloques rígidos con desajuste de dueño en la Costilla 2 generó escalones esternales de `15–18.3 mm` al arquear la columna. Las epífisis redondeadas de `_hueso_largo` también deben recortarse en los extremos articulares para evitar solapes basales (`knee +4.0 mm`).

## 3. Sistema Muscular Écorché (Fase 2)

- **Calibrar espesores contra literatura evita siluetas infladas:** distinguir láminas delgadas (`3–8 mm`: dorsal ancho, trapecio, braquiocefálico, pectorales, bíceps femoral) de vientres fusiformes y contrastar volumen total contra literatura felina (*Sacks & Roy 1982*, *Burkholder & Nichols 2004*, *Cuff et al. 2016*) afinó drásticamente el cuello y el torso (`838 g` superficiales).
- **`STRETCH_TO` recto falla estructuralmente en músculos biarticulares y flexiones `> 60°`:**
  - En Blender 5.0, `bulge_min/max` acota el área transversal (`sx * sz`): si `L/L0 > 1.28×`, el volumen se dispara (`pectoralis` al `198 %`) y los anillos tendinosos se estiran como goma (`2.54×`).
  - Sin *up-target*, `SWING_Y` gira láminas hasta `96.4°`; sin pesar los anillos extremos `1.0` a `h_orig`/`h_ins`, los abanicos pivotan y se despegan hasta `8.3 mm`.
  - La cuerda recta provoca *bowstringing* severo (`-44.3 mm` en isquiotibiales, `+25.0 mm` en `sternocephalicus`, `+16.8 mm` en `triceps_long`, `20–38 %` de vértices dentro de huesos).
  - **Solución estándar:** Bendy Bones (`8..12` segs) + *Custom Handles* + *via-points* en *bisectors* articulares + *wrapping* determinista (`SHRINKWRAP` / GeoNodes) sobre cápsulas óseas + volumen por longitud de arco real.

## 4. Cabeza y CatFACS (Fase 3)

- **Aislamiento craneal absoluto en orejas (`EAD101–107`):** montar cada oreja (`Oreja_Hero.L/.R`) sobre un hueso ancla escutiforme con `0.0` peso en el cráneo logra `< 0.0001 mm` de deformación en la bóveda craneal incluso con rotaciones de `180°` y aplanado extremo.
- **Boca felina creíble sin efecto "trampilla":** requiere comisura adelantada, rotación mandibular en bisagra TMJ pura, lengua visible apoyada sobre el piso bucal e incisivos pequeños cuadrados (validados contra cráneo real de *Felis catus*).

## 5. Piel Hero, `Skin_Slide_Musculos` y PSD (Fase 4)

- **Orden correcto del stack de modificadores:** `CorrectiveSmooth` (`rest_source='ORCO'`) corriendo *después* de `Skin_Slide_Musculos` aplicó deltas de hasta `13.66 mm` que suavizaron de vuelta hacia el reposo y borraron el relieve muscular. El orden correcto es `Armature (DQ)` → `CorrectiveSmooth` (enmascarado solo en pliegues) → `Skin_Slide_Musculos` → `Subdivision`.
- **Verificar siempre el signo de `ROTATION_DIFF` en flexión real antes de escribir drivers PSD:** `ROTATION_DIFF(pelvis, thigh)` baja de `1.30 rad` (reposo) a `0.57–0.89 rad` (flexión) y sube a `2.41 rad` (extensión). No medirlo en vivo invirtió `PSD_sit_groin` al 100 % (`0.0` al sentarse y `1.0` en pleno vuelo).
- **Auditar `Skin_Slide_Musculos` midiendo delta real ON vs OFF:** un tope de empuje de `2.4 mm` seguido de `Blur Attribute` (`8` iteraciones, `Weight = 0.90`), corte en `>= 9.0 mm` e ignorar `01_Esqueleto` dejó el modificador prácticamente inerte (`p95 = 0.14–0.28 mm`). Debe leer `01_Esqueleto` + `02_Musculos`, usar normal del Écorché / `Raycast` sin apagarse ante penetraciones grandes, aplicar relajación tangencial y garantizar `0` vértices internos fuera ya en `00_reposo`.
- **Evitar sobre-difusión de pesos en pliegues:** `6` pasadas de difusión topológica sangraron pesos entre muslo/abdomen y húmero/tórax provocando compresión de aristas hasta `0.07×` y estiramientos de `7.23×`.
