# Mientras renderiza, puedes ver un avance con música uniendo los PNG que ya están en render/frames

**Contexto:** el render completo tardó más de una hora y la música recién se mezcla al compilar, al final.
Además, `--desde`/`--hasta` no sirve para repartir el render en procesos paralelos.
**Causa:** `renderizar.ts` escribe cada cuadro en `render/frames/frame_NNNN.png` antes de compilar. Cada
corrida borra esa carpeta al empezar y numera desde `frame_0001`, así que dos procesos se pisan.
**Cómo aplicarlo:** cuenta los cuadros listos (`ls render/frames | wc -l`) y únelos con el audio, sin tocar el
render en curso:
`flatpak run --command=ffmpeg org.blender.Blender -framerate 60 -i "$PWD/frames/frame_%04d.png" -i "$PWD/../musica.wav" -frames:v N -c:v libx264 -preset veryfast -pix_fmt yuv420p -crf 20 -c:a aac -shortest "$PWD/avance.mp4"`
(desde `render/`). En zsh, `FF="flatpak run …"; $FF …` falla porque zsh no separa la variable en palabras:
escribe el comando completo.
