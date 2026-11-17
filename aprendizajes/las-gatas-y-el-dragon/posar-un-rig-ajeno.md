# Para posar por código un rig ajeno: lee sus restricciones, mide los huesos y pasa a FK lo que pelee

**Contexto:** había que dejar a las gatas durmiendo en esfinge con el rig del modelo de BlendSwap
(85 huesos, con controladores). Los primeros intentos dieron una gata en acecho, una reverencia y una
cabeza con las orejas aplastadas.

**Causa:**
- Los `Knee_*_IK` no eran polos sino blancos IK de la muñeca o el corvejón (cadena de 2), y cada pata
  tenía además otra IK de cadena 3 hacia la pata. Las dos peleaban por los mismos huesos.
- Con la muñeca detrás del hombro, el IK dobla el codo hacia arriba, por encima del lomo: el lado al
  que se dobla sale de la pose de reposo.
- La IK del cuello más dos Copy Rotation dejaban `Neck.002` inclinado 68°. Como las orejas cuelgan de
  ese hueso, se aplastaban hacia adelante, aunque el hueso `Head` estuviera bien orientado.
- La cola tenía IK con ciclos de dependencia, y su curvatura de reposo volvía a levantar la punta.
- `pose_bone.location` está en el espacio local del hueso, que no es el del mundo.

**Cómo aplicarlo:**
- Antes de posar, lista las restricciones de cada hueso (tipo, blanco, cadena, polo, espacios) e
  imprime la cabeza y la cola de los huesos clave después de posar. Los números delatan el error
  antes que el render.
- Mueve los huesos raíz con `pose_bone.matrix` (espacio del armature), no con `location`.
- Si dos IK comparten huesos, deja una en cadena 1 (`chain_count = 1`), para que solo oriente su
  último hueso.
- Para cadenas que no obedecen (cuello, cola): silencia sus restricciones (`constraint.mute = True`)
  y apunta cada hueso con `rotation_difference` hacia una dirección explícita (`apuntar()` en
  `escena.py`). Es determinista y no depende de signos de ángulos.
- Revisa la pose con cámaras ortográficas de lado, frente y arriba (`probar_gata.py`): con la cámara
  en perspectiva de la escena no se entiende qué hace cada hueso.
- Los keyframes de una animación posterior (el susto) dejan cargada su última pose: llama a
  `scene.frame_set()` antes de medir posiciones para apuntar cámaras.
