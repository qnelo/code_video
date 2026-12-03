#!/usr/bin/env bash
# Prepara un proyecto Blender (carpeta con escena.py o archivo .blend) para renderizar en Google Colab
# con GPU NVIDIA T4 y Google Drive persistente (PNG incremental y tolerante a desconexiones).
#
# Uso:
#   ./colab.sh proyectos/las-gatas-y-el-dragon [--720p] [--playblast] [--muestras 32] [--escena N] [--motor cycles|eevee] [--subir]
#   ./colab.sh proyectos/las-gatas-y-el-dragon --estado [--drive-dir RUTA]
#   ./colab.sh ruta/a/mi_escena.blend [--playblast] [--motor cycles|eevee] [--muestras 64] [--subir]
set -euo pipefail

OBJETIVO="${1:-}"
if [[ -z "$OBJETIVO" ]]; then
  echo "uso: $0 <carpeta-proyecto | archivo.blend> [--720p] [--playblast] [--muestras N] [--escena N] [--motor cycles|eevee] [--drive-dir RUTA] [--subir | --estado]" >&2
  exit 1
fi
shift

RAIZ="$(dirname "$(realpath "$0")")"
OBJETIVO_ABS="$(realpath "$OBJETIVO")"

# Parsear flags opcionales
HD720="0"
PLAYBLAST="0"
MUESTRAS=""
ESCENA_NUM=""
MOTOR="cycles"
DRIVE_DIR=""
SUBIR="0"
SOLO_ESTADO="0"
RCLONE_REMOTE="${RCLONE_REMOTE:-gdrive}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --720p) HD720="1"; shift ;;
    --playblast) PLAYBLAST="1"; shift ;;
    --muestras) MUESTRAS="${2:?falta valor para --muestras}"; shift 2 ;;
    --escena) ESCENA_NUM="${2:?falta valor para --escena}"; shift 2 ;;
    --motor) MOTOR="${2:?falta valor para --motor}"; shift 2 ;;
    --drive-dir) DRIVE_DIR="${2:?falta valor para --drive-dir}"; shift 2 ;;
    --subir) SUBIR="1"; shift ;;
    --estado) SOLO_ESTADO="1"; shift ;;
    *) echo "argumento desconocido: $1" >&2; exit 1 ;;
  esac
done

# Modo rápido --estado: consulta el avance en Google Drive sin invocar Blender
if [[ "$SOLO_ESTADO" == "1" ]]; then
  if [[ -d "$OBJETIVO_ABS" ]]; then
    DRIVE_DIR="${DRIVE_DIR:-BlenderColab/$(basename "$OBJETIVO_ABS")}"
  else
    DRIVE_DIR="${DRIVE_DIR:-BlenderColab/$(basename "$OBJETIVO_ABS" .blend)}"
  fi
  if ! command -v rclone >/dev/null 2>&1; then
    echo "error: rclone no está instalado (instálalo en ~/.local/bin/rclone y configura el remoto '$RCLONE_REMOTE')" >&2
    exit 1
  fi
  python3 - "$RCLONE_REMOTE" "$DRIVE_DIR" <<'PYSTAT'
import datetime, json, subprocess, sys

remote, drive_dir = sys.argv[1], sys.argv[2]
raw = subprocess.check_output(["rclone", "lsjson", f"{remote}:{drive_dir}/frames"], text=True)
items = [x for x in json.loads(raw) if not x.get("IsDir") and x["Name"].endswith(".png")]
validos = [x for x in items if x.get("Size", 0) > 0]
vacios = [x for x in items if x.get("Size", 0) == 0]
print(f"Drive: {remote}:{drive_dir}/frames")
print(f"Cuadros completos (>0 B): {len(validos)} | Placeholders vacíos (0 B): {len(vacios)}")
if validos:
    def ts(item):
        s = item["ModTime"].replace("Z", "+00:00")
        return datetime.datetime.fromisoformat(s).timestamp()
    validos.sort(key=ts)
    print(f"Primero: {validos[0]['Name']} ({validos[0]['ModTime']})")
    print(f"Último : {validos[-1]['Name']} ({validos[-1]['ModTime']})")
    if len(validos) >= 2:
        dt = ts(validos[-1]) - ts(validos[0])
        sp = dt / (len(validos) - 1)
        # También velocidad reciente (últimos 10 cuadros)
        rec = validos[-min(10, len(validos)):]
        dt_rec = ts(rec[-1]) - ts(rec[0])
        sp_rec = dt_rec / (len(rec) - 1) if len(rec) >= 2 else sp
        print(f"Velocidad media: {sp:.2f} s/cuadro ({3600/sp:.1f} cuadros/h) | Reciente ({len(rec)}): {sp_rec:.2f} s/cuadro")
