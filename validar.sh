#!/usr/bin/env bash
# Valida visualmente cuadros o una hoja de contacto usando IA multimodal:
#   ./validar.sh proyectos/<nombre> --objetivo "Descripción visual" [--proveedor auto|anthropic|gemini|agy]
set -euo pipefail
[[ -d "${1:-}" ]] || { echo "uso: $0 <carpeta del proyecto> --objetivo \"...\" [opciones]" >&2; exit 1; }
raiz="$(dirname "$(realpath "$0")")"
exec bun run "$raiz/motor-web/validar.ts" "$(realpath "$1")" "${@:2}"
