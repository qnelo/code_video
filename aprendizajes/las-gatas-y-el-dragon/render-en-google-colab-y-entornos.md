# Pipeline completo de render en Google Colab (T4 + Drive + rclone) y selección de entorno (Orange Pi, Pop!_OS, Colab)

**Contexto:** `proyectos/las-gatas-y-el-dragon` genera su escena 3D por código (`escena.py`) en esta
Orange Pi Linux ARM64 con Blender 5.0.1 sin GPU ni `libEGL.so.1`, donde Cycles CPU a 720p tarda
**109–152 s/cuadro** (horas por escena). Para acelerar los renders finales se montó un pipeline
reproducible hacia **Google Colab (GPU NVIDIA T4 + Google Drive persistente)** controlado desde esta
misma placa mediante `colab.sh` y `rclone`, coexistiendo con **local (Orange Pi)** y **Pop!_OS**.

**Causa y trampas clave descubiertas:**
1. **Enum `denoiser` vacío en ARM64:** en Blender 5.0.1 ARM64 sin OIDN/OptiX compilados,
   `scene.cycles.bl_rna.properties['denoiser'].enum_items` es `[]`. Asignar
   `scene.cycles.denoiser = 'OPTIX'` localmente lanza `TypeError`. Hay que verificar `enum_items`
   al exportar y activar `OPTIX` (con respaldo `CUDA`) + denoiser `OPTIX` mediante un script de
   arranque (`--python`) ya dentro del runtime x86_64 con GPU de Colab.
2. **Placeholders de 0 bytes en cortes de Colab:** con `use_placeholder = True` y
   `use_overwrite = False`, si Colab desconecta a mitad de un fotograma, deja un `.png` de `0 bytes`
   en Drive. Al reanudar, Blender ve el archivo existente y se salta ese cuadro. Hay que borrar todo
   `.png` de `0 bytes` antes de lanzar Blender.
3. **Escenas por código (`escena.py`):** no existe `.blend` previo en disco; hay que construir la
   escena en memoria, ejecutar `bpy.ops.file.pack_all()`, fijar `image_settings.media_type = 'IMAGE'`
   antes de `file_format = 'PNG'` (Blender 5.x) y guardar con `compress=True`.
4. **Salida en vivo en Jupyter/Colab:** `subprocess.run()` oculta el progreso por cuadro en la celda;
   usar `subprocess.Popen(..., stdout=PIPE, stderr=STDOUT)` imprimiendo línea a línea con `flush=True`.
5. **Autorización de `rclone` en placa headless (sin navegador local):** `rclone authorize "drive" --auth-no-open-browser`
   abre un listener en `http://127.0.0.1:53682/auth?state=...`. Haciendo `curl -sI` local a esa URL
   se obtiene el `Location: https://accounts.google.com/o/oauth2/auth?...` directo para abrir desde
   cualquier dispositivo (Pop!_OS, celular o tablet). Al aprobar, Google redirige a
   `http://127.0.0.1:53682/?state=...&code=...`; copiando esa URL y haciéndole `curl` local en la
   Orange Pi se completa el intercambio OAuth y se guarda el remoto con `rclone config create gdrive drive`.

**Cómo aplicarlo (procedimiento estándar):**

### 1. Conexión única de Google Drive en la placa (`rclone`)
Si `~/.local/bin/rclone` no está instalado o falta el remoto `gdrive:`:
1. Instala el binario ARM64 en `~/.local/bin/rclone` desde `https://downloads.rclone.org/rclone-current-linux-arm64.zip`.
2. Lanza `rclone authorize "drive" --auth-no-open-browser`, obtén el `Location:` de Google con `curl -sI` y abre ese enlace en cualquier navegador para autorizar.
3. Pasa la URL de retorno `http://127.0.0.1:53682/?state=...&code=...` a `curl` en la Orange Pi, extrae el token JSON y ejecuta:
   ```sh
   rclone config create gdrive drive scope=drive token="$TOKEN_JSON" --non-interactive
   chmod 600 ~/.config/rclone/rclone.conf
   rclone about gdrive:
   ```

