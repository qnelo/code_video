"""Pesos de vértices anatómicos suavizados y Shape Keys faciales/morfológicos (Iteración 2).

Ajustado a la malla base refinada (~5 000 quads tras subdivisión nivel 1 horneada):
- Transiciones articulares más sedosas en escápulas, hombros, codos, carpos, caderas,
  corvejones, dedos y caída de la cola (sin pellizcos ni estiramientos bruscos).
- Aislamiento anatómico estricto entre orejas/cráneo, mandíbula/hocico y lados L/R.
- Parpadeo (`blink.L/.R`) con cierre 100 % limpio despejando la córnea.
"""
import math
import bpy
from mathutils import Vector

from . import anatomia as A
from .malla import LABIO_COMISURA_Y, labio_z
from .rig import _agregar_driver_prop


def _dist_segmento(p: Vector, a: Vector, b: Vector) -> tuple[float, float]:
    ab = b - a
    l2 = ab.length_squared
    if l2 < 1e-10:
        return (p - a).length, 0.0
    t = max(0.0, min(1.0, (p - a).dot(ab) / l2))
    proj = a + ab * t
    return (p - proj).length, t


def _peso_mandibula(q: Vector) -> float:
    """Peso de la mandíbula (0..1) para un punto en el espacio v1.

    Sigue a la mandíbula todo lo que queda bajo la línea del labio, que corre por el costado hasta la
    comisura bajo el ojo (corte neto en la ranura); entre la comisura y la articulación queda una
    transición corta. Detrás de la articulación ya no hay mandíbula.
    """
    if q.y < LABIO_COMISURA_Y:
        z_c, ancho = labio_z(q), 0.0025
    else:
        t = min(1.0, (q.y - LABIO_COMISURA_Y) / (-0.220 - LABIO_COMISURA_Y))
        z_com = labio_z(Vector((q.x, LABIO_COMISURA_Y, 0.0)))
        z_c, ancho = z_com + (0.2870 - z_com) * t, 0.0025 + 0.0060 * t
    f_z = min(1.0, max(0.0, 0.5 + (z_c - q.z) / ancho))
    f_y = min(1.0, max(0.0, (-0.214 - q.y) / 0.016))
    return f_z * f_y


def _sumar_normalizado(destino: dict, pesos: dict, factor: float):
    """Suma `pesos` normalizados a 1 y escalados por `factor` en `destino`."""
    total = sum(pesos.values())
    if total > 1e-8:
        for h, w in pesos.items():
            destino[h] = destino.get(h, 0.0) + factor * w / total


