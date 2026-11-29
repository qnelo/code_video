# Un ciclo de dependencia en un rig ajeno puede diverger: el cuerpo se estira decenas de metros en algunos cuadros

**Contexto:** en la escena 4, Negra va montada en el hocico del dragón con la pose quieta (huesos con
clave solo al subir y al bajar) y el objeto movido cuadro a cuadro. En los primeros planos (4C y 4D)
salía como una barra negra o una estela que cambiaba de un cuadro al siguiente. Parecía desenfoque de
movimiento, pero sin desenfoque también aparecía. La transformación del objeto era suave. En la escena 5,
con las dos sentadas frente a la puerta, los cuerpos se desarmaban igual.

**Causa:** el rig del gato trae un constraint Pivot en `Spine` cuyo blanco es su propio hijo,
`Spine.001`. Blender lo avisa al cargar ("Dependency cycle detected ... via 'Pivot'"), y en las escenas
1 a 3 no se notaba. Con un ciclo, cada evaluación parte del resultado de la anterior: con la gata quieta
y el cuerpo inclinado, la punta de `Spine.001` se fue a (-18, 11, 1) m y luego a (-33, -3, 1) m en
evaluaciones sucesivas. El desenfoque de movimiento evalúa tres veces por cuadro, así que lo empeora.

**Cómo aplicarlo:**
- No ignores los avisos "Dependency cycle detected" del log: búscalos con
  `grep -a -A 12 "cycle detected" render.log` y mira qué constraint los causa.
- Para encontrarlo, imprime la posición en el mundo de varios huesos en subcuadros
  (`s.frame_set(f, subframe=0.25)`, `arm.matrix_world @ pb.tail`): el hueso que salta metros es el culpable.
- Apaga el constraint del ciclo con una clave de `influence` en 0 en un corte (en `escena.py`, en el
  corte a la escena 4, para las dos gatas). Si lo apagas desde el cuadro 1, cambian las poses de las
  escenas ya renderizadas. Con eso, la punta de `Spine.001` quedó a menos de 5 cm de `Spine` en los 990
  cuadros, con tres evaluaciones por cuadro como el desenfoque.
- Revisa los primeros planos de una escena antes de seguir con la siguiente: un plano general puede
  esconder el problema (en 4E la gata montada se veía bien).