### 2. Lanzar y gestionar el render autónomamente con `google-colab-cli` (sin abrir navegador)
Con el CLI oficial de Google Colab instalado en esta placa ARM64:
```sh
uv tool install --with keyrings.alt google-colab-cli
```
y configurado `~/.config/python_keyring/keyringrc.cfg` con `default-keyring=keyrings.alt.file.PlaintextKeyring` (necesario en Linux headless sin SecretService), basta autorizar una vez (`colab --auth=oauth2 whoami`) para operar VMs GPU 100 % desde terminal:
- **GPU más potente disponible en esta cuenta (`kmilo.wtf@gmail.com`):** **`--gpu L4`** (`NVIDIA L4`,
  24 GB VRAM Ada Lovelace con RT Cores, 12 vCPUs, 52 GB RAM, **`2,73 compute units/h`**). Probado:
  `H100` fue rechazada por entitlement del plan; `G4` y `A100` vencieron timeout sin asignación;
  `L4` asignó en segundos. Además de ser **3× más rápida que la `T4`**, cuesta **31 % menos compute
  units por cuadro** (`0,00458 u/cuadro` vs. `0,00660 u/cuadro`).
- `colab --auth=oauth2 new -s <sesion> --gpu L4` — levanta el runtime NVIDIA L4 (respaldo `--gpu T4`).
- `colab --auth=oauth2 exec -s <sesion> --timeout 120` — ejecuta código Python (el timeout por silencio por defecto es `30 s`; para procesos largos usa `--timeout` o lanza Blender detached con `start_new_session=True` escribiendo a `/content/render.log` mientras un hilo sincroniza PNGs > 0 bytes a `gdrive:` con `rclone`).
- `colab --auth=oauth2 usage` / `status -s <sesion>` / `stop -s <sesion>` — consulta saldo/consumo de compute units y libera la VM al terminar para no gastar saldo ocioso.

### 3. Preparar y subir cualquier proyecto a Google Colab (flujo híbrido Drive + Notebook)
Desde la raíz del repo:
```sh
# Exportar .blend empaquetado + generar render_blender_colab.ipynb + subir a Drive + obtener enlace directo
./colab.sh proyectos/las-gatas-y-el-dragon --subir

# También funciona con un .blend suelto o variantes (--720p, --muestras N, --escena N)
./colab.sh ruta/a/escena.blend --subir
```
El comando imprime el enlace directo de 1 clic (`https://colab.research.google.com/drive/<ID>`).
En Colab: seleccionar **Entorno de ejecución → GPU T4** y ejecutar las 3 celdas (`Ctrl+F9`).
Si la sesión se corta, basta volver a ejecutar las celdas para reanudar sin repetir cuadros.

### 3. Monitorear avance y velocidad desde la Orange Pi
```sh
./colab.sh proyectos/las-gatas-y-el-dragon --estado
```
Consulta `gdrive:BlenderColab/<proyecto>/frames/`, cuenta cuadros válidos vs placeholders vacíos y
calcula `s/cuadro` medio, reciente y `cuadros/h` para comparar con:
- **Google Colab `L4` optimizada (NVIDIA L4 24 GB + 12 vCPUs + 52 GB RAM, Cycles OPTIX 1080p, 32 muestras, 48k pelo + OIDN GPU + Persistent Data):** **`6,04 s/cuadro`** (`596 cuadros/h`, **~42 min** para toda la escena 1 en 1080p Full HD; **`2,73 u/h` → `0,00458 u/cuadro` → ~`1,92 compute units` por escena 1**). **Opción más rápida y más barata por cuadro en Colab.**
- **Google Colab `T4` optimizada (Tesla T4 15 GB + 2 vCPUs, Cycles OPTIX 1080p, 32 muestras, 48k pelo + OIDN GPU + Persistent Data):** **`18,01 s/cuadro`** (`200 cuadros/h`, ~**2 h 06 min** para escena 1; **`1,32 u/h` → `0,00660 u/cuadro` → ~`2,77 compute units` por escena 1**; sin optimizar tardaba `63,14 s/cuadro`, ver `optimizar-cycles-gpu-en-colab-t4.md`).
- **Máquina Pop!_OS (`ssh pop-os` → `qnelo@100.68.85.86`, repo `/home/qnelo/develop/personal/videos-por-codigo`, Ryzen 9 8945HS 16 hilos + Radeon 780M, EEVEE 720p):** **`7,94 s/cuadro`** (`453,4 cuadros/h`, **55,4 min** para toda la escena 1, costo `$0`).
- **Orange Pi 5 (local ARM64, Cycles CPU 720p, 24 muestras, sin denoiser):** ~`109,6 s/cuadro` (escena 1, ~12,8 h) a ~`151,8 s/cuadro` (escena 2).
