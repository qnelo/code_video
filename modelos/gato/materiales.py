"""Materiales PBR procedurales y lookdev realista para el gato genérico (Blender 4.x / 5.x).

Iteración 2:
- Manto NEGRO con lectura volumétrica real: base carbón-espresso sutil, sheen sedoso de contorno
  y especular suave controlado para distinguir músculos, orejas, patas y cola sin volverse mancha.
- Manto ATIGRADO con línea dorsal oscura, rayas orgánicas alineadas al cuerpo, marcas suaves en la
  frente y transición suave `SMOOTHERSTEP` hacia vientre/pecho/patas crema.
- Manto SIAMÉS (*point*) con degradado térmico suave (`SMOOTHERSTEP` + ruptura orgánica de ruido)
  alineado a máscara facial, orejas, patas y cola.
- Delineado ocular felino (`Delineado_Ojo`, slot 5) para enmarcar los ojos con profundidad real.
- Bigotes translúcidos perlados mucho más delicados y naturales.
"""
import bpy

from . import anatomia as A
from .rig import _agregar_driver_prop

PRESETS = {
    "ATIGRADO_NARANJA": {
        "patron": "atigrado",
        "oscuro": (0.24, 0.080, 0.020),
        "claro":  (0.64, 0.31,  0.10),
        "acento": (0.85, 0.74,  0.58),
        "iris":   (0.36, 0.56,  0.15),
        "trufa":  (0.56, 0.26,  0.24),
        "almohadillas": (0.38, 0.19, 0.19),
        "bigotes": (0.88, 0.85, 0.80),
        "delineado": (0.045, 0.025, 0.015),
        "specular": 0.10,
        "roughness": 0.54,
        "sheen_weight": 0.42,
        "sheen_tint": (0.95, 0.72, 0.45),
        "tuerta": None,
    },
    "NEGRA": {
        "patron": "liso",
        # Negro azabache con micro-variación espresso-carbón + sheen sedoso para leer músculos y volumen!
        "oscuro": (0.008, 0.0075, 0.0085),
        "claro":  (0.032, 0.029,  0.031),
        "acento": (0.020, 0.018,  0.020),
        "iris":   (0.70, 0.44,   0.04),
        "trufa":  (0.018, 0.017, 0.018),
        "almohadillas": (0.022, 0.020, 0.021),
        "bigotes": (0.14, 0.135, 0.14),
        "delineado": (0.006, 0.006, 0.007),
        "specular": 0.18,
        "roughness": 0.46,
        "sheen_weight": 0.60,
        "sheen_tint": (0.34, 0.33, 0.38),  # contorno sedoso sutil que revela orejas, lomo y patas!
        "coat_weight": 0.06,
        "tuerta": None,
    },
    "CAFE": {
        # Torbie real (atigrada café-negro quebrada + moteado carey cobre/canela + vientre crema moteado)
        "patron": "torbie",
        "oscuro": (0.013, 0.010, 0.007),      # rayas, jaspeado, talón trasero y punta de cola espresso-negro
        "claro":  (0.24,  0.175, 0.110),      # base agoutí café-dorado cálido y rico (no arena pálida)
        "calido": (0.45,  0.190, 0.048),      # parches carey cobre/óxido naturales (lomo, flancos, puente)
        "calido_claro": (0.60, 0.35, 0.15),   # durazno/jengibre cálido (dedos traseros izq., ceja izq.)
        "acento": (0.80,  0.75,  0.67),       # hocico (:3), mentón y borde ocular crema-blanco limpio
        "vientre": (0.56, 0.42,  0.27),       # vientre e interior de muslos crema-durazno suave
        "iris":   (0.40,  0.58,  0.24),       # verde salvia / chartreuse claro luminoso
        "trufa":  (0.34,  0.135, 0.100),      # terracota / ladrillo oscuro apagado (adulta)
        "trufa_borde": (0.014, 0.010, 0.009), # borde inferior y fosas nasales negros marcados
        "oreja_in": (0.27, 0.17, 0.155),      # interior de oreja rosado-taupe cálido natural (sin pegatina rosa)
        "almohadillas": (0.028, 0.020, 0.018),
        "almohadillas_rosa": (0.52, 0.28, 0.29),  # almohadillas moteadas negro + rosado (típico torbie)
        "bigotes": (0.94, 0.93, 0.90),        # bigotes blancos finos
        "delineado": (0.004, 0.003, 0.003),   # delineado negro nítido alrededor del ojo izquierdo
        "specular": 0.13,
        "roughness": 0.50,
        "sheen_weight": 0.48,
        "sheen_tint": (0.72, 0.56, 0.38),
        "agouti": True,
        "tuerta": "R",                        # ojo derecho cerrado/ausente
    },
    "TUXEDO": {
        "patron": "bicolor",
        "oscuro": (0.009, 0.009, 0.010),
        "claro":  (0.032, 0.030, 0.034),
        "acento": (0.84,  0.83,  0.80),
        "iris":   (0.28,  0.58,  0.16),
        "trufa":  (0.04,  0.035, 0.035),
        "almohadillas": (0.34, 0.22, 0.22),
        "bigotes": (0.90, 0.89, 0.86),
        "delineado": (0.008, 0.008, 0.009),
        "specular": 0.16,
        "roughness": 0.48,
        "sheen_weight": 0.52,
        "sheen_tint": (0.36, 0.36, 0.40),
        "tuerta": None,
    },
    "SIAMES": {
        "patron": "siames",
        "oscuro": (0.052, 0.034, 0.023),
        "claro":  (0.76,  0.69,  0.58),
        "acento": (0.84,  0.78,  0.69),
        "iris":   (0.12,  0.46,  0.84),
        "trufa":  (0.05,  0.035, 0.028),
        "almohadillas": (0.07, 0.045, 0.035),
        "bigotes": (0.78, 0.72, 0.64),
        "delineado": (0.030, 0.020, 0.015),
        "specular": 0.12,
        "roughness": 0.50,
        "sheen_weight": 0.46,
        "sheen_tint": (0.90, 0.84, 0.74),
        "tuerta": None,
    },
    "GRIS_RUSO": {
        "patron": "liso",
        "oscuro": (0.075, 0.085, 0.105),
        "claro":  (0.20,  0.22,  0.25),
        "acento": (0.28,  0.30,  0.34),
        "iris":   (0.22,  0.62,  0.20),
        "trufa":  (0.07,  0.075, 0.085),
        "almohadillas": (0.14, 0.12, 0.13),
        "bigotes": (0.58, 0.59, 0.62),
        "delineado": (0.035, 0.040, 0.048),
        "specular": 0.16,
        "roughness": 0.46,
        "sheen_weight": 0.62,
        "sheen_tint": (0.55, 0.60, 0.68),
        "tuerta": None,
    },
}


def _nodo(nt, tipo, **kwargs):
    n = nt.nodes.new(tipo)
    for k, v in kwargs.items():
        if k in n.inputs:
            n.inputs[k].default_value = v
        else:
            setattr(n, k, v)
    return n


def _map_suave(nt, fmin, fmax, tmin, tmax):
    """MapRange con interpolación SMOOTHERSTEP para transiciones anatómicas orgánicas sin bordes duros."""
    m = _nodo(nt, "ShaderNodeMapRange", interpolation_type="SMOOTHERSTEP",
              **{"From Min": fmin, "From Max": fmax, "To Min": tmin, "To Max": tmax})
    return m