def _asignar_pesos_cuerpo(cuerpo: bpy.types.Object, arm_obj: bpy.types.Object):
    """Asigna pesos anatómicos suaves y limpios a `Gato_Cuerpo` (~5 000 vértices)."""
    cuerpo.vertex_groups.clear()
    db = arm_obj.data.bones
    deform_bones = [b for b in db if b.use_deform]
    vgroups = {b.name: cuerpo.vertex_groups.new(name=b.name) for b in deform_bones}
    seg = {b.name: (b.head_local.copy(), b.tail_local.copy()) for b in deform_bones}

    huesos_columna = ["pelvis", "spine_lumbar_1", "spine_lumbar_2",
                      "spine_thoracic_1", "spine_thoracic_2", "spine_chest"]
    huesos_cuello = ["neck_1", "neck_2", "neck_3"]
    huesos_cola = [f"tail_{i:02d}" for i in range(1, len(A.COLA_PUNTOS))]
    huesos_oreja = {
        1:  ["ear_base.L", "ear_mid.L", "ear_tip.L"],
        -1: ["ear_base.R", "ear_mid.R", "ear_tip.R"],
    }
    huesos_del = {
        1:  ["scapula.L", "humerus.L", "forearm.L", "carpus.L", "paw_front.L"],
        -1: ["scapula.R", "humerus.R", "forearm.R", "carpus.R", "paw_front.R"],
    }
    huesos_tras = {
        1:  ["thigh.L", "shin.L", "hock.L", "paw_back.L"],
        -1: ["thigh.R", "shin.R", "hock.R", "paw_back.R"],
    }

    # Sigmas calibrados para transiciones suaves en articulaciones sin perder firmeza ósea
    def sigma_hueso(nombre: str) -> float:
        if nombre.startswith("tail_"):
            return 0.028  # mayor solapamiento suave a lo largo de la cola -> curvas sin quiebres
        if nombre.startswith("ear_"):
            return 0.017
        if nombre == "jaw":
            return 0.016
        if nombre == "head":
            return 0.036
        if nombre.startswith("neck_"):
            return 0.032
        if nombre.startswith(("paw_", "carpus", "hock")):
            return 0.024
        if nombre.startswith(("forearm", "shin")):
            return 0.029
        if nombre.startswith(("humerus", "thigh", "scapula")):
            return 0.038
        return 0.048  # columna y pelvis más fluidas en arco/salto/estiramiento

    # Pertenencia a los tubos de las patas (marcada al construir la malla, interpolada por la
    # subdivisión): decide qué es pata y qué es tronco, sin umbrales de altura
    attrs = cuerpo.data.attributes
    pata_del = [d.value for d in attrs["pata_del"].data]
    pata_tras = [d.value for d in attrs["pata_tras"].data]
    labio = [d.value for d in attrs["labio"].data]  # +1 arriba / -1 abajo de la boca (malla.py)
    mandibula = [d.value for d in attrs["mandibula"].data]  # piel de la mandíbula, por topología

    for v in cuerpo.data.vertices:
        p = v.co
        q = A.ref(p)  # las regiones están escritas en el espacio v1
        en_pata = max(pata_del[v.index], pata_tras[v.index])
        pesos = {}

        # A) Cola (detrás del sacro)
        # (z > 0.13 deja fuera el talón, que con el corvejón real queda detrás de y = 0.155)
        en_cola = q.y > 0.155 and abs(q.x) < 0.038 and 0.13 < q.z < 0.275
        if en_cola:
            candidatos = huesos_cola + ["pelvis"]
            for h in candidatos:
                d, _ = _dist_segmento(p, *seg[h])
                s = sigma_hueso(h)
                w = math.exp(-0.5 * (d / s) ** 2)
                if h == "pelvis":
                    w *= max(0.0, min(1.0, (0.200 - q.y) / 0.045))
                if w > 0.004:
                    pesos[h] = w

        # B) Orejas (encima del cráneo lateral)
        elif q.z > 0.338 and abs(q.x) > 0.012 and -0.250 < q.y < -0.192:
            signo = 1 if q.x >= 0 else -1
            candidatos = huesos_oreja[signo] + ["head"]
            for h in candidatos:
                d, _ = _dist_segmento(p, *seg[h])
                s = sigma_hueso(h)
                w = math.exp(-0.5 * (d / s) ** 2)
                if h == "head":
                    w *= max(0.0, min(1.0, (0.356 - q.z) / 0.018))
                if w > 0.004:
                    pesos[h] = w

        # C) Cabeza y mandíbula
        elif q.y < -0.196 and q.z > 0.252:
            w_jaw = _peso_mandibula(q)
            delante = q.y < LABIO_COMISURA_Y - 0.002
            if labio[v.index] > 0.5:      # lado de arriba de la ranura y paladar: cabeza
                w_jaw = 0.0
            elif labio[v.index] < -0.5 or mandibula[v.index] > 0.5:  # labio inferior y mandíbula
                w_jaw = min(1.0, max(0.0, (-0.214 - q.y) / 0.016))
            elif delante:                 # delante de la comisura, lo que no es mandíbula es cabeza
                w_jaw = 0.0
            pesos["head"] = 1.0 - w_jaw
            if w_jaw > 0.0:
                pesos["jaw"] = w_jaw
            if q.y > -0.225:
                f_n = max(0.0, min(1.0, (q.y + 0.225) / 0.029))
                pesos["neck_3"] = f_n * 0.78
                pesos["neck_2"] = f_n * 0.22

        # D/E) Patas y tronco, mezclados según la marca de pata (0 = tronco, 1 = tubo de la pata):
        # en la unión la piel sigue a la pata y al tronco a la vez, sin aristas que se estiren
        else:
            signo = 1 if q.x >= 0 else -1
            t_pata = min(1.0, max(0.0, (en_pata - 0.25) / 0.75))
            if t_pata > 0.0:
                es_del = pata_del[v.index] > pata_tras[v.index]
                p_pata = {}
                for h in (huesos_del if es_del else huesos_tras)[signo]:
                    d, _ = _dist_segmento(p, *seg[h])
                    w = math.exp(-0.5 * (d / sigma_hueso(h)) ** 2)
                    if w > 0.002:
                        p_pata[h] = w
                _sumar_normalizado(pesos, p_pata, t_pata)
            if t_pata < 1.0:
                candidatos = list(huesos_columna) + list(huesos_cuello) + ["head"]
                # El tronco solo sigue a la escápula, el húmero y el muslo, y menos hacia la línea
                # media del vientre: rodilla y codo quedan a centímetros del vientre pero esa piel
                # no los sigue (si no, se estira al mover las patas)
                f_lat = min(1.0, max(0.0, (abs(q.x) - 0.012) / 0.025))
                # Rampas en Y (no cortes): el húmero pesa delante de la mitad del cuerpo, el muslo detrás
                f_del = min(1.0, max(0.0, (0.010 - q.y) / 0.040))
                f_tras = min(1.0, max(0.0, (q.y - 0.000) / 0.050))
                if f_lat > 0.0:
                    if f_del > 0.0:
                        candidatos.extend(huesos_del[signo][:2])  # scapula, humerus
                    if f_tras > 0.0:
                        candidatos.append(huesos_tras[signo][0])  # thigh
                p_tronco = {}
                for h in candidatos:
                    d, _ = _dist_segmento(p, *seg[h])
                    w = math.exp(-0.5 * (d / sigma_hueso(h)) ** 2)
                    if h.startswith(("humerus", "thigh")):
                        w *= f_lat * (f_del if h.startswith("humerus") else f_tras)
                    elif h.startswith("scapula"):
                        w *= f_del
                    # Atenuación gradual en lomo superior para mantener columna estable
                    if h.startswith(("humerus", "thigh")) and q.z > 0.228:
                        w *= max(0.0, min(1.0, (0.256 - q.z) / 0.028))
                    if h.startswith("scapula") and q.z > 0.172 and -0.158 < q.y < -0.060:
                        w *= 1.30
                    if w > 0.004:
                        p_tronco[h] = w
                _sumar_normalizado(pesos, p_tronco, 1.0 - t_pata)

        # Bajo la mandíbula (garganta): la piel entre las ramas mandibulares la sigue y se funde con el
        # cuello hacia abajo; si no, al abrir la boca la mandíbula atraviesa la garganta
        if q.y < -0.205 and 0.226 < q.z <= 0.252:
            base_g = min(1.0, max(0.0, (-0.214 - q.y) / 0.016)) if mandibula[v.index] > 0.5 else _peso_mandibula(q)
            w_g = base_g * min(1.0, max(0.0, (q.z - 0.230) / 0.020))
            if w_g > 0.0:
                for h in pesos:
                    pesos[h] *= 1.0 - w_g
                pesos["jaw"] = pesos.get("jaw", 0.0) + w_g

        # Peso suave de respiración en costillas bajas
        if -0.115 < q.y < -0.010 and 0.130 < q.z < 0.215:
            d_br, _ = _dist_segmento(p, *seg["breathing"])
            w_br = 0.22 * math.exp(-0.5 * (d_br / 0.044) ** 2)
            if w_br > 0.02:
                pesos["breathing"] = w_br

        if not pesos:  # respaldo: el hueso que deforma más cercano
            pesos[min(seg, key=lambda h: _dist_segmento(p, *seg[h])[0])] = 1.0
        top = sorted(pesos.items(), key=lambda kv: kv[1], reverse=True)[:4]
        suma = sum(w for _, w in top)
        if suma > 1e-8:
            for h, w in top:
                vgroups[h].add([v.index], w / suma, "REPLACE")


