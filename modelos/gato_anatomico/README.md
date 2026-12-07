# Modelo Anatómico de Gato Doméstico (`modelos/gato_anatomico/`)

Modelo procedural de alta fidelidad de gato doméstico (*Felis catus*, ~4,5 kg) construido **100 % por código en Blender 5.x** desde el esqueleto hacia afuera, siguiendo [METODOLOGIA_MODELADO_ANATOMICO.md](../METODOLOGIA_MODELADO_ANATOMICO.md).

Ver el estado de fases y criterios de cada compuerta en [PLAN.md](PLAN.md).

## Convenciones de espacio

- **Escala 1:1 en metros** (`Z = 0.0` es el suelo donde apoyan las almohadillas).
- **Frente:** `-Y` (hocico hacia `-Y`, cola hacia `+Y`).
- **Arriba:** `+Z`.
- **Simetría:** plano `X = 0`, izquierda `.L` en `+X`, derecha `.R` en `-X`.

## Comandos de validación por fase

```sh
# Fase 0: validar tabla biométrica + generar hoja de hitos anatómicos (playblast rápido)
blender -b --factory-startup --python-exit-code 1 \
  --python modelos/gato_anatomico/probar_capas.py -- --fase 0

# A futuro (conforme se implementen las fases):
# --fase 1  -> Esqueleto 3D + Rig biomecánico + ROM test
# --fase 2  -> Écorché (Esqueleto + Músculos)
# --fase 3  -> Cabeza, Mandíbula y Orejas CatFACS
# --fase 4  -> Fascia, Piel Hero y Skin Sliding (clay)
# --fase 5  -> Video playblast de mecánicas (caminar, sentarse, saltar, frotarse)
# --fase 6  -> Pelaje Hair Curves, vibrisas y presets
```

Las salidas temporales (frames sueltos, logs y `.blend` intermedios) se escriben en `render/`
(fuera de git), mientras que las **hojas de revisión de cada Gate** se archivan automáticamente
versionadas en el repo bajo `revisiones/`:

- `revisiones/fase_00_biometria/`
- `revisiones/fase_01_esqueleto/`
- `revisiones/fase_02_musculos/`
- `revisiones/fase_03_cabeza_facs/`
- *(se añadirán `fase_04_piel/`, `fase_05_mecanicas/`, etc. conforme avancen las fases)*
