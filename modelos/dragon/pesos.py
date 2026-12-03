"""Pesos anatómicos suavizados y Shape Keys faciales/corporales del Dragón Chino.

Características:
- Aislamiento estricto entre extremidades ("manitos chiquititas"), dedos individuales y tronco
  usando los atributos geométricos `parte`, `dedo`, `boca_parte` y `parpado`.
- Apertura bucal limpia: corte neto en la ranura labial (`labio_z`), paladar 100 % en `head`,
  piso bucal 100 % en `jaw`, transición corta detrás de la comisura.
- Parpadeo real (`blink.L/R`) deslizando los bordes del párpado sobre una esfera segura de radio
  `ojo_r * 1.05` sin atravesar nunca la córnea.
- Shape keys expresivos conducidos por drivers del armature: `blink`, `squint`, `wide_eyes`,
  `brow_angry`, `brow_curious`, `snarl_roar`, `nostril_flare` y `throat_inflate`.
"""
import math
import bpy
from mathutils import Vector

from . import anatomia as A
from .rig import agregar_driver_prop

DEDOS_NOMBRES = ("thumb", "index", "middle", "ring", "pinky")


def _dist_seg(p: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    return (p - (a + ab * t)).length, t


def _suave(a: float, b: float, x: float) -> float:
    if abs(b - a) < 1e-8:
        return 1.0 if x >= b else 0.0
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def _gauss(x: float, x0: float, sigma: float) -> float:
    d = (x - x0) / sigma
    return math.exp(-0.5 * d * d)


def _peso_mandibula(p: Vector) -> float:
    """Peso de `jaw` (0..1) para la superficie externa de la cabeza."""
    y_com = A.CABEZA["mouth_corner_y"]   # -2.195
    y_piv = A.CABEZA["jaw_pivot"].y      # -2.140
    if p.y > y_piv + 0.055:
        return 0.0
    if p.y < y_com:
        z_c = A.labio_z(p)
        ancho = 0.004  # corte muy neto en la ranura labial!
    else:
        t = max(0.0, min(1.0, (p.y - y_com) / max(1e-5, y_piv - y_com)))
        z_com = A.labio_z(Vector((p.x, y_com, 0.0)))
        z_c = z_com + (A.CABEZA["jaw_pivot"].z - z_com) * t
        ancho = 0.004 + 0.024 * t
    f_z = max(0.0, min(1.0, 0.5 + (z_c - p.z) / ancho))
    f_y = max(0.0, min(1.0, (y_piv + 0.045 - p.y) / 0.065))
    return f_z * f_y


def _pesar_por_cadena(p: Vector, nombres: list[str], seg: dict, sigma: float) -> dict:
    """Pesos suaves sobre los 3 huesos más cercanos de una cadena."""
    cands = []
    for n in nombres:
        a, b = seg[n]
        d, _ = _dist_seg(p, a, b)
        cands.append((d, n))
    cands.sort(key=lambda t: t[0])
    d_min = cands[0][0]
    pesos = {}
    tot = 0.0
    for d, n in cands[:3]:
        w = math.exp(-((d - d_min) ** 2) / (2.0 * sigma * sigma))
        if w > 0.005:
            pesos[n] = w
            tot += w
    if tot > 1e-8:
        for n in pesos:
            pesos[n] /= tot
    return pesos


def _leer_attr_float(mesh, nombre: str, defecto: float = 0.0) -> list[float]:
    """Copia un atributo FLOAT de vértice a una lista Python antes de mutar vertex_groups/shape_keys.

    En Blender 5.x, añadir vértices a vertex_groups puede reasignar CustomData e invalidar
    referencias previas a `mesh.attributes[nombre]`.
    """
    n = len(mesh.vertices)
    attr = mesh.attributes.get(nombre)
    if attr is None or len(attr.data) != n:
        return [defecto] * n
    vals = [0.0] * n
    attr.data.foreach_get("value", vals)
    return vals


def _asignar_pesos_cuerpo(cuerpo: bpy.types.Object, arm_obj: bpy.types.Object):
    mesh = cuerpo.data
    # Leer TODOS los atributos a memoria Python ANTES de tocar vertex_groups
    parte_vals = _leer_attr_float(mesh, "parte", 0.0)
    dedo_vals = _leer_attr_float(mesh, "dedo", -1.0)
    boca_vals = _leer_attr_float(mesh, "boca_parte", 0.0)
    coords = [v.co.copy() for v in mesh.vertices]

    cuerpo.vertex_groups.clear()
    db = arm_obj.data.bones
    vgroups = {b.name: cuerpo.vertex_groups.new(name=b.name) for b in db if b.use_deform}
    seg = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in db if b.use_deform}

    eje_huesos = (
        [f"tail_{i:02d}" for i in range(1, 16)]
        + [f"spine_{i:02d}" for i in range(1, 9)]
        + [f"neck_{i:02d}" for i in range(1, 8)]
        + ["head"]
    )

    for i, p in enumerate(coords):
        parte = parte_vals[i]
        dedo = int(round(dedo_vals[i]))
        boca = boca_vals[i]

        pesos = {}
        suf = ".L" if p.x >= 0.0 else ".R"

        # 1. Cavidad bucal explícita (paladar, piso bucal, garganta)
        if abs(boca) > 0.5:
            if boca > 1.5:  # garganta
                t_g = _suave(-1.90, -2.14, p.y)
                pesos = {"head": t_g, "neck_07": 1.0 - t_g}
            elif boca > 0.5:  # paladar superior
                pesos = {"head": 1.0}
            else:  # piso bucal inferior
                pesos = {"jaw": 1.0}

        # 2. Manito delantera (brazo + palma + 5 dedos individuales; doble chequeo p.y < 0.25)
        elif parte > 0.5 and p.y < 0.25:
            if 0 <= dedo < 5:
                d_nom = DEDOS_NOMBRES[dedo]
                cadena_d = [f"hand{suf}", f"arm_{d_nom}_01{suf}", f"arm_{d_nom}_02{suf}", f"arm_{d_nom}_03{suf}"]
                pesos = _pesar_por_cadena(p, cadena_d, seg, sigma=0.024)
            else:
                cadena_a = [f"clavicle{suf}", f"upper_arm{suf}", f"forearm{suf}", f"hand{suf}"]
                pesos = _pesar_por_cadena(p, cadena_a, seg, sigma=0.085)
                d_sh = (p - A.lado(A.BRAZO_L, 1 if p.x >= 0 else -1)["clavicle"]).length
                if d_sh < 0.14:
                    w_tr = 0.45 * (1.0 - d_sh / 0.14)
                    for k in pesos:
                        pesos[k] *= (1.0 - w_tr)
                    pesos["spine_07"] = pesos.get("spine_07", 0.0) + w_tr

        # 3. Pata trasera (pierna + pie + 5 dedos individuales; p.y >= 0.25)
        elif parte > 0.5 and p.y >= 0.25:
            if 0 <= dedo < 5:
                d_nom = DEDOS_NOMBRES[dedo]
                cadena_d = [f"foot{suf}", f"leg_{d_nom}_01{suf}", f"leg_{d_nom}_02{suf}", f"leg_{d_nom}_03{suf}"]
                pesos = _pesar_por_cadena(p, cadena_d, seg, sigma=0.022)
            else:
                cadena_l = [f"thigh{suf}", f"shin{suf}", f"foot{suf}"]
                pesos = _pesar_por_cadena(p, cadena_l, seg, sigma=0.085)
                d_hp = (p - A.lado(A.PIERNA_L, 1 if p.x >= 0 else -1)["hip"]).length
                if d_hp < 0.14:
                    w_tr = 0.45 * (1.0 - d_hp / 0.14)
                    for k in pesos:
                        pesos[k] *= (1.0 - w_tr)
                    pesos["spine_01"] = pesos.get("spine_01", 0.0) + w_tr

        # 4. Eje principal: cabeza, cuello, tronco y cola
        else:
            w_jaw = _peso_mandibula(p)
            if w_jaw > 0.99:
                pesos = {"jaw": 1.0}
            else:
                # El cráneo delante del occipucio (cuencas oculares, cejas, cuernos, hocico) es
                # hueso rígido 100 % en `head`: jamás debe heredar peso de `neck_07`, o al
                # activarse `neck_stretch` la cuenca ocular se infla y se despega del globo ocular.
                # Transición suave de 20 cm centrada en `occiput` (Y = -2.02: -1.92 -> -2.12).
                t_craneo = _suave(-1.92, -2.12, p.y)
                if t_craneo >= 0.999:
                    pesos = {"head": 1.0}
                else:
                    # Sigma más fino en cabeza/cola, más suave en tronco/cuello
                    sig = 0.095 if p.y < -1.95 else (0.165 if p.y < 1.55 else 0.135)
                    pesos = _pesar_por_cadena(p, eje_huesos, seg, sigma=sig)
                    if t_craneo > 0.001:
                        for k in list(pesos.keys()):
                            pesos[k] *= (1.0 - t_craneo)
                        pesos["head"] = pesos.get("head", 0.0) + t_craneo
                if w_jaw > 0.005:
                    for k in pesos:
                        pesos[k] *= (1.0 - w_jaw)
                    pesos["jaw"] = w_jaw
                # Aporte suave de `breathing` en costillas/pecho
                if -0.75 < p.y < 0.25 and p.z < 0.72:
                    w_br = 0.28 * _gauss(p.y, -0.25, 0.30) * _suave(0.72, 0.45, p.z)
                    if w_br > 0.01:
                        for k in pesos:
                            pesos[k] *= (1.0 - w_br)
                        pesos["breathing"] = w_br

        for h, w in pesos.items():
            if w > 0.001 and h in vgroups:
                vgroups[h].add([i], w, "REPLACE")


