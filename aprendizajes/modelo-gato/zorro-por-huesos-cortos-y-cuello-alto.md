# Un gato se ve zorro por los huesos de arriba de las patas cortos y el cuello alto, no por el torso

**Contexto:** el gato v1 se leía como zorro o comadreja aunque su largo (44 cm de nariz a base de
cola) y su cruz (26 cm) coincidían con un gato real y con el metarig `cat` de Rigify.
**Causa:** húmero de 72 mm y fémur de 81 mm (reales: 100-108 mm). Con esos huesos cortos, los
segmentos finos de abajo dominan la pata y se ven zancos. Además el cuello arrancaba alto y avanzaba
a 47°: en el gato real C7 queda a la altura del hombro y el cuello sube casi vertical, metido entre
las escápulas. Tampoco ayudaba el pelo corto y pegado (15 mm; el real mide 25-30 mm). El pecho del
gato es casi redondo (alto/ancho ~0,9): ensancharlo, no profundizarlo, que eso es de cánido.
**Cómo aplicarlo:** partir de los largos de hueso medidos (tabla en `modelos/gato/README.md`) y
correr `probar_malla.py`, que compara cada medida con su rango real. El metarig `cat` de Rigify no
sirve de referencia de proporciones: su cuello mide 3 cm y su cola tiene 4 huesos.
