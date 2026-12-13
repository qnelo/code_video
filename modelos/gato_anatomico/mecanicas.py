"""Capa 6 — Motor de Mecánicas Felinas (`mecanicas.py`): 16 Comportamientos Biomecánicos + Capa de Vida.

Controladores 100 % deterministas sobre `Rig_Gato_Anatomico` (compatibles con `--cuadro N`,
`Skin_Slide_Musculos`, Shape Keys PSD y CatFACS, `0` simulación inestable y `0` snaps FK/IK),
organizados según el etograma de *Felis catus* en 4 bloques temáticos:

**Bloque 1 · Locomoción y Grandes Saltos**
1. `mecanica_caminar` — Caminata *Direct Register* (`TR → DR → TL → DL`, `0,00 mm` sliding).
2. `mecanica_galope` — Galope rotatorio / carrera rápida con acordeón espinal y doble suspensión.
3. `mecanica_saltar` — Salto largo atlético (`0,82 m × 0,34 m`, carga profunda → vuelo extendido → aterrizaje).
4. `mecanica_salto_vertical` — Salto vertical alto (`0,54 m` de elevación, alcance superior y aterrizaje).

**Bloque 2 · Caza y Sigilo**
5. `mecanica_acecho` — Acecho sigiloso (*Stalking / Creep*, cuerpo raso, escápulas prominentes, pupilas dilatadas).
6. `mecanica_meneo_ataque` — Meneo de caderas (*Butt Wiggle*) + congelamiento + emboscada (*Pounce* `0,62 m`).
7. `mecanica_zarpazo` — Zarpazo / *Swatting & Batting* en trípode (gancho alto + barrido lateral).
8. `mecanica_esconderse` — Esconderse agazapado y asomarse (*Hide & Peek* con escaneo izquierda/derecha).

**Bloque 3 · Afilado de Garras, Estiramiento y Descanso**
9. `mecanica_afilar_vertical` — Afilado de garras vertical sobre rascador (bipedestación + 3 zarpazos alternos).
10. `mecanica_afilar_horizontal` — Afilado de garras horizontal sobre piso/alfombra (rasgado alterno rítmico).
11. `mecanica_estiramiento` — Estiramiento felino completo (*Front Bow Stretch* → arco *Cat-Camel*).
12. `mecanica_sentarse` — Transición continua parado → sentado clásico (curva en "J" + cola envolvente).

**Bloque 4 · Frotaciones y Comportamiento Social**
13. `mecanica_frotarse` — Frotación lateral (*Allorubbing / Bunting*): cola en `?` + onda craneocaudal en "C".
14. `mecanica_cabezazo` — Frotación de cabeza (*Head-bonk*): empuje con frente + *elevator butt* + mejilla y mentón.
15. `mecanica_frotarse_suelo` — Frotación en el suelo (*Social Roll*): rodar panza arriba frotando lomo y patas al aire.
16. `mecanica_amasar` — Amasar (*Kneading* / "hacer pan"): presiones rítmicas alternadas con `AU47`.

Incluye además `aplicar_capa_vida`, `capturar_estado_rig` / `interpolar_estado_rig` y `POSES_CORTOMETRAJE`.
"""
from __future__ import annotations

from contextlib import contextmanager
import math
from typing import Callable

import bpy
from mathutils import Euler, Quaternion, Vector

from . import anatomia as A
from . import poses_esqueleto as P


# ================================================================================================
# UTILIDADES MATEMÁTICAS DETERMINISTAS Y GESTIÓN DE ESTADO DEL RIG
# ================================================================================================
def _clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else float(x))


def _suave(a: float, b: float, x: float) -> float:
    if abs(b - a) < 1e-9:
        return 0.0
    t = _clamp01((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def _quinto(t: float) -> float:
    """Curva C2 quíntica (`0 -> 1` con velocidad y aceleración nulas en los extremos)."""
    t = _clamp01(t)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _vlerp(a: Vector, b: Vector, t: float) -> Vector:
    return a.lerp(b, t)


def _pulso(a: float, b: float, t: float, exp: float = 1.0) -> float:
    """Pulso sinusoidal suave C1 en `[a, b]` (0 fuera del tramo, 1 en el centro)."""
    if t <= a or t >= b or abs(b - a) < 1e-9:
        return 0.0
    return math.sin(math.pi * ((t - a) / (b - a))) ** exp


# Propiedades CatFACS por defecto (idempotentes para determinismo puro `--cuadro N`)
_PROPS_CATFACS_DEFAULT = (
    "EAD101_L", "EAD101_R", "EAD102_L", "EAD102_R", "EAD103_L", "EAD103_R",
    "EAD104_L", "EAD104_R", "EAD105_L", "EAD105_R", "EAD106_L", "EAD106_R",
    "EAD107_L", "EAD107_R",
    "AU9_nose_wrinkle", "AU10_upper_lip", "AU25_lips_part",
    "AU26_jaw_drop", "AU27_mouth_stretch", "AD81_chew",
    "AU200_whisker_fwd", "AU201_whisker_back", "AU202_whisker_down",
    "AU47_squint_L", "AU47_squint_R", "AU143_blink_L", "AU143_blink_R",
    "wide_eyes", "nictitating_L", "nictitating_R",
    "eye_pitch", "eye_yaw", "tongue_out", "tongue_curl",
)

# Altura estándar del pivote `paw_ball` cuando la pata apoya firme en `Z = 0`
Z_APOYO_PATA = 0.0120


@contextmanager
def _lote_pose(arm: bpy.types.Object):
    """Pausa modificadores pesados (GeoNodes/Subsurf) durante ediciones intermedias de huesos."""
    pausados = []
    for ob in bpy.data.objects:
        if ob.type != "MESH":
            continue
        for mod in ob.modifiers:
            if mod.name in ("Skin_Slide_Musculos", "Muscle_Bone_Wrap", "Subdivision", "CorrectiveSmooth") and mod.show_viewport:
                mod.show_viewport = False
                pausados.append(mod)
    try:
        yield
    finally:
        for mod in pausados:
            mod.show_viewport = True
        arm.update_tag()
        bpy.context.view_layer.update()


def reiniciar_estado_completo(arm: bpy.types.Object):
    """Restaura 100 % de huesos (quat + euler), switches IK y propiedades CatFACS para determinismo puro."""
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    arm["ik_front_L"] = 1.0
    arm["ik_front_R"] = 1.0
    arm["ik_back_L"] = 1.0
    arm["ik_back_R"] = 1.0
    arm["scapula_auto_track"] = 0.0
    for k in _PROPS_CATFACS_DEFAULT:
        if k in arm.keys():
            arm[k] = 0.0
    if "pupil_dilation" in arm.keys():
        arm["pupil_dilation"] = 0.35
    arm.update_tag()
    bpy.context.view_layer.update()


def capturar_estado_rig(arm: bpy.types.Object) -> dict:
    """Captura una instantánea completa de huesos pose + switches IK + propiedades CatFACS."""
    huesos = {}
    for pb in arm.pose.bones:
        huesos[pb.name] = (
            pb.location.copy(),
            pb.rotation_quaternion.copy(),
            pb.rotation_euler.copy(),
            pb.scale.copy(),
        )
    props = {}
    for k in ("ik_front_L", "ik_front_R", "ik_back_L", "ik_back_R", "scapula_auto_track", "pupil_dilation") + _PROPS_CATFACS_DEFAULT:
        if k in arm.keys():
            props[k] = float(arm[k])
    return {"huesos": huesos, "props": props}


def interpolar_estado_rig(arm: bpy.types.Object, snap_a: dict, snap_b: dict, u: float,
                          usar_quinto: bool = True):
    """Interpola con SLERP/LERP dos instantáneas de rig sin saltos ni *gimbal snaps*."""
    t = _quinto(u) if usar_quinto else _clamp01(u)
    ha, hb = snap_a["huesos"], snap_b["huesos"]
    for pb in arm.pose.bones:
        nm = pb.name
        if nm not in ha or nm not in hb:
            continue
        la, qa, ea, sa = ha[nm]
        lb, qb, eb, sb = hb[nm]
        pb.location = la.lerp(lb, t)
        if pb.rotation_mode == "QUATERNION":
            q_b = qb if qa.dot(qb) >= 0.0 else -qb
            pb.rotation_quaternion = qa.slerp(q_b, t)
        else:
            pb.rotation_euler = (
                _lerp(ea[0], eb[0], t),
                _lerp(ea[1], eb[1], t),
                _lerp(ea[2], eb[2], t),
            )
        pb.scale = sa.lerp(sb, t)
    pa, pb_p = snap_a["props"], snap_b["props"]
    for k in set(pa.keys()) | set(pb_p.keys()):
        arm[k] = _lerp(pa.get(k, 0.0), pb_p.get(k, 0.0), t)
    arm.update_tag()
    bpy.context.view_layer.update()


# ================================================================================================
# HELPERS ESFÉRICOS DE COLA (0 FLIPS DE 180° EN TODA MECÁNICA!)
# ================================================================================================
_PITCH_COLA_ALERTA = (-16.0, -22.0, -24.0, -20.0, -13.0, -4.0, 6.0, 14.0, 22.0, 30.0, 37.0, 44.0)


def _cola_esferica(pitches_deg: list[float] | tuple[float, ...],
                   yaws_deg: list[float] | tuple[float, ...] | None = None) -> list[tuple[float, float, float]]:
    """Genera 12 direcciones unitarias de cola desde ángulos (pitch sagital, yaw lateral)."""
    if yaws_deg is None:
        yaws_deg = (0.0,) * 12
    dirs = []
    for p_d, y_d in zip(pitches_deg, yaws_deg):
        pr = math.radians(p_d)
        yr = math.radians(y_d)
        cp = math.cos(pr)
        v = Vector((cp * math.sin(yr), cp * math.cos(yr), math.sin(pr)))
        if v.length > 1e-6:
            v.normalize()
        dirs.append((v.x, v.y, v.z))
    return dirs


def _cola_envolver_suave(u_cola: float, lado: float = 1.0) -> list[tuple[float, float, float]]:
    """Interpola la cola en ángulos esféricos (yaw alrededor de lado*+X) de alerta -> sentada sin flip 180°."""
    pitch_sent = (-10.0, -4.0, -1.0, 1.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0)
    yaw_sent   = (22.0, 42.0, 62.0, 82.0, 98.0, 112.0, 124.0, 134.0, 142.0, 148.0, 154.0, 158.0)
    pitches = [_lerp(_PITCH_COLA_ALERTA[i], pitch_sent[i], u_cola) for i in range(12)]
    yaws = [lado * _lerp(0.0, yaw_sent[i], u_cola) for i in range(12)]
    return _cola_esferica(pitches, yaws)


def _cola_interrogacion_suave(u_cola: float, empuje_lat: float = 0.0) -> list[tuple[float, float, float]]:
    """Eleva la cola en ángulos sagitales suaves (sin singularidad vertical 180° ni picos > 16°/paso)."""
    pitch_q = (54.0, 68.0, 76.0, 82.0, 86.0, 90.0, 96.0, 104.0, 112.0, 120.0, 127.0, 132.0)
    dirs = []
    for i in range(12):
        ang = math.radians(_lerp(_PITCH_COLA_ALERTA[i], pitch_q[i], u_cola))
        vx = empuje_lat * (1.0 - i / 14.0)
        v = Vector((vx, math.cos(ang), math.sin(ang))).normalized()
        dirs.append((v.x, v.y, v.z))
    return dirs


def _cola_baja_ondulante(u_baja: float, fase_tip: float = 0.0, amp_tip: float = 20.0) -> list[tuple[float, float, float]]:
    """Cola baja de acecho/caza paralela al suelo con crispación viva en la punta."""
    pitch_low = (-26.0, -20.0, -10.0, -2.0, 2.0, 3.0, 4.0, 5.0, 7.0, 9.0, 12.0, 15.0)
    pitches = [_lerp(_PITCH_COLA_ALERTA[i], pitch_low[i], u_baja) for i in range(12)]
    yaws = [u_baja * amp_tip * ((i / 11.0) ** 1.6) * math.sin(fase_tip - 0.5 * i) for i in range(12)]
    return _cola_esferica(pitches, yaws)


def _set_prop(arm: bpy.types.Object, nombre: str, valor: float):
    if nombre in arm.keys():
        arm[nombre] = float(valor)


# ================================================================================================
# CAPA DE VIDA ADITIVA (RESPIRACIÓN, PARPADEO, OREJAS, MIRADA — SIN ROMPER APOYOS!)
# ================================================================================================
def aplicar_capa_vida(arm: bpy.types.Object,
                      tiempo_seg: float,
                      intensidad: float = 1.0,
                      mirada: tuple[float, float] = (0.0, 0.0),
                      parpadeo: bool = True,
                      orejas_extra: float = 1.0):
    """Superpone micro-movimiento orgánico determinista sin mover jamás las patas apoyadas."""
    if intensidad <= 1e-4:
        return

    resp = math.sin(2.0 * math.pi * 0.45 * tiempo_seg)
    P.rotar_local(arm, "spine_thoracic_2", rx=0.65 * intensidad * resp)
    P.rotar_local(arm, "spine_thoracic_4", rx=-0.55 * intensidad * resp)
    cola_tip = math.sin(2.0 * math.pi * 0.65 * tiempo_seg + 0.7)
    for idx_t in (10, 11, 12):
        P.rotar_local(arm, f"tail_{idx_t:02d}", rz=2.2 * intensidad * cola_tip)

    if orejas_extra > 0.0:
        esc_l = 0.06 * intensidad * orejas_extra * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.28 * tiempo_seg))
        esc_r = 0.06 * intensidad * orejas_extra * (0.5 + 0.5 * math.sin(2.0 * math.pi * 0.28 * tiempo_seg + 1.4))
        if "EAD101_L" in arm.keys():
            arm["EAD101_L"] = min(1.0, float(arm["EAD101_L"]) + esc_l)
            arm["EAD101_R"] = min(1.0, float(arm["EAD101_R"]) + esc_r)

    if parpadeo and "AU143_blink_L" in arm.keys():
        ciclo_p = (tiempo_seg + 0.8) % 3.4
        if ciclo_p < 0.18:
            b = math.sin(math.pi * (ciclo_p / 0.18)) ** 1.4 * intensidad
            arm["AU143_blink_L"] = max(float(arm["AU143_blink_L"]), b)
            arm["AU143_blink_R"] = max(float(arm["AU143_blink_R"]), b)

    if "eye_yaw" in arm.keys():
        arm["eye_yaw"] = max(-1.0, min(1.0, mirada[0] + 0.08 * intensidad * math.sin(2.0 * math.pi * 0.22 * tiempo_seg)))
    if "eye_pitch" in arm.keys():
        arm["eye_pitch"] = max(-1.0, min(1.0, mirada[1]))

    arm.update_tag()
    bpy.context.view_layer.update()


