"""Las gatas y el dragón, escena 1 (Siesta): planos 1A a 1D. El guión está en guion.md.

    ./render.sh proyectos/las-gatas-y-el-dragon                    -> render/video.mp4
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,150    -> render/cuadro-60.png, ...
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
PH = os.path.join(AQUI, "recursos", "polyhaven")
FPS, SEGUNDOS = 30, 14
ANCHO, ALTO = 1920, 1080

PORTAZO = 240  # frame en que la puerta se abre de golpe
SUSTO = 345  # frame en que las gatas levantan la cabeza

# Living de 5 x 4 m y 2,5 m de alto. Puerta principal en el muro izquierdo (x = -2.5), baño en el
# derecho (x = 2.5), ventana en el del fondo (y = 2). El pasillo y el baño son cuartos aparte.
X0, X1, Y0, Y1, H, G = -2.5, 2.5, -2.0, 2.0, 2.5, 0.12  # G: grosor de muros, piso y techo
PUERTA = (0.2, 1.1, 2.05)  # y desde, y hasta, alto
BANO = (-0.6, 0.2, 2.05)
VENTANA = (0.4, 1.9, 0.9, 2.1)  # x desde, x hasta, z desde, z hasta
ALFOMBRA = (-0.55, 0.55)


def escena(s):
    madera, muro = pbr("Piso", "wood_floor", 1.5), pbr("Muro", "beige_wall_001", 2)
    roble, lana = pbr("Roble", "oak_veneer_01", 1), pbr("Lana", "poly_wool_herringbone", 0.6)

    living = cuarto("living", X0, X1, Y0, Y1, madera, muro)
    # Pasillo y baño empiezan 2G más allá del living: sus pisos llegan justo al borde del muro.
    cuarto("pasillo", -4.6, X0 - 2 * G, -0.6, 2.2, madera, muro, sin="der")
    cuarto("baño", X1 + 2 * G, 4.4, -1.8, 0.8, madera, muro, sin="izq")
    for muro_, x, (y0, y1, alto) in ((living["izq"], X0 - G / 2, PUERTA), (living["der"], X1 + G / 2, BANO)):
        hueco(muro_, (x, (y0 + y1) / 2, (alto - 0.1) / 2), (1, y1 - y0, alto + 0.1))
    x0, x1, z0, z1 = VENTANA
    hueco(living["fondo"], ((x0 + x1) / 2, Y1 + G / 2, (z0 + z1) / 2), (x1 - x0, 1, z1 - z0))
    blanco = color("Pintura blanca", (0.8, 0.8, 0.78, 1), 0.4)
    marco_ventana(blanco)
    zocalos(blanco)

    puerta_principal = puerta("puerta principal", X0, PUERTA, roble, blanco, abre=1)
    puerta("puerta baño", X1, BANO, roble, blanco, abre=-1).rotation_euler.z = math.radians(-55)
    portazo(puerta_principal)

    caja("alfombra", (*ALFOMBRA, 0.006), (1.7, 1.1, 0.012), lana)
    importar(os.path.join(PH, "sofa_02", "sofa_02.gltf"), (-0.9, Y1 - 0.45, 0), 0)

    luces(s)
    polvo()
    negra = gata("Negra", **NEGRA, donde=(-0.8, 0.5), giro=40, fase=0, lado=1)
    cafe = gata("Café", **CAFE, donde=(-0.6, 0.66), giro=55, fase=2, lado=-1)
    oreja(negra, 176)
    s.frame_set(1)  # los keyframes del susto dejan cargada la pose alerta: se mide dormida
    cabezas = sum((a.matrix_world @ a.pose.bones["Head"].head for a in (negra, cafe)), Vector()) / 2
    # Relleno suave desde el lado de las cámaras: el sol entra por detrás y deja las caras a oscuras.
    relleno = luz("Relleno de caras", "AREA", cabezas + Vector((0.7, -0.6, 0.35)), 3, (1.0, 0.88, 0.75))
    relleno.rotation_euler = (cabezas - relleno.location).to_track_quat("-Z", "Y").to_euler()
    relleno.data.size, relleno.data.volume_factor = 0.8, 0

    iluminacion_global()
    camaras(s, cabezas)


# --- construcción --------------------------------------------------------------------------


def caja(nombre, centro, medidas, mat=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object
    o.name, o.scale = nombre, medidas
    bpy.ops.object.transform_apply(scale=True)  # coordenadas de objeto en metros: las texturas no se estiran
    if mat:
        o.data.materials.append(mat)
    return o


def cuarto(nombre, x0, x1, y0, y1, piso, muro, sin=""):
    cx, cy, lx, ly = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 + 2 * G, y1 - y0 + 2 * G
    caja(f"{nombre} piso", (cx, cy, -G / 2), (lx, ly, G), piso)
    caja(f"{nombre} techo", (cx, cy, H + G / 2), (lx, ly, G), muro)
    muros = {
        "izq": ((x0 - G / 2, cy, H / 2), (G, ly, H)),
        "der": ((x1 + G / 2, cy, H / 2), (G, ly, H)),
        "fondo": ((cx, y1 + G / 2, H / 2), (lx, G, H)),
        "frente": ((cx, y0 - G / 2, H / 2), (lx, G, H)),
    }
    return {k: caja(f"{nombre} muro {k}", *v, muro) for k, v in muros.items() if k != sin}


def hueco(muro, centro, medidas):
    """Abre un hueco en el muro con un booleano. Usa medida 1 en el eje del grosor para atravesarlo."""
    cortador = caja(f"hueco en {muro.name}", centro, medidas)
    cortador.hide_render, cortador.display_type = True, "WIRE"
    m = muro.modifiers.new("hueco", "BOOLEAN")
    m.operation, m.object = "DIFFERENCE", cortador


def marco_ventana(blanco):
    x0, x1, z0, z1 = VENTANA
    y = Y1 + G / 2
    for centro, medidas in [
        (((x0 + x1) / 2, y, z0 + 0.03), (x1 - x0, 0.06, 0.06)),
        (((x0 + x1) / 2, y, z1 - 0.03), (x1 - x0, 0.06, 0.06)),
        ((x0 + 0.03, y, (z0 + z1) / 2), (0.06, 0.06, z1 - z0)),
        ((x1 - 0.03, y, (z0 + z1) / 2), (0.06, 0.06, z1 - z0)),
        (((x0 + x1) / 2, y, (z0 + z1) / 2), (0.04, 0.05, z1 - z0)),
        ((x0 + 0.02, Y1 - 0.08, z0 - 0.02), (x1 - x0 + 0.1, 0.2, 0.04)),  # alféizar
    ]:
        caja("marco ventana", centro, medidas, blanco)


def zocalos(mat):
    """Zócalos del living, cortados donde están las puertas (y su marco de 7 cm)."""
    a, e = 0.08, 0.015
    for y in (Y0 + e / 2, Y1 - e / 2):
        caja("zócalo", (0, y, a / 2), (X1 - X0, e, a), mat)
    for x, (v0, v1, _) in ((X0 + e / 2, PUERTA), (X1 - e / 2, BANO)):
        for y0, y1 in ((Y0, v0 - 0.07), (v1 + 0.07, Y1)):
            caja("zócalo", (x, (y0 + y1) / 2, a / 2), (e, y1 - y0, a), mat)


def puerta(nombre, x_muro, vano, mat, marco, abre):
    """Puerta con bisagra en el borde y = vano[1]. abre=1 gira hacia +x (entra al living desde la izquierda)."""
    y0, y1, alto = vano
    ancho = y1 - y0
    x = x_muro + abre * 0.01  # marco del lado del living
    for centro, medidas in [
        ((x, y0 - 0.035, (alto + 0.07) / 2), (0.02, 0.07, alto + 0.07)),
        ((x, y1 + 0.035, (alto + 0.07) / 2), (0.02, 0.07, alto + 0.07)),
        ((x, (y0 + y1) / 2, alto + 0.035), (0.02, ancho + 0.14, 0.07)),
    ]:
        caja(f"marco {nombre}", centro, medidas, marco)
    bpy.ops.object.empty_add(location=(x_muro + abre * 0.03, y1, 0))
    bisagra = bpy.context.object
    bisagra.name = f"bisagra {nombre}"
    hoja = caja(nombre, (0, 0, 0), (0.045, ancho - 0.01, alto - 0.01), mat)
    manilla = caja(f"manilla {nombre}", (0, 0, 0), (0.05, 0.12, 0.02))
    manilla.data.materials.append(color("Metal", (0.6, 0.58, 0.55, 1), 0.3, metal=1))
    # Posiciones relativas a la bisagra.
    hoja.location, manilla.location = (0, -ancho / 2, alto / 2), (abre * 0.05, 0.08 - ancho, 1.0)
    hoja.parent = manilla.parent = bisagra
    return bisagra


def portazo(bisagra):
    """Dos golpes que hacen temblar la puerta y luego se abre de un golpe, rebotando contra el muro."""
    for frame, grados in [
        (220, 0), (223, 2.5), (226, 0), (229, 2), (232, 0),
        (PORTAZO, 0), (PORTAZO + 5, 108), (PORTAZO + 9, 86), (PORTAZO + 13, 97), (PORTAZO + 20, 92),
    ]:
        bisagra.rotation_euler.z = math.radians(grados)
        bisagra.keyframe_insert("rotation_euler", index=2, frame=frame)


def importar(ruta, ubicacion, giro):
    bpy.ops.import_scene.gltf(filepath=ruta)
    for o in bpy.context.selected_objects:
        if o.parent is None:
            o.location = ubicacion
            o.rotation_euler.z = math.radians(giro)


# --- luz y atmósfera ----------------------------------------------------------------------


def luces(s):
    # Cielo: la cámara lo ve con toda su fuerza por la ventana, pero ilumina poco el interior.
    w = bpy.data.worlds.new("Cielo")
    s.world = w
    nt = w.node_tree
    fondo = nt.nodes["Background"]
    hdri = nt.nodes.new("ShaderNodeTexEnvironment")
    hdri.image = bpy.data.images.load(os.path.join(PH, "cielo", "kloppenheim_06_puresky_2k.hdr"))
    camino = nt.nodes.new("ShaderNodeLightPath")
    fuerza = nt.nodes.new("ShaderNodeMath")
    fuerza.operation = "MULTIPLY_ADD"  # camara * 0.85 + 0.15
    fuerza.inputs[1].default_value, fuerza.inputs[2].default_value = 0.85, 0.15
    nt.links.new(hdri.outputs["Color"], fondo.inputs["Color"])
    nt.links.new(camino.outputs["Is Camera Ray"], fuerza.inputs[0])
    nt.links.new(fuerza.outputs["Value"], fondo.inputs["Strength"])

    # Sol de tarde que entra por la ventana y cae sobre la alfombra.
    x0, x1, z0, z1 = VENTANA
    rayo = Vector((*ALFOMBRA, 0)) - Vector(((x0 + x1) / 2, Y1, (z0 + z1) / 2))
    rayo.x += 0.15  # el parche de sol cae sobre las gatas
    sol = luz("Sol", "SUN", (0, 0, 5), 7, (1.0, 0.78, 0.55))
    sol.rotation_euler = rayo.to_track_quat("-Z", "Y").to_euler()
    sol.data.angle = math.radians(1.5)

    # Luz de cielo que entra por la ventana (relleno frío y suave).
    ventana = luz("Luz de ventana", "AREA", ((x0 + x1) / 2, Y1 - 0.25, (z0 + z1) / 2), 400, (0.75, 0.85, 1.0))
    ventana.rotation_euler = (math.radians(90), 0, 0)  # apunta hacia -y, al interior
    ventana.data.shape, ventana.data.size, ventana.data.size_y = "RECTANGLE", x1 - x0, z1 - z0
    ventana.data.volume_factor = 0.2  # el rayo visible en el polvo es el del sol, no el relleno

    # Rebote cálido del parche de sol hacia arriba: el GI horneado solo no alcanza. Va a 45 cm, por
    # encima de las gatas: una luz de área solo emite hacia su frente, así que no les ilumina la cara.
    rebote = luz("Rebote del sol", "AREA", (ALFOMBRA[0] + 0.15, ALFOMBRA[1], 0.45), 120, (1.0, 0.8, 0.6))
    rebote.rotation_euler.x = math.pi  # las luces de área apuntan a -z: se da vuelta para que apunte al techo
    rebote.data.size, rebote.data.size_y, rebote.data.shape = 1.2, 0.9, "RECTANGLE"
    rebote.data.volume_factor = 0  # si no, ilumina el polvo y deja un halo junto al piso
    rebote.data.use_shadow = False  # con sombra, el sofá deja una franja oscura en el muro

    # Resplandor del dragón en el pasillo: naranja y parpadeante.
    fuego = luz("Fuego", "POINT", (-4.4, 1.9, 1.6), 900, (1.0, 0.42, 0.12))
    fuego.data.shadow_soft_size = 0.4
    fc = fuego.data.driver_add("energy")
    fc.driver.expression = "900 * (0.75 + 0.25 * sin(frame * 1.7) * sin(frame * 0.63))"

    # Foco desde el fondo del pasillo, a través de la puerta: el resplandor entra al living y llega a
    # las gatas. Mientras la puerta está cerrada, ella misma lo tapa.
    foco = luz("Resplandor", "SPOT", (-4.4, 0.65, 1.2), 2500, (1.0, 0.45, 0.15))
    foco.rotation_euler = (Vector((-0.8, 0.5, 0)) - foco.location).to_track_quat("-Z", "Y").to_euler()
    foco.data.spot_size, foco.data.spot_blend, foco.data.shadow_soft_size = math.radians(55), 0.6, 0.25
    fc = foco.data.driver_add("energy")
    fc.driver.expression = "2500 * (0.75 + 0.25 * sin(frame * 1.3) * sin(frame * 0.71))"

    # La cabeza del dragón cruza el pasillo entre el resplandor y la puerta: solo se ve su sombra,
    # que cae sobre el piso del living. La luz va más alta que la cabeza para que la sombra baje.
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, location=(-3.5, 3.2, 1.0))
    sombra = bpy.context.object
    sombra.name, sombra.scale, sombra.visible_camera = "sombra del dragón", (0.5, 1.4, 0.55), False
    sombra.keyframe_insert("location", frame=PORTAZO + 15)
    sombra.location = (-3.5, 0.4, 0.95)
    sombra.keyframe_insert("location", frame=PORTAZO + 80)


def iluminacion_global():
    """Sonda de volumen horneada en el living: sin ella la luz no rebota y el interior queda muy oscuro."""
    sonda = bpy.data.objects.new("GI", bpy.data.lightprobes.new("GI", "VOLUME"))
    bpy.context.collection.objects.link(sonda)
    sonda.location, sonda.scale = (0, 0, H / 2), ((X1 - X0) / 2, (Y1 - Y0) / 2, H / 2)
    sonda.data.resolution_x, sonda.data.resolution_y, sonda.data.resolution_z = 12, 10, 6
    bpy.ops.object.lightprobe_cache_bake(subset="ALL")  # bloquea ~4 s, también con --background


def luz(nombre, tipo, ubicacion, energia, rgb):
    datos = bpy.data.lights.new(nombre, tipo)
    datos.energy, datos.color = energia, rgb
    o = bpy.data.objects.new(nombre, datos)
    o.location = ubicacion
    bpy.context.collection.objects.link(o)
    return o


def polvo():
    """Volumen tenue en el living para que el rayo de sol se vea en el aire."""
    o = caja("polvo", (0, 0, H / 2), (X1 - X0, Y1 - Y0, H))
    m = bpy.data.materials.new("Polvo")
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = 0.025
    nt.links.new(vol.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
    o.data.materials.append(m)


# --- gatas ---------------------------------------------------------------------------------
# Modelo "Rigged and animated Cat" de JonasDichelle (CC-BY 3.0, ver CREDITOS.md). Mira hacia -y, su
# suelo está en z = -2.75 y mide ~8 unidades de nariz a anca: a escala 0.058 queda en 46 cm.
GATO = os.path.join(AQUI, "recursos", "gato", "cat.blend")
ESCALA, SUELO = 0.058, -2.75
AGACHE = 3.0  # cuánto baja el cuerpo, en unidades del modelo, para quedar echada
NEGRA = dict(oscuro=(0.004, 0.0035, 0.0035), claro=(0.02, 0.017, 0.016), iris=(0.6, 0.36, 0.04), manchas=False)
CAFE = dict(oscuro=(0.035, 0.02, 0.01), claro=(0.3, 0.18, 0.085), iris=(0.42, 0.48, 0.1), tuerta=True)


def gata(nombre, oscuro, claro, iris, donde, giro, fase, lado, tuerta=False, manchas=True):
    """Agrega una copia del modelo, dormida en pose de pan. Devuelve el armature. Con manchas=False,
    el pelaje es parejo y no toma las manchas de calicó de la textura."""
    with bpy.data.libraries.load(GATO) as (_, datos):
        datos.objects = ["Armature", "Cat", "Sphere", "Sphere.001"]
    for o in datos.objects:
        bpy.context.collection.objects.link(o)
    arm, cuerpo, ojo_izq, ojo_der = datos.objects  # Sphere.001 (x < 0) es el ojo derecho
    arm.name, cuerpo.name = nombre, f"{nombre} cuerpo"
    arm.animation_data_clear()  # viene con la acción Walk puesta
    for pb in arm.pose.bones:
        pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    arm.scale = (ESCALA,) * 3
    arm.location = (*donde, -(SUELO + AGACHE) * ESCALA)
    arm.rotation_euler.z = math.radians(giro)
    pelo_ps = cuerpo.particle_systems[0]
    pelo_ps.use_hair_dynamics = False  # sin simulación: el pelo queda peinado
    # El grosor y el rizo/rugosidad de las hebras hijas se miden en el mundo y no se achican con el
    # objeto: sin esto, a escala 0.058 quedan rizos de 20 cm y hebras de 1 cm de grosor.
    st = pelo_ps.settings
    for prop in ("radius_scale", "kink_amplitude", "roughness_1", "roughness_2", "roughness_endpoint", "child_radius"):
        setattr(st, prop, getattr(st, prop) * ESCALA)
    # Pelo corto de gata doméstica: sin rizo, mechones menos pegados y más hebras.
    st.kink, st.clump_factor, st.rendered_child_count = "NO", 0.25, 450
    st.child_length_threshold = 0  # el modelo deja 10 % de hebras largas: se ven como pelos erizados

    for slot in cuerpo.material_slots:
        if slot.material and slot.material.name.startswith("hair"):
            slot.material = pelo(f"Pelo {nombre}", oscuro, claro, manchas=manchas)
        elif slot.material and slot.material.name.startswith("skin"):
            slot.material = pelo(f"Piel {nombre}", oscuro, claro, piel=True, manchas=manchas)
    bigotes(cuerpo, tuple((c + 0.15) / 2 for c in claro))  # más claros que el pelaje, sin llegar a blanco: al sol brillan solos
    piel = tuple((o + c) / 2 for o, c in zip(oscuro, claro))  # tono medio: con el más oscuro, el ojo cerrado parece una cuenta
    parpado(ojo_izq, piel, iris, abrir_en=SUSTO)
    if tuerta:
        parpado(ojo_der, piel, iris, abrir_en=None, linea=(0.32, 0.16, 0.14))  # cicatriz
    else:
        parpado(ojo_der, piel, iris, abrir_en=SUSTO)

    bpy.context.view_layer.update()
    dormir(arm, lado)
    fc = arm.pose.bones["Spine_controller_1"].driver_add("location", 1)  # respira: el eje y del hueso es el z del mundo
    fc.driver.expression = f"0.12 * sin(frame / 14 + {fase})"
    susto(arm)
    return arm


PISO = SUELO + AGACHE  # z del piso en el espacio del armature, con el cuerpo ya bajado


def poner(arm, hueso, pos, girar=None):
    """Lleva un hueso raíz a una posición del espacio del armature (unidades del modelo) y lo gira
    sobre sus ejes locales."""
    pb = arm.pose.bones[hueso]
    m = pb.matrix.copy()
    if girar:
        m = m @ Euler([math.radians(g) for g in girar]).to_matrix().to_4x4()
    m.translation = Vector(pos)
    pb.matrix = m
    bpy.context.view_layer.update()


def girar_mundo(arm, hueso, eje, grados):
    """Gira un hueso sobre su cabeza, alrededor de un eje del armature; los hijos lo siguen."""
    pb = arm.pose.bones[hueso]
    cabeza = pb.head.copy()
    giro = Matrix.Rotation(math.radians(grados), 4, eje)
    pb.matrix = Matrix.Translation(cabeza) @ giro @ Matrix.Translation(-cabeza) @ pb.matrix
    bpy.context.view_layer.update()


def apuntar(arm, hueso, direccion):
    """Gira un hueso sobre su cabeza para que apunte en `direccion` (espacio del armature)."""
    pb = arm.pose.bones[hueso]
    actual = (pb.tail - pb.head).normalized()
    giro = actual.rotation_difference(Vector(direccion).normalized()).to_matrix().to_4x4()
    pb.matrix = Matrix.Translation(pb.head) @ giro @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def dormir(arm, lado):
    """Esfinge dormida. El cuerpo ya bajó AGACHE: el pecho y el vientre tocan el piso.
    - Delanteras: muñeca (Knee_front_IK) en el piso delante del hombro, así el codo se dobla hacia
      atrás y abajo; la pata un poco más adelante.
    - Traseras: corvejón (Knee_back_IK) atrás en el piso y la pata adelante, al costado.
    - La IK de cada pata (cadena 3) pelea con la de la muñeca o el corvejón (cadena 2): se deja en
      cadena 1, para que solo oriente el pie.
    - Cuello y cabeza en FK: la IK del cuello y sus dos Copy Rotation dejaban Neck.002 inclinado 68°,
      y como las orejas cuelgan de él, quedaban aplastadas hacia adelante. Neck.002 conserva su
      orientación de reposo; el cuello se acuesta para bajar la cabeza.
    - Cola en FK (su IK tiene ciclos de dependencia): baja al piso y rodea el costado `lado` (+1 o -1)."""
    pb = arm.pose.bones
    for s in (1, -1):
        sufijo = "L" if s > 0 else "R"
        for hueso, objetivo in (("Foot_front_L2" if s > 0 else "Foot_front_L2.002", None), ("Foot_Back_L" if s > 0 else "Foot_Back_R", None)):
            next(c for c in pb[hueso].constraints if c.type == "IK").chain_count = 1
        poner(arm, f"Knee_front_IK_{sufijo}", (s * 0.6, -2.55, PISO + 0.15))
        poner(arm, f"Foot_front_IK_{sufijo}", (s * 0.5, -3.1, PISO + 0.05))
        poner(arm, f"Knee_back_IK_{sufijo}", (s * 0.95, 3.85, PISO + 0.2))
        poner(arm, f"Foot_Back_IK_{sufijo}", (s * 1.0, 2.1, PISO + 0.05))
    for c in pb["Neck.002"].constraints:
        c.mute = True
    reposo = arm.data.bones["Neck.002"]
    for hueso, direccion in (("Neck", (0, -0.95, 0.1)), ("Neck.001", (0, -0.97, 0.05)),
                             ("Neck.002", reposo.tail_local - reposo.head_local), ("Head", (0, -0.45, -0.89))):
        apuntar(arm, hueso, direccion)

    pb["Tail"].constraints[0].mute = pb["Tail.007"].constraints[0].mute = True
    camino = [(0, 0.3, -0.95), (0.2, 0.5, -0.85), (0.5, 0.6, -0.6), (0.85, 0.3, -0.4),
              (0.95, -0.3, 0), (0.7, -0.7, 0), (0.4, -0.9, 0), (0.15, -1, 0)]
    for i, (x, y, z) in enumerate(camino):
        apuntar(arm, "Tail" if i == 0 else f"Tail.00{i}", (lado * x, y, z))


def susto(arm):
    """En SUSTO el cuello y la cabeza vuelven de golpe (5 cuadros) a su pose de reposo: alerta."""
    huesos = [arm.pose.bones[n] for n in ("Neck", "Neck.001", "Neck.002", "Head")]
    for pb in huesos:
        pb.keyframe_insert("rotation_quaternion", frame=SUSTO)
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.keyframe_insert("rotation_quaternion", frame=SUSTO + 5)


def oreja(arm, frame):
    """Dos tics rápidos de la oreja izquierda, como cuando un gato dormido oye algo."""
    pb = arm.pose.bones["Ear"]
    reposo = pb.rotation_quaternion.copy()
    giro = Euler((math.radians(-28), 0, math.radians(12))).to_quaternion()
    for dt, q in ((0, reposo), (3, giro), (7, reposo), (11, giro), (14, reposo)):
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame + dt)


GROSOR_BIGOTE = 0.00014  # diámetro en la raíz, en metros


def bigotes(cuerpo, rgb):
    """El modelo no trae bigotes, y en un primer plano son lo que más dice "gato". Salen de las
    almohadillas del hocico, a los lados de la nariz (la caja está medida en la malla en reposo, que
    mira a -y), en la dirección de la normal: hacia afuera y un poco adelante. Miden unos 6 cm.
    El largo de un pelo sin peinar se mide en el mundo, como el grosor: va multiplicado por ESCALA.
    Sin use_advanced_hair: con él, el largo sale de la velocidad de emisión e ignora hair_length."""
    g = cuerpo.vertex_groups.new(name="bigotes")
    g.add([v.index for v in cuerpo.data.vertices
           if 0.35 < abs(v.co.x) < 0.85 and -4.6 < v.co.y < -3.95 and 2.4 < v.co.z < 2.8], 1.0, "REPLACE")
    m = color(f"Bigote {cuerpo.name}", (*rgb, 1), 0.6)
    # La forma STRAND dibuja cada hebra de al menos un píxel (sin eso el pelaje no se ve), y un bigote
    # real cubre menos: al sol parecían palillos. Su opacidad es la fracción de píxel que cubre en el
    # plano activo, que camaras() anima en la propiedad "bigotes" de la escena.
    nt = m.node_tree
    cubre = nt.nodes.new("ShaderNodeAttribute")
    cubre.attribute_type, cubre.attribute_name = "VIEW_LAYER", "bigotes"
    mezcla = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(cubre.outputs["Fac"], mezcla.inputs["Fac"])
    nt.links.new(nt.nodes.new("ShaderNodeBsdfTransparent").outputs["BSDF"], mezcla.inputs[1])
    nt.links.new(nt.nodes["Principled BSDF"].outputs["BSDF"], mezcla.inputs[2])
    nt.links.new(mezcla.outputs["Shader"], nt.nodes["Material Output"].inputs["Surface"])
    if "bigotes" not in bpy.context.scene:  # en los scripts de prueba, sin cámaras(): opacos
        bpy.context.scene["bigotes"] = 1.0
    cuerpo.data.materials.append(m)
    ps = cuerpo.modifiers.new("Bigotes", "PARTICLE_SYSTEM").particle_system
    ps.vertex_group_density = g.name
    st = ps.settings
    st.type, st.count, st.hair_length = "HAIR", 24, 1.0 * ESCALA
    st.root_radius, st.tip_radius, st.radius_scale = GROSOR_BIGOTE / (0.02 * ESCALA), 0.02, 0.01 * ESCALA
    st.material = len(cuerpo.material_slots)
    # Rectos y paralelos parecen pajillas. Una hija por hebra, en su raíz, que se curva un cuarto de
    # onda (la punta cae) y con la punta desviada al azar, para que el abanico no sea parejo.
    st.child_type, st.child_percent, st.rendered_child_count, st.child_radius = "SIMPLE", 1, 1, 0
    st.kink, st.kink_frequency, st.kink_amplitude, st.kink_axis = "WAVE", 0.25, -0.12 * ESCALA, "Z"
    st.kink_amplitude_random = 0.5
    st.roughness_endpoint = 0.12 * ESCALA


def pelo(nombre, oscuro, claro, piel=False, manchas=True):
    """Pelaje para EEVEE: el material original usa Hair BSDF, que solo existe en Cycles. Toma las
    manchas de la textura del modelo, las lleva a la gama oscuro-claro con un moteado fino, oscurece
    la raíz de cada hebra para dar volumen y varía el tono de hebra en hebra. Con piel=True es la piel
    bajo el pelo: de tono medio y sin brillo, así lo que se ve entre las hebras no parece arcilla
    (con brillo) ni manchas negras (oscura como la raíz)."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9 if piel else 0.65  # más brillo vuelve gris a la gata negra
    # Sin especular: cambia con la dirección del peinado, y aun con 0.08 a Negra le salían manchas
    # grises de borde duro al sol. El brillo del pelo queda en el sheen.
    bsdf.inputs["Specular IOR Level"].default_value = 0
    bsdf.inputs["Sheen Weight"].default_value = 0 if piel else 0.3  # brillo aterciopelado en el borde: se lee como pelo
    # Teñido con el color claro del pelaje: blanco, ese brillo dejaba gris a Negra bajo el sol.
    bsdf.inputs["Sheen Tint"].default_value = (*(min(1.0, c * 3) for c in claro), 1)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = next(i for i in bpy.data.images if i.filepath.endswith("cat_texture_new.png"))
    gris = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(tex.outputs["Color"], gris.inputs["Color"])
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 80
    nt.links.new(nt.nodes.new("ShaderNodeUVMap").outputs["UV"], ruido.inputs["Vector"])
    moteado = nt.nodes.new("ShaderNodeMix")
    moteado.inputs["Factor"].default_value = 0.35
    if manchas:
        nt.links.new(gris.outputs["Val"], moteado.inputs["A"])
    else:  # gata de un color: al sol, las manchas de la textura se ven aunque la gama sea casi negra
        moteado.inputs["A"].default_value = 0.5
    nt.links.new(ruido.outputs["Fac"], moteado.inputs["B"])
    rampa = nt.nodes.new("ShaderNodeValToRGB")
    rampa.color_ramp.elements[0].color, rampa.color_ramp.elements[1].color = (*oscuro, 1), (*claro, 1)
    nt.links.new(moteado.outputs["Result"], rampa.inputs["Fac"])
    info = nt.nodes.new("ShaderNodeHairInfo")  # en la piel (malla) da 0: queda como la raíz, oscura
    raiz = nt.nodes.new("ShaderNodeMapRange")  # intercepto 0 (raíz) -> 0.45, 1 (punta) -> 1
    raiz.inputs["To Min"].default_value = 0.45
    nt.links.new(info.outputs["Intercept"], raiz.inputs["Value"])
    azar = nt.nodes.new("ShaderNodeMapRange")  # cada hebra ±30 %: sin esto el pelo peinado se ve liso
    azar.inputs["To Min"].default_value, azar.inputs["To Max"].default_value = 0.7, 1.3
    nt.links.new(info.outputs["Random"], azar.inputs["Value"])
    brillo = nt.nodes.new("ShaderNodeMath")
    brillo.operation = "MULTIPLY"
    nt.links.new(raiz.outputs["Result"], brillo.inputs[0])
    nt.links.new(azar.outputs["Result"], brillo.inputs[1])
    color_final = nt.nodes.new("ShaderNodeVectorMath")
    color_final.operation = "SCALE"
    nt.links.new(rampa.outputs["Color"], color_final.inputs[0])
    if piel:  # se ve entre las hebras ralas de la cara, las patas y los hombros: oscura como la raíz, salía en manchas negras
        color_final.inputs["Scale"].default_value = 0.6
    else:
        nt.links.new(brillo.outputs["Value"], color_final.inputs["Scale"])
    nt.links.new(color_final.outputs["Vector"], bsdf.inputs["Base Color"])
    return m


