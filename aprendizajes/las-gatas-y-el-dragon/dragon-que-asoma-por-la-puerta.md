# Para que un personaje enorme solo asome la cabeza: IK con estiramiento en el cuello, cabeza sin heredar escala y una máscara sobre la malla

**Contexto:** en las escenas 2 a 5 el dragón mete la cabeza por la puerta, olfatea el sofá y retrocede.
El cuerpo debía quedar en el pasillo. En las primeras pruebas el dragón miraba hacia el lado
equivocado, y después asomaban por la puerta un brazo y unas garras. Cuando el cuello se estiraba, la
cabeza salía alargada como la de un cocodrilo y el humo del estornudo nacía lejos de la nariz.

**Causa:**
- El armature importado del glTF viene con `rotation_mode = "QUATERNION"`: asignar `rotation_euler`
  no hace nada, sin error.
- Escalar los huesos del cuello para alargarlo no sirve: el IK calcula con el largo de reposo y la
  cabeza se pasa del objetivo.
- Con `ik_stretch` el IK sí estira el cuello, pero la cabeza es hija del último hueso del cuello y
  hereda esa escala.
- Al estirarse, el cuello arrastra los vértices que tienen algo de peso en sus huesos: hombros, brazos
  y raíces de las alas. Mover los blancos IK de las manos no lo arregló.

**Cómo aplicarlo:**
- Después de importar, fija `obj.rotation_mode = "XYZ"` antes de girar con euler.
- Maneja la cabeza con su blanco IK (`HeadTarget` en este modelo, que además le da su giro a la
  cabeza): posición y dirección en el mundo, convertidas al espacio del armature en el cuadro de cada
  clave (`cabeza_dragon()` en `escena.py`). El cuerpo se mueve aparte, con la ubicación del objeto.
- Para alcanzar lejos, usa `pose_bone.ik_stretch` (0,5) en los huesos del cuello y
  `bone.inherit_scale = "NONE"` en la cabeza.
- Lo que no debe verse se recorta con un modificador Mask sobre un grupo de vértices nuevo: los que
  pesan más de 0,05 en cuello, cabeza, mandíbula y dientes, y más de 0,5 en el tronco. Con un umbral
  bajo en el tronco cuelgan jirones de alas. El corte queda en el pasillo, fuera de cuadro.
- Para lo que sale de la nariz (humo), toma la punta del hueso de la cabeza en ese cuadro y haz que
  avance en horizontal y suba: si sigue la dirección de la cabeza, que apunta hacia abajo al estornudar,
  se hunde en el piso.
- Prueba el personaje solo, sin la escena: un script que importa `escena.py`, arma el dragón y su
  animación y renderiza tres cuadros tarda ~1 min, y la escena completa ~8.