# ================================================================================================
# BLOQUE 1 · LOCOMOCIÓN Y GRANDES SALTOS (CAMINAR · GALOPE · SALTO LARGO · SALTO VERTICAL)
# ================================================================================================
def mecanica_caminar(arm: bpy.types.Object,
                     fase_ciclo: float,
                     stride: float = 0.22,
                     y_origen: float = 0.0,
                     z_piso: float = 0.0,
                     vida: bool = True) -> dict:
    """1 · Caminata felina *Direct Register* determinista (`0,00 mm` de *foot sliding*)."""
    with _lote_pose(arm):
        return _mecanica_caminar_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida)


def _mecanica_caminar_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)

    beta = 0.68
    z_ap = z_piso + Z_APOYO_PATA
    y_root = y_origen - stride * fase_ciclo
    P.mover_a(arm, "root", Vector((0.0, y_root, z_piso)))

    th = 2.0 * math.pi * fase_ciclo
    cog_x = 0.0085 * math.sin(th)
    cog_z = 0.212 + 0.0045 * math.cos(2.0 * th)
    P.mover_a(arm, "cog", Vector((cog_x, y_root + 0.015, z_piso + cog_z)),
              rx=1.2 * math.sin(2.0 * th), ry=-2.8 * math.sin(th), rz=3.8 * math.cos(th))

    P.curvar_columna(
        arm,
        flex_lum=2.2 + 1.8 * math.cos(2.0 * th),
        flex_tor=-1.2 - 1.2 * math.cos(2.0 * th),
        lat_lum=-6.5 * math.cos(th),
        lat_tor=6.0 * math.cos(th),
        twist_lum=-2.5 * math.sin(th),
        twist_tor=4.5 * math.sin(th),
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=-3.5 - 1.2 * math.cos(2.0 * th),
        yaw_cuello=-3.5 * math.cos(th),
        roll_cuello=1.8 * math.sin(th),
        pitch_cabeza=4.5 + 1.0 * math.cos(2.0 * th),
        yaw_cabeza=-1.8 * math.cos(th),
        roll_cabeza=1.2 * math.sin(th),
    )
    P.poner_orejas(arm, yaw_out=-6.0, pitch_back=-4.0)

    especs = [
        ("back",  ".R", -1, 0.00, A.PATA_TRAS_L["paw_ball"].x, A.PATA_TRAS_L["paw_ball"].y, 0.022),
        ("front", ".R", -1, 0.25, A.PATA_DEL_L["paw_ball"].x,  A.PATA_DEL_L["paw_ball"].y,  0.024),
        ("back",  ".L",  1, 0.50, A.PATA_TRAS_L["paw_ball"].x, A.PATA_TRAS_L["paw_ball"].y, 0.022),
        ("front", ".L",  1, 0.75, A.PATA_DEL_L["paw_ball"].x,  A.PATA_DEL_L["paw_ball"].y,  0.024),
    ]
    contactos: dict[str, bool] = {}
    for tipo, suf, signo, phi, x_base, y_rest, h_lift in especs:
        p_cyc = fase_ciclo + phi
        k = math.floor(p_cyc)
        s = p_cyc - k
        y_td_k = y_origen - stride * (k - phi) + y_rest - 0.5 * beta * stride
        y_td_next = y_td_k - stride
        x_pata = signo * (x_base - 0.0035)

        if s <= beta:
            en_apoyo = True
            y_w, z_w = y_td_k, z_ap
            u_st = s / beta
            paw_rx = 0.0
            piv_rx = _lerp(-6.0, 14.0, _suave(0.10, 0.95, u_st))
        else:
            en_apoyo = False
            w = (s - beta) / (1.0 - beta)
            y_w = _lerp(y_td_k, y_td_next, _quinto(w))
            arco = math.sin(math.pi * w)
            z_w = z_ap + h_lift * (arco ** 1.35)
            paw_rx = 14.0 * math.sin(math.pi * w) * (1.0 - 1.6 * w)
            piv_rx = 14.0 * (1.0 - _quinto(w)) - 20.0 * (arco ** 1.1)

        nom_ctrl = f"ik_paw_{tipo}{suf}"
        nom_piv = f"ctrl_{'wrist' if tipo == 'front' else 'hock'}_pivot{suf}"
        P.mover_a(arm, nom_ctrl, Vector((x_pata, y_w, z_w)), rx=paw_rx)
        P.rotar(arm, nom_piv, "X", piv_rx)
        contactos[nom_ctrl] = en_apoyo

        if tipo == "front":
            avance_norm = max(-1.0, min(1.0, ((y_root + y_rest) - y_w) / max(0.5 * beta * stride, 1e-4)))
            P.mover_escapula(
                arm, suf,
                dx=-signo * 0.0015 * max(0.0, -avance_norm),
                dy=-0.0045 * avance_norm,
                dz=0.0028 * abs(avance_norm) + (0.0020 if not en_apoyo else 0.0),
                rx=-5.0 * avance_norm,
            )

    cola_walk = []
    for i in range(12):
        u_t = i / 11.0
        ond = 0.14 * math.sin(th - 1.8 * u_t)
        v = Vector((ond, 0.96, 0.12 + 0.16 * u_t)).normalized()
        cola_walk.append((v.x, v.y, v.z))
    P.poner_cola_dirs(arm, cola_walk)

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=fase_ciclo * 1.15, intensidad=0.75)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_piso}


def mecanica_galope(arm: bpy.types.Object,
                    fase_ciclo: float,
                    stride: float = 0.28,
                    y_origen: float = 0.0,
                    z_piso: float = 0.0,
                    vida: bool = True) -> dict:
    """2 · Galope rotatorio felino (carrera rápida con acordeón espinal y fases de suspensión)."""
    with _lote_pose(arm):
        return _mecanica_galope_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida)


def _mecanica_galope_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)

    beta = 0.48
    z_ap = z_piso + Z_APOYO_PATA
    y_root = y_origen - stride * fase_ciclo

    th = 2.0 * math.pi * fase_ciclo
    # Acordeón: recogida (+1) al cruzar patas bajo vientre (u~0.85), extensión (-1) en vuelo aéreo (u~0.35)
    acordeon = math.cos(th + 0.85)
    vuelo_z = 0.004 * (0.5 + 0.5 * math.sin(th - 0.35))
    z_root = z_piso + vuelo_z
    P.mover_a(arm, "root", Vector((0.0, y_root, z_root)))

    # Baja ligeramente el COG en extensión para mantener 100 % alcance IK en apoyo delantero (0,00 mm sliding!)
    cog_z = 0.184 + 0.012 * acordeon
    cog_rx = -4.0 * math.sin(th - 0.15) + 5.0 * max(0.0, -acordeon)
    cog_ry = 3.0 * math.sin(th)
    P.mover_a(arm, "cog", Vector((0.0, y_root + 0.015, z_root + cog_z)), rx=cog_rx, ry=cog_ry)

    P.curvar_columna(
        arm,
        flex_lum=15.0 * acordeon,
        flex_tor=6.0 * acordeon - 2.0,
        lat_lum=3.5 * math.sin(th),
        lat_tor=-3.5 * math.sin(th),
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=-5.0 - 5.0 * acordeon + 0.4 * cog_rx,
        pitch_cabeza=5.0 + 4.0 * acordeon - 0.4 * cog_rx,
    )
    P.poner_orejas(arm, yaw_out=6.0, pitch_back=10.0)
    _set_prop(arm, "pupil_dilation", 0.65)

    especs = [
        ("back",  ".R", -1, 0.00, A.PATA_TRAS_L["paw_ball"].x, A.PATA_TRAS_L["paw_ball"].y, 0.044),
        ("back",  ".L",  1, 0.14, A.PATA_TRAS_L["paw_ball"].x, A.PATA_TRAS_L["paw_ball"].y, 0.044),
        ("front", ".L",  1, 0.48, A.PATA_DEL_L["paw_ball"].x,  A.PATA_DEL_L["paw_ball"].y,  0.048),
        ("front", ".R", -1, 0.62, A.PATA_DEL_L["paw_ball"].x,  A.PATA_DEL_L["paw_ball"].y,  0.048),
    ]
    contactos: dict[str, bool] = {}
    for tipo, suf, signo, phi, x_base, y_rest, h_lift in especs:
        p_cyc = fase_ciclo + phi
        k = math.floor(p_cyc)
        s = p_cyc - k
        y_td_k = y_origen - stride * (k - phi) + y_rest - 0.5 * beta * stride
        y_td_next = y_td_k - stride
        x_pata = signo * (x_base - 0.002)

        if s <= beta:
            en_apoyo = True
            y_w, z_w = y_td_k, z_ap
            u_st = s / beta
            paw_rx = 0.0
            if tipo == "front":
                piv_rx = _lerp(-24.0, 10.0, _suave(0.08, 0.95, u_st))
            else:
                piv_rx = _lerp(-10.0, 10.0, _suave(0.08, 0.95, u_st))
        else:
            en_apoyo = False
            w = (s - beta) / (1.0 - beta)
            s_w = math.sin(math.pi * w)
            qw = _quinto(w)
            y_base = _lerp(y_td_k, y_td_next, qw)
            reach = (-0.024 if tipo == "front" else 0.024) * math.sin(2.0 * math.pi * w)
            y_w = y_base + reach
            z_w = z_ap + vuelo_z * 0.4 + h_lift * (s_w ** 1.35)
            paw_rx = 16.0 * s_w
            if tipo == "front":
                piv_rx = _lerp(10.0, -24.0, qw) - 18.0 * s_w
            else:
                piv_rx = _lerp(10.0, -10.0, qw) - 16.0 * s_w

        nom_ctrl = f"ik_paw_{tipo}{suf}"
        nom_piv = f"ctrl_{'wrist' if tipo == 'front' else 'hock'}_pivot{suf}"
        P.mover_a(arm, nom_ctrl, Vector((x_pata, y_w, z_w)), rx=paw_rx)
        P.rotar(arm, nom_piv, "X", piv_rx)
        if tipo == "front":
            P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.036, y_w + 0.16, max(z_piso + 0.12, z_w + 0.11))))
            avance_n = max(-1.0, min(1.0, ((y_root + y_rest) - y_w) / 0.12))
            P.mover_escapula(arm, suf, dy=-0.004 * avance_n, dz=0.004 * abs(avance_n), rx=-5.0 * avance_n)
        else:
            P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.050, y_w - 0.19, max(z_piso + 0.12, z_w + 0.12))))
        contactos[nom_ctrl] = en_apoyo

    pitches_g = [4.0 + 10.0 * math.sin(th - 0.35 * i) for i in range(12)]
    P.poner_cola_dirs(arm, _cola_esferica(pitches_g))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=fase_ciclo * 0.9, intensidad=0.45, parpadeo=False)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_root}