def parpado(ojo, piel, iris, abrir_en, linea=(0.004, 0.003, 0.003)):
    """El modelo no trae párpados y su ojo se ve pálido en EEVEE. Se reemplaza por dos capas sobre el
    globo ocular: un párpado cerrado (piel del color del pelo, con la línea del cierre al medio) y un
    ojo propio (iris con pupila dilatada por el susto, húmedo). Con abrir_en, el párpado se funde al
    ojo en ese frame. Las coordenadas Generated van de 0 a 1 en el globo, pero sus ejes no siguen al
    modelo (el frente es +z local, no -y): el eje de la pupila se calcula desde el armature."""
    m = bpy.data.materials.new(f"Ojo {ojo.name}")
    ojo.data.materials.clear()
    ojo.data.materials.append(m)
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    salida = nt.nodes["Material Output"]

    def nodo(tipo, **entradas):
        n = nt.nodes.new(tipo)
        for k, v in entradas.items():
            if k in n.inputs:
                n.inputs[k].default_value = v
            else:
                setattr(n, k, v)
        return n

    # Hacia dónde mira el ojo, en los ejes del globo: adelante del gato (-y) y un poco hacia afuera.
    rel = ojo.matrix_parent_inverse @ ojo.matrix_basis  # el globo en el espacio del armature
    frente = rel.inverted().to_3x3() @ Vector((0.15 if rel.translation.x > 0 else -0.15, -1, 0))
    centro = nodo("ShaderNodeVectorMath", operation="SUBTRACT")
    nt.links.new(nodo("ShaderNodeTexCoord").outputs["Generated"], centro.inputs[0])
    centro.inputs[1].default_value = (0.5, 0.5, 0.5)
    eje = nodo("ShaderNodeVectorMath", operation="CROSS_PRODUCT")  # su largo: distancia al eje de la mirada
    nt.links.new(centro.outputs["Vector"], eje.inputs[0])
    eje.inputs[1].default_value = frente.normalized()
    radio = nodo("ShaderNodeVectorMath", operation="LENGTH")
    nt.links.new(eje.outputs["Vector"], radio.inputs[0])

    # Ojo: iris con anillo exterior más oscuro y pupila redonda y grande.
    rampa = nodo("ShaderNodeValToRGB")
    e = rampa.color_ramp.elements
    e[0].position, e[0].color = 0.0, (0, 0, 0, 1)
    e[1].position, e[1].color = 0.46, (iris[0] * 0.35, iris[1] * 0.35, iris[2] * 0.35, 1)
    for pos, c in ((0.2, (0, 0, 0, 1)), (0.215, (*iris, 1)), (0.38, (iris[0] * 0.8, iris[1] * 0.8, iris[2] * 0.8, 1))):
        el = rampa.color_ramp.elements.new(pos)
        el.color = c
    nt.links.new(radio.outputs["Value"], rampa.inputs["Fac"])
    globo = nodo("ShaderNodeBsdfPrincipled", Roughness=0.04, **{"Coat Weight": 1.0, "Coat Roughness": 0.02})
    nt.links.new(rampa.outputs["Color"], globo.inputs["Base Color"])

    # Párpado cerrado. La línea del cierre va donde la normal (en el mundo) es horizontal: el ecuador
    # del globo visto de frente. No depende de los ejes con que se modeló la esfera.
    normal = nodo("ShaderNodeSeparateXYZ")
    nt.links.new(nodo("ShaderNodeNewGeometry").outputs["Normal"], normal.inputs["Vector"])
    cerca = nodo("ShaderNodeMath", operation="ADD")
    cerca.inputs[1].default_value = 0.1  # la línea va un poco bajo el centro
    nt.links.new(normal.outputs["Z"], cerca.inputs[0])
    dist = nodo("ShaderNodeMath", operation="ABSOLUTE")
    nt.links.new(cerca.outputs["Value"], dist.inputs[0])
    # Más oscuro junto a la línea (el pliegue) y, lejos, el tono del pelo que rodea al ojo, que se ve
    # más oscuro que el pelaje medio por la sombra de las hebras.
    pliegue = nodo("ShaderNodeValToRGB")
    e = pliegue.color_ramp.elements
    e[0].position, e[0].color = 0.0, (*linea, 1)
    e[1].position, e[1].color = 0.35, (*(c * 0.6 for c in piel), 1)
    for pos, c in ((0.06, (*linea, 1)), (0.11, (*(c * 0.35 for c in piel), 1))):
        pliegue.color_ramp.elements.new(pos).color = c
    nt.links.new(dist.outputs["Value"], pliegue.inputs["Fac"])
    # Sin especular, como el pelo: con el de fábrica, el párpado de Negra parecía un ojo nublado.
    tapa = nodo("ShaderNodeBsdfPrincipled", Roughness=0.95, **{"Specular IOR Level": 0.0})
    nt.links.new(pliegue.outputs["Color"], tapa.inputs["Base Color"])
    vello = nodo("ShaderNodeTexNoise", Scale=260.0, Detail=10.0)  # relieve de pelo corto sobre el párpado
    relieve = nodo("ShaderNodeBump", Strength=0.9)
    nt.links.new(vello.outputs["Fac"], relieve.inputs["Height"])
    nt.links.new(relieve.outputs["Normal"], tapa.inputs["Normal"])

    abierto = nodo("ShaderNodeValue")
    abierto.outputs[0].default_value = 0
    mezcla = nodo("ShaderNodeMixShader")
    nt.links.new(abierto.outputs[0], mezcla.inputs["Fac"])
    nt.links.new(tapa.outputs["BSDF"], mezcla.inputs[1])
    nt.links.new(globo.outputs["BSDF"], mezcla.inputs[2])
    nt.links.new(mezcla.outputs["Shader"], salida.inputs["Surface"])
    if abrir_en:
        abierto.outputs[0].keyframe_insert("default_value", frame=abrir_en)
        abierto.outputs[0].default_value = 1
        abierto.outputs[0].keyframe_insert("default_value", frame=abrir_en + 3)


