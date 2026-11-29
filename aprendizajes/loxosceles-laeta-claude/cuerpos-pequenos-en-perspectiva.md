# Para dibujar un bicho en milímetros dentro de una escena en perspectiva, basta la afín local de la proyección

**Contexto:** el cuerpo de la araña (contornos, degradados, pelos) está dibujado en coordenadas locales en mm,
y había que usarlo igual en una vista cenital ortográfica y en un rincón en perspectiva sin reescribirlo.
**Causa:** para un objeto pequeño frente a la distancia a la cámara, la proyección es casi afín en su entorno.
**Cómo aplicarlo:** proyecta el centro y dos puntos a 0,5 mm en las direcciones adelante e izquierda del
cuerpo, arma la matriz con esas diferencias y pásala a `ctx.setTransform(...)`: `marcoLocal(cam, x, y, z, rumbo)`
en `proyectos/loxosceles-laeta-claude/escena.js`. Las patas, que son largas y suben, conviene proyectarlas
punto por punto. Recorta los polígonos grandes (piso, paredes) contra el plano cercano, o se deforman cuando
un vértice queda detrás de la cámara.
