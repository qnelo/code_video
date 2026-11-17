# Para una sombra sin el objeto que la proyecta: `visible_camera = False` y la luz más alta que el objeto

**Contexto:** en el plano 1C tiene que cruzar el piso la sombra de la cabeza del dragón, sin que se
vea el dragón. Se usó un elipsoide en el pasillo, entre la luz naranja y la puerta.

**Causa:** en EEVEE (5.3), un objeto con `visible_camera = False` no aparece en cámara pero sigue
proyectando sombra. El primer intento no mostraba nada: la luz estaba más baja que el elipsoide,
así que la sombra caía en la parte alta del vano y los muros, fuera de un plano que mira al piso.

**Cómo aplicarlo:** pon la luz por encima del objeto (aquí, luz a z = 1,6 y cabeza a z = 1,0) y
verifica la trayectoria con un cuadro de prueba en que el objeto sí sea visible para la cámara.
Para comprobar que la sombra cruza, renderiza tres cuadros del recorrido y ponlos lado a lado con
`ffmpeg ... hstack`.
