# Videos por código

Videos generados por código con **Blender** (Python 3D en `escena.py`) o con el **motor web**
(**Bun + Vite + Canvas 2D / SVG / Three.js + Playwright + FFmpeg** en `escena.ts` / `escena.js`).
Cada video es una carpeta en `proyectos/` que arma la escena, la anima y la renderiza a MP4 o WebM.

Este archivo es la guía del repo para personas y agentes: `agy` lo lee como `AGENTS.md` y Claude
Code como `CLAUDE.md`, que es un enlace simbólico a este archivo. Edita solo `AGENTS.md`.

## Requisitos

- **Blender:** Blender 5.3 por Flatpak (`flatpak install flathub org.blender.Blender`). `render.sh` lo
  llama con `flatpak run` cuando el proyecto tiene `escena.py`.
- **Motor web:** `bun` (o `node`), dependencias en la raíz (`bun install`), un navegador Chromium/Chrome
  local (Playwright) y `ffmpeg` (nativo o el incluido en el Flatpak de Blender). `render.sh` lo usa
  automáticamente cuando el proyecto tiene `escena.ts`, `escena.js` o `index.html`.

## Crear un video

1. Revisa lo aprendido en videos anteriores: `grep -rh '^# ' aprendizajes/` lista los títulos, y
   abre los que tocan lo que vas a hacer.
