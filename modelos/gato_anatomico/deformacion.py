"""Capa 5B — Deformación Completa (`deformacion.py`): Pesos Anatómicos, PSD y Skin-Slide GeoNodes.

Conecta `Gato_Hero_Piel` y todos sus accesorios cefálicos al rig `Rig_Gato_Anatomico` con la pila
completa de deformación VFX determinista (0 ciclos de dependencia, 0 simulación inestable):

1. **Pesos anatómicos por regiones (`Armature` Dual Quaternion):**
   - Cabeza y mandíbula: preserva **exactamente** los pesos topológicos de Gate 3 (`0,000 mm` de
     deformación craneal al mover orejas; bisagra TMJ limpia en boca).
   - Columna y cola: cápsulas suaves a lo largo de `pelvis`, `spine_lumbar_1..4`,
     `spine_thoracic_1..5`, `neck_1..4` y `tail_01..12`.
   - Escápula flotante (`scapula.L/.R`): pesos graduados sobre la cruz/omóplatos para que las
     escápulas deslicen visiblemente bajo la piel al caminar, acechar, sentarse y saltar.
   - Zonas de piel holgada felina (axila e ingle/pliegue abdominal) con mezcla suave multi-hueso.
   - Extremidades con aislamiento estricto lateral `.L`/`.R` y articulaciones limpias.
2. **Shape Keys Correctivos PSD (Pose-Space Deformation):**
   - `PSD_sit_groin_L/R` (pliegue natural muslo-abdomen al sentarse o agazaparse).
   - `PSD_scapula_protrude_L/R` (relieve dorsal de las escápulas al acechar/cargar salto).
   - `PSD_elbow_flex_L/R` (preservación de volumen en flexión extrema de codo).
3. **Geometry Nodes `Skin_Slide_Musculos`:**
   - Lee en vivo la colección `02_Musculos` (`Collection Info` -> `Realize Instances` ->
     `Geometry Proximity` -> proyección firmada + `Blur Attribute` 4 iteraciones -> `Set Position`)
     enmascarada por `Skin_Slide_Mask` para deslizar y abultar la piel sobre músculos activos.
4. **`Corrective Smooth` (`LENGTH_WEIGHTED`)** enmascarado en articulaciones + **`Subsurf` vivo**.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Vector

from . import anatomia as A
from . import cabeza as C
from . import rig_esqueleto as R
from . import rig_facial as F


def _suave(a: float, b: float, x: float) -> float:
    denom = b - a
    if abs(denom) < 1e-9:
        return 0.0
    t = min(1.0, max(0.0, (x - a) / denom))
    return t * t * (3.0 - 2.0 * t)


def _dist_segmento(p: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    """Devuelve `(distancia, t_clamped)` desde el punto `p` al segmento `a -> b`."""
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-12:
        return (p - a).length, 0.0
    t = min(1.0, max(0.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


# ================================================================================================
# 1. PESOS ANATÓMICOS DE CUERPO COMPLETO (CABEZA GATE 3 + COLUMNA + ESCÁPULA + PATAS + COLA)
# ================================================================================================
def _asignar_pesos_cuerpo_completo(piel_obj: bpy.types.Object, arm_obj: bpy.types.Object):
    """Calcula y asigna pesos suaves y limpios a `Gato_Hero_Piel` + máscaras de Skin-Slide y Smooth."""
    mesh = piel_obj.data
    n_v = len(mesh.vertices)

    # Leer atributos CustomData ANTES de crear/mutar vertex_groups (invariante Blender 5.x!)
    def _leer_attr(nombre: str) -> list[float]:
        attr = mesh.attributes.get(nombre)
        vals = [0.0] * n_v
        if attr is not None:
            attr.data.foreach_get("value", vals)
        return vals

    mand = _leer_attr("mandibula")
    labio = _leer_attr("labio")
    prof = _leer_attr("boca_prof")
    z_del = _leer_attr("zona_pata_del")
    z_tras = _leer_attr("zona_pata_tras")
    z_cola = _leer_attr("zona_cola")

    # Precalcular segmentos de reposo en espacio del armature para todos los huesos deformadores
    db = arm_obj.data.bones
    segs_axial = [
        ("pelvis",           db["pelvis"].head_local.copy(),           db["pelvis"].tail_local.copy(),           0.048),
        ("spine_lumbar_1",   db["spine_lumbar_1"].head_local.copy(),   db["spine_lumbar_1"].tail_local.copy(),   0.044),
        ("spine_lumbar_2",   db["spine_lumbar_2"].head_local.copy(),   db["spine_lumbar_2"].tail_local.copy(),   0.044),
        ("spine_lumbar_3",   db["spine_lumbar_3"].head_local.copy(),   db["spine_lumbar_3"].tail_local.copy(),   0.044),
        ("spine_lumbar_4",   db["spine_lumbar_4"].head_local.copy(),   db["spine_lumbar_4"].tail_local.copy(),   0.044),
        ("spine_thoracic_1", db["spine_thoracic_1"].head_local.copy(), db["spine_thoracic_1"].tail_local.copy(), 0.046),
        ("spine_thoracic_2", db["spine_thoracic_2"].head_local.copy(), db["spine_thoracic_2"].tail_local.copy(), 0.046),
        ("spine_thoracic_3", db["spine_thoracic_3"].head_local.copy(), db["spine_thoracic_3"].tail_local.copy(), 0.046),
        ("spine_thoracic_4", db["spine_thoracic_4"].head_local.copy(), db["spine_thoracic_4"].tail_local.copy(), 0.045),
        ("spine_thoracic_5", db["spine_thoracic_5"].head_local.copy(), db["spine_thoracic_5"].tail_local.copy(), 0.040),
        ("neck_1",           db["neck_1"].head_local.copy(),           db["neck_1"].tail_local.copy(),           0.038),
        ("neck_2",           db["neck_2"].head_local.copy(),           db["neck_2"].tail_local.copy(),           0.036),
        ("neck_3",           db["neck_3"].head_local.copy(),           db["neck_3"].tail_local.copy(),           0.034),
        ("neck_4",           db["neck_4"].head_local.copy(),           db["neck_4"].tail_local.copy(),           0.032),
    ]
    segs_cola = [
        (f"tail_{i:02d}", db[f"tail_{i:02d}"].head_local.copy(), db[f"tail_{i:02d}"].tail_local.copy(), 0.024 if i == 1 else 0.016)
        for i in range(1, 13)
    ]

    segs_pata_del = {}
    segs_pata_tras = {}
    for suf in (".L", ".R"):
        segs_pata_del[suf] = [
            (f"scapula{suf}",    db[f"scapula{suf}"].head_local.copy(),    db[f"scapula{suf}"].tail_local.copy(),    0.030),
            (f"humerus{suf}",    db[f"humerus{suf}"].head_local.copy(),    db[f"humerus{suf}"].tail_local.copy(),    0.026),
            (f"forearm{suf}",    db[f"forearm{suf}"].head_local.copy(),    db[f"forearm{suf}"].tail_local.copy(),    0.020),
            (f"carpus{suf}",     db[f"carpus{suf}"].head_local.copy(),     db[f"carpus{suf}"].tail_local.copy(),     0.017),
            (f"paw_front{suf}",  db[f"paw_front{suf}"].head_local.copy(),  db[f"paw_front{suf}"].tail_local.copy(),  0.012),
        ]
        segs_pata_tras[suf] = [
            (f"thigh{suf}",      db[f"thigh{suf}"].head_local.copy(),      db[f"thigh{suf}"].tail_local.copy(),      0.032),
            (f"shin{suf}",       db[f"shin{suf}"].head_local.copy(),       db[f"shin{suf}"].tail_local.copy(),       0.024),
            (f"hock{suf}",       db[f"hock{suf}"].head_local.copy(),       db[f"hock{suf}"].tail_local.copy(),       0.018),
            (f"paw_back{suf}",   db[f"paw_back{suf}"].head_local.copy(),   db[f"paw_back{suf}"].tail_local.copy(),   0.018),
        ]

    # Crear todos los vertex groups necesarios (NINGÚN hueso de oreja en Gato_Hero_Piel -> 0,000 mm en cráneo!)
    nombres_vg = (
        ["head", "jaw"]
        + [s[0] for s in segs_axial]
        + [s[0] for s in segs_cola]
        + [s[0] for suf in (".L", ".R") for s in segs_pata_del[suf]]
        + [s[0] for suf in (".L", ".R") for s in segs_pata_tras[suf]]
    )
    vgs = {nom: piel_obj.vertex_groups.new(name=nom) for nom in nombres_vg}
    vg_slide = piel_obj.vertex_groups.new(name="Skin_Slide_Mask")
    vg_smooth = piel_obj.vertex_groups.new(name="Corrective_Mask")

    P_L, H_L = A.PATA_DEL_L, A.PATA_TRAS_L
    pesos_todos: list[dict[str, float]] = [{} for _ in range(n_v)]
    es_cabeza = [False] * n_v

    for v in mesh.vertices:
        vi = v.index
        p = v.co
        ax = abs(p.x)
        suf = ".L" if p.x >= 0.0 else ".R"
        pesos: dict[str, float] = {}

        # --- REGIÓN A: CABEZA Y MANDÍBULA (exactamente la lógica topológica aprobada en Gate 3!) ---
        # Congelamos `es_cabeza` solo en el rostro/cráneo anterior (`y < -0.214`) y boca para que la
        # transición nuca/garganta (`-0.214 .. -0.185`) se difunda con continuidad C1!
        es_boca = (prof[vi] > 0.0) or (mand[vi] > 0.5)
        if es_boca or (p.y < -0.205 and p.z > 0.242):
            es_cabeza[vi] = es_boca or (p.y < -0.215)
            w_comisura = 0.34
            y_com = C.LABIO_COMISURA_Y
            z_lip = C.labio_z(p)
            t_lip = min(1.0, max(0.0, (y_com - p.y) / max(y_com - (-0.278), 1e-6)))
            w_lip = w_comisura + (1.0 - w_comisura) * (t_lip ** 0.90)
            w_hueso_z = _suave(z_lip, z_lip - 0.0085, p.z)
            w_mand_frente = w_lip + (1.0 - w_lip) * w_hueso_z

            w_jaw = 0.0
            if prof[vi] > 0.0:
                if labio[vi] < -0.5:
                    w_prof = 1.0 - 0.65 * _suave(0.68, 0.98, prof[vi])
                    w_piso = max(w_lip, _suave(0.014, 0.007, ax) * _suave(-0.244, -0.260, p.y))
                    w_jaw = w_piso * w_prof
                elif abs(labio[vi]) < 0.25:
                    w_jaw = w_comisura * (1.0 - 0.65 * prof[vi])
                elif prof[vi] > 0.95:
                    w_jaw = 0.20
            elif mand[vi] > 0.5:
                w_jaw = w_mand_frente
            elif p.y >= y_com - 0.002 and p.y < -0.218 and p.z > 0.246:
                w_vert = _suave(z_lip + 0.002, z_lip - 0.011, p.z)
                w_tmj = _suave(-0.218, -0.242, p.y)
                w_bot = _suave(0.246, 0.256, p.z)
                w_jaw = 0.96 * w_vert * w_tmj * w_bot

            w_neck = _suave(-0.216, -0.198, p.y) * _suave(0.305, 0.258, p.z)
            w_neck = min(w_neck, 1.0 - w_jaw)
            w_head = max(0.0, 1.0 - w_jaw - w_neck)

            if w_head > 1e-4:
                pesos["head"] = w_head
            if w_jaw > 1e-4:
                pesos["jaw"] = w_jaw
            if w_neck > 1e-4:
                f3 = _suave(0.264, 0.238, p.z) * _suave(-0.212, -0.198, p.y)
                pesos["neck_4"] = w_neck * (1.0 - f3)
                pesos["neck_3"] = w_neck * f3

            d_com = Vector((ax - 0.022, p.y - C.LABIO_COMISURA_Y, p.z - 0.276)).length
            w_sm = max(w_neck * 0.88, 0.50 * math.exp(-0.5 * (d_com / 0.012) ** 2))
            if w_sm > 0.05:
                vg_smooth.add([vi], min(1.0, w_sm), "REPLACE")
            # Garganta y cuello lateral (`z < 0.290`, fuera de boca/rostro) reciben Skin_Slide sobre `sternocephalicus`/`brachiocephalicus`
            if not es_boca and p.z < 0.290:
                w_garg = _suave(-0.228, -0.206, p.y) * _suave(0.290, 0.272, p.z)
                if w_garg > 0.02:
                    vg_slide.add([vi], min(1.0, w_garg), "REPLACE")

        # --- REGIÓN B: CUERPO, COLA Y 4 EXTREMIDADES (100 % POR ATRIBUTOS TOPOLÓGICOS SUAVES!) ---
        else:
            # 1. Pesos axiales (columna + cuello + pelvis)
            w_axial: dict[str, float] = {}
            for nom, a, b, sig in segs_axial:
                d, _ = _dist_segmento(p, a, b)
                w = math.exp(-0.5 * (d / sig) ** 2)
                if w > 0.004:
                    w_axial[nom] = w
            w_h_neck = _suave(-0.184, -0.206, p.y) * _suave(0.244, 0.272, p.z)
            if w_h_neck > 0.01:
                w_axial["head"] = w_h_neck * 1.4
            s_ax = sum(w_axial.values()) or 1.0
            for k in w_axial:
                w_axial[k] /= s_ax

            # 2. Fracción topológica exacta de Cola (`zona_cola` suavizada por Subd_Base!)
            f_cola = min(1.0, max(0.0, z_cola[vi]))
            w_cola: dict[str, float] = {}
            if f_cola > 0.01:
                for nom, a, b, sig in segs_cola:
                    d, _ = _dist_segmento(p, a, b)
                    w = math.exp(-0.5 * (d / sig) ** 2)
                    if w > 0.004:
                        w_cola[nom] = w
                s_c = sum(w_cola.values())
                if s_c > 1e-6:
                    for k in w_cola:
                        w_cola[k] /= s_c
                else:
                    f_cola = 0.0

            # 3. Fracción topológica exacta de Pata Delantera (`zona_pata_del`) + pared lateral hombro/escápula!
            f_del = min(1.0, max(0.0, z_del[vi]))
            # Como la escápula y el húmero superior viven integrados al ras de la pared lateral del tórax,
            # la pared lateral (`ax > 0.020`) reparte suave entre escápula + húmero + tórax,
            # mientras el esternón (`ax < 0.020`) permanece 100 % torácico (0 estiramiento esternal!).
            d_sc, _ = _dist_segmento(p, segs_pata_del[suf][0][1], segs_pata_del[suf][0][2])
            d_hu, _ = _dist_segmento(p, segs_pata_del[suf][1][1], segs_pata_del[suf][1][2])
            f_escap_torax = (
                _suave(0.036, 0.012, d_sc)
                * _suave(0.016, 0.032, ax)
                * _suave(0.175, 0.215, p.z)
                * _suave(-0.072, -0.105, p.y)
                * _suave(-0.170, -0.140, p.y)
            ) * 0.52
            f_hombro_lat = (
                _suave(0.030, 0.012, d_hu)
                * _suave(0.024, 0.040, ax)
                * _suave(0.148, 0.178, p.z)
                * _suave(0.215, 0.185, p.z)
                * _suave(-0.088, -0.114, p.y)
                * _suave(-0.168, -0.140, p.y)
            ) * 0.42
            f_del_eff = min(1.0, max(f_del, f_escap_torax, f_hombro_lat))

            w_del: dict[str, float] = {}
            if f_del_eff > 0.01:
                for idx_s, (nom, a, b, sig) in enumerate(segs_pata_del[suf]):
                    # En la pared lateral alta (`f_del < 0.08`) solo `scapula` y `humerus` (jamás antebrazo/muñeca!)
                    if f_del < 0.08 and idx_s > 1:
                        continue
                    if f_del < 0.08 and idx_s == 1 and f_hombro_lat < 0.05:
                        continue
                    if idx_s == 0 and p.z < 0.155:
                        continue
                    d, _ = _dist_segmento(p, a, b)
                    w = math.exp(-0.5 * (d / sig) ** 2)
                    if w > 0.003:
                        w_del[nom] = w
                s_d = sum(w_del.values())
                if s_d > 1e-6:
                    for k in w_del:
                        w_del[k] /= s_d
                else:
                    f_del_eff = 0.0

            # 4. Fracción topológica exacta de Pata Trasera (`zona_pata_tras`) + pared lateral cadera/muslo!
            f_tras = min(1.0, max(0.0, z_tras[vi]))
            d_th, _ = _dist_segmento(p, segs_pata_tras[suf][0][1], segs_pata_tras[suf][0][2])
            f_grupa_lat = (
                _suave(0.054, 0.020, d_th)
                * _suave(0.018, 0.034, ax)
                * _suave(0.110, 0.145, p.z)
                * _suave(0.248, 0.215, p.z)
                * _suave(0.050, 0.080, p.y)
                * _suave(0.180, 0.148, p.y)
            ) * 0.92
            f_tras_eff = min(1.0, max(f_tras, f_grupa_lat))
            w_tras: dict[str, float] = {}
            if f_tras_eff > 0.01:
                calc_pt = A.PATA_TRAS_L["calcaneus"] if suf == ".L" else A.espejo_x(A.PATA_TRAS_L["calcaneus"])
                hk_pt = db[f"hock{suf}"].head_local.copy()
                for idx_s, (nom, a, b, sig) in enumerate(segs_pata_tras[suf]):
                    if f_tras < 0.08 and idx_s > 0:
                        continue
                    d, _ = _dist_segmento(p, a, b)
                    # El calcáneo (`H["calcaneus"] -> hock`) pertenece rígidamente a `hock` (jamás a `shin`!):
                    # evita que calcáneo y tendón de Aquiles salgan de la piel al flexionar el corvejón 85°!
                    if idx_s == 2:
                        d_calc, _ = _dist_segmento(p, calc_pt, hk_pt)
                        d = min(d, d_calc * 0.85)
                    w = math.exp(-0.5 * (d / sig) ** 2)
                    if w > 0.003:
                        w_tras[nom] = w
                s_t = sum(w_tras.values())
                if s_t > 1e-6:
                    for k in w_tras:
                        w_tras[k] /= s_t
                else:
                    f_tras_eff = 0.0
            f_tras = f_tras_eff

            # 5. Combinar axial + cola + extremidades (0 saltos escalón en el esternón o abdomen!)
            f_ext = f_cola + f_del_eff + f_tras
            if f_ext > 1.0:
                esc = 1.0 / f_ext
                f_cola *= esc
                f_del_eff *= esc
                f_tras *= esc
                f_ext = 1.0
            f_ax = max(0.0, 1.0 - f_ext)

            for k, val in w_axial.items():
                if f_ax * val > 0.004:
                    pesos[k] = pesos.get(k, 0.0) + f_ax * val
            for k, val in w_cola.items():
                if f_cola * val > 0.004:
                    pesos[k] = pesos.get(k, 0.0) + f_cola * val
            for k, val in w_del.items():
                if f_del_eff * val > 0.004:
                    pesos[k] = pesos.get(k, 0.0) + f_del_eff * val
            for k, val in w_tras.items():
                if f_tras * val > 0.004:
                    pesos[k] = pesos.get(k, 0.0) + f_tras * val

            # 6. Máscara `Skin_Slide_Mask` (1.0 sobre garganta/cuello, tronco, hombros, patas, muñecas/tobillos y tail_01..03;
            #    0.0 en rostro Gate 3, almohadillas plantares y punta distal de cola!)
            y_sl = -0.228 if p.z < 0.290 else -0.194
            w_sl = (
                _suave(y_sl, y_sl + 0.016, p.y)
                * _suave(0.008, 0.018, p.z)
                * _suave(0.325, 0.265, p.y)
            )
            if w_sl > 0.02:
                vg_slide.add([vi], min(1.0, w_sl), "REPLACE")

            # 7. Máscara `Corrective_Mask` (articulaciones, axila, ingle, cintura, cuello y base caudal)
            d_el = (Vector((ax, p.y, p.z)) - P_L["elbow"]).length
            d_kn = (Vector((ax, p.y, p.z)) - H_L["knee"]).length
            d_hk = (Vector((ax, p.y, p.z)) - H_L["hock"]).length
            w_trans = max(
                min(1.0, f_del_eff * (1.0 - f_del_eff) * 4.0),
                min(1.0, f_tras * (1.0 - f_tras) * 4.0),
                min(1.0, f_cola * (1.0 - f_cola) * 4.5),
                _suave(0.165, 0.190, p.y) * _suave(0.235, 0.205, p.y),
            )
            w_art = max(
                0.85 * math.exp(-0.5 * (d_el / 0.032) ** 2),
                0.80 * math.exp(-0.5 * (d_kn / 0.032) ** 2),
                0.24 * math.exp(-0.5 * (d_hk / 0.018) ** 2),
                0.88 * w_trans,
                0.55 * _suave(0.05, 0.02, abs(p.y - 0.055)) * _suave(0.15, 0.23, p.z),
                0.88 * _suave(-0.125, -0.175, p.y) * _suave(-0.210, -0.172, p.y),
            )
            w_art *= _suave(0.022, 0.042, p.z)
            if w_art > 0.04:
                vg_smooth.add([vi], min(1.0, w_art), "REPLACE")

        pesos_todos[vi] = pesos

    # 8. Dos pasadas de difusión topológica sobre las transiciones corporales (hombro/axila/ingle/cuello)
    #    para continuidad C1 impecable sin tocar jamás la cabeza/mandíbula (es_cabeza[vi] == True)!
    vecinos: list[list[int]] = [[] for _ in range(n_v)]
    for e in mesh.edges:
        a, b = e.vertices
        vecinos[a].append(b)
        vecinos[b].append(a)

    for _ in range(3):
        nuevos = [dict(d) for d in pesos_todos]
        for vi in range(n_v):
            if es_cabeza[vi] or not vecinos[vi]:
                continue
            p = mesh.vertices[vi].co
            if p.z < 0.035:  # dedos/almohadillas se mantienen nítidos
                continue
            alpha = 0.36
            comb: dict[str, float] = {k: val * (1.0 - alpha) for k, val in pesos_todos[vi].items()}
            inv_n = alpha / len(vecinos[vi])
            for nb in vecinos[vi]:
                if es_cabeza[nb]:
                    continue
                for k, val in pesos_todos[nb].items():
                    comb[k] = comb.get(k, 0.0) + val * inv_n
            nuevos[vi] = comb
        pesos_todos = nuevos

    # 9. Asignar los 5 huesos más influyentes normalizados a suma exacta 1.0
    for vi in range(n_v):
        top = sorted(pesos_todos[vi].items(), key=lambda kv: kv[1], reverse=True)[:5]
        tot = sum(w for _, w in top)
        if tot < 1e-6:
            vgs["spine_thoracic_3"].add([vi], 1.0, "REPLACE")
        else:
            for nom, w in top:
                vgs[nom].add([vi], w / tot, "REPLACE")


# ================================================================================================
# 2. SHAPE KEYS CORRECTIVOS PSD (POSE-SPACE DEFORMATION POR ÁNGULO ARTICULAR)
# ================================================================================================
def _driver_rot_diff(arm_obj, destino_sk, hueso_a: str, hueso_b: str, expr: str):
    """Driver nativo `ROTATION_DIFF` entre dos huesos del armature (0 ciclos, 100 % determinista)."""
    fc = destino_sk.driver_add("value")
    drv = fc.driver
    drv.type = "SCRIPTED"
    v = drv.variables.new()
    v.name = "ang"
    v.type = "ROTATION_DIFF"
    v.targets[0].id = arm_obj
    v.targets[0].bone_target = hueso_a
    v.targets[1].id = arm_obj
    v.targets[1].bone_target = hueso_b
    drv.expression = expr
    return fc


def _driver_local_rot(arm_obj, destino_sk, hueso: str, canal: str, expr: str):
    """Driver nativo `TRANSFORMS` en `LOCAL_SPACE` (0 ciclos, 100 % determinista y con signo exacto!)."""
    fc = destino_sk.driver_add("value")
    drv = fc.driver
    drv.type = "SCRIPTED"
    v = drv.variables.new()
    v.name = "ang"
    v.type = "TRANSFORMS"
    t = v.targets[0]
    t.id = arm_obj
    t.bone_target = hueso
    t.transform_type = canal
    t.transform_space = "LOCAL_SPACE"
    drv.expression = expr
    return fc


def _crear_psd_correctivos(piel_obj: bpy.types.Object, arm_obj: bpy.types.Object):
    """Agrega Shape Keys PSD corporales (pliegue muslo-abdomen, escápulas al acechar, codo)."""
    sks = piel_obj.data.shape_keys
    assert sks is not None, "Debe llamarse después de crear los Shape Keys faciales (`Basis`)"
    basis = sks.key_blocks["Basis"]
    coords = [v.co.copy() for v in basis.data]

    def _nuevo_sk(nombre: str) -> bpy.types.ShapeKey:
        sk = piel_obj.shape_key_add(name=nombre, from_mix=False)
        for i, p in enumerate(coords):
            sk.data[i].co = p.copy()
        return sk

    P_L, H_L = A.PATA_DEL_L, A.PATA_TRAS_L

    for suf, signo, p_s in ((".L", 1, "L"), (".R", -1, "R")):
        # 1. PSD_sit_groin: pliegue inguinal + acompañamiento real de cuádriceps/TFL proximal (`y=95, z=210`) en flexión!
        sk_groin = _nuevo_sk(f"PSD_sit_groin_{p_s}")
        c_ingle = Vector((signo * 0.036, 0.092, 0.172))
        c_quad_prox = Vector((signo * 0.044, 0.094, 0.208))
        for i, p in enumerate(coords):
            if p.x * signo < 0.004:
                continue
            w_in = C._gauss(p, c_ingle, 0.022, 0.030, 0.026)
            w_qp = C._gauss(p, c_quad_prox, 0.026, 0.036, 0.036)
            if w_in > 0.02 or w_qp > 0.02:
                sk_groin.data[i].co += Vector((
                    signo * (0.0070 * w_in + 0.0222 * w_qp),
                    -0.0055 * w_in - 0.0188 * w_qp,
                    -0.0020 * w_in + 0.0058 * w_qp,
                ))
        # Con roll normalizado de Gate 1-ROM: `thigh.L/.R` LOCAL_SPACE ROT_X < 0 en flexión
        # (-25° sentado, -37° esfinge/enroscado, -16° acecho) y > 0 en extensión (+35° salto vuelo -> 0.0!)
        _driver_local_rot(arm_obj, sk_groin, f"thigh{suf}", "ROT_X",
                          "min(1.0, max(0.0, (-ang - 0.12) / 0.48))")

        # 2. PSD_scapula_protrude: omóplatos sobresaliendo suavemente sobre la cruz al acechar/cargar salto!
        sk_scap = _nuevo_sk(f"PSD_scapula_protrude_{p_s}")
        c_sc_top = Vector((signo * 0.026, -0.116, 0.252))
        for i, p in enumerate(coords):
            if p.x * signo < 0.003:
                continue
            w_sc = C._gauss(p, c_sc_top, 0.024, 0.036, 0.024)
            if w_sc > 0.02:
                sk_scap.data[i].co += Vector((signo * 0.0012 * w_sc, 0.0005 * w_sc, 0.0030 * w_sc))
        # Activado por desplazamiento vertical Z del hueso `scapula_slide`!
        fc_sc = sk_scap.driver_add("value")
        drv_sc = fc_sc.driver
        drv_sc.type = "SCRIPTED"
        var_sc = drv_sc.variables.new()
        var_sc.name = "dz"
        var_sc.type = "TRANSFORMS"
        t_sc = var_sc.targets[0]
        t_sc.id = arm_obj
        t_sc.bone_target = f"scapula_slide{suf}"
        t_sc.transform_type = "LOC_Z"
        t_sc.transform_space = "LOCAL_SPACE"
        drv_sc.expression = "min(1.0, max(0.0, (dz - 0.003) / 0.014))"

        # 3. PSD_elbow_flex: evita pinzamiento interno del codo y realza el olécranon al flexionarlo
        sk_el = _nuevo_sk(f"PSD_elbow_flex_{p_s}")
        c_ole = Vector((signo * P_L["olecranon"].x, P_L["olecranon"].y, P_L["olecranon"].z))
        for i, p in enumerate(coords):
            if p.x * signo < 0.006:
                continue
            w_el = C._gauss(p, c_ole, 0.014, 0.016, 0.016)
            if w_el > 0.02:
                sk_el.data[i].co += Vector((signo * 0.0018 * w_el, 0.0032 * w_el, 0.0012 * w_el))
        _driver_local_rot(arm_obj, sk_el, f"forearm{suf}", "ROT_X",
                          "min(1.0, max(0.0, (-ang - 0.25) / 1.15))")


# ================================================================================================
# 3. GEOMETRY NODES `Skin_Slide_Musculos` (ENVOLTURA VIVA SOBRE `01_Esqueleto` + `02_Musculos`)
# ================================================================================================
def _preparar_coleccion_slide_ecorche(col_musculos: bpy.types.Collection | None) -> bpy.types.Collection | None:
    """Agrupa referencias vivas (sin duplicar mallas!) a `01_Esqueleto` (cuerpo/patas/cola) + `02_Musculos`."""
    col_esq = bpy.data.collections.get("01_Esqueleto")
    if col_esq is None and col_musculos is None:
        return None
    col_slide = bpy.data.collections.get("01C_Slide_Ecorche")
    if col_slide is not None:
        bpy.data.collections.remove(col_slide)
    col_slide = bpy.data.collections.new("01C_Slide_Ecorche")
    col_rig = bpy.data.collections.get("00_Rig")
    if col_rig is not None:
        col_rig.children.link(col_slide)
    else:
        bpy.context.scene.collection.children.link(col_slide)

    excluir_esq = ("craneo", "mandibula", "diente", "ojo", "oreja", "cartilago", "dedo", "garra")
    if col_esq is not None:
        for obj in col_esq.objects:
            if obj.type != "MESH":
                continue
            nom = obj.name.lower()
            if any(k in nom for k in excluir_esq):
                continue
            col_slide.objects.link(obj)
    if col_musculos is not None:
        for obj in col_musculos.objects:
            if obj.type == "MESH" and obj.name not in col_slide.objects:
                col_slide.objects.link(obj)
    return col_slide


def _crear_nodetree_skin_slide(col_ecorche: bpy.types.Collection) -> bpy.types.NodeTree:
    """Construye el Geometry NodeTree determinista `Skin_Slide_Musculos` (Blender 5.0).

    Lee en vivo tanto `01_Esqueleto` como `02_Musculos` (`01C_Slide_Ecorche`) en 2 pasadas
    *backface-only Raycast* (+ colchón de proximidad de fascia) suavizadas con
    `max(raw_push, BlurAttribute(raw_push))` para mantener picos anti-protrusión a 0,0 mm
    y generar un relieve fascial sedoso y orgánico (`0` ciclos de dependencia).
    """
    existente = bpy.data.node_groups.get("Skin_Slide_Musculos")
    if existente is not None:
        bpy.data.node_groups.remove(existente)

    ng = bpy.data.node_groups.new("Skin_Slide_Musculos", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")

    col_info = ng.nodes.new("GeometryNodeCollectionInfo")
    col_info.transform_space = "RELATIVE"
    col_info.inputs["Collection"].default_value = col_ecorche
    col_info.inputs["Separate Children"].default_value = False
    col_info.inputs["Reset Children"].default_value = False

    realize = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.new(col_info.outputs["Instances"], realize.inputs["Geometry"])

    mask_attr = ng.nodes.new("GeometryNodeInputNamedAttribute")
    mask_attr.data_type = "FLOAT"
    mask_attr.inputs["Name"].default_value = "Skin_Slide_Mask"

    def _pasada_slide(geom_socket, max_in_ray: float, r_cush: float, clearance: float, blur_iters: int, max_push: float, blur_v_iters: int = 4, blur_v_wt: float = 0.80):
        """Dual-Ray anti-globo sobre normales suavizadas `N_smooth = normalize(Blur(Normal))`:

        - **Ray 1 (desde `Pos` hacia `+N_smooth`, longitud `max_in_ray`):**
          Solo dispara si `Pos` está GENUINAMENTE DENTRO de un hueso/músculo (`dot(+N_smooth, HitNormal) > 0.20`).
          Si `Pos` está frente a otra extremidad plegada (antebrazo-húmero en acecho, tibia-muslo en sentado),
          choca primero contra la cara FRONTAL (`dot < 0`) y se detiene en `0.000 mm` -> CERO inflado de pliegues!
        - **Ray 2 (micro-sonda `r_cush = 3.5 mm` hacia `-N_smooth`):**
          Mantiene el colchón de dermis `clearance` para resistir `Subdivision`, siendo 3× más corta que
          cualquier hueso/miembro para jamás cruzar al lado opuesto!
        """
        pos = ng.nodes.new("GeometryNodeInputPosition")
        norm = ng.nodes.new("GeometryNodeInputNormal")
        eco_g = realize.outputs["Geometry"]

        blur_n = ng.nodes.new("GeometryNodeBlurAttribute")
        blur_n.data_type = "FLOAT_VECTOR"
        blur_n.inputs["Iterations"].default_value = 4
        blur_n.inputs["Weight"].default_value = 0.78
        ng.links.new(norm.outputs["Normal"], blur_n.inputs["Value"])

        n_sm = ng.nodes.new("ShaderNodeVectorMath"); n_sm.operation = "NORMALIZE"
        ng.links.new(blur_n.outputs["Value"], n_sm.inputs[0])

        # --- RAY 1: desde Pos hacia +N_smooth (backface-only -> 0 globo en extremidades plegadas!) ---
        rc1 = ng.nodes.new("GeometryNodeRaycast")
        rc1.data_type = "FLOAT"
        ng.links.new(eco_g, rc1.inputs["Target Geometry"])
        ng.links.new(pos.outputs["Position"], rc1.inputs["Source Position"])
        ng.links.new(n_sm.outputs["Vector"], rc1.inputs["Ray Direction"])
        rc1.inputs["Ray Length"].default_value = max_in_ray

        dot1 = ng.nodes.new("ShaderNodeVectorMath"); dot1.operation = "DOT_PRODUCT"
        ng.links.new(n_sm.outputs["Vector"], dot1.inputs[0])
        ng.links.new(rc1.outputs["Hit Normal"], dot1.inputs[1])

        wh1 = ng.nodes.new("ShaderNodeMapRange")
        wh1.clamp = True; wh1.interpolation_type = "SMOOTHSTEP"
        wh1.inputs["From Min"].default_value = 0.18
        wh1.inputs["From Max"].default_value = 0.55
        wh1.inputs["To Min"].default_value = 0.0
        wh1.inputs["To Max"].default_value = 1.0
        ng.links.new(dot1.outputs["Value"], wh1.inputs["Value"])

        add1 = ng.nodes.new("ShaderNodeMath"); add1.operation = "ADD"
        ng.links.new(rc1.outputs["Hit Distance"], add1.inputs[0])
        add1.inputs[1].default_value = clearance

        m1a = ng.nodes.new("ShaderNodeMath"); m1a.operation = "MULTIPLY"
        ng.links.new(rc1.outputs["Is Hit"], m1a.inputs[0])
        ng.links.new(wh1.outputs["Result"], m1a.inputs[1])

        push1 = ng.nodes.new("ShaderNodeMath"); push1.operation = "MULTIPLY"
        ng.links.new(m1a.outputs["Value"], push1.inputs[0])
        ng.links.new(add1.outputs["Value"], push1.inputs[1])

        # --- RAY 2: micro-sonda desde Pos + N_smooth * r_cush hacia -N_smooth (colchón dermis <= 3.5 mm!) ---
        off2 = ng.nodes.new("ShaderNodeVectorMath"); off2.operation = "SCALE"
        ng.links.new(n_sm.outputs["Vector"], off2.inputs[0])
        off2.inputs["Scale"].default_value = r_cush

        src2 = ng.nodes.new("ShaderNodeVectorMath"); src2.operation = "ADD"
        ng.links.new(pos.outputs["Position"], src2.inputs[0])
        ng.links.new(off2.outputs["Vector"], src2.inputs[1])

        neg2 = ng.nodes.new("ShaderNodeVectorMath"); neg2.operation = "SCALE"
        ng.links.new(n_sm.outputs["Vector"], neg2.inputs[0])
        neg2.inputs["Scale"].default_value = -1.0

        rc2 = ng.nodes.new("GeometryNodeRaycast")
        rc2.data_type = "FLOAT"
        ng.links.new(eco_g, rc2.inputs["Target Geometry"])
        ng.links.new(src2.outputs["Vector"], rc2.inputs["Source Position"])
        ng.links.new(neg2.outputs["Vector"], rc2.inputs["Ray Direction"])
        rc2.inputs["Ray Length"].default_value = r_cush + clearance

        dot2 = ng.nodes.new("ShaderNodeVectorMath"); dot2.operation = "DOT_PRODUCT"
        ng.links.new(n_sm.outputs["Vector"], dot2.inputs[0])
        ng.links.new(rc2.outputs["Hit Normal"], dot2.inputs[1])

        wh2 = ng.nodes.new("ShaderNodeMapRange")
        wh2.clamp = True; wh2.interpolation_type = "SMOOTHSTEP"
        wh2.inputs["From Min"].default_value = 0.25
        wh2.inputs["From Max"].default_value = 0.65
        wh2.inputs["To Min"].default_value = 0.0
        wh2.inputs["To Max"].default_value = 1.0
        ng.links.new(dot2.outputs["Value"], wh2.inputs["Value"])

        sub2 = ng.nodes.new("ShaderNodeMath"); sub2.operation = "SUBTRACT"
        sub2.inputs[0].default_value = r_cush + clearance
        ng.links.new(rc2.outputs["Hit Distance"], sub2.inputs[1])

        pos2 = ng.nodes.new("ShaderNodeMath"); pos2.operation = "MAXIMUM"
        ng.links.new(sub2.outputs["Value"], pos2.inputs[0])
        pos2.inputs[1].default_value = 0.0

        m2a = ng.nodes.new("ShaderNodeMath"); m2a.operation = "MULTIPLY"
        ng.links.new(rc2.outputs["Is Hit"], m2a.inputs[0])
        ng.links.new(wh2.outputs["Result"], m2a.inputs[1])

        push2 = ng.nodes.new("ShaderNodeMath"); push2.operation = "MULTIPLY"
        ng.links.new(m2a.outputs["Value"], push2.inputs[0])
        ng.links.new(pos2.outputs["Value"], push2.inputs[1])

        # Combinar max(push1, push2), acotar, enmascarar y suavizar con domo conservador de picos
        raw_v = ng.nodes.new("ShaderNodeMath"); raw_v.operation = "MAXIMUM"
        ng.links.new(push1.outputs["Value"], raw_v.inputs[0])
        ng.links.new(push2.outputs["Value"], raw_v.inputs[1])

        raw_cap = ng.nodes.new("ShaderNodeMath"); raw_cap.operation = "MINIMUM"
        ng.links.new(raw_v.outputs["Value"], raw_cap.inputs[0])
        raw_cap.inputs[1].default_value = max_push

        raw_m = ng.nodes.new("ShaderNodeMath"); raw_m.operation = "MULTIPLY"
        ng.links.new(raw_cap.outputs["Value"], raw_m.inputs[0])
        ng.links.new(mask_attr.outputs["Attribute"], raw_m.inputs[1])

        blur_s = ng.nodes.new("GeometryNodeBlurAttribute")
        blur_s.data_type = "FLOAT"
        blur_s.inputs["Iterations"].default_value = blur_iters
        blur_s.inputs["Weight"].default_value = 0.80
        ng.links.new(raw_m.outputs["Value"], blur_s.inputs["Value"])

        keep_pk = ng.nodes.new("ShaderNodeMath"); keep_pk.operation = "MAXIMUM"
        ng.links.new(raw_m.outputs["Value"], keep_pk.inputs[0])
        ng.links.new(blur_s.outputs["Value"], keep_pk.inputs[1])

        # Vector 3D coherente + difusión vectorial suave (evita desgarrar aristas < 1 mm en rodilla/antebrazo!)
        raw_vec = ng.nodes.new("ShaderNodeVectorMath"); raw_vec.operation = "SCALE"
        ng.links.new(n_sm.outputs["Vector"], raw_vec.inputs[0])
        ng.links.new(keep_pk.outputs["Value"], raw_vec.inputs["Scale"])

        blur_v = ng.nodes.new("GeometryNodeBlurAttribute")
        blur_v.data_type = "FLOAT_VECTOR"
        blur_v.inputs["Iterations"].default_value = blur_v_iters
        blur_v.inputs["Weight"].default_value = blur_v_wt
        ng.links.new(raw_vec.outputs["Vector"], blur_v.inputs["Value"])

        fin_v = ng.nodes.new("ShaderNodeVectorMath"); fin_v.operation = "SCALE"
        ng.links.new(blur_v.outputs["Value"], fin_v.inputs[0])
        ng.links.new(mask_attr.outputs["Attribute"], fin_v.inputs["Scale"])

        set_p = ng.nodes.new("GeometryNodeSetPosition")
        ng.links.new(geom_socket, set_p.inputs["Geometry"])
        ng.links.new(fin_v.outputs["Vector"], set_p.inputs["Offset"])
        return set_p.outputs["Geometry"]

    g1 = _pasada_slide(n_in.outputs["Geometry"], max_in_ray=0.015, r_cush=0.0039, clearance=0.0062, blur_iters=4, max_push=0.0110, blur_v_iters=4, blur_v_wt=0.80)
    g2 = _pasada_slide(g1, max_in_ray=0.012, r_cush=0.0035, clearance=0.0058, blur_iters=3, max_push=0.0080, blur_v_iters=3, blur_v_wt=0.75)
    ng.links.new(g2, n_out.inputs["Geometry"])
    return ng


# ================================================================================================
# ENSAMBLAJE MAESTRO DE CAPA 5B (CONEXIÓN DE RIG COMPLETO + CATFACS + PSD + SKIN-SLIDE)
# ================================================================================================
def conectar_deformacion_completa(arm_obj: bpy.types.Object,
                                  partes: dict,
                                  col_musculos: bpy.types.Collection | None = None):
    """Conecta `Gato_Hero_Piel` y sus accesorios al rig completo sin ciclos de dependencia."""
    piel_obj = partes["piel"]

    # 1. Propiedades CatFACS en el armature (idempotente + update_tag)
    F.registrar_props_catfacs(arm_obj)

    # 2. Pesos anatómicos de cuerpo completo + lengua
    _asignar_pesos_cuerpo_completo(piel_obj, arm_obj)
    F._asignar_pesos_lengua(partes["lengua"], arm_obj)

    # 3. Shape Keys CatFACS (rostro, orejas, vibrisas) + Shape Keys PSD corporales!
    F._crear_shape_keys_cabeza(partes, arm_obj)
    _crear_psd_correctivos(piel_obj, arm_obj)
    F._crear_shape_keys_orejas(partes, arm_obj)
    F._crear_shape_keys_vibrisas(partes, arm_obj)

    # 4. Colgar mallas rígidas cefálicas (ojos, nictitantes, dientes) y drivers faciales de huesos
    R.colgar_malla_de_hueso(arm_obj, partes["ojo_l"], "eye.L")
    R.colgar_malla_de_hueso(arm_obj, partes["ojo_r"], "eye.R")
    R.colgar_malla_de_hueso(arm_obj, partes["dientes_sup"], "head")
    R.colgar_malla_de_hueso(arm_obj, partes["dientes_inf"], "jaw")

    for suf, signo, prop_s, clave_n in ((".L", 1, "L", "nict_l"), (".R", -1, "R", "nict_r")):
        nict = partes[clave_n]
        R.colgar_malla_de_hueso(arm_obj, nict, "head")
        yaw_base = math.radians(A.OJO_L["yaw_out_deg"] * signo)
        ang_reposo = yaw_base - signo * math.radians(34.0)
        recorrido = signo * math.radians(44.0)
        F._driver_expr(
            arm_obj, nict, "rotation_euler",
            {"n": f"nictitating_{prop_s}", "b": f"AU143_blink_{prop_s}", "s": f"AU47_squint_{prop_s}"},
            f"{ang_reposo:.6f} + {recorrido:.6f} * min(1.0, n + 0.45 * b + 0.35 * s)",
            index=2,
        )

    # Drivers de mandíbula, lengua, mirada y los 7 EADs de oreja (reutilizando rig_facial)
    pb = arm_obj.pose.bones
    pb_jaw = pb["jaw"]
    pb_jaw.rotation_mode = "XYZ"
    F._driver_expr(
        arm_obj, pb_jaw, "rotation_euler",
        {"d": "AU26_jaw_drop", "s": "AU27_mouth_stretch", "c": "AD81_chew"},
        f"-min({math.radians(42.0):.5f}, {math.radians(15.0):.5f}*d + {math.radians(32.0):.5f}*s + {math.radians(8.0):.5f}*c)",
        index=0,
    )

    pb_t1, pb_t2 = pb["tongue_1"], pb["tongue_2"]
    pb_t1.rotation_mode = "XYZ"
    pb_t2.rotation_mode = "XYZ"
    F._driver_expr(arm_obj, pb_t1, "location", {"o": "tongue_out"}, "0.0045 * o", index=1)
    F._driver_expr(arm_obj, pb_t1, "location", {"o": "tongue_out"}, "0.0018 * o", index=2)
    F._driver_expr(arm_obj, pb_t1, "rotation_euler", {"c": "tongue_curl", "o": "tongue_out"}, "0.28 * max(0.0, c) + 0.12 * o", index=0)
    F._driver_expr(arm_obj, pb_t2, "location", {"o": "tongue_out"}, "0.0055 * o", index=1)
    F._driver_expr(arm_obj, pb_t2, "rotation_euler", {"c": "tongue_curl"}, "0.42 * c", index=0)

    for suf in (".L", ".R"):
        pbe = pb[f"eye{suf}"]
        pbe.rotation_mode = "XYZ"
        F._driver_expr(arm_obj, pbe, "rotation_euler", {"p": "eye_pitch"}, f"{math.radians(20.0):.5f} * p", index=0)
        F._driver_expr(arm_obj, pbe, "rotation_euler", {"y": "eye_yaw"},   f"{math.radians(26.0):.5f} * y", index=2)

    for suf, signo, p_s in ((".L", 1, "L"), (".R", -1, "R")):
        eb, em = pb[f"ear_base{suf}"], pb[f"ear_mid{suf}"]
        eb.rotation_mode = "XYZ"
        em.rotation_mode = "XYZ"
        vmap = {f"e{i}": f"EAD10{i}_{p_s}" for i in range(1, 8)}
        F._driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{math.radians(-16.0):.5f}*e1 + {math.radians(26.0):.5f}*e3 + {math.radians(42.0):.5f}*e6",
            index=0,
        )
        F._driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{signo} * ({math.radians(-18.0):.5f}*e1 + {math.radians(52.0):.5f}*e3 + {math.radians(135.0):.5f}*e4 + {math.radians(32.0):.5f}*e6)",
            index=1,
        )
        F._driver_expr(
            arm_obj, eb, "rotation_euler", vmap,
            f"{signo} * ({math.radians(16.0):.5f}*e2 + {math.radians(-58.0):.5f}*e3 + {math.radians(-42.0):.5f}*e5)",
            index=2,
        )
        F._driver_expr(
            arm_obj, em, "rotation_euler", vmap,
            f"{math.radians(12.0):.5f}*e3 + {math.radians(10.0):.5f}*e6 + {math.radians(-8.0):.5f}*e7",
            index=0,
        )

    # 5. Pila de modificadores de `Gato_Hero_Piel` en orden exacto VFX:
    #    Armature (DQ) -> CorrectiveSmooth (suaviza pliegues) -> Skin_Slide_Musculos (relieve vivo sobre hueso+músculo!) -> Subdivision
    piel_obj.parent = arm_obj
    mod_arm = piel_obj.modifiers.new("Armature", "ARMATURE")
    mod_arm.object = arm_obj
    mod_arm.use_deform_preserve_volume = True

    mod_cs = piel_obj.modifiers.new("CorrectiveSmooth", "CORRECTIVE_SMOOTH")
    mod_cs.smooth_type = "LENGTH_WEIGHTED"
    mod_cs.factor = 0.56
    mod_cs.iterations = 6
    mod_cs.vertex_group = "Corrective_Mask"

    col_slide = _preparar_coleccion_slide_ecorche(col_musculos)
    if col_slide is not None and len(col_slide.objects) > 0:
        ng_slide = _crear_nodetree_skin_slide(col_slide)
        mod_gn = piel_obj.modifiers.new("Skin_Slide_Musculos", "NODES")
        mod_gn.node_group = ng_slide

    mod_subd = piel_obj.modifiers.new("Subdivision", "SUBSURF")
    mod_subd.levels = 1
    mod_subd.render_levels = 1
    mod_subd.uv_smooth = "NONE"
    mod_subd.boundary_smooth = "PRESERVE_CORNERS"

    bpy.context.view_layer.update()


def medir_estiramiento_aristas(piel_obj: bpy.types.Object) -> tuple[float, float]:
    """Devuelve `(p99_ratio, max_ratio)` de longitud evaluada / longitud en reposo sobre `Gato_Hero_Piel`."""
    # Medir sobre malla base antes de Subsurf (desactivando temporalmente Subsurf para mapeo 1:1 de vértices)
    subd = piel_obj.modifiers.get("Subdivision")
    prev_vp = subd.show_viewport if subd else False
    if subd:
        subd.show_viewport = False
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = piel_obj.evaluated_get(deps)

    base_v = piel_obj.data.vertices
    ev_v = ev.data.vertices
    ratios = []
    for e in piel_obj.data.edges:
        i0, i1 = e.vertices
        l0 = (base_v[i0].co - base_v[i1].co).length
        if l0 < 1e-4:
            continue
        l1 = (ev_v[i0].co - ev_v[i1].co).length
        ratios.append(l1 / l0)

    if subd:
        subd.show_viewport = prev_vp
    bpy.context.view_layer.update()

    ratios.sort()
    p99 = ratios[int(0.99 * (len(ratios) - 1))] if ratios else 1.0
    mx = ratios[-1] if ratios else 1.0
    return p99, mx
