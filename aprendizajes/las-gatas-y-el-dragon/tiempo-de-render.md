# Con pelo, el cuello de botella del render es el CPU, no la GPU: 250 hebras hijas y 2 pasos bastan

**Contexto:** escena 1 (420 cuadros a 1080p) con la GPU integrada AMD Phoenix3 y 16 hilos de CPU:
EEVEE con raytracing, GI rápido, sonda de volumen horneada, polvo volumétrico, desenfoque de movimiento
y profundidad de campo.
- Sin pelo tardaba 6 s por cuadro.
- Con las dos gatas peludas, 17 s.
- Con el living amueblado (19 recursos de Poly Haven), 61–72 s: unas 7 h solo para la escena 1.

**Causa:** medido cuadro a cuadro, con todas las variantes en una sola carga de la escena:

| Ajuste | Cuadro general | Primer plano |
|--------|----------------|--------------|
| 64 muestras | 72 s | 61 s |
| 32 muestras | 49 s | 43 s |
| + volumen con `volumetric_tile_size = "8"` y 32 muestras | 39 s | 32 s |
| + 250 hebras hijas por guía (antes 450) | 23 s | 21 s |
| + `render_step = 2` (4 segmentos por hebra, antes 8) | 18 s | 17 s |
| sin desenfoque de movimiento | 17 s | — |

- El pelo de partículas se regenera en el CPU en cada cuadro, y con desenfoque de movimiento se evalúa
  tres veces (antes, durante y después del obturador).
- Ni bajar las hebras de 450 a 250 ni bajar los pasos de 3 a 2 se notan, ni en primer plano.
- Un cuadro suelto con `--cuadro` paga además el armado de la escena: ~2 min solo para la escena 1, y
  ~6 min con las escenas 2 a 6, que se animan cuadro a cuadro.

**Cómo aplicarlo:**
- Antes de un render largo, mide un cuadro con variantes en una sola sesión de Blender, y no un render
  por variante.
- Con pelo: 250 hijas, `render_step = 2`, 32 muestras y volumen en baldosas de 8.
- Renderiza por escena (`--escena N`, ~17 s por cuadro) y une los MP4 con `unir.sh`, sin recodificar.
  Si una escena sale mal, se repite solo esa.
- Para revisar encuadres y poses, usa `--rapido`: mitad de resolución, 8 muestras, 60 hebras y sin
  desenfoque de movimiento.
- Los renders largos se lanzan en segundo plano, guardando la salida en `render/render-N.log`. El
  avance se lee en sus líneas `Video append frame N`.
- Un render de prueba al mismo tiempo que el completo los alarga a los dos: comparten el CPU del pelo.
