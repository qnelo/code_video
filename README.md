# Videos por código

Repositorio de videos y cortometrajes generados **100 % por código**, usando dos motores:

1. **Blender 5.x (Python 3D en `escena.py`)** — modelado procedural, rigging, animación, iluminación, *Hair Curves*, música orquestal por código y render en **Orange Pi 5**, **Pop!_OS** o **Google Colab (GPU NVIDIA L4 / T4)**.
2. **Motor web (`escena.ts` / `escena.js`)** — **Bun + Vite + HTML5 Canvas 2D / SVG / Three.js + Playwright + FFmpeg**, determinista cuadro a cuadro y con vista previa interactiva.

> La guía operativa para personas y agentes (Antigravity `agy` y Claude Code) vive en [AGENTS.md](AGENTS.md) (`CLAUDE.md` es un enlace simbólico a `AGENTS.md`).

---

## Proyectos del repositorio

| Proyecto | Motor | Formato | Descripción |
|---|---|---|---|
| **[proyectos/las-gatas-y-el-dragon/](proyectos/las-gatas-y-el-dragon/README.md)** | Blender 5.x (`escena.py`) | 1920×1080 · 30 fps · 80 s (2.400 f) | Cortometraje 3D realista en 8 escenas: dos gatas domésticas (*Negra* y *Café* tuerta) enfrentan a un dragón chino enorme que asoma por la puerta de su departamento. Usa modelos procedurales propios (`modelos/gato`, `modelos/dragon`), dueño CC0 y banda sonora orquestal generada por código (`musica.py`). |
| **[proyectos/loxosceles-laeta/](proyectos/loxosceles-laeta/escena.js)** | Web Canvas 2D | 1920×1080 · 60 fps · 36 s | Infografía científica animada de *Loxosceles laeta* (araña de rincón chilena) en HTML5 Canvas 2D puro con rigor anatómico e IK 2D en patas. |
| **[proyectos/loxosceles-laeta-claude/](proyectos/loxosceles-laeta-claude/escena.js)** | Web Canvas 2D + audio | 1920×1080 · 60 fps · 40 s | Lámina científica animada en 4 fases (eclosión, hábitat lucífugo, tela en hamaca y caza) con música procedural sincronizada al montaje (`musica.ts` → `musica.wav`). |

### Modelos 3D reutilizables y plantillas

- **[modelos/gato/](modelos/gato/)**: modelo procedural genérico de gato doméstico con rig biomecánico, *Hair Curves* en atlas UV disjunto, bigotes, párpados reales, garras retráctiles, cola erizable y presets (`NEGRA`, `CAFE` torbie tuerta).
- **[modelos/dragon/](modelos/dragon/)**: modelo procedural de Dragón Chino (*Lóng* / 龍) con escamas imbricadas direccionales, placas 3D, cráneo rígido bajo `neck_stretch`, melena de *Hair Curves*, humo/brasas volumétricas y preset `OBSIDIANA_BRASA`.
- **Plantillas listas para copiar:** `plantilla/` (Blender 3D), `plantilla-canvas/` (Canvas 2D), `plantilla-svg/` (SVG) y `plantilla-three/` (Three.js WebGL).

---

## Inicio rápido

```sh
# Video 3D con Blender (por defecto para previsualizar usa --playblast)
cp -r plantilla proyectos/mi-video-3d
./render.sh proyectos/mi-video-3d --cuadro 30,90        # cuadros sueltos PNG
./render.sh proyectos/mi-video-3d --playblast           # vista previa rápida Matcap
./render.sh proyectos/mi-video-3d                       # -> render/video.mp4

# Video web (Canvas 2D, SVG o Three.js)
cp -r plantilla-canvas proyectos/mi-video-web           # o plantilla-svg / plantilla-three
./preview.sh proyectos/mi-video-web                     # vista previa interactiva con scrubber
./render.sh proyectos/mi-video-web --cuadro 0,60        # cuadros PNG con Playwright
./render.sh proyectos/mi-video-web                      # -> render/video.mp4

# Herramientas de inspección
./hoja.sh render/hoja.png render/cuadro-*.png           # hoja de contacto
./validar.sh proyectos/mi-video --objetivo "..."        # validación visual multimodal
```

---

## Flujo de trabajo para proyectos Blender con Google Colab

Los proyectos Blender del repo se desarrollan por código (`escena.py`), se iteran localmente con cuadros sueltos o `--playblast` y se renderizan en calidad final (1080p Full HD, Cycles OPTIX + OpenImageDenoise GPU) en **Google Colab** usando **Google Drive** como almacenamiento persistente e incremental.

