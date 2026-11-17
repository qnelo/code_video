#!/usr/bin/env bash
# Renderiza un proyecto: ./render.sh proyectos/<nombre>  ->  proyectos/<nombre>/render/video.mp4
# Los argumentos extra llegan a escena.py en sys.argv, después de "--" (ej.: --cuadro 120).
set -euo pipefail
[[ -f "${1:-}/escena.py" ]] || { echo "uso: $0 <carpeta del proyecto, con escena.py> [args]" >&2; exit 1; }
exec flatpak run org.blender.Blender --background --factory-startup --python-exit-code 1 \
  --python "$(realpath "$1")/escena.py" -- "${@:2}"