def mecanica_saltar(arm: bpy.types.Object,
                    t: float,
                    y_origen: float = 0.0,
                    distancia: float = 0.82,
                    altura: float = 0.34,
                    z_piso: float = 0.0,
                    vida: bool = True) -> dict:
    """3 · Salto largo atlético en 4 fases (`0,82 m × 0,34 m`, IK continuo, `0,00 mm` foot sliding)."""
    with _lote_pose(arm):
        return _mecanica_saltar_impl(arm, t, y_origen, distancia, altura, z_piso, vida)


def _mecanica_saltar_impl(arm, t, y_origen, distancia, altura, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA

    xf, yf0 = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb0 = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    yf1 = yf0 - distancia
    yb1 = yb0 - distancia

    # 4 fases continuas: Carga [0..0.28] -> Impulso [0.28..0.40] -> Gran Vuelo [0.40..0.76] -> Aterrizaje [0.76..1.0]
    u_carga = _quinto(_suave(0.00, 0.26, t)) * (1.0 - _quinto(_suave(0.26, 0.42, t)))
    u_imp = _quinto(_suave(0.26, 0.42, t)) * (1.0 - _quinto(_suave(0.42, 0.60, t)))
    u_vuelo = _clamp01((t - 0.38) / (0.76 - 0.38)) if 0.38 <= t <= 0.76 else (0.0 if t < 0.38 else 1.0)
    u_amort = _pulso(0.76, 0.98, t, exp=1.1)

    u_horiz = _quinto(_suave(0.35, 0.76, t))
    y_root = y_origen - distancia * u_horiz

    z_parab = altura * (math.sin(math.pi * u_vuelo) ** 1.50) if 0.38 <= t <= 0.76 else 0.0
    z_root = z_piso + z_parab
    P.mover_a(arm, "root", Vector((0.0, y_root, z_root)))

    en_pico = math.sin(math.pi * u_vuelo) if 0.38 <= t <= 0.76 else 0.0
    cog_dy = 0.015 + 0.014 * u_carga - 0.014 * en_pico + 0.005 * u_amort
    cog_z = 0.215 - 0.044 * u_carga + 0.010 * u_imp - 0.028 * u_amort
    if t < 0.26:
        cog_rx = -4.0 * _quinto(t / 0.26)
    elif t < 0.46:
        cog_rx = _lerp(-4.0, -24.0, _quinto((t - 0.26) / 0.20))
    elif t < 0.76:
        cog_rx = _lerp(-24.0, 10.0, _quinto((t - 0.46) / 0.30))
    else:
        cog_rx = _lerp(10.0, 0.0, _quinto((t - 0.76) / 0.24))
    P.mover_a(arm, "cog", Vector((0.0, y_root + cog_dy, z_root + cog_z)), rx=cog_rx)

    P.curvar_columna(
        arm,
        flex_lum=12.0 * u_carga - 18.0 * en_pico + 8.0 * u_amort,
        flex_tor=-4.0 * u_carga - 11.0 * en_pico + 4.0 * u_amort,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=12.0 * u_carga + 14.0 * en_pico - 7.0 * u_amort,
        pitch_cabeza=-10.0 * u_carga - 9.0 * en_pico + 5.0 * u_amort,
    )
    P.poner_orejas(arm, yaw_out=-12.0 * u_carga + 10.0 * en_pico, pitch_back=-6.0 * u_carga + 10.0 * en_pico)
    _set_prop(arm, "pupil_dilation", 0.35 + 0.45 * max(u_carga, en_pico))

    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_escapula(
            arm, suf,
            dy=-0.004 * u_carga - 0.006 * en_pico + 0.003 * u_amort,
            dz=0.006 * u_carga + 0.004 * en_pico + 0.008 * u_amort,
            rx=6.0 * u_carga - 6.0 * en_pico + 6.0 * u_amort,
        )
        if t <= 0.28:
            pos_f = Vector((signo * xf, yf0, z_ap))
            rx_f, piv_f, en_ap = 0.0, -9.0 * u_carga, True
        elif t >= 0.76:
            pos_f = Vector((signo * xf, yf1, z_ap))
            rx_f, piv_f, en_ap = 0.0, -9.0 * u_amort, True
        else:
            wf = (t - 0.28) / (0.76 - 0.28)
            s_wf = math.sin(math.pi * wf)
            y_base = _lerp(yf0, yf1, _quinto(wf))
            y_f = _lerp(y_base, y_root + A.PATA_DEL_L["paw_ball"].y - 0.125 * s_wf, 0.86 * s_wf)
            dz_pitch_sh = max(0.0, -0.155 * math.sin(math.radians(cog_rx)))
            z_f_air = z_ap + z_parab + (dz_pitch_sh + 0.056) * (s_wf ** 1.45)
            pos_f = Vector((signo * xf, y_f, z_f_air))
            rx_f = 24.0 * s_wf * (1.0 - 0.35 * wf)
            piv_f = -26.0 * s_wf
            en_ap = False

        P.mover_a(arm, f"ik_paw_front{suf}", pos_f, rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((
            signo * 0.038, pos_f.y + 0.165, max(z_piso + 0.125, pos_f.z + 0.115),
        )))
        contactos[f"ik_paw_front{suf}"] = en_ap

    for suf, signo in ((".L", 1), (".R", -1)):
        if t <= 0.38:
            pos_b = Vector((signo * xb, yb0, z_ap))
            rx_b = 0.0
            piv_b = -22.0 * u_carga + 14.0 * _suave(0.28, 0.38, t)
            en_ap = True
        elif t >= 0.80:
            pos_b = Vector((signo * xb, yb1, z_ap))
            rx_b = 0.0
            piv_b = -12.0 * u_amort
            en_ap = True
        else:
            wb = (t - 0.38) / (0.80 - 0.38)
            s_wb = math.sin(math.pi * wb)
            y_base = _lerp(yb0, yb1, _quinto(wb))
            ext_atras = 0.118 * math.sin(math.pi * min(1.0, wb * 1.15)) * (1.0 - 0.55 * wb)
            y_b = _lerp(y_base, y_root + A.PATA_TRAS_L["paw_ball"].y + ext_atras, 0.84 * s_wb)
            z_b_air = z_ap + z_parab + 0.050 * (s_wb ** 1.35)
            pos_b = Vector((signo * xb, y_b, z_b_air))
            rx_b = 30.0 * s_wb * (1.0 - 0.40 * wb)
            piv_b = 26.0 * s_wb * (1.0 - 0.50 * wb) + 12.0 * (1.0 - _quinto(wb)) - 10.0 * _quinto(wb) * u_amort
            en_ap = False

        P.mover_a(arm, f"ik_paw_back{suf}", pos_b, rx=rx_b)
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", piv_b)
        P.mover_a(arm, f"pole_knee{suf}", Vector((
            signo * _lerp(0.048, 0.068, u_carga), pos_b.y - 0.20, max(z_piso + 0.120, pos_b.z + 0.130),
        )))
        contactos[f"ik_paw_back{suf}"] = en_ap

    pitches_s = [_lerp(_PITCH_COLA_ALERTA[i], 2.0 - 3.0 * (i / 11.0), en_pico) + 14.0 * u_amort * (i / 11.0) for i in range(12)]
    P.poner_cola_dirs(arm, _cola_esferica(pitches_s))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.6, intensidad=0.50, parpadeo=False)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_root}


def mecanica_salto_vertical(arm: bpy.types.Object,
                            t: float,
                            y_origen: float = 0.0,
                            altura: float = 0.54,
                            avance: float = 0.20,
                            z_piso: float = 0.0,
                            vida: bool = True) -> dict:
    """4 · Salto vertical alto (`0,54 m` de elevación libre, despegue a 48° y aterrizaje amortiguado)."""
    with _lote_pose(arm):
        return _mecanica_salto_vertical_impl(arm, t, y_origen, altura, avance, z_piso, vida)


def _mecanica_salto_vertical_impl(arm, t, y_origen, altura, avance, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA

    xf, yf0 = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb0 = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    yf1, yb1 = yf0 - avance, yb0 - avance

    u_carga = _quinto(_suave(0.00, 0.26, t)) * (1.0 - _quinto(_suave(0.26, 0.42, t)))
    u_vuelo = _clamp01((t - 0.38) / (0.78 - 0.38)) if 0.38 <= t <= 0.78 else (0.0 if t < 0.38 else 1.0)
    u_amort = _pulso(0.78, 0.98, t, exp=1.1)
    en_pico = math.sin(math.pi * u_vuelo) if 0.38 <= t <= 0.78 else 0.0

    y_root = y_origen - avance * _quinto(_suave(0.32, 0.78, t))
    z_parab = altura * (math.sin(math.pi * u_vuelo) ** 1.45) if 0.38 <= t <= 0.78 else 0.0
    z_root = z_piso + z_parab
    P.mover_a(arm, "root", Vector((0.0, y_root, z_root)))

    # Carga en cuclillas mirando arriba -> despegue casi vertical (-48°) -> nivelación aérea -> caída amortiguada
    cog_z = 0.215 - 0.046 * u_carga + 0.022 * _pulso(0.26, 0.56, t) - 0.030 * u_amort
    if t < 0.26:
        cog_rx = -10.0 * _quinto(t / 0.26)
    elif t < 0.48:
        cog_rx = _lerp(-10.0, -48.0, _quinto((t - 0.26) / 0.22))
    elif t < 0.78:
        cog_rx = _lerp(-48.0, 12.0, _quinto((t - 0.48) / 0.30))
    else:
        cog_rx = _lerp(12.0, 0.0, _quinto((t - 0.78) / 0.22))
    P.mover_a(arm, "cog", Vector((0.0, y_root + 0.016 + 0.012 * u_carga, z_root + cog_z)), rx=cog_rx)

    P.curvar_columna(
        arm,
        flex_lum=15.0 * u_carga - 18.0 * en_pico + 10.0 * u_amort,
        flex_tor=-4.0 * u_carga - 10.0 * en_pico + 4.0 * u_amort,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=-16.0 * u_carga + 10.0 * en_pico - 6.0 * u_amort,
        pitch_cabeza=-16.0 * u_carga + 12.0 * en_pico + 4.0 * u_amort,
    )
    P.poner_orejas(arm, yaw_out=-14.0 * u_carga + 8.0 * en_pico, pitch_back=-8.0 * u_carga + 8.0 * en_pico)
    _set_prop(arm, "pupil_dilation", 0.40 + 0.45 * max(u_carga, en_pico))

    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_escapula(arm, suf, dy=-0.005 * u_carga - 0.005 * en_pico,
                         dz=0.008 * u_carga + 0.008 * u_amort, rx=6.0 * u_carga - 6.0 * en_pico)
        if t <= 0.26:
            pos_f = Vector((signo * xf, yf0, z_ap))
            rx_f, piv_f, en_ap = 0.0, -28.0 * u_carga, True
        elif t >= 0.76:
            pos_f = Vector((signo * xf, yf1, z_ap))
            rx_f, piv_f, en_ap = 0.0, -24.0 * u_amort, True
        else:
            wf = (t - 0.26) / (0.76 - 0.26)
            s_wf = math.sin(math.pi * wf)
            y_base = _lerp(yf0, yf1, _quinto(wf))
            sube = max(0.0, math.sin(math.pi * min(1.0, wf * 1.45)))
            y_f = _lerp(y_base, y_root + A.PATA_DEL_L["paw_ball"].y - 0.064 * s_wf, 0.85 * s_wf)
            dz_up = max(0.0, -0.175 * math.sin(math.radians(cog_rx))) + 0.072 * sube
            z_f = z_ap + z_parab + dz_up * (s_wf ** 1.35)
            pos_f = Vector((signo * xf, y_f, z_f))
            rx_f = 16.0 * s_wf * (1.0 - 0.4 * wf)
            piv_f = -28.0 * u_carga - 68.0 * sube - 24.0 * s_wf * (1.0 - sube)
            en_ap = False

        P.mover_a(arm, f"ik_paw_front{suf}", pos_f, rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.038, pos_f.y + 0.16, max(z_piso + 0.12, pos_f.z + 0.08))))
        contactos[f"ik_paw_front{suf}"] = en_ap

    for suf, signo in ((".L", 1), (".R", -1)):
        if t <= 0.38:
            pos_b = Vector((signo * xb, yb0, z_ap))
            rx_b, piv_b, en_ap = 0.0, -30.0 * u_carga + 18.0 * _suave(0.28, 0.38, t), True
        elif t >= 0.80:
            pos_b = Vector((signo * xb, yb1, z_ap))
            rx_b, piv_b, en_ap = 0.0, -16.0 * u_amort, True
        else:
            wb = (t - 0.38) / (0.80 - 0.38)
            s_wb = math.sin(math.pi * wb)
            y_base = _lerp(yb0, yb1, _quinto(wb))
            # Patas traseras colgadas-extendidas bajo el cuerpo en el ápice vertical
            y_b = _lerp(y_base, y_root + A.PATA_TRAS_L["paw_ball"].y + 0.065 * s_wb * (1.0 - 0.6 * wb), 0.80 * s_wb)
            z_b = z_ap + z_parab * 0.88 + 0.030 * (s_wb ** 1.3)
            pos_b = Vector((signo * xb, y_b, max(z_ap + 0.01, z_b)))
            rx_b = 30.0 * s_wb * (1.0 - 0.45 * wb)
            piv_b = 26.0 * s_wb * (1.0 - 0.55 * wb) + 14.0 * (1.0 - _quinto(wb))
            en_ap = False

        P.mover_a(arm, f"ik_paw_back{suf}", pos_b, rx=rx_b)
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", piv_b)
        P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.055, pos_b.y - 0.19, max(z_piso + 0.12, pos_b.z + 0.12))))
        contactos[f"ik_paw_back{suf}"] = en_ap

    pitches_v = [_lerp(_PITCH_COLA_ALERTA[i], -32.0 + 30.0 * (i / 11.0), en_pico) for i in range(12)]
    P.poner_cola_dirs(arm, _cola_esferica(pitches_v))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.6, intensidad=0.45, parpadeo=False)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_root}


