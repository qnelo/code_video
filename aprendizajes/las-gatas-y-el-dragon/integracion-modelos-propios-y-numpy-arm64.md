# Integración de modelos propios (Hair Curves, `tuerta_R`, IK Euler y `numpy` en Blender ARM64)

**Contexto:** al migrar `las-gatas-y-el-dragon` desde los modelos viejos (`cat.blend` y
`dragon.blend`) a los modelos propios (`modelos/gato` y `modelos/dragon`), surgieron cuatro trampas
concretas:
1. El importador glTF integrado en Blender 5.0.1 de Ubuntu ARM64 requiere `numpy`, que no viene
   instalado con el paquete de distro.
2. En `modelos/gato`, `tuerta.R` y `blink.R`/`squint.R` son shape keys aditivos: activar ambos
   desplaza el párpado derecho de Café el doble; además `breathing` y `tail_02..10` usan drivers.
3. En `modelos/dragon`, todos los huesos usan `rotation_mode = "XYZ"` (Euler), no cuaterniones;
   insertar claves en `rotation_quaternion` sobre `ctrl_head_target` o `jaw` no surte efecto.
4. En `modelos/gato`, los ciclos horneados `Caminar` (24 cuadros) y `Correr` (10 cuadros) llegan
   hasta `N` sin duplicar el cuadro `1` en `N + 1`.

**Causa:** diferencias de arquitectura entre los rigs propios en Blender 5.x (drivers nativos,
`rotation_mode = "XYZ"`, Hair Curves por Geometry Nodes) y los rigs externos previos, sumado a que
el Blender empaquetado por Ubuntu comparte el Python del sistema.

**Cómo aplicarlo:**
- En Ubuntu ARM64 sin `sudo`, instala `numpy` directo en la ruta de módulos de usuario que Blender
  ya carga en `sys.path`:
  `uv pip install --target ~/.config/blender/5.0/scripts/addons/modules --python /usr/bin/python3 numpy`.
- Antes de hornear animación en escenas con Hair Curves, desactiva los modificadores de todos los
  objetos `o.type == "CURVES"` y reactívalos al final.
- En el gato genérico: si `arm["tuerta_R"] > 0.5`, mantén siempre `blink_R = squint_R = 0.0`;
  excluye `breathing` (y `scale` de `tail_02..10`) al clavar todos los huesos, y copia el cuadro `1`
  en `ciclo + 1` al evaluar acciones cíclicas con `fc.evaluate(t)`.
- En el Dragón Chino: apunta `ctrl_head_target` con `d_loc.to_track_quat("Y", "Z")` y clava
  `rotation_euler` (y en Cycles CPU usa `sample_clamp_direct = 10`, `sample_clamp_indirect = 3`
  para eliminar *fireflies* con el volumen de polvo).