def _asignar_pesos_auxiliares(partes: dict, arm_obj: bpy.types.Object):
    db = arm_obj.data.bones
    seg = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in db if b.use_deform}

    # 1. Orejas
    orejas = partes["orejas"]
    orejas.vertex_groups.clear()
    vg_ol = orejas.vertex_groups.new(name="ear.L")
    vg_or = orejas.vertex_groups.new(name="ear.R")
    vg_oh = orejas.vertex_groups.new(name="head")
    for i, v in enumerate(orejas.data.vertices):
        signo = 1 if v.co.x >= 0 else -1
        base = Vector((A.OREJA_L["base"].x * signo, A.OREJA_L["base"].y, A.OREJA_L["base"].z))
        t = _suave(0.0, 0.055, (v.co - base).length)
        (vg_ol if signo > 0 else vg_or).add([i], 0.25 + 0.75 * t, "REPLACE")
        if t < 0.99:
            vg_oh.add([i], 0.75 * (1.0 - t), "REPLACE")

    # 2. Bigotes largos articulados (5 segmentos por lado + raíz en head)
    big = partes["bigotes"]
    big.vertex_groups.clear()
    vg_b = {b.name: big.vertex_groups.new(name=b.name) for b in db
            if b.name == "head" or b.name.startswith("whisker_")}
    for i, v in enumerate(big.data.vertices):
        suf = ".L" if v.co.x >= 0 else ".R"
        cadena = [f"whisker_{k:02d}{suf}" for k in range(1, 6)]
        pesos = _pesar_por_cadena(v.co, cadena, seg, sigma=0.095)
        raiz = Vector((A.BIGOTE_L_PUNTOS[0].x * (1 if v.co.x >= 0 else -1),
                       A.BIGOTE_L_PUNTOS[0].y, A.BIGOTE_L_PUNTOS[0].z))
        d_r = (v.co - raiz).length
        if d_r < 0.06:
            wh = 0.65 * (1.0 - d_r / 0.06)
            for k in pesos:
                pesos[k] *= (1.0 - wh)
            pesos["head"] = wh
        for h, w in pesos.items():
            if w > 0.001:
                vg_b[h].add([i], w, "REPLACE")

    # 3. Espinas dorsales (heredan la vértebra más cercana)
    esp = partes["espinas"]
    esp.vertex_groups.clear()
    eje = [f"tail_{i:02d}" for i in range(1, 16)] + [f"spine_{i:02d}" for i in range(1, 9)] + [f"neck_{i:02d}" for i in range(1, 8)] + ["head"]
    vg_e = {n: esp.vertex_groups.new(name=n) for n in eje}
    for i, v in enumerate(esp.data.vertices):
        pesos = _pesar_por_cadena(v.co, eje, seg, sigma=0.11)
        for h, w in pesos.items():
            if w > 0.001:
                vg_e[h].add([i], w, "REPLACE")

    # 4. Lengua (4 segmentos)
    leng = partes["lengua"]
    leng.vertex_groups.clear()
    cad_t = [f"tongue_{i:02d}" for i in range(1, 5)]
    vg_t = {n: leng.vertex_groups.new(name=n) for n in cad_t}
    for i, v in enumerate(leng.data.vertices):
        pesos = _pesar_por_cadena(v.co, cad_t, seg, sigma=0.065)
        for h, w in pesos.items():
            if w > 0.001:
                vg_t[h].add([i], w, "REPLACE")

    # 5. 20 Garras (100 % rígidas en la 3ª falange de su dedo exacto!)
    garras = partes["garras"]
    lim_vals = _leer_attr_float(garras.data, "garra_lim", 0.0)
    ded_vals = _leer_attr_float(garras.data, "garra_dedo", 0.0)
    garras.vertex_groups.clear()
    mapa_lim = {0: ("arm", ".L"), 1: ("arm", ".R"), 2: ("leg", ".L"), 3: ("leg", ".R")}
    vg_g = {}
    for i in range(len(garras.data.vertices)):
        lim_i = int(round(lim_vals[i]))
        ded_i = int(round(ded_vals[i]))
        pref, suf = mapa_lim.get(lim_i, ("arm", ".L"))
        h_nom = f"{pref}_{DEDOS_NOMBRES[max(0, min(4, ded_i))]}_03{suf}"
        if h_nom not in vg_g:
            vg_g[h_nom] = garras.vertex_groups.new(name=h_nom)
        vg_g[h_nom].add([i], 1.0, "REPLACE")


