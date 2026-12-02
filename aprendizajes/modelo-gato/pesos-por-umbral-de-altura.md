# Separar pata y tronco con un umbral de altura rompe los pesos al cambiar proporciones

**Contexto:** con la anatomía nueva, en el galope salía una lámina triangular sobre el lomo, y en el
arco erizado una espina que iba del talón al pecho.
**Causa:** `pesos.py` decidía "es pata" con `z < 0.146`. El vientre y el esternón nuevos quedaron
más bajos y se pesaron 92 % al muslo y al antebrazo. Además, el talón real (y = 0,175) cayó dentro
de la prueba "cola" (`y > 0.155`), no recibió peso y fue al respaldo `spine_thoracic_1`. También
estiraba el corte duro en Y que decidía si el muslo o el húmero influían en el tronco.
**Cómo aplicarlo:**
- Marca en la malla qué vértices son de cada pata: un atributo de vértice 1/0 al extruir, que la
  subdivisión interpola.
- Mezcla los pesos de pata y de tronco según esa marca.
- Usa rampas en vez de cortes, y como respaldo el hueso más cercano.
- Para encontrar estos errores, mide cuánto se estira cada arista respecto del reposo en poses
  extremas: lo hace `probar_gato.py` antes de renderizar.
