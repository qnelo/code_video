# Una cámara ortográfica con azimut, inclinación y giro sigue siendo afín: da nuevos ángulos sin perder las texturas

**Contexto:** las escenas macro (madera, pared) usaban una vista cenital ortográfica y texturas dibujadas con
`setTransform`. Para una cámara más dinámica hacían falta giros, planos rasantes y holandeses sin reescribir
el fondo como polígonos en perspectiva.
**Causa:** una proyección ortográfica desde cualquier dirección es lineal: el plano del piso sigue mapeándose
con una afín, así que `marcoLocal(cam, …)` + `setTransform` siguen sirviendo para la textura y el cuerpo.
**Cómo aplicarlo:** `camaraOrto(cx, cy, k, ox, oy, { az, inc, roll })` en
`proyectos/loxosceles-laeta-claude/escena.js`: pantalla x = d·R, pantalla y = (d·F)·cos(inc) + z·sin(inc), y
luego el giro. Revisa lo que suponía la vista cenital: textura del tamaño justo (agrándala para cubrir la
pantalla girada), degradados horizontales y `fillRect` alineados a los ejes. Los objetos planos que en
realidad tienen espesor se delatan al inclinar: el marco necesitó canto y un hueco con la pared
(`ZM`, `HUECO_MARCO`), y eso dio el plano de la araña asomada bajo el marco. En macro la falta de
fuga de la ortográfica no se nota.
