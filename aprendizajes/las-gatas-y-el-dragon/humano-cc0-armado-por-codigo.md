# Piernas y una mano realistas sin modelarlas: las "Human Base Meshes" (CC0), recortadas, vestidas y armadas por código

**Contexto:** la escena 7 necesitaba al dueño, del que solo se ven las piernas y una mano. Poly Haven
no tiene personas, y los humanos con esqueleto gratis suelen ser CC-BY o de pago.

**Causa:** el paquete de Blender Studio (`download.blender.org/demo/asset-bundles/human-base-meshes/`,
49 MB, CC0) trae un cuerpo realista y una mano suelta, sin esqueleto. El cuerpo está en pose A, mira
a -y y mide 1,69 m. Lo que funcionó:
- **Carga.** Cada objeto se trae con `libraries.load`. Su `matrix_world` queda en identidad hasta un
  `view_layer.update()`: mide con `location` o con las coordenadas locales.
- **Pantalón.**
  - Se toma la malla del cuerpo entre el tobillo y la cintura, sin las manos, que en pose A cuelgan
    junto a los muslos.
  - Se infla 1,5 cm por la normal en el muslo. De la rodilla para abajo se empuja en forma radial
    hasta un tubo de 6,6 cm de radio, para que caiga recta.
  - Se suaviza sin mover los bordes abiertos y se le agregan Solidify y Subsurf.
- **Zapatos.** El pie se infla 7 mm y se suaviza: los dedos se funden en la puntera. Va sobre una
  suela, que es el contorno convexo de la huella extruido 2,4 cm.
- **Esqueleto.**
  - Se arma por código, con pesos calculados por altura (cadera, muslo, pierna y pie) y transiciones
    suaves. No hacen falta pesos automáticos.
  - Al cuerpo se le quita el multires: trae 3 niveles, 670 mil caras. La mano conserva el suyo, de 1
    nivel.
- **IK y rodillas.**
  - Cada pierna es una IK de 2 huesos con un control en el tobillo, y el pie copia el giro del
    control.
  - Sin polo, al bajar la cadera y juntar los pies (la malla está en pose A) las rodillas se cerraban
    hacia adentro.
  - Se corrige con un polo delante de cada rodilla y `pole_angle = -90°`, porque el eje x de estos
    huesos apunta al costado.
- **Mano.**
  - Es un armature de 3 huesos: antebrazo, palma y dedos.
  - Con la muñeca doblada hacia arriba, el centro de la palma queda 6 cm delante de la muñeca y la
    piel de la palma, 3,4 cm más abajo. Con esas medidas la palma toca la cabeza de la gata.

**Cómo aplicarlo:**
- Reutiliza `proyectos/las-gatas-y-el-dragon/dueno.py`: `piernas()`, `caminar()`, `parado()`,
  `postura()`, `mano()` y `ubicar_mano()`.
- Itera con `probar_dueno.py`, que tarda unos 20 s.
- El pantalón termina en la cintura, a 1,02 m. En un plano bajo la cintura debe quedar fuera de
  cuadro.
- Una cámara puesta en los ojos del dueño queda dentro del pantalón si las piernas están justo
  debajo: ponlas detrás de la cámara.