2. Copia la plantilla según el motor que vayas a usar:

   **Con Blender (`escena.py`):**

   ```sh
   cp -r plantilla proyectos/mi-video
   ./render.sh proyectos/mi-video --cuadro 30,90   # -> render/cuadro-30.png y cuadro-90.png
   ./render.sh proyectos/mi-video                  # -> proyectos/mi-video/render/video.mp4
   ```

   Para iterar un personaje o un objeto sin renderizar toda la escena, escribe un script de prueba
   que importe `escena.py` (no renderiza al importarse) y lo muestre solo, con cámaras
   ortográficas. Hay un ejemplo en `proyectos/las-gatas-y-el-dragon/probar_gata.py`.

   **Preferencia por defecto al generar videos en Blender:** siempre que el usuario pida generar o
   mostrar un video/escena, renderízalo **por defecto en modo `--playblast`** (previsualización
   rápida tipo Workbench / Matcap sin sombreado PBR pesado ni pelo), **salvo que el usuario pida
   explícitamente "renderizado completo" o "renderizado final"**.

   **Playblast rápido en Google Colab (para previsualizar cientos/miles de cuadros en minutos):**
   - **Desde `.blend` liviano:** `./colab.sh proyectos/<video> --playblast --subir` exporta la escena
     ya en modo playblast (`640×360`, `64` curvas de pelo ocultas, Matcap `Emission`, `0` rebotes,
     `2` muestras, estampa de cuadro/cámara) y la sube a Drive.
   - **Al vuelo sobre un `.blend` final ya subido en Drive:** en `render_blender_colab.ipynb` (Celda 3)
     fija `PLAYBLAST = True`, o en el runner de `google-colab-cli` pasa `COLAB_PLAYBLAST=1`. El script
     convierte los materiales en memoria a Matcap sobre `Emission` (`640×360`, `max_bounces = 0`,
     `samples = 2`, sin pelo/luces/volúmenes/DoF, con estampa de cuadro y cámara) y renderiza en
     GPU T4/L4 en fracciones de segundo por cuadro (~8–15 min para 2.400 cuadros, `< 0,5 u`).

   **Dónde renderizar (local, Pop!_OS o Google Colab):** cuando se pida generar un video en
   Blender, se puede elegir entre tres destinos (si el usuario pide renderizado final sin indicar
   dónde, ofrece o confirma cuál usar; el detalle completo de optimizaciones por máquina está en
   `README.md`):
   - **Local (esta máquina Linux ARM64, Orange Pi 5 RK3588):** ideal para `--playblast`, cuadros
     sueltos (`--cuadro`), construir/empaquetar `.blend` y orquestar Colab/Pop!_OS. Sin GPU ni
     `libEGL`, Cycles corre en CPU y sin OIDN (activar `use_persistent_data = True`, `RIBBONS/1`,
     `use_animated_seed = True`, `caustics = False`, considerar `taskset -c 4-7` en big.LITTLE y
     denoiser post-render FFmpeg `removegrain=17,nlmeans=...`).
   - **Máquina Pop!_OS (`ssh pop-os` → `qnelo@100.68.85.86`, repo `/home/qnelo/develop/personal/videos-por-codigo`):**
     estación Linux x86_64 (**AMD Ryzen 9 8945HS**, 16 hilos + **Radeon 780M Phoenix3**) accesible
     sin contraseña por llave pública vía Tailscale; ideal para renderizado final rápido en red local
     a costo `$0` (EEVEE con GPU nativa: ~`7,94 s/cuadro` en 720p; para Cycles HIP en `gfx1103`
     usar tarball oficial de Blender en vez de Flatpak + `rocm-hip-runtime` + `HSA_OVERRIDE_GFX_VERSION=11.0.0`).
   - **Google Colab (GPU NVIDIA L4 / T4 + Google Drive persistente):** para renderizado final en
     la nube, tolerante a desconexiones e incremental por fotogramas PNG. En esta placa está
     configurado tanto `rclone` (`gdrive:`) como el CLI oficial **`google-colab-cli`** (`colab --auth=oauth2`,
     con `keyrings.alt` headless), lo que permite provisionar la GPU, lanzar Blender 5.0.1, monitorear
     el avance, descargar el `.mp4` final y apagar la VM (`colab stop`) sin abrir navegador:
     - **GPU recomendada en esta cuenta (`kmilo.wtf@gmail.com`):** **`--gpu L4`** (NVIDIA L4,
       24 GB VRAM Ada Lovelace con RT Cores + 12 vCPUs + 52 GB RAM, **`2,73 u/h`**). Es la GPU más
       potente disponible en la cuenta (`H100` rechazada por plan; `G4` y `A100` sin asignación),
       rinde **`~6,3 s/cuadro`** en modo rápido y **`~7,1 s/cuadro`** en **Alta Calidad**
       (`RIBBONS/2`, `adaptive=0.01`, `motion_steps=2` con blur en pelo) en 1080p Cycles OPTIX + OIDN GPU
       (**2,5–3× más rápida y más barata por cuadro** que la `T4` a `1,32 u/h` / `18,0 s/cuadro`).
       Usa `--gpu T4` solo como respaldo si `L4` no tuviera cupo.

     ```sh
     ./colab.sh proyectos/mi-video --subir               # genera _colab.blend + .ipynb, sube a Drive y da link 1-clic
     ./colab.sh proyectos/mi-video --playblast --subir   # versión liviana para playblast rápido en Colab
     ./colab.sh proyectos/mi-video --estado              # consulta cuadros listos y velocidad (s/cuadro) en Drive
     ./colab.sh ruta/a/mi_escena.blend --subir
     ```

     El notebook y el runner detectan la versión exacta de Blender instalada localmente, adaptan
     automáticamente el perfil según vCPUs (`>= 8` vCPUs → L4 Alta Calidad; `< 8` → T4 ligero),
     limpian placeholders vacíos (0 bytes) de cortes previos, activan Cycles GPU (`OPTIX` + OIDN GPU)
     y compilan el `.mp4` al completarse el rango. El procedimiento completo (incluido `google-colab-cli`,
     `rclone` OAuth headless y comparativa de velocidades/costos) está en
     `aprendizajes/las-gatas-y-el-dragon/render-en-google-colab-y-entornos.md`.

   **Con el motor web (`escena.ts` / `escena.js`):**

   ```sh
   cp -r plantilla-canvas proyectos/mi-video       # o plantilla-svg / plantilla-three
   ./preview.sh proyectos/mi-video                 # vista previa en tiempo real con scrubber
   ./render.sh proyectos/mi-video --cuadro 0,45,90 # -> render/cuadro-0.png, ...
   ./render.sh proyectos/mi-video                  # -> proyectos/mi-video/render/video.mp4
   ```

   Itera con cuadros sueltos, que tardan segundos: revisa los PNG y renderiza el video completo
   recién cuando estén bien. Para mirar varios cuadros juntos, haz una hoja de contacto:
   `./hoja.sh render/hoja.png render/cuadro-30.png render/cuadro-90.png ...`.
   Si quieres validar automáticamente la hoja o cuadros clave con IA multimodal:
   `./validar.sh proyectos/mi-video --objetivo "Descripción visual esperada" [--proveedor auto|anthropic|gemini|agy]`.
