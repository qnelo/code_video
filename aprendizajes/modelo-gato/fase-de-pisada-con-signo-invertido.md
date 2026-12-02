# `u + fase` invierte la secuencia de pisadas: la caminata sale diagonal, como de primate

**Contexto:** la caminata v1 declaraba secuencia lateral (RH 0, RF 0,22, LH 0,5, LF 0,72) pero se
veía rara.
**Causa:** evaluar cada pata con `ciclo(u + fase)` la adelanta: con fase 0,22 la delantera apoya
en u = 0,78, antes que la trasera de su lado. Los gatos caminan siempre en secuencia lateral, con
la delantera apoyando ~21 % del ciclo después de la trasera del mismo lado (Gálvez-López 2011).
**Cómo aplicarlo:** usar `ciclo(u - fase)`, donde la fase es el instante de contacto. Revisar la
zancada contra L = 0,258 + 0,296·v (m, con v en m/s): la v1 daba pasos de la mitad del largo.
Hacer los ciclos en el lugar y guardar `accion["velocidad_mps"]` para que la escena avance el
armature a esa velocidad: así el pie apoyado queda quieto en el mundo.
