# Una cámara vertiginosa sin estado: lista de planos, rótulos solo en los planos calmos y transiciones promediando copias

**Contexto:** la versión 2 pedía muchos cortes, zooms y giros (38 planos en 40 s). Cada fase tenía una cámara
fija y rótulos con el texto en posiciones de pantalla fijas.
**Causa:** el texto de un rótulo está compuesto para un encuadre: con la cámara en movimiento el ancla pasa por
debajo del texto o sale del cuadro. Y un desenfoque de movimiento de verdad exigiría pintar subcuadros.
**Cómo aplicarlo:** en `proyectos/loxosceles-laeta-claude/escena.js`:
- **Planos:** `PLANOS = [{ t, tr, rot, cam(u, t) }]`, y el plano vigente se busca por `t` (sigue siendo puro).
  Para seguir a un sujeto, promedia su posición con la de hace 0,2 s: el retraso parece de camarógrafo.
- **Movimiento de cámara:** la cámara en mano es un ruido lento de poca amplitud. Las sacudidas son un ruido
  rápido con envolvente `exp(-7·Δt)` desde cada evento.
- **Rótulos:** un factor por plano (`rot`), encendido solo en los planos que repiten el encuadre de la lámina
  fija.
- **Barrido y golpe de zoom:** copia el cuadro a un lienzo auxiliar y redibújalo n veces, desplazado o
  escalado, con `globalAlpha = 1/(i+1)` (promedio acumulado). Solo afecta los ~10 cuadros de cada transición.
- **Revisión:** mira un cuadro a mitad de cada plano en una hoja de contacto, y los cuadros justo antes y
  después de cada transición. Así salieron 4 planos malos de 38: el sujeto tapado por el marco, la textura
  sin cubrir la pantalla girada, el plano cenital con las paredes en fuga y el golpe antes del contacto de la
  mordida.