# ================================================================================================
# BLOQUE 2 · CAZA Y SIGILO (ACECHO · MENEO + EMBOSCADA · ZARPAZO · ESCONDERSE Y ASOMARSE)
# ================================================================================================
def mecanica_acecho(arm: bpy.types.Object,
                    fase_ciclo: float,
                    stride: float = 0.18,
                    y_origen: float = 0.0,
                    z_piso: float = 0.0,
                    vida: bool = True) -> dict:
    """5 · Acecho sigiloso (*Stalking / Creep*): cuerpo raso, escápulas prominentes, paso silencioso."""
    with _lote_pose(arm):
        return _mecanica_acecho_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida)


def _mecanica_acecho_impl(arm, fase_ciclo, stride, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)

    beta = 0.76  # paso muy lento y sigiloso (3 patas siempre en contacto!)
    z_ap = z_piso + Z_APOYO_PATA
    y_root = y_origen - stride * fase_ciclo
    P.mover_a(arm, "root", Vector((0.0, y_root, z_piso)))

    th = 2.0 * math.pi * fase_ciclo
    P.mover_a(arm, "cog", Vector((0.005 * math.sin(th), y_root + 0.014, z_piso + 0.170 + 0.002 * math.cos(2.0 * th))),
              rx=2.5 + 0.8 * math.sin(2.0 * th), ry=-1.8 * math.sin(th), rz=2.5 * math.cos(th))

    P.curvar_columna(
        arm,
        flex_lum=5.0 + 1.5 * math.cos(2.0 * th),
        flex_tor=-4.0,
        lat_lum=-5.5 * math.cos(th),
        lat_tor=5.5 * math.cos(th),
    )
    # Cabeza fija como giroscopio clavada sobre la presa, pupilas muy dilatadas y orejas adelante!
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=22.0,
        yaw_cuello=-2.5 * math.cos(th),
        pitch_cabeza=-23.0,
        yaw_cabeza=-1.5 * math.cos(th),
    )
    P.poner_orejas(arm, yaw_out=-16.0, pitch_back=-10.0)
    _set_prop(arm, "EAD101_L", 0.82)
    _set_prop(arm, "EAD101_R", 0.82)
    _set_prop(arm, "pupil_dilation", 0.88)
    _set_prop(arm, "AU200_whisker_fwd", 0.70)

    especs = [
        ("back",  ".R", -1, 0.00, A.PATA_TRAS_L["paw_ball"].x + 0.006, A.PATA_TRAS_L["paw_ball"].y - 0.006, 0.015),
        ("front", ".R", -1, 0.25, A.PATA_DEL_L["paw_ball"].x + 0.003,  A.PATA_DEL_L["paw_ball"].y - 0.010,  0.016),
        ("back",  ".L",  1, 0.50, A.PATA_TRAS_L["paw_ball"].x + 0.006, A.PATA_TRAS_L["paw_ball"].y - 0.006, 0.015),
        ("front", ".L",  1, 0.75, A.PATA_DEL_L["paw_ball"].x + 0.003,  A.PATA_DEL_L["paw_ball"].y - 0.010,  0.016),
    ]
    contactos: dict[str, bool] = {}
    for tipo, suf, signo, phi, x_base, y_rest, h_lift in especs:
        p_cyc = fase_ciclo + phi
        k = math.floor(p_cyc)
        s = p_cyc - k
        y_td_k = y_origen - stride * (k - phi) + y_rest - 0.5 * beta * stride
        y_td_next = y_td_k - stride
        x_pata = signo * x_base

        if s <= beta:
            en_apoyo = True
            y_w, z_w = y_td_k, z_ap
            paw_rx = 0.0
            piv_rx = -36.0 if tipo == "front" else -18.0
        else:
            en_apoyo = False
            w = (s - beta) / (1.0 - beta)
            y_w = _lerp(y_td_k, y_td_next, _quinto(w))
            arco = math.sin(math.pi * w)
            z_w = z_ap + h_lift * (arco ** 1.4)
            paw_rx = 10.0 * arco
            piv_rx = (-38.0 if tipo == "front" else -20.0) - 8.0 * arco

        nom_ctrl = f"ik_paw_{tipo}{suf}"
        nom_piv = f"ctrl_{'wrist' if tipo == 'front' else 'hock'}_pivot{suf}"
        P.mover_a(arm, nom_ctrl, Vector((x_pata, y_w, z_w)), rx=paw_rx)
        P.rotar(arm, nom_piv, "X", piv_rx)
        if tipo == "front":
            P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.048, y_w + 0.16, z_piso + 0.145)))
            avance_n = max(-1.0, min(1.0, ((y_root + y_rest) - y_w) / max(0.5 * beta * stride, 1e-4)))
            # Escápulas muy prominentes arriba del lomo al acechar!
            P.mover_escapula(arm, suf, dx=signo * 0.002, dy=-0.004 * avance_n,
                             dz=0.007 + 0.003 * (1.0 if not en_apoyo else abs(avance_n)), rx=6.0 - 4.0 * avance_n)
        else:
            P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.068, y_w - 0.17, z_piso + 0.125)))
        contactos[nom_ctrl] = en_apoyo

    P.poner_cola_dirs(arm, _cola_baja_ondulante(1.0, fase_tip=th * 1.5, amp_tip=26.0))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=fase_ciclo * 1.4, intensidad=0.35, parpadeo=False, orejas_extra=0.0)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_piso}


def mecanica_meneo_ataque(arm: bpy.types.Object,
                          t: float,
                          y_origen: float = 0.0,
                          distancia: float = 0.60,
                          altura: float = 0.26,
                          z_piso: float = 0.0,
                          vida: bool = True) -> dict:
    """6 · Meneo de caderas (*Butt Wiggle*) + congelamiento + salto de emboscada (*Pounce*)."""
    with _lote_pose(arm):
        return _mecanica_meneo_ataque_impl(arm, t, y_origen, distancia, altura, z_piso, vida)


