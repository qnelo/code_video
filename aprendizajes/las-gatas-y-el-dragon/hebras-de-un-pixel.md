# En EEVEE cada hebra de pelo mide al menos un píxel: el pelaje se ve gracias a eso, y los bigotes parecen palillos por lo mismo

**Contexto:** los bigotes de las gatas se veían como palillos blancos al sol (plano 1D) y como rayas
de caricatura en el plano general (1A). Achicar su radio a la mitad no cambió nada en el render.

**Causa:**
- La forma de hebra por defecto (`scene.render.hair_type = "STRAND"`) dibuja cada hebra de al menos un
  píxel de ancho, sin importar su radio. Un bigote real (0,14 mm) cubre 0,05 px en 1A, 0,16 px en 1D y
  0,43 px en 1B: se dibuja varias veces más grueso de lo que es.
- Con `"STRIP"` o `"CYLINDER"` las hebras tienen su ancho real, pero el pelaje desaparece: las gatas
  quedan como figuras lisas de vinilo, porque cada hebra del pelaje también mide menos de un píxel.

**Cómo aplicarlo:**
- Deja `"STRAND"`: es lo que hace que el pelaje se lea.
- Para hebras que deben verse finas (bigotes, pestañas), mezcla el material con un `Transparent BSDF`
  según la fracción de píxel que cubren en cada plano:
  `cubre = grosor · lente · ancho_px / (distancia · sensor)`, con opacidad `min(1, 1.5 · cubre)`.
- Como cada plano tiene su lente y su distancia, el valor se anima en una propiedad de la escena
  (`s["bigotes"]`, una clave al inicio y otra al final de cada plano, en `camaras()`). El material lo
  lee con un nodo `Attribute` de tipo `VIEW_LAYER`, que también busca en las propiedades de la escena.
  Si la propiedad no existe, el nodo da 0: los scripts de prueba la dejan en 1.