### Arquitectura del pipeline (`colab.sh` + `rclone` + `google-colab-cli`)

1. **Preparación local autocontenida (`./colab.sh`):**
   - Detecta automáticamente la versión exacta de Blender instalada en la máquina (`5.0.1`).
   - Construye la escena desde `escena.py` (o abre un `.blend` existente), empaqueta todas las texturas/HDRI (`bpy.ops.file.pack_all()`), configura salida **PNG incremental** (`media_type='IMAGE'`, `file_format='PNG'`, `use_overwrite=False`, `use_placeholder=True`) y guarda comprimido `render/<proyecto>_colab.blend`.
   - Genera `render_blender_colab.ipynb` (3 celdas: montaje Drive + GPU, descarga exacta de Blender `linux-x64` en SSD local `/content/`, y render reanudable con limpieza de placeholders `0 bytes` + compilación automática a `.mp4`).
2. **Subida y monitoreo con `rclone` (`gdrive:`):**
   ```sh
   ./colab.sh proyectos/las-gatas-y-el-dragon --subir   # exporta, sube a Drive y da enlace 1-clic a Colab
   ./colab.sh proyectos/las-gatas-y-el-dragon --estado  # cuenta PNGs en Drive y calcula s/cuadro
   ```
3. **Orquestación 100 % autónoma desde terminal con `google-colab-cli` (sin abrir navegador):**
   - Instalado en la Orange Pi con `uv tool install --with keyrings.alt google-colab-cli` (llavero headless `PlaintextKeyring`).
   - Permite provisionar la GPU (`colab --auth=oauth2 new -s <sesion> --gpu L4`), instalar Blender 5.0.1 en `/content/`, bajar el `.blend` desde `gdrive:` en segundos, correr Blender en segundo plano sincronizando cada PNG completado (`> 0 bytes`) a Google Drive cada 20–30 s, compilar el `.mp4`, descargarlo a `render/` y apagar la VM (`colab --auth=oauth2 stop -s <sesion>`) para no consumir saldo ocioso.
4. **Tolerancia real a desconexiones:**
   - Antes de reanudar cualquier sesión, se borran los `.png` de **`0 bytes`** dejados por cortes previos para que `use_overwrite=False` nunca salte un fotograma a medio renderizar.

### Playblast rápido en Google Colab

Si quieres previsualizar una animación larga (por ejemplo los 2.400 cuadros completos) antes de lanzar el render PBR completo:

- **Opción A (exportar `.blend` liviano en modo playblast):**
  ```sh
  ./colab.sh proyectos/las-gatas-y-el-dragon --playblast --subir
  ```
  Genera `render/las_gatas_y_el_dragon_playblast_colab.blend` (640×360, sin pelo/luces/volúmenes, Matcap sobre `Emission`, 0 rebotes, 2 muestras, estampa de cuadro y cámara).
- **Opción B (al vuelo sobre el `.blend` final ya subido en Drive):**
  En la Celda 3 de `render_blender_colab.ipynb` (o en el runner CLI pasando `COLAB_PLAYBLAST=1`), cambia `PLAYBLAST = True`. El script convierte la escena en memoria a **Matcap `Emission` 640×360** (`max_bounces = 0`, `samples = 2`, sin pelo, luces, DoF ni volúmenes, con estampa de cuadro y cámara). En GPU **T4/L4** corre en fracciones de segundo por cuadro (~8–15 min para 2.400 cuadros, < `0,5 u`).

---

## Configuraciones y optimizaciones por máquina (Blender 5.x)

### Comparativa real medida (`las-gatas-y-el-dragon`, Escena 1 = 420 cuadros)

