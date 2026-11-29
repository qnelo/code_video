#!/usr/bin/env bash
# Une las escenas renderizadas (render/escena-N.mp4, en orden) en render/video.mp4, sin recodificar el
# video. Si existe render/musica.wav (python3 musica.py), la agrega normalizada a -16 LUFS.
set -euo pipefail
cd "$(dirname "$0")/render"
ls escena-*.mp4 | sort -V | sed "s/.*/file '&'/" > escenas.txt
audio=()
[ -f musica.wav ] && audio=(-i musica.wav -map 0:v -map 1:a -af loudnorm=I=-16:TP=-1.5:LRA=11 -ar 48000
  -c:a aac -b:a 192k -shortest)
flatpak run --command=ffmpeg org.blender.Blender -y -v error -f concat -safe 0 -i escenas.txt "${audio[@]}" \
  -c:v copy video.mp4
echo "render/video.mp4: $(wc -l < escenas.txt) escenas${audio:+, con música}"
