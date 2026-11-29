#!/usr/bin/env bash
# Renderiza un proyecto: ./render.sh proyectos/<nombre>  ->  proyectos/<nombre>/render/video.mp4
# Detecta el motor según el archivo de escena:
#   - escena.py                    -> Blender 5.3 (Flatpak)
#   - escena.ts / .js / index.html -> Motor web (Vite + Playwright + FFmpeg)
# Los argumentos extra se reenvían al motor (ej.: --cuadro 30,90).
set -euo pipefail

carpeta="${1:-}"
if [[ -z "$carpeta" || ! -d "$carpeta" ]]; then
  echo "uso: $0 <carpeta del proyecto> [args]" >&2
  exit 1
fi

proyecto="$(realpath "$carpeta")"

if [[ -f "$proyecto/escena.py" ]]; then
  if command -v flatpak >/dev/null 2>&1 && flatpak info org.blender.Blender >/dev/null 2>&1; then
    exec flatpak run org.blender.Blender --background --factory-startup --python-exit-code 1 \
      --python "$proyecto/escena.py" -- "${@:2}"
  elif command -v blender >/dev/null 2>&1; then
    exec blender --background --factory-startup --python-exit-code 1 \
      --python "$proyecto/escena.py" -- "${@:2}"
  else
    echo "error: no se encontró Blender (ni Flatpak org.blender.Blender ni binario 'blender')" >&2
    exit 1
  fi
elif [[ -f "$proyecto/escena.ts" || -f "$proyecto/escena.js" || -f "$proyecto/escena.mts" || -f "$proyecto/escena.mjs" || -f "$proyecto/index.html" ]]; then
  raiz="$(dirname "$(realpath "$0")")"
  exec bun run "$raiz/motor-web/renderizar.ts" "$proyecto" "${@:2}"
else
  echo "uso: $0 <carpeta del proyecto, con escena.py o escena.ts/js/index.html> [args]" >&2
  exit 1
fi
