# Optimizar Cycles GPU en Google Colab T4 (2 vCPUs): Persistent Data, OIDN en GPU, pelo y Motion Blur

**Contexto:** al renderizar `proyectos/las-gatas-y-el-dragon` (Escena 1, 1080p, 32 muestras, 48.000
hebras de Hair Curves por gata) en Google Colab con **NVIDIA Tesla T4 (15 GB VRAM)** y solo
**2 vCPUs**, la primera corrida tardaba **`63,14 s/cuadro`** (`57,0 f/h`, ~7,2 h) aunque el trazado
de rayos OptiX en GPU solo consumía **~16 s/cuadro**. Al aplicar estas optimizaciones bajó a
**`17,38 s/cuadro`** (**`207,2 f/h`**, **3,63× más rápido**, ~1 h 55 min para toda la Escena 1 en
1080p Full HD).

**Causa:**
1. **Denoiser corriendo en CPU:** en Blender 5.0.1 sobre Colab T4 (`driver 580`),
   `scene.cycles.denoising_use_gpu` viene en **`False`** por defecto (OIDN corre en los 2 vCPUs,
   agregando ~15–25 s por cuadro en 1080p). Además, `bl_rna.properties['denoiser'].enum_items`
   devuelve `[]` por ser dinámico, y forzar `scene.cycles.denoiser = 'OPTIX'` en el contenedor T4
   de Colab falla al inicializar el contexto (`ERROR Failed to create OptiX denoiser`). En cambio,
   **`scene.cycles.denoiser = 'OPENIMAGEDENOISE'` con `scene.cycles.denoising_use_gpu = True`**
   corre 100 % en la GPU T4 sin errores y preserva mejor el detalle del pelaje.
2. **Sin Persistent Data:** con `scene.render.use_persistent_data = False`, los 2 vCPUs vuelven a
   sincronizar mallas estáticas, texturas 2K y el árbol BVH desde `Mem: 1M` hasta `2158M` en cada
   fotograma y los reenvían por PCIe a la T4 (que tiene 15 GB de VRAM de sobra).
3. **Curvas de pelo + Motion Blur en CPU:** evaluar miles de `CURVES` con `cycles_curves.subdivisions = 2`
   y *motion blur* de deformación multiplica la triangulación en CPU en cada fotograma.
4. **BVH y muestreo:** `debug_use_spatial_splits` sobrecarga la construcción dinámica del BVH en CPU,
   y `adaptive_threshold = 0.02` evita malgastar muestras en zonas lisas (muros/fondo).

**Cómo aplicarlo:**
Inyectar en el script de arranque dentro de Colab (ya integrado en `colab.sh` y en
`render_blender_colab.ipynb`):

```python
import bpy

s = bpy.context.scene
s.render.use_persistent_data = True

# Curvas / Hair Curves rápidas para OptiX (Rounded Ribbons + 1 subdivisión)
if hasattr(s.render, "hair_type"):
    s.render.hair_type = "STRAND"
if hasattr(s.render, "hair_subdiv"):
    s.render.hair_subdiv = 1
if hasattr(s, "cycles_curves"):
    s.cycles_curves.shape = "RIBBONS"
    s.cycles_curves.subdivisions = 1

# Motion Blur: en Blender 5.x el atributo por objeto es obj.cycles.motion_steps (no obj.motion_blur_steps)
for obj in bpy.data.objects:
    if obj.type == "CURVES":
        obj.cycles.use_motion_blur = False
        obj.cycles.use_deform_motion = False
        obj.cycles.motion_steps = 1
    elif obj.type == "MESH":
        obj.cycles.motion_steps = 1

# Cycles GPU: trazado OPTIX (respaldo CUDA) + OIDN en GPU + Adaptive Sampling
s.cycles.device = "GPU"
s.cycles.use_denoising = True
s.cycles.denoiser = "OPENIMAGEDENOISE"  # En Colab T4 driver 580, 'OPTIX' denoiser falla; OIDN en GPU no
if hasattr(s.cycles, "denoising_use_gpu"):
    s.cycles.denoising_use_gpu = True
if hasattr(s.cycles, "denoising_input_passes"):
    s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
if hasattr(s.cycles, "debug_use_spatial_splits"):
    s.cycles.debug_use_spatial_splits = False
if hasattr(s.cycles, "use_bvh_embree"):
    s.cycles.use_bvh_embree = True
s.cycles.use_adaptive_sampling = True
s.cycles.adaptive_threshold = 0.02
```

> **Nota para máquinas con OptiX Denoiser funcional (fuera de Colab):** en una estación NVIDIA con
> librería OptiX completa donde `denoiser = 'OPTIX'` inicialice sin error, puede usarse `OPTIX`
> (< 0,5 s en Tensor Cores); en Colab T4/L4 + Blender 5.0.1 usa siempre `OPENIMAGEDENOISE` con
> `denoising_use_gpu = True`.

## Ajuste fino para NVIDIA L4 (24 GB VRAM Ada Lovelace + 12 vCPUs + 52 GB RAM)

Al pasar de **T4 (2 vCPUs)** a **L4 (12 vCPUs + RT Cores de 3.ª gen)**, el cuello de botella de CPU
desaparece y conviene subir la calidad visual (curvas más suaves, *motion blur* real en pelo y
umbral de ruido más estricto) con un costo marginal de solo **+1,3 s/cuadro**:

| Perfil en Colab (1080p, 32 muestras, 48k pelo) | Ajustes clave | Velocidad medida | Costo/h | Costo Escena 1 (420 f) |
|---|---|---|---|---|
| **T4 sin optimizar** (2 vCPUs) | OIDN en CPU, sin Persistent Data | `63,14 s/f` (`57 f/h`) | `1,32 u/h` | `~9,50 u` |
| **T4 optimizada** (2 vCPUs) | OIDN GPU, Persistent, `RIBBONS/1`, `adaptive=0.02`, `motion_steps=1`, pelo blur OFF | `18,01 s/f` (`200 f/h`) | `1,32 u/h` | `~2,77 u` (`0,0066 u/f`) |
| **L4 Rápido** (12 vCPUs) | Mismos ajustes que T4 optimizada | **`6,30 s/f`** (`571 f/h`) | `2,73 u/h` | **`~2,01 u`** (`0,0048 u/f`) |
| **L4 Alta Calidad** (12 vCPUs) | OIDN GPU, Persistent, `RIBBONS/2`, `hair_subdiv=2`, `adaptive=0.01`, `motion_steps=2` (pelo blur ON) | **`7,62 s/f`** (`473 f/h`) | `2,73 u/h` | **`~2,43 u`** (`0,0058 u/f`) |

**Regla automática aplicada en `colab.sh`:** si el runtime tiene `os.cpu_count() >= 8` (L4 / A100),
activa automáticamente el perfil **Alta Calidad** (`subdivisions=2`, `adaptive_threshold=0.01`,
`motion_steps=2`, *motion blur* en pelo activado); si tiene `< 8` vCPUs (T4), activa el perfil
ligero de CPU (`subdivisions=1`, `adaptive_threshold=0.02`, `motion_steps=1`, pelo blur desactivado).
