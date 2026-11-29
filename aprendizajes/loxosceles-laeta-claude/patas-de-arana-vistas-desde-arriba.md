# Una pata de araña resuelta con IK en el plano vertical se ve como un palillo desde arriba: gira la rodilla hacia afuera

**Contexto:** las patas se resolvían con IK de dos huesos en el plano vertical que pasa por la raíz y el pie
(la rodilla sube, como en una araña real). En la vista dorsal ortográfica la rodilla cae sobre la recta
raíz–pie y las ocho patas quedaban rectas, como patas de opilión. Además, al detenerse, la marcha dejaba los
pies donde los encontró y la postura final era asimétrica.
**Causa:** sin componente lateral, la proyección cenital de la cadena es una línea. La postura asimétrica
viene de que cada pie queda en su último apoyo de la marcha.
**Cómo aplicarlo:** después del IK, rota en planta el desplazamiento raíz→rodilla unos 0,3 rad hacia el
costado (patas I–II hacia adelante-afuera, III–IV hacia atrás-afuera): `geometriaPata(raiz, pie, L, giro)` en
`proyectos/loxosceles-laeta-claude/escena.js`. Para el reposo, mide cuánto avanzó en los últimos 0,45 s
(`s(t) - s(t - 0.45)`); si casi nada, lleva cada pie a su posición de reposo con un pequeño arco, de a una
pata. Con la cámara en perspectiva la misma IK se ve bien sin el giro: las rodillas suben de verdad.
