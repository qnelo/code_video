#!/usr/bin/env bash
# Abre vista previa interactiva (Vite) de un proyecto web: ./preview.sh proyectos/<nombre> [puerto]
set -euo pipefail
[[ -d "${1:-}" ]] || { echo "uso: $0 <carpeta del proyecto web> [puerto]" >&2; exit 1; }
raiz="$(dirname "$(realpath "$0")")"
exec bun run "$raiz/motor-web/preview.ts" "$(realpath "$1")" "${@:2}"
