# Atlas `UVMap_Pelo` 100 % disjunto elimina mechones flotantes en `GeometryNodeDeformCurvesOnSurface`

**Contexto:** aun con `rest_position` presente y `smart_project` en la malla del gato, ~1,8 % de las
hebras (~236 de 14 000 muestreadas) quedaban congeladas en el aire (`desplazamiento = 0,0 mm`, hasta
206 mm fuera del cuerpo) en poses dinámicas como salto, galope, esfinge o rampante.

**Causa:** `smart_project` sobre zonas curvas (hombros, órbitas) genera triángulos que se solapan en
espacio UV (`2 hits` en la misma coordenada UV). El `ReverseUVSampler` interno de
`GeometryNodeDeformCurvesOnSurface` rechaza cualquier UV ambiguo sin error ni aviso y deja la curva
sin deformar en su posición de reposo. Además, si `rest_position` se guarda antes de un `Subsurf`
nivel 2, el encogimiento Catmull-Clark agrega ~3–5 mm de desfase.

**Cómo aplicarlo:**
1. Hornea un primer nivel de subdivisión limpio en la malla base y conserva `Subsurf` nivel 1 vivo con
   `uv_smooth = "NONE"`.
2. Crea un segundo mapa UV llamado `UVMap_Pelo` donde cada quad `q` ocupa su propia celda exclusiva en
   una grilla `M × M` con margen (14 %) y muestrea raíces con margen baricéntrico (5 %) apuntando
   `curves.surface_uv_map = "UVMap_Pelo"`.
3. Resultado medido con `BVHTree` en `reposo`, `esfinge`, `sentado`, `estiramiento` y `rampante`:
   **`0 / 16 000` hebras > 2 mm** (`max = 1,06 mm`, cero artefactos flotantes).