def color(nombre, rgb, rugosidad, metal=0):
    m = bpy.data.materials.new(nombre)
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = rgb
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metal
    return m


def pbr(nombre, carpeta, metros):
    """Material con las texturas de Poly Haven (color, rugosidad y normal), una baldosa cada `metros`."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    mapeo = nt.nodes.new("ShaderNodeMapping")
    mapeo.inputs["Scale"].default_value = (1 / metros,) * 3
    nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], mapeo.inputs["Vector"])

    def imagen(mapa, datos):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(PH, carpeta, f"{carpeta}_{mapa}_2k.jpg"))
        if datos:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection, t.projection_blend = "BOX", 0.2
        nt.links.new(mapeo.outputs["Vector"], t.inputs["Vector"])
        return t.outputs["Color"]

    normal = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(imagen("diff", False), bsdf.inputs["Base Color"])
    nt.links.new(imagen("rough", True), bsdf.inputs["Roughness"])
    nt.links.new(imagen("nor_gl", True), normal.inputs["Color"])
    nt.links.new(normal.outputs["Normal"], bsdf.inputs["Normal"])
    return m


# --- cámaras -------------------------------------------------------------------------------


def camaras(s, cabezas):
    """Un plano por cámara; los marcadores del timeline hacen los cortes en un solo render."""
    puerta = Vector((X0, sum(PUERTA[:2]) / 2, 0.55))
    planos = [
        ("1A", 1, (2.1, -1.75, 0.55), (-0.9, 1.0, 0.35), 22, None, (-0.2, 0.2, -0.05)),
        ("1B", 121, (0.25, -0.55, 0.14), cabezas, 85, cabezas, (0.04, 0.03, 0)),
        ("1C", 211, (-0.6, -0.15, 0.1), puerta, 24, puerta, (0, 0, 0)),
        ("1D", 331, (0.75, -0.6, 0.32), cabezas, 40, cabezas, (-0.08, 0.06, 0)),
    ]
    finales = [p[1] for p in planos[1:]] + [s.frame_end + 1]
    for (nombre, inicio, desde, hacia, lente, foco, empuje), fin in zip(planos, finales):
        bpy.ops.object.camera_add(location=desde)
        cam = bpy.context.object
        cam.name, cam.data.lens = f"Cámara {nombre}", lente
        cam.rotation_euler = (Vector(hacia) - Vector(desde)).to_track_quat("-Z", "Y").to_euler()
        if foco:
            cam.data.dof.use_dof = True
            cam.data.dof.focus_distance = (Vector(foco) - Vector(desde)).length
            cam.data.dof.aperture_fstop = 2.8
        cam.keyframe_insert("location", frame=inicio)  # empuje lento de cámara durante el plano
        # Opacidad de los bigotes (ver bigotes()): cuántos píxeles cubre su grosor a esta distancia.
        cubre = GROSOR_BIGOTE * lente * s.render.resolution_x / ((cabezas - Vector(desde)).length * cam.data.sensor_width)
        s["bigotes"] = min(1.0, 1.5 * cubre)
        s.keyframe_insert('["bigotes"]', frame=inicio)
        s.keyframe_insert('["bigotes"]', frame=fin - 1)
        cam.location += Vector(empuje)
        cam.keyframe_insert("location", frame=fin - 1)
        s.timeline_markers.new(nombre, frame=inicio).camera = cam
    s.camera = bpy.data.objects["Cámara 1A"]


def configurar_render(s):
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = ANCHO, ALTO
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, FPS * SEGUNDOS
    s.render.use_motion_blur = True
    s.view_settings.exposure = 0.7
    e = s.eevee
    e.taa_render_samples = 64
    e.use_raytracing = True
    e.use_fast_gi = True
    e.use_shadows = True
    e.use_volumetric_shadows = True
    e.volumetric_tile_size = "4"
    e.volumetric_end = 12
    s.render.image_settings.media_type = "VIDEO"  # en Blender 5.x va antes de file_format
    s.render.image_settings.file_format = "FFMPEG"
    s.render.ffmpeg.format = "MPEG4"
    s.render.ffmpeg.codec = "H264"
    s.render.ffmpeg.constant_rate_factor = "HIGH"
    s.render.filepath = os.path.join(AQUI, "render", "video.mp4")


def renderizar_cuadros(s, cuadros):
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    for n in cuadros:
        s.frame_set(n)  # también cambia la cámara según los marcadores
        s.render.filepath = os.path.join(AQUI, "render", f"cuadro-{n}.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":  # se puede importar desde scripts de prueba sin renderizar
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    # --factory-startup trae la escena de ejemplo (cubo, cámara, luz): se parte de cero.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    s = bpy.context.scene
    configurar_render(s)
    escena(s)
    if "--cuadro" in args:
        renderizar_cuadros(s, [int(n) for n in args[args.index("--cuadro") + 1].split(",")])
    else:
        bpy.ops.render.render(animation=True)