def _mecanica_meneo_ataque_impl(arm, t, y_origen, distancia, altura, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA

    xf, yf0 = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y - 0.015
    xb, yb0 = A.PATA_TRAS_L["paw_ball"].x + 0.005, y_origen + A.PATA_TRAS_L["paw_ball"].y - 0.010
    yf1, yb1 = yf0 - distancia, yb0 - distancia

    # Tramos:
    # [0.00..0.12] Baja a agazapado de caza
    # [0.12..0.48] 3 meneos rápidos de cadera (Butt Wiggle)
    # [0.48..0.54] Congelamiento tenso
    # [0.54..0.84] Emboscada parabólica (Pounce) cayendo con manos juntas sobre la presa!
    # [0.84..1.00] Aterrizaje clavado sujetando la presa!
    u_low = _quinto(_suave(0.00, 0.14, t)) * (1.0 - _quinto(_suave(0.52, 0.62, t)))
    env_wig = _pulso(0.12, 0.48, t, exp=0.7)
    wiggle = env_wig * math.sin(2.0 * math.pi * 2.5 * ((t - 0.12) / 0.36)) if 0.12 <= t <= 0.48 else 0.0

    u_vuelo = _clamp01((t - 0.56) / (0.84 - 0.56)) if 0.56 <= t <= 0.84 else (0.0 if t < 0.56 else 1.0)
    en_pico = math.sin(math.pi * u_vuelo) if 0.56 <= t <= 0.84 else 0.0
    u_pin = _quinto(_suave(0.82, 0.94, t))

    y_root = y_origen - distancia * _quinto(_suave(0.55, 0.84, t))
    z_parab = altura * (math.sin(math.pi * u_vuelo) ** 1.45) if 0.56 <= t <= 0.84 else 0.0
    z_root = z_piso + z_parab
    P.mover_a(arm, "root", Vector((0.0, y_root, z_root)))

    cog_x = 0.012 * wiggle
    cog_z = 0.215 - 0.042 * u_low - 0.024 * u_pin
    if t < 0.50:
        cog_rx = 2.0 * u_low
    elif t < 0.64:
        cog_rx = _lerp(2.0, -20.0, _quinto((t - 0.50) / 0.14))
    elif t < 0.84:
        cog_rx = _lerp(-20.0, 6.0, _quinto((t - 0.64) / 0.20))
    else:
        cog_rx = _lerp(6.0, 2.0, _quinto((t - 0.84) / 0.16))

    P.mover_a(arm, "cog", Vector((cog_x, y_root + 0.016, z_root + cog_z)),
              rx=cog_rx, ry=8.0 * wiggle, rz=10.0 * wiggle)

    P.curvar_columna(
        arm,
        flex_lum=7.0 * u_low - 15.0 * en_pico + 6.0 * u_pin,
        flex_tor=-3.0 * u_low - 9.0 * en_pico + 3.0 * u_pin,
        lat_lum=-14.0 * wiggle,
        lat_tor=11.0 * wiggle,
        twist_lum=7.0 * wiggle,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=16.0 * u_low + 10.0 * en_pico + 10.0 * u_pin,
        yaw_cuello=-8.0 * wiggle,
        pitch_cabeza=-16.0 * u_low - 8.0 * en_pico - 4.0 * u_pin,
    )
    P.poner_orejas(arm, yaw_out=-16.0, pitch_back=-10.0 + 12.0 * en_pico)
    _set_prop(arm, "EAD101_L", 0.90)
    _set_prop(arm, "EAD101_R", 0.90)
    _set_prop(arm, "pupil_dilation", 0.94)
    _set_prop(arm, "AU200_whisker_fwd", 0.85)

    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_escapula(arm, suf, dy=-0.005 * en_pico, dz=0.006 * max(u_low, u_pin), rx=5.0 * u_low - 5.0 * en_pico)
        x_pin = signo * 0.018
        if t <= 0.50:
            pos_f = Vector((signo * xf, yf0, z_ap))
            rx_f, piv_f, en_ap = 0.0, -34.0 * u_low, True
        elif t >= 0.84:
            pos_f = Vector((x_pin, yf1 - 0.020, z_ap))
            rx_f, piv_f, en_ap = 0.0, -28.0 * u_pin, True
        else:
            wf = (t - 0.50) / (0.84 - 0.50)
            s_wf = math.sin(math.pi * wf)
            x_f = _lerp(signo * xf, x_pin, _quinto(wf))
            y_base = _lerp(yf0, yf1 - 0.020, _quinto(wf))
            y_f = _lerp(y_base, y_root + A.PATA_DEL_L["paw_ball"].y - 0.088 * s_wf, 0.76 * s_wf)
            z_f = z_ap + z_parab + (0.045 + max(0.0, -0.12 * math.sin(math.radians(cog_rx)))) * (s_wf ** 1.45)
            pos_f = Vector((x_f, y_f, z_f))
            rx_f, piv_f, en_ap = 16.0 * s_wf, -34.0 * u_low - 46.0 * s_wf - 28.0 * u_pin, False

        P.mover_a(arm, f"ik_paw_front{suf}", pos_f, rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.045, pos_f.y + 0.16, max(z_piso + 0.12, pos_f.z + 0.12))))
        contactos[f"ik_paw_front{suf}"] = en_ap

    for suf, signo in ((".L", 1), (".R", -1)):
        if t <= 0.56:
            pos_b = Vector((signo * xb, yb0, z_ap))
            rx_b = 0.0
            piv_b = -20.0 * u_low + 8.0 * _suave(0.46, 0.56, t)
            en_ap = True
        elif t >= 0.88:
            pos_b = Vector((signo * xb, yb1, z_ap))
            rx_b, piv_b, en_ap = 0.0, -16.0 * u_pin, True
        else:
            wb = (t - 0.56) / (0.88 - 0.56)
            s_wb = math.sin(math.pi * wb)
            y_base = _lerp(yb0, yb1, _quinto(wb))
            y_b = _lerp(y_base, y_root + A.PATA_TRAS_L["paw_ball"].y + 0.088 * s_wb * (1.0 - 0.5 * wb), 0.78 * s_wb)
            z_b = z_ap + z_parab + 0.042 * (s_wb ** 1.35)
            pos_b = Vector((signo * xb, y_b, z_b))
            rx_b = 20.0 * s_wb * (1.0 - 0.4 * wb)
            piv_b = 14.0 * s_wb * (1.0 - 0.5 * wb) + 8.0 * (1.0 - _quinto(wb)) - 16.0 * _quinto(wb) * u_pin
            en_ap = False

        P.mover_a(arm, f"ik_paw_back{suf}", pos_b, rx=rx_b)
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", piv_b)
        P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.065, pos_b.y - 0.18, max(z_piso + 0.12, pos_b.z + 0.12))))
        contactos[f"ik_paw_back{suf}"] = en_ap

    P.poner_cola_dirs(arm, _cola_baja_ondulante(max(u_low, u_pin), fase_tip=t * 16.0, amp_tip=34.0 * max(0.35, env_wig)))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.0, intensidad=0.35, parpadeo=False, orejas_extra=0.0)

    return {"contactos": contactos, "y_root": y_root, "z_root": z_root}


def mecanica_zarpazo(arm: bpy.types.Object,
                     t: float,
                     lado: int = -1,
                     y_origen: float = 0.0,
                     z_piso: float = 0.0,
                     vida: bool = True) -> dict:
    """7 · Zarpazo / *Swatting & Batting* de caza en trípode (gancho alto + barrido lateral rápido)."""
    with _lote_pose(arm):
        return _mecanica_zarpazo_impl(arm, t, lado, y_origen, z_piso, vida)


def _mecanica_zarpazo_impl(arm, t, lado, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    s_act = 1.0 if lado >= 0 else -1.0  # -1 = pata derecha (.R) lanza los zarpazos
    suf_act = ".L" if lado >= 0 else ".R"
    suf_ap = ".R" if lado >= 0 else ".L"
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    # Trípode estable: peso desplazado hacia el lado de apoyo (-s_act) y un poco atrás
    u_activo = _quinto(_suave(0.04, 0.20, t)) * (1.0 - _quinto(_suave(0.84, 0.98, t)))
    # Golpe 1 (gancho alto [0.16..0.52]) + Golpe 2 (barrido bajo rápido [0.52..0.86])
    g1 = _pulso(0.16, 0.52, t, exp=1.2)
    g2 = _pulso(0.52, 0.86, t, exp=1.2)
    fase_g1 = _clamp01((t - 0.16) / 0.36) if 0.16 <= t <= 0.52 else 0.0
    fase_g2 = _clamp01((t - 0.52) / 0.34) if 0.52 <= t <= 0.86 else 0.0
    barrido_1 = math.sin(2.0 * math.pi * fase_g1) * g1   # abre afuera luego golpea adentro!
    barrido_2 = math.sin(2.0 * math.pi * fase_g2) * g2

    cog_x = -s_act * 0.015 * u_activo
    cog_y = 0.015 + 0.024 * u_activo
    cog_z = 0.215 - 0.012 * u_activo + 0.010 * g1 - 0.014 * g2
    cog_rx = -18.0 * u_activo - 8.0 * g1 + 6.0 * g2
    P.mover_a(arm, "cog", Vector((cog_x, y_origen + cog_y, z_piso + cog_z)),
              rx=cog_rx, ry=-s_act * 6.0 * u_activo, rz=-s_act * (8.0 * barrido_1 + 10.0 * barrido_2))

    P.curvar_columna(
        arm,
        flex_lum=8.0 * u_activo,
        flex_tor=-4.0 * g1 + 6.0 * g2,
        lat_tor=-s_act * (10.0 * barrido_1 + 12.0 * barrido_2),
        twist_tor=-s_act * (12.0 * u_activo + 10.0 * barrido_1 + 14.0 * barrido_2),
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=8.0 * u_activo + 12.0 * g2,
        yaw_cuello=-s_act * (12.0 * barrido_1 + 16.0 * barrido_2),
        pitch_cabeza=10.0 * g1 - 4.0 * g2,
        yaw_cabeza=-s_act * (10.0 * barrido_1 + 12.0 * barrido_2),
    )
    P.poner_orejas(arm, yaw_out=-14.0 * u_activo, pitch_back=-8.0 * u_activo)
    _set_prop(arm, "EAD101_L", 0.80 * u_activo)
    _set_prop(arm, "EAD101_R", 0.80 * u_activo)
    _set_prop(arm, "pupil_dilation", 0.35 + 0.50 * u_activo)
    _set_prop(arm, "AU200_whisker_fwd", 0.75 * u_activo)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y

    contactos: dict[str, bool] = {}
    # 3 patas de apoyo 100 % bloqueadas!
    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", -18.0 * u_activo)
        contactos[f"ik_paw_back{suf}"] = True

    P.mover_a(arm, f"ik_paw_front{suf_ap}", Vector((-s_act * xf, yf, z_ap)))
    contactos[f"ik_paw_front{suf_ap}"] = True

    if t <= 0.14 or t >= 0.88:
        pos_act = Vector((s_act * xf, yf, z_ap))
        rx_a, rz_a, piv_a, en_ap = 0.0, 0.0, 0.0, True
    else:
        x_a = s_act * (xf + 0.026 * max(0.0, barrido_1) + 0.010 * barrido_1 + 0.030 * max(0.0, barrido_2) + 0.010 * barrido_2)
        y_a = yf - 0.084 * g1 - 0.088 * g2
        z_a = z_ap + 0.148 * g1 + 0.072 * g2
        pos_act = Vector((x_a, y_a, z_a))
        rx_a = 8.0 * g1 + 4.0 * g2
        rz_a = 0.0
        piv_a = -88.0 * g1 - 78.0 * g2
        en_ap = False

    P.mover_escapula(arm, suf_act, dy=-0.006 * max(g1, g2), dz=0.006 * g1, rx=-6.0 * max(g1, g2))
    P.mover_a(arm, f"ik_paw_front{suf_act}", pos_act, rx=rx_a, rz=rz_a)
    P.rotar(arm, f"ctrl_wrist_pivot{suf_act}", "X", piv_a)
    P.mover_a(arm, f"pole_elbow{suf_act}", Vector((s_act * 0.052, y_origen + 0.12, z_piso + 0.13)))
    contactos[f"ik_paw_front{suf_act}"] = en_ap

    P.poner_cola_dirs(arm, _cola_baja_ondulante(0.65 * u_activo, fase_tip=t * 10.0, amp_tip=22.0))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.6, intensidad=0.45, parpadeo=False, orejas_extra=0.0)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_esconderse(arm: bpy.types.Object,
                        t: float,
                        y_origen: float = 0.0,
                        z_piso: float = 0.0,
                        vida: bool = True) -> dict:
    """8 · Esconderse y asomarse (*Hide & Peek*): repliegue bajo cauteloso → asoma escaneando → repliegue."""
    with _lote_pose(arm):
        return _mecanica_esconderse_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_esconderse_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    # [0.00..0.28] Se agazapa y esconde compacto
    # [0.28..0.74] Asoma lentamente el cuello/cabeza adelante y escanea izq (+X) y der (-X)
    # [0.74..1.00] Vuelve a encogerse compacto al ras del suelo
    u_hide = _suave(0.00, 0.30, t)
    u_peek = _pulso(0.28, 0.78, t, exp=1.0)
    escaneo = math.sin(2.0 * math.pi * _clamp01((t - 0.32) / 0.42)) * _pulso(0.32, 0.74, t, exp=0.6)

    cog_y = 0.015 + 0.008 * u_hide - 0.016 * u_peek
    cog_z = 0.215 - 0.040 * u_hide + 0.012 * u_peek
    cog_rx = -2.0 * u_hide + 5.0 * u_peek
    P.mover_a(arm, "cog", Vector((0.009 * escaneo, y_origen + cog_y, z_piso + cog_z)),
              rx=cog_rx, rz=7.0 * escaneo)

    P.curvar_columna(
        arm,
        flex_lum=12.0 * u_hide - 8.0 * u_peek,
        flex_tor=10.0 * u_hide - 14.0 * u_peek,
        lat_tor=12.0 * escaneo,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=18.0 * u_hide - 28.0 * u_peek,
        yaw_cuello=22.0 * escaneo,
        pitch_cabeza=-12.0 * u_hide + 20.0 * u_peek,
        yaw_cabeza=20.0 * escaneo,
        roll_cabeza=-8.0 * escaneo,
    )
    u_cautela = max(0.0, u_hide - u_peek)
    P.poner_orejas(arm, yaw_out=16.0 * u_cautela - 12.0 * u_peek,
                   pitch_back=12.0 * u_cautela - 10.0 * u_peek, roll_flat=18.0 * u_cautela)
    _set_prop(arm, "EAD103_L", 0.72 * u_cautela)
    _set_prop(arm, "EAD103_R", 0.72 * u_cautela)
    _set_prop(arm, "EAD101_L", 0.85 * u_peek)
    _set_prop(arm, "EAD101_R", 0.85 * u_peek)
    _set_prop(arm, "wide_eyes", 0.55 * u_peek)
    _set_prop(arm, "pupil_dilation", 0.45 + 0.35 * u_hide)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    contactos: dict[str, bool] = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_escapula(arm, suf, dz=0.007 * u_hide - 0.003 * u_peek, rx=5.0 * u_hide - 3.0 * u_peek)
        P.mover_a(arm, f"ik_paw_front{suf}", Vector((signo * xf, yf, z_ap)))
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -32.0 * u_hide + 8.0 * u_peek)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.050, yf + 0.16, z_piso + 0.14)))
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", -22.0 * u_hide + 6.0 * u_peek)
        P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.068, yb - 0.17, z_piso + 0.12)))
        contactos[f"ik_paw_front{suf}"] = True
        contactos[f"ik_paw_back{suf}"] = True

    P.poner_cola_dirs(arm, _cola_envolver_suave(0.86 * _suave(0.00, 0.55, t)))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.8, intensidad=0.45,
                          mirada=(0.75 * escaneo, 0.15 * u_peek), orejas_extra=0.0)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


