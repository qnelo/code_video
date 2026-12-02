# Órbitas oculares y narinas reales requieren huecos topológicos; el parpadeo bajo Subsurf necesita radio 1,26×

**Contexto:** hundir vértices analíticamente para formar cuencas oculares o fosas nasales antes de
`Corrective Smooth` + `Subsurf` hace que el suavizado tape los ojos o aplane las narinas; además,
un shape key de parpadeo ajustado a `1.06 * radio_ojo` deja asomar una media luna de córnea cuando
el modificador `Subdivision` vivo contrae la superficie Catmull-Clark.

**Causa:** `Subsurf` promedia hacia adentro cualquier concavidad sin bordes de soporte y contrae
los casquetes convexos sobre una esfera.

**Cómo aplicarlo:**
- Elimina las caras sobre el globo ocular y sobre cada narina, da forma al anillo exterior y
  extruye 2 anillos hacia adentro para formar el labio del párpado / conducto nasal oscuro.
- En el shape key `blink.L/R`, proyecta el párpado cerrado sobre una esfera de seguridad de radio
  `1.26 * ojo_r` con solape vertical de ~1 cm entre párpado superior e inferior.
- Bloquea `v.co.x = 0.0` en los vértices del plano sagital tras toda escultura antes del `Mirror`
  para evitar hendiduras centrales.
