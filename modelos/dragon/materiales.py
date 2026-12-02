"""Materiales PBR realistas del Dragón Chino (Lóng / 龍) para Blender 5.x (EEVEE y Cycles).

Características clave:
- **Escamas imbricadas direccionales (estilo carpa koi / dragón chino):** construidas en Shader
  Nodes usando los atributos continuos `dragon_s` y `dragon_theta` (filas alternadas en ladrillo
  de arcos semicirculares solapados hacia la cola), con domo convexo, surco oscuro mate, variación
  tonal por escama, iridiscencia especular sutil y micro-estrías de queratina.
- **Placas ventrales (*scutes*):** escudos transversales solapados a lo largo de garganta y vientre.
- **Ojo reptiliano animado:** iris radial fibroso, anillo limbal oscuro, córnea húmeda y pupila de
  ranura vertical dilatable controlada por driver `arm["pupil_dilation"]`.
- **Garganta incandescente (`Garganta_Fuego`):** responde al driver `arm["throat_glow"]` para
  iluminar la boca y los dientes desde adentro al cargar el aliento de fuego.
- **4 Presets intercambiables:** `IMPERIAL_ESMERALDA`, `OBSIDIANA_BRASA`, `CARMIN_IMPERIAL` y
  `AZUR_CELESTE`.
"""
import bpy

from .rig import agregar_driver_prop

PRESETS = {
    "IMPERIAL_ESMERALDA": {
        "escama_base":   (0.022, 0.115, 0.068),   # jade / esmeralda oscuro profundo
        "escama_claro":  (0.065, 0.245, 0.125),   # reflejo esmeralda en el domo
        "escama_lomo":   (0.010, 0.052, 0.036),   # dorsal más oscuro blindado
        "escama_surco":  (0.005, 0.018, 0.014),   # surco profundo
        "vientre_base":  (0.380, 0.275, 0.115),   # dorado antiguo / ocre imperial
        "vientre_surco": (0.110, 0.065, 0.022),
        "cuerno_base":   (0.085, 0.065, 0.045),
        "cuerno_punta":  (0.460, 0.390, 0.275),
        "espina_color":  (0.280, 0.195, 0.085),   # bronce/ámbar queratinoso
        "melena_raiz":   (0.025, 0.022, 0.020),
        "melena_punta":  (0.185, 0.095, 0.032),   # puntas cobrizas/doradas
        "bigote_color":  (0.380, 0.310, 0.180),
        "ojo_iris_in":   (0.850, 0.520, 0.055),   # ámbar dorado ardiente
        "ojo_iris_out":  (0.320, 0.085, 0.008),
        "metal_irid":    0.22,
    },
    "OBSIDIANA_BRASA": {
        "escama_base":   (0.032, 0.036, 0.028),   # carbón / oliva oscuro (paleta las-gatas-y-el-dragon!)
        "escama_claro":  (0.075, 0.078, 0.058),
        "escama_lomo":   (0.014, 0.015, 0.012),
        "escama_surco":  (0.005, 0.005, 0.004),
        "vientre_base":  (0.240, 0.165, 0.088),   # ocre ahumado
        "vientre_surco": (0.065, 0.042, 0.020),
        "cuerno_base":   (0.045, 0.038, 0.032),
        "cuerno_punta":  (0.250, 0.210, 0.155),
        "espina_color":  (0.120, 0.085, 0.055),
        "melena_raiz":   (0.015, 0.014, 0.014),
        "melena_punta":  (0.160, 0.055, 0.020),   # destello brasa
        "bigote_color":  (0.240, 0.195, 0.135),
        "ojo_iris_in":   (0.820, 0.380, 0.025),   # ámbar-fuego
        "ojo_iris_out":  (0.260, 0.045, 0.004),
        "metal_irid":    0.18,
    },
    "CARMIN_IMPERIAL": {
        "escama_base":   (0.220, 0.024, 0.018),   # rojo laca imperial profundo
        "escama_claro":  (0.420, 0.068, 0.028),
        "escama_lomo":   (0.085, 0.010, 0.008),
        "escama_surco":  (0.025, 0.004, 0.004),
        "vientre_base":  (0.450, 0.310, 0.100),   # oro imperial
        "vientre_surco": (0.140, 0.075, 0.020),
        "cuerno_base":   (0.075, 0.052, 0.035),
        "cuerno_punta":  (0.500, 0.420, 0.270),
        "espina_color":  (0.360, 0.240, 0.070),
        "melena_raiz":   (0.030, 0.012, 0.010),
        "melena_punta":  (0.320, 0.130, 0.025),
        "bigote_color":  (0.460, 0.350, 0.160),
        "ojo_iris_in":   (0.950, 0.680, 0.080),   # oro brillante
        "ojo_iris_out":  (0.420, 0.140, 0.010),
        "metal_irid":    0.26,
    },
    "AZUR_CELESTE": {
        "escama_base":   (0.018, 0.072, 0.165),   # azul prusia / zafiro
        "escama_claro":  (0.045, 0.190, 0.285),   # reflejo turquesa
        "escama_lomo":   (0.008, 0.028, 0.078),
        "escama_surco":  (0.004, 0.012, 0.030),
        "vientre_base":  (0.380, 0.365, 0.295),   # marfil-plata
        "vientre_surco": (0.120, 0.115, 0.095),
        "cuerno_base":   (0.060, 0.070, 0.085),
        "cuerno_punta":  (0.480, 0.460, 0.390),
        "espina_color":  (0.220, 0.280, 0.320),
        "melena_raiz":   (0.018, 0.028, 0.055),
        "melena_punta":  (0.180, 0.320, 0.380),
        "bigote_color":  (0.420, 0.440, 0.420),
        "ojo_iris_in":   (0.750, 0.620, 0.140),
        "ojo_iris_out":  (0.240, 0.140, 0.018),
        "metal_irid":    0.28,
    },
}