# ================================================================================================
# BLOQUE 3 · AFILADO DE GARRAS, ESTIRAMIENTO Y DESCANSO
# ================================================================================================
def mecanica_afilar_vertical(arm: bpy.types.Object,
                             t: float,
                             y_origen: float = 0.0,
                             z_piso: float = 0.0,
                             vida: bool = True) -> dict:
    """9 · Afilado de garras vertical sobre rascador/árbol (bipedestación + 3 zarpazos alternos)."""
    with _lote_pose(arm):
        return _mecanica_afilar_vertical_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_afilar_vertical_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_up = _suave(0.02, 0.28, t) * (1.0 - _suave(0.72, 0.98, t))
    u_rasg = _pulso(0.24, 0.78, t, exp=0.6)
    cyc = 2.0 * math.pi * 2.0 * _clamp01((t - 0.24) / 0.54) if 0.24 <= t <= 0.78 else 0.0
    alt = math.sin(cyc) * u_rasg

    cog_y = _lerp(0.015, 0.062, u_up)
    cog_z = _lerp(0.215, 0.244, u_up) - 0.007 * abs(alt)
    cog_rx = _lerp(0.0, -50.0, u_up) + 4.0 * abs(alt)
    P.mover_a(arm, "cog", Vector((0.006 * alt, y_origen + cog_y, z_piso + cog_z)),
              rx=cog_rx, rz=4.5 * alt)

    P.curvar_columna(
        arm,
        flex_lum=_lerp(0.0, -9.0, u_up) + 5.0 * abs(alt),
        flex_tor=_lerp(0.0, -7.0, u_up) + 4.0 * abs(alt),
        twist_tor=7.0 * alt,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=_lerp(-4.0, 12.0, u_up),
        pitch_cabeza=_lerp(4.0, 20.0, u_up),
    )
    P.poner_orejas(arm, yaw_out=10.0 * u_up, pitch_back=8.0 * u_up)
    _set_prop(arm, "AU47_squint_L", 0.30 * u_rasg)
    _set_prop(arm, "AU47_squint_R", 0.30 * u_rasg)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", 14.0 * u_up)
        P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.052, yb - 0.18, z_piso + 0.16)))
        contactos[f"ik_paw_back{suf}"] = True

    for suf, signo in ((".L", 1), (".R", -1)):
        if t <= 0.02 or t >= 0.98:
            pos_f = Vector((signo * xf, yf, z_ap))
            rx_f, piv_f, en_ap = 0.0, 0.0, True
        else:
            pul_s = signo * alt
            z_base = _lerp(z_ap, 0.335, u_up)
            z_f = z_base + 0.052 * pul_s
            y_f = _lerp(yf, y_origen - 0.170, u_up) + 0.014 * max(0.0, -pul_s)
            pos_f = Vector((signo * (xf + 0.006), y_f, max(z_ap, z_f)))
            # `piv_f` negativo (~-108°) acompaña la elevación del antebrazo -> `carpus` en [-20°, 0°], 0 flip!
            rx_f = 0.0
            piv_f = -108.0 * u_up - 14.0 * max(0.0, -pul_s)
            en_ap = False

        P.mover_escapula(arm, suf, dy=-0.004 * u_up, dz=0.005 * signo * alt, rx=-5.0 * u_up)
        P.mover_a(arm, f"ik_paw_front{suf}", pos_f, rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.048, y_origen + 0.06, max(z_piso + 0.10, pos_f.z - 0.12))))
        contactos[f"ik_paw_front{suf}"] = en_ap

    # Cola baja atrás de trípode/equilibrio (siempre sobre Z >= 0.02 m!)
    pitch_trip = (-28.0, -22.0, -12.0, -4.0, 2.0, 6.0, 12.0, 18.0, 24.0, 30.0, 36.0, 42.0)
    P.poner_cola_dirs(arm, _cola_esferica([_lerp(_PITCH_COLA_ALERTA[i], pitch_trip[i], u_up) for i in range(12)]))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.0, intensidad=0.50, orejas_extra=0.3)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_afilar_horizontal(arm: bpy.types.Object,
                               t: float,
                               y_origen: float = 0.0,
                               z_piso: float = 0.0,
                               vida: bool = True) -> dict:
    """10 · Afilado de garras horizontal sobre alfombra/piso (pecho bajo, rasgado alterno hacia atrás)."""
    with _lote_pose(arm):
        return _mecanica_afilar_horizontal_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_afilar_horizontal_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_baja = _quinto(_suave(0.02, 0.22, t)) * (1.0 - _quinto(_suave(0.82, 0.98, t)))
    u_rasg = _pulso(0.20, 0.82, t, exp=0.45)
    cyc = 2.0 * math.pi * 2.5 * _clamp01((t - 0.20) / 0.62) if 0.20 <= t <= 0.82 else 0.0
    alt = math.sin(cyc) * u_rasg

    cog_z = _lerp(0.215, 0.168, u_baja) - 0.006 * abs(alt)
    cog_rx = _lerp(0.0, 18.0, u_baja)
    P.mover_a(arm, "cog", Vector((0.006 * alt, y_origen + 0.015 + 0.014 * u_baja, z_piso + cog_z)),
              rx=cog_rx, rz=-4.0 * alt)

    P.curvar_columna(
        arm,
        flex_lum=_lerp(0.0, -12.0, u_baja) + 4.0 * abs(alt),
        flex_tor=_lerp(0.0, -18.0, u_baja) + 6.0 * abs(alt),
        twist_tor=-8.0 * alt,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=_lerp(-4.0, -10.0, u_baja),
        pitch_cabeza=_lerp(4.0, 14.0, u_baja),
    )
    P.poner_orejas(arm, yaw_out=8.0 * u_baja, pitch_back=6.0 * u_baja)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", 8.0 * u_baja)
        contactos[f"ik_paw_back{suf}"] = True

    # Patas delanteras estiran adelante y ejecutan rasgados alternados (tracción hacia atrás + retorno suave)
    for suf, signo in ((".L", 1), (".R", -1)):
        if t <= 0.02 or t >= 0.98:
            pos_f = Vector((signo * xf, yf, z_ap))
            rx_f, piv_f, en_ap = 0.0, 0.0, True
        else:
            # Movimiento circular rasgador en plano YZ: adelante-arriba (alcanza) -> abajo-atrás (raspa garras!)
            ph_s = cyc + (0.0 if signo > 0 else math.pi)
            y_reach = _lerp(yf, yf - 0.115, u_baja) + 0.042 * u_rasg * math.cos(ph_s)
            z_lift = 0.024 * u_rasg * max(0.0, math.sin(ph_s))
            pos_f = Vector((signo * (xf + 0.004), y_reach, z_ap + z_lift))
            # Engancha la muñeca al raspar atrás (`sin(ph_s) < 0`)
            raspa = max(0.0, -math.sin(ph_s)) * u_rasg
            rx_f = 16.0 * raspa
            piv_f = -44.0 * u_baja - 16.0 * raspa
            en_ap = False  # en movimiento activo de rasgado intencional!

        P.mover_escapula(arm, suf, dy=-0.006 * u_baja + 0.004 * signo * alt, dz=0.005 * u_baja, rx=-6.0 * u_baja)
        P.mover_a(arm, f"ik_paw_front{suf}", pos_f, rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.042, pos_f.y + 0.16, z_piso + 0.08)))
        contactos[f"ik_paw_front{suf}"] = en_ap

    u_cola_h = _suave(0.00, 0.32, t) * (1.0 - _suave(0.70, 1.00, t))
    P.poner_cola_dirs(arm, _cola_interrogacion_suave(0.58 * u_cola_h))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.8, intensidad=0.50)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_estiramiento(arm: bpy.types.Object,
                          t: float,
                          y_origen: float = 0.0,
                          z_piso: float = 0.0,
                          vida: bool = True) -> dict:
    """11 · Estiramiento felino completo (*Front Bow Stretch* → arco *Cat-Camel* → reposo)."""
    with _lote_pose(arm):
        return _mecanica_estiramiento_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_estiramiento_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    # [0.00..0.16] Paso limpio adelante de las manos; [0.16..0.52] Bow Stretch profundo;
    # [0.52..0.82] Arco Cat-Camel alto; [0.82..1.00] Regreso limpio a reposo
    u_bow = _pulso(0.14, 0.56, t, exp=0.9)
    u_arch = _pulso(0.50, 0.86, t, exp=0.9)

    cog_y = 0.015 - 0.014 * u_bow - 0.036 * u_arch
    cog_z = 0.215 - 0.044 * u_bow + 0.004 * u_arch
    cog_rx = 18.0 * u_bow - 5.0 * u_arch
    P.mover_a(arm, "cog", Vector((0.0, y_origen + cog_y, z_piso + cog_z)), rx=cog_rx)

    P.curvar_columna(
        arm,
        flex_lum=-18.0 * u_bow + 22.0 * u_arch,
        flex_tor=-24.0 * u_bow + 18.0 * u_arch,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=-12.0 * u_bow + 20.0 * u_arch,
        pitch_cabeza=6.0 * u_bow - 8.0 * u_arch,
    )
    P.poner_orejas(arm, yaw_out=12.0 * u_bow, pitch_back=10.0 * u_bow)
    _set_prop(arm, "AU47_squint_L", 0.65 * u_bow)
    _set_prop(arm, "AU47_squint_R", 0.65 * u_bow)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    yf_ext = yf - 0.056
    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", 8.0 * u_bow + 4.0 * u_arch)
        contactos[f"ik_paw_back{suf}"] = True

    for suf, signo in ((".L", 1), (".R", -1)):
        if t < 0.02 or t > 0.98:
            pos_f = Vector((signo * xf, yf, z_ap))
            en_ap = True
        elif t <= 0.16:
            w = (t - 0.02) / 0.14
            pos_f = Vector((signo * xf, _lerp(yf, yf_ext, _quinto(w)), z_ap + 0.020 * math.sin(math.pi * w)))
            en_ap = False
        elif t >= 0.84:
            w = (t - 0.84) / 0.14
            pos_f = Vector((signo * xf, _lerp(yf_ext, yf, _quinto(w)), z_ap + 0.020 * math.sin(math.pi * w)))
            en_ap = False
        else:
            pos_f = Vector((signo * xf, yf_ext, z_ap))
            en_ap = True

        P.mover_escapula(arm, suf, dy=-0.005 * u_bow, dz=0.005 * max(u_bow, u_arch), rx=-6.0 * u_bow + 4.0 * u_arch)
        P.mover_a(arm, f"ik_paw_front{suf}", pos_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", -52.0 * u_bow - 46.0 * u_arch)
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.040, pos_f.y + 0.16, z_piso + _lerp(0.13, 0.085, u_bow))))
        contactos[f"ik_paw_front{suf}"] = en_ap

    u_cola_e = _suave(0.05, 0.35, t) * (1.0 - _suave(0.72, 1.00, t))
    P.poner_cola_dirs(arm, _cola_interrogacion_suave(0.80 * u_cola_e))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.0, intensidad=0.60)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_sentarse(arm: bpy.types.Object,
                      t: float,
                      y_origen: float = 0.0,
                      z_piso: float = 0.0,
                      vida: bool = True) -> dict:
    """12 · Transición biomecánica continua de parado alerta (`t = 0`) a sentado clásico (`t = 1`)."""
    with _lote_pose(arm):
        return _mecanica_sentarse_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_sentarse_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_sit = _quinto(_suave(0.32, 0.96, t))
    u_prep = _suave(0.00, 0.44, t)
    u_cola = _suave(0.14, 0.98, t)

    shift_x = -0.008 * math.sin(math.pi * _suave(0.02, 0.30, t)) + 0.008 * math.sin(math.pi * _suave(0.16, 0.44, t))
    cog_y = _lerp(0.015, 0.032, u_sit)
    cog_z = _lerp(0.215, 0.169, u_sit) - 0.004 * math.sin(math.pi * u_prep)
    cog_rx = _lerp(0.0, -52.0, u_sit)
    P.mover_a(arm, "cog", Vector((shift_x, y_origen + cog_y, z_piso + cog_z)), rx=cog_rx)

    P.curvar_columna(arm, flex_lum=_lerp(0.0, 26.0, u_sit), flex_tor=_lerp(0.0, -10.0, u_sit))
    P.curvar_cuello_cabeza(arm, pitch_cuello=_lerp(-6.0, 20.0, u_sit),
                           pitch_cabeza=_lerp(4.0, 22.0, u_sit), yaw_cabeza=_lerp(6.0, 4.0, u_sit))
    P.poner_orejas(arm, yaw_out=-8.0, pitch_back=-4.0)

    contactos: dict[str, bool] = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_escapula(arm, suf, dy=_lerp(0.0, -0.003, u_sit),
                         dz=_lerp(0.0, 0.005, u_sit), rx=_lerp(0.0, 6.0, u_sit))
        P.mover_a(arm, f"ik_paw_front{suf}", Vector((signo * 0.025, y_origen - 0.104, z_ap)))
        P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.032, y_origen + _lerp(0.045, 0.060, u_sit),
                                                   z_piso + _lerp(0.130, 0.155, u_sit))))
        contactos[f"ik_paw_front{suf}"] = True

    tramos_paso = {".L": (0.02, 0.30), ".R": (0.16, 0.44)}
    for suf, signo in ((".L", 1), (".R", -1)):
        t0, t1 = tramos_paso[suf]
        p_ini = Vector((signo * A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y, z_ap))
        p_fin = Vector((signo * 0.044, y_origen + 0.028, z_ap + 0.004))
        if t <= t0:
            pos_b, rz_b, en_apoyo = p_ini, 0.0, True
        elif t >= t1:
            pos_b = p_fin
            rz_b = signo * 12.0 * _suave(t1, min(1.0, t1 + 0.30), t)
            en_apoyo = True
        else:
            w = (t - t0) / (t1 - t0)
            pos_b = p_ini.lerp(p_fin, _quinto(w))
            pos_b.z = z_ap + 0.024 * (math.sin(math.pi * w) ** 1.3)
            rz_b = signo * 12.0 * _quinto(w)
            en_apoyo = False

        P.mover_a(arm, f"ik_paw_back{suf}", pos_b, rz=rz_b)
        hock_ang = -68.0 * u_sit - (14.0 * math.sin(math.pi * ((t - t0) / (t1 - t0))) if not en_apoyo else 0.0)
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", hock_ang)
        P.mover_a(arm, f"pole_knee{suf}", Vector((
            signo * _lerp(0.042, 0.090, u_sit), y_origen + _lerp(-0.075, -0.080, u_sit),
            z_piso + _lerp(0.150, 0.085, u_sit),
        )))
        contactos[f"ik_paw_back{suf}"] = en_apoyo

    P.poner_cola_dirs(arm, _cola_envolver_suave(u_cola))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.2, intensidad=0.75)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


