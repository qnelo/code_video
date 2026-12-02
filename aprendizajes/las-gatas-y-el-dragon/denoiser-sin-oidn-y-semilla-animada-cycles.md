# Denoiser espacial con FFmpeg cuando Cycles ARM64 no trae OpenImageDenoise (y `use_animated_seed = True`)

**Contexto:** Al renderizar la Escena 1 en 720p a 24 muestras con Cycles CPU en Linux ARM64 (sin `OPENIMAGEDENOISE` compilado en Blender 5.0.1), las imágenes salieron con ruido tipo "ISO alto" y puntitos blancos (*fireflies*) en muros y sofá, y el MP4 pesó 55 MB. Al probar filtros temporales en FFmpeg (`atadenoise`), el grano en paredes y sofá apenas disminuyó.

**Causa:** Dos factores combinados:
1. En un interior iluminado por ventana + volumen de polvo, 24 muestras sin OIDN dejan varianza Monte Carlo visible.
2. Por defecto Cycles tiene `s.cycles.use_animated_seed = False`, así que usa la misma semilla en todos los cuadros: el patrón de ruido queda congelado en los mismos píxeles entre cuadros y los denoisers temporales lo interpretan como textura real estática.

**Cómo aplicarlo:**
- Para limpiar PNGs ya renderizados con semilla fija sin perder detalle de pelaje (*Hair Curves*), usar una cadena espacial en FFmpeg en paralelo por corte de plano (`-threads 2` por corte en los 8 núcleos):
  ```sh
  ffmpeg -y -framerate 30 -start_number 1 -i cuadro-%04d.png \
    -vf "removegrain=17,nlmeans=s=9:p=7:r=11" \
    -c:v libx264 -pix_fmt yuv420p -crf 17 -preset medium salida-limpia.mp4
  ```
  Esto eliminó los puntos blancos y bajó el peso de 55 MB a 4,7 MB en ~3,5 min.
- Para futuros renders en Cycles sin OIDN, fijar `s.cycles.use_animated_seed = True` (junto a `sample_clamp_direct = 10.0`, `sample_clamp_indirect = 3.0`) para que el ruido varíe entre cuadros y pueda limpiarse también con denoisers temporales.