| Entorno / Perfil | Hardware | Motor y calidad | Velocidad real | Cuadros/h | Escena 1 (420 f) | Costo Colab |
|---|---|---|---|---|---|---|
| **Colab `L4` Rápido** | NVIDIA L4 24 GB + 12 vCPUs + 52 GB RAM | Cycles OPTIX + OIDN GPU · **1080p**, `RIBBONS/1`, `adaptive=0.02`, `steps=1` | **6,30 s/f** | **571** | ~44 min | **~`2,01 u`** (`2,73 u/h`) |
| **Colab `L4` Alta Calidad** *(recomendado)* | NVIDIA L4 24 GB + 12 vCPUs + 52 GB RAM | Cycles OPTIX + OIDN GPU · **1080p**, `RIBBONS/2`, `adaptive=0.01`, `steps=2` + blur pelo | **7,10–7,27 s/f** | **~507** | **~50 min** | **~`2,28 u`** (`2,73 u/h`) |
| **Pop!_OS** (`ssh pop-os`) | AMD Ryzen 9 8945HS (16 hilos) + Radeon 780M | **EEVEE** · 720p, 24 muestras, 36k pelo | **7,94 s/f** | **453** | **55,4 min** | `$0` |
| **Colab `T4` optimizada** | NVIDIA T4 15 GB + 2 vCPUs + 12,7 GB RAM | Cycles OPTIX + OIDN GPU · **1080p**, `RIBBONS/1`, `adaptive=0.02`, `steps=1` | **18,01 s/f** | **200** | ~2 h 06 min | **~`2,77 u`** (`1,32 u/h`) |
| **Colab `T4` sin optimizar** | NVIDIA T4 15 GB + 2 vCPUs | Cycles OPTIX + OIDN **CPU** · 1080p, sin Persistent Data | 63,14 s/f | 57 | ~7 h 22 min | ~`9,73 u` |
| **Orange Pi 5** (local) | Rockchip RK3588 ARM64 (4×A76 + 4×A55) | Cycles CPU · 720p, 24 muestras, sin denoiser | **109,6 s/f** | **33** | **~12 h 47 min** | `$0` |

### 1. Google Colab — NVIDIA L4 (GPU recomendada de la cuenta)
- **Por qué `L4`:** es la GPU más potente asignable en la cuenta (`H100` rechazada por plan; `G4` y `A100` sin asignación). Además, al tener **RT Cores Ada Lovelace de 3.ª gen** y **12 vCPUs**, es **3× más rápida y hasta 31 % más barata por cuadro** que la `T4` (`0,0048–0,0054 u/f` vs. `0,0066 u/f`).
- **Ajustes óptimos (`colab.sh` los activa automáticamente si `os.cpu_count() >= 8`):**
  - `scene.render.use_persistent_data = True` (cachea mallas estáticas, texturas 2K y BVH en los 24 GB de VRAM).
  - Backend `OPTIX` para ray tracing + `scene.cycles.denoiser = 'OPENIMAGEDENOISE'` con **`scene.cycles.denoising_use_gpu = True`** y `denoising_input_passes = 'RGB_ALBEDO_NORMAL'` *(nota crítica: en Colab driver 580 + Blender 5.0, `denoiser = 'OPTIX'` falla al inicializar contexto; OIDN en GPU no falla y conserva mejor el pelo)*.
  - `scene.cycles.use_adaptive_sampling = True`, `adaptive_threshold = 0.01`.
  - `scene.render.hair_type = 'STRAND'`, `hair_subdiv = 2`, `cycles_curves.shape = 'RIBBONS'`, `cycles_curves.subdivisions = 2`.
  - `obj.cycles.use_motion_blur = True`, `obj.cycles.use_deform_motion = True`, `obj.cycles.motion_steps = 2` (en `MESH` y `CURVES`; apagar `scene.render.use_motion_blur` en escenas con cortes de cámara/créditos).
  - `scene.cycles.debug_use_spatial_splits = False` y `scene.cycles.use_bvh_embree = True`.

### 2. Google Colab — NVIDIA T4 (respaldo si L4 no tiene cupo)
- **Cuello de botella:** solo **2 vCPUs**. Sin optimizar, 47 s de cada 63 s se pierden sincronizando pelo y aplicando OIDN en CPU.
- **Ajustes óptimos (`colab.sh` los activa automáticamente si `os.cpu_count() < 8`):**
  - `scene.render.use_persistent_data = True`.
  - `OPTIX` ray tracing + `OPENIMAGEDENOISE` con **`denoising_use_gpu = True`** (por defecto viene en `False`).
  - `cycles_curves.shape = 'RIBBONS'`, `subdivisions = 1`, `hair_subdiv = 1`.
  - En objetos `CURVES`: `obj.cycles.use_motion_blur = False`, `obj.cycles.use_deform_motion = False`, `motion_steps = 1`; en `MESH`: `motion_steps = 1`.
  - `adaptive_threshold = 0.02`, `debug_use_spatial_splits = False`.
  - Reduce el tiempo de **`63,14 s/f` → `18,01 s/f`** (**3,5× más rápido**).

### 3. Google Colab — `A100` / `H100` / `G4`
- En la cuenta actual, `H100` está rechazada por entitlement y `G4`/`A100` suelen agotar timeout sin asignación. Además, `A100` y `H100` son GPUs de cómputo **sin RT Cores** y cuestan ~4–5× más `u/h` que la `L4`: para ray tracing de Blender Cycles, **`L4` ofrece la mejor relación velocidad/costo** (y `G4` Blackwell solo convendría si tuviera RT Cores asignables y precio competitivo).