PYSTAT
  exit 0
fi

# Detectar comando Blender disponible y versión exacta
if command -v blender >/dev/null 2>&1; then
  BLENDER_CMD=(blender)
elif command -v flatpak >/dev/null 2>&1 && flatpak info org.blender.Blender >/dev/null 2>&1; then
  BLENDER_CMD=(flatpak run org.blender.Blender)
else
  echo "error: no se encontró Blender (ni binario 'blender' ni Flatpak org.blender.Blender)" >&2
  exit 1
fi

VERSION_RAW="$("${BLENDER_CMD[@]}" --version | head -n 1)"
BLENDER_VERSION="$(echo "$VERSION_RAW" | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1)"
if [[ -z "$BLENDER_VERSION" ]]; then
  echo "error: no se pudo detectar la versión de Blender desde: $VERSION_RAW" >&2
  exit 1
fi
echo "==> Blender detectado: $BLENDER_VERSION ($VERSION_RAW)"

# Determinar rutas de salida según si es proyecto con escena.py o un .blend suelto
if [[ -d "$OBJETIVO_ABS" && -f "$OBJETIVO_ABS/escena.py" ]]; then
  MODO="escena_py"
  PROYECTO_DIR="$OBJETIVO_ABS"
  NOMBRE_BASE="$(basename "$PROYECTO_DIR" | tr '-' '_')"
  mkdir -p "$PROYECTO_DIR/render"
  SUFIJO=""
  [[ "$PLAYBLAST" == "1" ]] && SUFIJO="${SUFIJO}_playblast"
  [[ "$HD720" == "1" ]] && SUFIJO="${SUFIJO}_720p"
  [[ -n "$ESCENA_NUM" ]] && SUFIJO="${SUFIJO}_escena${ESCENA_NUM}"
  BLEND_SALIDA="$PROYECTO_DIR/render/${NOMBRE_BASE}${SUFIJO}_colab.blend"
  NOTEBOOK_SALIDA="$PROYECTO_DIR/render_blender_colab.ipynb"
  DRIVE_DIR="${DRIVE_DIR:-BlenderColab/$(basename "$PROYECTO_DIR")}"
elif [[ -f "$OBJETIVO_ABS" && "$OBJETIVO_ABS" == *.blend ]]; then
  MODO="blend"
  PROYECTO_DIR="$(dirname "$OBJETIVO_ABS")"
  NOMBRE_BASE="$(basename "$OBJETIVO_ABS" .blend)"
  BLEND_SALIDA="${PROYECTO_DIR}/${NOMBRE_BASE}_colab.blend"
  NOTEBOOK_SALIDA="${PROYECTO_DIR}/render_blender_colab.ipynb"
  DRIVE_DIR="${DRIVE_DIR:-BlenderColab/${NOMBRE_BASE}}"
else
  echo "error: '$OBJETIVO' debe ser una carpeta con escena.py o un archivo .blend" >&2
  exit 1
fi

META_JSON="$(mktemp "${PROYECTO_DIR}/.colab_meta.XXXXXX.json")"
trap 'rm -f "$META_JSON"' EXIT

# 1. Ejecutar preparación headless en Blender
PY_PREP="
import importlib.util, json, os, sys
import bpy

modo = os.environ['COLAB_MODO']
proyecto_dir = os.environ['COLAB_PROYECTO_DIR']
raiz = os.environ['COLAB_RAIZ']
blend_salida = os.environ['COLAB_BLEND_SALIDA']
motor_req = os.environ['COLAB_MOTOR'].lower()
hd720 = os.environ['COLAB_HD720'] == '1'
playblast = os.environ['COLAB_PLAYBLAST'] == '1'
muestras_str = os.environ['COLAB_MUESTRAS']
escena_str = os.environ['COLAB_ESCENA']
meta_json = os.environ['COLAB_META_JSON']