3. Al terminar, anota lo aprendido en `aprendizajes/mi-video/` (ver [Aprendizajes](#aprendizajes)).

La plantilla de Blender es un cubo que gira con un texto, en 4 s a 1080p y 30 fps, y tarda ~1:40
en renderizar con EEVEE en esta máquina. Las plantillas web (`plantilla-canvas`, `plantilla-svg` y
`plantilla-three`) corren en el navegador y usan lógica determinista basada en `(frameNumber, progress)`.

## Estructura

- `plantilla/escena.py`: punto de partida para Blender. `escena(s)` arma la escena y
  `configurar_render(s)` define el motor y la salida a MP4.
- `plantilla-canvas/escena.ts`: punto de partida para HTML5 Canvas 2D (`CONFIG` + `draw(ctx, frameNumber, progress)`).
- `plantilla-svg/escena.ts`: punto de partida para SVG vectorial (`CONFIG` + `draw(svg, frameNumber, progress)`).
- `plantilla-three/escena.ts`: punto de partida para Three.js WebGL (`CONFIG` + `setup()` + `draw()`).
- `colab.sh`: prepara un proyecto Blender (`escena.py` o `.blend`) para Google Colab empaquetando
  recursos, configurando PNG incremental (`use_overwrite=False`, `use_placeholder=True`) y generando
  `render_blender_colab.ipynb` con la versión exacta de Blender local.
- `motor-web/`: visor Vite (`visor.html` / `visor.ts`), orquestador Playwright + FFmpeg (`renderizar.ts`),
  preview (`preview.ts`) y validador multimodal (`validar.ts`).
- `modelos/`: biblioteca de personajes/modelos procedurales propios en Blender 5.x. Para crear
  modelos orgánicos de alta fidelidad (animales, humanos, criaturas) sigue la plantilla por capas
  anatómicas en `modelos/METODOLOGIA_MODELADO_ANATOMICO.md` (Esqueleto → Rig → Músculos → Cabeza/FACS
  → Piel/Skin-Slide → Mecánicas → Superficie). Todo modelo anatómico debe cumplir los gates
  bloqueantes de su harness (`--rom` con barridos close-up y reel MP4, `0 Dependency cycle detected`,
  `reporte_gate_X.json` con `"status": "PASS"`, regresión acumulada y aprobación humana explícita)
  antes de avanzar a la siguiente fase.
- `proyectos/<video>/`: un video. Sus recursos (audio, imágenes, `.blend`) van en la misma carpeta y
  se cargan con rutas relativas (`AQUI` en Blender; `new URL("./archivo", import.meta.url)` en web).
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
- En Blender 5 una acción no tiene `action.fcurves`: sus curvas están en
  `action.layers[].strips[].channelbags[].fcurves`.
- Un objeto importado de glTF viene con `rotation_mode = "QUATERNION"`, y `rotation_euler` no le
  hace nada (sin error). Fija `rotation_mode = "XYZ"` antes.
- `scene.frame_set(f)` reescribe todo lo animado con su valor en f. Si armas una pose, llamas a
  `frame_set()` para medir otra cosa y después la retocas, el retoque cae sobre la pose de otro
  cuadro (ver `aprendizajes/las-gatas-y-el-dragon/animar-poses-por-codigo.md`).
- Llamar a `arm.update_tag()` seguido de `bpy.context.view_layer.update()` sobre un objeto que ya
  tiene F-curves reevalua sus curvas en `scene.frame_current` y sobreescribe cambios sin clave en
  `location` / `rotation_euler`. Guarda y restaura `(location, rotation_euler)` alrededor de
  `update_tag()` (ver `aprendizajes/las-gatas-y-el-dragon/update-tag-sobreescribe-transforms-animados.md`).
- En `arm.data.bones[h]`, `.head` es relativo al hueso padre (no al armature); para leer posiciones
  de reposo en espacio del armature usa siempre `bone.head_local` (ver
  `aprendizajes/las-gatas-y-el-dragon/pisadas-bloqueadas-en-el-mundo-y-head-local.md`).
- En Blender 5.0 headless sin `libEGL.so.1`, tanto `BLENDER_EEVEE` como `BLENDER_WORKBENCH` fallan;
  además el compositor se apaga con `scene.render.use_compositing = False` (no `scene.use_compositing`).
  Para playblasts rápidos en CPU usa Cycles con `max_bounces = 0` y Matcap sobre `Emission` (ver
  `aprendizajes/las-gatas-y-el-dragon/playblast-headless-sin-libegl.md`).
- En Cycles sin OpenImageDenoise (como Blender 5.0.1 ARM64), activa `cycles.use_animated_seed = True`
  para que el ruido cambie entre cuadros; sobre PNGs ya renderizados con semilla fija, el filtro
  espacial de FFmpeg `removegrain=17,nlmeans=s=9:p=7:r=11` elimina puntos blancos y grano sin borrar
  el pelaje (ver `aprendizajes/las-gatas-y-el-dragon/denoiser-sin-oidn-y-semilla-animada-cycles.md`).
- En compilaciones ARM64 sin OIDN/OptiX, `scene.cycles.bl_rna.properties['denoiser'].enum_items`
  está vacío: asignar `scene.cycles.denoiser = 'OPTIX'` localmente falla. Además, en Blender 5.0.1
  sobre Google Colab T4 (2 vCPUs, driver 580), `denoiser = 'OPTIX'` falla al crear contexto
  (`Failed to create OptiX denoiser`) y `denoising_use_gpu` viene en `False` por defecto: usa
  backend `OPTIX` para trazado + `denoiser = 'OPENIMAGEDENOISE'` con `denoising_use_gpu = True`,
  `use_persistent_data = True`, `cycles_curves.shape = 'RIBBONS'` (`subdivisions = 1`),
  `obj.cycles.motion_steps = 1` (y `use_motion_blur = False` en `CURVES`), `debug_use_spatial_splits = False`
  y `adaptive_threshold = 0.02`. Antes de reanudar con `use_placeholder = True` y
  `use_overwrite = False`, borra los `.png` de `0 bytes` dejados por sesiones cortadas (ver
  `aprendizajes/las-gatas-y-el-dragon/optimizar-cycles-gpu-en-colab-t4.md` y
  `aprendizajes/las-gatas-y-el-dragon/render-en-google-colab-y-entornos.md`).
- Con `ik_stretch`, los hijos del último hueso de la cadena heredan su escala: ponles
  `bone.inherit_scale = "NONE"`. Además, aísla los pesos de la malla rígida hija (p. ej. cráneo y
  cuencas oculares en `head`) para que no hereden peso del último hueso estirado (`neck_07`), o la
  malla se inflará y despegará de ojos/dientes/cuernos (ver
  `aprendizajes/modelo-dragon/craneo-rigido-bajo-neck-stretch-y-ojos-salientes.md`).
- Los avisos "Dependency cycle detected" del log no son inocuos: un constraint que apunta a su propio
  hijo puede diverger y estirar la malla metros en algunos cuadros. Apágalo con `influence = 0` (ver
  `aprendizajes/las-gatas-y-el-dragon/ciclo-de-dependencia-que-diverge.md`).
- Animar `hide_render` con una clave en False vuelve visible lo que estaba oculto sin animación, como
  los cortadores de los booleanos. Sáltalos (ver
  `aprendizajes/las-gatas-y-el-dragon/clave-de-hide-render-muestra-lo-oculto.md`).
- `pose_bone.location` está en el espacio local del hueso. Para mover un hueso a un punto, asigna
  `pose_bone.matrix` (espacio del armature).
- En primeros planos con la cámara a menos de 10 cm, baja `camera.data.clip_start` (por defecto
  0,1 m): si no, corta la geometría cercana y se ve el interior del modelo como una mancha negra.
- Crear una capa en un BMesh (`bm.verts.layers.float.new(...)`) después de crear vértices invalida
  las referencias `BMVert` guardadas (`ReferenceError: BMesh data of type BMVert has been removed`).
  Crea las capas antes de construir.
- En Blender 5.x, `mesh.attributes.new()` y `vertex_groups.add()` pueden reasignar `CustomData` e
  invalidar referencias Python cacheadas a otros atributos (`sequence length mismatch` o lectura de
  valores erróneos). Crea todos los atributos primero y re-obtenlos por nombre antes de
  `foreach_set`, y copia con `foreach_get` a listas Python antes de mutar `vertex_groups` (ver
  `aprendizajes/modelo-dragon/customdata-invalidado-por-vertex-groups-y-atributos.md`).
- Para colgar un objeto de un hueso (`parent_type = "BONE"`) sin que salte, su
  `matrix_parent_inverse` es la inversa de la punta del hueso en reposo:
  `arm.matrix_world @ hueso.matrix_local @ Matrix.Translation((0, hueso.length, 0))`.
- Los ejes locales de un objeto importado no tienen por qué seguir al modelo: el globo ocular del gato
  mira a +z local. No supongas ejes en un shader; calcula la dirección en Python y pásala como valor.
- En EEVEE, las luces de área solo emiten hacia su frente, y `light.volume_factor = 0` evita que una
  luz de relleno ilumine la niebla volumétrica.
- Para revisar un frame sin abrir Blender:
  `flatpak run --command=ffmpeg org.blender.Blender -ss 2 -i proyectos/x/render/video.mp4 -frames:v 1 proyectos/x/render/frame.png`

## Reglas del motor web (Canvas / SVG / Three.js)

- **Determinismo puro:** `draw(target, frameNumber, progress)` nunca debe depender de `Date.now()`,
  `performance.now()`, `Math.random()` sin semilla ni estado mutado acumulado entre cuadros: al
  saltar a `--cuadro 60` directo o retroceder en el scrubber debe producir exactamente el mismo PNG.
- **Convención de cuadro y progreso:** `frameNumber` va de `0` a `fps * segundos - 1`, y `progress`
  va de `0` a `1` inclusive (`frameNumber / (totalFrames - 1)`).
- **Limpia el lienzo en cada cuadro:** en Canvas 2D limpia o repinta el fondo en cada llamada a `draw()`;
  en SVG reemplaza o actualiza los nodos (`svg.replaceChildren()`).
- **WebGL / Three.js:** el visor crea el `WebGLRenderer` con `preserveDrawingBuffer: true` y
  `pixelRatio = 1` para que Playwright capture exactamente `ancho × alto` píxeles sin perder el buffer.
- **Recursos 404 rompen el render:** `renderizar.ts` falla ante respuestas HTTP >= 400 o errores de
  consola para evitar videos con fuentes o imágenes faltantes.
- **Canvas 2D complejo: dibuja en un lienzo de CPU.** El render corre sin GPU y Chrome rasteriza el
  canvas acelerado con SwiftShader al capturar: segundos por cuadro. Pinta en un lienzo propio con
  `getContext("2d", { willReadFrequently: true })` y cópialo al del visor con un `drawImage` (ver
  `aprendizajes/loxosceles-laeta-claude/canvas-lento-en-chrome-sin-gpu.md`).
- **Música sincronizada:** `CONFIG.audio` (ruta relativa al proyecto) se mezcla al compilar el video. Para
  que caiga en los cortes, genera el WAV con un script que importe los planos de `escena.js` (ver
  `aprendizajes/loxosceles-laeta-claude/musica-sincronizada-con-el-montaje.md`).