def _n(nt, tipo, **kwargs):
    node = nt.nodes.new(tipo)
    for k, v in kwargs.items():
        if k in node.inputs:
            node.inputs[k].default_value = v
        else:
            setattr(node, k, v)
    return node


def _math(nt, op, a=None, b=None, clamp=False):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    if a is not None:
        if isinstance(a, (int, float)):
            m.inputs[0].default_value = float(a)
        else:
            nt.links.new(a, m.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)):
            m.inputs[1].default_value = float(b)
        else:
            nt.links.new(b, m.inputs[1])
    return m.outputs["Value"]


def _mix_rgb(nt, fac, col_a, col_b, blend="MIX"):
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = blend
    mx.clamp_factor = True
    if isinstance(fac, (int, float)):
        mx.inputs["Factor"].default_value = float(fac)
    else:
        nt.links.new(fac, mx.inputs["Factor"])
    if isinstance(col_a, tuple):
        mx.inputs["A"].default_value = (*col_a, 1.0)
    else:
        nt.links.new(col_a, mx.inputs["A"])
    if isinstance(col_b, tuple):
        mx.inputs["B"].default_value = (*col_b, 1.0)
    else:
        nt.links.new(col_b, mx.inputs["B"])
    return mx.outputs["Result"]


def _patron_escamas_imbricadas(nt, u_sock, v_sock):
    """Construye un patrón matemático de escamas imbricadas estilo carpa koi / dragón chino.

    Evalúa 2 capas de filas alternadas en patrón de tejas (fila actual + fila delantera desplazada
    0.5 en v), devolviendo `(altura_escama, mascara_surco, semilla_celda)`.
    Cada escama es una semicúpula redondeada en forma de abanico/gota orientada hacia la cola (+u).
    """
    def _capa_teja(u_in, v_in, shift_u=0.0, shift_v=0.0):
        uu = _math(nt, "ADD", u_in, shift_u) if shift_u else u_in
        vv = _math(nt, "ADD", v_in, shift_v) if shift_v else v_in
        fu = _math(nt, "FRACT", uu)               # [0..1) a lo largo de la escama (0=base, 1=borde libre)
        fv_raw = _math(nt, "FRACT", vv)
        fv = _math(nt, "SUBTRACT", fv_raw, 0.5)   # [-0.5..0.5] centrado en el eje de la escama
        # Distancia al centro del arco circular de la escama (centro en u=0.20, v=0)
        du = _math(nt, "SUBTRACT", fu, 0.22)
        du2 = _math(nt, "MULTIPLY", du, du)
        dv_s = _math(nt, "MULTIPLY", fv, 1.18)    # ligeramente puntiaguda en abanico
        dv2 = _math(nt, "MULTIPLY", dv_s, dv_s)
        r = _math(nt, "SQRT", _math(nt, "ADD", du2, dv2))
        # Perfil de domo de la escama: 1 en el centro, cae suavemente a 0 en el borde r=0.56
        mr = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.56, "To Min": 1.0, "To Max": 0.0})
        mr.clamp = True
        nt.links.new(r, mr.inputs["Value"])
        domo = _math(nt, "POWER", mr.outputs["Result"], 0.65, clamp=True)
        # Inclinación imbricada: la escama sube suavemente hacia su borde posterior libre (+fu)
        rampa = _math(nt, "ADD", 0.55, _math(nt, "MULTIPLY", fu, 0.45))
        h = _math(nt, "MULTIPLY", domo, rampa)
        # Identificador pseudoaleatorio de celda (floor(uu), floor(vv)) para variación tonal por escama
        iu = _math(nt, "FLOOR", uu)
        iv = _math(nt, "FLOOR", vv)
        comb = _n(nt, "ShaderNodeCombineXYZ")
        nt.links.new(iu, comb.inputs["X"])
        nt.links.new(iv, comb.inputs["Y"])
        wn = _n(nt, "ShaderNodeTexWhiteNoise")
        nt.links.new(comb.outputs["Vector"], wn.inputs["Vector"])
        return h, mr.outputs["Result"], wn.outputs["Value"]

    h1, m1, id1 = _capa_teja(u_sock, v_sock, 0.0, 0.0)
    h2, m2, id2 = _capa_teja(u_sock, v_sock, 0.5, 0.5)

    # Combinar las dos capas de tejas solapadas: gana la escama más alta en cada punto
    altura = _math(nt, "MAXIMUM", h1, h2)
    mascara = _math(nt, "MAXIMUM", m1, m2)
    gana1 = _math(nt, "GREATER_THAN", h1, h2)
    celda_id = _math(nt, "ADD", _math(nt, "MULTIPLY", id1, gana1),
                     _math(nt, "MULTIPLY", id2, _math(nt, "SUBTRACT", 1.0, gana1)))
    return altura, mascara, celda_id


