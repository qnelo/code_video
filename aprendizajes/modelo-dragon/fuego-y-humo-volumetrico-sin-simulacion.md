# Fuego y humo volumétricos deterministas en Blender 5.x sin Mantaflow: recorte turbulento y escala 0 en reposo

**Contexto:** se necesitaba que el dragón pudiera escupir fuego y sacar humo por las narinas en
cualquier pose o cuadro arbitrario, compatible con EEVEE y Cycles, sin cachés externos frágiles ni
coste de render cuando los efectos están apagados.

**Causa:** un cono con `Principled Volume` cuya densidad solo multiplica una envolvente radial por
ruido se lee como un chorro recto ("soplete"); y dejar volúmenes con densidad 0 pero escala 1 sigue
haciendo que Cycles evalúe intersecciones de caja.

**Cómo aplicarlo:**
- Ancla las mallas de volumen a huesos FX dedicados (`nostril.L`, `nostril.R`, `mouth_fire_emitter`)
  hijos de `head`, con drivers de escala que colapsan a `0.0` cuando `fire_intensity <= 0.01` o
  `smoke_nostril <= 0.01`.
- Anima el flujo desplazando `Mapping.Location.Y` con `#frame * -0.26` (fuego) o `#frame * -0.11`
  (humo).
- Para romper el contorno cónico en lenguas orgánicas, **resta** ruido 3D distorsionado
  (`Distortion = 1.5–1.65`) a la envolvente radial (`env_turb = clamp(env - (0.72 - noise) * 0.75)`).
