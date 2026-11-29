# Música orquestal por código: libfluidsynth por ctypes con un banco SF2, sin instalar nada

**Contexto:** el corto necesitaba una banda sonora orquestal (celesta, arpa, cuerdas, metales, timbales)
que marcara cada acción en su cuadro. Sintetizar esos timbres con numpy suena a juguete, y no
había `fluidsynth`, `timidity` ni `mido`. Lo que sí había era la biblioteca `libfluidsynth.so.3`
(`ldconfig -p | grep fluid`).

**Causa:** la biblioteca alcanza para tocar sin el programa ni la tarjeta de sonido.
- Se carga con `ctypes.CDLL("libfluidsynth.so.3")`: `new_fluid_settings`, `new_fluid_synth`,
  `fluid_synth_sfload`, `noteon`, `noteoff`, `cc`, `pitch_bend` y `program_select`.
- `fluid_synth_write_float` escribe directo en dos arreglos de numpy, entre un evento y el siguiente.
- 80 s de orquesta salen en 2,5 s.
- El banco GeneralUser GS (32 MB, uso libre para crear música) suena mucho mejor que el
  `TimGM6mb.sf2` de 6 MB que trae el sistema.

**Cómo aplicarlo:**
- Reutiliza `proyectos/las-gatas-y-el-dragon/musica.py`. Tiene una notación de texto
  (`"A4/2 C5 F5/3"`, `"F3+A3"` para acordes), corridas, redobles, crescendos (CC 11) y glissandos
  con la rueda de tono a 12 semitonos. El trombón cómico, por ejemplo, es un glissando de -7.
- Si la escena es de Blender, no la importes (necesita `bpy`). Lee sus constantes de módulo con
  `ast.literal_eval` y convierte el cuadro en segundos con `(f - 1) / FPS`.
- **Notas repetidas:** dos notas iguales en el mismo canal que se pisan se apagan juntas en el
  primer noteoff. Acorta la anterior al empezar la nueva (`SONANDO` en `nota()`).
- **Golpes que no se notan:** si un crescendo, un redoble o una corrida llega justo hasta el
  golpe, el golpe no se nota.
  - Mide sin oír: RMS en ventanas de 10 ms, comparando 0,2 s antes del golpe con el golpe mismo.
    Un buen golpe sube más de 5 dB.
  - Para que suba, deja un hueco antes: baja el trémolo, corta el galope o adelanta el fin del
    redoble.
- **Volumen:** normaliza al mezclar con `loudnorm=I=-16:TP=-1.5:LRA=11 -ar 48000` (en
  `unir.sh`). La mezcla cruda, con el pico a -1 dBFS, quedó en -22 LUFS.
