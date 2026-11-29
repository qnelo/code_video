# La marcha de un animal de muchas patas se puede calcular sin estado, a partir de la distancia recorrida

**Contexto:** el motor web exige que `draw(frame)` dé el mismo cuadro en cualquier orden, así que los pies no
pueden quedar guardados del cuadro anterior.
**Causa:** el apoyo de un pie solo depende de cuánto avanzó el cuerpo, no del tiempo ni de la historia.
**Cómo aplicarlo:** define la ruta (Catmull-Rom con tabla de longitud de arco) y una función `s(t)` de
claves suavizadas: cada tramo arranca y frena, así salen solas las ráfagas. Para cada pata,
`u = s / ciclo + fase`; si la fracción de `u` está en la parte de apoyo, el pie está clavado en la posición de
reposo calculada para el cuerpo en `s = (k + apoyo/2 - fase) · ciclo`; si no, vuela entre ese apoyo y el
siguiente con un arco. Fases 0 y 0,5 alternadas dan el tetrápodo de las arañas (I y III de un lado con II y IV
del otro). La función es pura: `proyectos/loxosceles-laeta-claude/escena.js`, `arana()`.
Para comprobar el determinismo, dibuja un cuadro, salta adelante y atrás, vuelve a dibujarlo y compara una
huella de `getImageData`.
