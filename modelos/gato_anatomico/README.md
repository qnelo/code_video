# Modelo Anatómico de Gato Doméstico (`modelos/gato_anatomico/`)

Modelo procedural de alta fidelidad de gato doméstico (*Felis catus*, ~4,5 kg) construido **100 % por código en Blender 5.x** desde el esqueleto hacia afuera, siguiendo [METODOLOGIA_MODELADO_ANATOMICO.md](../METODOLOGIA_MODELADO_ANATOMICO.md).

Ver el estado de fases y criterios de cada compuerta en [PLAN.md](PLAN.md).

## Convenciones de espacio

- **Escala 1:1 en metros** (`Z = 0.0` es el suelo donde apoyan las almohadillas).
- **Frente:** `-Y` (hocico hacia `-Y`, cola hacia `+Y`).
- **Arriba:** `+Z`.
- **Simetría:** plano `X = 0`, izquierda `.L` en `+X`, derecha `.R` en `-X`.

## Comandos de validación por fase

En esta máquina Linux ARM64 con Blender instalado en el sistema se invoca `/usr/bin/blender` (o `blender` si está en `PATH`). En entornos con Blender por Flatpak (ver `AGENTS.md`), sustituye `blender` por `flatpak run org.blender.Blender` pasando la ruta absoluta al script (`"$PWD/modelos/gato_anatomico/probar_capas.py"`).

```sh
# Formato general del harness
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- \
  --fase N [--rom] [--articulaciones hombro_escapula,codo,...] [--sin-video] [--no-strict] \
           [--solo todo|esqueleto|reposo|poses|360|orejas|expresiones|boca|skinslide|rom] [--poses 02,06,12]

# Fase 0: tabla biométrica + hoja de hitos anatómicos
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 0

# Fase 1: Esqueleto 3D + Rig + 16 poses (añadir --rom para Gate 1-ROM: auditoría ósea + close-ups + reel MP4)
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 1 --rom

# Fase 2: Écorché (Esqueleto + Músculos; --rom corre regresión Gate 1 + auditoría muscular + close-ups + reel MP4)
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 2 --rom

# Fase 3: Cabeza, Mandíbula, Ojos y Orejas CatFACS
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 3

# Fase 4: Fascia, Piel Hero y Skin Sliding (--rom corre regresión Gates 1–3 + auditoría piel/PSD + Clay|Rayos X + reel MP4)
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 4 --rom

# Iteración rápida ROM en articulaciones concretas (sin compilar MP4 y sin abortar en FAIL)
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- \
  --fase 1 --rom --articulaciones hombro_escapula,rodilla_rotula --sin-video --no-strict

# Pendientes (bloqueadas hasta cerrar Gates 1-ROM, 2-ROM y 4-ROM):
# --fase 5  -> Video playblast de mecánicas (caminar, sentarse, saltar, frotarse)
# --fase 6  -> Pelaje Hair Curves, vibrisas y presets
```

### Flags principales de `probar_capas.py`

- `--fase N`: fase a ejecutar (`0`–`4` implementadas; `5`–`6` pendientes).
- `--rom`: ejecuta los barridos ROM articulares (`0% · 50% · 100%`) y transición continua, corre auditorías cuantitativas bloqueantes (con captura real de `0 Dependency cycle detected` y regresión acumulada en Fases 2 y 4), escribe `revisiones/fase_XX_.../reporte_gate_X.json`, archiva hojas close-up ROM y compila `render/fase{1,2,4}_rom_reel.mp4`.
- `--articulaciones`: lista separada por comas para filtrar barridos ROM al iterar (`hombro_escapula`, `codo`, `cadera`, `rodilla_rotula`, `corvejon_aquiles`, `columna_torsion`).
- `--sin-video`: en modo `--rom`, ejecuta métricas + JSON + hojas close-up ROM omitiendo la compilación del reel MP4.
- `--no-strict`: no aborta con exit code `1` cuando `reporte_gate_X.json` tiene `"status": "FAIL"` (útil para diagnóstico; el comportamiento por defecto es estricto).
- `--solo`: subconjunto de renders (`todo`, `esqueleto`, `reposo`, `poses`, `360`, `orejas`, `expresiones`, `boca`, `skinslide`, `rom`).
- `--poses`: prefijos de pose separados por coma en Fase 1 (ej. `--poses 02,06,12`).

## Inventario de archivos

- `PLAN.md`: tablero de fases, hallazgos de auditoría, umbrales bloqueantes y registro de revisiones humanas.
- `README.md`: guía rápida de uso, convenciones e inventario.
- `APRENDIZAJES.md`: aprendizajes técnicos y anatómicos clave de Fases 0–4 y la auditoría articular.
- `anatomia.py`: tabla biométrica 1:1 en metros, hitos óseos, `TORAX_ELIPSOIDE` y rangos `ROM_ARTICULAR_DEG`.
- `esqueleto.py`: Capa 1A — mallas óseas rígidas (cráneo, columna, costillas/esternón, extremidades, dedos).
- `rig_esqueleto.py`: Capa 1B — armature biomecánico (`Rig_Gato_Anatomico`).
- `poses_esqueleto.py`: catálogo de 16 poses felinas de validación.
- `musculos.py`: Capa 2 — sistema muscular Écorché.
- `cabeza.py` / `rig_facial.py`: Capa 3 — topología facial por loops, orejas con ancla escutiforme aislada y controles CatFACS (`EAD101–107`, `AU*`).
- `piel.py` / `deformacion.py`: Capa 4 — molde Écorché, malla quad hero `Gato_Hero_Piel`, pesos anatómicos, PSD y Geometry Nodes `Skin_Slide_Musculos`.
- `rom_tests.py`: barridos ROM parametrizados, secuencia de transición continua, auditorías numéricas bloqueantes (`verificar_cero_ciclos_dependencia`, ósea, muscular, piel/PSD), generadores de hojas close-up ROM y micro-clips playblast.
- `probar_capas.py`: punto de entrada CLI del harness de validación por fase.

Las salidas temporales (frames sueltos, logs, `.blend` intermedios y reels `render/fase{1,2,4}_rom_reel.mp4`) se escriben en `render/`
(fuera de git), mientras que las **hojas de revisión PNG y los reportes `reporte_gate_X.json` de cada Gate** se archivan automáticamente
versionados en el repo bajo `revisiones/`:

- `revisiones/fase_00_biometria/`
- `revisiones/fase_01_esqueleto/`
- `revisiones/fase_02_musculos/`
- `revisiones/fase_03_cabeza_facs/`
- `revisiones/fase_04_piel/`
- *(se añadirán `fase_05_mecanicas/`, `fase_06_pelo/`, etc. conforme avancen las fases)*
