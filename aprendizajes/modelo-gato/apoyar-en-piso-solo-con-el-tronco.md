# Para apoyar una pose echada en el piso, mide solo el tronco

**Contexto:** `apoyar_en_piso` (subir o bajar `cog` hasta que el punto más bajo toque Z = 0)
levantaba el gato sentado 25 cm.
**Causa:** el punto más bajo era la cola, todavía en reposo con la pelvis inclinada, o el talón
bajo el piso con el metatarso acostado. Las patas ya apoyan por sus objetivos IK, y la cola se posa
después.
**Cómo aplicarlo:** cuenta solo los vértices cuyo hueso dominante es columna, pelvis, cuello,
cabeza o muslo. Haz dos pasadas, porque al mover `cog` el IK reacomoda los muslos. Acuesta el
metatarso a -66° (no -76°) para que el corvejón quede a su radio sobre el piso.
