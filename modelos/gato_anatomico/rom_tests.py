"""Harness de validación articular ROM, auditorías cinemáticas y reportes de Gate (Blender 5.x).

Módulo autocontenido para validar cuantitativa y visualmente la cinemática de:
- Gate 1 (Esqueleto + Rig): 0 ciclos de dependencia, rigidez ósea, `LIMIT_ROTATION`,
  cumplimiento de `A.ROM_ARTICULAR_DEG`, dislocación/error IK, estabilidad de pole targets,
  banda de deslizamiento escapular sobre costillas/`TORAX_ELIPSOIDE`, seguimiento de rótula,
  continuidad angular en barridos ROM y transición continua, y estabilidad del esternón.
- Gate 2 (Músculos / Écorché): volumen real evaluado (`bm.calc_volume` / malla evaluada)
  total e individual en los 56 músculos, 0 caras invertidas, deriva de anclaje origen/inserción,
  anti-bowstringing y penetración músculo→hueso.
- Gate 4 (Piel Hero + Deformación): topología y piso, estiramiento/compresión de aristas
  (`p01`, `p99`, `max`), 0 protrusión de esqueleto y < 0.5 % de músculos sobre piel, y eficacia
  viva de `Skin_Slide_Musculos` y PSD (`PSD_sit_groin`).

Además genera:
- Hojas close-up 3×2 por bloque articular (0 % · 50 % · 100 % en Fases 1/2; Clay | Rayos X en Fase 4).
- Micro-clips `--playblast` MP4 (`640×360`, 2 muestras Matcap, 16 fps) para detectar *pole flips*,
  *bowstringing*, desacople escapular o *popping* en movimiento continuo.
- Reportes auditables `revisiones/<subcarpeta>/reporte_gate_<N>.json`.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from typing import Callable

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

from . import anatomia as A
from . import esqueleto as E
from . import musculos as M
from . import piel as PI
from . import poses_esqueleto as P

AQUI = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(AQUI, "render")
REVISIONES_DIR = os.path.join(AQUI, "revisiones")


# ================================================================================================
# 1. DEFINICIÓN DE LOS 6 BARRIDOS ROM AISLADOS (`t ∈ [0.0, 1.0]`) Y UTILIDADES ANGULARES
# ================================================================================================
ARTICULACIONES_ORDEN = (
    "hombro_escapula",
    "codo",
    "cadera",
    "rodilla_rotula",
    "corvejon_aquiles",
    "columna_torsion",
)

ALIAS_ARTICULACIONES = {
    "hombro": "hombro_escapula",
    "escapula": "hombro_escapula",
    "hombro_escapula": "hombro_escapula",
    "codo": "codo",
    "cadera": "cadera",
    "rodilla": "rodilla_rotula",
    "rotula": "rodilla_rotula",
    "rodilla_rotula": "rodilla_rotula",
    "corvejon": "corvejon_aquiles",
    "aquiles": "corvejon_aquiles",
    "corvejon_aquiles": "corvejon_aquiles",
    "columna": "columna_torsion",
    "torsion": "columna_torsion",
    "columna_torsion": "columna_torsion",
}

SPECS_ARTICULACIONES: dict[str, dict] = {
    "hombro_escapula": {
        "titulo": "Hombro + Escapula",
        "rom_key": "hombro_flex_ext",
        "hueso": "humerus.L",
        "padre": "scapula.L",
        "misma_dir": False,
        "cam_dir": Vector((0.88, -0.45, 0.16)),
        "ortho_scale": 0.26,
        "centro_fallback": A.PATA_DEL_L["shoulder"],
    },
    "codo": {
        "titulo": "Codo",
        "rom_key": "codo_flex_ext",
        "hueso": "forearm.L",
        "padre": "humerus.L",
        "misma_dir": False,
        "cam_dir": Vector((0.92, -0.35, 0.12)),
        "ortho_scale": 0.20,
        "centro_fallback": A.PATA_DEL_L["elbow"],
    },
    "cadera": {
        "titulo": "Cadera",
        "rom_key": "cadera_flex_ext",
        "hueso": "thigh.L",
        "padre": "pelvis",
        "misma_dir": True,
        "cam_dir": Vector((0.88, 0.44, 0.14)),
        "ortho_scale": 0.26,
        "centro_fallback": A.PATA_TRAS_L["hip"],
    },
    "rodilla_rotula": {
        "titulo": "Rodilla + Rotula",
        "rom_key": "rodilla_flex_ext",
        "hueso": "shin.L",
        "padre": "thigh.L",
        "misma_dir": False,
        "cam_dir": Vector((0.80, -0.56, 0.14)),
        "ortho_scale": 0.20,
        "centro_fallback": A.PATA_TRAS_L["knee"],
    },
    "corvejon_aquiles": {
        "titulo": "Corvejon + Aquiles",
        "rom_key": "corvejon_flex_ext",
        "hueso": "hock.L",
        "padre": "shin.L",
        "misma_dir": False,
        "cam_dir": Vector((0.92, 0.36, 0.10)),
        "ortho_scale": 0.20,
        "centro_fallback": A.PATA_TRAS_L["hock"],
    },
    "columna_torsion": {
        "titulo": "Columna + Torsion",
        "rom_key": None,
        "hueso": "spine_thoracic_3",
        "padre": "pelvis",
        "misma_dir": True,
        "cam_dir": Vector((0.74, -0.56, 0.44)),
        "ortho_scale": 0.50,
        "centro_fallback": Vector((0.0, -0.02, 0.22)),
    },
}


def resolver_articulaciones(filtro: list[str] | None = None) -> list[str]:
    """Normaliza una lista de nombres/alias de articulaciones al orden canónico."""
    if not filtro:
        return list(ARTICULACIONES_ORDEN)
    seleccion = []
    for raw in filtro:
        clave = raw.strip().lower()
        if not clave:
            continue
        if clave not in ALIAS_ARTICULACIONES:
            validas = ", ".join(ARTICULACIONES_ORDEN)
            raise ValueError(f"Articulación ROM desconocida: '{raw}'. Válidas: {validas}")
        canon = ALIAS_ARTICULACIONES[clave]
        if canon not in seleccion:
            seleccion.append(canon)
    return seleccion or list(ARTICULACIONES_ORDEN)


def _set_rot_local(pb: bpy.types.PoseBone, q: Quaternion):
    """Asigna rotación local respetando `rotation_mode` (QUATERNION o EULER)."""
    if pb.rotation_mode == "QUATERNION":
        pb.rotation_quaternion = q
    else:
        pb.rotation_euler = q.to_euler(pb.rotation_mode)


def _angulo_entre_quats_deg(qa: Quaternion, qb: Quaternion) -> float:
    """Ángulo geodésico más corto en `[0°, 180°]` entre dos cuaterniones (inmune a q vs -q)."""
    qa_n = qa.normalized()
    qb_n = qb.normalized()
    if qa_n.dot(qb_n) < 0.0:
        qb_n = -qb_n
    ang = math.degrees(qa_n.rotation_difference(qb_n).angle)
    return min(ang, max(0.0, 360.0 - ang))


def _get_rot_local_quat(pb: bpy.types.PoseBone) -> Quaternion:
    """Lee rotación local como `Quaternion` independientemente de `rotation_mode`."""
    if pb.rotation_mode == "QUATERNION":
        return pb.rotation_quaternion.copy()
    return pb.rotation_euler.to_quaternion()


def medir_angulo_articular_deg(arm: bpy.types.Object, hueso: str, padre: str,
                               misma_dir: bool = False, usar_reposo: bool = False) -> float | None:
    """Mide el ángulo interno real (en grados) entre `padre` y `hueso` en espacio del armature."""
    if usar_reposo:
        db = arm.data.bones
        if hueso not in db or padre not in db:
            return None
        b, p = db[hueso], db[padre]
        v_c = (b.tail_local - b.head_local)
        v_p = (p.tail_local - p.head_local) if misma_dir else (p.head_local - p.tail_local)
    else:
        pb = arm.pose.bones
        if hueso not in pb or padre not in pb:
            return None
        b, p = pb[hueso], pb[padre]
        v_c = (b.tail - b.head)
        v_p = (p.tail - p.head) if misma_dir else (p.head - p.tail)

    if v_c.length < 1e-6 or v_p.length < 1e-6:
        return None
    v_c = v_c.normalized()
    v_p = v_p.normalized()
    return math.degrees(v_c.angle(v_p))


def _calibrar_eje_local_x(arm: bpy.types.Object, hueso: str, padre: str,
                          misma_dir: bool = False) -> tuple[float, float]:
    """Devuelve `(angulo_reposo_deg, signo_local_x)` para barrer `hueso` en local X."""
    db = arm.data.bones
    if hueso not in db or padre not in db:
        return 90.0, 1.0
    b, p = db[hueso], db[padre]
    lx = b.matrix_local.to_3x3().col[0].normalized()
    v_b = (b.tail_local - b.head_local).normalized()
    v_p = ((p.tail_local - p.head_local) if misma_dir else (p.head_local - p.tail_local)).normalized()
    ang0 = math.degrees(v_b.angle(v_p))
    v_plus = Matrix.Rotation(math.radians(5.0), 3, lx) @ v_b
    ang_p = math.degrees(v_plus.angle(v_p))
    signo = 1.0 if ang_p >= ang0 else -1.0
    return ang0, signo


def aplicar_barrido_rom(arm: bpy.types.Object, articulacion: str, t: float) -> dict:
    """Aplica el barrido ROM aislado `articulacion` en `t ∈ [0.0, 1.0]` desde reposo limpio.

    Devuelve metadatos del estado aplicado (`angulo_objetivo_deg`, `angulo_real_deg`,
    `centro_mundo`, `etiqueta`). Funciona con seguridad incluso si huesos opcionales
    como `patella.L` o `clavicle.L` no existen en el rig actual.
    """
    t = max(0.0, min(1.0, float(t)))
    art = ALIAS_ARTICULACIONES.get(articulacion, articulacion)
    spec = SPECS_ARTICULACIONES[art]

    P.reposo(arm)
    # Desactivar IK en las extremidades para barridos articulares aislados puros (FK)
    P.set_ik(arm, front_l=0.0, front_r=0.0, back_l=0.0, back_r=0.0, scapula_track=0.0)
    pb = arm.pose.bones

    ang_obj = None
    ang_real = None

    if art == "hombro_escapula":
        ang_min, ang_max = A.ROM_ARTICULAR_DEG["hombro_flex_ext"]
        ang_obj = ang_min + t * (ang_max - ang_min)
        u = 2.0 * t - 1.0  # -1 = flexión, 0 = neutro, +1 = extensión
        if "scapula_slide.L" in pb:
            P.desplazar_armature(arm, "scapula_slide.L", Vector((0.0, -0.014 * u, 0.008 * abs(u))))
        if "scapula.L" in pb:
            P.rotar(arm, "scapula.L", "X", -12.0 * u)
        if "humerus.L" in pb and "scapula.L" in pb:
            ang0, signo = _calibrar_eje_local_x(arm, "humerus.L", "scapula.L", misma_dir=False)
            delta = signo * (ang_obj - ang0)
            _set_rot_local(pb["humerus.L"], Euler((math.radians(delta), 0.0, 0.0), "XYZ").to_quaternion())
            bpy.context.view_layer.update()
            ang_real = medir_angulo_articular_deg(arm, "humerus.L", "scapula.L", misma_dir=False)

    elif art == "codo":
        ang_min, ang_max = A.ROM_ARTICULAR_DEG["codo_flex_ext"]
        ang_obj = ang_min + t * (ang_max - ang_min)
        if "forearm.L" in pb and "humerus.L" in pb:
            ang0, signo = _calibrar_eje_local_x(arm, "forearm.L", "humerus.L", misma_dir=False)
            delta = signo * (ang_obj - ang0)
            _set_rot_local(pb["forearm.L"], Euler((math.radians(delta), 0.0, 0.0), "XYZ").to_quaternion())
            bpy.context.view_layer.update()
            ang_real = medir_angulo_articular_deg(arm, "forearm.L", "humerus.L", misma_dir=False)

    elif art == "cadera":
        ang_min, ang_max = A.ROM_ARTICULAR_DEG["cadera_flex_ext"]
        ang_obj = ang_min + t * (ang_max - ang_min)
        if "thigh.L" in pb and "pelvis" in pb:
            ang0, signo = _calibrar_eje_local_x(arm, "thigh.L", "pelvis", misma_dir=True)
            delta = signo * (ang_obj - ang0)
            _set_rot_local(pb["thigh.L"], Euler((math.radians(delta), 0.0, 0.0), "XYZ").to_quaternion())
            bpy.context.view_layer.update()
            ang_real = medir_angulo_articular_deg(arm, "thigh.L", "pelvis", misma_dir=True)

    elif art == "rodilla_rotula":
        ang_min, ang_max = A.ROM_ARTICULAR_DEG["rodilla_flex_ext"]
        ang_obj = ang_min + t * (ang_max - ang_min)
        if "shin.L" in pb and "thigh.L" in pb:
            ang0, signo = _calibrar_eje_local_x(arm, "shin.L", "thigh.L", misma_dir=False)
            delta = signo * (ang_obj - ang0)
            _set_rot_local(pb["shin.L"], Euler((math.radians(delta), 0.0, 0.0), "XYZ").to_quaternion())
            bpy.context.view_layer.update()
            ang_real = medir_angulo_articular_deg(arm, "shin.L", "thigh.L", misma_dir=False)

    elif art == "corvejon_aquiles":
        ang_min, ang_max = A.ROM_ARTICULAR_DEG["corvejon_flex_ext"]
        ang_obj = ang_min + t * (ang_max - ang_min)
        if "hock.L" in pb and "shin.L" in pb:
            ang0, signo = _calibrar_eje_local_x(arm, "hock.L", "shin.L", misma_dir=False)
            delta = signo * (ang_obj - ang0)
            _set_rot_local(pb["hock.L"], Euler((math.radians(delta), 0.0, 0.0), "XYZ").to_quaternion())
            bpy.context.view_layer.update()
            ang_real = medir_angulo_articular_deg(arm, "hock.L", "shin.L", misma_dir=False)

    elif art == "columna_torsion":
        # u = -1: arqueo dorsal + flexión lateral izq + torsión izq
        # u =  0: neutro
        # u = +1: extensión ventral + flexión lateral der + torsión der
        u = 2.0 * t - 1.0
        flex_lum = -32.0 * u
        flex_tor = -20.0 * u
        lat_lum = 18.0 * u
        lat_tor = 16.0 * u
        twist_lum = 16.0 * u
        twist_tor = 20.0 * u
        P.curvar_columna(
            arm,
            flex_lum=flex_lum, flex_tor=flex_tor,
            lat_lum=lat_lum, lat_tor=lat_tor,
            twist_lum=twist_lum, twist_tor=twist_tor,
        )
        P.curvar_cuello_cabeza(
            arm,
            pitch_cuello=-18.0 * u, yaw_cuello=22.0 * u, roll_cuello=12.0 * u,
            pitch_cabeza=8.0 * u, yaw_cabeza=10.0 * u,
        )
        ang_obj = 36.0 * u  # torsión acumulada nominal
        db = arm.data.bones
        if "spine_thoracic_5" in pb and "pelvis" in pb and "spine_thoracic_5" in db and "pelvis" in db:
            q_rest = db["pelvis"].matrix_local.to_quaternion().inverted() @ db["spine_thoracic_5"].matrix_local.to_quaternion()
            q_rel = pb["pelvis"].matrix.to_quaternion().inverted() @ pb["spine_thoracic_5"].matrix.to_quaternion()
            ang_real = _angulo_entre_quats_deg(q_rest, q_rel)
        else:
            ang_real = abs(ang_obj)

    bpy.context.view_layer.update()

    h_cen = spec["hueso"]
    if h_cen in pb:
        centro_w = arm.matrix_world @ pb[h_cen].head
    else:
        centro_w = spec["centro_fallback"].copy()

    etq_ang = f"{ang_real:.1f} deg" if ang_real is not None else "n/a"
    return {
        "articulacion": art,
        "titulo": spec["titulo"],
        "t": t,
        "angulo_objetivo_deg": round(ang_obj, 2) if ang_obj is not None else None,
        "angulo_real_deg": round(ang_real, 2) if ang_real is not None else None,
        "centro_mundo": centro_w,
        "cam_dir": spec["cam_dir"].copy(),
        "ortho_scale": spec["ortho_scale"],
        "etiqueta": f"{spec['titulo']} · t={int(round(t * 100))}% ({etq_ang})",
    }


# ================================================================================================
# 2. SECUENCIA DE TRANSICIÓN CONTINUA (`reposo -> sentado -> acecho -> salto_vuelo -> caminata`)
# ================================================================================================
RIG_PROPS_TRANSICION = ("ik_front_L", "ik_front_R", "ik_back_L", "ik_back_R", "scapula_auto_track")


def capturar_snapshot_pose(arm: bpy.types.Object) -> dict:
    """Captura una fotografía inmutable de todos los `pose.bones` y switches IK del armature."""
    huesos = {}
    for pb in arm.pose.bones:
        huesos[pb.name] = (
            pb.location.copy(),
            _get_rot_local_quat(pb),
            pb.scale.copy(),
        )
    props = {k: float(arm[k]) for k in RIG_PROPS_TRANSICION if k in arm}
    return {"huesos": huesos, "props": props}


def aplicar_snapshot_interpolado(arm: bpy.types.Object, snap_a: dict, snap_b: dict, alpha: float):
    """Interpola linealmente (lerp/slerp) entre dos snapshots de pose sobre el armature."""
    a = max(0.0, min(1.0, float(alpha)))
    pb_map = arm.pose.bones
    h_a, h_b = snap_a["huesos"], snap_b["huesos"]
    for nombre, pb in pb_map.items():
        if nombre not in h_a or nombre not in h_b:
            continue
        loc_a, q_a, sc_a = h_a[nombre]
        loc_b, q_b, sc_b = h_b[nombre]
        pb.location = loc_a.lerp(loc_b, a)
        # Asegurar camino más corto en slerp
        qb_adj = q_b if q_a.dot(q_b) >= 0.0 else -q_b
        _set_rot_local(pb, q_a.slerp(qb_adj, a))
        pb.scale = sc_a.lerp(sc_b, a)

    p_a, p_b = snap_a["props"], snap_b["props"]
    for k in RIG_PROPS_TRANSICION:
        if k in p_a and k in p_b:
            arm[k] = p_a[k] * (1.0 - a) + p_b[k] * a

    arm.update_tag()
    bpy.context.view_layer.update()


def preparar_secuencia_transicion(arm: bpy.types.Object, objs_ref: list[bpy.types.Object]) -> list[tuple[str, dict]]:
    """Precalcula snapshots de `reposo -> sentado -> acecho -> salto_vuelo -> caminata`."""
    definiciones = [
        ("reposo",      lambda a, o: (P.reposo(a), P.asentar_en_piso(a, o, 0.002))),
        ("sentado",     P.pose_02_sentado_clasico),
        ("acecho",      P.pose_10_acecho_agazapado),
        ("salto_vuelo", P.pose_12_salto_vuelo),
        ("caminata",    P.pose_14_caminata_paso),
    ]
    snaps = []
    for nombre, fn in definiciones:
        fn(arm, objs_ref)
        snaps.append((nombre, capturar_snapshot_pose(arm)))
    P.reposo(arm)
    return snaps


def aplicar_transicion_continua(arm: bpy.types.Object, snaps: list[tuple[str, dict]], t: float) -> dict:
    """Evalúa la secuencia continua de poses en `t ∈ [0.0, 1.0]`."""
    t = max(0.0, min(1.0, float(t)))
    n_seg = len(snaps) - 1
    if n_seg <= 0:
        return {"t": t, "tramo": "reposo", "etiqueta": "Transicion · reposo"}
    u = t * n_seg
    idx = min(int(u), n_seg - 1)
    alpha = u - idx
    nom_a, snap_a = snaps[idx]
    nom_b, snap_b = snaps[idx + 1]
    aplicar_snapshot_interpolado(arm, snap_a, snap_b, alpha)
    return {
        "t": t,
        "tramo": f"{nom_a}->{nom_b}",
        "alpha": round(alpha, 3),
        "etiqueta": f"Transicion {nom_a} -> {nom_b} ({int(round(alpha * 100))}%)",
    }


# ================================================================================================
# 3. AUDITORÍAS CUANTITATIVAS BLOQUEANTES (GATES 1, 2 Y 4)
# ================================================================================================
def _estados_por_defecto(objs_ref: list[bpy.types.Object]) -> list[tuple[str, Callable]]:
    """Conjunto representativo de poses extremas para auditoría rápida y reproducible."""
    return [
        ("00_reposo",                 lambda a: (P.reposo(a), P.asentar_en_piso(a, objs_ref, 0.002))),
        ("02_sentado_clasico",        lambda a: P.pose_02_sentado_clasico(a, objs_ref)),
        ("04_esfinge_pan",            lambda a: P.pose_04_esfinge_pan(a, objs_ref)),
        ("06_durmiendo_enroscado",    lambda a: P.pose_06_durmiendo_enroscado(a, objs_ref)),
        ("08_estiramiento_delantero", lambda a: P.pose_08_estiramiento_delantero(a, objs_ref)),
        ("10_acecho_agazapado",       lambda a: P.pose_10_acecho_agazapado(a, objs_ref)),
        ("11_salto_carga",            lambda a: P.pose_11_salto_carga(a, objs_ref)),
        ("12_salto_vuelo",            lambda a: P.pose_12_salto_vuelo(a, objs_ref)),
        ("13_arco_defensivo",         lambda a: P.pose_13_arco_defensivo(a, objs_ref)),
        ("14_caminata_paso",          lambda a: P.pose_14_caminata_paso(a, objs_ref)),
    ]


def _check(valor, umbral: str, ok: bool, detalle: str = "") -> dict:
    return {
        "valor": valor,
        "umbral": umbral,
        "pass": bool(ok),
        "detalle": detalle,
    }


def verificar_cero_ciclos_dependencia(arm: bpy.types.Object | None) -> dict:
    """Captura fd 1 y fd 2 reales durante una reconstrucción de depsgraph y cuenta ciclos.

    En Blender 5.0.1 el logger `depsgraph` emite `Dependency cycle detected:` por stdout (fd 1)
    al reconstruir relaciones del grafo. Capturamos ambos fd 1 y fd 2 a archivos temporales
    dentro del directorio de render (compatible con Flatpak y Blender nativo).
    """
    if arm is None:
        return _check(0, "== 0", True, "Armature no presente en esta fase")

    tmp_dir = RENDER_DIR if os.path.isdir(RENDER_DIR) else tempfile.gettempdir()
    os.makedirs(tmp_dir, exist_ok=True)
    p1 = os.path.join(tmp_dir, f"_depcheck_fd1_{os.getpid()}.log")
    p2 = os.path.join(tmp_dir, f"_depcheck_fd2_{os.getpid()}.log")

    dummy = bpy.data.objects.new("_dep_probe_rom", None)
    sys.stdout.flush()
    sys.stderr.flush()
    saved_fd1 = os.dup(1)
    saved_fd2 = os.dup(2)
    try:
        with open(p1, "w", encoding="utf-8") as f1, open(p2, "w", encoding="utf-8") as f2:
            os.dup2(f1.fileno(), 1)
            os.dup2(f2.fileno(), 2)
            # Enlazar un objeto vacío fuerza reconstrucción de relaciones del depsgraph
            bpy.context.scene.collection.objects.link(dummy)
            arm.update_tag()
            bpy.context.view_layer.update()
            bpy.context.evaluated_depsgraph_get().update()
            sys.stdout.flush()
            sys.stderr.flush()
    finally:
        os.dup2(saved_fd1, 1)
        os.dup2(saved_fd2, 2)
        os.close(saved_fd1)
        os.close(saved_fd2)
        if dummy.name in bpy.data.objects:
            bpy.data.objects.remove(dummy, do_unlink=True)
        bpy.context.view_layer.update()

    texto = ""
    for path in (p1, p2):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    texto += fh.read() + "\n"
            finally:
                try:
                    os.unlink(path)
                except OSError:
                    pass

    n_ocurrencias = texto.count("Dependency cycle detected")
    m_det = re.findall(r"Detected\s+(\d+)\s+dependency cycles", texto)
    n_detectados = max([n_ocurrencias] + [int(x) for x in m_det]) if (n_ocurrencias or m_det) else 0
    lineas_ciclo = [ln.strip() for ln in texto.splitlines() if "Dependency cycle" in ln or "depends on" in ln]
    detalle = "; ".join(lineas_ciclo[:4]) if lineas_ciclo else "0 ciclos en depsgraph verificado (fd1+fd2)"
    return _check(n_detectados, "== 0", n_detectados == 0, detalle)


def _bvh_desde_objetos(objetos: list[bpy.types.Object], deps) -> tuple[BVHTree | None, list[Vector]]:
    """Construye un `BVHTree` combinado en espacio mundo desde mallas evaluadas."""
    verts: list[Vector] = []
    polys: list[tuple[int, ...]] = []
    offset = 0
    for obj in objetos:
        if obj is None or obj.type != "MESH":
            continue
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        try:
            mw = ev.matrix_world
            n_v = len(mesh.vertices)
            if n_v == 0:
                continue
            verts.extend(mw @ v.co for v in mesh.vertices)
            for p in mesh.polygons:
                polys.append(tuple(idx + offset for idx in p.vertices))
            offset += n_v
        finally:
            ev.to_mesh_clear()
    if not verts or not polys:
        return None, []
    return BVHTree.FromPolygons(verts, polys), verts


def _bvh_y_aabb_por_objeto(objetos: list[bpy.types.Object], deps) -> list[tuple[str, BVHTree, Vector, Vector]]:
    """Construye `(nombre, bvh, bb_min, bb_max)` por objeto malla en espacio mundo."""
    res = []
    for obj in objetos:
        if obj is None or obj.type != "MESH":
            continue
        if obj.name.startswith("Ref_Ojo") or obj.name.startswith("Cartilago_"):
            continue
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        try:
            mw = ev.matrix_world
            verts = [mw @ v.co for v in mesh.vertices]
            polys = [tuple(p.vertices) for p in mesh.polygons]
            if not verts or not polys:
                continue
            mn = Vector((min(v.x for v in verts), min(v.y for v in verts), min(v.z for v in verts)))
            mx = Vector((max(v.x for v in verts), max(v.y for v in verts), max(v.z for v in verts)))
            bvh = BVHTree.FromPolygons(verts, polys)
            res.append((obj.name, bvh, mn, mx))
        finally:
            ev.to_mesh_clear()
    return res


def _punto_dentro_bvh(bvh: BVHTree, p: Vector, max_dist: float = 0.03) -> tuple[bool, float]:
    """Determina con raycast parity + normal si `p` está dentro de una malla cerrada."""
    loc, normal, _, dist = bvh.find_nearest(p)
    if loc is None or normal is None or dist > max_dist:
        return False, 0.0
    if (p - loc).dot(normal) >= 0.0:
        return False, 0.0
    # Confirmación por paridad de intersecciones (evita falsos positivos en costillas delgadas)
    ray_dir = Vector((0.831, 0.397, 0.389)).normalized()
    hits = 0
    origin = p + ray_dir * 1e-5
    for _ in range(16):
        h_loc, _, _, _ = bvh.ray_cast(origin, ray_dir)
        if h_loc is None:
            break
        hits += 1
        origin = h_loc + ray_dir * 1e-4
    return (hits % 2 == 1), float(dist)


def auditar_cinematica_osea(arm: bpy.types.Object | None,
                            por_hueso: dict[str, list[bpy.types.Object]] | None,
                            estados_eval: list[tuple[str, Callable]] | None = None,
                            articulaciones_rom: list[str] | None = None) -> dict:
    """Ejecuta todas las auditorías cuantitativas bloqueantes de Gate 1 (cinemática ósea)."""
    if arm is None:
        return {"disponible": False}

    por_hueso = por_hueso or {}
    objs_esq = [o for lst in por_hueso.values() for o in lst]
    if estados_eval is None:
        estados_eval = _estados_por_defecto(objs_esq)
    arts = resolver_articulaciones(articulaciones_rom)

    pb = arm.pose.bones
    db = arm.data.bones

    # Precalcular referencias en reposo
    P.reposo(arm)
    bpy.context.view_layer.update()

    # 1. Existencia de LIMIT_ROTATION en articulaciones mayores
    huesos_limite_req = [
        "humerus.L", "humerus.R",
        "forearm.L", "forearm.R",
        "carpus.L", "carpus.R",
        "thigh.L", "thigh.R",
        "shin.L", "shin.R",
        "hock.L", "hock.R",
        "spine_lumbar_1", "spine_thoracic_1",
    ]
    faltan_limites = []
    for h in huesos_limite_req:
        if h not in pb:
            continue
        tiene = any(c.type == "LIMIT_ROTATION" and not c.mute for c in pb[h].constraints)
        if not tiene:
            faltan_limites.append(h)

    # 2. Estabilidad de pole targets (bug de emparentamiento a ik_paw_* en #8)
    max_pole_jump_mm = 0.0
    pole_detalles = []
    for ik_paw, pole_b in (("ik_paw_back.L", "pole_knee.L"), ("ik_paw_front.L", "pole_elbow.L")):
        if ik_paw in pb and pole_b in pb:
            P.reposo(arm)
            pos0 = (arm.matrix_world @ pb[pole_b].head).copy()
            P.rotar(arm, ik_paw, "Z", 20.0)
            pos1 = (arm.matrix_world @ pb[pole_b].head).copy()
            salto_mm = (pos1 - pos0).length * 1000.0
            if salto_mm > max_pole_jump_mm:
                max_pole_jump_mm = salto_mm
            if salto_mm > 5.0:
                pole_detalles.append(f"{pole_b} salta {salto_mm:.1f} mm al rotar {ik_paw} +20 deg")
    P.reposo(arm)

    # Referencias para rótula en reposo (por lado)
    rotula_ref = {}
    for suf, signo in ((".L", 1), (".R", -1)):
        H_lado = A.lado(A.PATA_TRAS_L, signo)
        if f"thigh{suf}" in db and f"shin{suf}" in db:
            m_th0_inv = (arm.matrix_world @ db[f"thigh{suf}"].matrix_local).inverted()
            m_sh0_inv = (arm.matrix_world @ db[f"shin{suf}"].matrix_local).inverted()
            p_pat0 = H_lado["patella"].copy()
            p_tub0 = H_lado["knee"].lerp(H_lado["hock"], 0.14) + Vector((0.0, -0.008, 0.0))
            rotula_ref[suf] = {
                "pat_local_thigh": m_th0_inv @ p_pat0,
                "tub_local_shin": m_sh0_inv @ p_tub0,
                "dist_reposo_mm": (p_pat0 - p_tub0).length * 1000.0,
            }

    # Referencias para esternón en reposo
    segs_tor = {k: v for k, v in E.puntos_columna_rig().items() if k.startswith("spine_thoracic_")}
    pts_est = A._muestrear_tramo([A.ESTERNON["manubrium"], A.ESTERNON["mid"], A.ESTERNON["xiphoid"]], 9)
    est_duenos = []
    for p0, p1 in zip(pts_est, pts_est[1:]):
        pm = (p0 + p1) * 0.5
        est_duenos.append(E._hueso_mas_cercano(Vector((0.0, pm.y, 0.235)), segs_tor))
    est_juntas = []
    for idx_j in range(1, len(pts_est) - 1):
        ha, hb = est_duenos[idx_j - 1], est_duenos[idx_j]
        if ha != hb and ha in db and hb in db:
            pt = pts_est[idx_j]
            est_juntas.append((
                ha, hb,
                (arm.matrix_world @ db[ha].matrix_local).inverted() @ pt,
                (arm.matrix_world @ db[hb].matrix_local).inverted() @ pt,
            ))
    obj_esternon_dedicado = None
    for objs_l in por_hueso.values():
        for o in objs_l:
            if "esternon" in o.name.lower() or "sternum" in o.name.lower():
                obj_esternon_dedicado = o

    # Referencias para TORAX_ELIPSOIDE en espacio de `spine_thoracic_3`
    thor_ref_bone = "spine_thoracic_3" if "spine_thoracic_3" in db else None
    m_thor0_inv = (arm.matrix_world @ db[thor_ref_bone].matrix_local).inverted() if thor_ref_bone else Matrix.Identity(4)
    tor_objs = []
    for h_k, lst in por_hueso.items():
        if h_k.startswith("spine_thoracic_"):
            tor_objs.extend(lst)

    # Acumuladores en todas las poses evaluadas
    max_scale_err = 0.0
    scale_worst = ""

    max_rom_exceso = 0.0
    rom_violaciones = []

    max_sep_bisagra_mm = 0.0
    max_sep_esferica_mm = 0.0
    disloc_detalles = []

    max_escapula_overlap = 0
    min_escapula_dist_mm = 999.0
    max_escapula_med_mm = 0.0
    escapula_detalles = []

    max_rotula_deriva_mm = 0.0
    rotula_worst = ""

    max_esternon_gap_mm = 0.0
    esternon_worst = ""

    huesos_rigidos = [
        b.name for b in db
        if b.use_deform and not b.name.startswith("m_")
    ]

    pares_rom = [
        ("hombro_flex_ext",   "humerus", "scapula", False),
        ("codo_flex_ext",     "forearm", "humerus", False),
        ("cadera_flex_ext",   "thigh",   "pelvis",  True),
        ("rodilla_flex_ext",  "shin",    "thigh",   False),
        ("corvejon_flex_ext", "hock",    "shin",    False),
    ]

    pares_bisagra = [
        ("humerus.L", "forearm.L"), ("humerus.R", "forearm.R"),
        ("forearm.L", "carpus.L"),  ("forearm.R", "carpus.R"),
        ("thigh.L",   "shin.L"),    ("thigh.R",   "shin.R"),
        ("shin.L",    "hock.L"),    ("shin.R",    "hock.R"),
    ]
    pares_esferica = [
        ("scapula.L", "humerus.L"), ("scapula.R", "humerus.R"),
    ]
    # Posición local del acetábulo en pelvis para validar separación esférica de cadera
    acet_local = {}
    if "pelvis" in db:
        m_pel0_inv = (arm.matrix_world @ db["pelvis"].matrix_local).inverted()
        for suf, signo in ((".L", 1), (".R", -1)):
            acet_local[suf] = m_pel0_inv @ A.lado(A.PELVIS_L, signo)["acetabulum"]

    def _evaluar_rotula(etiqueta_est: str):
        nonlocal max_rotula_deriva_mm, rotula_worst
        for suf, ref in rotula_ref.items():
            if f"patella{suf}" in pb:
                p_pat = arm.matrix_world @ pb[f"patella{suf}"].head
            elif f"thigh{suf}" in pb:
                p_pat = (arm.matrix_world @ pb[f"thigh{suf}"].matrix) @ ref["pat_local_thigh"]
            else:
                continue
            p_tub = (arm.matrix_world @ pb[f"shin{suf}"].matrix) @ ref["tub_local_shin"]
            dist_mm = (p_pat - p_tub).length * 1000.0
            deriva = abs(dist_mm - ref["dist_reposo_mm"])
            if deriva > max_rotula_deriva_mm:
                max_rotula_deriva_mm = deriva
                rotula_worst = f"{etiqueta_est} ({suf}: {dist_mm:.1f} vs {ref['dist_reposo_mm']:.1f} mm)"

    for est_nom, fn_est in estados_eval:
        fn_est(arm)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()

        # A. Rigidez ósea
        for h in huesos_rigidos:
            if h not in pb:
                continue
            sc = pb[h].matrix.to_scale()
            err = max(abs(sc.x - 1.0), abs(sc.y - 1.0), abs(sc.z - 1.0))
            if err > max_scale_err:
                max_scale_err = err
                scale_worst = f"{est_nom}/{h}: {err:.5f}"

        # B. Cumplimiento ROM + verificación de plano en carpo/bisagras
        for rom_key, h_base, p_base, misma_dir in pares_rom:
            r_min, r_max = A.ROM_ARTICULAR_DEG[rom_key]
            for suf in (".L", ".R"):
                h_n = f"{h_base}{suf}"
                p_n = p_base if p_base == "pelvis" else f"{p_base}{suf}"
                ang = medir_angulo_articular_deg(arm, h_n, p_n, misma_dir=misma_dir)
                if ang is None:
                    continue
                exceso = max(0.0, r_min - ang, ang - r_max)
                if exceso > max_rom_exceso:
                    max_rom_exceso = exceso
                if exceso > 3.0:
                    rom_violaciones.append(f"{est_nom}/{h_n}={ang:.1f}° (ROM {r_min:.0f}-{r_max:.0f}°)")

        # Desviación lateral fuera de plano en carpo (detecta el bug Z=+96°..102° en esfinge/enroscado!)
        for suf in (".L", ".R"):
            if f"carpus{suf}" in pb and f"forearm{suf}" in pb:
                q_rel = pb[f"forearm{suf}"].matrix.to_quaternion().inverted() @ pb[f"carpus{suf}"].matrix.to_quaternion()
                eul_rel = q_rel.to_euler("XYZ")
                lat_deg = abs(math.degrees(eul_rel.z))
                if lat_deg > 35.0:
                    exceso_c = lat_deg - 35.0
                    if exceso_c > max_rom_exceso:
                        max_rom_exceso = exceso_c
                    rom_violaciones.append(f"{est_nom}/carpus{suf} desv. lateral Z={lat_deg:.1f}° (>35°)")

        # Flexión lateral espinal acumulada
        max_lat_v = A.ROM_ARTICULAR_DEG["columna_flex_lat_max"]
        for pref, n_segs_c, n_verts in (("spine_lumbar_", 4, 7), ("spine_thoracic_", 5, 13)):
            lim_seg = max_lat_v * (n_verts / n_segs_c)
            for i_s in range(1, n_segs_c + 1):
                h_s = f"{pref}{i_s}"
                if h_s in pb:
                    q_loc = _get_rot_local_quat(pb[h_s])
                    lat_s = abs(math.degrees(q_loc.to_euler("XYZ").z))
                    if lat_s > lim_seg + 3.0:
                        ex_s = lat_s - lim_seg
                        if ex_s > max_rom_exceso:
                            max_rom_exceso = ex_s
                        rom_violaciones.append(f"{est_nom}/{h_s} lat={lat_s:.1f}° (lim {lim_seg:.1f}°)")

        # C. Separación / dislocación articular y error IK
        for h_p, h_c in pares_bisagra:
            if h_p in pb and h_c in pb:
                sep = (pb[h_p].tail - pb[h_c].head).length * 1000.0
                if sep > max_sep_bisagra_mm:
                    max_sep_bisagra_mm = sep
                if sep > 2.0:
                    disloc_detalles.append(f"{est_nom}/{h_p}->{h_c}: {sep:.2f} mm")

        for h_p, h_c in pares_esferica:
            if h_p in pb and h_c in pb:
                sep = (pb[h_p].tail - pb[h_c].head).length * 1000.0
                if sep > max_sep_esferica_mm:
                    max_sep_esferica_mm = sep
                if sep > 3.5:
                    disloc_detalles.append(f"{est_nom}/{h_p}->{h_c}: {sep:.2f} mm")

        if "pelvis" in pb:
            m_pel_w = arm.matrix_world @ pb["pelvis"].matrix
            for suf, loc_a in acet_local.items():
                if f"thigh{suf}" in pb:
                    p_acet = m_pel_w @ loc_a
                    p_hip = arm.matrix_world @ pb[f"thigh{suf}"].head
                    sep = (p_acet - p_hip).length * 1000.0
                    if sep > max_sep_esferica_mm:
                        max_sep_esferica_mm = sep
                    if sep > 3.5:
                        disloc_detalles.append(f"{est_nom}/acetabulum{suf}: {sep:.2f} mm")

        for suf, p_s in ((".L", "L"), (".R", "R")):
            if float(arm.get(f"ik_front_{p_s}", 0.0)) > 0.5:
                if f"forearm{suf}" in pb and f"ik_wrist_target{suf}" in pb:
                    err_ik = (pb[f"forearm{suf}"].tail - pb[f"ik_wrist_target{suf}"].head).length * 1000.0
                    if err_ik > max_sep_bisagra_mm:
                        max_sep_bisagra_mm = err_ik
                    if err_ik > 2.0:
                        disloc_detalles.append(f"{est_nom}/IK_wrist{suf}: {err_ik:.2f} mm")
            if float(arm.get(f"ik_back_{p_s}", 0.0)) > 0.5:
                if f"shin{suf}" in pb and f"ik_hock_target{suf}" in pb:
                    err_ik = (pb[f"shin{suf}"].tail - pb[f"ik_hock_target{suf}"].head).length * 1000.0
                    if err_ik > max_sep_bisagra_mm:
                        max_sep_bisagra_mm = err_ik
                    if err_ik > 2.0:
                        disloc_detalles.append(f"{est_nom}/IK_hock{suf}: {err_ik:.2f} mm")

        # D. Banda de deslizamiento escapular sobre costillas / TORAX_ELIPSOIDE
        if tor_objs and thor_ref_bone and thor_ref_bone in pb:
            bvh_tor, _ = _bvh_desde_objetos(tor_objs, deps)
            m_thor_cur = arm.matrix_world @ pb[thor_ref_bone].matrix
            m_world_to_thor_rest = m_thor0_inv.inverted() @ m_thor_cur.inverted()
            # Transformación exacta de punto mundo actual -> espacio reposo del tórax:
            # p_rest_thor = (arm_w @ db[thor].matrix_local) @ (arm_w @ pb[thor].matrix)^-1 @ p_w
            m_to_rest_thor = (arm.matrix_world @ db[thor_ref_bone].matrix_local) @ m_thor_cur.inverted()
            c_el = A.TORAX_ELIPSOIDE["centro"]
            r_el = A.TORAX_ELIPSOIDE["radios"]

            for suf in (".L", ".R"):
                objs_sc = por_hueso.get(f"scapula{suf}", [])
                if not objs_sc or bvh_tor is None:
                    continue
                bvh_sc, verts_sc = _bvh_desde_objetos(objs_sc, deps)
                if bvh_sc is None:
                    continue
                n_ov = len(bvh_sc.overlap(bvh_tor))
                if n_ov > max_escapula_overlap:
                    max_escapula_overlap = n_ov

                dists_signed = []
                for vw in verts_sc:
                    loc, _, _, d = bvh_tor.find_nearest(vw)
                    if loc is None:
                        continue
                    pr = m_to_rest_thor @ vw
                    rn = math.sqrt(
                        ((pr.x - c_el.x) / r_el.x) ** 2
                        + ((pr.y - c_el.y) / r_el.y) ** 2
                        + ((pr.z - c_el.z) / r_el.z) ** 2
                    )
                    # Signo negativo si cae dentro del elipsoide torácico
                    d_mm = (-d if rn < 0.98 else d) * 1000.0
                    dists_signed.append(d_mm)
                if dists_signed:
                    dists_signed.sort()
                    d_min = dists_signed[0]
                    d_med = dists_signed[len(dists_signed) // 2]
                    if d_min < min_escapula_dist_mm:
                        min_escapula_dist_mm = d_min
                    if d_med > max_escapula_med_mm:
                        max_escapula_med_mm = d_med
                    if n_ov > 0 or d_min < 0.0 or d_med > 10.0:
                        escapula_detalles.append(
                            f"{est_nom}/scapula{suf}: ov={n_ov}f, min={d_min:.1f}mm, med={d_med:.1f}mm"
                        )

        # E. Seguimiento de rótula en poses
        _evaluar_rotula(est_nom)

        # F. Estabilidad del esternón
        if obj_esternon_dedicado is None and est_juntas:
            for ha, hb, la, lb in est_juntas:
                pa = (arm.matrix_world @ pb[ha].matrix) @ la
                pb_pt = (arm.matrix_world @ pb[hb].matrix) @ lb
                gap_mm = (pa - pb_pt).length * 1000.0
                if gap_mm > max_esternon_gap_mm:
                    max_esternon_gap_mm = gap_mm
                    esternon_worst = f"{est_nom} ({ha}<->{hb}: {gap_mm:.1f} mm)"

    # G. Continuidad angular en barridos ROM aislados + seguimiento de rótula en barrido rodilla
    huesos_cont = [
        h for h in ("scapula.L", "humerus.L", "forearm.L", "thigh.L", "shin.L", "hock.L")
        if h in pb
    ]
    max_salto_rom_deg = 0.0
    salto_rom_worst = ""
    for art in arts:
        prev_q = None
        for step in range(11):
            t_v = step / 10.0
            aplicar_barrido_rom(arm, art, t_v)
            if art == "rodilla_rotula":
                _evaluar_rotula(f"ROM_rodilla_t={t_v:.1f}")
            cur_q = {h: pb[h].matrix.to_quaternion() for h in huesos_cont}
            if prev_q is not None:
                for h in huesos_cont:
                    ang_step = _angulo_entre_quats_deg(prev_q[h], cur_q[h])
                    if ang_step > max_salto_rom_deg:
                        max_salto_rom_deg = ang_step
                        salto_rom_worst = f"ROM/{art} t={t_v:.1f} {h}: {ang_step:.1f}°"
            prev_q = cur_q

    # Continuidad en secuencia de transición continua (detecta pole flips)
    snaps = preparar_secuencia_transicion(arm, objs_esq)
    max_salto_trans_deg = 0.0
    salto_trans_worst = ""
    prev_q = None
    n_trans_steps = 48
    for step in range(n_trans_steps + 1):
        t_v = step / n_trans_steps
        info_t = aplicar_transicion_continua(arm, snaps, t_v)
        cur_q = {h: pb[h].matrix.to_quaternion() for h in huesos_cont}
        if prev_q is not None:
            for h in huesos_cont:
                ang_step = _angulo_entre_quats_deg(prev_q[h], cur_q[h])
                if ang_step > max_salto_trans_deg:
                    max_salto_trans_deg = ang_step
                    salto_trans_worst = f"Trans/{info_t['tramo']} t={t_v:.2f} {h}: {ang_step:.1f}°"
        prev_q = cur_q

    P.reposo(arm)

    ok_escapula = (
        max_escapula_overlap == 0
        and (min_escapula_dist_mm >= 0.0 if min_escapula_dist_mm < 900.0 else True)
        and max_escapula_med_mm <= 10.0
    )
    ok_disloc = (max_sep_bisagra_mm <= 2.0 and max_sep_esferica_mm <= 3.5)

    return {
        "rigidez_osea": _check(
            round(max_scale_err, 6), "< 1e-3", max_scale_err < 1e-3,
            f"peor={scale_worst}" if scale_worst else "OK",
        ),
        "limites_rotacion_existentes": _check(
            len(faltan_limites), "== 0 faltantes", len(faltan_limites) == 0,
            f"faltan LIMIT_ROTATION en: {', '.join(faltan_limites)}" if faltan_limites else "Todos presentes",
        ),
        "cumplimiento_rom_poses": _check(
            round(max_rom_exceso, 2), "<= 3.0 deg", len(rom_violaciones) == 0,
            "; ".join(rom_violaciones[:5]) if rom_violaciones else "Todas dentro de A.ROM_ARTICULAR_DEG ± 3°",
        ),
        "dislocacion_y_error_ik": _check(
            {"bisagra_mm": round(max_sep_bisagra_mm, 2), "esferica_mm": round(max_sep_esferica_mm, 2)},
            "<= 2.0 mm bisagra / <= 3.5 mm esferica",
            ok_disloc,
            "; ".join(disloc_detalles[:5]) if disloc_detalles else "Sin dislocación ni error IK",
        ),
        "estabilidad_pole_targets": _check(
            round(max_pole_jump_mm, 2), "<= 5.0 mm (rot +20 deg paw)", max_pole_jump_mm <= 5.0,
            "; ".join(pole_detalles) if pole_detalles else "Pole targets desacoplados de rotación de pata",
        ),
        "banda_deslizamiento_escapular": _check(
            {
                "overlap_caras": max_escapula_overlap,
                "min_dist_mm": round(min_escapula_dist_mm, 2) if min_escapula_dist_mm < 900.0 else None,
                "max_med_mm": round(max_escapula_med_mm, 2),
            },
            "0 caras solape, min >= 0 mm, med <= 10 mm",
            ok_escapula,
            "; ".join(escapula_detalles[:4]) if escapula_detalles else "Deslizamiento escapular en banda",
        ),
        "seguimiento_rotula": _check(
            round(max_rotula_deriva_mm, 2), "<= 3.5 mm", max_rotula_deriva_mm <= 3.5,
            f"peor={rotula_worst}" if rotula_worst else "Sin datos de rótula",
        ),
        "continuidad_angular_rom": _check(
            {"rom_max_deg": round(max_salto_rom_deg, 2), "transicion_max_deg": round(max_salto_trans_deg, 2)},
            "<= 20.0 deg/paso",
            max_salto_rom_deg <= 20.0 and max_salto_trans_deg <= 20.0,
            f"ROM: {salto_rom_worst} | Trans: {salto_trans_worst}",
        ),
        "estabilidad_esternon": _check(
            round(max_esternon_gap_mm, 2), "<= 3.0 mm", max_esternon_gap_mm <= 3.0,
            f"peor={esternon_worst}" if esternon_worst else "Continuidad esternal OK",
        ),
    }


def _particionar_islas_musculares(obj_musculos: bpy.types.Object) -> list[dict]:
    """Separa `Musculos_Ecorche` en sus ~56 islas conectadas con metadatos de reposo."""
    mesh = obj_musculos.data
    n_v = len(mesh.vertices)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in mesh.edges:
        a, b = e.vertices
        adj[a].append(b)
        adj[b].append(a)

    # Mapa vertex_group index -> nombre
    vg_names = {vg.index: vg.name for vg in obj_musculos.vertex_groups}

    # Mapa uv por vértice (v = coordenada longitudinal t ∈ [0, 1])
    uv_v = [0.5] * n_v
    if mesh.uv_layers.active is not None:
        uv_data = mesh.uv_layers.active.data
        for poly in mesh.polygons:
            for li in poly.loop_indices:
                vi = mesh.loops[li].vertex_index
                uv_v[vi] = float(uv_data[li].uv[1])

    # Caras por vértice
    v_to_polys: list[list[int]] = [[] for _ in range(n_v)]
    for pi, poly in enumerate(mesh.polygons):
        for vi in poly.vertices:
            v_to_polys[vi].append(pi)

    visitado = [False] * n_v
    islas = []
    for start in range(n_v):
        if visitado[start]:
            continue
        cola = deque([start])
        visitado[start] = True
        verts_i = []
        polys_set = set()
        while cola:
            u = cola.popleft()
            verts_i.append(u)
            for pi in v_to_polys[u]:
                polys_set.add(pi)
            for nb in adj[u]:
                if not visitado[nb]:
                    visitado[nb] = True
                    cola.append(nb)

        # Nombre inferido por vertex group dominante (`m_*` o banda de tronco)
        vg_counts: dict[str, float] = {}
        for vi in verts_i:
            for g in mesh.vertices[vi].groups:
                gn = vg_names.get(g.group, "")
                if gn:
                    vg_counts[gn] = vg_counts.get(gn, 0.0) + g.weight
        m_groups = [(k, w) for k, w in vg_counts.items() if k.startswith("m_")]
        if m_groups:
            nombre = max(m_groups, key=lambda kv: kv[1])[0]
        else:
            cx = sum(mesh.vertices[vi].co.x for vi in verts_i) / max(len(verts_i), 1)
            cz = sum(mesh.vertices[vi].co.z for vi in verts_i) / max(len(verts_i), 1)
            suf = ".L" if cx >= 0 else ".R"
            if cz > 0.22:
                nombre = f"banda_erector{suf}"
            elif abs(cx) > 0.025:
                nombre = f"banda_obliquus{suf}"
            else:
                nombre = f"banda_rectus{suf}"

        # Triangulación de las caras de la isla para cálculo ultrarrápido de volumen firmado
        tris = []
        for pi in polys_set:
            vs = mesh.polygons[pi].vertices
            if len(vs) == 3:
                tris.append((vs[0], vs[1], vs[2]))
            elif len(vs) == 4:
                tris.append((vs[0], vs[1], vs[2]))
                tris.append((vs[0], vs[2], vs[3]))
            else:
                for k in range(1, len(vs) - 1):
                    tris.append((vs[0], vs[k], vs[k + 1]))

        # Vértices de origen (uv.v <= 0.06), vientre (0.35..0.65), inserción (>= 0.94) y cuerpo (0.10..0.90)
        v_orig = [vi for vi in verts_i if uv_v[vi] <= 0.06]
        v_ins = [vi for vi in verts_i if uv_v[vi] >= 0.94]
        v_mid = [vi for vi in verts_i if 0.35 <= uv_v[vi] <= 0.65]
        v_belly = [vi for vi in verts_i if 0.10 <= uv_v[vi] <= 0.90]
        if not v_belly:
            v_belly = list(verts_i)

        islas.append({
            "nombre": nombre,
            "verts": verts_i,
            "tris": tris,
            "v_orig": v_orig,
            "v_ins": v_ins,
            "v_mid": v_mid or verts_i,
            "v_belly": v_belly,
        })

    return islas


def _volumen_firmado_tris(coords: list[Vector], tris: list[tuple[int, int, int]]) -> float:
    """Calcula el volumen firmado exacto (m^3) de una isla cerrada triangulada."""
    vol = 0.0
    for i0, i1, i2 in tris:
        vol += coords[i0].dot(coords[i1].cross(coords[i2]))
    return vol / 6.0


def auditar_cinematica_muscular(arm: bpy.types.Object | None,
                                obj_musculos: bpy.types.Object | None,
                                por_hueso: dict[str, list[bpy.types.Object]] | None,
                                estados_eval: list[tuple[str, Callable]] | None = None) -> dict:
    """Ejecuta todas las auditorías cuantitativas bloqueantes de Gate 2 (cinemática muscular)."""
    if arm is None or obj_musculos is None:
        return {"disponible": False}

    por_hueso = por_hueso or {}
    objs_esq = [o for lst in por_hueso.values() for o in lst]
    if estados_eval is None:
        estados_eval = _estados_por_defecto(objs_esq)

    P.reposo(arm)
    bpy.context.view_layer.update()
    deps0 = bpy.context.evaluated_depsgraph_get()
    db = arm.data.bones
    pb = arm.pose.bones

    islas = _particionar_islas_musculares(obj_musculos)
    ev0 = obj_musculos.evaluated_get(deps0)
    mesh0 = ev0.to_mesh()
    try:
        mw0 = ev0.matrix_world
        coords0 = [mw0 @ v.co for v in mesh0.vertices]
    finally:
        ev0.to_mesh_clear()

    # Mapa nombre_musculo -> (h_orig, h_ins) desde definiciones anatómicas
    defs_mapa: dict[str, tuple[str, str]] = {}
    for d in M.definiciones_musculos_L():
        for suf in (".L", ".R"):
            ho = f"{d['h_orig']}{suf}" if f"{d['h_orig']}{suf}" in db else d["h_orig"]
            hi = f"{d['h_ins']}{suf}" if f"{d['h_ins']}{suf}" in db else d["h_ins"]
            defs_mapa[f"m_{d['nombre']}{suf}"] = (ho, hi)

    # Referencia BVH ósea en reposo (excluyendo cráneo/ojos/orejas/cola para bowstringing)
    objs_esq_post = [
        o for h, lst in por_hueso.items()
        if not h.startswith("tail_") and h not in ("eye.L", "eye.R", "ear_base.L", "ear_base.R")
        for o in lst
    ]
    bvh_esq0, _ = _bvh_desde_objetos(objs_esq_post, deps0)

    biarticulares = (
        "triceps_long", "triceps_lat", "deltoideus", "brachiocephalicus",
        "latissimus_dorsi", "quadriceps", "biceps_femoris", "semitendinosus", "gastrocnemius",
    )

    vol0_total = 0.0
    for isla in islas:
        v0 = _volumen_firmado_tris(coords0, isla["tris"])
        isla["vol0"] = abs(v0)
        isla["signo0"] = 1.0 if v0 >= 0.0 else -1.0
        vol0_total += abs(v0)

        # Anclajes locales de origen e inserción en sus huesos reales (h_orig / h_ins)
        nom = isla["nombre"]
        if nom in defs_mapa:
            ho, hi = defs_mapa[nom]
            isla["h_orig"] = ho
            isla["h_ins"] = hi
            if ho in db and isla["v_orig"]:
                m_ho_inv = (arm.matrix_world @ db[ho].matrix_local).inverted()
                c_o = sum((coords0[vi] for vi in isla["v_orig"]), Vector()) / len(isla["v_orig"])
                isla["orig_local"] = m_ho_inv @ c_o
                isla["orig_verts_local"] = [(vi, m_ho_inv @ coords0[vi]) for vi in isla["v_orig"]]
            if hi in db and isla["v_ins"]:
                m_hi_inv = (arm.matrix_world @ db[hi].matrix_local).inverted()
                c_i = sum((coords0[vi] for vi in isla["v_ins"]), Vector()) / len(isla["v_ins"])
                isla["ins_local"] = m_hi_inv @ c_i
                isla["ins_verts_local"] = [(vi, m_hi_inv @ coords0[vi]) for vi in isla["v_ins"]]

        # Distancia del vientre medio al esqueleto en reposo (para anti-bowstringing)
        isla["es_biarticular"] = any(b in nom for b in biarticulares)
        if isla["es_biarticular"] and bvh_esq0 is not None:
            c_mid0 = sum((coords0[vi] for vi in isla["v_mid"]), Vector()) / len(isla["v_mid"])
            loc0, _, _, d0 = bvh_esq0.find_nearest(c_mid0)
            isla["mid_dist0_mm"] = (d0 * 1000.0) if loc0 is not None else 0.0

    # Acumuladores
    min_ratio_tot, max_ratio_tot = 1.0, 1.0
    min_ratio_ind, max_ratio_ind = 1.0, 1.0
    worst_vol_ind = ""
    vol_fuera = []
    n_invertidas = 0
    inv_detalles = []

    max_deriva_anclaje_mm = 0.0
    worst_anclaje = ""

    max_bowstring_mm = 0.0
    worst_bowstring = ""

    max_pen_pct = 0.0
    max_pen_prof_mm = 0.0
    worst_pen = ""

    for est_nom, fn_est in estados_eval:
        fn_est(arm)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()

        ev = obj_musculos.evaluated_get(deps)
        mesh_ev = ev.to_mesh()
        try:
            mw = ev.matrix_world
            coords = [mw @ v.co for v in mesh_ev.vertices]
        finally:
            ev.to_mesh_clear()

        if len(coords) != len(coords0):
            # Si un modificador cambió topología, medir volumen total vía bmesh directo
            bm_tmp = bmesh.new()
            bm_tmp.from_object(obj_musculos, deps)
            v_tot = abs(bm_tmp.calc_volume(signed=True))
            bm_tmp.free()
            r_tot = v_tot / max(vol0_total, 1e-12)
            min_ratio_tot = min(min_ratio_tot, r_tot)
            max_ratio_tot = max(max_ratio_tot, r_tot)
            continue

        bvh_esq, _ = _bvh_desde_objetos(objs_esq_post, deps)
        bvhs_huesos = _bvh_y_aabb_por_objeto(objs_esq_post, deps)

        vol_est_tot = 0.0
        total_belly_verts = 0
        pen_belly_verts = 0
        pen_est_max_mm = 0.0

        for isla in islas:
            v_sig = _volumen_firmado_tris(coords, isla["tris"])
            v_abs = abs(v_sig)
            vol_est_tot += v_abs

            # Inversión completa de la isla (cambio de signo del volumen firmado)
            if v_sig * isla["signo0"] <= 0.0:
                n_invertidas += 1
                inv_detalles.append(f"{est_nom}/{isla['nombre']} (vol firmado invertido)")

            if isla["vol0"] > 1e-12:
                ratio = v_abs / isla["vol0"]
                if ratio < min_ratio_ind:
                    min_ratio_ind = ratio
                    worst_vol_ind = f"{est_nom}/{isla['nombre']}={ratio:.2f}x"
                if ratio > max_ratio_ind:
                    max_ratio_ind = ratio
                    worst_vol_ind = f"{est_nom}/{isla['nombre']}={ratio:.2f}x"
                if ratio < 0.80 or ratio > 1.25:
                    vol_fuera.append(f"{est_nom}/{isla['nombre']}={ratio:.2f}x")

            # Deriva de anclaje origen/inserción (centroide + borde extremo del abanico)
            if "orig_local" in isla and isla["h_orig"] in pb:
                m_ho = arm.matrix_world @ pb[isla["h_orig"]].matrix
                tgt_o = m_ho @ isla["orig_local"]
                cur_o = sum((coords[vi] for vi in isla["v_orig"]), Vector()) / len(isla["v_orig"])
                der_c = (cur_o - tgt_o).length * 1000.0
                der_v = max(((coords[vi] - (m_ho @ loc_v)).length * 1000.0 for vi, loc_v in isla["orig_verts_local"]), default=0.0)
                der = max(der_c, der_v)
                if der > max_deriva_anclaje_mm:
                    max_deriva_anclaje_mm = der
                    worst_anclaje = f"{est_nom}/{isla['nombre']} orig ({der:.1f} mm)"
            if "ins_local" in isla and isla["h_ins"] in pb:
                m_hi = arm.matrix_world @ pb[isla["h_ins"]].matrix
                tgt_i = m_hi @ isla["ins_local"]
                cur_i = sum((coords[vi] for vi in isla["v_ins"]), Vector()) / len(isla["v_ins"])
                der_c = (cur_i - tgt_i).length * 1000.0
                der_v = max(((coords[vi] - (m_hi @ loc_v)).length * 1000.0 for vi, loc_v in isla["ins_verts_local"]), default=0.0)
                der = max(der_c, der_v)
                if der > max_deriva_anclaje_mm:
                    max_deriva_anclaje_mm = der
                    worst_anclaje = f"{est_nom}/{isla['nombre']} ins ({der:.1f} mm)"

            # Anti-bowstringing en biarticulares/periarticulares
            if isla["es_biarticular"] and bvh_esq is not None:
                c_mid = sum((coords[vi] for vi in isla["v_mid"]), Vector()) / len(isla["v_mid"])
                loc_m, _, _, d_m = bvh_esq.find_nearest(c_mid)
                if loc_m is not None:
                    delta_bow = abs(d_m * 1000.0 - isla["mid_dist0_mm"])
                    if delta_bow > max_bowstring_mm:
                        max_bowstring_mm = delta_bow
                        worst_bowstring = f"{est_nom}/{isla['nombre']} ({d_m*1000:.1f} vs {isla['mid_dist0_mm']:.1f} mm)"

            # Penetración músculo -> hueso (excluyendo 10 % proximal/distal)
            for vi in isla["v_belly"]:
                total_belly_verts += 1
                p = coords[vi]
                for _, bvh_h, mn, mx in bvhs_huesos:
                    if p.x < mn.x or p.x > mx.x or p.y < mn.y or p.y > mx.y or p.z < mn.z or p.z > mx.z:
                        continue
                    dentro, d_pen = _punto_dentro_bvh(bvh_h, p, max_dist=0.025)
                    if dentro:
                        pen_belly_verts += 1
                        d_mm = d_pen * 1000.0
                        if d_mm > pen_est_max_mm:
                            pen_est_max_mm = d_mm
                        break

        r_tot = vol_est_tot / max(vol0_total, 1e-12)
        min_ratio_tot = min(min_ratio_tot, r_tot)
        max_ratio_tot = max(max_ratio_tot, r_tot)

        pct_pen = (100.0 * pen_belly_verts / max(total_belly_verts, 1))
        if pct_pen > max_pen_pct or pen_est_max_mm > max_pen_prof_mm:
            if pct_pen > max_pen_pct:
                max_pen_pct = pct_pen
            if pen_est_max_mm > max_pen_prof_mm:
                max_pen_prof_mm = pen_est_max_mm
            worst_pen = f"{est_nom}: {pct_pen:.2f}% verts, prof={pen_est_max_mm:.2f} mm"

    P.reposo(arm)

    return {
        "volumen_muscular_total": _check(
            {"min": round(min_ratio_tot, 3), "max": round(max_ratio_tot, 3), "n_islas": len(islas)},
            "[0.88x, 1.12x]",
            0.88 <= min_ratio_tot and max_ratio_tot <= 1.12,
            f"Rango total [{min_ratio_tot:.3f}x, {max_ratio_tot:.3f}x] sobre {len(islas)} músculos",
        ),
        "volumen_muscular_individual": _check(
            {"min": round(min_ratio_ind, 3), "max": round(max_ratio_ind, 3), "n_fuera": len(vol_fuera)},
            "[0.80x, 1.25x] por músculo",
            0.80 <= min_ratio_ind and max_ratio_ind <= 1.25,
            f"peor={worst_vol_ind}; fuera={', '.join(vol_fuera[:4])}" if vol_fuera else "Todos en rango",
        ),
        "caras_invertidas_musculos": _check(
            n_invertidas, "== 0", n_invertidas == 0,
            "; ".join(inv_detalles[:4]) if inv_detalles else "0 inversiones volumétricas",
        ),
        "deriva_anclaje_origen_insercion": _check(
            round(max_deriva_anclaje_mm, 2), "<= 3.0 mm", max_deriva_anclaje_mm <= 3.0,
            f"peor={worst_anclaje}" if worst_anclaje else "OK",
        ),
        "anti_bowstringing": _check(
            round(max_bowstring_mm, 2), "<= 8.0 mm", max_bowstring_mm <= 8.0,
            f"peor={worst_bowstring}" if worst_bowstring else "OK",
        ),
        "penetracion_musculo_hueso": _check(
            {"pct_verts": round(max_pen_pct, 2), "prof_max_mm": round(max_pen_prof_mm, 2)},
            "< 2.5% verts y <= 2.5 mm",
            max_pen_pct < 2.5 and max_pen_prof_mm <= 2.5,
            worst_pen or "Sin penetración significativa",
        ),
    }


def _medir_aristas_p01_p99_max(piel: bpy.types.Object) -> tuple[float, float, float]:
    """Devuelve `(p01, p99, max)` de longitud evaluada / longitud en reposo sobre `Gato_Hero_Piel`."""
    subd = piel.modifiers.get("Subdivision")
    prev_vp = subd.show_viewport if subd else False
    try:
        if subd:
            subd.show_viewport = False
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = piel.evaluated_get(deps)
        base_v = piel.data.vertices
        ev_v = ev.data.vertices
        ratios = []
        for e in piel.data.edges:
            i0, i1 = e.vertices
            l0 = (base_v[i0].co - base_v[i1].co).length
            if l0 < 1e-4:
                continue
            l1 = (ev_v[i0].co - ev_v[i1].co).length
            ratios.append(l1 / l0)
    finally:
        if subd:
            subd.show_viewport = prev_vp
        bpy.context.view_layer.update()

    if not ratios:
        return 1.0, 1.0, 1.0
    ratios.sort()
    n = len(ratios) - 1
    return ratios[int(0.01 * n)], ratios[int(0.99 * n)], ratios[-1]


def auditar_piel_y_deformacion(arm: bpy.types.Object | None,
                               piel: bpy.types.Object | None,
                               obj_musculos: bpy.types.Object | None,
                               objs_esq: list[bpy.types.Object] | None,
                               estados_eval: list[tuple[str, Callable]] | None = None) -> dict:
    """Ejecuta todas las auditorías cuantitativas bloqueantes de Gate 4 (piel y deformación)."""
    if arm is None or piel is None:
        return {"disponible": False}

    objs_esq = objs_esq or []
    if estados_eval is None:
        estados_eval = _estados_por_defecto([piel])

    P.reposo(arm)
    bpy.context.view_layer.update()

    # 1. Topología en reposo
    topo = PI.validar_topologia_piel(piel)
    no_man = int(topo.get("no_manifold", 0))
    sueltos = int(topo.get("sueltos", 0))

    # Acumuladores en poses
    min_z_mm = 999.0
    z_worst = ""

    worst_p01 = 1.0
    worst_p99_norm = 1.0
    worst_p99_salto = 1.0
    worst_max_edge = 1.0
    aristas_detalles = []

    max_esq_fuera = 0
    esq_fuera_worst = ""
    max_mus_fuera_pct = 0.0
    max_mus_fuera_mm = 0.0
    mus_fuera_worst = ""

    # Objetos esqueléticos a auditar dentro de piel (excluyendo ojos/orejas auxiliares y garras/dientes)
    objs_esq_internos = [
        o for o in objs_esq
        if o is not None and o.type == "MESH"
        and not o.name.startswith("Ref_Ojo")
        and not o.name.startswith("Cartilago_")
        and not o.name.startswith("Hueso_Craneo")
        and not o.name.startswith("Hueso_Mandibula")
        and not o.name.startswith("Hueso_Dedos")
    ]

    for est_nom, fn_est in estados_eval:
        fn_est(arm)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()

        # Piso (poses con apoyo; excluir salto_vuelo)
        ev_p = piel.evaluated_get(deps)
        mesh_p = ev_p.to_mesh()
        try:
            mw_p = ev_p.matrix_world
            verts_p = [mw_p @ v.co for v in mesh_p.vertices]
            polys_p = [tuple(poly.vertices) for poly in mesh_p.polygons]
        finally:
            ev_p.to_mesh_clear()

        if "salto_vuelo" not in est_nom and verts_p:
            zm = min(v.z for v in verts_p) * 1000.0
            if zm < min_z_mm:
                min_z_mm = zm
                z_worst = f"{est_nom}: {zm:.2f} mm"

        # Estiramiento y compresión de aristas
        p01, p99, mx = _medir_aristas_p01_p99_max(piel)
        worst_p01 = min(worst_p01, p01)
        worst_max_edge = max(worst_max_edge, mx)
        es_salto = "salto_vuelo" in est_nom
        if es_salto:
            worst_p99_salto = max(worst_p99_salto, p99)
        else:
            worst_p99_norm = max(worst_p99_norm, p99)
        lim_p99 = 2.35 if es_salto else 1.85
        if p99 > lim_p99 or mx > 4.0 or p01 < 0.30:
            aristas_detalles.append(f"{est_nom}: p01={p01:.2f}x, p99={p99:.2f}x, max={mx:.2f}x")

        # Protrusión interna sobre piel
        if verts_p and polys_p:
            bvh_piel = BVHTree.FromPolygons(verts_p, polys_p)

            def _contar_fuera(objs_lista: list[bpy.types.Object], margen_mm: float = 0.5) -> tuple[int, int, float]:
                n_tot, n_out, mx_out = 0, 0, 0.0
                for ob in objs_lista:
                    if ob is None or ob.type != "MESH":
                        continue
                    ev_o = ob.evaluated_get(deps)
                    m_o = ev_o.to_mesh()
                    try:
                        mwo = ev_o.matrix_world
                        for v in m_o.vertices:
                            n_tot += 1
                            pw = mwo @ v.co
                            loc, nrm, _, dist = bvh_piel.find_nearest(pw)
                            if loc is None or nrm is None:
                                continue
                            # Punto por fuera de la normal de piel y con distancia > margen
                            if (pw - loc).dot(nrm) > 0.0 and dist * 1000.0 > margen_mm:
                                # Confirmar que está realmente fuera usando voto mayoritario (2/3 rayos) del
                                # número de enrollamiento firmado (Jordan-Brouwer): inmune a roce de aristas
                                # y a pliegues solapados (enrollamiento +2 cuando muslo apoya en abdomen).
                                votos_fuera = 0
                                for ray_d in (
                                    Vector((0.831, 0.397, 0.389)).normalized(),
                                    Vector((-0.413, 0.781, 0.468)).normalized(),
                                    Vector((0.291, -0.517, 0.805)).normalized(),
                                ):
                                    signed_cross = 0
                                    orig = pw + ray_d * 1e-6
                                    for _ in range(32):
                                        hl, hn, _, _ = bvh_piel.ray_cast(orig, ray_d)
                                        if hl is None or hn is None:
                                            break
                                        signed_cross += 1 if ray_d.dot(hn) > 0.0 else -1
                                        orig = hl + ray_d * 1e-5
                                    if signed_cross <= 0:
                                        votos_fuera += 1
                                if votos_fuera >= 2:
                                    n_out += 1
                                    d_mm = dist * 1000.0
                                    if d_mm > mx_out:
                                        mx_out = d_mm
                    finally:
                        ev_o.to_mesh_clear()
                return n_out, n_tot, mx_out

            if objs_esq_internos:
                n_eo, _, mx_eo = _contar_fuera(objs_esq_internos, margen_mm=0.5)
                if n_eo > max_esq_fuera:
                    max_esq_fuera = n_eo
                    esq_fuera_worst = f"{est_nom}: {n_eo} verts (max {mx_eo:.1f} mm)"

            if obj_musculos is not None:
                n_mo, n_mt, mx_mo = _contar_fuera([obj_musculos], margen_mm=0.3)
                pct_mo = 100.0 * n_mo / max(n_mt, 1)
                if pct_mo > max_mus_fuera_pct or mx_mo > max_mus_fuera_mm:
                    max_mus_fuera_pct = max(max_mus_fuera_pct, pct_mo)
                    max_mus_fuera_mm = max(max_mus_fuera_mm, mx_mo)
                    mus_fuera_worst = f"{est_nom}: {pct_mo:.2f}% ({n_mo}/{n_mt}), max {mx_mo:.1f} mm"

    # 4. Eficacia viva de PSD_sit_groin y Skin_Slide_Musculos (ON vs OFF)
    psd_sentado = None
    psd_salto = None
    sks = piel.data.shape_keys
    if sks is not None and "PSD_sit_groin_L" in sks.key_blocks:
        P.pose_02_sentado_clasico(arm, [piel])
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_sk = piel.evaluated_get(deps).data.shape_keys
        psd_sentado = float(ev_sk.key_blocks["PSD_sit_groin_L"].value) if ev_sk else float(sks.key_blocks["PSD_sit_groin_L"].value)

        P.pose_12_salto_vuelo(arm, [piel])
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev_sk = piel.evaluated_get(deps).data.shape_keys
        psd_salto = float(ev_sk.key_blocks["PSD_sit_groin_L"].value) if ev_sk else float(sks.key_blocks["PSD_sit_groin_L"].value)

    skin_slide_p95_mm = 0.0
    mod_ss = piel.modifiers.get("Skin_Slide_Musculos")
    mod_subd = piel.modifiers.get("Subdivision")
    vg_ss = piel.vertex_groups.get("Skin_Slide_Mask")
    mask_idxs = []
    if vg_ss is not None:
        vg_i = vg_ss.index
        for v in piel.data.vertices:
            for g in v.groups:
                if g.group == vg_i and g.weight >= 0.3:
                    mask_idxs.append(v.index)
                    break

    if mod_ss is not None and mask_idxs:
        prev_ss = mod_ss.show_viewport
        prev_sub = mod_subd.show_viewport if mod_subd else False
        try:
            if mod_subd:
                mod_subd.show_viewport = False
            for fn_p in (P.pose_02_sentado_clasico, P.pose_10_acecho_agazapado, P.pose_11_salto_carga):
                fn_p(arm, [piel])
                mod_ss.show_viewport = True
                bpy.context.view_layer.update()
                d_on = bpy.context.evaluated_depsgraph_get()
                co_on = [v.co.copy() for v in piel.evaluated_get(d_on).data.vertices]

                mod_ss.show_viewport = False
                bpy.context.view_layer.update()
                d_off = bpy.context.evaluated_depsgraph_get()
                co_off = [v.co.copy() for v in piel.evaluated_get(d_off).data.vertices]

                if len(co_on) == len(co_off):
                    deltas = sorted((co_on[i] - co_off[i]).length * 1000.0 for i in mask_idxs if i < len(co_on))
                    if deltas:
                        p95 = deltas[int(0.95 * (len(deltas) - 1))]
                        skin_slide_p95_mm = max(skin_slide_p95_mm, p95)
        finally:
            mod_ss.show_viewport = prev_ss
            if mod_subd:
                mod_subd.show_viewport = prev_sub
            bpy.context.view_layer.update()

    P.reposo(arm)

    ok_topo = (no_man == 0 and sueltos == 0 and (min_z_mm >= -2.0 if min_z_mm < 900.0 else True))
    ok_aristas = (worst_p99_norm <= 1.85 and worst_p99_salto <= 2.35 and worst_max_edge <= 4.0 and worst_p01 >= 0.30)
    ok_prot = (max_esq_fuera == 0 and max_mus_fuera_pct < 0.5 and max_mus_fuera_mm <= 1.5)
    ok_psd = (psd_sentado is not None and psd_sentado > 0.3 and psd_salto is not None and abs(psd_salto) <= 0.01)
    ok_ss = (0.8 <= skin_slide_p95_mm <= 15.0)

    return {
        "topologia_y_piso": _check(
            {"no_manifold": no_man, "sueltos": sueltos, "z_min_mm": round(min_z_mm, 2) if min_z_mm < 900.0 else None},
            "0 no_manifold, 0 sueltos, z_min >= -2.0 mm",
            ok_topo,
            z_worst or "OK",
        ),
        "estiramiento_y_compresion_aristas": _check(
            {
                "p01": round(worst_p01, 3),
                "p99_normal": round(worst_p99_norm, 3),
                "p99_salto_vuelo": round(worst_p99_salto, 3),
                "max": round(worst_max_edge, 3),
            },
            "p01 >= 0.30x, p99 <= 1.85x (2.35x salto), max <= 4.0x",
            ok_aristas,
            "; ".join(aristas_detalles[:4]) if aristas_detalles else "Todas en rango",
        ),
        "protrusion_interna_sobre_piel": _check(
            {
                "esqueleto_verts_fuera": max_esq_fuera,
                "musculos_pct_fuera": round(max_mus_fuera_pct, 2),
                "musculos_max_mm": round(max_mus_fuera_mm, 2),
            },
            "0 esqueleto; < 0.5% y <= 1.5 mm musculos",
            ok_prot,
            f"esq: {esq_fuera_worst or '0'} | mus: {mus_fuera_worst or '0%'}",
        ),
        "eficacia_skin_slide_y_psd": _check(
            {
                "PSD_sit_groin_sentado": round(psd_sentado, 3) if psd_sentado is not None else None,
                "PSD_sit_groin_salto_vuelo": round(psd_salto, 3) if psd_salto is not None else None,
                "skin_slide_delta_p95_mm": round(skin_slide_p95_mm, 2),
            },
            "PSD > 0.3 sentado / == 0.0 salto; SkinSlide p95 in [0.8, 15.0] mm",
            ok_psd and ok_ss,
            f"PSD sentado={psd_sentado}, salto={psd_salto}; SkinSlide p95={skin_slide_p95_mm:.2f} mm",
        ),
    }


# ================================================================================================
# 4. PERSISTENCIA DE REPORTES DE GATE (`reporte_gate_X.json`)
# ================================================================================================
def _recolectar_checks(obj, prefijo: str = "") -> list[tuple[str, dict]]:
    """Recorre recursivamente un dict de métricas y extrae todos los checks hoja con clave `pass`."""
    out = []
    if not isinstance(obj, dict):
        return out
    if "pass" in obj and "valor" in obj and "umbral" in obj:
        out.append((prefijo or "check", obj))
        return out
    for k, v in obj.items():
        sub = f"{prefijo}.{k}" if prefijo else k
        if isinstance(v, dict):
            out.extend(_recolectar_checks(v, sub))
    return out


def guardar_reporte_gate(fase: int, subcarpeta: str, resultado: dict) -> tuple[str, dict]:
    """Escribe `revisiones/<subcarpeta>/reporte_gate_{fase}.json` e imprime resumen tabular."""
    hojas = _recolectar_checks(resultado)
    fallos = [nom for nom, c in hojas if not c.get("pass", False)]
    status = "PASS" if (hojas and not fallos) else "FAIL"

    reporte = {
        "fase": int(fase),
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "blender_version": bpy.app.version_string,
        "status": status,
        "resumen": {
            "total_checks": len(hojas),
            "passed": len(hojas) - len(fallos),
            "failed": len(fallos),
            "checks_fallados": fallos,
        },
        "metricas": resultado,
    }

    dest_dir = os.path.join(REVISIONES_DIR, subcarpeta)
    os.makedirs(dest_dir, exist_ok=True)
    ruta = os.path.join(dest_dir, f"reporte_gate_{fase}.json")
    with open(ruta, "w", encoding="utf-8") as fh:
        json.dump(reporte, fh, indent=2, ensure_ascii=False)

    print("\n" + "=" * 72)
    print(f"REPORTE GATE {fase} · STATUS: {status} ({reporte['resumen']['passed']}/{len(hojas)} checks OK)")
    print("=" * 72)
    for nom, c in hojas:
        marca = "PASS" if c["pass"] else "FAIL"
        print(f"  [{marca}] {nom:42s} | val={c['valor']} | umbral={c['umbral']}")
        if not c["pass"] and c.get("detalle"):
            print(f"         -> {c['detalle']}")
    print(f"Reporte guardado en: {ruta}")
    return ruta, reporte


# ================================================================================================
# 5. GENERADORES VISUALES ROM (HOJAS CLOSE-UP 3×2 Y MICRO-CLIP PLAYBLAST MP4)
# ================================================================================================
def _configurar_estampa(s: bpy.types.Scene, texto: str):
    r = s.render
    r.use_stamp = True
    r.use_stamp_date = False
    r.use_stamp_time = False
    r.use_stamp_render_time = False
    r.use_stamp_frame = False
    r.use_stamp_frame_range = False
    r.use_stamp_memory = False
    r.use_stamp_hostname = False
    r.use_stamp_camera = False
    r.use_stamp_lens = False
    r.use_stamp_scene = False
    r.use_stamp_marker = False
    r.use_stamp_filename = False
    r.use_stamp_note = True
    r.stamp_note_text = texto
    r.stamp_font_size = 18
    r.stamp_foreground = (0.96, 0.96, 0.94, 1.0)
    r.stamp_background = (0.08, 0.09, 0.11, 0.80)


def _componer_grilla_ffmpeg(salida: str, rutas: list[str], cols: int, w: int = 640, h: int = 360):
    entradas = []
    filtros = []
    capas = []
    layout = []
    for i, ruta in enumerate(rutas):
        entradas.extend(["-i", os.path.abspath(ruta)])
        filtros.append(f"[{i}]scale={w}:{h}[v{i}];")
        capas.append(f"[v{i}]")
        layout.append(f"{(i % cols) * w}_{(i // cols) * h}")
    cmd = [
        "ffmpeg", "-loglevel", "error", "-y", *entradas,
        "-filter_complex", "".join(filtros) + "".join(capas) + f"xstack=inputs={len(rutas)}:layout={'|'.join(layout)}:fill=black",
        os.path.abspath(salida),
    ]
    subprocess.run(cmd, check=True)


def _archivar(subcarpeta: str, ruta_origen: str) -> str:
    dest_dir = os.path.join(REVISIONES_DIR, subcarpeta)
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(ruta_origen))
    shutil.copy2(ruta_origen, dest)
    return dest


def _crear_camara_rom(s: bpy.types.Scene, nombre: str = "Cam_ROM") -> tuple[bpy.types.Object, bpy.types.Camera]:
    cam_data = bpy.data.cameras.new(nombre)
    cam_data.type = "ORTHO"
    cam_data.clip_start = 0.005
    cam_data.clip_end = 10.0
    cam = bpy.data.objects.new(nombre, cam_data)
    s.collection.objects.link(cam)
    s.camera = cam
    return cam, cam_data


def _apuntar_camara(cam: bpy.types.Object, cam_data: bpy.types.Camera,
                    centro: Vector, direccion: Vector, ortho_scale: float, dist: float = 1.4):
    d = direccion.normalized()
    cam.location = centro + d * dist
    cam.rotation_euler = (centro - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_data.ortho_scale = ortho_scale


def generar_hojas_rom(s: bpy.types.Scene,
                      arm: bpy.types.Object,
                      fase: int,
                      subcarpeta: str,
                      articulaciones: list[str] | None = None,
                      modo_clay_rx: Callable[[bool], None] | None = None) -> list[str]:
    """Genera hojas close-up 3×2 de barrido ROM por bloque articular y las archiva en `revisiones/`.

    - Fases 1 y 2: 3 etapas (`0% · 50% · 100%`) por articulación, 2 articulaciones por hoja 3×2.
      Bloques canónicos:
        * `fase{N}_rom_delantera_hoja.png` (`hombro_escapula` + `codo`)
        * `fase{N}_rom_trasera_columna_hoja.png` (`cadera` + `rodilla_rotula`)
        * `fase{N}_rom_corvejon_columna_hoja.png` (`corvejon_aquiles` + `columna_torsion`)
    - Fase 4 (`modo_clay_rx` presente): compara Clay | Rayos X en flexión máxima (+ extensión RX):
        * `fase4_rom_delantera_clay_rx_hoja.png`
        * `fase4_rom_trasera_clay_rx_hoja.png`
        * `fase4_rom_corvejon_columna_clay_rx_hoja.png`
    """
    os.makedirs(RENDER_DIR, exist_ok=True)
    arts = resolver_articulaciones(articulaciones)
    cam, cam_data = _crear_camara_rom(s, f"Cam_ROM_F{fase}")

    # Renderizar paneles individuales por articulación
    paneles_por_art: dict[str, list[str]] = {}
    for art in arts:
        imgs = []
        if modo_clay_rx is None:
            # 3 etapas: 0% (flexión máx), 50% (neutro), 100% (extensión máx)
            for idx_t, t_v in enumerate((0.0, 0.5, 1.0)):
                info = aplicar_barrido_rom(arm, art, t_v)
                _apuntar_camara(cam, cam_data, info["centro_mundo"], info["cam_dir"], info["ortho_scale"])
                _configurar_estampa(s, f"F{fase} ROM · {info['etiqueta']}")
                ruta = os.path.join(RENDER_DIR, f"fase{fase}_rom_{art}_{idx_t:02d}.png")
                s.render.filepath = ruta
                bpy.ops.render.render(write_still=True)
                imgs.append(ruta)
        else:
            # Fase 4: [Flexión máx Clay | Flexión máx Rayos X | Extensión máx Rayos X]
            combinaciones = [
                ("flex_clay", 0.0, False, "Clay"),
                ("flex_rx",   0.0, True,  "Rayos X"),
                ("ext_rx",    1.0, True,  "Rayos X"),
            ]
            for suf_c, t_v, usar_rx, etq_m in combinaciones:
                info = aplicar_barrido_rom(arm, art, t_v)
                modo_clay_rx(usar_rx)
                _apuntar_camara(cam, cam_data, info["centro_mundo"], info["cam_dir"], info["ortho_scale"])
                _configurar_estampa(s, f"F4 ROM {etq_m} · {info['etiqueta']}")
                ruta = os.path.join(RENDER_DIR, f"fase{fase}_rom_{art}_{suf_c}.png")
                s.render.filepath = ruta
                bpy.ops.render.render(write_still=True)
                imgs.append(ruta)
            modo_clay_rx(False)
        paneles_por_art[art] = imgs

    s.render.use_stamp = False
    P.reposo(arm)

    # Componer hojas 3×2
    if modo_clay_rx is not None:
        bloques_canon = [
            (f"fase{fase}_rom_delantera_clay_rx_hoja.png",        ("hombro_escapula", "codo")),
            (f"fase{fase}_rom_trasera_clay_rx_hoja.png",          ("cadera", "rodilla_rotula")),
            (f"fase{fase}_rom_corvejon_columna_clay_rx_hoja.png", ("corvejon_aquiles", "columna_torsion")),
        ]
    else:
        nom_tras = f"fase{fase}_rom_trasera_columna_hoja.png" if fase == 1 else f"fase{fase}_rom_trasera_hoja.png"
        bloques_canon = [
            (f"fase{fase}_rom_delantera_hoja.png",        ("hombro_escapula", "codo")),
            (nom_tras,                                     ("cadera", "rodilla_rotula")),
            (f"fase{fase}_rom_corvejon_columna_hoja.png", ("corvejon_aquiles", "columna_torsion")),
        ]

    hojas_generadas = []
    arts_usadas = set()
    for nom_hoja, (a1, a2) in bloques_canon:
        if a1 in paneles_por_art and a2 in paneles_por_art:
            rutas_6 = paneles_por_art[a1] + paneles_por_art[a2]
            salida = os.path.join(RENDER_DIR, nom_hoja)
            _componer_grilla_ffmpeg(salida, rutas_6, cols=3, w=640, h=360)
            _archivar(subcarpeta, salida)
            hojas_generadas.append(salida)
            arts_usadas.update((a1, a2))
            print(f"Hoja ROM generada y archivada: {salida}")

    # Si el usuario filtró un subconjunto parcial (ej. hombro_escapula,rodilla_rotula), componer hoja solo en `render/`
    restantes = [a for a in arts if a not in arts_usadas]
    suf_modo = "_clay_rx" if modo_clay_rx is not None else ""
    for i in range(0, len(restantes), 2):
        par = restantes[i:i + 2]
        rutas_p = [r for a in par for r in paneles_por_art[a]]
        suf_sel = "_".join(par)
        nom_sel = f"fase{fase}_rom_{suf_sel}{suf_modo}_hoja.png"
        salida = os.path.join(RENDER_DIR, nom_sel)
        _componer_grilla_ffmpeg(salida, rutas_p, cols=3, w=640, h=360)
        hojas_generadas.append(salida)
        print(f"Hoja ROM (selección) generada en render/: {salida}")

    return hojas_generadas


def generar_reel_rom_mp4(s: bpy.types.Scene,
                         arm: bpy.types.Object,
                         objs_ref: list[bpy.types.Object],
                         fase: int,
                         articulaciones: list[str] | None = None,
                         modo_clay_rx: Callable[[bool], None] | None = None,
                         fps: int = 16) -> str:
    """Genera micro-clip playblast `render/fase{fase}_rom_reel.mp4` (`640×360`, 2 muestras Matcap).

    En Fase 4 (`modo_clay_rx != None`), renderiza split-screen `Clay | Rayos X` (`320×360` + `320×360`).
    """
    os.makedirs(RENDER_DIR, exist_ok=True)
    frames_dir = os.path.join(RENDER_DIR, f"_frames_rom_f{fase}")
    if os.path.exists(frames_dir):
        shutil.rmtree(frames_dir)
    os.makedirs(frames_dir, exist_ok=True)

    arts = resolver_articulaciones(articulaciones)
    cam, cam_data = _crear_camara_rom(s, f"Cam_ROM_Reel_F{fase}")

    # Guardar resolución y muestras actuales para restaurar al finalizar
    prev_rx = s.render.resolution_x
    prev_ry = s.render.resolution_y
    prev_smp = s.cycles.samples

    split_mode = (modo_clay_rx is not None)
    s.render.resolution_x = 320 if split_mode else 640
    s.render.resolution_y = 360
    s.cycles.samples = 2

    frame_idx = 0

    def _render_cuadro(centro: Vector, direccion: Vector, escala: float, etiqueta: str):
        nonlocal frame_idx
        _apuntar_camara(cam, cam_data, centro, direccion, escala)
        out_f = os.path.join(frames_dir, f"f_{frame_idx:04d}.png")
        if not split_mode:
            _configurar_estampa(s, etiqueta)
            s.render.filepath = out_f
            bpy.ops.render.render(write_still=True)
        else:
            f_clay = os.path.join(frames_dir, f"_clay_{frame_idx:04d}.png")
            f_rx = os.path.join(frames_dir, f"_rx_{frame_idx:04d}.png")
            modo_clay_rx(False)
            _configurar_estampa(s, f"Clay | {etiqueta}")
            s.render.filepath = f_clay
            bpy.ops.render.render(write_still=True)

            modo_clay_rx(True)
            _configurar_estampa(s, f"Rayos X | {etiqueta}")
            s.render.filepath = f_rx
            bpy.ops.render.render(write_still=True)
            modo_clay_rx(False)

            subprocess.run([
                "ffmpeg", "-loglevel", "error", "-y",
                "-i", f_clay, "-i", f_rx,
                "-filter_complex", "[0][1]hstack=inputs=2",
                out_f,
            ], check=True)
            os.unlink(f_clay)
            os.unlink(f_rx)
        frame_idx += 1

    try:
        # 1. Barridos ROM aislados: ida y vuelta 0 -> 1 -> 0 (7 cuadros por articulación)
        ts_ida_vuelta = (0.0, 0.33, 0.67, 1.0, 0.67, 0.33, 0.0)
        for art in arts:
            for t_v in ts_ida_vuelta:
                info = aplicar_barrido_rom(arm, art, t_v)
                _render_cuadro(info["centro_mundo"], info["cam_dir"], info["ortho_scale"], info["etiqueta"])

        # 2. Secuencia de transición continua (16 cuadros cuerpo entero 3/4)
        snaps = preparar_secuencia_transicion(arm, objs_ref)
        n_trans = 16
        c_cuerpo = Vector((0.0, 0.02, 0.175))
        dir_34 = Vector((0.76, -0.66, 0.32))
        for k in range(n_trans + 1):
            t_v = k / n_trans
            info_t = aplicar_transicion_continua(arm, snaps, t_v)
            _render_cuadro(c_cuerpo, dir_34, 0.88, info_t["etiqueta"])
    finally:
        s.render.use_stamp = False
        s.render.resolution_x = prev_rx
        s.render.resolution_y = prev_ry
        s.cycles.samples = prev_smp
        P.reposo(arm)

    mp4_out = os.path.join(RENDER_DIR, f"fase{fase}_rom_reel.mp4")
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y",
        "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "f_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        mp4_out,
    ], check=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    print(f"Reel ROM MP4 generado ({frame_idx} cuadros @ {fps} fps): {mp4_out}")
    return mp4_out


# ================================================================================================
# 6. AUDITORÍA CUANTITATIVA BLOQUEANTE DE GATE 5 (MECÁNICAS: FOOT SLIDING, PISO, CONTINUIDAD, DETERMINISMO)
# ================================================================================================
def auditar_mecanicas_gate5(arm: bpy.types.Object | None,
                            piel: bpy.types.Object | None,
                            n_pasos: int = 24) -> dict:
    """Audita los umbrales bloqueantes de Gate 5 sobre las 4 mecánicas felinas de `mecanicas.py`:

    - Deslizamiento de apoyo (*foot sliding*) `<= 3.0 mm` medido sobre huesos deformadores `paw_*` en mundo.
    - Penetración bajo el suelo `z_min >= -2.0 mm` sobre la malla evaluada `Gato_Hero_Piel`.
    - Continuidad articular `<= 20.0 deg/paso` (sin saltos ni *pole flips*) en las 4 mecánicas y transiciones.
    - Determinismo puro (`--cuadro N`): salto directo vs secuencia `<= 0.01 mm`.
    """
    from . import mecanicas as MEC

    if arm is None or piel is None:
        return {"disponible": False}

    # Mapa controlador IK -> hueso deformador real de la pata
    ctrl_a_def = {
        "ik_paw_front.L": "paw_front.L",
        "ik_paw_front.R": "paw_front.R",
        "ik_paw_back.L":  "paw_back.L",
        "ik_paw_back.R":  "paw_back.R",
    }
    huesos_cont = [
        "pelvis", "spine_lumbar_1", "spine_lumbar_2", "spine_lumbar_3", "spine_lumbar_4",
        "spine_thoracic_1", "spine_thoracic_2", "spine_thoracic_3", "spine_thoracic_4", "spine_thoracic_5",
        "neck_1", "neck_2", "neck_3", "neck_4", "head",
        "scapula.L", "scapula.R", "humerus.L", "humerus.R", "forearm.L", "forearm.R", "carpus.L", "carpus.R",
        "thigh.L", "thigh.R", "shin.L", "shin.R", "hock.L", "hock.R",
    ] + [f"tail_{i:02d}" for i in range(1, 13)]
    huesos_cont = [h for h in huesos_cont if h in arm.pose.bones]

    max_slide_mm = 0.0
    slide_worst = "0.00 mm"
    min_z_mm = 999.0
    z_worst = ""
    max_ang_deg = 0.0
    ang_worst = ""

    def _rots_mundo() -> dict[str, Quaternion]:
        mw = arm.matrix_world.to_3x3()
        return {h: (mw @ arm.pose.bones[h].matrix.to_3x3()).to_quaternion().normalized() for h in huesos_cont}

    def _min_z_piel_mm() -> float:
        deps = bpy.context.evaluated_depsgraph_get()
        ev = piel.evaluated_get(deps)
        m = ev.to_mesh()
        try:
            mw = ev.matrix_world
            return min((mw @ v.co).z for v in m.vertices) * 1000.0 if m.vertices else 0.0
        finally:
            ev.to_mesh_clear()

    # 1-3. Evaluar cada mecánica del catálogo completo (16 mecánicas en 4 bloques) a 24 fps reales
    catalogo = getattr(MEC, "MECANICAS_CATALOGO", None)
    if catalogo is None:
        catalogo = [(m_id, "base", tit, 1.0, fn) for (m_id, tit, fn) in MEC.MECANICAS_GATE5]

    for nom_m, _blq, _, dur_seg, fn_m in catalogo:
        pasos_m = max(n_pasos, int(round(dur_seg * 24.0)))
        ancla_contacto: dict[str, Vector | None] = {c: None for c in ctrl_a_def}
        rots_prev: dict[str, Quaternion] | None = None
        m_slide = 0.0
        m_zmin = 999.0
        m_ang = 0.0
        m_ang_w = ""

        for k in range(pasos_m + 1):
            u = k / pasos_m
            info = fn_m(arm, u)
            bpy.context.view_layer.update()
            contactos = info.get("contactos", {})

            # a) Foot sliding mundial acumulado por fase de contacto continua (sobre hueso deformador real!)
            mw_a = arm.matrix_world
            for ctrl_n, def_n in ctrl_a_def.items():
                if contactos.get(ctrl_n, False):
                    p_w = mw_a @ arm.pose.bones[def_n].head
                    if ancla_contacto[ctrl_n] is None:
                        ancla_contacto[ctrl_n] = p_w.copy()
                    else:
                        dx = p_w.x - ancla_contacto[ctrl_n].x
                        dy = p_w.y - ancla_contacto[ctrl_n].y
                        d_mm = math.hypot(dx, dy) * 1000.0
                        if d_mm > m_slide:
                            m_slide = d_mm
                        if d_mm > max_slide_mm:
                            max_slide_mm = d_mm
                            slide_worst = f"{nom_m} u={u:.2f} {def_n}: {d_mm:.2f} mm"
                else:
                    ancla_contacto[ctrl_n] = None

            # b) Penetración bajo el suelo (muestreamos todos los pasos con Subsurf activo)
            zm = _min_z_piel_mm()
            if zm < m_zmin:
                m_zmin = zm
            if zm < min_z_mm:
                min_z_mm = zm
                z_worst = f"{nom_m} u={u:.2f}: {zm:.2f} mm"

            # c) Continuidad angular inter-cuadro (@ 24 fps)
            rots_cur = _rots_mundo()
            if rots_prev is not None:
                for h in huesos_cont:
                    dot_q = min(1.0, abs(rots_prev[h].dot(rots_cur[h])))
                    ang = math.degrees(2.0 * math.acos(dot_q))
                    if ang > m_ang:
                        m_ang = ang
                        m_ang_w = f"{h}@{u:.2f}"
                    if ang > max_ang_deg:
                        max_ang_deg = ang
                        ang_worst = f"{nom_m} u={u:.2f} {h}: {ang:.2f}°"
            rots_prev = rots_cur

        print(f"  [Mec {nom_m:18s}] pasos={pasos_m:2d} | slide={m_slide:5.2f} mm | z_min={m_zmin:+6.2f} mm | max_ang={m_ang:5.2f}° ({m_ang_w})")

    # Transición suave entre mecánicas: sentado (u=1.0) -> frotarse (u=0.0) en n_pasos (1,0 s @ 24 fps)
    MEC.mecanica_sentarse(arm, 1.0)
    snap_a = MEC.capturar_estado_rig(arm)
    MEC.mecanica_frotarse(arm, 0.0)
    snap_b = MEC.capturar_estado_rig(arm)
    rots_prev = None
    for k in range(n_pasos + 1):
        u = k / n_pasos
        MEC.interpolar_estado_rig(arm, snap_a, snap_b, u)
        rots_cur = _rots_mundo()
        if rots_prev is not None:
            for h in huesos_cont:
                dot_q = min(1.0, abs(rots_prev[h].dot(rots_cur[h])))
                ang = math.degrees(2.0 * math.acos(dot_q))
                if ang > max_ang_deg:
                    max_ang_deg = ang
                    ang_worst = f"trans_sentado_frotar u={u:.2f} {h}: {ang:.2f}°"
        rots_prev = rots_cur

    # 4. Determinismo puro (`--cuadro N`): salto directo vs secuencia en varias mecánicas
    max_det_mm = 0.0
    for nom_m, u_test, fn_m in (
        ("caminar",        0.62, lambda a, u: MEC.mecanica_caminar(a, fase_ciclo=u * 2.0, stride=0.22)),
        ("saltar",         0.58, lambda a, u: MEC.mecanica_saltar(a, t=u, distancia=0.82, altura=0.34)),
        ("meneo_ataque",   0.68, lambda a, u: MEC.mecanica_meneo_ataque(a, t=u)),
        ("frotarse_suelo", 0.50, lambda a, u: MEC.mecanica_frotarse_suelo(a, t=u)),
    ):
        # Camino secuencial
        for k in range(5):
            fn_m(arm, u_test * (k / 4.0))
        deps = bpy.context.evaluated_depsgraph_get()
        ev1 = piel.evaluated_get(deps); m1 = ev1.to_mesh()
        c1 = [ev1.matrix_world @ v.co for v in m1.vertices]
        ev1.to_mesh_clear()

        # Salto desde una pose extrema completamente distinta
        P.pose_13_arco_defensivo(arm, [piel])
        fn_m(arm, u_test)
        deps = bpy.context.evaluated_depsgraph_get()
        ev2 = piel.evaluated_get(deps); m2 = ev2.to_mesh()
        c2 = [ev2.matrix_world @ v.co for v in m2.vertices]
        ev2.to_mesh_clear()

        for a_v, b_v in zip(c1, c2):
            d_mm = (a_v - b_v).length * 1000.0
            if d_mm > max_det_mm:
                max_det_mm = d_mm

    MEC.reiniciar_estado_completo(arm)

    return {
        "foot_sliding_apoyo": _check(
            round(max_slide_mm, 3), "<= 3.0 mm", max_slide_mm <= 3.0, slide_worst,
        ),
        "penetracion_piso": _check(
            round(min_z_mm, 2), ">= -2.0 mm", min_z_mm >= -2.0, z_worst,
        ),
        "continuidad_angular_mecanicas": _check(
            round(max_ang_deg, 2), "<= 20.0 deg/paso", max_ang_deg <= 20.0, ang_worst,
        ),
        "determinismo_cuadro_directo": _check(
            round(max_det_mm, 5), "<= 0.01 mm", max_det_mm <= 0.01,
            f"desv_max={max_det_mm:.5f} mm",
        ),
    }
