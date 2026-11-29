# En Chrome sin GPU, un Canvas 2D complejo tarda segundos por cuadro: dibuja en un lienzo de CPU y cópialo

**Contexto:** la escena de Canvas 2D dibuja en 10–20 ms, pero `./render.sh` tardaba ~5,5 s por cuadro
(2400 cuadros ≈ 4 horas). Casi todo el tiempo se iba en `page.screenshot()`.
**Causa:** el visor pide un contexto 2D acelerado y Chrome lo rasteriza con SwiftShader (GPU por software)
recién al componer la captura. Aparte, la codificación PNG de la captura depende del contenido: un cuadro
con madera y fibras tardaba ~4 s en PNG y 0,1 s en JPEG, sin que cambiara mucho el tamaño del archivo.
**Cómo aplicarlo:** pinta todo en un lienzo propio creado con `getContext("2d", { willReadFrequently: true })`,
que va por CPU, y al final cópialo con un solo `ctx.drawImage(lienzo, 0, 0)` al contexto del visor (así
hace `drawFrame` en `proyectos/loxosceles-laeta-claude/escena.js`). Las texturas precalculadas también
van con `willReadFrequently`. En las escenas del rincón bajó a ~0,8 s por cuadro. Con texturas ricas en
detalle, el PNG sigue costando segundos: si el render completo es muy largo, la mejora pendiente es que
`renderizar.ts` capture en JPEG de calidad alta (x264 a CRF 17 no distingue la diferencia).
El video completo (40 s, 2400 cuadros a 1080p y 60 fps) tardó 1 h 33 min, unos 2,3 s por cuadro en promedio.
La versión 2, con 38 planos y muchos primeros planos (menos detalle fino en pantalla), tardó 1 h 08 min (1,7 s por cuadro).
Para medir dónde se va el tiempo, cronometra en la página el dibujo forzando un `getImageData(0, 0, 1, 1)`
y aparte el `page.screenshot()`, repitiéndolo dos veces sobre el mismo cuadro.