escenas_map = None

if modo == 'escena_py':
    for p in (proyecto_dir, raiz):
        if p not in sys.path:
            sys.path.insert(0, p)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    spec = importlib.util.spec_from_file_location('escena_colab_mod', os.path.join(proyecto_dir, 'escena.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    s = bpy.context.scene
    usar_cycles = (motor_req == 'cycles')
    muestras = int(muestras_str) if muestras_str else (24 if hd720 else None)
    if hasattr(mod, 'configurar_render'):
        try:
            mod.configurar_render(s, usar_cycles=usar_cycles, muestras=muestras)
        except TypeError:
            mod.configurar_render(s)
    if hd720:
        s.render.resolution_x, s.render.resolution_y = 1280, 720
        s.render.resolution_percentage = 100
    escena_kwargs = {}
    if hasattr(mod, 'escena'):
        import inspect
        sig = inspect.signature(mod.escena)
        if 'cantidad_pelo' in sig.parameters:
            if playblast:
                escena_kwargs['cantidad_pelo'] = 64
            elif hd720:
                escena_kwargs['cantidad_pelo'] = 36000
        if 'cantidad_melena' in sig.parameters:
            if playblast:
                escena_kwargs['cantidad_melena'] = 64
            elif hd720:
                escena_kwargs['cantidad_melena'] = 8000
        mod.escena(s, **escena_kwargs)
    if playblast and hasattr(mod, 'activar_playblast'):
        mod.activar_playblast(s, ancho=640, alto=360, muestras=int(muestras_str) if muestras_str else 2)
    if hasattr(mod, 'ESCENAS'):
        escenas_map = {str(k): list(v) for k, v in mod.ESCENAS.items()}
    if escena_str and hasattr(mod, 'ESCENAS'):
        n = int(escena_str)
        s.frame_start, s.frame_end = mod.ESCENAS[n]
        if n in (3, 6, 8):
            s.render.use_motion_blur = False
else:
    s = bpy.context.scene
    if muestras_str and s.render.engine == 'CYCLES':
        s.cycles.samples = int(muestras_str)

# Regla 1: Empaquetar todos los recursos externos dentro del .blend
bpy.ops.file.pack_all()

# Regla 2: Configurar salida en formato PNG (en Blender 5.x fijar media_type='IMAGE' antes)
s.render.image_settings.media_type = 'IMAGE'
s.render.image_settings.file_format = 'PNG'
s.render.image_settings.color_mode = 'RGBA'
s.render.filepath = '//frames/cuadro_'

# Regla 3: Reanudable y tolerante a desconexiones
s.render.use_overwrite = False
s.render.use_placeholder = True

# Regla 4: Detectar motor y configurar Cycles GPU + OPTIX si está disponible en esta compilación
motor_activo = s.render.engine
denoiser_configurado = None
denoiser_disponibles = []

if motor_activo == 'CYCLES':
    s.cycles.device = 'GPU'
    s.cycles.use_denoising = True
    s.cycles.use_animated_seed = True
    denoiser_disponibles = [i.identifier for i in s.cycles.bl_rna.properties['denoiser'].enum_items]
    if 'OPTIX' in denoiser_disponibles:
        s.cycles.denoiser = 'OPTIX'
        denoiser_configurado = 'OPTIX'
    elif denoiser_disponibles:
        s.cycles.denoiser = denoiser_disponibles[0]
        denoiser_configurado = denoiser_disponibles[0]
    else:
        denoiser_configurado = 'PENDIENTE_EN_COLAB_OPTIX'

# Guardar copia lista para la nube (comprimida para subir más rápido a Google Drive)
bpy.ops.wm.save_as_mainfile(filepath=blend_salida, compress=True)

imgs_total = len(bpy.data.images)
imgs_empacadas = sum(1 for im in bpy.data.images if im.packed_file is not None)
imgs_externas_faltantes = [
    im.filepath for im in bpy.data.images
    if im.packed_file is None and im.source == 'FILE' and im.filepath
]

meta = {
    'motor': motor_activo,
    'frame_start': int(s.frame_start),
    'frame_end': int(s.frame_end),
    'fps': int(s.render.fps),
    'res_x': int(s.render.resolution_x),
    'res_y': int(s.render.resolution_y),
    'samples': int(s.cycles.samples) if motor_activo == 'CYCLES' else int(getattr(s.eevee, 'taa_render_samples', 0)),
    'denoiser_local': denoiser_configurado,
    'denoiser_disponibles_local': denoiser_disponibles,
    'imgs_total': imgs_total,
    'imgs_empacadas': imgs_empacadas,
    'imgs_externas_faltantes': imgs_externas_faltantes,
    'librerias_linkeadas': [lib.filepath for lib in bpy.data.libraries],
    'escenas': escenas_map,
}
with open(meta_json, 'w', encoding='utf-8') as f:
    json.dump(meta, f, ensure_ascii=False, indent=2)

print('COLAB_PREP_OK:', json.dumps(meta, ensure_ascii=False))
"

echo "==> Preparando copia lista para la nube: $BLEND_SALIDA"
if [[ "$MODO" == "escena_py" ]]; then
  COLAB_MODO="$MODO" \
  COLAB_PROYECTO_DIR="$PROYECTO_DIR" \
  COLAB_RAIZ="$RAIZ" \
  COLAB_BLEND_SALIDA="$BLEND_SALIDA" \
  COLAB_MOTOR="$MOTOR" \
  COLAB_HD720="$HD720" \
  COLAB_PLAYBLAST="$PLAYBLAST" \
  COLAB_MUESTRAS="$MUESTRAS" \
  COLAB_ESCENA="$ESCENA_NUM" \
  COLAB_META_JSON="$META_JSON" \
  "${BLENDER_CMD[@]}" --background --factory-startup --python-exit-code 1 --python-expr "$PY_PREP"
else
  COLAB_MODO="$MODO" \
  COLAB_PROYECTO_DIR="$PROYECTO_DIR" \
  COLAB_RAIZ="$RAIZ" \
  COLAB_BLEND_SALIDA="$BLEND_SALIDA" \
  COLAB_MOTOR="$MOTOR" \
  COLAB_HD720="$HD720" \
  COLAB_PLAYBLAST="$PLAYBLAST" \
  COLAB_MUESTRAS="$MUESTRAS" \
  COLAB_ESCENA="$ESCENA_NUM" \
  COLAB_META_JSON="$META_JSON" \
  "${BLENDER_CMD[@]}" -b "$OBJETIVO_ABS" --python-exit-code 1 --python-expr "$PY_PREP"
fi

# 2. Generar render_blender_colab.ipynb (3 celdas configuradas con versión exacta y nombre del .blend)
python3 - "$META_JSON" "$BLENDER_VERSION" "$(basename "$BLEND_SALIDA")" "$DRIVE_DIR" "$NOTEBOOK_SALIDA" <<'PYGEN'
import json
import sys

meta_path, blender_ver, blend_name, drive_dir, out_ipynb = sys.argv[1:6]
with open(meta_path, encoding="utf-8") as f:
    meta = json.load(f)

ver_minor = ".".join(blender_ver.split(".")[:2])
blender_tar = f"blender-{blender_ver}-linux-x64.tar.xz"
blender_url = f"https://download.blender.org/release/Blender{ver_minor}/{blender_tar}"
blender_dir = f"/content/blender-{blender_ver}-linux-x64"

escenas = meta.get("escenas")
escenas_repr = json.dumps(escenas, indent=4) if escenas else "None"

cell_1 = f"""from google.colab import drive
drive.mount('/content/drive')
!nvidia-smi

import os
DRIVE_DIR = '/content/drive/MyDrive/{drive_dir}'
BLEND_NAME = '{blend_name}'
DRIVE_BLEND = os.path.join(DRIVE_DIR, BLEND_NAME)
OUTPUT_DIR = os.path.join(DRIVE_DIR, 'frames')
os.makedirs(OUTPUT_DIR, exist_ok=True)

assert os.path.isfile(DRIVE_BLEND), (
    f"No se encontró {{DRIVE_BLEND}}. Sube '{{BLEND_NAME}}' a tu Google Drive en '{{DRIVE_DIR}}' antes de continuar."
)
print(f"OK -> Archivo listo en Drive: {{DRIVE_BLEND}} ({{os.path.getsize(DRIVE_BLEND)/1e6:.1f}} MB)")
print(f"OK -> Fotogramas se guardarán en: {{OUTPUT_DIR}}")
"""

cell_2 = f"""import os, subprocess

BLENDER_VERSION = '{blender_ver}'
BLENDER_URL = '{blender_url}'
BLENDER_DIR = '{blender_dir}'
BLENDER_BIN = os.path.join(BLENDER_DIR, 'blender')

if not os.path.isfile(BLENDER_BIN):
    print(f"Descargando Blender {{BLENDER_VERSION}} (Linux x86_64)...")
    !wget -q --show-progress -O /content/{blender_tar} "{{BLENDER_URL}}"
    print("Extrayendo en /content (disco local rápido)...")
    !tar -xf /content/{blender_tar} -C /content
    !rm -f /content/{blender_tar}
else:
    print(f"Blender {{BLENDER_VERSION}} ya está instalado en {{BLENDER_DIR}}")

!{{BLENDER_BIN}} --version
"""

cell_3 = f"""import glob, os, shutil, subprocess

# --- Configuración de rango de render ---
# Deja ESCENA = None para renderizar el rango completo ({meta['frame_start']}..{meta['frame_end']}),
# o elige un número de escena (ej. ESCENA = 1) si el proyecto define bloques.
ESCENAS = {escenas_repr}
ESCENA = None  # Ej.: 1, 2, ..., 8 (o None para rango manual/completo)
FRAME_START = {meta['frame_start']}
FRAME_END = {meta['frame_end']}
SAMPLES_OVERRIDE = None  # Ej.: 32 o 64 (None mantiene {meta['samples']} muestras del .blend)
PLAYBLAST = False        # True -> previsualización ultrarrápida Matcap 640x360 (0 rebotes, sin pelo ni volúmenes)
COMPILAR_MP4 = True      # Si todos los cuadros del rango existen al terminar, arma el .mp4 en Drive
FPS = {meta['fps']}
MOTOR_ESPERADO = '{meta['motor']}'

if ESCENA is not None and ESCENAS and str(ESCENA) in ESCENAS:
    FRAME_START, FRAME_END = ESCENAS[str(ESCENA)]

# 1. Copiar .blend al SSD local de Colab (mucho más rápido que leer desde FUSE Drive)
LOCAL_BLEND = '/content/' + BLEND_NAME
if not os.path.isfile(LOCAL_BLEND) or os.path.getsize(LOCAL_BLEND) != os.path.getsize(DRIVE_BLEND):
    print(f"Copiando {{BLEND_NAME}} a disco local /content/ ...")
    shutil.copy2(DRIVE_BLEND, LOCAL_BLEND)

# 2. Limpiar marcadores de posición vacíos (0 bytes) de sesiones previas cortadas por Colab
#    para que use_overwrite=False NO salte un cuadro que quedó a medio renderizar.
borrados = 0
for png in glob.glob(os.path.join(OUTPUT_DIR, '*.png')):
    if os.path.getsize(png) == 0:
        os.remove(png)
        borrados += 1
if borrados:
    print(f"Eliminados {{borrados}} archivos placeholder vacíos (0 bytes) de una sesión anterior.")

# 3. Script de arranque en Colab: activa GPU NVIDIA (OPTIX + OIDN en GPU) y optimizaciones para T4
gpu_boot_py = '/content/activar_gpu_colab.py'
with open(gpu_boot_py, 'w', encoding='utf-8') as f:
    f.write('''import os, bpy

s = bpy.context.scene
s.render.image_settings.media_type = 'IMAGE'
s.render.image_settings.file_format = 'PNG'
s.render.use_overwrite = False
s.render.use_placeholder = True

# 1. Persistent Data en VRAM: evita re-sincronizar mallas estáticas, texturas y BVH cada cuadro
s.render.use_persistent_data = True

# Perfil adaptativo según hardware del runtime: L4/A100 (>=8 vCPUs) usa Alta Calidad; T4 (2 vCPUs) ahorra CPU
alta_calidad_gpu = (os.cpu_count() or 2) >= 8

# 2. Curvas/Pelo optimizados para OptiX (Rounded Ribbons; subdiv=2 en L4, subdiv=1 en T4)
subdiv_pelo = 2 if alta_calidad_gpu else 1
if hasattr(s.render, 'hair_type'):
    s.render.hair_type = 'STRAND'
if hasattr(s.render, 'hair_subdiv'):
    s.render.hair_subdiv = subdiv_pelo
if hasattr(s, 'cycles_curves'):
    s.cycles_curves.shape = 'RIBBONS'
    s.cycles_curves.subdivisions = subdiv_pelo

# 3. Motion Blur optimizado por hardware (steps=2 con pelo blur en L4; steps=1 y sin blur en pelo en T4)
for obj in bpy.data.objects:
    if obj.type == 'CURVES':
        obj.cycles.use_motion_blur = alta_calidad_gpu
        obj.cycles.use_deform_motion = alta_calidad_gpu
        obj.cycles.motion_steps = 2 if alta_calidad_gpu else 1
    elif obj.type == 'MESH':
        obj.cycles.motion_steps = 2 if alta_calidad_gpu else 1

escena_env = os.environ.get('COLAB_ESCENA_NUM', '')
if escena_env in ('3', '6', '8'):
    s.render.use_motion_blur = False

playblast_env = os.environ.get('COLAB_PLAYBLAST', '0') == '1'
if playblast_env:
    s.render.resolution_x, s.render.resolution_y = 640, 360
    s.render.resolution_percentage = 100
    s.render.use_motion_blur = False
    s.render.use_compositing = False
    if hasattr(s, 'compositing_node_group'):
        s.compositing_node_group = None
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 1
    s.render.use_stamp = True
    s.render.use_stamp_frame = True
    s.render.use_stamp_camera = True
    s.render.use_stamp_date = False
    s.render.use_stamp_time = False
    s.render.use_stamp_render_time = False
    s.render.use_stamp_filename = False
    s.render.use_stamp_scene = False
    s.render.use_stamp_marker = False
    s.render.use_stamp_memory = False
    for obj in bpy.data.objects:
        if obj.type in ('CURVES', 'LIGHT', 'LIGHT_PROBE'):
            obj.animation_data_clear()
            obj.hide_render = True
        elif obj.type == 'CAMERA':
            obj.data.dof.use_dof = False
    # Aplicar Matcap Emission ligero (necesario al tener 0 rebotes y luces ocultas)
    ng = bpy.data.node_groups.new('Colab_Playblast_Matcap', 'ShaderNodeTree')
    ng.interface.new_socket('Color', in_out='INPUT', socket_type='NodeSocketColor')
    ng.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    n_in = ng.nodes.new('NodeGroupInput')
    n_out = ng.nodes.new('NodeGroupOutput')
    geo = ng.nodes.new('ShaderNodeNewGeometry')
    dot = ng.nodes.new('ShaderNodeVectorMath')
    dot.operation = 'DOT_PRODUCT'
    dot.inputs[1].default_value = (0.43, -0.52, 0.74)
    ng.links.new(geo.outputs['Normal'], dot.inputs[0])
    m_rng = ng.nodes.new('ShaderNodeMapRange')
    m_rng.inputs['From Min'].default_value = -1.0
    m_rng.inputs['From Max'].default_value = 1.0
    m_rng.inputs['To Min'].default_value = 0.25
    m_rng.inputs['To Max'].default_value = 1.0
    ng.links.new(dot.outputs['Value'], m_rng.inputs['Value'])
    mix = ng.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    ng.links.new(n_in.outputs['Color'], mix.inputs[6])
    ng.links.new(m_rng.outputs['Result'], mix.inputs[7])
    em = ng.nodes.new('ShaderNodeEmission')
    ng.links.new(mix.outputs[2], em.inputs['Color'])
    ng.links.new(em.outputs['Emission'], n_out.inputs['Shader'])
    mat_cache = {{}}
    for obj in bpy.data.objects:
        if obj.type != 'MESH' or not obj.data or obj.name.startswith('hueco en '):
            continue
        rgb = (0.55, 0.56, 0.60)
        for m in obj.data.materials:
            if m and m.node_tree:
                bsdf = m.node_tree.nodes.get('Principled BSDF')
                if bsdf:
                    c = bsdf.inputs['Base Color'].default_value
                    rgb = (round(c[0], 2), round(c[1], 2), round(c[2], 2))
                    break
        if rgb not in mat_cache:
            mp = bpy.data.materials.new(f'ColabPB_{{rgb}}')
            nt = mp.node_tree
            nt.nodes.clear()
            g = nt.nodes.new('ShaderNodeGroup')
            g.node_tree = ng
            g.inputs['Color'].default_value = (*rgb, 1.0)
            out = nt.nodes.new('ShaderNodeOutputMaterial')
            nt.links.new(g.outputs['Shader'], out.inputs['Surface'])
            mat_cache[rgb] = mp
        obj.data.materials.clear()
        obj.data.materials.append(mat_cache[rgb])
    if s.render.engine == 'CYCLES':
        s.cycles.samples = 2
        s.cycles.use_adaptive_sampling = False
        s.cycles.use_denoising = False
        s.cycles.max_bounces = 0
        s.cycles.diffuse_bounces = 0
        s.cycles.glossy_bounces = 0
        s.cycles.transmission_bounces = 0
        s.cycles.transparent_max_bounces = 0
        s.cycles.volume_bounces = 0
        s.cycles.use_light_tree = False
    print("[Colab Playblast] Modo rápido Matcap 640x360 (0 rebotes, 2 muestras, sin pelo ni volúmenes)")

samples_env = os.environ.get('COLAB_SAMPLES_OVERRIDE', '')
if samples_env and s.render.engine == 'CYCLES':
    s.cycles.samples = int(samples_env)

if s.render.engine == 'CYCLES':
    prefs = bpy.context.preferences.addons['cycles'].preferences
    backend_elegido = None
    for backend in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == backend]
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                backend_elegido = backend
                break
        except Exception as exc:
            print(f"[Colab GPU] Backend {{backend}} no disponible: {{exc}}")

    if backend_elegido:
        s.cycles.device = 'GPU'
        if not playblast_env:
            s.cycles.use_denoising = True
            # En Colab T4/L4 (driver 580 + Blender 5.0), denoiser='OPTIX' falla al crear contexto;
            # OPENIMAGEDENOISE con denoising_use_gpu=True corre en GPU sin errores y preserva mejor el pelo.
            s.cycles.denoiser = 'OPENIMAGEDENOISE'
            if hasattr(s.cycles, 'denoising_use_gpu'):
                s.cycles.denoising_use_gpu = True
            if hasattr(s.cycles, 'denoising_input_passes'):
                s.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
            if hasattr(s.cycles, 'debug_use_spatial_splits'):
                s.cycles.debug_use_spatial_splits = False
            if hasattr(s.cycles, 'use_bvh_embree'):
                s.cycles.use_bvh_embree = True
            s.cycles.use_adaptive_sampling = True
            s.cycles.adaptive_threshold = 0.01 if alta_calidad_gpu else 0.02
        print(
            f"[Colab GPU] Cycles activado con {{backend_elegido}}, playblast={{playblast_env}}, "
            f"denoiser={{s.cycles.denoiser}} (gpu={{getattr(s.cycles, 'denoising_use_gpu', None)}}), "
            f"persistent={{s.render.use_persistent_data}}, samples={{s.cycles.samples}}"
        )
    else:
        print("[Colab GPU] ADVERTENCIA: No se detectó GPU CUDA/OPTIX, renderizando en CPU.")
else:
    print(f"[Colab] Motor activo: {{s.render.engine}}")
''')

env = os.environ.copy()
env['COLAB_ESCENA_NUM'] = '' if ESCENA is None else str(ESCENA)
env['COLAB_PLAYBLAST'] = '1' if PLAYBLAST else '0'
env['COLAB_SAMPLES_OVERRIDE'] = '' if SAMPLES_OVERRIDE is None else str(SAMPLES_OVERRIDE)

prefijo_salida = os.path.join(OUTPUT_DIR, 'cuadro_####')
cmd = [
    BLENDER_BIN,
    '-b', LOCAL_BLEND,
    '--python', gpu_boot_py,
    '-o', prefijo_salida,
    '-F', 'PNG',
    '-s', str(FRAME_START),
    '-e', str(FRAME_END),
    '-a',
]
print("Ejecutando:", " ".join(cmd))
proc = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
assert proc.stdout is not None
for line in proc.stdout:
    print(line, end="", flush=True)
ret = proc.wait()
if ret != 0:
    raise RuntimeError(f"Blender terminó con código {{ret}}")

# 4. Verificación y compilación opcional a MP4 en Google Drive
esperados = [os.path.join(OUTPUT_DIR, f'cuadro_{{i:04d}}.png') for i in range(FRAME_START, FRAME_END + 1)]
faltantes = [p for p in esperados if not (os.path.isfile(p) and os.path.getsize(p) > 0)]
print(f"Renderizado: {{len(esperados) - len(faltantes)}}/{{len(esperados)}} cuadros listos en {{OUTPUT_DIR}}.")

if COMPILAR_MP4 and not faltantes:
    sufijo = f"escena-{{ESCENA}}" if ESCENA is not None else f"frames-{{FRAME_START}}-{{FRAME_END}}"
    mp4_out = os.path.join(DRIVE_DIR, f"{{os.path.splitext(BLEND_NAME)[0]}}_{{sufijo}}.mp4")
    musica = os.path.join(DRIVE_DIR, 'musica.wav')
    ff_cmd = [
        'ffmpeg', '-y',
        '-framerate', str(FPS),
        '-start_number', str(FRAME_START),
        '-i', os.path.join(OUTPUT_DIR, 'cuadro_%04d.png'),
        '-frames:v', str(FRAME_END - FRAME_START + 1),
    ]
    if os.path.isfile(musica) and ESCENA is None:
        ff_cmd += ['-i', musica, '-map', '0:v', '-map', '1:a', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '48000', '-c:a', 'aac', '-b:a', '192k', '-shortest']
    ff_cmd += ['-c:v', 'libx264', '-crf', '18', '-pix_fmt', 'yuv420p', mp4_out]
    print("Compilando MP4:", mp4_out)
    subprocess.run(ff_cmd, check=True)
    print("Video listo en Google Drive:", mp4_out)
elif faltantes:
    print(f"Faltan {{len(faltantes)}} cuadros (ej.: {{os.path.basename(faltantes[0])}}). Vuelve a ejecutar esta celda para reanudar.")
"""

def to_lines(src: str):
    lines = src.splitlines(keepends=True)
    if lines and lines[-1].endswith("\n"):
        lines[-1] = lines[-1][:-1]
    return lines

notebook = {
    "nbformat": 4,
    "nbformat_minor": 5,
    "metadata": {
        "colab": {
            "provenance": [],
            "gpuType": "T4",
        },
        "kernelspec": {
            "name": "python3",
            "display_name": "Python 3",
        },
        "language_info": {
            "name": "python",
        },
        "accelerator": "GPU",
    },
    "cells": [
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": to_lines(cell_1),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": to_lines(cell_2),
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": to_lines(cell_3),
        },
    ],
}

with open(out_ipynb, "w", encoding="utf-8") as f:
    json.dump(notebook, f, ensure_ascii=False, indent=2)
    f.write("\n")

print(f"==> Notebook generado: {out_ipynb}")
PYGEN

ls -lh "$BLEND_SALIDA" "$NOTEBOOK_SALIDA"

if [[ "$SUBIR" == "1" ]]; then
  if ! command -v rclone >/dev/null 2>&1; then
    echo "error: --subir requiere rclone instalado y remoto '$RCLONE_REMOTE' configurado" >&2
    exit 1
  fi
  DEST="${RCLONE_REMOTE}:${DRIVE_DIR}"
  echo "==> Subiendo a Google Drive: $DEST"
  rclone mkdir "$DEST/frames"
  rclone copyto "$BLEND_SALIDA" "$DEST/$(basename "$BLEND_SALIDA")" --stats-one-line -v
  rclone copyto "$NOTEBOOK_SALIDA" "$DEST/$(basename "$NOTEBOOK_SALIDA")" -v
  if [[ -f "$PROYECTO_DIR/render/musica.wav" ]]; then
    rclone copyto "$PROYECTO_DIR/render/musica.wav" "$DEST/musica.wav" -v
  fi
  NB_ID="$(rclone lsjson "$DEST" | python3 -c "import json,sys; items=json.load(sys.stdin); print(next((x['ID'] for x in items if x['Name']=='$(basename "$NOTEBOOK_SALIDA")'), ''))")"
  if [[ -n "$NB_ID" ]]; then
    echo "==> Abrir notebook directo en Colab: https://colab.research.google.com/drive/$NB_ID"
  fi
fi