# ================================================================================================
# BLOQUE 4 · FROTACIONES Y COMPORTAMIENTO SOCIAL (LATERAL · CABEZAZO · SUELO/PANZA · AMASAR)
# ================================================================================================
def mecanica_frotarse(arm: bpy.types.Object,
                      t: float,
                      lado: int = 1,
                      y_origen: float = 0.0,
                      z_piso: float = 0.0,
                      vida: bool = True) -> dict:
    """13 · Frotación lateral (*Allorubbing / Bunting*): cola en `?` + onda craneocaudal en "C"."""
    with _lote_pose(arm):
        return _mecanica_frotarse_impl(arm, t, lado, y_origen, z_piso, vida)


def _mecanica_frotarse_impl(arm, t, lado, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    s_l = 1.0 if lado >= 0 else -1.0
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_cola = _suave(0.00, 0.56, t) * (1.0 - 0.20 * _suave(0.86, 1.00, t))
    u_cab = _pulso(0.14, 0.68, t)
    u_hombro = _pulso(0.32, 0.84, t)
    u_flanco = _pulso(0.44, 0.94, t)
    u_cadera = _pulso(0.58, 0.98, t)

    cog_x = s_l * (0.014 * u_hombro + 0.010 * u_flanco + 0.006 * u_cadera)
    cog_z = 0.214 - 0.009 * max(u_hombro, u_flanco)
    P.mover_a(
        arm, "cog", Vector((cog_x, y_origen + 0.015, z_piso + cog_z)),
        rx=2.0 * u_hombro, ry=-s_l * (11.0 * u_flanco + 5.0 * u_cadera), rz=s_l * (6.0 * u_hombro - 4.0 * u_cadera),
    )

    P.curvar_columna(
        arm,
        flex_lum=7.0 * u_flanco + 5.0 * u_cadera,
        flex_tor=6.0 * u_hombro,
        lat_lum=-s_l * (16.0 * u_flanco + 10.0 * u_cadera),
        lat_tor=-s_l * (22.0 * u_hombro + 10.0 * u_flanco),
        twist_tor=-s_l * 10.0 * u_hombro,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=10.0 * u_cab, yaw_cuello=-s_l * 18.0 * u_cab, roll_cuello=-s_l * 14.0 * u_cab,
        pitch_cabeza=-13.0 * u_cab, yaw_cabeza=-s_l * 16.0 * u_cab, roll_cabeza=-s_l * 26.0 * u_cab,
    )
    P.poner_orejas(arm, yaw_out=20.0 * u_cab, pitch_back=16.0 * u_cab, roll_flat=14.0 * u_cab)
    _set_prop(arm, "AU47_squint_L", 0.55 * max(u_cab, u_hombro))
    _set_prop(arm, "AU47_squint_R", 0.55 * max(u_cab, u_hombro))

    suf_roce = ".L" if lado >= 0 else ".R"
    P.mover_escapula(arm, suf_roce, dx=s_l * 0.002 * u_hombro, dy=-0.004 * u_hombro,
                     dz=0.005 * u_hombro, rx=-3.0 * u_hombro)

    contactos = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        pf, pb = f"ik_paw_front{suf}", f"ik_paw_back{suf}"
        P.mover_a(arm, pf, Vector((signo * A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y, z_ap)))
        P.mover_a(arm, pb, Vector((signo * A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y, z_ap)))
        contactos[pf] = True
        contactos[pb] = True

    P.poner_cola_dirs(arm, _cola_interrogacion_suave(u_cola, empuje_lat=s_l * 0.22 * u_cadera))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.5, intensidad=0.65, orejas_extra=0.4)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_cabezazo(arm: bpy.types.Object,
                      t: float,
                      lado: int = 1,
                      y_origen: float = 0.0,
                      z_piso: float = 0.0,
                      vida: bool = True) -> dict:
    """14 · Frotación de cabeza / *Head-bonk* afectuoso (frente + *elevator butt* + mejilla y mentón)."""
    with _lote_pose(arm):
        return _mecanica_cabezazo_impl(arm, t, lado, y_origen, z_piso, vida)


