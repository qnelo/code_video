# Las gatas y el dragón

Cortometraje 3D realista generado 100 % por código en **Blender 5.x** (**1920×1080**, **30 fps**, **80 s / 2.400 cuadros**), con modelos procedurales propios, animación por Python y banda sonora orquestal sintetizada por código.

> Dos gatas domésticas, **Negra** y **Café** (atigrada, tuerta), duermen la siesta en un departamento pequeño. Un dragón chino enorme mete la cabeza por la puerta: ellas huyen al baño, se dan ánimo con un marcaje de olor, salen a enfrentarlo, lo hacen estornudar y retroceder, cierran la puerta juntas y reciben al dueño poniendo cara de inocentes.

---

## Estructura de las 8 escenas

Todas las escenas viven en [escena.py](escena.py) con cámaras por plano y cortes por marcador. El guion plano a plano está en [guion.md](guion.md).

| Escena | Nombre | Tiempo | Cuadros | Total f | Motion Blur | Resumen |
|---:|---|---:|---:|---:|---|---|
| **1** | **Siesta** | 0:00–0:14 | `1–420` | 420 | Sí | Departamento al sol, gatas dormidas, portazo, resplandor naranja y susto. |
| **2** | **Huida** | 0:14–0:22 | `421–660` | 240 | Sí | El dragón entra con humo en narinas, busca sobre la nuca; las gatas huyen al baño. |
| **3** | **Ánimo** | 0:22–0:32 | `661–960` | 300 | **No** | Escondidas tras el inodoro, Negra marca a Café (frente → oreja → cuello) y levantan la cola. |
| **4** | **Pelea** | 0:32–0:50 | `961–1500` | 540 | Sí | Saltos, zarpazos al hocico, parpadeo del dragón, estornudo cómico de humo y retirada. |
| **5** | **La puerta** | 0:50–0:58 | `1501–1740` | 240 | Sí | La cabeza sale; las dos empujan la puerta en dos patas hasta cerrarla con un clic. |
| **6** | **Espera** | 0:58–1:05 | `1741–1950` | 210 | **No** | Time-lapse: la luz del sol recorre el living de tarde naranja a azul nocturno. |
| **7** | **El regreso** | 1:05–1:15 | `1951–2250` | 300 | Sí | Suenan llaves, entran piernas/zapatos del dueño, frote circular, caricia y marca de quemadura. |
| **8** | **Créditos** | 1:15–1:20 | `2251–2400` | 150 | **No** | Créditos y atribución de recursos CC0 (ver [CREDITOS.md](CREDITOS.md)). |

> **Regla importante:** las escenas **3, 6 y 8** llevan `use_motion_blur = False` (cortes cerrados, time-lapse y créditos). Al renderizar por escena en local o en Colab, el pipeline respeta esta regla automáticamente.

---

## Arquitectura del proyecto

- **[escena.py](escena.py)**: construye el departamento (living, pasillo, baño con inodoro procedural, mobiliario Poly Haven CC0), instancia personajes, hornea animaciones de las 8 escenas, cámaras, iluminación, volúmenes y composición.
- **[dragon.py](dragon.py)**: integra el Dragón Chino propio de [modelos/dragon/](../../modelos/dragon/) (`preset OBSIDIANA_BRASA`) con IK de cuello (`neck_stretch`, cráneo rígido), melena de *Hair Curves*, parpadeo con membrana nictitante y resoplido/estornudo volumétrico.
- **[modelos/gato/](../../modelos/gato/)**: genera a **Negra** (`NEGRA`) y **Café** (`CAFE`, torbie tuerta `tuerta_R`) con 48.000 hebras de *Hair Curves* en 1080p (`36.000` en 720p, `64` en playblast), rig biomecánico sin ciclos de dependencia, garras retráctiles y cola erizable.
- **[dueno.py](dueno.py)**: recorta, viste y arma por código las piernas y mano del dueño a partir de *Human Base Meshes* (CC0).
- **[musica.py](musica.py)**: compone la banda sonora orquestal original (`render/musica.wav`) usando `libfluidsynth` y el banco `recursos/musica/GeneralUser-GS.sf2`, leyendo los cuadros exactos de acción desde `escena.py`.
- **[unir.sh](unir.sh)**: concatena `render/escena-*.mp4` sin recodificar y mezcla `render/musica.wav` normalizada a `-16 LUFS` en `render/video.mp4`.
- **Scripts de iteración rápida:** `probar_gata.py`, `probar_dragon.py`, `probar_dueno.py`, `inspeccionar.py`.

