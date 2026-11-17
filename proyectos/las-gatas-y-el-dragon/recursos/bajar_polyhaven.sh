#!/usr/bin/env bash
# Baja los recursos CC0 de Poly Haven a recursos/polyhaven/ (fuera de git: se regeneran con este script).
set -euo pipefail
cd "$(dirname "$0")"
api() { curl -fsS -A 'blender-asset-fetch/1.0' "https://api.polyhaven.com/files/$1"; }
bajar() { mkdir -p "$(dirname "$2")"; [[ -s "$2" ]] || curl -fsS -A 'blender-asset-fetch/1.0' -o "$2" "$1"; }

for tex in wood_floor beige_wall_001 poly_wool_herringbone oak_veneer_01; do
  api "$tex" | python3 -c '
import json, sys
d = json.load(sys.stdin)
for mapa in ("Diffuse", "nor_gl", "Rough"):
    print(d[mapa]["2k"]["jpg"]["url"])' | while read -r url; do bajar "$url" "polyhaven/$tex/${url##*/}"; done
done

api sofa_02 | python3 -c '
import json, sys
g = json.load(sys.stdin)["gltf"]["2k"]["gltf"]
print(g["url"], "sofa_02.gltf")
for ruta, f in g["include"].items():
    print(f["url"], ruta)' | while read -r url ruta; do bajar "$url" "polyhaven/sofa_02/$ruta"; done

bajar "$(api kloppenheim_06_puresky | python3 -c 'import json,sys; print(json.load(sys.stdin)["hdri"]["2k"]["hdr"]["url"])')" \
  polyhaven/cielo/kloppenheim_06_puresky_2k.hdr
