#!/usr/bin/env bash
# Junta imágenes en una hoja de contacto de 3 columnas, para revisar varios cuadros de una mirada:
#   ./hoja.sh salida.png a.png b.png c.png ...
# Usa el ffmpeg que trae el Flatpak de Blender (por eso las rutas se pasan absolutas).
set -euo pipefail
[[ $# -ge 2 ]] || { echo "uso: $0 salida.png img1.png [img2.png ...]" >&2; exit 1; }
salida=$(realpath -m "$1"); shift
entradas=(); filtro=""; capas=""; disposicion=""; i=0
for img in "$@"; do
  entradas+=(-i "$(realpath "$img")")
  filtro+="[$i]scale=640:360[v$i];"; capas+="[v$i]"
  disposicion+="$(( i % 3 * 640 ))_$(( i / 3 * 360 ))|"
  i=$((i + 1))
done
if command -v ffmpeg >/dev/null 2>&1; then
  ffmpeg -loglevel error -y "${entradas[@]}" \
    -filter_complex "${filtro}${capas}xstack=inputs=$i:layout=${disposicion%|}:fill=black" "$salida"
else
  flatpak run --command=ffmpeg org.blender.Blender -loglevel error -y "${entradas[@]}" \
    -filter_complex "${filtro}${capas}xstack=inputs=$i:layout=${disposicion%|}:fill=black" "$salida"
fi