def _crear_mat_escamas(cfg: dict) -> bpy.types.Material:
    """Material principal de escamas imbricadas direccionales PBR del Dragón Chino."""
    m = bpy.data.materials.new("Escamas_Cuerpo")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    # Coordenadas continuas del cuerpo en reposo (`dragon_s`, `dragon_theta`, `dragon_region`)
    att_s = _n(nt, "ShaderNodeAttribute", attribute_name="dragon_s").outputs["Fac"]
    att_th = _n(nt, "ShaderNodeAttribute", attribute_name="dragon_theta").outputs["Fac"]
    att_reg = _n(nt, "ShaderNodeAttribute", attribute_name="dragon_region").outputs["Fac"]
    att_rest = _n(nt, "ShaderNodeAttribute", attribute_name="rest_position").outputs["Vector"]

    # Ruido orgánico suave sobre rest_position para que las filas de escamas respiren naturalmente
    ruido_org = _n(nt, "ShaderNodeTexNoise", Scale=3.2, Detail=3.0)
    nt.links.new(att_rest, ruido_org.inputs["Vector"])
    jitter = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", ruido_org.outputs["Fac"], 0.5), 0.35)

    # Escala de escamas diferenciada por región:
    # - Cuerpo/cuello/cola (reg=0): escamas imbricadas koi grandes y legibles (128 x 32)
    # - Cabeza (reg=1) y manitos (reg=2): placas reptilianas 3D orgánicas en `rest_position`
    #   (evita convergencia polar en la punta del hocico y da placas cefálicas hiperrealistas!)
    es_cab_o_ext = _math(nt, "GREATER_THAN", att_reg, 0.5)
    es_ext = _math(nt, "GREATER_THAN", att_reg, 1.5)

    u_cuerpo = _math(nt, "ADD", _math(nt, "MULTIPLY", att_s, 128.0), jitter)
    v_cuerpo = _math(nt, "ADD", _math(nt, "MULTIPLY", att_th, 32.0), jitter)
    h_cuerpo, m_cuerpo, id_cuerpo = _patron_escamas_imbricadas(nt, u_cuerpo, v_cuerpo)

    # Placas cefálicas y escamas de manitos en 3D (Voronoi orgánico deformado por ruido suave)
    def_v = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    nt.links.new(ruido_org.outputs["Color"], def_v.inputs[0])
    def_v.inputs[1].default_value = (0.014, 0.014, 0.014)
    nt.links.new(att_rest, def_v.inputs[2])

    # Escala 38 en extremidades, 44 en cabeza (placas bien definidas sin líneas estiradas!)
    escala_3d = _math(nt, "ADD", 44.0, _math(nt, "MULTIPLY", es_ext, -6.0))
    vor_ext = _n(nt, "ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    nt.links.new(def_v.outputs["Vector"], vor_ext.inputs["Vector"])
    nt.links.new(escala_3d, vor_ext.inputs["Scale"])
    m_ext = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.14, "To Min": 0.0, "To Max": 1.0})
    m_ext.clamp = True
    nt.links.new(vor_ext.outputs["Distance"], m_ext.inputs["Value"])

    vor_f1 = _n(nt, "ShaderNodeTexVoronoi", feature="F1")
    nt.links.new(def_v.outputs["Vector"], vor_f1.inputs["Vector"])
    nt.links.new(escala_3d, vor_f1.inputs["Scale"])
    domo_ext = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.72, "To Min": 1.0, "To Max": 0.0})
    domo_ext.clamp = True
    nt.links.new(vor_f1.outputs["Distance"], domo_ext.inputs["Value"])
    h_ext = _math(nt, "MULTIPLY", m_ext.outputs["Result"], domo_ext.outputs["Result"])

    # Mezclar cuerpo/cuello/cola (imbricado koi) con cabeza y manitos (placas 3D reptilianas)
    inv_3d = _math(nt, "SUBTRACT", 1.0, es_cab_o_ext)
    altura = _math(nt, "ADD", _math(nt, "MULTIPLY", h_cuerpo, inv_3d),
                   _math(nt, "MULTIPLY", h_ext, es_cab_o_ext))
    surco_m = _math(nt, "ADD", _math(nt, "MULTIPLY", m_cuerpo, inv_3d),
                    _math(nt, "MULTIPLY", m_ext.outputs["Result"], es_cab_o_ext))

    # Coloración multicapa realista:
    # 1) Gradiente dorsal oscuro -> flanco base -> destello claro en domo de cada escama
    grad_dorsal = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.42, "To Min": 0.0, "To Max": 1.0})
    grad_dorsal.clamp = True
    nt.links.new(att_th, grad_dorsal.inputs["Value"])
    col_zona = _mix_rgb(nt, grad_dorsal.outputs["Result"], cfg["escama_lomo"], cfg["escama_base"])

    # 2) Destello luminoso en el domo + variación orgánica por escama individual
    fac_brillo = _math(nt, "MULTIPLY", altura, _math(nt, "ADD", 0.55, _math(nt, "MULTIPLY", id_cuerpo, 0.55)), clamp=True)
    col_escama = _mix_rgb(nt, fac_brillo, col_zona, cfg["escama_claro"])

    # 3) Manchas macro naturales a lo largo del cuerpo (evita look plástico uniforme)
    macro = _n(nt, "ShaderNodeTexNoise", Scale=1.8, Detail=5.0)
    nt.links.new(att_rest, macro.inputs["Vector"])
    tono_macro = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.25, "From Max": 0.75, "To Min": 0.72, "To Max": 1.25})
    nt.links.new(macro.outputs["Fac"], tono_macro.inputs["Value"])
    col_var = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(col_escama, col_var.inputs[0])
    nt.links.new(tono_macro.outputs["Result"], col_var.inputs["Scale"])

    # 4) Oscurecer el surco entre escamas para contraste escultural nítido
    borde_suave = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.28, "To Min": 0.0, "To Max": 1.0})
    borde_suave.clamp = True
    nt.links.new(surco_m, borde_suave.inputs["Value"])
    col_final = _mix_rgb(nt, borde_suave.outputs["Result"], cfg["escama_surco"], col_var.outputs["Vector"])
    nt.links.new(col_final, bsdf.inputs["Base Color"])

    # Rugosidad: domo satinado-iridiscente (0.28), surco mate (0.72)
    rug = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 1.0, "To Min": 0.72, "To Max": 0.26})
    rug.clamp = True
    nt.links.new(borde_suave.outputs["Result"], rug.inputs["Value"])
    nt.links.new(rug.outputs["Result"], bsdf.inputs["Roughness"])

    # Iridiscencia metálica sutil solo en los domos de las escamas (como dragón imperial!)
    met = _math(nt, "MULTIPLY", altura, cfg["metal_irid"], clamp=True)
    nt.links.new(met, bsdf.inputs["Metallic"])
    bsdf.inputs["Coat Weight"].default_value = 0.28
    bsdf.inputs["Coat Roughness"].default_value = 0.18
    bsdf.inputs["Subsurface Weight"].default_value = 0.04

    # Relieve Bump 2 capas: escamas imbricadas fuertes + micro-estrías de queratina
    bump1 = _n(nt, "ShaderNodeBump", Strength=0.68, Distance=0.018)
    nt.links.new(altura, bump1.inputs["Height"])
    micro = _n(nt, "ShaderNodeTexNoise", Scale=85.0, Detail=6.0)
    nt.links.new(att_rest, micro.inputs["Vector"])
    bump2 = _n(nt, "ShaderNodeBump", Strength=0.14, Distance=0.004)
    nt.links.new(micro.outputs["Fac"], bump2.inputs["Height"])
    nt.links.new(bump1.outputs["Normal"], bump2.inputs["Normal"])
    nt.links.new(bump2.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _crear_mat_vientre(cfg: dict) -> bpy.types.Material:
    """Placas ventrales transversales (*scutes*) solapadas de garganta, pecho, vientre y cola."""
    m = bpy.data.materials.new("Placas_Ventrales")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    att_s = _n(nt, "ShaderNodeAttribute", attribute_name="dragon_s").outputs["Fac"]
    att_rest = _n(nt, "ShaderNodeAttribute", attribute_name="rest_position").outputs["Vector"]

    # 72 escudos ventrales en diente de sierra suave a lo largo del eje
    fase = _math(nt, "FRACT", _math(nt, "MULTIPLY", att_s, 72.0))
    surco = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 0.14, "To Min": 0.0, "To Max": 1.0})
    surco.clamp = True
    nt.links.new(fase, surco.inputs["Value"])
    # Domo asimétrico de cada placa ventral
    perfil = _math(nt, "MULTIPLY", surco.outputs["Result"], _math(nt, "ADD", 0.55, _math(nt, "MULTIPLY", fase, 0.45)))

    ruido = _n(nt, "ShaderNodeTexNoise", Scale=18.0, Detail=5.0)
    nt.links.new(att_rest, ruido.inputs["Vector"])
    col_var = _mix_rgb(nt, ruido.outputs["Fac"], cfg["vientre_base"],
                       tuple(min(1.0, c * 1.22) for c in cfg["vientre_base"]))
    col_fin = _mix_rgb(nt, surco.outputs["Result"], cfg["vientre_surco"], col_var)
    nt.links.new(col_fin, bsdf.inputs["Base Color"])

    rug = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.0, "From Max": 1.0, "To Min": 0.78, "To Max": 0.36})
    nt.links.new(surco.outputs["Result"], rug.inputs["Value"])
    nt.links.new(rug.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Coat Weight"].default_value = 0.18
    bsdf.inputs["Subsurface Weight"].default_value = 0.06

    b1 = _n(nt, "ShaderNodeBump", Strength=0.55, Distance=0.015)
    nt.links.new(perfil, b1.inputs["Height"])
    b2 = _n(nt, "ShaderNodeBump", Strength=0.12, Distance=0.004)
    nt.links.new(ruido.outputs["Fac"], b2.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b2.inputs["Normal"])
    nt.links.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _crear_mat_ojo(cfg: dict, arm_obj: bpy.types.Object) -> bpy.types.Material:
    """Ojo reptiliano con iris fibroso radial, anillo limbal y pupila vertical dilatable por driver."""
    m = bpy.data.materials.new("Ojo_Dragon")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]

    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]
    norm = _n(nt, "ShaderNodeVectorMath", operation="NORMALIZE")
    nt.links.new(tc, norm.inputs[0])
    xyz = _n(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(norm.outputs["Vector"], xyz.inputs["Vector"])

    # Distancia radial del iris (en el plano XY frontal, +Z es la dirección de mirada)
    x2 = _math(nt, "MULTIPLY", xyz.outputs["X"], xyz.outputs["X"])
    y2 = _math(nt, "MULTIPLY", xyz.outputs["Y"], xyz.outputs["Y"])
    r_iris = _math(nt, "SQRT", _math(nt, "ADD", x2, y2))

    # Vetas radiales fibrosas del iris
    ang_dir = _n(nt, "ShaderNodeCombineXYZ")
    inv_r = _math(nt, "DIVIDE", 1.0, _math(nt, "ADD", r_iris, 0.02))
    nt.links.new(_math(nt, "MULTIPLY", xyz.outputs["X"], inv_r), ang_dir.inputs["X"])
    nt.links.new(_math(nt, "MULTIPLY", xyz.outputs["Y"], inv_r), ang_dir.inputs["Y"])
    nt.links.new(_math(nt, "MULTIPLY", r_iris, 0.35), ang_dir.inputs["Z"])
    fibras = _n(nt, "ShaderNodeTexNoise", Scale=9.5, Detail=6.0)
    nt.links.new(ang_dir.outputs["Vector"], fibras.inputs["Vector"])

    # Rampa radial del iris: dorado intenso en centro -> naranja oscuro -> anillo limbal negro
    ramp = _n(nt, "ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.12, (*cfg["ojo_iris_in"], 1.0)
    el[1].position, el[1].color = 0.88, (0.015, 0.008, 0.004, 1.0)
    el.new(0.58).color = (*cfg["ojo_iris_out"], 1.0)
    el.new(0.78).color = (0.045, 0.015, 0.004, 1.0)
    nt.links.new(r_iris, ramp.inputs["Fac"])

    iris_vet = _mix_rgb(nt, 0.42, ramp.outputs["Color"], fibras.outputs["Color"], blend="MULTIPLY")
    # Resplandor de fibras brillantes alrededor de la pupila
    col_iris = _mix_rgb(nt, _math(nt, "MULTIPLY", fibras.outputs["Fac"], 0.35), iris_vet, cfg["ojo_iris_in"])

    # Pupila de ranura vertical dilatable: `pupil_dilation` en [0..1] controla el factor de compresión en X
    # 0.0 -> factor X = 5.5 (rendija vertical muy afilada de reptil)
    # 1.0 -> factor X = 1.15 (pupila grande redonda en penumbra/sorpresa)
    v_dil = _n(nt, "ShaderNodeValue")
    v_dil.outputs[0].default_value = float(arm_obj.get("pupil_dilation", 0.25))
    agregar_driver_prop(arm_obj, v_dil.outputs[0], "default_value", "pupil_dilation")

    fx = _math(nt, "ADD", 5.5, _math(nt, "MULTIPLY", v_dil.outputs[0], -4.35))
    px = _math(nt, "MULTIPLY", xyz.outputs["X"], fx)
    py = _math(nt, "MULTIPLY", xyz.outputs["Y"], 0.92)
    r_pup = _math(nt, "SQRT", _math(nt, "ADD", _math(nt, "MULTIPLY", px, px), _math(nt, "MULTIPLY", py, py)))
    # Solo en el hemisferio frontal (Z > 0)
    frente = _math(nt, "GREATER_THAN", xyz.outputs["Z"], 0.0)
    m_pup_raw = _n(nt, "ShaderNodeMapRange", **{"From Min": 0.34, "From Max": 0.41, "To Min": 1.0, "To Max": 0.0})
    m_pup_raw.clamp = True
    nt.links.new(r_pup, m_pup_raw.inputs["Value"])
    m_pup = _math(nt, "MULTIPLY", m_pup_raw.outputs["Result"], frente)

    col_final = _mix_rgb(nt, m_pup, col_iris, (0.0, 0.0, 0.0))
    nt.links.new(col_final, bsdf.inputs["Base Color"])
    nt.links.new(col_final, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.22
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    return m


def _crear_mat_garganta_fuego(arm_obj: bpy.types.Object) -> bpy.types.Material:
    """Interior profundo de la garganta: oscuro en reposo, incandescente al subir `throat_glow`."""
    m = bpy.data.materials.new("Garganta_Fuego")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.09, 0.018, 0.014, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.65

    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]
    ruido = _n(nt, "ShaderNodeTexNoise", Scale=12.0, Detail=5.0)
    nt.links.new(tc, ruido.inputs["Vector"])
    ramp = _n(nt, "ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.25, (0.95, 0.12, 0.01, 1.0)
    el[1].position, el[1].color = 0.78, (1.0, 0.72, 0.18, 1.0)
    nt.links.new(ruido.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])

    v_glow = _n(nt, "ShaderNodeValue")
    v_glow.outputs[0].default_value = float(arm_obj.get("throat_glow", 0.0))
    agregar_driver_prop(arm_obj, v_glow.outputs[0], "default_value", "throat_glow")
    em = _math(nt, "MULTIPLY", v_glow.outputs[0], 14.0)
    nt.links.new(em, bsdf.inputs["Emission Strength"])
    return m


def _crear_mat_queratina(nombre: str, col_base: tuple, col_punta: tuple, rug=0.34) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]
    ruido = _n(nt, "ShaderNodeTexNoise", Scale=14.0, Detail=6.0)
    nt.links.new(tc, ruido.inputs["Vector"])
    col = _mix_rgb(nt, ruido.outputs["Fac"], col_base, col_punta)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rug
    bsdf.inputs["Coat Weight"].default_value = 0.15
    b = _n(nt, "ShaderNodeBump", Strength=0.25, Distance=0.008)
    nt.links.new(ruido.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _crear_mat_dientes() -> bpy.types.Material:
    m = bpy.data.materials.new("Dientes_Dragon")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]
    ruido = _n(nt, "ShaderNodeTexNoise", Scale=28.0, Detail=4.0)
    nt.links.new(tc, ruido.inputs["Vector"])
    col = _mix_rgb(nt, ruido.outputs["Fac"], (0.62, 0.56, 0.42), (0.86, 0.82, 0.70))
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.16
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Subsurface Weight"].default_value = 0.08
    return m


def _crear_mat_boca_humeda(nombre: str, color: tuple, rug=0.18) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    tc = _n(nt, "ShaderNodeTexCoord").outputs["Object"]
    ruido = _n(nt, "ShaderNodeTexNoise", Scale=35.0, Detail=5.0)
    nt.links.new(tc, ruido.inputs["Vector"])
    col = _mix_rgb(nt, ruido.outputs["Fac"], tuple(c * 0.72 for c in color), color)
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rug
    bsdf.inputs["Coat Weight"].default_value = 0.75
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    bsdf.inputs["Subsurface Weight"].default_value = 0.12
    b = _n(nt, "ShaderNodeBump", Strength=0.16, Distance=0.004)
    nt.links.new(ruido.outputs["Fac"], b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _crear_mat_melena(cfg: dict) -> bpy.types.Material:
    """Material de Hair Curves para melena, barba, mechones de codo y penacho caudal."""
    m = bpy.data.materials.new("Melena_Dragon")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    hi = _n(nt, "ShaderNodeHairInfo")
    col = _mix_rgb(nt, hi.outputs["Intercept"], cfg["melena_raiz"], cfg["melena_punta"])
    nt.links.new(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.22
    return m


def _crear_mat_nictitante() -> bpy.types.Material:
    m = bpy.data.materials.new("Nictitante_Dragon")
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.72, 0.76, 0.70, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Alpha"].default_value = 0.58
    bsdf.inputs["Coat Weight"].default_value = 0.90
    return m


def _crear_mat_simple(nombre: str, color: tuple, rug=0.65) -> bpy.types.Material:
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rug
    return m


def aplicar_materiales(partes: dict, arm_obj: bpy.types.Object,
                       preset: str = "IMPERIAL_ESMERALDA", overrides: dict | None = None) -> dict:
    """Crea y asigna todos los materiales PBR del dragón según el preset elegido."""
    if preset not in PRESETS:
        raise ValueError(f"Preset desconocido '{preset}'. Opciones: {list(PRESETS.keys())}")
    cfg = dict(PRESETS[preset])
    if overrides:
        cfg.update(overrides)

    m_esc = _crear_mat_escamas(cfg)
    m_vie = _crear_mat_vientre(cfg)
    m_nar = _crear_mat_simple("Narinas_Oscuras", (0.012, 0.010, 0.010), rug=0.88)
    m_boc = _crear_mat_boca_humeda("Boca_Encias", (0.16, 0.018, 0.016), rug=0.18)
    m_gar = _crear_mat_garganta_fuego(arm_obj)
    m_par = _crear_mat_simple("Borde_Parpado", cfg["escama_lomo"], rug=0.38)

    m_cue = _crear_mat_queratina("Cuernos_Dragon", cfg["cuerno_base"], cfg["cuerno_punta"], rug=0.34)
    m_esp = _crear_mat_queratina("Espinas_Dragon", cfg["escama_lomo"], cfg["espina_color"], rug=0.36)
    m_big = _crear_mat_queratina("Bigotes_Dragon", cfg["escama_lomo"], cfg["bigote_color"], rug=0.32)
    m_die = _crear_mat_dientes()
    m_len = _crear_mat_boca_humeda("Lengua_Dragon", (0.24, 0.028, 0.024), rug=0.16)
    m_ojo = _crear_mat_ojo(cfg, arm_obj)
    m_nic = _crear_mat_nictitante()
    m_grr = _crear_mat_queratina("Garras_Dragon", (0.025, 0.020, 0.018), (0.14, 0.11, 0.08), rug=0.22)
    m_mel = _crear_mat_melena(cfg)

    cuerpo = partes["cuerpo"]
    for idx, mat in enumerate((m_esc, m_vie, m_nar, m_boc, m_gar, m_par)):
        cuerpo.data.materials[idx] = mat

    def _set_unico(obj, mat):
        obj.data.materials.clear()
        obj.data.materials.append(mat)

    _set_unico(partes["cuernos"], m_cue)
    _set_unico(partes["orejas"], m_esc)
    _set_unico(partes["bigotes"], m_big)
    _set_unico(partes["espinas"], m_esp)
    _set_unico(partes["dientes_sup"], m_die)
    _set_unico(partes["dientes_inf"], m_die)
    _set_unico(partes["lengua"], m_len)
    _set_unico(partes["ojo_l"], m_ojo)
    _set_unico(partes["ojo_r"], m_ojo)
    _set_unico(partes["nict_l"], m_nic)
    _set_unico(partes["nict_r"], m_nic)
    _set_unico(partes["garras"], m_grr)

    return {
        "escamas": m_esc,
        "vientre": m_vie,
        "narinas": m_nar,
        "boca": m_boc,
        "garganta": m_gar,
        "parpado": m_par,
        "cuernos": m_cue,
        "espinas": m_esp,
        "bigotes": m_big,
        "dientes": m_die,
        "lengua": m_len,
        "ojo": m_ojo,
        "nictitante": m_nic,
        "garras": m_grr,
        "melena": m_mel,
    }