# ================================================================================================
# SHAPE KEYS FACIALES Y CORPORALES + DRIVERS
# ================================================================================================
def _crear_shapekeys_y_drivers(cuerpo: bpy.types.Object, arm_obj: bpy.types.Object):
    """Crea shape keys de parpadeo real, cejas, rugido, dilatación nasal e inflado de garganta."""
    mesh = cuerpo.data
    parp_vals = _leer_attr_float(mesh, "parpado", 0.0)
    boca_vals = _leer_attr_float(mesh, "boca_parte", 0.0)
    if mesh.shape_keys:
        cuerpo.shape_key_clear()

    cuerpo.shape_key_add(name="Basis", from_mix=False)
    base_co = [v.co.copy() for v in mesh.vertices]

    def _nuevo_sk(nombre: str):
        sk = cuerpo.shape_key_add(name=nombre, from_mix=False)
        for i, p in enumerate(base_co):
            sk.data[i].co = p.copy()
        return sk

    ojo_r = A.OJO_L["radius"]
    yaw = math.radians(A.OJO_L["yaw_out_deg"])

    # 1. Parpadeo real (`blink.L` / `blink.R`), entrecerrar (`squint.L/R`) y ojos abiertos (`wide_eyes`)
    sk_wide = _nuevo_sk("wide_eyes")
    for suf, signo, p_blink, p_squint in ((".L", 1.0, "blink_L", "squint_L"),
                                          (".R", -1.0, "blink_R", "squint_R")):
        sk_bl = _nuevo_sk(f"blink{suf}")
        sk_sq = _nuevo_sk(f"squint{suf}")
        ojo_c = Vector((A.OJO_L["center"].x * signo, A.OJO_L["center"].y, A.OJO_L["center"].z))
        dir_m = Vector((signo * math.sin(yaw), -math.cos(yaw), -0.04)).normalized()
        up_o = Vector((0.0, 0.0, 1.0))
        lat_o = up_o.cross(dir_m).normalized()
        r_seguro = ojo_r * 1.50  # garantiza cierre 100 % hermético (incluso a medio parpadeo) tras Subsurf

        for i, p in enumerate(base_co):
            if p.x * signo < 0.03 or p.y > -2.14:
                continue
            rel = p - ojo_c
            d_o = rel.length
            if d_o > ojo_r * 2.70:
                continue
            pv = parp_vals[i]
            if abs(pv) > 2.5:  # es narina, no ojo
                continue
            u = rel.dot(lat_o)
            w = rel.dot(up_o)
            prof = rel.dot(dir_m)
            if prof < -ojo_r * 0.75:
                continue
            fall = 1.0 if abs(pv) > 0.5 else _suave(ojo_r * 2.55, ojo_r * 1.30, d_o)
            if fall <= 0.005:
                continue

            # Párpado superior e inferior envuelven la esfera del globo (sin encoger u ni atravesar córnea!)
            z_cierre = -ojo_r * 0.10 + (-0.016 if w >= -0.005 else 0.014)
            w_n = w + (z_cierre - w) * fall
            u_n = u * (1.0 + 0.04 * fall)
            rad2 = max(0.0, r_seguro * r_seguro - u_n * u_n - w_n * w_n)
            if rad2 > 0.0:
                prof_esf = math.sqrt(rad2)
                prof_n = max(prof + 0.018 * fall, prof + (prof_esf - prof) * min(1.0, fall * 2.4))
            else:
                prof_n = prof + 0.014 * fall
            sk_bl.data[i].co = ojo_c + lat_o * u_n + up_o * w_n + dir_m * prof_n

            # Squint: sube párpado inferior y baja ligeramente el superior
            if w < 0.0:
                p_sq = p + up_o * (0.017 * fall) + dir_m * (0.006 * fall)
            else:
                p_sq = p - up_o * (0.014 * fall) + dir_m * (0.005 * fall)
            sk_sq.data[i].co = p_sq

            # Wide eyes: abre el párpado superior e inferior hacia afuera
            if w >= 0.0:
                sk_wide.data[i].co = p + up_o * (0.014 * fall)
            else:
                sk_wide.data[i].co = p - up_o * (0.010 * fall)

        agregar_driver_prop(arm_obj, sk_bl, "value", p_blink)
        agregar_driver_prop(arm_obj, sk_sq, "value", p_squint)
    agregar_driver_prop(arm_obj, sk_wide, "value", "wide_eyes")

    # 2. Cejas fieras (`brow_angry`) y curiosas (`brow_curious`)
    sk_ang = _nuevo_sk("brow_angry")
    sk_cur = _nuevo_sk("brow_curious")
    for i, p in enumerate(base_co):
        if p.y > -2.08 or p.z < 1.66:
            continue
        w_b = _gauss(p.y, -2.285, 0.095) * _gauss(abs(p.x), 0.125, 0.075) * _suave(1.66, 1.74, p.z)
        if w_b > 0.01:
            # Fiero: baja la parte interna de la ceja hacia el entrecejo y la empuja adelante
            w_in = _suave(0.18, 0.05, abs(p.x))
            sk_ang.data[i].co = p + Vector((-0.010 * (1 if p.x >= 0 else -1) * w_b, -0.014 * w_b, -0.028 * w_b * (0.4 + 0.6 * w_in)))
            # Curioso: levanta los arcos superciliares
            sk_cur.data[i].co = p + Vector((0.0, 0.006 * w_b, 0.032 * w_b))
    agregar_driver_prop(arm_obj, sk_ang, "value", "brow_angry")
    agregar_driver_prop(arm_obj, sk_cur, "value", "brow_curious")

    # 3. Gruñido / Rugido (`snarl_roar`): retrae el labio superior y arruga el hocico mostrando colmillos!
    sk_sn = _nuevo_sk("snarl_roar")
    for i, p in enumerate(base_co):
        boca = boca_vals[i]
        if p.y > -2.20 or abs(boca) > 0.5:
            continue
        lz = A.labio_z(p)
        if p.z >= lz - 0.003:
            w_lip = _gauss(p.z, lz + 0.022, 0.036) * _suave(-2.22, -2.42, p.y) * _suave(0.015, 0.075, abs(p.x))
            if w_lip > 0.01:
                sx = 1.0 if p.x >= 0 else -1.0
                # Levanta el labio superior exponiendo los colmillos y ensancha ligeramente las comisuras
                sk_sn.data[i].co = p + Vector((sx * 0.014 * w_lip, 0.014 * w_lip, 0.034 * w_lip))
    agregar_driver_prop(arm_obj, sk_sn, "value", "snarl_roar")

    # 4. Dilatación de fosas nasales (`nostril_flare`): al inhalar o resoplar humo
    sk_nf = _nuevo_sk("nostril_flare")
    for i, p in enumerate(base_co):
        if p.y > -2.56:
            continue
        signo = 1.0 if p.x >= 0 else -1.0
        nar_c = Vector((A.NARINA_L["center"].x * signo, A.NARINA_L["center"].y, A.NARINA_L["center"].z))
        rel = p - nar_c
        d = rel.length
        if 0.012 < d < 0.088:
            w = _gauss(d, 0.044, 0.020)
            sk_nf.data[i].co = p + rel.normalized() * (0.016 * w) + Vector((0.0, 0.0, 0.008 * w))
    agregar_driver_prop(arm_obj, sk_nf, "value", "nostril_flare")

    # 5. Inflado de garganta (`throat_inflate`): saco gular hinchándose al cargar la llamarada!
    sk_th = _nuevo_sk("throat_inflate")
    for i, p in enumerate(base_co):
        if -2.18 < p.y < -1.15 and p.z < 1.56:
            w = _gauss(p.y, -1.78, 0.28) * _suave(1.52, 1.28, p.z)
            if w > 0.01:
                sx = 1.0 if p.x >= 0 else -1.0
                sk_th.data[i].co = p + Vector((sx * 0.048 * w * _suave(0.0, 0.14, abs(p.x)), -0.022 * w, -0.068 * w))
    agregar_driver_prop(arm_obj, sk_th, "value", "throat_inflate")


def aplicar_pesos_y_shapekeys(partes: dict, arm_obj: bpy.types.Object):
    """Asigna pesos a todas las mallas deformables y construye los shape keys con drivers."""
    _asignar_pesos_cuerpo(partes["cuerpo"], arm_obj)
    _asignar_pesos_auxiliares(partes, arm_obj)
    _crear_shapekeys_y_drivers(partes["cuerpo"], arm_obj)
