# Videos por código

Videos generados por código con **Blender 5.3** (3D Python) o con el **motor web** (**Bun + Vite + Canvas 2D / SVG / Three.js + Playwright + FFmpeg**). Cada video es una carpeta en `proyectos/`:

```sh
# Video 3D con Blender
cp -r plantilla proyectos/mi-video-3d
./render.sh proyectos/mi-video-3d --cuadro 30,90
./render.sh proyectos/mi-video-3d                  # -> render/video.mp4

# Video web (Canvas 2D, SVG o Three.js)
cp -r plantilla-canvas proyectos/mi-video-web      # o plantilla-svg / plantilla-three
./preview.sh proyectos/mi-video-web                # vista previa interactiva (Vite)
./render.sh proyectos/mi-video-web --cuadro 0,60   # cuadros PNG con Playwright
./render.sh proyectos/mi-video-web                 # -> render/video.mp4
```

Requisitos, estructura, aprendizajes, validación visual con IA (`./validar.sh`) y trampas: [AGENTS.md](AGENTS.md), la guía del repo para personas y agentes (Claude Code y `agy`).
