# Animales realistas, animados y gratis casi no hay; los recursos CC0 de Poly Haven se bajan por API

**Contexto:** el corto pide gatas y un dragón realistas. Modelarlos solo con código no da un
resultado realista, así que se buscaron modelos con rig y animación.

**Causa:** los modelos realistas con pelaje y animaciones son casi todos de pago (CGTrader, de
US$2 a US$50). Los gratuitos son antiguos o low-poly: el gato de BlendSwap (CC-BY) es de 2016, para
Blender 2.7, y se descarga solo con cuenta, desde una página con JavaScript y publicidad (no se puede
bajar con `curl`). El dragón de OpenGameArt es CC-BY-SA y low-poly. En cambio, Poly Haven (texturas,
muebles y HDRI, todo CC0) tiene una API pública: `https://api.polyhaven.com/files/<id>`.

Lo que resultó:
- **Gato:** Camilo lo bajó de BlendSwap y lo subió a Google Drive. Un enlace de Drive se baja con
  `curl` (`https://drive.usercontent.google.com/download?id=<id>&export=download&confirm=t`) solo si
  está compartido como "cualquier persona con el enlace": si no, devuelve la página de login, que
  queda guardada como un HTML con extensión `.zip`. El conector de Drive no sirve para esto, porque
  corta en 10 MB.
- **Dragón:** OpenGameArt sí deja bajar directo con `curl` (`.blend` y `.glb`).

**Cómo aplicarlo:**
- Revisa con `file` lo que bajaste antes de descomprimirlo.
- Los recursos de Poly Haven se bajan con un script (`proyectos/las-gatas-y-el-dragon/recursos/bajar_polyhaven.sh`)
  y quedan fuera de git, porque se pueden regenerar.
- Los modelos que solo se bajan a mano se versionan, con su autor y licencia en `CREDITOS.md`.
- Antes de construir la escena alrededor de un modelo viejo, inspecciónalo con `inspeccionar.py` y
  renderiza un cuadro: el pelo de partículas de 2.7 puede no funcionar en 5.x.
- El dragón grande que no cabe por la puerta y del que solo se ve la cabeza disimula un modelo
  low-poly (contraluz, humo) y simplifica la animación.
