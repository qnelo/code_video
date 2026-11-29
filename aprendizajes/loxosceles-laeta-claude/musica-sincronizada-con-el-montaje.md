# Para que la música caiga en cada corte, genérala con un script que importe la lista de planos de la escena

**Contexto:** la versión 2 pedía una cámara vertiginosa (38 planos en 40 s) con música que acompañara cada corte,
zoom y giro. Componer a mano contra los tiempos se desincroniza apenas cambia un plano.
**Causa:** los tiempos viven en `escena.js`; cualquier copia en otro lado queda vieja.
**Cómo aplicarlo:** exporta desde la escena la lista de planos (`MONTAJE`: `t` y tipo de transición) y una
función pura con las velocidades de la cámara dentro del plano (`ritmoCamara(t)`: zoom, giro, paneo, vértigo).
`musica.ts` (Bun, sin dependencias) la importa, sintetiza a 48 kHz y escribe `musica.wav`; `CONFIG.audio`
apunta a ese archivo y `renderizar.ts` lo mezcla al compilar. Cada tipo de transición tiene su sonido (corte →
golpe seco, barrido → soplido que cruza el estéreo, golpe → subida + impacto) y las velocidades de cámara
mueven una capa de ruido filtrado (zoom → brillo, giro → paneo). Pon el golpe en el primer cuadro donde se ve
el corte, `Math.ceil(t * 60) / 60`, y el impacto en el contacto de la acción, no en su inicio. Ojo: `x ** 1.5`
con `x < 0` da `NaN`, y un solo `NaN` deja muda toda la mezcla tras el `tanh`: acota las envolventes con
`Math.max(0, …)`. Revisa sin oír con `showspectrumpic` y `showwavespic` de ffmpeg.