---

## Cómo renderizar según la máquina

### 1. Previsualización rápida (`--playblast`, por defecto en local)
```sh
# Playblast rápido 640x360 Matcap (0 rebotes, sin pelo ni volúmenes, con estampa de cuadro/cámara)
./render.sh proyectos/las-gatas-y-el-dragon --escena 2 --playblast

# Cuadros sueltos en borrador para revisar encuadres o poses
./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,480,1040 --rapido
```

### 2. Google Colab — NVIDIA L4 (recomendado para 1080p Full HD final)
```sh
# Preparar .blend empaquetado (114 MB), generar notebook y subir a Google Drive
./colab.sh proyectos/las-gatas-y-el-dragon --subir

# Consultar avance y velocidad real en Drive
./colab.sh proyectos/las-gatas-y-el-dragon --estado

# Playblast rápido en Colab (640x360 Matcap)
./colab.sh proyectos/las-gatas-y-el-dragon --playblast --subir
```
- **Perfil L4 Alta Calidad (automático en `colab.sh` con `>= 8` vCPUs):** `OPTIX` + `OPENIMAGEDENOISE` en GPU (`denoising_use_gpu = True`), `use_persistent_data = True`, `RIBBONS/2`, `hair_subdiv = 2`, `adaptive_threshold = 0.01`, `obj.cycles.motion_steps = 2`.
- **Respaldo T4 (`< 8` vCPUs):** `RIBBONS/1`, `adaptive_threshold = 0.02`, `motion_steps = 1`, *motion blur* desactivado en `CURVES`.
- **Orquestación autónoma sin navegador:** desde la Orange Pi con `google-colab-cli` (`colab --auth=oauth2 new -s <nombre> --gpu L4`), ver guía completa en [render-en-google-colab-y-entornos.md](../../aprendizajes/las-gatas-y-el-dragon/render-en-google-colab-y-entornos.md).

### 3. Máquina Pop!_OS (`ssh pop-os`, EEVEE 720p rápido sin costo)
```sh
ssh pop-os 'cd /home/qnelo/develop/personal/videos-por-codigo && ./render.sh proyectos/las-gatas-y-el-dragon --escena 1 --720p --por-cuadros'
```

### 4. Orange Pi 5 local (Cycles CPU 720p)
```sh
./render.sh proyectos/las-gatas-y-el-dragon --escena 1 --720p --por-cuadros
# Sin OIDN en ARM64, limpia grano/puntos blancos post-render con FFmpeg:
# removegrain=17,nlmeans=s=9:p=7:r=11
```

---

## Benchmarks medidos en Escena 1 (420 cuadros)

| Entorno | Motor / Resolución | Velocidad | Total Escena 1 | Proyección corto (2.400 f) | Costo estimado (corto) |
|---|---|---|---|---|---|
| **Colab NVIDIA L4 (Rápido)** | Cycles OPTIX + OIDN GPU · **1080p** | **6,30 s/f** | ~44 min | ~4 h 12 min | ~`11,5 u` |
| **Colab NVIDIA L4 (Alta Calidad)** | Cycles OPTIX + OIDN GPU · **1080p**, `subdiv=2`, `adaptive=0.01` | **7,10–7,27 s/f** | **~50 min** | **~4 h 45 min** | **~`13,0 u`** |
| **Pop!_OS (Ryzen 9 + 780M)** | EEVEE · 720p | **7,94 s/f** | **55,4 min** | ~5 h 18 min | `$0` |
| **Colab NVIDIA T4 (optimizada)** | Cycles OPTIX + OIDN GPU · **1080p**, `subdiv=1` | **18,01 s/f** | ~2 h 06 min | ~12 h 00 min | ~`15,8 u` |
| **Orange Pi 5 (ARM64 CPU)** | Cycles CPU · 720p, sin denoiser | **109,6 s/f** | **~12 h 47 min** | ~73 h | `$0` |

## Aprendizajes asociados

Todos los hallazgos técnicos de este cortometraje (pelo, rigs, ciclos de dependencia, denoiser ARM64, playblast sin EGL, optimización Cycles en Colab T4/L4) están documentados en [aprendizajes/las-gatas-y-el-dragon/](../../aprendizajes/las-gatas-y-el-dragon/).