def _asignar_pesos_lengua(lengua: bpy.types.Object, arm_obj: bpy.types.Object):
    lengua.vertex_groups.clear()
    vg1 = lengua.vertex_groups.new(name="tongue_1")
    vg2 = lengua.vertex_groups.new(name="tongue_2")
    y0 = A.CUELLO_CABEZA["tongue_root"].y
    y1 = A.CUELLO_CABEZA["tongue_tip"].y
    for v in lengua.data.vertices:
        t = max(0.0, min(1.0, (v.co.y - y0) / (y1 - y0)))
        vg1.add([v.index], 1.0 - t, "REPLACE")
        vg2.add([v.index], t, "REPLACE")


def _crear_shape_keys(cuerpo: bpy.types.Object, arm_obj: bpy.types.Object):
    """Crea Shape Keys geométricos reales de párpados, expresiones y morfología."""
    cuerpo.shape_key_clear()
    cuerpo.shape_key_add(name="Basis", from_mix=False)
    coords_base = [v.co.copy() for v in cuerpo.data.vertices]

    def nuevo_sk(nombre: str):
        sk = cuerpo.shape_key_add(name=nombre, from_mix=False)
        for i, c in enumerate(coords_base):
            sk.data[i].co = c.copy()
        return sk

    ojo_r = A.OJO_L["radius"]
    yaw_rad = math.radians(A.OJO_L["yaw_out_deg"])
    pitch_rad = math.radians(A.OJO_L["pitch_deg"])

    def aplicar_parpado(sk, signo: int, modo: str):
        ojo_c = A.OJO_L["center"].copy()
        ojo_c.x *= signo
        eje_ojo = Vector((signo * math.sin(yaw_rad), -math.cos(yaw_rad), math.sin(pitch_rad))).normalized()
        eje_up = Vector((0.0, 0.0, 1.0))
        eje_lat = eje_ojo.cross(eje_up).normalized()
        if eje_lat.x * signo < 0:
            eje_lat = -eje_lat
        eje_up = eje_lat.cross(eje_ojo).normalized()
        if eje_up.z < 0:
            eje_up = -eje_up

        for i, p in enumerate(coords_base):
            if p.x * signo < 0.002:
                continue
            d = p - ojo_c
            dist = d.length
            fwd = d.dot(eje_ojo)
            if dist > ojo_r + 0.0105 or fwd < 0.001:
                continue
            lat = d.dot(eje_lat)
            up = d.dot(eje_up)
            # Línea de cierre almendrada con ángulo felino
            linea_z = -0.0010 + 0.16 * lat
            w_rad = max(0.0, min(1.0, (ojo_r + 0.0098 - dist) / 0.0048))
            w_lat = max(0.0, 1.0 - (lat / 0.0145) ** 2)
            w = w_rad * (0.50 + 0.50 * w_lat)
            if w <= 0.001:
                continue

            if modo == "blink":
                # Cierre 100 % hermético (sobrepasa 0.6 mm para absorber el redondeo del Subsurf vivo)
                if up > linea_z:
                    nuevo_up = up + (linea_z - 0.0008 - up) * min(1.0, 1.35 * w)
                else:
                    nuevo_up = up + (linea_z + 0.0006 - up) * min(1.0, 1.25 * w)
            elif modo == "squint":
                if up > linea_z:
                    nuevo_up = up + (linea_z - up) * (0.52 * w)
                else:
                    nuevo_up = up + (linea_z - up) * (0.38 * w)
            elif modo == "wide":
                if up > linea_z:
                    nuevo_up = up + 0.0028 * w
                else:
                    nuevo_up = up - 0.0014 * w
            elif modo == "tuerta":
                # Cuenca sin globo ocular: párpados cerrados sobre una depresión suave/plana (sin bulto!)
                nuevo_up = up + (linea_z - up) * min(1.0, 1.40 * w)
            else:
                continue

            target_dir = (eje_ojo * max(0.002, fwd) + eje_lat * lat + eje_up * nuevo_up).normalized()
            if modo == "tuerta":
                centro_w = max(0.0, 1.0 - (lat / 0.0130) ** 2) * w_rad
                radio_plano = ojo_r - 0.0018
                radio_objetivo = dist + (radio_plano - dist) * min(1.0, 0.92 * centro_w)
            elif modo == "blink":
                radio_objetivo = max(dist, ojo_r + 0.0030)
            else:
                radio_objetivo = max(dist, ojo_r + 0.0024)
            sk.data[i].co = ojo_c + target_dir * radio_objetivo

    for nom, sgn, mod in [
        ("blink.L",  1, "blink"),  ("blink.R",  -1, "blink"),
        ("squint.L", 1, "squint"), ("squint.R", -1, "squint"),
        ("tuerta.L", 1, "tuerta"), ("tuerta.R", -1, "tuerta"),
    ]:
        aplicar_parpado(nuevo_sk(nom), sgn, mod)

    sk_wide_l = nuevo_sk("wide_eyes.L")
    aplicar_parpado(sk_wide_l, 1, "wide")
    sk_wide_r = nuevo_sk("wide_eyes.R")
    aplicar_parpado(sk_wide_r, -1, "wide")

    # Bufido (`snarl_hiss`)
    coords_v1 = [A.ref(c) for c in coords_base]  # regiones del espacio v1
    # Dentro de la boca solo se mueve el labio interior: la encía queda con los dientes
    prof = [d.value for d in cuerpo.data.attributes["boca_prof"].data]
    labio = [d.value for d in cuerpo.data.attributes["labio"].data]
    mandibula = [d.value for d in cuerpo.data.attributes["mandibula"].data]
    sk_snarl = nuevo_sk("snarl_hiss")
    for i, p in enumerate(coords_v1):
        if prof[i] > 0.3:
            continue
        if p.y < -0.250 and 0.277 < p.z < 0.308 and abs(p.x) < 0.025:
            dx = (abs(p.x) - 0.009) / 0.010
            dy = (p.y + 0.274) / 0.011
            dz = (p.z - 0.285) / 0.008
            w = math.exp(-0.5 * (dx * dx + dy * dy + dz * dz))
            if w > 0.02:
                sk_snarl.data[i].co += Vector((math.copysign(0.0020 * w, p.x) if abs(p.x) > 1e-4 else 0.0,
                                               0.0024 * w,
                                               0.0040 * w))
            d_br = ((p.x / 0.009) ** 2 + ((p.y + 0.268) / 0.008) ** 2 + ((p.z - 0.300) / 0.007) ** 2)
            w_br = math.exp(-0.5 * d_br)
            if w_br > 0.02:
                sk_snarl.data[i].co += Vector((0.0, 0.0016 * w_br, 0.0014 * w_br))

    # Labios al abrir la boca: el superior se retrae hasta 3 mm (más sobre los caninos que en la línea
    # media) y deja ver encía y caninos; el inferior baja 1,2 mm. Lo maneja el giro de la mandíbula.
    sk_abre = nuevo_sk("labio_abre")
    for i, q in enumerate(coords_v1):
        if prof[i] > 0.2 or q.y > LABIO_COMISURA_Y or q.z < 0.262:
            continue
        dz = q.z - labio_z(q)
        w_y = min(1.0, (LABIO_COMISURA_Y - q.y) / 0.008)
        ax = abs(q.x)
        abajo = labio[i] < -0.5 or mandibula[i] > 0.5  # lado por topología, no por altura
        if not abajo:
            w = max(0.0, 1.0 - max(0.0, dz) / 0.007) * w_y * (0.45 + 0.55 * min(1.0, ax / 0.006))
            sk_abre.data[i].co.z += 0.0030 * w
        else:
            w = max(0.0, 1.0 - max(0.0, -dz) / 0.004) * w_y
            sk_abre.data[i].co.z -= 0.0012 * w

    # Almohadillas de bigotes adelante / atrás
    sk_wfwd = nuevo_sk("whiskers_forward")
    sk_wbck = nuevo_sk("whiskers_back")
    for i, p in enumerate(coords_v1):
        if p.y < -0.258 and 0.276 < p.z < 0.295 and abs(p.x) < 0.022:
            d2 = ((abs(p.x) - 0.010) / 0.009) ** 2 + ((p.y + 0.274) / 0.009) ** 2 + ((p.z - 0.285) / 0.007) ** 2
            w = math.exp(-0.5 * d2)
            if w > 0.02:
                sx = math.copysign(1.0, p.x) if abs(p.x) > 1e-4 else 0.0
                sk_wfwd.data[i].co += Vector((sx * 0.0012 * w, -0.0034 * w, 0.0))
                sk_wbck.data[i].co += Vector((-sx * 0.0015 * w, 0.0028 * w, -0.0007 * w))

    # Morfología genérica: contextura robusta / esbelta
    sk_rob = nuevo_sk("contextura_robusta")
    sk_esb = nuevo_sk("contextura_esbelta")
    for i, p in enumerate(coords_v1):
        if -0.170 < p.y < 0.155 and p.z > 0.125:
            w_y = math.exp(-0.5 * ((p.y + 0.01) / 0.12) ** 2)
            w_z = max(0.0, min(1.0, (p.z - 0.125) / 0.045))
            w = w_y * w_z
            dx, dz = p.x, p.z - 0.203
            sk_rob.data[i].co += Vector((dx * 0.22 * w, 0.0, (dz * 0.15 - 0.009) * w))
            sk_esb.data[i].co -= Vector((dx * 0.15 * w, 0.0, (dz * 0.09 - 0.004) * w))
        elif p.y < -0.210 and 0.275 < p.z < 0.325 and abs(p.x) > 0.022:
            d2 = ((abs(p.x) - 0.036) / 0.015) ** 2 + ((p.y + 0.238) / 0.020) ** 2 + ((p.z - 0.298) / 0.016) ** 2
            w = math.exp(-0.5 * d2)
            sx = math.copysign(1.0, p.x)
            sk_rob.data[i].co += Vector((sx * 0.0045 * w, 0.0, -0.0012 * w))
            sk_esb.data[i].co -= Vector((sx * 0.0035 * w, 0.0, 0.0))

    kb = cuerpo.data.shape_keys.key_blocks
    # labio_abre sigue el giro de la mandíbula (0 cerrada, 1 a ~40°)
    fc = kb["labio_abre"].driver_add("value")
    var = fc.driver.variables.new()
    var.name, var.type = "r", "TRANSFORMS"
    var.targets[0].id = arm_obj
    var.targets[0].bone_target = "jaw"
    var.targets[0].transform_type = "ROT_X"
    var.targets[0].rotation_mode = "XYZ"
    var.targets[0].transform_space = "LOCAL_SPACE"
    fc.driver.expression = "min(1.0, abs(r) / 0.70)"

    def _driver_wide_sin_tuerta(destino, prop_tuerta: str):
        fc_w = destino.driver_add("value")
        drv = fc_w.driver
        drv.type = "SCRIPTED"
        drv.expression = "w * (1.0 - t)"
        vw = drv.variables.new()
        vw.name, vw.type = "w", "SINGLE_PROP"
        vw.targets[0].id_type = "OBJECT"
        vw.targets[0].id = arm_obj
        vw.targets[0].data_path = '["wide_eyes"]'
        vt = drv.variables.new()
        vt.name, vt.type = "t", "SINGLE_PROP"
        vt.targets[0].id_type = "OBJECT"
        vt.targets[0].id = arm_obj
        vt.targets[0].data_path = f'["{prop_tuerta}"]'

    _agregar_driver_prop(arm_obj, kb["blink.L"], "value", "blink_L")
    _agregar_driver_prop(arm_obj, kb["blink.R"], "value", "blink_R")
    _agregar_driver_prop(arm_obj, kb["squint.L"], "value", "squint_L")
    _agregar_driver_prop(arm_obj, kb["squint.R"], "value", "squint_R")
    _driver_wide_sin_tuerta(kb["wide_eyes.L"], "tuerta_L")
    _driver_wide_sin_tuerta(kb["wide_eyes.R"], "tuerta_R")
    _agregar_driver_prop(arm_obj, kb["tuerta.L"], "value", "tuerta_L")
    _agregar_driver_prop(arm_obj, kb["tuerta.R"], "value", "tuerta_R")
    _agregar_driver_prop(arm_obj, kb["snarl_hiss"], "value", "snarl_hiss")
    _agregar_driver_prop(arm_obj, kb["whiskers_forward"], "value", "whiskers_mood", expr="max(0.0, v)")
    _agregar_driver_prop(arm_obj, kb["whiskers_back"], "value", "whiskers_mood", expr="max(0.0, -v)")
    _agregar_driver_prop(arm_obj, kb["contextura_robusta"], "value", "contextura", expr="max(0.0, v)")
    _agregar_driver_prop(arm_obj, kb["contextura_esbelta"], "value", "contextura", expr="max(0.0, -v)")


def aplicar_pesos_y_shapekeys(partes_malla: dict, arm_obj: bpy.types.Object):
    """Aplica pesos anatómicos suavizados y shape keys faciales/corporales."""
    _asignar_pesos_cuerpo(partes_malla["cuerpo"], arm_obj)
    _asignar_pesos_lengua(partes_malla["lengua"], arm_obj)
    _crear_shape_keys(partes_malla["cuerpo"], arm_obj)
    bpy.context.view_layer.update()