def _crear_color_manto_en_arbol(nt, cfg: dict):
    """Calcula el patrón del manto desde `coat_pos` con transiciones anatómicas suaves."""
    patron = cfg.get("patron", "atigrado")
    oscuro = (*cfg["oscuro"], 1.0)
    claro = (*cfg["claro"], 1.0)
    acento = (*cfg.get("acento", cfg["claro"]), 1.0)

    attr = _nodo(nt, "ShaderNodeAttribute", attribute_name="coat_pos")
    sep = _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(attr.outputs["Vector"], sep.inputs["Vector"])
    # Posición para las rayas: (x, franja, z). `franja` sigue el tronco, las patas y la cola
    attr_fr = _nodo(nt, "ShaderNodeAttribute", attribute_name="franja")
    pos_rayas = _nodo(nt, "ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], pos_rayas.inputs["X"])
    nt.links.new(attr_fr.outputs["Fac"], pos_rayas.inputs["Y"])
    nt.links.new(sep.outputs["Z"], pos_rayas.inputs["Z"])

    ruido_fino = _nodo(nt, "ShaderNodeTexNoise", Scale=42.0, Detail=6.0, Roughness=0.6)
    nt.links.new(attr.outputs["Vector"], ruido_fino.inputs["Vector"])
    ruido_suave = _nodo(nt, "ShaderNodeTexNoise", Scale=11.0, Detail=3.0, Roughness=0.5)
    nt.links.new(attr.outputs["Vector"], ruido_suave.inputs["Vector"])

    if patron == "liso":
        # Variación orgánica multicapa (evita superficie plana en manto negro o gris ruso)
        mix_l = _nodo(nt, "ShaderNodeMix", data_type="FLOAT", Factor=0.45)
        nt.links.new(ruido_suave.outputs["Fac"], mix_l.inputs["A"])
        nt.links.new(ruido_fino.outputs["Fac"], mix_l.inputs["B"])
        rampa = _nodo(nt, "ShaderNodeValToRGB")
        rampa.color_ramp.elements[0].color = oscuro
        rampa.color_ramp.elements[1].color = claro
        nt.links.new(mix_l.outputs["Result"], rampa.inputs["Fac"])
        return rampa.outputs["Color"]

    if patron == "atigrado":
        # 1. Rayas mackerel suaves alineadas al eje Y (costados y anillos de cola)
        mapping = _nodo(nt, "ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (1.5, 1.45, 0.75)
        nt.links.new(pos_rayas.outputs["Vector"], mapping.inputs["Vector"])
        onda = _nodo(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y",
                     wave_profile="SIN", Scale=4.4, Distortion=4.8, Detail=4.0, **{"Detail Scale": 1.8})
        nt.links.new(mapping.outputs["Vector"], onda.inputs["Vector"])

        # 2. Línea dorsal oscura a lo largo de la columna (rasgo tabby auténtico!)
        abs_x = _nodo(nt, "ShaderNodeMath", operation="ABSOLUTE")
        nt.links.new(sep.outputs["X"], abs_x.inputs[0])
        dorsal_x = _map_suave(nt, 0.008, 0.032, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], dorsal_x.inputs["Value"])
        dorsal_z = _map_suave(nt, 0.215, 0.258, 0.0, 0.82)
        nt.links.new(sep.outputs["Z"], dorsal_z.inputs["Value"])
        dorsal_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(dorsal_x.outputs["Result"], dorsal_m.inputs[0])
        nt.links.new(dorsal_z.outputs["Result"], dorsal_m.inputs[1])

        # Combinar rayas + moteado fino + oscurecimiento dorsal
        mix_ray = _nodo(nt, "ShaderNodeMix", data_type="FLOAT", Factor=0.26)
        nt.links.new(onda.outputs["Fac"], mix_ray.inputs["A"])
        nt.links.new(ruido_fino.outputs["Fac"], mix_ray.inputs["B"])

        # Empujar hacia 0 (oscuro) en la línea dorsal
        inv_d = _nodo(nt, "ShaderNodeMath", operation="SUBTRACT")
        inv_d.inputs[0].default_value = 1.0
        nt.links.new(dorsal_m.outputs["Value"], inv_d.inputs[1])
        ray_final = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(mix_ray.outputs["Result"], ray_final.inputs[0])
        nt.links.new(inv_d.outputs["Value"], ray_final.inputs[1])

        r_tabby = _nodo(nt, "ShaderNodeValToRGB")
        e = r_tabby.color_ramp.elements
        e[0].position, e[0].color = 0.18, oscuro
        e[1].position, e[1].color = 0.76, claro
        nt.links.new(ray_final.outputs["Value"], r_tabby.inputs["Fac"])

        # 3. Degradado suave crema en vientre central, pechera, barbilla/hocico y puntas de patas
        ventral_x = _map_suave(nt, 0.012, 0.038, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], ventral_x.inputs["Value"])
        z_inv = _map_suave(nt, 0.132, 0.200, 0.82, 0.0)
        nt.links.new(sep.outputs["Z"], z_inv.inputs["Value"])
        vientre_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(z_inv.outputs["Result"], vientre_m.inputs[0])
        nt.links.new(ventral_x.outputs["Result"], vientre_m.inputs[1])

        # Puntas de patas suaves (calcetines cortos)
        pata_m = _map_suave(nt, 0.012, 0.044, 0.80, 0.0)
        nt.links.new(sep.outputs["Z"], pata_m.inputs["Value"])

        # Hocico inferior / almohadillas y barbilla crema suave
        hocico_y = _map_suave(nt, -0.256, -0.276, 0.0, 0.78)
        nt.links.new(sep.outputs["Y"], hocico_y.inputs["Value"])
        hocico_z = _map_suave(nt, 0.272, 0.292, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], hocico_z.inputs["Value"])
        hocico_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hocico_y.outputs["Result"], hocico_m.inputs[0])
        nt.links.new(hocico_z.outputs["Result"], hocico_m.inputs[1])

        m1 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(vientre_m.outputs["Value"], m1.inputs[0])
        nt.links.new(pata_m.outputs["Result"], m1.inputs[1])
        m2 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(m1.outputs["Value"], m2.inputs[0])
        nt.links.new(hocico_m.outputs["Value"], m2.inputs[1])

        mix_ac = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_ac.inputs["B"].default_value = acento
        nt.links.new(m2.outputs["Value"], mix_ac.inputs["Factor"])
        nt.links.new(r_tabby.outputs["Color"], mix_ac.inputs["A"])
        return mix_ac.outputs["Result"]

    if patron == "torbie":
        # Patrón TORBIE real (atigrado mackerel quebrado + carey cobre/canela + "M" frontal orgánica
        # + vientre crema-durazno moteado + rostro limpio + dedos traseros izquierdos durazno):
        calido = (*cfg.get("calido", (0.42, 0.195, 0.062)), 1.0)
        calido_claro = (*cfg.get("calido_claro", (0.62, 0.37, 0.17)), 1.0)
        vientre_col = (*cfg.get("vientre", (0.58, 0.44, 0.29)), 1.0)

        abs_x = _nodo(nt, "ShaderNodeMath", operation="ABSOLUTE")
        nt.links.new(sep.outputs["X"], abs_x.inputs[0])

        # 1. Rayas mackerel más finas y quebradas en cuerpo, pulseras en patas y anillos en cola
        #    (periodo ~2.4 cm en tronco: 0.314 / (2.2 * 5.9))
        mapping = _nodo(nt, "ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (2.0, 2.20, 1.00)
        nt.links.new(pos_rayas.outputs["Vector"], mapping.inputs["Vector"])
        onda_cuerpo = _nodo(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y",
                            wave_profile="SIN", Scale=5.9, Distortion=6.8, Detail=6.0, **{"Detail Scale": 2.4})
        nt.links.new(mapping.outputs["Vector"], onda_cuerpo.inputs["Vector"])

        # Ruptura orgánica de rayas en tronco/flancos (broken mackerel tabby), más limpia en patas
        ruido_quiebre = _nodo(nt, "ShaderNodeTexNoise", Scale=28.0, Detail=5.0, Roughness=0.68)
        nt.links.new(attr.outputs["Vector"], ruido_quiebre.inputs["Vector"])
        en_tronco_z = _map_suave(nt, 0.120, 0.165, 0.0, 0.38)
        nt.links.new(sep.outputs["Z"], en_tronco_z.inputs["Value"])
        onda_quebrada = _nodo(nt, "ShaderNodeMix", data_type="FLOAT")
        nt.links.new(en_tronco_z.outputs["Result"], onda_quebrada.inputs["Factor"])
        nt.links.new(onda_cuerpo.outputs["Fac"], onda_quebrada.inputs["A"])
        nt.links.new(ruido_quiebre.outputs["Fac"], onda_quebrada.inputs["B"])

        # En la cara anterior (hocico, contorno ocular y mejillas frontales) neutralizar `onda_cuerpo`
        # hacia agoutí cálido medio (~0.60) para eliminar el "bigote negro" sin blanquear el rostro!
        cara_y = _map_suave(nt, -0.228, -0.252, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], cara_y.inputs["Value"])
        cara_z = _map_suave(nt, 0.268, 0.285, 0.0, 1.0)
        nt.links.new(sep.outputs["Z"], cara_z.inputs["Value"])
        cara_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(cara_y.outputs["Result"], cara_m.inputs[0])
        nt.links.new(cara_z.outputs["Result"], cara_m.inputs[1])

        base_sin_mancha = _nodo(nt, "ShaderNodeMix", data_type="FLOAT")
        base_sin_mancha.inputs["B"].default_value = 0.60
        nt.links.new(cara_m.outputs["Value"], base_sin_mancha.inputs["Factor"])
        nt.links.new(onda_quebrada.outputs["Result"], base_sin_mancha.inputs["A"])

        # 2. "M" tabby orgánica en la frente (trazos finos, quebrados y suaves por agoutí, sin barras rígidas)
        #    Periodo = 0.314 / (7.2 * 4.0) ≈ 10.9 mm, con mayor distorsión y perfil estrecho y suave.
        map_frente = _nodo(nt, "ShaderNodeMapping")
        map_frente.inputs["Scale"].default_value = (7.2, 2.2, 2.2)
        nt.links.new(attr.outputs["Vector"], map_frente.inputs["Vector"])
        onda_frente = _nodo(nt, "ShaderNodeTexWave", wave_type="BANDS", bands_direction="X",
                            wave_profile="SIN", Scale=4.0, Distortion=4.4, Detail=6.0, **{"Detail Scale": 2.2})
        nt.links.new(map_frente.outputs["Vector"], onda_frente.inputs["Vector"])
        # Trazos estrechos y orgánicos (se funden suavemente con el agoutí sin verse como marcador negro)
        frente_suave = _map_suave(nt, 0.04, 0.34, 0.28, 0.78)
        nt.links.new(onda_frente.outputs["Fac"], frente_suave.inputs["Value"])

        en_frente_y1 = _map_suave(nt, -0.202, -0.226, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], en_frente_y1.inputs["Value"])
        en_frente_y2 = _map_suave(nt, -0.270, -0.256, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], en_frente_y2.inputs["Value"])
        en_frente_y = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(en_frente_y1.outputs["Result"], en_frente_y.inputs[0])
        nt.links.new(en_frente_y2.outputs["Result"], en_frente_y.inputs[1])
        en_frente_z = _map_suave(nt, 0.305, 0.319, 0.0, 1.0)
        nt.links.new(sep.outputs["Z"], en_frente_z.inputs["Value"])
        en_frente_x = _map_suave(nt, 0.024, 0.038, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], en_frente_x.inputs["Value"])
        fm1 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(en_frente_y.outputs["Value"], fm1.inputs[0])
        nt.links.new(en_frente_z.outputs["Result"], fm1.inputs[1])
        frente_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(fm1.outputs["Value"], frente_m.inputs[0])
        nt.links.new(en_frente_x.outputs["Result"], frente_m.inputs[1])

        rayas_comb = _nodo(nt, "ShaderNodeMix", data_type="FLOAT")
        nt.links.new(frente_m.outputs["Value"], rayas_comb.inputs["Factor"])
        nt.links.new(base_sin_mancha.outputs["Result"], rayas_comb.inputs["A"])
        nt.links.new(frente_suave.outputs["Result"], rayas_comb.inputs["B"])

        # Línea dorsal oscura irregular en el lomo (detrás de la cabeza: y > -0.18)
        dorsal_x = _map_suave(nt, 0.010, 0.036, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], dorsal_x.inputs["Value"])
        dorsal_z = _map_suave(nt, 0.218, 0.258, 0.0, 0.72)
        nt.links.new(sep.outputs["Z"], dorsal_z.inputs["Value"])
        dorsal_y = _map_suave(nt, -0.19, -0.13, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], dorsal_y.inputs["Value"])
        dm1 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(dorsal_x.outputs["Result"], dm1.inputs[0])
        nt.links.new(dorsal_z.outputs["Result"], dm1.inputs[1])
        dorsal_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(dm1.outputs["Value"], dorsal_m.inputs[0])
        nt.links.new(dorsal_y.outputs["Result"], dorsal_m.inputs[1])

        # Ruido agoutí sal-y-pimienta fino (da riqueza orgánica a cara, lomo y flancos)
        ruido_ag = _nodo(nt, "ShaderNodeTexNoise", Scale=78.0, Detail=8.0, Roughness=0.74)
        nt.links.new(attr.outputs["Vector"], ruido_ag.inputs["Vector"])
        mix_t = _nodo(nt, "ShaderNodeMix", data_type="FLOAT", Factor=0.38)
        nt.links.new(rayas_comb.outputs["Result"], mix_t.inputs["A"])
        nt.links.new(ruido_ag.outputs["Fac"], mix_t.inputs["B"])

        inv_d = _nodo(nt, "ShaderNodeMath", operation="SUBTRACT")
        inv_d.inputs[0].default_value = 1.0
        nt.links.new(dorsal_m.outputs["Value"], inv_d.inputs[1])
        fac_tabby = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(mix_t.outputs["Result"], fac_tabby.inputs[0])
        nt.links.new(inv_d.outputs["Value"], fac_tabby.inputs[1])

        r_tabby = _nodo(nt, "ShaderNodeValToRGB")
        e = r_tabby.color_ramp.elements
        e[0].position, e[0].color = 0.32, oscuro
        e[1].position, e[1].color = 0.72, claro
        nt.links.new(fac_tabby.outputs["Value"], r_tabby.inputs["Fac"])

        # 3. Parches carey (tortoiseshell) cobre/canela integrados (bicapa: parches medios + vetas finas)
        ruido_tor = _nodo(nt, "ShaderNodeTexNoise", Scale=11.5, Detail=5.0, Roughness=0.62)
        nt.links.new(attr.outputs["Vector"], ruido_tor.inputs["Vector"])
        mask_tor_med = _map_suave(nt, 0.50, 0.68, 0.0, 0.66)
        nt.links.new(ruido_tor.outputs["Fac"], mask_tor_med.inputs["Value"])

        ruido_tor_fino = _nodo(nt, "ShaderNodeTexNoise", Scale=36.0, Detail=6.0, Roughness=0.70)
        nt.links.new(attr.outputs["Vector"], ruido_tor_fino.inputs["Vector"])
        mask_tor_fino = _map_suave(nt, 0.56, 0.72, 0.0, 0.42)
        nt.links.new(ruido_tor_fino.outputs["Fac"], mask_tor_fino.inputs["Value"])

        mask_tor_gen = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(mask_tor_med.outputs["Result"], mask_tor_gen.inputs[0])
        nt.links.new(mask_tor_fino.outputs["Result"], mask_tor_gen.inputs[1])

        # Atenuar parches aleatorios en el rostro para que no manchen la frente ni el ojo izquierdo
        inv_cara = _nodo(nt, "ShaderNodeMath", operation="SUBTRACT")
        inv_cara.inputs[0].default_value = 1.0
        nt.links.new(cara_m.outputs["Value"], inv_cara.inputs[1])
        cara_tor_lim = _map_suave(nt, 0.0, 1.0, 0.22, 1.0)
        nt.links.new(inv_cara.outputs["Value"], cara_tor_lim.inputs["Value"])
        mask_tor_cuerpo = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(mask_tor_gen.outputs["Value"], mask_tor_cuerpo.inputs[0])
        nt.links.new(cara_tor_lim.outputs["Result"], mask_tor_cuerpo.inputs[1])

        # Puente nasal cálido ocre-canela suave y natural (entre ojos y trufa)
        p_x = _map_suave(nt, 0.004, 0.011, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], p_x.inputs["Value"])
        p_y = _map_suave(nt, -0.258, -0.278, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], p_y.inputs["Value"])
        p_z1 = _map_suave(nt, 0.292, 0.298, 0.0, 1.0)
        nt.links.new(sep.outputs["Z"], p_z1.inputs["Value"])
        p_z2 = _map_suave(nt, 0.305, 0.314, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], p_z2.inputs["Value"])
        pz_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(p_z1.outputs["Result"], pz_m.inputs[0])
        nt.links.new(p_z2.outputs["Result"], pz_m.inputs[1])
        pxy_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(p_x.outputs["Result"], pxy_m.inputs[0])
        nt.links.new(p_y.outputs["Result"], pxy_m.inputs[1])
        m_puente = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(pxy_m.outputs["Value"], m_puente.inputs[0])
        nt.links.new(pz_m.outputs["Value"], m_puente.inputs[1])
        m_puente_esc = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(m_puente.outputs["Value"], m_puente_esc.inputs[0])
        m_puente_esc.inputs[1].default_value = 0.50

        mt_cobre = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(mask_tor_cuerpo.outputs["Value"], mt_cobre.inputs[0])
        nt.links.new(m_puente_esc.outputs["Value"], mt_cobre.inputs[1])

        mix_tor = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_tor.inputs["B"].default_value = calido
        nt.links.new(mt_cobre.outputs["Value"], mix_tor.inputs["Factor"])
        nt.links.new(r_tabby.outputs["Color"], mix_tor.inputs["A"])

        # Parches durazno/jengibre claros icónicos:
        # - Ceja izquierda hacia base interna de la oreja izquierda (foto 114109)
        # - Dedos traseros izquierdos ("peanut butter toes", fotos 114009 y .heic), en coord v1 real!
        sub_ceja = _nodo(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
        nt.links.new(attr.outputs["Vector"], sub_ceja.inputs[0])
        sub_ceja.inputs[1].default_value = (0.015, -0.244, 0.328)
        dist_ceja = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
        nt.links.new(sub_ceja.outputs["Vector"], dist_ceja.inputs[0])
        m_ceja = _map_suave(nt, 0.004, 0.018, 0.56, 0.0)
        nt.links.new(dist_ceja.outputs["Value"], m_ceja.inputs["Value"])

        sub_dedo_tl = _nodo(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
        nt.links.new(attr.outputs["Vector"], sub_dedo_tl.inputs[0])
        sub_dedo_tl.inputs[1].default_value = (0.029, 0.104, 0.010)
        dist_dtl = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
        nt.links.new(sub_dedo_tl.outputs["Vector"], dist_dtl.inputs[0])
        m_dedo_tl = _map_suave(nt, 0.012, 0.028, 0.92, 0.0)
        nt.links.new(dist_dtl.outputs["Value"], m_dedo_tl.inputs["Value"])

        m_durazno = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(m_ceja.outputs["Result"], m_durazno.inputs[0])
        nt.links.new(m_dedo_tl.outputs["Result"], m_durazno.inputs[1])

        mix_dur = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_dur.inputs["B"].default_value = calido_claro
        nt.links.new(m_durazno.outputs["Value"], mix_dur.inputs["Factor"])
        nt.links.new(mix_tor.outputs["Result"], mix_dur.inputs["A"])

        # 4. Vientre, pecho bajo e interior de muslos crema-durazno suave con pintas tabby (foto .heic)
        vent_x = _map_suave(nt, 0.014, 0.044, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], vent_x.inputs["Value"])
        vent_z = _map_suave(nt, 0.132, 0.194, 0.88, 0.0)
        nt.links.new(sep.outputs["Z"], vent_z.inputs["Value"])
        vent_y1 = _map_suave(nt, -0.175, -0.135, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], vent_y1.inputs["Value"])
        vent_y2 = _map_suave(nt, 0.145, 0.115, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], vent_y2.inputs["Value"])
        vent_y = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(vent_y1.outputs["Result"], vent_y.inputs[0])
        nt.links.new(vent_y2.outputs["Result"], vent_y.inputs[1])
        vxz = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(vent_x.outputs["Result"], vxz.inputs[0])
        nt.links.new(vent_z.outputs["Result"], vxz.inputs[1])
        vientre_raw = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(vxz.outputs["Value"], vientre_raw.inputs[0])
        nt.links.new(vent_y.outputs["Value"], vientre_raw.inputs[1])

        # Pintas atigradas sutiles en el vientre crema (no completamente liso)
        pintas_n = _nodo(nt, "ShaderNodeTexNoise", Scale=44.0, Detail=3.0, Roughness=0.50)
        nt.links.new(attr.outputs["Vector"], pintas_n.inputs["Vector"])
        pintas_mod = _map_suave(nt, 0.34, 0.52, 0.35, 1.0)
        nt.links.new(pintas_n.outputs["Fac"], pintas_mod.inputs["Value"])
        vientre_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(vientre_raw.outputs["Value"], vientre_m.inputs[0])
        nt.links.new(pintas_mod.outputs["Result"], vientre_m.inputs[1])

        mix_vent = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_vent.inputs["B"].default_value = vientre_col
        nt.links.new(vientre_m.outputs["Value"], mix_vent.inputs["Factor"])
        nt.links.new(mix_dur.outputs["Result"], mix_vent.inputs["A"])

        # 5. Hocico inferior (:3), almohadillas labiales y mentón crema-blanco luminoso + anteojo sutil
        hoc_y = _map_suave(nt, -0.256, -0.274, 0.0, 0.94)
        nt.links.new(sep.outputs["Y"], hoc_y.inputs["Value"])
        hoc_z = _map_suave(nt, 0.270, 0.2925, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], hoc_z.inputs["Value"])
        hoc_x = _map_suave(nt, 0.015, 0.026, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], hoc_x.inputs["Value"])
        hm1 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hoc_y.outputs["Result"], hm1.inputs[0])
        nt.links.new(hoc_z.outputs["Result"], hm1.inputs[1])
        hoc_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hm1.outputs["Value"], hoc_m.inputs[0])
        nt.links.new(hoc_x.outputs["Result"], hoc_m.inputs[1])

        # Anteojo crema ultra-fino ceñido al borde del ojo izquierdo (sin mancha blanca grande!)
        sub_ol = _nodo(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
        nt.links.new(attr.outputs["Vector"], sub_ol.inputs[0])
        sub_ol.inputs[1].default_value = (0.0172, -0.256, 0.310)
        dist_ol = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
        nt.links.new(sub_ol.outputs["Vector"], dist_ol.inputs[0])
        spec_ol = _map_suave(nt, 0.0085, 0.0118, 0.16, 0.0)
        nt.links.new(dist_ol.outputs["Value"], spec_ol.inputs["Value"])

        crema_m = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(hoc_m.outputs["Value"], crema_m.inputs[0])
        nt.links.new(spec_ol.outputs["Result"], crema_m.inputs[1])

        mix_cr = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_cr.inputs["B"].default_value = acento
        nt.links.new(crema_m.outputs["Value"], mix_cr.inputs["Factor"])
        nt.links.new(mix_vent.outputs["Result"], mix_cr.inputs["A"])

        # 6. Marcas oscuras características de Café:
        #    - Dos líneas finas "mascara" cruzando las mejillas hacia atrás desde el rabillo
        #    - Punta de cola negra sólida (y > 0.365)
        #    - Metatarso/talón posterior trasero negro (fotos 114009 y .heic)
        #    - Pecas definidas y delicadas en las almohadillas de bigotes (:3)
        chk_y1 = _map_suave(nt, -0.212, -0.228, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], chk_y1.inputs["Value"])
        chk_y2 = _map_suave(nt, -0.250, -0.262, 1.0, 0.0)
        nt.links.new(sep.outputs["Y"], chk_y2.inputs["Value"])
        chk_y = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(chk_y1.outputs["Result"], chk_y.inputs[0])
        nt.links.new(chk_y2.outputs["Result"], chk_y.inputs[1])
        chk_x = _map_suave(nt, 0.019, 0.029, 0.0, 1.0)
        nt.links.new(abs_x.outputs["Value"], chk_x.inputs["Value"])
        cxy = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(chk_y.outputs["Value"], cxy.inputs[0])
        nt.links.new(chk_x.outputs["Result"], cxy.inputs[1])

        # Línea superior (desde rabillo del ojo, z ≈ 0.305) y línea inferior (mejilla, z ≈ 0.295)
        def _banda_z(z0, radio):
            a = _map_suave(nt, z0 - radio, z0, 0.0, 1.0)
            nt.links.new(sep.outputs["Z"], a.inputs["Value"])
            b = _map_suave(nt, z0, z0 + radio, 1.0, 0.0)
            nt.links.new(sep.outputs["Z"], b.inputs["Value"])
            m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
            nt.links.new(a.outputs["Result"], m.inputs[0])
            nt.links.new(b.outputs["Result"], m.inputs[1])
            return m

        cz_sup = _banda_z(0.3050, 0.0030)
        cz_inf = _banda_z(0.2950, 0.0030)
        cz_dob = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(cz_sup.outputs["Value"], cz_dob.inputs[0])
        nt.links.new(cz_inf.outputs["Value"], cz_dob.inputs[1])
        masc_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(cz_dob.outputs["Value"], masc_m.inputs[0])
        nt.links.new(cxy.outputs["Value"], masc_m.inputs[1])
        masc_esc = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(masc_m.outputs["Value"], masc_esc.inputs[0])
        masc_esc.inputs[1].default_value = 0.88

        # Punta negra de la cola (cola_end ref.y = 0.426)
        punta_cola = _map_suave(nt, 0.360, 0.412, 0.0, 0.94)
        nt.links.new(sep.outputs["Y"], punta_cola.inputs["Value"])

        # Metatarso/talón posterior trasero negro (coord v1: hock y=0.152, heel y=0.170, ball y=0.125)
        hock_y1 = _map_suave(nt, 0.128, 0.148, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], hock_y1.inputs["Value"])
        hock_y2 = _map_suave(nt, 0.192, 0.175, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], hock_y2.inputs["Value"])
        hock_y = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hock_y1.outputs["Result"], hock_y.inputs[0])
        nt.links.new(hock_y2.outputs["Result"], hock_y.inputs[1])
        hock_z = _map_suave(nt, 0.014, 0.092, 0.90, 0.0)
        nt.links.new(sep.outputs["Z"], hock_z.inputs["Value"])
        hock_x = _map_suave(nt, 0.014, 0.022, 0.0, 1.0)
        nt.links.new(abs_x.outputs["Value"], hock_x.inputs["Value"])
        h_yz = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hock_y.outputs["Value"], h_yz.inputs[0])
        nt.links.new(hock_z.outputs["Result"], h_yz.inputs[1])
        hock_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(h_yz.outputs["Value"], hock_m.inputs[0])
        nt.links.new(hock_x.outputs["Result"], hock_m.inputs[1])

        # Pecas definidas y delicadas en las almohadillas de bigotes (:3)
        peca_n = _nodo(nt, "ShaderNodeTexNoise", Scale=260.0, Detail=2.0)
        nt.links.new(attr.outputs["Vector"], peca_n.inputs["Vector"])
        peca_thr = _map_suave(nt, 0.64, 0.72, 0.0, 0.85)
        nt.links.new(peca_n.outputs["Fac"], peca_thr.inputs["Value"])
        peca_x = _map_suave(nt, 0.007, 0.012, 0.0, 1.0)
        nt.links.new(abs_x.outputs["Value"], peca_x.inputs["Value"])
        peca_z = _map_suave(nt, 0.279, 0.283, 0.0, 1.0)
        nt.links.new(sep.outputs["Z"], peca_z.inputs["Value"])
        peca_m1 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(hoc_m.outputs["Value"], peca_m1.inputs[0])
        nt.links.new(peca_thr.outputs["Result"], peca_m1.inputs[1])
        peca_m2 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(peca_m1.outputs["Value"], peca_m2.inputs[0])
        nt.links.new(peca_x.outputs["Result"], peca_m2.inputs[1])
        peca_m = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(peca_m2.outputs["Value"], peca_m.inputs[0])
        nt.links.new(peca_z.outputs["Result"], peca_m.inputs[1])

        osc1 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(masc_esc.outputs["Value"], osc1.inputs[0])
        nt.links.new(punta_cola.outputs["Result"], osc1.inputs[1])
        osc2 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(hock_m.outputs["Value"], osc2.inputs[0])
        nt.links.new(peca_m.outputs["Value"], osc2.inputs[1])
        osc_tot = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(osc1.outputs["Value"], osc_tot.inputs[0])
        nt.links.new(osc2.outputs["Value"], osc_tot.inputs[1])

        mix_final = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_final.inputs["B"].default_value = oscuro
        nt.links.new(osc_tot.outputs["Value"], mix_final.inputs["Factor"])
        nt.links.new(mix_cr.outputs["Result"], mix_final.inputs["A"])
        return mix_final.outputs["Result"]

    if patron == "calico":
        ruido_g = _nodo(nt, "ShaderNodeTexNoise", Scale=6.2, Detail=4.0, Roughness=0.55)
        nt.links.new(attr.outputs["Vector"], ruido_g.inputs["Vector"])
        mix_n = _nodo(nt, "ShaderNodeMix", data_type="FLOAT", Factor=0.22)
        nt.links.new(ruido_g.outputs["Fac"], mix_n.inputs["A"])
        nt.links.new(ruido_fino.outputs["Fac"], mix_n.inputs["B"])

        rampa = _nodo(nt, "ShaderNodeValToRGB")
        e = rampa.color_ramp.elements
        e[0].position, e[0].color = 0.34, oscuro
        e[1].position, e[1].color = 0.72, acento
        rampa.color_ramp.elements.new(0.54).color = claro
        nt.links.new(mix_n.outputs["Result"], rampa.inputs["Fac"])
        return rampa.outputs["Color"]

    if patron == "bicolor":
        r_base = _nodo(nt, "ShaderNodeValToRGB")
        r_base.color_ramp.elements[0].color = oscuro
        r_base.color_ramp.elements[1].color = claro
        nt.links.new(ruido_fino.outputs["Fac"], r_base.inputs["Fac"])

        socks = _map_suave(nt, 0.044, 0.068, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], socks.inputs["Value"])
        abs_x = _nodo(nt, "ShaderNodeMath", operation="ABSOLUTE")
        nt.links.new(sep.outputs["X"], abs_x.inputs[0])
        centro_x = _map_suave(nt, 0.016, 0.036, 1.0, 0.0)
        nt.links.new(abs_x.outputs["Value"], centro_x.inputs["Value"])
        pecho_z = _map_suave(nt, 0.162, 0.252, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], pecho_z.inputs["Value"])
        pecho_y = _map_suave(nt, -0.05, -0.15, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], pecho_y.inputs["Value"])
        p_xy = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(centro_x.outputs["Result"], p_xy.inputs[0])
        nt.links.new(pecho_y.outputs["Result"], p_xy.inputs[1])
        pechera = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(p_xy.outputs["Value"], pechera.inputs[0])
        nt.links.new(pecho_z.outputs["Result"], pechera.inputs[1])

        chin_y = _map_suave(nt, -0.256, -0.270, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], chin_y.inputs["Value"])
        chin_z = _map_suave(nt, 0.281, 0.292, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], chin_z.inputs["Value"])
        chin = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(chin_y.outputs["Result"], chin.inputs[0])
        nt.links.new(chin_z.outputs["Result"], chin.inputs[1])

        m1 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(socks.outputs["Result"], m1.inputs[0])
        nt.links.new(pechera.outputs["Value"], m1.inputs[1])
        m2 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(m1.outputs["Value"], m2.inputs[0])
        nt.links.new(chin.outputs["Value"], m2.inputs[1])

        mix_b = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_b.inputs["B"].default_value = acento
        nt.links.new(m2.outputs["Value"], mix_b.inputs["Factor"])
        nt.links.new(r_base.outputs["Color"], mix_b.inputs["A"])
        return mix_b.outputs["Result"]

    if patron == "siames":
        # Puntos térmicos suaves con ruptura orgánica de ruido (máscara facial ovalada, orejas, patas, cola)
        # Distancia 3D al hocico para máscara facial elíptica natural (en vez de corte plano en Y!)
        sub_m = _nodo(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
        nt.links.new(attr.outputs["Vector"], sub_m.inputs[0])
        sub_m.inputs[1].default_value = (0.0, -0.274, 0.296)
        dist_m = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
        nt.links.new(sub_m.outputs["Vector"], dist_m.inputs[0])
        mask_cara = _map_suave(nt, 0.018, 0.056, 1.0, 0.0)
        nt.links.new(dist_m.outputs["Value"], mask_cara.inputs["Value"])

        mask_oreja = _map_suave(nt, 0.332, 0.368, 0.0, 1.0)
        nt.links.new(sep.outputs["Z"], mask_oreja.inputs["Value"])
        mask_pata = _map_suave(nt, 0.030, 0.145, 1.0, 0.0)
        nt.links.new(sep.outputs["Z"], mask_pata.inputs["Value"])
        mask_cola = _map_suave(nt, 0.155, 0.265, 0.0, 1.0)
        nt.links.new(sep.outputs["Y"], mask_cola.inputs["Value"])

        m1 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(mask_cara.outputs["Result"], m1.inputs[0])
        nt.links.new(mask_oreja.outputs["Result"], m1.inputs[1])
        m2 = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(mask_pata.outputs["Result"], m2.inputs[0])
        nt.links.new(mask_cola.outputs["Result"], m2.inputs[1])
        mtot = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(m1.outputs["Value"], mtot.inputs[0])
        nt.links.new(m2.outputs["Value"], mtot.inputs[1])

        # Sombreado tostado sutil en el lomo (rasgo real de siamés adulto!)
        lomo_tost = _map_suave(nt, 0.210, 0.265, 0.0, 0.22)
        nt.links.new(sep.outputs["Z"], lomo_tost.inputs["Value"])
        m_con_lomo = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(mtot.outputs["Value"], m_con_lomo.inputs[0])
        nt.links.new(lomo_tost.outputs["Result"], m_con_lomo.inputs[1])

        # Mezcla orgánica con ruido fino
        r_body = _nodo(nt, "ShaderNodeMix", data_type="RGBA", Factor=0.25)
        r_body.inputs["A"].default_value = claro
        r_body.inputs["B"].default_value = acento
        nt.links.new(ruido_suave.outputs["Fac"], r_body.inputs["Factor"])

        mix_s = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_s.inputs["B"].default_value = oscuro
        nt.links.new(m_con_lomo.outputs["Value"], mix_s.inputs["Factor"])
        nt.links.new(r_body.outputs["Result"], mix_s.inputs["A"])
        return mix_s.outputs["Result"]

    rampa = _nodo(nt, "ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color = oscuro
    rampa.color_ramp.elements[1].color = claro
    nt.links.new(ruido_fino.outputs["Fac"], rampa.inputs["Fac"])
    return rampa.outputs["Color"]


def material_pelaje(nombre: str, cfg: dict, piel: bool = False) -> bpy.types.Material:
    """Material de pelaje o piel subyacente con variación natural de brillo, rugosidad y sheen."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    rough_base = float(cfg.get("roughness", 0.54))
    spec_base = float(cfg.get("specular", 0.10))
    sheen_w = float(cfg.get("sheen_weight", 0.42))
    sheen_t = cfg.get("sheen_tint", tuple(min(1.0, c * 2.5) for c in cfg["claro"]))
    coat_w = float(cfg.get("coat_weight", 0.0))

    bsdf.inputs["Roughness"].default_value = 0.88 if piel else rough_base
    bsdf.inputs["Specular IOR Level"].default_value = 0.0 if piel else spec_base
    bsdf.inputs["Sheen Weight"].default_value = 0.0 if piel else sheen_w
    bsdf.inputs["Sheen Roughness"].default_value = 0.45
    bsdf.inputs["Sheen Tint"].default_value = (*sheen_t, 1.0)
    if not piel and coat_w > 0.0:
        bsdf.inputs["Coat Weight"].default_value = coat_w
        bsdf.inputs["Coat Roughness"].default_value = 0.36

    col_sock = _crear_color_manto_en_arbol(nt, cfg)

    if piel:
        esc = _nodo(nt, "ShaderNodeVectorMath", operation="SCALE", Scale=0.68)
        nt.links.new(col_sock, esc.inputs[0])
        nt.links.new(esc.outputs["Vector"], bsdf.inputs["Base Color"])
    else:
        info = _nodo(nt, "ShaderNodeHairInfo")
        if cfg.get("agouti"):
            # Bandeado agoutí felino real en cada hebra: raíz oscura -> banda media dorada -> punta oscura!
            r_ag = _nodo(nt, "ShaderNodeValToRGB")
            ea = r_ag.color_ramp.elements
            ea[0].position, ea[0].color = 0.0, (0.45, 0.45, 0.45, 1.0)
            ea[1].position, ea[1].color = 1.0, (0.38, 0.36, 0.34, 1.0)
            ea.new(0.45).color = (1.18, 1.12, 0.98, 1.0)
            ea.new(0.72).color = (1.12, 1.05, 0.92, 1.0)
            nt.links.new(info.outputs["Intercept"], r_ag.inputs["Fac"])
            band_v = _nodo(nt, "ShaderNodeRGBToBW")
            nt.links.new(r_ag.outputs["Color"], band_v.inputs["Color"])
            raiz_sock = band_v.outputs["Val"]
        else:
            raiz = _nodo(nt, "ShaderNodeMapRange", **{"To Min": 0.56, "To Max": 1.12})
            nt.links.new(info.outputs["Intercept"], raiz.inputs["Value"])
            raiz_sock = raiz.outputs["Result"]
        azar = _nodo(nt, "ShaderNodeMapRange", **{"To Min": 0.78, "To Max": 1.24})
        nt.links.new(info.outputs["Random"], azar.inputs["Value"])
        mul = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(raiz_sock, mul.inputs[0])
        nt.links.new(azar.outputs["Result"], mul.inputs[1])
        esc = _nodo(nt, "ShaderNodeVectorMath", operation="SCALE")
        nt.links.new(col_sock, esc.inputs[0])
        nt.links.new(mul.outputs["Value"], esc.inputs["Scale"])
        # Mechones de la concha de la oreja (atributo `aclarar`): crema casi blanco
        aclarar = _nodo(nt, "ShaderNodeAttribute", attribute_name="aclarar")
        f_acl = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
        f_acl.inputs[1].default_value = 0.55
        nt.links.new(aclarar.outputs["Fac"], f_acl.inputs[0])
        mix_acl = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_acl.inputs["B"].default_value = (0.86, 0.82, 0.76, 1.0)
        nt.links.new(f_acl.outputs["Value"], mix_acl.inputs["Factor"])
        nt.links.new(esc.outputs["Vector"], mix_acl.inputs["A"])
        nt.links.new(mix_acl.outputs["Result"], bsdf.inputs["Base Color"])

        # Variación natural de rugosidad hebra a hebra (evita brillo sintético uniforme)
        r_var = _nodo(nt, "ShaderNodeMapRange",
                      **{"To Min": max(0.28, rough_base - 0.10), "To Max": min(0.85, rough_base + 0.12)})
        nt.links.new(info.outputs["Random"], r_var.inputs["Value"])
        nt.links.new(r_var.outputs["Result"], bsdf.inputs["Roughness"])

    return m


def material_ojo(nombre: str, iris_rgb: tuple, arm_obj: bpy.types.Object) -> bpy.types.Material:
    """Material de ojo felino con iris fibroso profundo, anillo limbal y pupila vertical↔redonda."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.025
    bsdf.inputs["IOR"].default_value = 1.42
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.012

    tc = _nodo(nt, "ShaderNodeTexCoord")
    sep = _nodo(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])

    dil = _nodo(nt, "ShaderNodeValue")
    dil.name = "pupil_dilation"
    dil.outputs[0].default_value = float(arm_obj.get("pupil_dilation", 0.35))
    _agregar_driver_prop(arm_obj, dil.outputs[0], "default_value", "pupil_dilation")

    # Calibrado al globo ocular refinado (r = 10.3 mm)
    w_pup = _nodo(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 1.0,
                                               "To Min": 0.0010, "To Max": 0.0052})
    nt.links.new(dil.outputs[0], w_pup.inputs["Value"])

    x_n = _nodo(nt, "ShaderNodeMath", operation="DIVIDE")
    nt.links.new(sep.outputs["X"], x_n.inputs[0])
    nt.links.new(w_pup.outputs["Result"], x_n.inputs[1])
    x_sq = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(x_n.outputs["Value"], x_sq.inputs[0])
    nt.links.new(x_n.outputs["Value"], x_sq.inputs[1])

    z_n = _nodo(nt, "ShaderNodeMath", operation="DIVIDE")
    nt.links.new(sep.outputs["Z"], z_n.inputs[0])
    z_n.inputs[1].default_value = 0.0054
    z_sq = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(z_n.outputs["Value"], z_sq.inputs[0])
    nt.links.new(z_n.outputs["Value"], z_sq.inputs[1])

    pup_d2 = _nodo(nt, "ShaderNodeMath", operation="ADD")
    nt.links.new(x_sq.outputs["Value"], pup_d2.inputs[0])
    nt.links.new(z_sq.outputs["Value"], pup_d2.inputs[1])
    pup_mask = _nodo(nt, "ShaderNodeMapRange", **{"From Min": 0.84, "From Max": 1.08, "To Min": 1.0, "To Max": 0.0})
    nt.links.new(pup_d2.outputs["Value"], pup_mask.inputs["Value"])

    rx2 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(sep.outputs["X"], rx2.inputs[0])
    nt.links.new(sep.outputs["X"], rx2.inputs[1])
    rz2 = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(sep.outputs["Z"], rz2.inputs[0])
    nt.links.new(sep.outputs["Z"], rz2.inputs[1])
    r2 = _nodo(nt, "ShaderNodeMath", operation="ADD")
    nt.links.new(rx2.outputs["Value"], r2.inputs[0])
    nt.links.new(rz2.outputs["Value"], r2.inputs[1])
    radio = _nodo(nt, "ShaderNodeMath", operation="SQRT")
    nt.links.new(r2.outputs["Value"], radio.inputs[0])

    comb_xz = _nodo(nt, "ShaderNodeCombineXYZ")
    nt.links.new(sep.outputs["X"], comb_xz.inputs["X"])
    nt.links.new(sep.outputs["Z"], comb_xz.inputs["Z"])
    dir_rad = _nodo(nt, "ShaderNodeVectorMath", operation="NORMALIZE")
    nt.links.new(comb_xz.outputs["Vector"], dir_rad.inputs[0])
    fibras = _nodo(nt, "ShaderNodeTexNoise", Scale=20.0, Detail=5.0, Roughness=0.65)
    nt.links.new(dir_rad.outputs["Vector"], fibras.inputs["Vector"])

    iris_fac = _nodo(nt, "ShaderNodeMapRange", **{"From Min": 0.0020, "From Max": 0.0079, "To Min": 0.0, "To Max": 1.0})
    nt.links.new(radio.outputs["Value"], iris_fac.inputs["Value"])

    rampa_iris = _nodo(nt, "ShaderNodeValToRGB")
    e = rampa_iris.color_ramp.elements
    e[0].position, e[0].color = 0.0, (min(1.0, iris_rgb[0] * 1.25), min(1.0, iris_rgb[1] * 1.15), iris_rgb[2] * 0.75, 1.0)
    e[1].position, e[1].color = 0.94, (iris_rgb[0] * 0.12, iris_rgb[1] * 0.12, iris_rgb[2] * 0.12, 1.0)
    e.new(0.45).color = (*iris_rgb, 1.0)
    e.new(0.76).color = (iris_rgb[0] * 0.62, iris_rgb[1] * 0.62, iris_rgb[2] * 0.62, 1.0)
    nt.links.new(iris_fac.outputs["Result"], rampa_iris.inputs["Fac"])

    fib_mod = _nodo(nt, "ShaderNodeMapRange", **{"To Min": 0.76, "To Max": 1.22})
    nt.links.new(fibras.outputs["Fac"], fib_mod.inputs["Value"])
    iris_vivo = _nodo(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(rampa_iris.outputs["Color"], iris_vivo.inputs[0])
    nt.links.new(fib_mod.outputs["Result"], iris_vivo.inputs["Scale"])

    frente_m = _nodo(nt, "ShaderNodeMapRange", **{"From Min": -0.001, "From Max": -0.004, "To Min": 0.0, "To Max": 1.0})
    nt.links.new(sep.outputs["Y"], frente_m.inputs["Value"])
    pup_frente = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(pup_mask.outputs["Result"], pup_frente.inputs[0])
    nt.links.new(frente_m.outputs["Result"], pup_frente.inputs[1])

    mix_pup = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
    mix_pup.inputs["B"].default_value = (0.001, 0.001, 0.001, 1.0)
    nt.links.new(pup_frente.outputs["Value"], mix_pup.inputs["Factor"])
    nt.links.new(iris_vivo.outputs["Vector"], mix_pup.inputs["A"])
    nt.links.new(mix_pup.outputs["Result"], bsdf.inputs["Base Color"])
    return m


def material_delineado_ojo(nombre: str, rgb: tuple) -> bpy.types.Material:
    """Pigmento oscuro natural del borde palpebral (delineado felino que enmarca el ojo)."""
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    return m


def material_trufa(nombre: str, rgb: tuple, borde_rgb: tuple | None = None) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.40
    bsdf.inputs["Specular IOR Level"].default_value = 0.26
    bsdf.inputs["Coat Weight"].default_value = 0.16
    bsdf.inputs["Coat Roughness"].default_value = 0.26
    bsdf.inputs["Subsurface Weight"].default_value = 0.12

    if borde_rgb is not None:
        # Trufa bicolor tabby/torbie: centro terracota con contorno inferior y fosas nasales negros
        attr = _nodo(nt, "ShaderNodeAttribute", attribute_name="coat_pos")
        sep_t = _nodo(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(attr.outputs["Vector"], sep_t.inputs["Vector"])
        sub = _nodo(nt, "ShaderNodeVectorMath", operation="SUBTRACT")
        nt.links.new(attr.outputs["Vector"], sub.inputs[0])
        sub.inputs[1].default_value = (0.0, -0.281, 0.2935)
        dist = _nodo(nt, "ShaderNodeVectorMath", operation="LENGTH")
        nt.links.new(sub.outputs["Vector"], dist.inputs[0])
        m_rad = _map_suave(nt, 0.0017, 0.0038, 0.0, 1.0)
        nt.links.new(dist.outputs["Value"], m_rad.inputs["Value"])
        m_inf = _map_suave(nt, 0.2905, 0.2925, 0.85, 0.0)
        nt.links.new(sep_t.outputs["Z"], m_inf.inputs["Value"])
        m_borde = _nodo(nt, "ShaderNodeMath", operation="MAXIMUM")
        nt.links.new(m_rad.outputs["Result"], m_borde.inputs[0])
        nt.links.new(m_inf.outputs["Result"], m_borde.inputs[1])
        mix_t = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_t.inputs["A"].default_value = (*rgb, 1.0)
        mix_t.inputs["B"].default_value = (*borde_rgb, 1.0)
        nt.links.new(m_borde.outputs["Value"], mix_t.inputs["Factor"])
        nt.links.new(mix_t.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)

    ruido = _nodo(nt, "ShaderNodeTexNoise", Scale=700.0, Detail=8.0)
    bump = _nodo(nt, "ShaderNodeBump", Strength=0.22, Distance=0.0005)
    nt.links.new(_nodo(nt, "ShaderNodeTexCoord").outputs["Object"], ruido.inputs["Vector"])
    nt.links.new(ruido.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def material_interior_oreja(nombre: str, cfg: dict) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if "oreja_in" in cfg:
        # Degradado suave en la concha: centro rosado-taupe cálido que se funde hacia el tono del manto
        # en el borde superior/externo para evitar un corte poligonal duro tipo pegatina
        attr = _nodo(nt, "ShaderNodeAttribute", attribute_name="coat_pos")
        sep_e = _nodo(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(attr.outputs["Vector"], sep_e.inputs["Vector"])
        m_top = _map_suave(nt, 0.354, 0.370, 0.0, 0.65)
        nt.links.new(sep_e.outputs["Z"], m_top.inputs["Value"])
        mix_e = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_e.inputs["A"].default_value = (*cfg["oreja_in"], 1.0)
        mix_e.inputs["B"].default_value = (*cfg["claro"], 1.0)
        nt.links.new(m_top.outputs["Result"], mix_e.inputs["Factor"])
        nt.links.new(mix_e.outputs["Result"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.84
        bsdf.inputs["Subsurface Weight"].default_value = 0.20
        bsdf.inputs["Specular IOR Level"].default_value = 0.06
        return m
    c, o = cfg["claro"], cfg["oscuro"]
    lum = 0.3 * c[0] + 0.6 * c[1] + 0.1 * c[2]
    f_rosa = min(0.48, 0.15 + lum * 0.78)
    base = (
        0.36 * f_rosa + (c[0] * 0.55 + o[0] * 0.45) * (1.0 - f_rosa),
        0.20 * f_rosa + (c[1] * 0.55 + o[1] * 0.45) * (1.0 - f_rosa),
        0.19 * f_rosa + (c[2] * 0.55 + o[2] * 0.45) * (1.0 - f_rosa),
        1.0,
    )
    bsdf.inputs["Base Color"].default_value = tuple(v * 0.62 for v in base[:3]) + (1.0,)
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Subsurface Weight"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.08
    return m


def material_almohadillas(nombre: str, rgb: tuple, rosa_rgb: tuple | None = None) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    if rosa_rgb is not None:
        # Almohadillas bicolor negro + rosado típicas de gatas torbie/carey
        attr = _nodo(nt, "ShaderNodeAttribute", attribute_name="coat_pos")
        manchas = _nodo(nt, "ShaderNodeTexNoise", Scale=115.0, Detail=4.0, Roughness=0.55)
        nt.links.new(attr.outputs["Vector"], manchas.inputs["Vector"])
        m_rosa = _map_suave(nt, 0.50, 0.64, 0.0, 1.0)
        nt.links.new(manchas.outputs["Fac"], m_rosa.inputs["Value"])
        mix_a = _nodo(nt, "ShaderNodeMix", data_type="RGBA")
        mix_a.inputs["A"].default_value = (*rgb, 1.0)
        mix_a.inputs["B"].default_value = (*rosa_rgb, 1.0)
        nt.links.new(m_rosa.outputs["Result"], mix_a.inputs["Factor"])
        nt.links.new(mix_a.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.64
    ruido = _nodo(nt, "ShaderNodeTexNoise", Scale=450.0, Detail=6.0)
    bump = _nodo(nt, "ShaderNodeBump", Strength=0.25, Distance=0.0008)
    nt.links.new(_nodo(nt, "ShaderNodeTexCoord").outputs["Object"], ruido.inputs["Vector"])
    nt.links.new(ruido.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def material_boca(nombre: str) -> bpy.types.Material:
    """Interior de la boca según `boca_prof` (0 = borde del labio, 1 = garganta): labio interior
    pigmentado, encía y paladar rosados y húmedos, y la garganta oscura."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.30
    bsdf.inputs["Coat Weight"].default_value = 0.50
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    bsdf.inputs["Subsurface Weight"].default_value = 0.15
    prof = _nodo(nt, "ShaderNodeAttribute", attribute_name="boca_prof")
    rampa = _nodo(nt, "ShaderNodeValToRGB")
    e = rampa.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0.030, 0.022, 0.022, 1.0)   # borde del labio, pigmentado
    e[1].position, e[1].color = 1.0, (0.050, 0.012, 0.016, 1.0)   # garganta
    e.new(0.18).color = (0.070, 0.040, 0.040, 1.0)
    e.new(0.30).color = (0.700, 0.360, 0.380, 1.0)                # encía rosada
    e.new(0.55).color = (0.560, 0.230, 0.260, 1.0)                # paladar y piso
    e.new(0.85).color = (0.200, 0.050, 0.060, 1.0)
    nt.links.new(prof.outputs["Fac"], rampa.inputs["Fac"])
    nt.links.new(rampa.outputs["Color"], bsdf.inputs["Base Color"])
    return m


def material_lengua(nombre: str) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.70, 0.30, 0.34, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45  # papilas: menos brillo que la mucosa
    bsdf.inputs["Coat Weight"].default_value = 0.30
    bsdf.inputs["Subsurface Weight"].default_value = 0.25
    return m


def material_dientes(nombre: str) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.90, 0.87, 0.78, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Coat Weight"].default_value = 0.35
    return m


def material_garras(nombre: str) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.82, 0.78, 0.70, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.20
    bsdf.inputs["Subsurface Weight"].default_value = 0.22
    return m


def material_bigotes(nombre: str, rgb: tuple) -> bpy.types.Material:
    """Bigotes delicados y semi-translúcidos compatibles con `s["bigotes"]` en EEVEE y Cycles."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.32
    bsdf.inputs["Specular IOR Level"].default_value = 0.40
    bsdf.inputs["Subsurface Weight"].default_value = 0.30

    # Suavizar ligeramente la punta hacia transparencia para que parezcan vibrisas finas reales
    info = _nodo(nt, "ShaderNodeHairInfo")
    punta_alpha = _nodo(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 1.0,
                                                     "To Min": 0.82, "To Max": 0.28})
    nt.links.new(info.outputs["Intercept"], punta_alpha.inputs["Value"])

    attr = _nodo(nt, "ShaderNodeAttribute", attribute_type="VIEW_LAYER", attribute_name="bigotes")
    if "bigotes" not in bpy.context.scene:
        bpy.context.scene["bigotes"] = 1.0
    fac_op = _nodo(nt, "ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(attr.outputs["Fac"], fac_op.inputs[0])
    nt.links.new(punta_alpha.outputs["Result"], fac_op.inputs[1])

    mezcla = _nodo(nt, "ShaderNodeMixShader")
    transp = _nodo(nt, "ShaderNodeBsdfTransparent")
    nt.links.new(fac_op.outputs["Value"], mezcla.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mezcla.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mezcla.inputs[2])
    nt.links.new(mezcla.outputs["Shader"], nt.nodes["Material Output"].inputs["Surface"])
    return m


def aplicar_materiales(partes_malla: dict, arm_obj: bpy.types.Object,
                       preset: str = "ATIGRADO_NARANJA", overrides: dict | None = None) -> dict:
    """Crea y asigna todos los materiales y sincroniza `coat_pos`."""
    cfg = dict(PRESETS[preset])
    if overrides:
        cfg.update(overrides)

    cuerpo = partes_malla["cuerpo"]
    if "coat_pos" in cuerpo.data.attributes:
        cuerpo.data.attributes.remove(cuerpo.data.attributes["coat_pos"])
    attr = cuerpo.data.attributes.new("coat_pos", "FLOAT_VECTOR", "POINT")
    # `coat_pos` en el espacio v1: las máscaras del manto están escritas ahí
    coords = [c for v in cuerpo.data.vertices for c in A.ref(v.co)]
    attr.data.foreach_set("vector", coords)
    if "franja" in cuerpo.data.attributes:
        cuerpo.data.attributes.remove(cuerpo.data.attributes["franja"])
    attr_f = cuerpo.data.attributes.new("franja", "FLOAT", "POINT")
    attr_f.data.foreach_set("value", [A.franja(v.co) for v in cuerpo.data.vertices])

    mat_piel = material_pelaje(f"Piel_{preset}", cfg, piel=True)
    mat_pelo = material_pelaje(f"Pelaje_{preset}", cfg, piel=False)
    mat_trufa = material_trufa(f"Trufa_{preset}", cfg["trufa"], cfg.get("trufa_borde"))
    mat_oreja = material_interior_oreja(f"OrejaIn_{preset}", cfg)
    mat_alm = material_almohadillas(f"Almohadillas_{preset}", cfg["almohadillas"], cfg.get("almohadillas_rosa"))
    mat_boca = material_boca(f"Boca_{preset}")
    mat_lengua = material_lengua(f"Lengua_{preset}")
    mat_delin = material_delineado_ojo(f"Delineado_{preset}", cfg.get("delineado", (0.03, 0.02, 0.015)))
    mat_ojo = material_ojo(f"Ojo_{preset}", cfg["iris"], arm_obj)
    mat_dientes = material_dientes(f"Dientes_{preset}")
    mat_garras = material_garras(f"Garras_{preset}")
    mat_bigotes = material_bigotes(f"Bigotes_{preset}", cfg["bigotes"])

    slots = [mat_piel, mat_trufa, mat_oreja, mat_alm, mat_boca, mat_delin]
    while len(cuerpo.data.materials) < len(slots):
        cuerpo.data.materials.append(None)
    for i, m in enumerate(slots):
        cuerpo.data.materials[i] = m

    for obj, mat in [
        (partes_malla["ojo_l"], mat_ojo),
        (partes_malla["ojo_r"], mat_ojo),
        (partes_malla["lengua"], mat_lengua),
        (partes_malla["dientes"], mat_dientes),
        (partes_malla["dientes_inf"], mat_dientes),
    ]:
        obj.data.materials.clear()
        obj.data.materials.append(mat)

    for g_obj in partes_malla["garras"].values():
        g_obj.data.materials.clear()
        g_obj.data.materials.append(mat_garras)

    tuerta = cfg.get("tuerta")
    arm_obj["tuerta_L"] = 1.0 if tuerta == "L" else 0.0
    arm_obj["tuerta_R"] = 1.0 if tuerta == "R" else 0.0
    partes_malla["ojo_l"].hide_render = (tuerta == "L")
    partes_malla["ojo_l"].hide_viewport = (tuerta == "L")
    partes_malla["ojo_r"].hide_render = (tuerta == "R")
    partes_malla["ojo_r"].hide_viewport = (tuerta == "R")
    arm_obj.update_tag()
    if cuerpo.data.shape_keys:
        cuerpo.data.shape_keys.update_tag()

    return {
        "cfg": cfg,
        "piel": mat_piel,
        "pelaje": mat_pelo,
        "ojo": mat_ojo,
        "bigotes": mat_bigotes,
    }
