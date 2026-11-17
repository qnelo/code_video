# Un interior iluminado por una ventana queda oscuro en EEVEE: hace falta relleno, rebote falso y exposición

**Contexto:** el living (5 × 4 m) se ilumina solo con un sol que entra por una ventana de 1,5 × 1,2 m.
El primer render se veía casi negro, salvo el parche de sol en el piso.

**Causa:** EEVEE no acumula rebotes como Cycles. La sonda de volumen horneada
(`bpy.data.lightprobes.new(..., "VOLUME")` + `bpy.ops.object.lightprobe_cache_bake(subset="ALL")`)
sí hornea en `--background` (unos 4 s), pero por sí sola casi no aclara un cuarto con una sola
ventana. Además, el piso de madera oscura (`wood_floor`) absorbe mucha luz.

**Cómo aplicarlo:**
- Luz de área en la ventana apuntando al interior: unos 400 W para una ventana de ese tamaño, fría
  (0.75, 0.85, 1.0). Sepárala unos 25 cm del muro, porque pegada al alféizar deja una mancha en la
  pared.
- Rebote falso: una luz de área sobre el parche de sol, apuntando al techo (`rotation_euler.x = pi`),
  cálida, de unos 120 W y sin sombras (con sombra, el sofá dejaba una franja oscura en el muro).
  Ponla por encima de los personajes (aquí a 45 cm): a 5 cm del piso les iluminaba la cara desde
  abajo y las dejaba pálidas y con los ojos brillando. Una luz de área solo emite hacia su frente.
- Si el sol entra por detrás de los personajes, sus caras quedan a oscuras: agrega un relleno suave
  desde el lado de la cámara (área de 0.8 m, unos 3 W). Con 6 W, la gata negra se veía gris.
- `view_settings.exposure = 0.7`.
- Si hay un volumen de polvo para que se vea el rayo de sol, pon `volume_factor = 0` en el rebote y
  0.2 en el relleno. Si no, iluminan la niebla y queda un halo lechoso a ras de piso.