def _mecanica_cabezazo_impl(arm, t, lado, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    s_l = 1.0 if lado >= 0 else -1.0
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_cola = _suave(0.00, 0.35, t) * (1.0 - 0.15 * _suave(0.88, 1.00, t))
    # Pulso 1 [0.10..0.52]: cabezazo con la coronilla/frente + elevator butt!
    u_bonk = _pulso(0.10, 0.52, t, exp=1.1)
    # Pulso 2 [0.46..0.92]: roce de mejilla girando hacia caricia ascendente del mentón!
    u_mej = _pulso(0.46, 0.80, t, exp=1.1)
    u_ment = _pulso(0.60, 0.94, t, exp=1.1)

    # Elevator butt: al dar cabezazo, el gato empuja adelante y eleva la grupa con arco cariñoso!
    cog_y = 0.015 - 0.024 * u_bonk - 0.014 * u_mej
    cog_z = 0.215 + 0.012 * u_bonk + 0.006 * u_ment
    cog_rx = 8.0 * u_bonk - 8.0 * u_ment
    P.mover_a(arm, "cog", Vector((s_l * 0.008 * u_mej, y_origen + cog_y, z_piso + cog_z)),
              rx=cog_rx, ry=-s_l * 6.0 * u_mej)

    P.curvar_columna(
        arm,
        flex_lum=14.0 * u_bonk + 6.0 * u_ment,
        flex_tor=10.0 * u_bonk - 8.0 * u_ment,
        lat_tor=-s_l * 12.0 * u_mej,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=18.0 * u_bonk - 15.0 * u_ment,
        yaw_cuello=-s_l * 18.0 * u_mej,
        roll_cuello=-s_l * 14.0 * u_mej,
        pitch_cabeza=18.0 * u_bonk - 20.0 * u_ment,
        yaw_cabeza=-s_l * 16.0 * u_mej,
        roll_cabeza=-s_l * 24.0 * u_mej,
    )
    u_af = max(u_bonk, u_mej, u_ment)
    P.poner_orejas(arm, yaw_out=22.0 * u_af, pitch_back=18.0 * u_af, roll_flat=16.0 * u_af)
    _set_prop(arm, "AU47_squint_L", 0.72 * u_af)
    _set_prop(arm, "AU47_squint_R", 0.72 * u_af)

    contactos = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        pf, pb = f"ik_paw_front{suf}", f"ik_paw_back{suf}"
        P.mover_a(arm, pf, Vector((signo * A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y, z_ap)))
        P.mover_a(arm, pb, Vector((signo * A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", 10.0 * u_bonk)
        contactos[pf] = True
        contactos[pb] = True

    temblor = 0.14 * math.sin(2.0 * math.pi * 6.0 * t) * u_af
    P.poner_cola_dirs(arm, _cola_interrogacion_suave(u_cola, empuje_lat=temblor))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 1.8, intensidad=0.55, orejas_extra=0.3)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_frotarse_suelo(arm: bpy.types.Object,
                            t: float,
                            lado: int = 1,
                            y_origen: float = 0.0,
                            z_piso: float = 0.0,
                            vida: bool = True) -> dict:
    """15 · Frotación en el suelo (*Social Roll* panza arriba): baja, rueda sobre el lomo y amasa al aire."""
    with _lote_pose(arm):
        return _mecanica_frotarse_suelo_impl(arm, t, lado, y_origen, z_piso, vida)


def _mecanica_frotarse_suelo_impl(arm, t, lado, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    s_l = 1.0 if lado >= 0 else -1.0
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    # [0.00..0.28] Baja y se recuesta sobre un costado; [0.28..0.72] Rueda panza arriba frotando espalda; [0.72..1.00] Vuelve a 4 patas!
    u_down = _suave(0.02, 0.34, t) * (1.0 - _suave(0.66, 0.98, t))
    u_belly = _pulso(0.22, 0.78, t, exp=0.95)
    retuerce = math.sin(2.0 * math.pi * 1.2 * _clamp01((t - 0.24) / 0.52)) * _pulso(0.24, 0.76, t, exp=0.7)

    roll_deg = s_l * (66.0 * u_down + 50.0 * u_belly + 14.0 * retuerce)
    cog_z = _lerp(0.215, 0.114, u_down) + 0.008 * u_belly
    cog_x = s_l * 0.030 * u_down
    P.mover_a(arm, "cog", Vector((cog_x, y_origen + 0.015, z_piso + cog_z)),
              rx=-6.0 * u_belly, ry=roll_deg)

    P.curvar_columna(
        arm,
        flex_lum=-10.0 * u_belly,
        flex_tor=-10.0 * u_belly,
        lat_lum=18.0 * retuerce,
        lat_tor=-20.0 * retuerce,
        twist_lum=s_l * 16.0 * u_belly + 10.0 * retuerce,
        twist_tor=s_l * 20.0 * u_belly - 12.0 * retuerce,
    )
    P.curvar_cuello_cabeza(
        arm,
        pitch_cuello=-12.0 * u_belly,
        yaw_cuello=-18.0 * retuerce,
        roll_cuello=14.0 * retuerce,
        pitch_cabeza=-10.0 * u_belly,
        yaw_cabeza=-16.0 * retuerce,
    )
    P.poner_orejas(arm, yaw_out=18.0 * u_belly, pitch_back=12.0 * u_belly)
    _set_prop(arm, "AU47_squint_L", 0.65 * u_belly)
    _set_prop(arm, "AU47_squint_R", 0.65 * u_belly)

    # Transformar las 4 patas al espacio rotado del cuerpo para que queden sueltas/amasando al aire sobre la panza!
    rot_roll = Euler((0.0, math.radians(roll_deg), 0.0), "XYZ").to_matrix()
    piv_c = Vector((cog_x, y_origen + 0.015, z_piso + cog_z))

    contactos: dict[str, bool] = {}
    en_suelo_pata = (t <= 0.02 or t >= 0.98)

    for tipo, base_dict in (("front", A.PATA_DEL_L), ("back", A.PATA_TRAS_L)):
        for suf, signo in ((".L", 1), (".R", -1)):
            p_rest = Vector((signo * base_dict["paw_ball"].x, y_origen + base_dict["paw_ball"].y, z_ap))
            if en_suelo_pata:
                pos_w, rx_p, piv_p = p_rest, 0.0, 0.0
            else:
                # Posición relajada recogida hacia la panza en el marco local del cuerpo rotado
                pad_ond = 0.022 * math.sin(2.0 * math.pi * 2.5 * t + (0.0 if signo > 0 else math.pi) + (0.5 if tipo == "back" else 0.0)) * u_belly
                loc_rel = Vector((
                    signo * (base_dict["paw_ball"].x + 0.018 * u_belly),
                    base_dict["paw_ball"].y - 0.015 + (0.024 if tipo == "front" else -0.018) * u_down,
                    -0.155 + 0.048 * u_down + pad_ond,
                ))
                p_air = piv_c + rot_roll @ loc_rel
                p_air.z = max(z_ap + 0.012, p_air.z)
                pos_w = p_rest.lerp(p_air, u_down)
                rx_p = (36.0 if tipo == "front" else 22.0) * u_down
                piv_p = (-46.0 if tipo == "front" else -26.0) * u_down

            nom_ctrl = f"ik_paw_{tipo}{suf}"
            nom_piv = f"ctrl_{'wrist' if tipo == 'front' else 'hock'}_pivot{suf}"
            P.mover_a(arm, nom_ctrl, pos_w, rx=rx_p, ry=roll_deg * 0.75)
            P.rotar(arm, nom_piv, "X", piv_p)
            if tipo == "front":
                pel_loc = Vector((signo * 0.055, 0.04, -0.05))
                pel_w = piv_c + rot_roll @ pel_loc
                pel_w.z = max(z_piso + 0.04, pel_w.z)
                P.mover_a(arm, f"pole_elbow{suf}", Vector((signo * 0.036, y_origen + 0.045, z_piso + 0.130)).lerp(pel_w, u_down))
            else:
                pkn_loc = Vector((signo * 0.065, -0.08, -0.04))
                pkn_w = piv_c + rot_roll @ pkn_loc
                pkn_w.z = max(z_piso + 0.04, pkn_w.z)
                P.mover_a(arm, f"pole_knee{suf}", Vector((signo * 0.044, y_origen - 0.075, z_piso + 0.150)).lerp(pkn_w, u_down))
            contactos[nom_ctrl] = en_suelo_pata

    # Cola ondulando sobre el suelo (siempre ligeramente elevada >= 2° para no penetrar Z = 0!)
    pitches_r = [_lerp(_PITCH_COLA_ALERTA[i], 4.0 + 3.0 * (i / 11.0), u_down) for i in range(12)]
    yaws_r = [s_l * (22.0 * u_down + 24.0 * retuerce) * (i / 11.0) for i in range(12)]
    P.poner_cola_dirs(arm, _cola_esferica(pitches_r, yaws_r))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.2, intensidad=0.50, orejas_extra=0.3)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


def mecanica_amasar(arm: bpy.types.Object,
                    t: float,
                    y_origen: float = 0.0,
                    z_piso: float = 0.0,
                    vida: bool = True) -> dict:
    """16 · Amasar (*Kneading* / "hacer pan"): presiones rítmicas alternadas de patas delanteras + `AU47`."""
    with _lote_pose(arm):
        return _mecanica_amasar_impl(arm, t, y_origen, z_piso, vida)


def _mecanica_amasar_impl(arm, t, y_origen, z_piso, vida) -> dict:
    reiniciar_estado_completo(arm)
    t = _clamp01(t)
    z_ap = z_piso + Z_APOYO_PATA
    P.mover_a(arm, "root", Vector((0.0, y_origen, z_piso)))

    u_act = _suave(0.02, 0.20, t) * (1.0 - _suave(0.80, 0.98, t))
    cyc = 2.0 * math.pi * 2.5 * t
    alt = math.sin(cyc) * u_act

    # Postura cómoda semi-agachada balanceando el peso suavemente sobre la mano que presiona!
    P.mover_a(arm, "cog", Vector((-0.008 * alt, y_origen + 0.015, z_piso + _lerp(0.215, 0.194, u_act) - 0.004 * abs(alt))),
              rx=4.0 * u_act, ry=3.5 * alt, rz=-3.0 * alt)

    P.curvar_columna(arm, flex_lum=6.0 * u_act, flex_tor=5.0 * u_act, twist_tor=5.0 * alt)
    P.curvar_cuello_cabeza(arm, pitch_cuello=14.0 * u_act, pitch_cabeza=12.0 * u_act, roll_cabeza=6.0 * alt)
    P.poner_orejas(arm, yaw_out=14.0 * u_act, pitch_back=10.0 * u_act)
    _set_prop(arm, "AU47_squint_L", 0.78 * u_act)
    _set_prop(arm, "AU47_squint_R", 0.78 * u_act)

    xf, yf = A.PATA_DEL_L["paw_ball"].x, y_origen + A.PATA_DEL_L["paw_ball"].y
    xb, yb = A.PATA_TRAS_L["paw_ball"].x, y_origen + A.PATA_TRAS_L["paw_ball"].y
    contactos: dict[str, bool] = {}

    for suf, signo in ((".L", 1), (".R", -1)):
        P.mover_a(arm, f"ik_paw_back{suf}", Vector((signo * xb, yb, z_ap)))
        P.rotar(arm, f"ctrl_hock_pivot{suf}", "X", -12.0 * u_act)
        contactos[f"ik_paw_back{suf}"] = True

    # Patas delanteras: cada pata levanta suave con muñeca flexionada y luego presiona firme en el mismo sitio (`0,00 mm` sliding!)
    for suf, signo in ((".L", 1), (".R", -1)):
        onda_s = signo * alt  # > 0 levanta, <= 0 apoya presionando!
        if onda_s > 0.05:
            en_ap = False
            lift = (onda_s - 0.05) / 0.95
            z_f = z_ap + 0.026 * (lift ** 1.15)
            rx_f = 22.0 * lift
            piv_f = -26.0 * lift
        else:
            en_ap = True
            z_f = z_ap
            rx_f = 0.0
            piv_f = -10.0 * max(0.0, -onda_s)

        P.mover_escapula(arm, suf, dz=0.005 * max(0.0, onda_s), rx=-4.0 * onda_s)
        P.mover_a(arm, f"ik_paw_front{suf}", Vector((signo * xf, yf, z_f)), rx=rx_f)
        P.rotar(arm, f"ctrl_wrist_pivot{suf}", "X", piv_f)
        contactos[f"ik_paw_front{suf}"] = en_ap

    pitches_k = [_lerp(_PITCH_COLA_ALERTA[i], 10.0 + 18.0 * (i / 11.0), u_act) for i in range(12)]
    yaws_k = [12.0 * math.sin(cyc * 0.5 - 0.3 * i) * (i / 11.0) * u_act for i in range(12)]
    P.poner_cola_dirs(arm, _cola_esferica(pitches_k, yaws_k))

    if vida:
        aplicar_capa_vida(arm, tiempo_seg=t * 2.0, intensidad=0.60, orejas_extra=0.3)

    return {"contactos": contactos, "y_root": y_origen, "z_root": z_piso}


# ================================================================================================
# CATÁLOGO DE POSES DE ESCENA Y LAS 16 MECÁNICAS DE GATE 5 (4 BLOQUES TEMÁTICOS)
# ================================================================================================
POSES_CORTOMETRAJE: dict[str, Callable] = {
    "parado_alerta":   P.pose_01_parado_alerta,
    "sentado":         P.pose_02_sentado_clasico,
    "esfinge":         P.pose_04_esfinge_pan,
    "enroscado":       P.pose_06_durmiendo_enroscado,
    "estiramiento":    P.pose_08_estiramiento_delantero,
    "rampante":        P.pose_09_estiramiento_vertical,
    "acecho":          P.pose_10_acecho_agazapado,
    "arco_erizado":    P.pose_13_arco_defensivo,
    "frotamiento":     P.pose_15_frotamiento_bunting,
}


# Catálogo maestro de 16 mecánicas (id, bloque, título, dur_seg_24fps, fn(arm, u))
MECANICAS_CATALOGO: list[tuple[str, str, str, float, Callable]] = [
    # Bloque 1 · Locomoción y Grandes Saltos
    ("caminar",           "locomocion", "Caminata Direct Register",         1.0,
     lambda arm, u: mecanica_caminar(arm, fase_ciclo=u * 1.0, stride=0.22)),
    ("galope",            "locomocion", "Galope Rotatorio (Carrera)",       2.0,
     lambda arm, u: mecanica_galope(arm, fase_ciclo=u * 1.0, stride=0.28)),
    ("saltar",            "locomocion", "Salto Largo Atletico (0.82 m)",    2.2,
     lambda arm, u: mecanica_saltar(arm, t=u, distancia=0.82, altura=0.34)),
    ("salto_vertical",    "locomocion", "Salto Vertical Alto (0.54 m)",     2.5,
     lambda arm, u: mecanica_salto_vertical(arm, t=u, altura=0.54, avance=0.20)),

    # Bloque 2 · Caza y Sigilo
    ("acecho",            "caza",       "Acecho Sigiloso (Stalking)",       1.8,
     lambda arm, u: mecanica_acecho(arm, fase_ciclo=u * 1.0, stride=0.16)),
    ("meneo_ataque",      "caza",       "Meneo Caderas + Emboscada",        3.3,
     lambda arm, u: mecanica_meneo_ataque(arm, t=u, distancia=0.60, altura=0.26)),
    ("zarpazo",           "caza",       "Zarpazo / Batting de Caza",        2.8,
     lambda arm, u: mecanica_zarpazo(arm, t=u, lado=-1)),
    ("esconderse",        "caza",       "Esconderse y Asomarse (Peek)",     2.0,
     lambda arm, u: mecanica_esconderse(arm, t=u)),

    # Bloque 3 · Afilado de Garras, Estiramiento y Descanso
    ("afilar_vertical",   "garras",     "Afilado Garras Vertical",          2.8,
     lambda arm, u: mecanica_afilar_vertical(arm, t=u)),
    ("afilar_horizontal", "garras",     "Afilado Garras Horizontal",        2.0,
     lambda arm, u: mecanica_afilar_horizontal(arm, t=u)),
    ("estiramiento",      "garras",     "Estiramiento (Bow -> Cat-Camel)",  2.2,
     lambda arm, u: mecanica_estiramiento(arm, t=u)),
    ("sentarse",          "garras",     "Sentarse (Curva en J)",            1.0,
     lambda arm, u: mecanica_sentarse(arm, t=u)),

    # Bloque 4 · Frotaciones y Comportamiento Social
    ("frotarse",          "social",     "Frotacion Lateral (Allorubbing)",  1.0,
     lambda arm, u: mecanica_frotarse(arm, t=u, lado=1)),
    ("cabezazo",          "social",     "Cabezazo Afectuoso (Head-bonk)",   1.8,
     lambda arm, u: mecanica_cabezazo(arm, t=u, lado=1)),
    ("frotarse_suelo",    "social",     "Frotarse en el Suelo (Belly Roll)",3.2,
     lambda arm, u: mecanica_frotarse_suelo(arm, t=u, lado=1)),
    ("amasar",            "social",     "Amasar / Hacer Pan (Kneading)",    1.8,
     lambda arm, u: mecanica_amasar(arm, t=u)),
]

# Alias compatible hacia atrás para `rom_tests.auditar_mecanicas_gate5`
MECANICAS_GATE5 = [(mid, tit, fn) for (mid, _blq, tit, _dur, fn) in MECANICAS_CATALOGO]
