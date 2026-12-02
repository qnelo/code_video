# Pisadas bloqueadas en el mundo, `bone.head_local` vs `bone.head` y `ray_cast` sobre personajes

**Contexto:** Al animar pasos reales en `3B` (para evitar que Negra patinara al girar y hacer la caricia felina), al principio las 4 patas quedaron plegadas bajo el vientre con izquierda/derecha invertidas. En `4B`, al saltar sobre el hocico del dragón, las patas delanteras atravesaban ~11 cm dentro de la cresta frontal/cejas del dragón. Y al terminar la voltereta de `-360°` en `4E`, interpolar hacia `cabeceo = 0°` generaba un giro inverso indeseado.

**Causa:**
1. En un `Bone` de reposo (`arm.data.bones[h]`), `.head` está en el espacio del hueso padre (`root`, orientado hacia `-Y`), no en el espacio del armature; los ejes X/Y salen invertidos y desplazados respecto a `a_local()`. El punto de reposo en espacio del armature es `bone.head_local`.
2. El puente nasal del Dragón Chino tiene una pendiente fuerte hacia las cejas (~21 cm más alto bajo las patas delanteras que bajo las traseras cuando la gata mira hacia los ojos), así que un plano horizontal único (`z = 0.012`) entierra las patas delanteras.
3. Envolviendo `-360° → 0°` en Euler `rotation_euler[0]` con interpolación Bézier, Blender gira `360°` en sentido contrario entre las dos claves.

**Cómo aplicarlo:**
- Para calcular apoyos de patas IK en el mundo, leer siempre `arm.data.bones[h].head_local`, fijar cada pata plantada en coordenadas de mundo `(wx, wy, 0.012)` y convertirla cuadro a cuadro con `a_local(arm, pt_mundo)` (solo las patas en ventana de paso se elevan en arco parabólico `alto * sin(pi * u)`).
- Para apoyar un personaje sobre la geometría irregular de otro (como el hocico/frente del dragón), usar `obj.evaluated_get(depsgraph).ray_cast()` en dirección `-Z` local del personaje para medir la altura exacta de la piel bajo cada par de patas y sumar el radio de la almohadilla (`+0.016 m`).
- Tras una voltereta completa (`-360°`), poner `interpolation = "CONSTANT"` en el último cuadro de `-360°` (`f`) e insertar `0.0` en `f + 1` para volver a `0°` sin rotación intermedia ni *motion blur* falso.
