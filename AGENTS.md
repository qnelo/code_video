# Videos por código

Videos generados con Python sobre Blender. Cada video es una carpeta en `proyectos/` con un
`escena.py` que arma la escena, la anima y la renderiza a MP4.

Este archivo es la guía del repo para personas y agentes: `agy` lo lee como `AGENTS.md` y Claude
Code como `CLAUDE.md`, que es un enlace simbólico a este archivo. Edita solo `AGENTS.md`.

## Requisito

Blender 5.3 por Flatpak: `flatpak install flathub org.blender.Blender`. `render.sh` lo llama con
`flatpak run`.

## Crear un video

1. Revisa lo aprendido en videos anteriores: `grep -rh '^# ' aprendizajes/` lista los títulos, y
   abre los que tocan lo que vas a hacer.
2. Copia la plantilla, edita la función `escena()` y renderiza:

   ```sh
   cp -r plantilla proyectos/mi-video
   ./render.sh proyectos/mi-video --cuadro 30,90   # -> render/cuadro-30.png y cuadro-90.png
   ./render.sh proyectos/mi-video                  # -> proyectos/mi-video/render/video.mp4
   ```

   Itera con cuadros sueltos, que tardan segundos: revisa los PNG y renderiza el video completo
   recién cuando estén bien. Los argumentos que siguen a la carpeta llegan a `escena.py` en
   `sys.argv`, después de `--`. Para mirar varios cuadros juntos, haz una hoja de contacto:
   `./hoja.sh render/hoja.png render/cuadro-30.png render/cuadro-90.png ...`.

   Para iterar un personaje o un objeto sin renderizar toda la escena, escribe un script de prueba
   que importe `escena.py` (no renderiza al importarse) y lo muestre solo, con cámaras
   ortográficas. Hay un ejemplo en `proyectos/las-gatas-y-el-dragon/probar_gata.py`.
3. Al terminar, anota lo aprendido en `aprendizajes/mi-video/` (ver [Aprendizajes](#aprendizajes)).

La plantilla funciona tal cual: es un cubo que gira con un texto, en 4 s a 1080p y 30 fps, y tarda
~1:40 en renderizar con EEVEE en esta máquina. La duración, la resolución y los fps son constantes
al comienzo de `escena.py`.

## Estructura

- `plantilla/escena.py`: el punto de partida. `escena(s)` es el contenido del video, y
  `configurar_render(s)` define el motor y la salida a MP4.
- `proyectos/<video>/`: un video. Sus recursos (audio, imágenes, `.blend`) van en la misma carpeta y
  se cargan con rutas relativas a `AQUI`.
- `aprendizajes/<video>/`: lo aprendido haciendo ese video, un archivo por aprendizaje. La carpeta se
  llama igual que la del proyecto.
- `render/`, dentro de cada proyecto, queda fuera de git.

## Aprendizajes

Un aprendizaje es algo que costó descubrir y que ahorra tiempo en el próximo video: un error de la
API y su causa, un ajuste de render que funcionó, un tiempo de render, una técnica de animación. Lo
rutinario no se anota.

Cada uno va en `aprendizajes/<video>/<tema-en-kebab-case>.md`:

```markdown
# <El aprendizaje en una línea>

**Contexto:** qué se estaba haciendo y qué falló o sorprendió.
**Causa:** por qué pasó.
**Cómo aplicarlo:** qué hacer en el próximo video (código, ajuste o comando).
```

Si el aprendizaje vale para todos los videos, súbelo además a este archivo (a "Trampas de la API") o
corrígelo en `plantilla/` o `render.sh`: este archivo se carga siempre, `aprendizajes/` se lee a
pedido.

Los aprendizajes de este repo viven aquí; no se copian a otras bases de notas.

## Trampas de la API de Blender 5.x

- El motor se llama `BLENDER_EEVEE`. En 4.2–4.5 se llamaba `BLENDER_EEVEE_NEXT`.
- Para video hay que fijar `image_settings.media_type = "VIDEO"` antes de `file_format = "FFMPEG"`.
- `Material.use_nodes` está deprecado: los materiales ya traen el nodo `Principled BSDF`.
- `render.sh` usa `--factory-startup`, así que el render no depende de tu configuración ni de tus
  add-ons. Esa escena de fábrica trae un cubo, una cámara y una luz, y `escena.py` los borra.
- El sandbox de Flatpak no ve `/tmp`: escribe dentro del proyecto.
- Flatpak arranca Blender en `/app/blender`, así que `--python` y los archivos que le pases
  necesitan rutas absolutas (`"$PWD/script.py"`). `render.sh` ya lo resuelve con `realpath`.
- Los `print()` de Python salen al final de la salida (stdout con búfer), después del log de
  Blender. Para leerlos, redirige a un archivo y busca con `grep`; un `| head` los corta.
- Pelo de partículas en un objeto escalado: el grosor, el rizo y la rugosidad de las hebras hijas, y
  el largo (`hair_length`) de un pelo sin peinar, se miden en el mundo y no se escalan con el objeto.
  Multiplícalos por la escala (ver `aprendizajes/las-gatas-y-el-dragon/pelo-de-particulas-y-escala.md`).
- En EEVEE, con la forma de hebra por defecto (`render.hair_type = "STRAND"`), cada hebra mide al
  menos un píxel aunque su radio sea menor. Eso hace que el pelaje se lea (con `"STRIP"` o
  `"CYLINDER"` desaparece), pero engrosa las hebras finas como los bigotes: desvanécelas con
  transparencia (ver `aprendizajes/las-gatas-y-el-dragon/hebras-de-un-pixel.md`).
- `bpy.data.libraries.load` no trae las acciones de los objetos que pides: agrégalas en
  `datos.actions`.
- `pose_bone.location` está en el espacio local del hueso. Para mover un hueso a un punto, asigna
  `pose_bone.matrix` (espacio del armature).
- Para colgar un objeto de un hueso (`parent_type = "BONE"`) sin que salte, su
  `matrix_parent_inverse` es la inversa de la punta del hueso en reposo:
  `arm.matrix_world @ hueso.matrix_local @ Matrix.Translation((0, hueso.length, 0))`.
- Los ejes locales de un objeto importado no tienen por qué seguir al modelo: el globo ocular del gato
  mira a +z local. No supongas ejes en un shader; calcula la dirección en Python y pásala como valor.
- En EEVEE, las luces de área solo emiten hacia su frente, y `light.volume_factor = 0` evita que una
  luz de relleno ilumine la niebla volumétrica.
- Para revisar un frame sin abrir Blender:
  `flatpak run --command=ffmpeg org.blender.Blender -ss 2 -i proyectos/x/render/video.mp4 -frames:v 1 proyectos/x/render/frame.png`
