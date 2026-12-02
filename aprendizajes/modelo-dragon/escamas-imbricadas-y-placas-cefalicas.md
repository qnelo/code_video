# Escamas imbricadas direccionales en el cuerpo y placas 3D en cabeza y manitos evitan la convergencia polar

**Contexto:** el patrón matemático de escamas imbricadas estilo carpa *koi* sobre coordenadas
continuas `(dragon_s, dragon_theta)` se ve excelente en cuello, torso y cola, pero al llegar a la
punta del hocico `dragon_theta` converge en un polo y genera líneas apretadas tipo "huella digital".

**Causa:** una parametrización cilíndrica `(s, theta)` tiene singularidad en las tapas (punta del
hocico) y se estira en apéndices laterales (brazos y dedos).

**Cómo aplicarlo:**
- Etiqueta cada vértice en reposo con `dragon_region`: `0` cuerpo/cuello/cola, `1` cabeza, `2`
  extremidades/manitos, y guarda `rest_position`.
- Usa el patrón imbricado direccional de dos capas de tejas solapadas en `region == 0` y placas
  Voronoi 3D deformadas por ruido sobre `rest_position` en `region >= 1` (cabeza y manitos).
