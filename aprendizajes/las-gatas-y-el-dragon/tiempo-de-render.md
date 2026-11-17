# Un interior realista a 1080p en EEVEE con la GPU integrada: 6 s por cuadro sin pelo, 17 s con pelo

**Contexto:** escena 1 completa (420 cuadros, 14 s a 30 fps) con la GPU integrada AMD Phoenix3:
EEVEE con 64 muestras, raytracing, GI rápido, sonda de volumen horneada, volumen de polvo con sombras
volumétricas (`volumetric_tile_size = "4"`), desenfoque de movimiento y profundidad de campo.

**Causa:**
- Con las gatas como formas simples, sin pelo, el render completo tardó 42 min 29 s (6,07 s por
  cuadro).
- Con las dos gatas del modelo de BlendSwap tardó 1 h 58 min 44 s, y 1 h 59 min 31 s con bigotes y
  pupilas (unos 17 s por cuadro). Cada gata lleva 1.000 hebras guía × 450 hijas, y el pelo explica
  casi todo el aumento.
- Un cuadro suelto con `--cuadro` tarda lo mismo, más ~1 min de arranque por llamada (cargar el
  modelo y las texturas, generar el pelo, compilar shaders y hornear la sonda).

**Cómo aplicarlo:**
- Para proyectar: 80 s de corto son 2.400 cuadros, unas 11–12 h con las dos gatas en cuadro.
  Renderiza por escenas, de noche, y deja que cada una escriba su propio MP4.
- Para iterar, pide varios cuadros en una sola llamada (`--cuadro 60,165,390`) y no una llamada
  por cuadro. Así se paga el arranque una sola vez (tres cuadros tardan ~1,5 min).
- Para el pelaje o los ojos, usa `probar_gata.py` (cinco vistas en ~25 s) en vez de la escena.
- Los renders largos se lanzan en segundo plano, guardando la salida en `render/render.log`. El
  avance se lee en sus líneas `Video append frame N`.
- No lances renders de prueba mientras corre el completo: comparten la GPU y los dos se alargan.
