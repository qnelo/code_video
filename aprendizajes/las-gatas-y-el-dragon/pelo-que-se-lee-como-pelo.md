# El pelo peinado se ve como arcilla si todas las hebras tienen el mismo tono; los bigotes dicen "gato"

**Contexto:** en el primer plano de las caras (plano 1B), las gatas tenían pelo pero se leían como
figuras de arcilla, y Negra se veía gris bajo el sol. Ya corregido eso, en el plano 1D (al sol) a Negra
le salían manchas grises de borde duro en el anca y el lomo, y su párpado cerrado parecía un ojo
nublado.

**Causa:**
- El pelo del modelo está peinado plano contra la piel. Con un color que solo depende de la textura y
  de un ruido sobre el UV, las hebras vecinas son casi iguales y el conjunto se lee como superficie
  lisa.
- La piel bajo el pelo usaba el mismo material, con brillo aterciopelado (sheen) y especular. Lo que se
  veía entre las hebras era claro, como arcilla.
- El sheen es blanco por defecto. En un pelaje negro, a contraluz o al sol, lo vuelve gris.
- El modelo no trae bigotes, y sin ellos la cara no se lee como de gato.
- Las manchas grises eran el especular de las hebras: cambia con la dirección del peinado, que el
  modelo tiene por zonas, así que al sol se ven parches. Aun con especular 0.08 seguían. No eran la
  textura ni la piel: se aisló renderizando sin especular y sin sheen por separado.
- La piel se ve mucho más de lo que parece. Pintada de rojo, se ve entre las hebras en toda la cara,
  las patas, la base de las orejas y los hombros: el modelo tiene el pelo ralo ahí.
- El párpado (sobre el globo ocular) tenía el especular de fábrica: en una gata negra, ese reflejo es
  más claro que el pelo.

**Cómo aplicarlo:**
- Varía el tono de hebra en hebra con `Hair Info > Random`, entre 0.7 y 1.3, multiplicado con el
  oscurecimiento de la raíz (`Hair Info > Intercept`).
- Pelo sin especular (`Specular IOR Level` 0): el brillo lo da el sheen (peso 0.3).
- Usa otro material para la piel: el mismo color al 60 %, sin sheen ni especular y con rugosidad 0.9.
  Si es tan oscura como la raíz, donde el pelo es ralo se ven manchas negras.
- Para ver dónde se ve la piel, cambia su material por un rojo plano en un script de prueba que
  reemplace `escena.pelo` antes de armar la gata y luego ejecute `probar_gata.py` con `exec`.
- Tiñe el sheen con el color claro del pelaje ×3 (`Sheen Tint`): en Negra casi desaparece, y en Café
  queda cálido.
- Para una gata de un color, no tomes las manchas de la textura (`manchas=False` en `gata()`).
- Bigotes: un sistema de pelo nuevo de 24 hebras, con un grupo de vértices armado por una caja sobre
  la malla en reposo, en las almohadillas del hocico.
  - Largo de 6 cm (`1.0 * ESCALA`, ver `pelo-de-particulas-y-escala.md`) y 0,14 mm de grosor en la
    raíz.
  - Una hija por hebra con la punta desviada al azar (`roughness_endpoint`), para que el abanico no
    sea parejo. También lleva una curva de un cuarto de onda (`kink = "WAVE"`, frecuencia 0.25), pero
    en el render casi no se nota.
  - El color va algo más claro que el pelaje, sin llegar a blanco.
  - La opacidad sigue la fracción de píxel que cubren (ver `hebras-de-un-pixel.md`).
- En una gata negra, baja el albedo del pelaje a ~0.02. Con 0.03, el parche de sol la deja gris.
- Párpado cerrado sin especular, igual que el pelo.