### 4. Máquina Pop!_OS (`ssh pop-os` → `qnelo@100.68.85.86`)
- **Hardware:** AMD Ryzen 9 8945HS (16 hilos) + iGPU Radeon 780M (Phoenix3 / RDNA 3 `gfx1103`). Repo: `/home/qnelo/develop/personal/videos-por-codigo`.
- **Ruta óptima 1 — EEVEE GPU nativo (mejor para iteración rápida y 720p/1080p a costo `$0`):**
  - `taa_render_samples = 24–32`, `volumetric_tile_size = "8"` (`volumetric_samples = 32`), `use_persistent_data = True`.
  - Limitar resolución de mapas de sombra (`1024–2048 px`) y controlar densidad de pelo (`250` hijas / `render_step = 2` o `36k` Hair Curves en 720p), porque la regeneración del pelo recae en los 16 hilos de CPU.
  - Mantener `mesa` / `mesa-vulkan-drivers` (RADV) actualizados; en Blender 5.x probar el backend Vulkan si hay pausas de compilación de shaders.
- **Ruta óptima 2 — Cycles GPU por HIP en Radeon 780M (`gfx1103`):**
  - El contenedor Flatpak bloquea nodos DRI/ROCm: para usar Cycles HIP hay que ejecutar el **tarball oficial de `blender.org`**, instalar `rocm-hip-runtime` / `libamdhip64`, añadir el usuario a `render,video`, asignar **UMA Frame Buffer >= 4–8 GB** en BIOS y exportar:
    ```sh
    export HSA_OVERRIDE_GFX_VERSION=11.0.0
    ```
  - Vigilar temperatura/throttling (CPU y 780M comparten TDP); si renderizas en Cycles HIP, desactiva la CPU en el dispositivo híbrido o limita hilos para evitar throttling.

### 5. Orange Pi 5 (esta placa local Linux ARM64)
- **Hardware:** Rockchip RK3588 (4× Cortex-A76 + 4× Cortex-A55), sin GPU para Cycles ni `libEGL.so.1` (EEVEE y Workbench fallan headless) y compilación ARM64 sin OpenImageDenoise.
- **Uso recomendado:**
  - **Por defecto:** `--playblast` (Cycles CPU `max_bounces = 0` + Matcap `Emission`, ~55× más rápido), cuadros sueltos `--cuadro`, preparación/empaquetado de `.blend` (`./colab.sh`) y orquestación remota de Colab y Pop!_OS.
- **Optimizaciones si renderizas Cycles CPU en la Orange Pi:**
  - Activar **`scene.render.use_persistent_data = True`** (evita reconstruir el BVH en RAM en cada cuadro).
  - `cycles_curves.shape = 'RIBBONS'`, `subdivisions = 1`, `debug_use_spatial_splits = False`, `caustics_reflective = False`, `caustics_refractive = False`.
  - `max_bounces = 4` (`diffuse=2`, `glossy=2`, `volume=0`), `adaptive_threshold = 0.03–0.05`, `--720p`, `24` muestras y **`use_animated_seed = True`**.
  - **Arquitectura `big.LITTLE`:** en escenas donde los 4 núcleos lentos A55 retrasan el cierre de los últimos bloques, probar `taskset -c 4-7` (solo los 4 núcleos grandes Cortex-A76) y comparar tiempos con los 8 núcleos.
  - **Limpieza de ruido post-render (sin OIDN):** pasar los PNG/MP4 por FFmpeg `removegrain=17,nlmeans=s=9:p=7:r=11`.

---

## Estructura del repositorio

- `AGENTS.md` (y enlace simbólico `CLAUDE.md`): reglas, trampas de la API de Blender 5.x, motor web y flujo de entornos.
- `render.sh` / `preview.sh` / `hoja.sh` / `validar.sh`: pipeline local Blender y motor web.
- `colab.sh`: empaquetador, generador de notebook (con perfil adaptativo L4/T4 y `--playblast`), subida a `gdrive:` (`--subir`) y monitor de avance (`--estado`).
- `proyectos/`: carpetas de cada video (`render/` queda fuera de git).
- `modelos/`: rigs y generadores procedurales reutilizables (`gato`, `dragon`).
- `aprendizajes/`: base de conocimiento por proyecto (un archivo Markdown por hallazgo técnico).
