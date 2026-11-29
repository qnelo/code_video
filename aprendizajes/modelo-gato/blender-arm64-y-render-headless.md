# Blender 5.0.1 nativo en Linux ARM64 (Ubuntu) y render headless sin libEGL

**Contexto:** en máquinas Linux `aarch64` (como SBC Rockchip con Armbian/Ubuntu 26.04), ni
blender.org ni Flathub ofrecen compilaciones oficiales ARM64 de Blender 5.3, y en un entorno
headless sin `libEGL.so.1`, `BLENDER_EEVEE` falla al iniciar el contexto OpenGL/Vulkan.

**Causa:** Flathub empaqueta los binarios oficiales `x86_64` de Blender. En ARM64, Ubuntu provee
`blender 5.0.1` compilado nativamente vía `apt`, compatible hacia adelante con Blender 5.3
(mismo formato 5.x, `Hair Curves`, acciones por capas y `Principled BSDF`), pero EEVEE headless
requiere EGL.

**Cómo aplicarlo:**
- En ARM64, instala `blender` y `ffmpeg` nativos por `apt` (`render.sh` y `hoja.sh` detectan
  automáticamente Flatpak o binarios nativos).
- Para validación visual headless en ARM64 sin EGL, usa `CYCLES` CPU (12–24 muestras sin denoiser
  tarda segundos por cuadro) manteniendo los shaders compatibles con `BLENDER_EEVEE` y guardando
  el `.blend` configurado para `BLENDER_EEVEE`.
- Al construir scripts portables para Blender de distro Linux, evita depender de `numpy` si no está
  garantizado: `array("f")` + `foreach_set` en Python estándar construye 56 000 curvas en ~2 s.
