"""Las gatas y el dragón, escenas 1 a 8 (con el regreso del dueño y los créditos). El guión está en
guion.md. El render completo son horas: se renderiza por escena y se unen con unir.sh.

    ./render.sh proyectos/las-gatas-y-el-dragon --escena 2                -> render/escena-2.mp4
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,150           -> render/cuadro-60.png, ...
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,150 --rapido  -> igual, en borrador
    proyectos/las-gatas-y-el-dragon/unir.sh                               -> render/video.mp4
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from dragon import dragon  # noqa: E402  (dragon.py, junto a este archivo)
import dueno  # noqa: E402

PH = os.path.join(AQUI, "recursos", "polyhaven")
FPS, SEGUNDOS = 30, 80
ANCHO, ALTO = 1920, 1080

ESCENAS = {1: (1, 420), 2: (421, 660), 3: (661, 960), 4: (961, 1500), 5: (1501, 1740), 6: (1741, 1950),
           7: (1951, 2250), 8: (2251, 2400)}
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
    lana_bsdf = lana.node_tree.nodes["Principled BSDF"]
    lana_bsdf.inputs["Sheen Weight"].default_value = 0.35
    lana_bsdf.inputs["Roughness"].default_value = 0.9

    living = cuarto("living", X0, X1, Y0, Y1, madera, muro)
    # Pasillo y baño empiezan 2G más allá del living: sus pisos llegan justo al borde del muro.
    cuarto("pasillo", -4.6, X0 - 2 * G, -0.6, 2.2, madera, muro, sin="der")
    cuarto("baño", X1 + 2 * G, 4.4, -1.8, 0.8, madera, muro, sin="izq")
    for muro_, x, (y0, y1, alto) in ((living["izq"], X0 - G / 2, PUERTA), (living["der"], X1 + G / 2, BANO)):
        hueco(muro_, (x, (y0 + y1) / 2, (alto - 0.1) / 2), (1, y1 - y0, alto + 0.1))
    x0, x1, z0, z1 = VENTANA
    hueco(living["fondo"], ((x0 + x1) / 2, Y1 + G / 2, (z0 + z1) / 2), (x1 - x0, 1, z1 - z0))
    blanco = color("Pintura blanca", (0.82, 0.81, 0.79, 1), 0.38)
    marco_ventana(blanco)
    zocalos(blanco)
    cortinas()
    detalles_muro(blanco)

    puerta_principal = puerta("puerta principal", X0, PUERTA, roble, blanco, abre=1)
    puerta("puerta baño", X1, BANO, roble, blanco, abre=-1).rotation_euler.z = math.radians(-55)
    portazo(puerta_principal)

    caja("alfombra", (*ALFOMBRA, 0.006), (1.7, 1.1, 0.012), lana, bisel=0.005)
    amueblar()
    platos_gatas()

    luces(s)
    polvo()
    negra = gata("Negra", **NEGRA, donde=(-0.80, 1.42), giro=30, fase=0, lado=1, altura=0.392)
    cafe = gata("Café", **CAFE, donde=(-0.54, 1.44), giro=42, fase=2, lado=-1, altura=0.392)
    oreja(negra, 176)
    s.frame_set(1)  # los keyframes del susto dejan cargada la pose alerta: se mide dormida
    cabezas = sum((a.matrix_world @ a.pose.bones["Head"].head for a in (negra, cafe)), Vector()) / 2
    # Relleno suave desde el lado de las cámaras: el sol entra por detrás y deja las caras a oscuras.
    relleno = luz("Relleno de caras", "AREA", cabezas + Vector((0.7, -0.6, 0.35)), 3, (1.0, 0.88, 0.75))
    relleno.rotation_euler = (cabezas - relleno.location).to_track_quat("-Z", "Y").to_euler()
    relleno.data.size, relleno.data.volume_factor = 0.8, 0

    iluminacion_global()
    compositor(s)

    # Escenas 2 a 8, armadas después de hornear la luz del living: así la escena 1 no cambia.
    pelo = [m for o in bpy.data.objects if o.type == "MESH" for m in o.modifiers if m.type == "PARTICLE_SYSTEM"]
    for m in pelo:
        m.show_viewport = False  # armar la animación evalúa la escena cientos de veces: sin pelo es rápido
    sonda = bano()
    drag = dragon_en_pasillo()
    animar_dragon(drag)
    cerrar_puerta(puerta_principal)
    animar_gatas(s, negra, cafe, drag, puerta_principal)
    luces_de_la_tarde(s)
    humo_del_dragon(s, drag)
    hornear_bano(s, sonda)
    planos = el_regreso(s, negra, cafe, puerta_principal)
    camaras(s, cabezas, negra, cafe, drag, planos)
    creditos(s)
    for m in pelo:
        m.show_viewport = True


# --- construcción --------------------------------------------------------------------------


def caja(nombre, centro, medidas, mat=None, bisel=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=centro)
    o = bpy.context.object
    o.name, o.scale = nombre, medidas
    bpy.ops.object.transform_apply(scale=True)  # coordenadas de objeto en metros: las texturas no se estiran
    if bisel > 0:
        b = o.modifiers.new("bisel", "BEVEL")
        b.width, b.segments = bisel, 2
    if mat:
        o.data.materials.append(mat)
    return o


def cilindro(nombre, centro, radio, alto, mat=None, segmentos=24, bisel=0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segmentos, radius=radio, depth=alto, location=centro)
    o = bpy.context.object
    o.name = nombre
    if bisel > 0:
        b = o.modifiers.new("bisel", "BEVEL")
        b.width, b.segments = bisel, 2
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
        (((x0 + x1) / 2, Y1 - 0.08, z0 - 0.02), (x1 - x0 + 0.1, 0.2, 0.04)),  # alféizar centrado
    ]:
        caja("marco ventana", centro, medidas, blanco, bisel=0.004)
    # Vidrio sutil que refleja el interior sin bloquear el sol en EEVEE.
    vidrio = bpy.data.materials.new("Vidrio")
    bsdf = vidrio.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.95, 0.98, 1.0, 1)
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["IOR"].default_value = 1.5
    bsdf.inputs["Alpha"].default_value = 0.12
    panel = caja("vidrio ventana", ((x0 + x1) / 2, y, (z0 + z1) / 2), (x1 - x0 - 0.06, 0.008, z1 - z0 - 0.06), vidrio)
    panel.visible_shadow = False


def zocalos(mat):
    """Zócalos del living, cortados donde están las puertas (y su marco de 7 cm)."""
    a, e = 0.08, 0.015
    for y in (Y0 + e / 2, Y1 - e / 2):
        caja("zócalo", (0, y, a / 2), (X1 - X0, e, a), mat, bisel=0.004)
    for x, (v0, v1, _) in ((X0 + e / 2, PUERTA), (X1 - e / 2, BANO)):
        for y0, y1 in ((Y0, v0 - 0.07), (v1 + 0.07, Y1)):
            caja("zócalo", (x, (y0 + y1) / 2, a / 2), (e, y1 - y0, a), mat, bisel=0.004)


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
        caja(f"marco {nombre}", centro, medidas, marco, bisel=0.004)
    bpy.ops.object.empty_add(location=(x_muro + abre * 0.03, y1, 0))
    bisagra = bpy.context.object
    bisagra.name = f"bisagra {nombre}"
    hoja = caja(nombre, (0, 0, 0), (0.045, ancho - 0.01, alto - 0.01), mat, bisel=0.003)
    hoja.location = (0, -ancho / 2, alto / 2)
    hoja.parent = bisagra

    # Molduras en la cara hacia el living y manilla metálica con roseta.
    for z_centro, z_alto in ((0.52, 0.68), (1.42, 0.84)):
        moldura = caja(f"moldura {nombre}", (abre * 0.023, -ancho / 2, z_centro), (0.006, ancho - 0.24, z_alto), mat, bisel=0.002)
        moldura.parent = bisagra
    metal = color("Metal manilla", (0.72, 0.70, 0.66, 1), 0.25, metal=1)
    y_man = 0.08 - ancho
    roseta = cilindro(f"roseta {nombre}", (abre * 0.024, y_man, 1.0), 0.026, 0.008, metal, bisel=0.002)
    roseta.rotation_euler.y = math.radians(90)
    cuello = cilindro(f"cuello {nombre}", (abre * 0.045, y_man, 1.0), 0.010, 0.04, metal, bisel=0.002)
    cuello.rotation_euler.y = math.radians(90)
    palanca = cilindro(f"manilla {nombre}", (abre * 0.06, y_man + 0.052, 1.0), 0.009, 0.125, metal, bisel=0.003)
    palanca.rotation_euler.x = math.radians(90)
    for parte in (roseta, cuello, palanca):
        parte.parent = bisagra
    return bisagra


def portazo(bisagra):
    """Dos golpes que hacen temblar la puerta y luego se abre de un golpe, rebotando contra el muro."""
    for frame, grados in [
        (220, 0), (223, 2.5), (226, 0), (229, 2), (232, 0),
        (PORTAZO, 0), (PORTAZO + 5, 108), (PORTAZO + 9, 86), (PORTAZO + 13, 97), (PORTAZO + 20, 92),
    ]:
        bisagra.rotation_euler.z = math.radians(grados)
        bisagra.keyframe_insert("rotation_euler", index=2, frame=frame)


def importar(ruta, ubicacion, giro=0, escala=1):
    """Importa un glTF agrupando sus raíces bajo un Empty para preservar posiciones relativas."""
    bpy.ops.import_scene.gltf(filepath=ruta)
    raices = [o for o in bpy.context.selected_objects if o.parent is None]
    grupo = bpy.data.objects.new(os.path.splitext(os.path.basename(ruta))[0], None)
    bpy.context.collection.objects.link(grupo)
    for o in raices:
        o.parent = grupo
    grupo.location = ubicacion
    grupo.rotation_euler.z = math.radians(giro)
    if escala != 1:
        grupo.scale = (escala,) * 3
    return grupo


def pintar_cuadro(nombre_mat, tonos):
    """Da una lámina cálida y vidrio limpio a los marcos de Poly Haven."""
    def limpiar_entrada(nt, sock):
        for l in list(nt.links):
            if l.to_socket == sock:
                nt.links.remove(l)

    for m in bpy.data.materials:
        if m.name == f"{nombre_mat}_glass":
            nt = m.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            for s_name, val in (("Base Color", (1, 1, 1, 1)), ("Metallic", 0.0), ("Roughness", 0.05), ("Alpha", 0.05)):
                limpiar_entrada(nt, bsdf.inputs[s_name])
                bsdf.inputs[s_name].default_value = val
        elif m.name == f"{nombre_mat}_artwork":
            nt = m.node_tree
            bsdf = nt.nodes["Principled BSDF"]
            for s_name, val in (("Metallic", 0.0), ("Roughness", 0.85)):
                limpiar_entrada(nt, bsdf.inputs[s_name])
                bsdf.inputs[s_name].default_value = val
            limpiar_entrada(nt, bsdf.inputs["Base Color"])
            onda = nt.nodes.new("ShaderNodeTexWave")
            onda.wave_type = "RINGS"
            onda.inputs["Scale"].default_value = 1.6
            onda.inputs["Distortion"].default_value = 3.5
            rampa = nt.nodes.new("ShaderNodeValToRGB")
            e = rampa.color_ramp.elements
            e[0].color, e[1].color = (*tonos[0], 1), (*tonos[1], 1)
            e.new(0.55).color = (*tonos[2], 1)
            nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Generated"], onda.inputs["Vector"])
            nt.links.new(onda.outputs["Fac"], rampa.inputs["Fac"])
            nt.links.new(rampa.outputs["Color"], bsdf.inputs["Base Color"])


def amueblar():
    """Carga los muebles y detalles CC0 de Poly Haven cuidando despejar el rayo de sol y las cámaras."""
    def ph(nombre, ubicacion, giro=0, escala=1):
        return importar(os.path.join(PH, nombre, f"{nombre}.gltf"), ubicacion, giro, escala)

    ph("sofa_02", (-0.9, Y1 - 0.45, 0), 0)
    ph("throw_pillows_01", (-1.35, 1.62, 0.40), 15, 0.72)
    ph("side_table_01", (0.28, 1.68, 0), 0)
    ph("ceramic_vase_01", (0.28, 1.68, 0.548), 25, 0.78)

    ph("coffee_table_round_01", (-1.30, -0.70, 0), 0, 0.58)
    ph("tea_set_01", (-1.30, -0.70, 0.284), 20, 0.62)

    ph("wooden_display_shelves_01", (X0 + 0.20, -0.85, 0), 0)
    ph("book_encyclopedia_set_01", (-2.28, -1.08, 0.79), 90, 0.78)
    ph("wicker_basket_01", (-2.30, -0.85, 1.16), 88, 0.90)
    ph("potted_plant_02", (-2.28, -0.85, 1.56), 30, 0.55)

    ph("potted_plant_01", (1.45, 1.72, 0), -35)

    ph("hanging_picture_frame_02", (-0.9, Y1 - 0.005, 1.38), 0, 1.15)
    pintar_cuadro("hanging_picture_frame_02", ((0.76, 0.68, 0.56), (0.22, 0.29, 0.27), (0.62, 0.36, 0.24)))
    ph("hanging_picture_frame_01", (X0 + 0.003, -0.09, 1.55), 90, 0.62)
    pintar_cuadro("hanging_picture_frame_01", ((0.80, 0.75, 0.66), (0.36, 0.42, 0.34), (0.58, 0.42, 0.30)))
    ph("modern_ceiling_lamp_01", (-0.2, 0.2, H - 1.173 * 0.65), 0, 0.65)


def cortinas():
    """Barra metálica y dos paños plisados de lino a los costados de la ventana, sin tapar el sol."""
    x0, x1, z0, z1 = VENTANA
    y_barra, z_barra = Y1 - 0.09, z1 + 0.14
    metal = color("Barra cortina", (0.22, 0.21, 0.20, 1), 0.35, metal=0.9)
    barra = cilindro("barra cortina", ((x0 + x1) / 2, y_barra, z_barra), 0.012, x1 - x0 + 0.66, metal, bisel=0.002)
    barra.rotation_euler.y = math.radians(90)
    for x_ext, x_sop in ((x0 - 0.34, x0 - 0.28), (x1 + 0.34, x1 + 0.28)):
        cilindro("remate barra", (x_ext, y_barra, z_barra), 0.022, 0.025, metal, bisel=0.004).rotation_euler.y = math.radians(90)
        sop = caja("soporte barra", (x_sop, Y1 - 0.045, z_barra), (0.018, 0.09, 0.03), metal, bisel=0.003)
        sop.name = "soporte cortina"

    tela = bpy.data.materials.new("Cortina lino")
    nt = tela.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.76, 0.73, 0.68, 1)
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Sheen Weight"].default_value = 0.45
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 180
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    nt.links.new(ruido.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    z_bajo = z0 - 0.10
    for lado, (xa, xb) in (("izq", (x0 - 0.30, x0 + 0.10)), ("der", (x1 - 0.10, x1 + 0.30))):
        malla = bpy.data.meshes.new(f"cortina {lado}")
        bm = bmesh.new()
        nx, nz = 36, 16
        verts = []
        for iz in range(nz + 1):
            fz = iz / nz
            z = z_bajo + fz * (z_barra - 0.02 - z_bajo)
            fila = []
            for ix in range(nx + 1):
                fx = ix / nx
                x = xa + fx * (xb - xa)
                # Pliegues más marcados abajo y recogidos arriba en la barra.
                amp = 0.022 + 0.010 * (1 - fz)
                y = y_barra + amp * math.sin(fx * math.pi * 10)
                fila.append(bm.verts.new((x, y, z)))
            verts.append(fila)
        for iz in range(nz):
            for ix in range(nx):
                bm.faces.new((verts[iz][ix], verts[iz][ix + 1], verts[iz + 1][ix + 1], verts[iz + 1][ix]))
        bm.to_mesh(malla)
        bm.free()
        o = bpy.data.objects.new(f"cortina {lado}", malla)
        bpy.context.collection.objects.link(o)
        o.data.materials.append(tela)
        for p in o.data.polygons:
            p.use_smooth = True
        o.modifiers.new("grosor", "SOLIDIFY").thickness = 0.004


def detalles_muro(blanco):
    """Interruptor junto a la puerta y enchufe en el muro del fondo."""
    caja("placa interruptor", (X0 + 0.004, 0.02, 1.15), (0.008, 0.08, 0.12), blanco, bisel=0.002)
    caja("tecla interruptor", (X0 + 0.010, 0.02, 1.15), (0.008, 0.028, 0.045), blanco, bisel=0.001).rotation_euler.y = math.radians(6)
    caja("placa enchufe", (0.35, Y1 - 0.004, 0.30), (0.11, 0.008, 0.075), blanco, bisel=0.002)


def platos_gatas():
    """Tapete con dos platos cerámicos (agua y alimento) cerca del muro derecho."""
    goma = color("Tapete platos", (0.14, 0.14, 0.15, 1), 0.75)
    caja("tapete platos", (1.92, 1.15, 0.002), (0.26, 0.42, 0.004), goma, bisel=0.002)
    ceramica = color("Plato cerámica", (0.85, 0.82, 0.76, 1), 0.22)
    agua = color("Agua", (0.55, 0.68, 0.72, 1), 0.02)
    alimento = color("Croquetas", (0.18, 0.11, 0.06, 1), 0.85)
    for dy, relleno in ((-0.10, agua), (0.10, alimento)):
        p = cilindro("plato gata", (1.92, 1.15 + dy, 0.024), 0.072, 0.044, ceramica, bisel=0.005)
        cilindro("contenido plato", (1.92, 1.15 + dy, 0.036), 0.062, 0.012, relleno)
        p.modifiers.new("borde", "SUBSURF").levels = 1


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

    # Sol de tarde que entra por la ventana y cae sobre las gatas en el sofá.
    x0, x1, z0, z1 = VENTANA
    rayo = Vector((-0.65, 1.38, 0.40)) - Vector(((x0 + x1) / 2, Y1, (z0 + z1) / 2))
    sol = luz("Sol", "SUN", (0, 0, 5), 7, (1.0, 0.78, 0.55))
    sol.rotation_euler = rayo.to_track_quat("-Z", "Y").to_euler()
    sol.data.angle = math.radians(1.5)

    # Luz de cielo que entra por la ventana (relleno frío y suave, acotada para no quemar el muro).
    ventana = luz("Luz de ventana", "AREA", ((x0 + x1) / 2, Y1 - 0.16, (z0 + z1) / 2), 260, (0.75, 0.85, 1.0))
    ventana.rotation_euler = (math.radians(90), 0, 0)  # apunta hacia -y, al interior
    ventana.data.shape, ventana.data.size, ventana.data.size_y = "RECTANGLE", x1 - x0, z1 - z0
    ventana.data.spread = math.radians(105)
    ventana.data.volume_factor = 0.2  # el rayo visible en el polvo es el del sol, no el relleno

    # Relleno cálido desde el techo hacia abajo: evita la franja horizontal oscura que dejaba un
    # área a media altura apuntando hacia arriba, sin iluminar las caras desde abajo.
    rebote = luz("Rebote del sol", "AREA", (0.0, 0.2, H - 0.06), 75, (1.0, 0.86, 0.72))
    rebote.data.size, rebote.data.size_y, rebote.data.shape = 3.2, 2.4, "RECTANGLE"
    rebote.data.volume_factor = 0  # si no, ilumina el polvo y deja un halo
    rebote.data.use_shadow = False  # relleno parejo sin sombras duras de mobiliario

    # Relleno puntual muy suave del parche de sol en el living (360° para no cortar los muros).
    tibio = luz("Rebote tibio", "POINT", (0.35, 0.5, 0.85), 30, (1.0, 0.82, 0.62))
    tibio.data.shadow_soft_size = 0.7
    tibio.data.volume_factor = 0
    tibio.data.use_shadow = False

    # Resplandor del dragón en el pasillo: naranja y parpadeante.
    fuego = luz("Fuego", "POINT", (-4.4, 1.9, 1.6), 900, (1.0, 0.42, 0.12))
    fuego.data.shadow_soft_size = 0.4
    fc = fuego.data.driver_add("energy")
    fc.driver.expression = "900 * (0.75 + 0.25 * sin(frame * 1.7) * sin(frame * 0.63))"

    # Foco desde el fondo del pasillo, a través de la puerta: el resplandor entra al living y llega a
    # las gatas. Mientras la puerta está cerrada, ella misma lo tapa.
    foco = luz("Resplandor", "SPOT", (-4.4, 0.65, 1.2), 2500, (1.0, 0.45, 0.15))
    foco.rotation_euler = (Vector((-0.7, 1.15, 0.4)) - foco.location).to_track_quat("-Z", "Y").to_euler()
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
    sonda.data.resolution_x, sonda.data.resolution_y, sonda.data.resolution_z = 16, 12, 8
    bpy.ops.object.lightprobe_cache_bake(subset="ALL")  # bloquea ~4 s, también con --background


def compositor(s):
    """Resplandor suave en altas luces (ventana y fuego) sin lavar los medios tonos."""
    ng = bpy.data.node_groups.new("Compositor", "CompositorNodeTree")
    s.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    glare = ng.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 1.25
    glare.inputs["Strength"].default_value = 0.08
    glare.inputs["Size"].default_value = 0.6
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], glare.inputs["Image"])
    ng.links.new(glare.outputs["Image"], out.inputs["Image"])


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


def gata(nombre, oscuro, claro, iris, donde, giro, fase, lado, tuerta=False, manchas=True, altura=0):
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
    arm.location = (*donde, altura - (SUELO + AGACHE) * ESCALA)
    arm.rotation_euler.z = math.radians(giro)
    pelo_ps = cuerpo.particle_systems[0]
    pelo_ps.use_hair_dynamics = False  # sin simulación: el pelo queda peinado
    # El grosor y el rizo/rugosidad de las hebras hijas se miden en el mundo y no se achican con el
    # objeto: sin esto, a escala 0.058 quedan rizos de 20 cm y hebras de 1 cm de grosor.
    st = pelo_ps.settings
    for prop in ("radius_scale", "kink_amplitude", "roughness_1", "roughness_2", "roughness_endpoint", "child_radius"):
        setattr(st, prop, getattr(st, prop) * ESCALA)
    # Pelo corto de gata doméstica: sin rizo, mechones menos pegados y más hebras.
    # El pelo se regenera en el CPU en cada cuadro (y tres veces con desenfoque de movimiento): es lo
    # que más pesa en el render. Con 250 hijas y 4 segmentos por hebra no se ve la diferencia con 450 y 8.
    st.kink, st.clump_factor, st.rendered_child_count, st.render_step = "NO", 0.25, 250, 2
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
    # Párpado de arriba, para entrecerrar el ojo: tapa donde la normal z supera "entrecerrar" (con 2,
    # nada).
    umbral = nodo("ShaderNodeValue")
    umbral.name = "entrecerrar"
    umbral.outputs[0].default_value = 2.0
    sobre = nodo("ShaderNodeMath", operation="SUBTRACT")
    nt.links.new(normal.outputs["Z"], sobre.inputs[0])
    nt.links.new(umbral.outputs[0], sobre.inputs[1])
    descubierto = nodo("ShaderNodeMapRange", **{"From Min": -0.03, "From Max": 0.03, "To Min": 1.0, "To Max": 0.0})
    nt.links.new(sobre.outputs["Value"], descubierto.inputs["Value"])
    visible = nodo("ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(abierto.outputs[0], visible.inputs[0])
    nt.links.new(descubierto.outputs["Result"], visible.inputs[1])
    mezcla = nodo("ShaderNodeMixShader")
    nt.links.new(visible.outputs["Value"], mezcla.inputs["Fac"])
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


# --- escenas 2 a 6 ----------------------------------------------------------------------------
# Todo lo que sigue se arma después de hornear la luz del living: así la escena 1 no cambia.

SOFA = 0.392  # altura del asiento del sofá
INODORO = Vector((4.12, -0.75))  # el estanque contra el muro x = 4.4; la taza mira a -x
NEGRA_BANO, CAFE_BANO = (3.98, -1.22), (4.12, -1.52)  # detrás del inodoro, mirando a la puerta
BISAGRA = Vector((X0 + 0.03, PUERTA[1]))  # bisagra de la puerta principal
PUSH_R = {"Negra": 0.48, "Café": 0.24}  # a qué distancia de la bisagra empuja cada una
SENTADAS = {"Negra": (-1.95, 0.62), "Café": (-1.95, 0.88)}  # frente a la puerta, ya cerrada
CIERRE = (1575, 1650)  # la puerta pasa de 92° a 0°


def bano():
    """Baño de la escena 3: baldosas, azulejos, un inodoro hecho por código (Poly Haven no tiene),
    destapador, alfombrita y una ventanita esmerilada. Queda en penumbra fría, con una franja de luz
    tibia que entra por la puerta."""
    piso, muro = pbr("Baldosa", "interior_tiles", 0.8), pbr("Azulejo", "long_white_tiles", 1.2)
    for o in bpy.data.objects:
        if o.name.startswith("baño piso"):
            o.data.materials[0] = piso
        elif o.name.startswith("baño muro"):
            o.data.materials[0] = muro

    loza = color("Loza", (0.86, 0.86, 0.84, 1), 0.06)
    loza.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 0.3
    plastico = color("Tapa inodoro", (0.88, 0.88, 0.86, 1), 0.25)
    x, y = INODORO
    # Taza: anillos elípticos de la base al borde, unidos y suavizados.
    malla = bpy.data.meshes.new("taza")
    bm = bmesh.new()
    anillos = [(0.0, 0.12, 0.10, 0.04), (0.10, 0.10, 0.085, 0.04), (0.22, 0.16, 0.14, 0.0),
               (0.34, 0.21, 0.175, -0.04), (0.38, 0.215, 0.18, -0.045)]  # z, radio x, radio y, corrimiento x
    n = 32
    filas = [[bm.verts.new((x + dx + rx * math.cos(2 * math.pi * i / n), y + ry * math.sin(2 * math.pi * i / n), z))
              for i in range(n)] for z, rx, ry, dx in anillos]
    for a, b in zip(filas, filas[1:]):
        for i in range(n):
            bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(filas[-1])
    bm.to_mesh(malla)
    bm.free()
    taza = bpy.data.objects.new("taza", malla)
    bpy.context.collection.objects.link(taza)
    taza.data.materials.append(loza)
    for pol in malla.polygons:
        pol.use_smooth = True
    taza.modifiers.new("suave", "SUBSURF").levels = 2
    # Tapa cerrada y estanque.
    tapa = cilindro("tapa inodoro", (x - 0.045, y, 0.40), 1, 0.025, plastico, segmentos=40, bisel=0.008)
    tapa.scale = (0.225, 0.19, 1)
    caja("estanque", (4.30, y, 0.60), (0.18, 0.44, 0.40), loza, bisel=0.02)
    caja("tapa estanque", (4.30, y, 0.815), (0.20, 0.46, 0.03), loza, bisel=0.01)
    cilindro("botón", (4.30, y, 0.834), 0.022, 0.01, color("Cromo", (0.8, 0.8, 0.8, 1), 0.15, metal=1))
    caja("alfombra baño", (3.55, y, 0.006), (0.42, 0.62, 0.012), color("Alfombra baño", (0.16, 0.24, 0.30, 1), 0.95), bisel=0.004)
    importar(os.path.join(PH, "plunger", "plunger.gltf"), (4.30, -0.15, 0), 20)

    # Ventanita esmerilada en el muro del fondo: el vidrio brilla y un área fría ilumina el baño.
    vidrio = bpy.data.materials.new("Vidrio esmerilado")
    b = vidrio.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.7, 0.78, 0.85, 1)
    b.inputs["Emission Color"].default_value = (0.55, 0.68, 0.9, 1)
    b.inputs["Emission Strength"].default_value = 0.6
    caja("ventanita baño", (3.6, -1.8 + 0.004, 1.75), (0.5, 0.008, 0.4), vidrio)
    caja("marco ventanita", (3.6, -1.8 + 0.002, 1.75), (0.56, 0.004, 0.46), color("Marco ventanita", (0.8, 0.8, 0.78, 1), 0.4))
    fria = luz("Luz baño", "AREA", (3.6, -1.7, 1.75), 6, (0.6, 0.72, 1.0))
    fria.rotation_euler = (math.radians(90), 0, 0)  # el área emite por su -z local: girada, mira a +y
    fria.data.size, fria.data.size_y, fria.data.shape = 0.5, 0.4, "RECTANGLE"
    # Franja tibia: la luz del living que entra por la puerta entreabierta y cruza el piso.
    tibia = luz("Luz puerta baño", "SPOT", (2.2, -0.15, 1.1), 18, (1.0, 0.8, 0.6))
    tibia.rotation_euler = (Vector((3.9, -1.0, 0)) - tibia.location).to_track_quat("-Z", "Y").to_euler()
    tibia.data.spot_size, tibia.data.spot_blend, tibia.data.shadow_soft_size = math.radians(50), 0.5, 0.15
    for l in (fria, tibia):  # apagadas en la escena 1, que ya está renderizada sin ellas
        l.data.volume_factor = 0
        energia = l.data.energy
        l.data.energy = 0
        l.data.keyframe_insert("energy", frame=420)
        l.data.energy = energia
        l.data.keyframe_insert("energy", frame=421)

    sonda = bpy.data.objects.new("GI baño", bpy.data.lightprobes.new("GI baño", "VOLUME"))
    bpy.context.collection.objects.link(sonda)
    sonda.location, sonda.scale = (3.57, -0.5, H / 2), (0.85, 1.32, H / 2)
    sonda.data.resolution_x, sonda.data.resolution_y, sonda.data.resolution_z = 8, 12, 8
    return sonda


def hornear_bano(s, sonda):
    """La sonda del baño se hornea en la escena 3 (con el living atenuado), sin tocar la del living."""
    s.frame_set(700)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    sonda.select_set(True)
    bpy.context.view_layer.objects.active = sonda
    bpy.ops.object.lightprobe_cache_bake(subset="ACTIVE")


# --- el dragón ---------------------------------------------------------------------------------

DRAGON_ESCALA = 0.65  # la cabeza mide ~70 cm y apenas pasa por la puerta de 90 cm


def ocultar(objetos, desde=None, hasta=None):
    """Visible solo entre los cuadros desde y hasta (incluidos)."""
    for o in objetos:
        if desde:
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=desde - 1)
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=desde)
        if hasta:
            o.hide_render = False
            o.keyframe_insert("hide_render", frame=hasta)
            o.hide_render = True
            o.keyframe_insert("hide_render", frame=hasta + 1)


def dragon_en_pasillo():
    """El dragón, en el pasillo y mirando a la puerta (+x). No cabe: el cuerpo queda en el pasillo y
    solo entran el cuello, que se estira, y la cabeza. Está oculto en la escena 1 (allí es solo una sombra)
    y desde que se va."""
    arm, cuerpo = dragon(accion=None)
    arm.scale = (DRAGON_ESCALA,) * 3
    arm.rotation_mode = "XYZ"  # viene en cuaterniones: sin esto, rotation_euler no hace nada
    arm.rotation_euler.z = math.radians(90)
    arm.location = (-5.6, 0.65, 0)
    for n in ("Neck0", "Neck1", "Neck2", "Neck3"):
        # El IK del cuello puede estirarlo para alcanzar la cabeza: así llega al sofá sin que el cuerpo
        # entre al living. Escalar los huesos no sirve: el IK no lo considera y se pasa del objetivo.
        arm.pose.bones[n].ik_stretch = 0.5
    arm.data.bones["Head"].inherit_scale = "NONE"  # el cuello se estira; la cabeza no
    # En reposo las manos quedan 1,7 m delante del origen, más adelante que el cuello: entrarían al
    # living. Van al piso bajo el pecho.
    for nombre, x in (("LeftHandTarget", 0.55), ("RightHandTarget", -0.55)):
        pb = arm.pose.bones[nombre]
        pb.matrix = Matrix.Translation((x, -0.6, 0.05)) @ arm.data.bones[nombre].matrix_local.to_3x3().to_4x4()
    # Solo se ven la cabeza y el cuello. El resto de la malla se recorta: al estirarse el cuello, los
    # hombros y brazos (que tienen algo de peso en sus huesos) se asomaban por la puerta.
    grupos = cuerpo.vertex_groups
    minimo = {grupos[n].index: 0.05 for n in ("Neck0", "Neck1", "Neck2", "Neck3", "Head", "Jaw", "Teeth")}
    for n in ("UpperBack", "LowerBack"):  # del tronco, solo lo suyo: si no, cuelgan jirones de alas
        minimo[grupos[n].index] = 0.5
    visible = grupos.new(name="visible")
    visible.add([v.index for v in cuerpo.data.vertices if any(g.weight > minimo.get(g.group, 2) for g in v.groups)], 1.0, "REPLACE")
    cuerpo.modifiers.new("Solo cabeza y cuello", "MASK").vertex_group = "visible"
    ojos = [o for o in bpy.data.objects if o.name.startswith("Ojo dragón")]
    ocultar([cuerpo, *ojos], desde=421, hasta=1560)
    ocultar([bpy.data.objects["sombra del dragón"]], hasta=420)
    return arm


def mira(yaw, pitch=0):
    """Dirección en el mundo: yaw desde +x hacia +y, pitch hacia arriba (grados)."""
    y, p = math.radians(yaw), math.radians(pitch)
    return Vector((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))


def cabeza_dragon(arm, f, punto, direccion, boca=0):
    """Lleva HeadTarget (que arrastra el cuello por IK y le da su giro a la cabeza) a `punto` del
    mundo, con la cabeza mirando a `direccion`, y abre la mandíbula `boca` grados. Clave en f."""
    bpy.context.scene.frame_set(f)  # el cuerpo se mueve: el espacio del armature depende del cuadro
    pb, hueso = arm.pose.bones["HeadTarget"], arm.data.bones["HeadTarget"]
    inv = arm.matrix_world.inverted()
    reposo = hueso.matrix_local.to_3x3().normalized()
    d = (inv.to_3x3() @ Vector(direccion)).normalized()
    giro = reposo.col[1].normalized().rotation_difference(d).to_matrix() @ reposo
    pb.matrix = Matrix.Translation(inv @ Vector(punto)) @ giro.to_4x4()
    pb.keyframe_insert("location", frame=f)
    pb.keyframe_insert("rotation_quaternion", frame=f)
    mandibula = arm.pose.bones["Jaw"]
    mandibula.rotation_quaternion = Euler((math.radians(boca), 0, 0)).to_quaternion()
    mandibula.keyframe_insert("rotation_quaternion", frame=f)


def parpadeo(f):
    """El dragón cierra los ojos (aplana el globo en su eje vertical) en f, f+2 y los abre en f+5."""
    for o in (bpy.data.objects["Ojo dragón izq"], bpy.data.objects["Ojo dragón der"]):
        for df, k in ((-1, 1), (2, 0.06), (3, 0.06), (6, 1)):
            o.scale = (1, k, 1)
            o.keyframe_insert("scale", frame=f + df)


def animar_dragon(arm):
    """La cabeza entra, busca, olfatea el sofá, recibe a las gatas, estornuda y se va."""
    for f, lx in ((421, -5.6), (440, -5.2), (470, -4.5), (480, -4.4), (540, -4.2), (610, -3.9),
                  (1380, -3.9), (1500, -4.4), (1530, -5.0), (1555, -6.2)):
        arm.location.x = lx
        arm.keyframe_insert("location", index=0, frame=f)
    claves = [
        # escena 2: entra por el pasillo, asoma, busca, ve a las gatas y olfatea el sofá
        (421, (-3.5, 0.65, 1.25), mira(0, -10), 0), (440, (-3.0, 0.63, 1.2), mira(0, -10), 0),
        (470, (-2.2, 0.62, 1.1), mira(3, -12), 4), (480, (-2.0, 0.6, 1.05), mira(5, -12), 0),
        (495, (-1.95, 0.62, 1.0), mira(28, -12), 0), (510, (-1.95, 0.6, 1.0), mira(-22, -14), 0),
        (525, (-1.92, 0.62, 0.98), mira(18, -15), 0), (540, (-1.8, 0.7, 0.85), mira(25, -20), 10),
        (560, (-1.72, 0.6, 0.8), mira(-12, -18), 0), (590, (-1.7, 0.55, 0.78), mira(-32, -16), 0),
        (610, (-1.6, 0.92, 0.65), mira(30, -20), 0), (620, (-1.52, 0.95, 0.6), mira(32, -24), 3),
        (628, (-1.58, 0.92, 0.63), mira(30, -20), 0), (636, (-1.5, 0.98, 0.58), mira(35, -25), 3),
        (644, (-1.56, 0.94, 0.62), mira(30, -20), 0), (655, (-1.5, 0.97, 0.6), mira(35, -22), 0),
        # escena 3 (fuera de cuadro): sigue husmeando el living
        (700, (-1.45, 0.9, 0.7), mira(10, -18), 0), (800, (-1.4, 0.8, 0.65), mira(-15, -18), 0),
        (900, (-1.45, 0.85, 0.62), mira(0, -15), 0), (960, (-1.45, 0.82, 0.6), mira(-15, -15), 0),
        # escena 4: ve venir a las gatas; Negra le cae encima y Café le araña la nariz
        (990, (-1.4, 0.8, 0.6), mira(-20, -18), 0), (1018, (-1.35, 0.78, 0.58), mira(-18, -16), 0),
        (1043, (-1.36, 0.78, 0.58), mira(-18, -16), 0), (1046, (-1.4, 0.8, 0.52), mira(-18, -22), 6),
        (1054, (-1.37, 0.79, 0.57), mira(-18, -16), 0),
        (1074, (-1.37, 0.79, 0.57), mira(-18, -16), 0), (1077, (-1.42, 0.8, 0.62), mira(-10, -5), 10),
        (1082, (-1.38, 0.79, 0.58), mira(-18, -14), 0), (1086, (-1.38, 0.79, 0.58), mira(-18, -14), 0),
        (1089, (-1.43, 0.81, 0.63), mira(-8, -4), 12), (1094, (-1.38, 0.79, 0.58), mira(-18, -14), 0),
        (1098, (-1.38, 0.79, 0.58), mira(-18, -14), 0), (1101, (-1.44, 0.81, 0.64), mira(-6, -2), 14),
        (1110, (-1.38, 0.79, 0.58), mira(-18, -15), 0),
        (1130, (-1.38, 0.79, 0.58), mira(-14, -15), 0), (1135, (-1.4, 0.79, 0.62), mira(-18, -8), 4),
        (1142, (-1.38, 0.79, 0.58), mira(-20, -15), 0), (1155, (-1.38, 0.79, 0.58), mira(-16, -15), 0),
        (1158, (-1.4, 0.79, 0.62), mira(-18, -8), 4), (1166, (-1.38, 0.79, 0.58), mira(-18, -15), 0),
        # el estornudo: "ah... ah... ¡chú!"
        (1175, (-1.38, 0.79, 0.58), mira(-18, -15), 0), (1198, (-1.5, 0.78, 0.78), mira(-15, 15), 12),
        (1204, (-1.5, 0.78, 0.79), mira(-15, 16), 12), (1226, (-1.58, 0.77, 0.88), mira(-14, 28), 18),
        (1229, (-1.58, 0.77, 0.89), mira(-14, 29), 18), (1233, (-1.25, 0.79, 0.5), mira(-18, -30), 30),
        (1240, (-1.32, 0.79, 0.56), mira(-18, -15), 8), (1260, (-1.38, 0.8, 0.6), mira(-18, -10), 0),
        # aturdido; se retira de a poco
        (1300, (-1.4, 0.8, 0.62), mira(-5, -8), 0), (1320, (-1.42, 0.79, 0.6), mira(-25, -12), 2),
        (1340, (-1.4, 0.8, 0.63), mira(-10, -6), 0), (1380, (-1.45, 0.8, 0.65), mira(-12, -8), 0),
        (1500, (-2.0, 0.68, 0.95), mira(-5, -6), 0),
        # escena 5: sale por la puerta
        (1530, (-2.7, 0.66, 1.1), mira(0, -5), 0), (1555, (-3.6, 0.65, 1.2), mira(0, -5), 0),
    ]
    for f, punto, direccion, boca in claves:
        cabeza_dragon(arm, f, punto, direccion, boca)
    for f in (1122, 1150, 1302, 1318):
        parpadeo(f)


# --- las gatas ----------------------------------------------------------------------------------

ACCIONES = {}
COLA = ["Tail"] + [f"Tail.00{i}" for i in range(1, 8)]
# Formas de la cola en el espacio de la gata de pie (+y atrás, +z arriba), un vector por hueso.
COLAS = {
    "baja": [(0, 0.5, -0.85), (0, 0.55, -0.83), (0, 0.6, -0.8), (0, 0.8, -0.6), (0, 1, -0.2), (0, 0.9, 0.3),
             (0, 0.6, 0.8), (0, 0.3, 0.95)],
    "atras": [(0, 1, 0.05)] * 5 + [(0, 1, 0.2), (0, 1, 0.3), (0, 0.9, 0.45)],
    "arriba": [(0, 0.6, 0.8), (0, 0.2, 1), (0, 0.05, 1), (0, 0, 1), (0, 0, 1), (0, -0.1, 1), (0, -0.4, 0.9),
               (0, -0.7, 0.7)],
}


def curvas(accion):
    """Las F-curves de una acción: en Blender 5 viven en capas, tiras y bolsas de canales."""
    return [fc for capa in accion.layers for tira in capa.strips for cb in tira.channelbags for fc in cb.fcurves]


def cargar_acciones():
    with bpy.data.libraries.load(GATO) as (_, datos):
        datos.actions = ["run", "Walk"]
    ACCIONES.update(zip(("run", "Walk"), datos.actions))

    def abierta(t):  # delanteras adelante y traseras atrás (el y local de estos huesos apunta adelante)
        v = {f"{fc.data_path}{fc.array_index}": fc.evaluate(t) for fc in curvas(ACCIONES["run"])}
        g = lambda h: v.get(f'pose.bones["{h}"].location1', 0)  # noqa: E731
        return g("Foot_front_IK_L") + g("Foot_front_IK_R") - g("Foot_Back_IK_L") - g("Foot_Back_IK_R")
    ACCIONES["salto"] = max(range(1, 15), key=abierta)


def hacia(dx, dy):
    """Giro z (grados) para que la gata, que en reposo mira a -y, mire en la dirección (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy))


def a_local(arm, p):
    return arm.matrix_world.inverted() @ Vector(p)


def dir_local(arm, d):
    return (arm.matrix_world.inverted().to_3x3() @ Vector(d)).normalized()


def ubicar(arm, x, y, z, rumbo, cabeceo=0):
    """Pone la gata (su objeto) en el mundo. El rumbo toma la vuelta corta respecto del actual: si no,
    entre dos claves la gata giraría 360°."""
    previo = math.degrees(arm.rotation_euler.z)
    rumbo = previo + (rumbo - previo + 180) % 360 - 180
    arm.location = (x, y, z)
    arm.rotation_euler = (math.radians(cabeceo), 0, math.radians(rumbo))
    bpy.context.view_layer.update()


def reposo(arm):
    for pb in arm.pose.bones:
        pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    bpy.context.view_layer.update()


def clave(arm, f, huesos=True):
    """Clave de la transformación de la gata y, con huesos=True, de todos sus huesos."""
    arm.keyframe_insert("location", frame=f)
    arm.keyframe_insert("rotation_euler", frame=f)
    if huesos:
        for pb in arm.pose.bones:
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion", frame=f)
            pb.keyframe_insert("scale", frame=f)


def accion_en(arm, nombre, t):
    """Pone los huesos como los deja una acción del modelo en el cuadro t."""
    for fc in curvas(ACCIONES[nombre]):
        if fc.data_path.startswith("pose.bones"):
            pb = arm.pose.bones.get(fc.data_path.split('"')[1])
            if pb:
                getattr(pb, fc.data_path.rsplit(".", 1)[1])[fc.array_index] = fc.evaluate(t)
    bpy.context.view_layer.update()


def poner_cola(arm, direcciones, inflada=1.0):
    """Orienta la cola hueso por hueso (direcciones en el espacio del armature). Inflada: más gruesa,
    como cuando se eriza."""
    for nombre, d in zip(COLA, direcciones):
        apuntar(arm, nombre, d)
        arm.pose.bones[nombre].scale = (inflada, 1, inflada)
    bpy.context.view_layer.update()


def orejas(arm, atras):
    """atras = 0: orejas paradas; 1: aplastadas hacia atrás y afuera (miedo o enojo). La dirección se
    toma respecto de la cabeza, que puede estar girada."""
    cab = arm.pose.bones["Head"]
    giro = cab.matrix.to_3x3() @ arm.data.bones["Head"].matrix_local.to_3x3().inverted()
    for nombre, s in (("Ear", 1), ("Ear.006", -1)):
        b = arm.data.bones[nombre]
        parada_ = (b.tail_local - b.head_local).normalized()
        plana = Vector((0.75 * s, 0.6, 0.15)).normalized()
        apuntar(arm, nombre, giro @ parada_.lerp(plana, atras).normalized())


def boca(arm, abierta):
    """Abre la boca (bufido) de 0 a 1."""
    arm.pose.bones["Mouth"].rotation_quaternion = Euler((math.radians(28 * abierta), 0, 0)).to_quaternion()


def mirar(arm, punto):
    """Gira el cuello (un poco) y la cabeza para que la gata mire a un punto del mundo."""
    for hueso, cuanto in (("Neck.002", 0.35), ("Head", 1.0)):
        pb, b = arm.pose.bones[hueso], arm.data.bones[hueso]
        frente = (pb.matrix.to_3x3() @ (b.matrix_local.to_3x3().inverted() @ Vector((0, -1, 0)))).normalized()
        ojos = arm.matrix_world @ arm.pose.bones["Head"].head
        d = dir_local(arm, Vector(punto) - ojos)
        q = Quaternion().slerp(frente.rotation_difference(d), cuanto)
        pb.matrix = Matrix.Translation(pb.head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
        bpy.context.view_layer.update()


def cabeza_de(arm):
    return arm.matrix_world @ arm.pose.bones["Head"].head


# Poses. Cada una ubica la gata, arma sus huesos desde el reposo y deja la clave a cargo de quien llama.

def esfinge(arm, x, y, rumbo, lado, piso=0, cabeceo=0):
    """Echada en esfinge con la cabeza en alto (como queda tras el susto de la escena 1)."""
    ubicar(arm, x, y, piso - PISO * ESCALA, rumbo, cabeceo)
    reposo(arm)
    dormir(arm, lado)
    for n in ("Neck", "Neck.001", "Neck.002", "Head"):
        arm.pose.bones[n].rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()


def parada(arm, x, y, rumbo, piso=0, cola="baja", inflada=1.0):
    """De pie en las cuatro patas: es la pose de reposo del modelo, con la cola acomodada."""
    ubicar(arm, x, y, piso - SUELO * ESCALA, rumbo)
    reposo(arm)
    poner_cola(arm, COLAS[cola], inflada)


def carrera(arm, x, y, rumbo, t, piso=0, cabeceo=0, nombre="run"):
    """Un cuadro del ciclo de carrera (o de caminata) del modelo, con la cola estirada atrás."""
    ubicar(arm, x, y, piso - SUELO * ESCALA, rumbo, cabeceo)
    reposo(arm)
    accion_en(arm, nombre, t)
    poner_cola(arm, COLAS["atras" if nombre == "run" else "baja"])


def nivelar(arm, hueso, punto, cabeceo):
    """Lleva un controlador de pata a un punto del mundo, sin heredar el cabeceo del cuerpo (el pie
    copia su giro: si no, queda inclinado)."""
    pb, b = arm.pose.bones[hueso], arm.data.bones[hueso]
    giro = Matrix.Rotation(math.radians(-cabeceo), 3, "X") @ b.matrix_local.to_3x3().normalized()
    pb.matrix = Matrix.Translation(a_local(arm, punto)) @ giro.to_4x4()
    bpy.context.view_layer.update()


CADERA = Vector((0, 3.67, 1.92))  # articulación de la cadera (espacio del modelo)
HOMBRO = Vector((0, -2.19, 1.28))
PATA_DELANTERA = HOMBRO.z - SUELO  # del hombro al piso, de pie


def sentada(arm, x, y, rumbo, lado, piso=0, inflada=1.0):
    """Sentada: el anca en el piso, las delanteras verticales bajo los hombros y la cola rodeando las
    patas. El cuerpo se inclina lo justo para que los hombros queden a la altura de las delanteras."""
    alto_cadera = 0.065 / ESCALA  # la cadera de una gata sentada queda a ~6 cm del piso

    def altura_hombro(c):
        r = Matrix.Rotation(math.radians(c), 3, "X") @ (HOMBRO - CADERA)
        return alto_cadera + r.z
    cabeceo = min(range(-70, 1), key=lambda c: abs(altura_hombro(c) - PATA_DELANTERA))
    giro = Matrix.Rotation(math.radians(rumbo), 3, "Z") @ Matrix.Rotation(math.radians(cabeceo), 3, "X")
    cadera = Vector((x, y, piso + 0.065))
    origen = cadera - giro @ (CADERA * ESCALA)
    ubicar(arm, origen.x, origen.y, origen.z, rumbo, cabeceo)
    reposo(arm)
    rz = Matrix.Rotation(math.radians(rumbo), 3, "Z")
    frente, lateral, arriba = rz @ Vector((0, -1, 0)), rz @ Vector((1, 0, 0)), Vector((0, 0, 1))
    for s, suf in ((1, "L"), (-1, "R")):
        hombro = arm.matrix_world @ (HOMBRO + Vector((s * 0.6, 0, 0)))
        apoyo = Vector((hombro.x, hombro.y, piso))
        nivelar(arm, f"Knee_front_IK_{suf}", apoyo + arriba * 0.045, cabeceo)
        nivelar(arm, f"Foot_front_IK_{suf}", apoyo + frente * 0.02 + arriba * 0.006, cabeceo)
        anca = Vector((x, y, piso)) + lateral * s * 0.05
        nivelar(arm, f"Knee_back_IK_{suf}", anca - frente * 0.02 + arriba * 0.02, cabeceo)
        nivelar(arm, f"Foot_Back_IK_{suf}", anca + lateral * s * 0.015 + frente * 0.11 + arriba * 0.005, cabeceo)
    mirar(arm, cabeza_de(arm) + frente)
    enroscada = [(0, 0.3, -0.95), (0.15, 0.7, -0.7), (0.4, 0.85, -0.3), (0.8, 0.6, 0), (1, 0, 0),
                 (0.8, -0.6, 0), (0.5, -0.85, 0), (0.2, -1, 0)]
    poner_cola(arm, [dir_local(arm, rz @ Vector((lado * a, b, c))) for a, b, c in enroscada], inflada)


def rampante(arm, apoyo, rumbo, garra=None):
    """Parada en las patas traseras (apoyo: x, y del piso bajo ellas) con el cuerpo casi vertical.
    garra: punto del mundo que alcanza la mano derecha (el zarpazo); la izquierda queda recogida."""
    cabeceo = -48  # con más, los hombros quedan detrás de las patas traseras
    pivote = Vector((0, 2.35, SUELO))  # bajo las patas traseras, en el espacio del modelo
    giro = Matrix.Rotation(math.radians(rumbo), 3, "Z") @ Matrix.Rotation(math.radians(cabeceo), 3, "X")
    origen = Vector((*apoyo, 0)) - giro @ (pivote * ESCALA)
    ubicar(arm, origen.x, origen.y, origen.z, rumbo, cabeceo)
    reposo(arm)
    rz = Matrix.Rotation(math.radians(rumbo), 3, "Z")
    frente, lateral, arriba = rz @ Vector((0, -1, 0)), rz @ Vector((1, 0, 0)), Vector((0, 0, 1))
    for s, suf in ((1, "L"), (-1, "R")):
        pie = Vector((*apoyo, 0)) + lateral * s * 0.045
        nivelar(arm, f"Foot_Back_IK_{suf}", pie + frente * 0.03, cabeceo)
        nivelar(arm, f"Knee_back_IK_{suf}", pie - frente * 0.035 + arriba * 0.06, cabeceo)
    pecho = arm.matrix_world @ Vector((0, -2.6, 0.6))
    nivelar(arm, "Knee_front_IK_L", pecho + lateral * 0.04 + frente * 0.05, cabeceo)
    nivelar(arm, "Foot_front_IK_L", pecho + lateral * 0.04 + frente * 0.07 - arriba * 0.03, cabeceo)
    mano = Vector(garra) if garra else pecho - lateral * 0.04 + frente * 0.07
    nivelar(arm, "Knee_front_IK_R", mano - frente * 0.03 - arriba * 0.02, cabeceo)
    nivelar(arm, "Foot_front_IK_R", mano, cabeceo)
    mirar(arm, cabeza_de(arm) + frente + arriba * 0.3)
    poner_cola(arm, [dir_local(arm, rz @ Vector(d)) for d in COLAS["atras"]])


# Movimientos: claves cuadro a cuadro.

def recorrido(camino):
    """Función de la distancia recorrida -> (punto, dirección) sobre una polilínea."""
    puntos = [Vector((*p, 0)) for p in camino]
    tramos = [(a, b, (b - a).length) for a, b in zip(puntos, puntos[1:])]
    total = sum(t[2] for t in tramos)

    def en(dist):
        for a, b, largo in tramos:
            if dist <= largo:
                return a.lerp(b, dist / largo), (b - a).normalized()
            dist -= largo
        a, b, _ = tramos[-1]
        return b, (b - a).normalized()
    return en, total


def correr(arm, f0, f1, camino, nombre="run", derrape=None, periodo=None):
    """Corre (o camina, con nombre="Walk") por la polilínea de f0 a f1 a velocidad pareja.
    derrape = (desde, hasta, grados): el cuerpo gira antes que la trayectoria, como al patinar.
    periodo: cuadros por ciclo; más corto para caminar apurada sin que las patas resbalen."""
    en, total = recorrido(camino)
    ciclo = 14 if nombre == "run" else 27  # largo de la acción del modelo
    periodo = periodo or ciclo
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        p, d = en(u * total)
        _, d2 = en(min(total, u * total + 0.15))  # mira un poco adelante: los giros salen suaves
        dd = d + d2
        rumbo = hacia(dd.x, dd.y)
        if derrape and derrape[0] <= f <= derrape[1]:
            rumbo += derrape[2] * math.sin(math.pi * (f - derrape[0]) / (derrape[1] - derrape[0]))
        carrera(arm, p.x, p.y, rumbo, 1 + ((f - f0) * ciclo / periodo) % ciclo, nombre=nombre)
        clave(arm, f)


def saltar(arm, f0, f1, desde, hasta, alto, rumbo, vuelta=0):
    """Salto en arco entre dos puntos (x, y, z del piso), con las patas estiradas. vuelta: grados de
    giro hacia atrás en el aire (una voltereta)."""
    a, b = Vector(desde), Vector(hasta)
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        p = a.lerp(b, u)
        carrera(arm, p.x, p.y, rumbo, ACCIONES["salto"], piso=p.z + 4 * alto * u * (1 - u), cabeceo=vuelta * u)
        clave(arm, f)


def pose_en(arm, f, pose, *args, **kw):
    """Arma una pose y la deja en clave en f."""
    pose(arm, *args, **kw)
    clave(arm, f)


def con(arm, f, cambio):
    """Aplica un cambio (orejas, boca, mirada...) a la pose actual y deja clave en f."""
    cambio()
    bpy.context.view_layer.update()
    clave(arm, f)


def respiracion(arm, fase):
    """Respira tranquila; jadea después de correr (escenas 3 y 5) y se calma en la espera."""
    def ventana(a, b):
        return f"max(0, min(min(1, (frame - {a}) / 10), ({b} - frame) / 30))"
    fc = arm.pose.bones["Spine_controller_1"].driver_add("location", 1)
    fc.driver.expression = (f"0.12 * sin(frame / 14 + {fase}) + 0.1 * sin(frame / 3.2 + {fase}) * "
                            f"({ventana(600, 960)} + {ventana(1290, 1820)})")


def entrecerrar(arm, f, cuanto):
    """El ojo abierto de una gata se entrecierra (0: abierto; 1: casi cerrado). Clave en f."""
    for ojo in arm.children:
        nodos = ojo.active_material.node_tree.nodes if ojo.active_material else {}
        if "entrecerrar" in nodos:
            v = nodos["entrecerrar"].outputs[0]
            v.default_value = 2.0 * (1 - cuanto)  # altura (normal z) desde la que tapa el párpado
            v.keyframe_insert("default_value", frame=f)


def angulo_puerta(bisagra, f):
    for fc in curvas(bisagra.animation_data.action):
        if fc.data_path == "rotation_euler" and fc.array_index == 2:
            return fc.evaluate(f)


def cerrar_puerta(bisagra):
    """Escena 5: la puerta (abierta a 92° desde el portazo) se cierra y hace clic."""
    for f, grados in ((CIERRE[0], 92), (CIERRE[1], 0), (CIERRE[1] + 2, 1.5), (CIERRE[1] + 5, 0)):
        bisagra.rotation_euler.z = math.radians(grados)
        bisagra.keyframe_insert("rotation_euler", index=2, frame=f)


def sobre_la_cabeza(drag, f):
    """Dónde va Negra montada en el hocico del dragón en el cuadro f: punto, rumbo y cabeceo."""
    bpy.context.scene.frame_set(f)
    pb = drag.pose.bones["Head"]
    base, punta = drag.matrix_world @ pb.head, drag.matrix_world @ pb.tail
    d = (punta - base).normalized()
    p = base.lerp(punta, 0.62) + Vector((0, 0, 0.13))
    u = -d  # mira hacia los ojos del dragón
    return p, hacia(u.x, u.y), -math.degrees(math.asin(max(-1, min(1, u.z))))


def animar_gatas(s, negra, cafe, drag, bisagra):
    """Las escenas 2 a 6 de las dos gatas. Cada pose se arma desde el reposo; un frame_set() deja
    los huesos como estén animados en ese cuadro, así que los cambios chicos (con) van después de la
    pose o del frame_set que les corresponde."""
    cargar_acciones()
    for arm, fase in ((negra, 0), (cafe, 2)):
        for b in arm.data.bones:
            if b.name.startswith("Tail."):
                b.inherit_scale = "NONE"  # cola inflada sin que la escala se acumule hueso a hueso
        respiracion(arm, fase)
    s.frame_set(420)
    clave(negra, 420)
    clave(cafe, 420)

    puerta = Vector((X0, 0.65, 1.0))
    N0, C0 = (-0.80, 1.42, 30), (-0.54, 1.44, 42)

    # Escena 2. Miran la puerta con las orejas atrás, saltan del sofá y corren al baño.
    for arm, (x, y, g), lado in ((negra, N0, 1), (cafe, C0, -1)):
        pose_en(arm, 458, esfinge, x, y, g, lado, piso=SOFA)
        esfinge(arm, x, y, g, lado, piso=SOFA)
        mirar(arm, puerta)
        orejas(arm, 1)
        clave(arm, 468)
        clave(arm, 522)
    saltar(negra, 526, 541, (-0.80, 1.42, SOFA), (-0.3, 0.85, 0), 0.12, hacia(0.5, -0.57))
    correr(negra, 542, 600, [(-0.3, 0.85), (0.6, 0.25), (1.75, -0.36), (2.2, -0.45), (2.75, -0.5), (3.4, -0.75), (3.85, -1.12)],
           derrape=(578, 592, 38))
    saltar(cafe, 530, 545, (-0.54, 1.44, SOFA), (-0.05, 0.95, 0), 0.12, hacia(0.5, -0.57))
    correr(cafe, 546, 606, [(-0.05, 0.95), (0.75, 0.1), (1.8, -0.43), (2.2, -0.5), (2.75, -0.58), (3.3, -0.95), (3.95, -1.42)],
           derrape=(584, 598, 42))
    a_puerta = lambda p: hacia(2.5 - p[0], -0.2 - p[1])  # noqa: E731
    pose_en(negra, 612, esfinge, *NEGRA_BANO, a_puerta(NEGRA_BANO), 1)
    pose_en(cafe, 618, esfinge, *CAFE_BANO, a_puerta(CAFE_BANO), -1)
    for arm in (negra, cafe):
        con(arm, 640, lambda arm=arm: orejas(arm, 1))

    # Escena 3. Escondidas, se miran; Negra le da un cabezazo a Café, Café entrecierra su ojo y se
    # paran con la cola en alto.
    for arm in (negra, cafe):
        clave(arm, 760)
    con(negra, 772, lambda: mirar(negra, cabeza_de(cafe)))
    con(cafe, 774, lambda: mirar(cafe, cabeza_de(negra)))
    clave(negra, 790)
    clave(cafe, 792)
    cab_cafe, cab_negra = cabeza_de(cafe), cabeza_de(negra)
    hacia_cafe = (cab_cafe - cab_negra).normalized()

    def cabezazo():
        negra.location += Vector((hacia_cafe.x, hacia_cafe.y, 0)) * 0.05
        bpy.context.view_layer.update()
        mirar(negra, cab_cafe - Vector((0, 0, 0.05)))
    con(negra, 800, cabezazo)
    con(cafe, 801, lambda: mirar(cafe, cab_negra + Vector((0, 0, 0.04))))
    clave(negra, 810)
    clave(cafe, 811)
    pose_en(negra, 822, esfinge, *NEGRA_BANO, a_puerta(NEGRA_BANO), 1)
    con(negra, 823, lambda: mirar(negra, cabeza_de(cafe)))
    con(cafe, 824, lambda: mirar(cafe, cab_negra))
    clave(cafe, 845)
    con(cafe, 856, lambda: (mirar(cafe, Vector((2.5, -0.2, 0.3))), orejas(cafe, 0)))
    entrecerrar(cafe, 850, 0)
    entrecerrar(cafe, 861, 0.97)
    for arm, (x, y) in ((negra, NEGRA_BANO), (cafe, CAFE_BANO)):
        clave(arm, 905)
        pose_en(arm, 918, parada, x, y, a_puerta((x, y)))
        pose_en(arm, 940, parada, x, y, a_puerta((x, y)), cola="arriba")
        clave(arm, 962)

    # Escena 4. Salen a enfrentarlo: Negra le salta al hocico y Café le araña la nariz. El dragón
    # estornuda: Negra sale volando y Café retrocede. Lo encaran con la cola erizada y lo arrean.
    correr(negra, 966, 1020, [NEGRA_BANO, (3.2, -0.6), (2.4, -0.45), (1.55, -0.45), (0.75, 0.15), (-0.3, 0.55)])
    correr(cafe, 970, 1024, [CAFE_BANO, (3.3, -0.75), (2.4, -0.5), (1.55, -0.5), (0.7, 0.0), (-0.4, 0.3)])
    s.frame_set(1030)
    hocico = drag.matrix_world @ drag.pose.bones["Head"].tail
    pose_en(negra, 1026, parada, -0.3, 0.55, hacia(hocico.x + 0.3, hocico.y - 0.55), cola="arriba")
    pose_en(cafe, 1030, parada, -0.4, 0.3, hacia(hocico.x + 0.4, hocico.y - 0.3), cola="arriba")
    # El Pivot de Spine apunta a su hijo Spine.001 (ciclo del rig): con el cuerpo inclinado (montada,
    # sentada) cada evaluación parte de la anterior y diverge, y el cuerpo se estira metros. Se apaga
    # desde el corte a la escena 4; las escenas 1 a 3 ya están renderizadas con él.
    for arm in (negra, cafe):
        pivot = next(c for c in arm.pose.bones["Spine"].constraints if c.type == "PIVOT")
        for f, v in ((960.4, pivot.influence), (960.6, 0)):
            pivot.influence = v
            pivot.keyframe_insert("influence", frame=f)
    p, rumbo, cab = sobre_la_cabeza(drag, 1043)
    clave(negra, 1029)
    saltar(negra, 1030, 1042, (-0.3, 0.55, 0), (p.x, p.y, p.z), 0.28, hacia(hocico.x + 0.3, hocico.y - 0.55))
    esfinge(negra, p.x, p.y, rumbo, 1, piso=p.z, cabeceo=cab)
    orejas(negra, 1)
    clave(negra, 1043)
    for f in range(1044, 1233):  # va montada: sigue a la cabeza cuadro a cuadro
        p, rumbo, cab = sobre_la_cabeza(drag, f)
        ubicar(negra, p.x, p.y, p.z - PISO * ESCALA, rumbo, cab)
        clave(negra, f, huesos=False)
    clave(negra, 1232)
    p, rumbo, _ = sobre_la_cabeza(drag, 1233)
    saltar(negra, 1233, 1250, (p.x, p.y, p.z), (0.1, 0.15, 0), 0.3, rumbo, vuelta=-360)
    pose_en(negra, 1262, esfinge, 0.35, 0.05, hacia(-1.2, 0.5), 1)
    pose_en(negra, 1284, parada, 0.35, 0.05, hacia(-1.4, 0.6), cola="arriba", inflada=1.6)
    clave(negra, 1290)

    # Café: zarpazos a la nariz (tres), luego le bufa.
    s.frame_set(1072)
    punta = drag.matrix_world @ drag.pose.bones["Head"].tail
    al_hocico = Vector((punta.x + 0.4, punta.y - 0.3, 0)) - Vector((punta.x, punta.y, 0))
    apoyo = Vector((punta.x, punta.y, 0)) + al_hocico.normalized() * 0.2
    r_cafe = hacia(-al_hocico.x, -al_hocico.y)
    clave(cafe, 1062)
    pose_en(cafe, 1068, rampante, apoyo.xy, r_cafe)
    for f0 in (1072, 1084, 1096):
        s.frame_set(f0)
        punta = drag.matrix_world @ drag.pose.bones["Head"].tail
        lat = Matrix.Rotation(math.radians(r_cafe), 3, "Z") @ Vector((1, 0, 0))
        punta += Vector((0, 0, 0.08))  # la nariz está sobre el hueso
        for df, (l, z) in ((0, (-0.06, 0.08)), (3, (0.0, 0.03)), (6, (0.07, -0.02))):
            pose_en(cafe, f0 + df, rampante, apoyo.xy, r_cafe, garra=punta + lat * l + Vector((0, 0, z)))
    pose_en(cafe, 1112, parada, apoyo.x, apoyo.y, r_cafe, cola="arriba", inflada=1.4)
    con(cafe, 1118, lambda: (orejas(cafe, 1), mirar(cafe, drag.matrix_world @ drag.pose.bones["Head"].head)))
    con(cafe, 1140, lambda: boca(cafe, 1))
    con(cafe, 1150, lambda: boca(cafe, 0))
    clave(cafe, 1231)
    pose_en(cafe, 1240, parada, apoyo.x + 0.35, apoyo.y - 0.3, r_cafe, cola="arriba", inflada=1.8)
    clave(cafe, 1290)
    s.frame_set(1290)  # los zarpazos movieron el cuadro: se vuelve a la pose de cada una
    for arm in (negra, cafe):  # le bufan con la cola erizada
        con(arm, 1298, lambda arm=arm: (orejas(arm, 1), boca(arm, 1), poner_cola(arm, COLAS["arriba"], 1.8)))
        con(arm, 1330, lambda arm=arm: boca(arm, 0))
        clave(arm, 1400)
    correr(negra, 1405, 1495, [(0.35, 0.05), (-0.4, 0.3), (-1.0, 0.45)], nombre="Walk")
    correr(cafe, 1410, 1500, [(apoyo.x + 0.35, apoyo.y - 0.3), (-0.6, 0.1), (-1.15, 0.2)], nombre="Walk")

    # Escena 5. Lo ven irse; detrás de la puerta (entran en el corte) la empujan hasta cerrarla y se
    # sientan jadeando, con la cola inflada.
    pose_en(negra, 1515, parada, -1.0, 0.45, hacia(-1, 0.1), cola="arriba", inflada=1.6)
    pose_en(cafe, 1520, parada, -1.15, 0.2, hacia(-1, 0.2), cola="arriba", inflada=1.6)
    correr(negra, 1522, 1545, [(-1.0, 0.45), (-1.7, 0.6)])
    correr(cafe, 1525, 1548, [(-1.15, 0.2), (-1.8, 0.35)])
    pose_en(negra, 1552, parada, -1.7, 0.6, hacia(-1, 0.05), cola="arriba", inflada=1.6)
    pose_en(cafe, 1555, parada, -1.8, 0.35, hacia(-1, 0.1), cola="arriba", inflada=1.6)
    clave(negra, 1560.4)
    clave(cafe, 1560.4)
    for f in range(1561, CIERRE[1] + 1):  # detrás de la hoja, siguiéndola mientras gira
        th = angulo_puerta(bisagra, f - 0.6 if f == 1561 else f)
        hoja, normal = Vector((math.sin(th), -math.cos(th), 0)), Vector((math.cos(th), math.sin(th), 0))
        for arm in (negra, cafe):
            contacto = Vector((*BISAGRA, 0)) + hoja * PUSH_R[arm.name] + normal * 0.03
            p = contacto + normal * 0.23
            carrera(arm, p.x, p.y, hacia(-normal.x, -normal.y), 1 + (f - 1561 + (0 if arm == negra else 9)) % 27, nombre="Walk")
            mirar(arm, contacto - Vector((0, 0, 0.1)))
            clave(arm, 1560.6 if f == 1561 else f)
    for arm in (negra, cafe):
        clave(arm, CIERRE[1] + 4)
        x, y = SENTADAS[arm.name]
        pose_en(arm, CIERRE[1] + 16, sentada, x, y, hacia(-1, 0), 1 if arm == negra else -1, inflada=1.7)
        con(arm, CIERRE[1] + 18, lambda arm=arm: orejas(arm, 0.5))

    # Escena 6. Esperan sentadas mientras pasa la tarde: una oreja, una mirada, la cola se desinfla.
    for arm, lado in ((negra, 1), (cafe, -1)):
        x, y = SENTADAS[arm.name]
        clave(arm, 1745)
        pose_en(arm, 1900, sentada, x, y, hacia(-1, 0), lado, inflada=1.0)
        clave(arm, 1950)
    for f, arm, cambio in ((1795, negra, lambda: orejas(negra, 0)), (1830, cafe, lambda: mirar(cafe, cabeza_de(negra))),
                           (1846, cafe, lambda: mirar(cafe, Vector((X0, 0.85, 0.3))))):
        s.frame_set(f)
        con(arm, f, cambio)


def claves(objeto, prop, pares):
    for f, v in pares:
        setattr(objeto, prop, v)
        objeto.keyframe_insert(prop, frame=f)


def luces_de_la_tarde(s):
    """Luces que cambian después de la escena 1: el living se atenúa mientras la cámara está en el
    baño (sus rellenos no tienen sombra y lo iluminarían a través del muro), el resplandor del pasillo
    se apaga cuando la puerta se cierra, y en la escena 6 la tarde pasa: el sol baja, se pone naranja y
    se va, y queda la luz azul del anochecer."""
    datos = bpy.data.lights
    for nombre, valor in (("Rebote del sol", 75), ("Rebote tibio", 30)):
        claves(datos[nombre], "energy", [(660, valor), (661, valor * 0.03), (960, valor * 0.03), (961, valor),
                                         (1740, valor), (1950, valor * (0.15 if nombre == "Rebote del sol" else 0))])
    claves(datos["Rebote del sol"], "color", [(1740, (1.0, 0.86, 0.72)), (1950, (0.55, 0.62, 0.9))])
    for nombre in ("Fuego", "Resplandor"):
        d = datos[nombre].animation_data.drivers[0].driver
        d.expression = f"({d.expression}) * max(0, min(1, ({CIERRE[1] + 6} - frame) / 6))"

    sol = bpy.data.objects["Sol"]
    claves(datos["Sol"], "energy", [(1740, 7), (1850, 5), (1900, 0)])
    claves(datos["Sol"], "color", [(1740, (1.0, 0.78, 0.55)), (1880, (1.0, 0.5, 0.25))])
    x0, x1, z0, z1 = VENTANA
    ventana = Vector(((x0 + x1) / 2, Y1, (z0 + z1) / 2))
    sol.keyframe_insert("rotation_euler", frame=1740)
    sol.rotation_euler = (Vector((-1.7, 0.2, 0.0)) - ventana).to_track_quat("-Z", "Y").to_euler()
    sol.keyframe_insert("rotation_euler", frame=1900)
    claves(datos["Luz de ventana"], "energy", [(1740, 260), (1950, 110)])
    claves(datos["Luz de ventana"], "color", [(1740, (0.75, 0.85, 1.0)), (1950, (0.32, 0.42, 0.85))])
    claves(datos["Relleno de caras"], "energy", [(1740, 3), (1950, 0.8)])
    gi = bpy.data.lightprobes["GI"]
    claves(gi, "intensity", [(1740, 1.0), (1950, 0.35)])
    # El cielo que se ve por la ventana se apaga hacia el azul.
    nt = s.world.node_tree
    tinte = nt.nodes.new("ShaderNodeMix")
    tinte.data_type, tinte.blend_type = "RGBA", "MULTIPLY"
    tinte.inputs["Factor"].default_value = 1.0
    hdri = next(n for n in nt.nodes if n.bl_idname == "ShaderNodeTexEnvironment")
    nt.links.new(hdri.outputs["Color"], tinte.inputs["A"])
    nt.links.new(tinte.outputs["Result"], nt.nodes["Background"].inputs["Color"])
    tono = tinte.inputs["B"]
    for f, c in ((1740, (1, 1, 1, 1)), (1950, (0.22, 0.3, 0.6, 1))):
        tono.default_value = c
        tono.keyframe_insert("default_value", frame=f)


# --- humo ---------------------------------------------------------------------------------------

def bocanada(nombre, f, centro, deriva, radio, densidad, vida):
    """Una nube de humo: una esfera de volumen que crece, se desplaza y se disipa. Solo se renderiza
    mientras dura."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1, location=centro)
    o = bpy.context.object
    o.name = nombre
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.55, 0.53, 0.5, 1)
    vol.inputs["Anisotropy"].default_value = 0.3
    coord = nt.nodes.new("ShaderNodeTexCoord")
    largo = nt.nodes.new("ShaderNodeVectorMath")
    largo.operation = "LENGTH"
    nt.links.new(coord.outputs["Object"], largo.inputs[0])
    borde = nt.nodes.new("ShaderNodeMapRange")  # 1 al centro, 0 en la superficie
    borde.inputs["From Min"].default_value, borde.inputs["To Min"].default_value, borde.inputs["To Max"].default_value = 0.3, 1, 0
    nt.links.new(largo.outputs["Value"], borde.inputs["Value"])
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value, ruido.inputs["Detail"].default_value = 2.5, 6
    nt.links.new(coord.outputs["Object"], ruido.inputs["Vector"])
    copos = nt.nodes.new("ShaderNodeMapRange")
    copos.inputs["From Min"].default_value, copos.inputs["From Max"].default_value = 0.4, 0.75
    nt.links.new(ruido.outputs["Fac"], copos.inputs["Value"])
    forma = nt.nodes.new("ShaderNodeMath")
    forma.operation = "MULTIPLY"
    nt.links.new(borde.outputs["Result"], forma.inputs[0])
    nt.links.new(copos.outputs["Result"], forma.inputs[1])
    dens = nt.nodes.new("ShaderNodeMath")
    dens.operation = "MULTIPLY"
    nt.links.new(forma.outputs["Value"], dens.inputs[0])
    nt.links.new(dens.outputs["Value"], vol.inputs["Density"])
    nt.links.new(vol.outputs["Volume"], nt.nodes["Material Output"].inputs["Volume"])
    o.data.materials.append(m)
    v = dens.inputs[1]
    for df, k in ((0, 0), (2, 1), (vida // 2, 0.55), (vida, 0)):
        v.default_value = densidad * k
        v.keyframe_insert("default_value", frame=f + df)
    o.scale = (radio * 0.25,) * 3
    o.keyframe_insert("scale", frame=f)
    o.keyframe_insert("location", frame=f)
    o.scale = (radio,) * 3
    o.location = Vector(centro) + Vector(deriva)
    o.keyframe_insert("scale", frame=f + vida)
    o.keyframe_insert("location", frame=f + vida)
    o.visible_shadow = False
    ocultar([o], desde=f, hasta=f + vida)


def humo_del_dragon(s, drag):
    """Resoplidos de las narinas y el estornudo, en la posición que tiene la cabeza en cada cuadro."""
    def narinas(f):
        s.frame_set(f)
        pb = drag.pose.bones["Head"]
        base, punta = drag.matrix_world @ pb.head, drag.matrix_world @ pb.tail
        d = (punta - base).normalized()
        horizontal = Vector((d.x, d.y, 0)).normalized()  # el humo sale al frente y sube: no se hunde en el piso
        return punta + d * 0.04 + Vector((0, 0, 0.05)), horizontal
    for i, (f, radio, densidad, vida) in enumerate([(445, 0.18, 6, 26), (468, 0.2, 6, 26), (541, 0.25, 8, 28),
                                                     (621, 0.14, 5, 20), (637, 0.14, 5, 20), (652, 0.16, 5, 22),
                                                     (1136, 0.2, 8, 24), (1159, 0.22, 8, 24), (1303, 0.18, 5, 26)]):
        p, d = narinas(f)
        bocanada(f"resoplido {i}", f, p, d * 0.25 + Vector((0, 0, 0.12)), radio, densidad * 2.5, vida)
    p, d = narinas(1233)
    bocanada("estornudo", 1233, p + d * 0.1 + Vector((0, 0, 0.1)), d * 0.9 + Vector((0, 0, 0.35)), 1.1, 30, 80)
    for i, (lado, alto) in enumerate(((0.35, 0.1), (-0.3, 0.2), (0.0, 0.45))):
        lat = Vector((-d.y, d.x, 0)) * lado
        bocanada(f"estornudo {i}", 1234 + 2 * i, p + d * 0.2, d * 0.7 + lat + Vector((0, 0, alto)), 0.7, 25, 70)


# --- escena 7: el regreso -------------------------------------------------------------------------
# Suenan las llaves y el dueño entra; las gatas se le frotan en las piernas, él acaricia a Negra y, al
# ir a cerrar, su mano se detiene sobre la quemadura que dejó el dragón. Ellas ponen cara de inocentes.

LLEGA = 1985  # el dueño empuja la puerta y empieza a caminar desde el pasillo
ABIERTA = 80  # grados de la puerta mientras el dueño está adentro
QUEMADURA = (-0.45, 1.25)  # centro de la marca (y, z en el espacio de la bisagra), en la cara del pasillo
CARICIA = 2111  # plano 7C
INOCENTES = {"Negra": (-1.45, 0.45), "Café": (-1.45, 0.70)}  # 7E: sentadas mirando al dueño


def luces_del_regreso():
    """El dueño prende la luz del pasillo (se ve bajo la puerta) y, al entrar, la lámpara del living."""
    pasillo = luz("Luz pasillo", "POINT", (-3.6, 0.65, 2.25), 0, (1.0, 0.78, 0.55))
    pasillo.data.shadow_soft_size, pasillo.data.volume_factor = 0.1, 0.3
    claves(pasillo.data, "energy", [(1960, 0), (1961, 250)])
    lampara = luz("Lámpara", "POINT", (-0.2, 0.2, H - 0.55), 0, (1.0, 0.74, 0.48))
    lampara.data.shadow_soft_size, lampara.data.volume_factor = 0.08, 0.15
    claves(lampara.data, "energy", [(2023, 0), (2025, 120)])
    datos = bpy.data.lights
    claves(datos["Rebote del sol"], "energy", [(2023, 75 * 0.15), (2025, 30)])
    claves(datos["Rebote del sol"], "color", [(2023, (0.55, 0.62, 0.9)), (2025, (1.0, 0.82, 0.62))])
    claves(bpy.data.lightprobes["GI"], "intensity", [(2023, 0.35), (2025, 0.75)])


def manilla(bisagra):
    """Suenan las llaves: la manilla baja dos veces y la puerta se abre. La palanca gira en el eje de
    la manilla (un Empty en la bisagra), no en su centro."""
    palanca = bpy.data.objects["manilla puerta principal"]
    eje = bpy.data.objects.new("eje manilla", None)
    bpy.context.collection.objects.link(eje)
    eje.parent, eje.location = bisagra, (0.045, palanca.location.y - 0.052, palanca.location.z)
    palanca.parent = eje
    palanca.location -= eje.location
    for f, g in ((1962, 0), (1965, -30), (1969, 0), (1974, -35), (1983, -35), (1999, 0)):
        eje.rotation_euler.x = math.radians(g)
        eje.keyframe_insert("rotation_euler", index=0, frame=f)
    for f, g in ((1984, 0), (1990, 14), (2001, ABIERTA + 3), (2006, ABIERTA)):
        bisagra.rotation_euler.z = math.radians(g)
        bisagra.keyframe_insert("rotation_euler", index=2, frame=f)


def quemadura(bisagra):
    """La marca del fuego del dragón en la cara de la puerta que da al pasillo: un centro carbonizado,
    un halo de hollín con vetas que suben y bordes irregulares. Es una calcomanía con transparencia,
    colgada de la bisagra. Aparece en la escena 7: las anteriores ya están renderizadas sin ella."""
    y, z = QUEMADURA
    x = -0.0235  # la hoja mide 4,5 cm: su cara del pasillo está en x = -0.0225
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, y + dy, z + dz)) for dy, dz in ((-0.34, -0.36), (0.34, -0.36), (0.34, 0.44), (-0.34, 0.44))])
    malla = bpy.data.meshes.new("quemadura")
    bm.to_mesh(malla)
    bm.free()
    o = bpy.data.objects.new("quemadura", malla)
    bpy.context.collection.objects.link(o)
    o.parent, o.visible_shadow = bisagra, False

    m = bpy.data.materials.new("Quemadura")
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]

    def nodo(tipo, **entradas):
        n = nt.nodes.new(tipo)
        for k, v in entradas.items():
            if k in n.inputs:
                n.inputs[k].default_value = v
            else:
                setattr(n, k, v)
        return n

    coord = nodo("ShaderNodeTexCoord").outputs["Object"]  # el espacio de la bisagra (o cuelga sin moverse)
    rel = nodo("ShaderNodeVectorMath", operation="SUBTRACT")
    nt.links.new(coord, rel.inputs[0])
    rel.inputs[1].default_value = (x, y, z - 0.06)
    escala = nodo("ShaderNodeVectorMath", operation="MULTIPLY")  # más alta que ancha: el fuego sube
    nt.links.new(rel.outputs["Vector"], escala.inputs[0])
    escala.inputs[1].default_value = (0, 1 / 0.3, 1 / 0.42)
    radio = nodo("ShaderNodeVectorMath", operation="LENGTH")
    nt.links.new(escala.outputs["Vector"], radio.inputs[0])
    ruido = nodo("ShaderNodeTexNoise", Scale=4.0, Detail=8.0, Roughness=0.6)
    nt.links.new(coord, ruido.inputs["Vector"])
    borde = nodo("ShaderNodeMapRange", **{"From Min": 0.3, "From Max": 0.7, "To Min": -0.3, "To Max": 0.3})
    nt.links.new(ruido.outputs["Fac"], borde.inputs["Value"])
    d = nodo("ShaderNodeMath", operation="ADD")
    nt.links.new(radio.outputs["Value"], d.inputs[0])
    nt.links.new(borde.outputs["Result"], d.inputs[1])
    carbon = nodo("ShaderNodeMapRange", **{"From Min": 0.25, "From Max": 0.55, "To Min": 1.0, "To Max": 0.0})
    nt.links.new(d.outputs["Value"], carbon.inputs["Value"])
    halo = nodo("ShaderNodeMapRange", **{"From Min": 0.4, "From Max": 1.05, "To Min": 1.0, "To Max": 0.0})
    nt.links.new(d.outputs["Value"], halo.inputs["Value"])
    estirar = nodo("ShaderNodeMapping")
    estirar.inputs["Scale"].default_value = (1, 18, 1.5)  # vetas verticales de hollín
    nt.links.new(coord, estirar.inputs["Vector"])
    vetas = nodo("ShaderNodeTexNoise", Scale=3.0, Detail=4.0)
    nt.links.new(estirar.outputs["Vector"], vetas.inputs["Vector"])
    veta = nodo("ShaderNodeMapRange", **{"From Min": 0.35, "From Max": 0.65, "To Min": 0.35, "To Max": 1.0})
    nt.links.new(vetas.outputs["Fac"], veta.inputs["Value"])
    hollin = nodo("ShaderNodeMath", operation="MULTIPLY")
    nt.links.new(halo.outputs["Result"], hollin.inputs[0])
    nt.links.new(veta.outputs["Result"], hollin.inputs[1])
    alfa = nodo("ShaderNodeMath", operation="MAXIMUM")
    nt.links.new(carbon.outputs["Result"], alfa.inputs[0])
    nt.links.new(hollin.outputs["Value"], alfa.inputs[1])
    nt.links.new(alfa.outputs["Value"], b.inputs["Alpha"])
    tono = nodo("ShaderNodeMix", data_type="RGBA")
    tono.inputs["A"].default_value, tono.inputs["B"].default_value = (0.07, 0.04, 0.022, 1), (0.01, 0.009, 0.008, 1)
    nt.links.new(carbon.outputs["Result"], tono.inputs["Factor"])
    nt.links.new(tono.outputs["Result"], b.inputs["Base Color"])
    rugosidad = nodo("ShaderNodeMapRange", **{"To Min": 0.85, "To Max": 0.5})  # el carbón brilla un poco
    nt.links.new(carbon.outputs["Result"], rugosidad.inputs["Value"])
    nt.links.new(rugosidad.outputs["Result"], b.inputs["Roughness"])
    ampollas = nodo("ShaderNodeTexNoise", Scale=60.0, Detail=6.0)
    relieve = nodo("ShaderNodeBump", Strength=0.5)
    nt.links.new(coord, ampollas.inputs["Vector"])
    nt.links.new(ampollas.outputs["Fac"], relieve.inputs["Height"])
    nt.links.new(carbon.outputs["Result"], relieve.inputs["Strength"])
    nt.links.new(relieve.outputs["Normal"], b.inputs["Normal"])
    o.data.materials.append(m)
    ocultar([o], desde=ESCENAS[7][0])
    return o


def el_regreso(s, negra, cafe, bisagra):
    """Arma y anima la escena 7. Devuelve sus planos y el de los créditos, para camaras()."""
    luces_del_regreso()
    manilla(bisagra)
    quemadura(bisagra)
    piernas, mano = dueno.piernas(), dueno.mano()
    ocultar([o for o in bpy.data.objects if o.parent == piernas], desde=ESCENAS[7][0])
    ocultar([o for o in bpy.data.objects if o.parent == mano], desde=CARICIA)

    # El dueño: espera en el pasillo, entra en tres pasos, se agacha a acariciar a Negra y (fuera de
    # cuadro, en el corte a 7D) queda junto a la puerta mirando a las gatas.
    rumbo = hacia(1, 0)
    dueno.parado(piernas, ESCENAS[7][0], (-3.35, 0.62), rumbo)
    fin, cadera, pies = dueno.caminar(piernas, LLEGA, (-3.35, 0.62), rumbo, [0.5, 0.55, 0.55])
    agachado = cadera + Vector((-0.14, 0, -0.22))
    for f, c in ((CARICIA - 6, cadera), (CARICIA + 8, agachado), (2160, agachado), (2170.4, cadera)):
        dueno.postura(piernas, f, c, rumbo, (pies["L"], pies["R"]))
    dueno.parado(piernas, 2170.6, (-2.32, 0.57), rumbo)  # detrás de la cámara de 7E, que son sus ojos

    # 7A. Oyen las llaves: paran las orejas, se levantan, se apartan del barrido de la puerta y se dan
    # vuelta a mirar. Café abre su ojo (lo tenía entrecerrado desde la escena 3).
    manilla_pt = Vector((X0 + 0.06, PUERTA[0] + 0.08, 1.0))
    entrecerrar(cafe, ESCENAS[7][0], 0.97)
    entrecerrar(cafe, 1966, 0)
    s.frame_set(1958)
    for arm in (negra, cafe):
        con(arm, 1958, lambda arm=arm: (orejas(arm, 0), mirar(arm, manilla_pt)))
    retiro = {negra: [SENTADAS["Negra"], (-1.62, 0.42), (-1.30, 0.30)],
              cafe: [SENTADAS["Café"], (-1.65, 0.80), (-1.32, 0.90)]}
    for arm, camino in retiro.items():
        x, y = camino[0]
        pose_en(arm, 1970, parada, x, y, hacia(-1, 0))
        pose_en(arm, 1975, parada, x, y, -20)  # empieza a girar por el lado de la cámara
        correr(arm, 1977, 1999, camino, nombre="Walk", periodo=14)
        x, y = camino[-1]
        al_pasillo = hacia(-2.5 - x, 0.62 - y)
        pose_en(arm, 2007, parada, x, y, al_pasillo)
        pose_en(arm, 2016, parada, x, y, al_pasillo, cola="arriba")  # lo reconocen: cola en alto
        s.frame_set(2026)
        con(arm, 2026, lambda arm=arm: mirar(arm, Vector((-2.2, 0.62, 0.3))))
        clave(arm, 2038)

    # 7B. Negra se le frota de costado por delante de las piernas; Café le da cabezazos a la izquierda.
    # Sin girarle la cabeza hacia las piernas: con el giro, mirar() la agachaba hasta el zapato.
    correr(negra, 2040, 2078, [(-1.30, 0.30), (-1.56, 0.22), (-1.64, 0.34), (-1.64, 0.48)], nombre="Walk")
    correr(negra, 2080, 2100, [(-1.63, 0.48), (-1.50, 0.55), (-1.36, 0.48), (-1.32, 0.38)], nombre="Walk", periodo=20)
    pose_en(negra, 2108, parada, -1.32, 0.38, hacia(-1, 0.15), cola="arriba")
    canilla = Vector((pies["L"].x, pies["L"].y, 0.2))
    correr(cafe, 2044, 2060, [(-1.32, 0.90), (-1.42, 0.92), (-1.50, 0.95)], nombre="Walk")
    hacia_pierna = canilla - Vector((-1.50, 0.95, 0.2))
    pose_en(cafe, 2064, parada, -1.50, 0.95, hacia(hacia_pierna.x, hacia_pierna.y), cola="arriba")
    empuje = hacia_pierna.normalized() * 0.035
    for i, f in enumerate(range(2068, 2112, 8)):  # cabezazos: se arrima, frota la mejilla y vuelve
        def cabezazo(i=i):
            if i % 2 == 0:
                cafe.location += Vector((empuje.x, empuje.y, 0))
                bpy.context.view_layer.update()
            mirar(cafe, canilla + Vector((0, 0, 0.06 if i % 2 else -0.02)))
        pose_en(cafe, f, parada, -1.50, 0.95, hacia(hacia_pierna.x, hacia_pierna.y), cola="arriba")
        con(cafe, f, cabezazo)

    # 7C. La caricia: la mano baja a la cabeza de Negra y la recorre hasta el lomo, dos veces. Negra
    # levanta la cabeza hacia la mano y entrecierra los ojos.
    s.frame_set(CARICIA)
    cabeza = cabeza_de(negra) + Vector((0, 0, 0.035))
    lomo = (negra.matrix_world @ negra.pose.bones["Spine.001"].head) + Vector((0, 0, 0.04))
    antebrazo, palma = Vector((0.6, -0.15, -0.5)), Vector((0, 0, -1))
    adelante = Vector((antebrazo.x, antebrazo.y, 0)).normalized()
    for f, punto, alto, doblar in ((CARICIA, cabeza + Vector((-0.2, -0.05, 0.45)), 0, 10),
                                   (CARICIA + 11, cabeza, 0, 35), (CARICIA + 23, lomo, 0, 30),
                                   (CARICIA + 29, cabeza.lerp(lomo, 0.5), 0.05, 25), (CARICIA + 35, cabeza, 0, 35),
                                   (CARICIA + 49, lomo, 0, 30), (CARICIA + 57, lomo + Vector((-0.15, -0.05, 0.4)), 0, 10)):
        # Con la muñeca doblada hacia arriba, el centro de la palma queda 6 cm adelante de la muñeca y
        # su piel, 3,4 cm más abajo.
        muneca = punto - adelante * 0.06 + Vector((0, 0, 0.034 + alto))
        dueno.ubicar_mano(mano, f, muneca, antebrazo, palma, doblar=doblar, cerrar=8)
    s.frame_set(CARICIA + 9)
    con(negra, CARICIA + 9, lambda: (mirar(negra, cabeza + Vector((-0.2, 0, 0.25))), orejas(negra, 0.25)))
    clave(negra, 2160)
    entrecerrar(negra, CARICIA + 10, 0)
    entrecerrar(negra, CARICIA + 16, 0.6)
    entrecerrar(negra, 2158, 0.6)
    entrecerrar(negra, 2166, 0)

    # 7D. Va a cerrar la puerta y la mano se detiene sobre la quemadura.
    s.frame_set(2190)
    hoja = bpy.data.objects["quemadura"].parent.matrix_world
    marca = hoja @ Vector((-0.0235, QUEMADURA[0], QUEMADURA[1]))
    normal = (hoja.to_3x3() @ Vector((-1, 0, 0))).normalized()  # hacia el living
    arriba = Vector((0, 0, 1))
    for f, lejos, abajo, cerrar in ((2170.6, 0.3, 0.3, 10), (2184, 0.06, 0.08, 5), (2188, 0.0, 0.075, 0),
                                    (2198, 0.0, 0.075, 0), (2204, 0.006, 0.075, 18)):
        muneca = marca + normal * (0.034 + lejos) - arriba * abajo
        dueno.ubicar_mano(mano, f, muneca, arriba - normal * 0.15, -normal, cerrar=cerrar)  # el antebrazo viene de abajo

    # 7E. Sentadas lado a lado, miran al dueño: orejas paradas, un parpadeo lento y Negra ladea la cabeza.
    dueno_ojos = Vector((-2.12, 0.57, 0.95))
    s.frame_set(2210)
    for arm, lado in ((negra, 1), (cafe, -1)):
        clave(arm, 2210.4)
        x, y = INOCENTES[arm.name]
        pose_en(arm, 2210.6, sentada, x, y, hacia(-1, 0), lado)
        con(arm, 2210.6, lambda arm=arm: (orejas(arm, 0), mirar(arm, dueno_ojos)))
        clave(arm, 2250)
        entrecerrar(arm, 2226, 0)
        entrecerrar(arm, 2232, 0.9)
        entrecerrar(arm, 2240, 0)
    s.frame_set(2222)
    con(negra, 2222, lambda: girar_mundo(negra, "Head", Vector((0, -1, 0)), 14))
    clave(negra, 2250)

    planos = [
        # nombre, inicio, desde, hacia, lente, foco, empuje, seguir
        # 7A, bajo: el pantalón termina en la cintura y no debe verse cuando el dueño está en el pasillo.
        ("7A", 1951, (-0.3, 0.58, 0.22), (-2.5, 0.68, 0.15), 40, (negra, "Head"), (0.06, 0, 0), None),
        ("7B", 2031, (-0.95, -0.30, 0.2), (-1.72, 0.62, 0.3), 24, (negra, "Head"), (-0.03, 0.03, 0), None),
        ("7C", CARICIA, (-1.2, -0.3, 0.32), (-1.42, 0.4, 0.33), 32, (negra, "Head"), (0, 0, 0), None),
        ("7D", 2171, tuple(marca + normal * 0.7 + Vector((0, 0, 0.04))), tuple(marca - Vector((0, 0, 0.03))), 40,
         tuple(marca), (0, 0, 0), None),
        ("7E", 2211, tuple(dueno_ojos), (-1.6, 0.57, 0.2), 40, (negra, "Head"), (0.02, 0, -0.02), None),
        ("8", ESCENAS[8][0], (0, 0, CREDITOS_Z + 3), (0, 0, CREDITOS_Z), 50, None, (0, 0, 0), None),
    ]
    return planos


# --- escena 8: créditos ---------------------------------------------------------------------------

CREDITOS_Z = -20  # bajo el piso, lejos de todo
CREDITOS = [
    # texto, tamaño, alto (y), tono, aparece
    ("Las gatas y el dragón", 0.11, 0.36, 1.0, 0),
    ("Gata: «Rigged and animated Cat», de Jonas Dichelle · CC BY 3.0 · adaptado", 0.034, 0.14, 0.9, 12),
    ("blendswap.com/blend/18519", 0.026, 0.095, 0.55, 12),
    ("Dragón: «simple 3d dragon model», de MattBas · CC BY-SA 4.0 · adaptado", 0.034, 0.02, 0.9, 20),
    ("opengameart.org/content/simple-3d-dragon-model", 0.026, -0.025, 0.55, 20),
    ("Dueño: «Human Base Meshes», de Blender Studio · CC0", 0.034, -0.10, 0.9, 28),
    ("Departamento: modelos, texturas y cielo de Poly Haven · CC0", 0.034, -0.175, 0.9, 36),
    ("Hecho con código y Blender", 0.03, -0.33, 0.65, 44),
]


def creditos(s):
    """Texto claro sobre negro, que aparece línea a línea y se apaga al final. En la escena 8 se oculta
    todo lo demás: si no, el pelo de las gatas se regenera en cada cuadro aunque no se vea."""
    f0, f1 = ESCENAS[8]
    textos = []
    for texto, tam, y, tono, aparece in CREDITOS:
        datos = bpy.data.curves.new(texto[:20], "FONT")
        datos.body, datos.size, datos.align_x, datos.align_y = texto, tam, "CENTER", "CENTER"
        o = bpy.data.objects.new(f"créditos: {texto[:20]}", datos)
        bpy.context.collection.objects.link(o)
        o.location = (0, y, CREDITOS_Z)
        m = bpy.data.materials.new(f"créditos {texto[:20]}")
        nt = m.node_tree
        nt.nodes.remove(nt.nodes["Principled BSDF"])
        brillo = nt.nodes.new("ShaderNodeEmission")
        brillo.inputs["Color"].default_value = (0.95 * tono, 0.92 * tono, 0.86 * tono, 1)
        nt.links.new(brillo.outputs["Emission"], nt.nodes["Material Output"].inputs["Surface"])
        fuerza = brillo.inputs["Strength"]
        for f, v in ((f0 + aparece, 0), (f0 + aparece + 15, 1), (f1 - 15, 1), (f1, 0)):
            fuerza.default_value = v
            fuerza.keyframe_insert("default_value", frame=f)
        o.data.materials.append(m)
        textos.append(o)
    fondo = caja("fondo créditos", (0, 0, CREDITOS_Z - 0.05), (6, 4, 0.02))
    fondo.data.materials.append(color("Negro", (0, 0, 0, 1), 1))
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVES", "VOLUME") and o not in (fondo, *textos):
            curva = o.animation_data and o.animation_data.action and next(
                (fc for fc in curvas(o.animation_data.action) if fc.data_path == "hide_render"), None)
            if not curva:
                if o.hide_render:  # los cortadores de los huecos: una clave en False los haría visibles
                    continue
                o.keyframe_insert("hide_render", frame=f0 - 1)
            o.hide_render = True  # con curva, sigue su animación hasta aquí
            o.keyframe_insert("hide_render", frame=f0)
    cam = bpy.data.objects["Cámara 8"]
    cam.data.type, cam.data.ortho_scale = "ORTHO", 1.9
    for o in textos + [fondo]:
        ocultar([o], desde=f0)


# --- cámaras -------------------------------------------------------------------------------


def camaras(s, cabezas, negra, cafe, drag, planos_regreso):
    """Un plano por cámara; los marcadores del timeline hacen los cortes en un solo render.
    foco: un punto del mundo, o (objeto, hueso) para que el foco lo siga. seguir: (objeto, hueso) al
    que la cámara apunta todo el plano (paneo)."""
    puerta = Vector((X0, sum(PUERTA[:2]) / 2, 0.55))
    ojo = bpy.data.objects["Ojo dragón izq"]
    cabeza_d = (drag, "Head")

    # Planos que se arman alrededor de dónde está alguien en ese momento.
    s.frame_set(500)
    ojo_2b = ojo.matrix_world.translation.copy()
    s.frame_set(850)
    m = cafe.matrix_world
    cara = m @ cafe.pose.bones["Head"].head
    frente = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
    izquierda = (m.to_3x3() @ Vector((1, 0, 0))).normalized()  # su ojo sano está a la izquierda (+x)
    cam_3c = cara + frente * 0.5 + izquierda * 0.2 + Vector((0, 0, 0.04))
    s.frame_set(1084)
    punta = drag.matrix_world @ drag.pose.bones["Head"].tail + Vector((0, 0, 0.08))  # la nariz, sobre el hueso
    hacia_gata = (cafe.matrix_world.translation - punta)
    hacia_gata.z = 0
    hacia_gata.normalize()
    costado = Vector((-hacia_gata.y, hacia_gata.x, 0))
    cam_4c = punta + hacia_gata * 0.15 - costado * 0.65 + Vector((0, 0, 0.02))
    s.frame_set(1130)
    ojo_4d = ojo.matrix_world.translation.copy()
    pb = drag.pose.bones["Head"]
    dir_cabeza = (drag.matrix_world.to_3x3() @ (pb.tail - pb.head)).normalized()
    cam_4d = ojo_4d + dir_cabeza * 0.75 + Vector((-dir_cabeza.y, dir_cabeza.x, 0)) * 0.45 + Vector((0, 0, 0.18))

    planos = [
        # nombre, inicio, desde, hacia, lente, foco, empuje, seguir
        ("1A", 1, (2.1, -1.75, 0.55), (-0.9, 1.0, 0.35), 22, None, (-0.2, 0.2, -0.05), None),
        ("1B", 121, tuple(cabezas + Vector((0.85, -1.05, 0.08))), cabezas, 85, cabezas, (0.04, 0.03, 0), None),
        ("1C", 211, (-0.6, -0.15, 0.1), puerta, 24, puerta, (0, 0, 0), None),
        ("1D", 331, (0.95, -0.45, 0.58), cabezas, 32, cabezas, (-0.08, 0.06, 0), None),
        # 2. El hocico entra, el ojo busca, las gatas huyen y la cabeza olfatea el sofá.
        ("2A", 421, (-0.7, -0.45, 0.3), (-2.5, 0.7, 1.0), 26, cabeza_d, (0.06, -0.04, 0.02), None),
        ("2B", 481, (-1.45, 1.22, 1.12), ojo_2b, 85, (ojo, ""), (0, 0, 0), (ojo, "")),
        ("2C", 526, (2.15, -1.05, 0.28), (-0.5, 0.9, 0.3), 26, (negra, "Head"), (0, 0, 0), (negra, "Spine")),
        ("2D", 591, (0.35, 0.55, 0.5), (-1.2, 1.15, 0.55), 35, cabeza_d, (-0.04, 0.02, 0), None),
        # 3. En el baño.
        ("3A", 661, (2.95, -0.15, 0.32), (4.05, -1.4, 0.15), 24, (negra, "Head"), (0.05, -0.03, 0), None),
        ("3B", 751, (3.12, -0.95, 0.22), (4.05, -1.37, 0.15), 40, (negra, "Head"), (0.02, 0, 0), None),
        ("3C", 841, tuple(cam_3c), cara, 55, (cafe, "Head"), (0, 0, 0), (cafe, "Head")),
        ("3D", 901, (3.3, -0.7, 0.4), (4.05, -1.4, 0.25), 32, (cafe, "Head"), (0, 0, 0), None),
        # 4. La pelea.
        ("4A", 961, (0.7, -0.62, 0.18), (2.5, -0.4, 0.2), 28, (negra, "Head"), (0, 0, 0), (negra, "Spine")),
        ("4B", 1021, (-0.55, -0.95, 0.5), (-1.0, 0.7, 0.55), 28, (negra, "Head"), (0, 0, 0), None),
        ("4C", 1066, tuple(cam_4c), punta, 35, punta, (0, 0, 0), None),
        ("4D", 1111, tuple(cam_4d), ojo_4d, 60, (ojo, ""), (0, 0, 0), (ojo, "")),
        ("4E", 1171, (0.45, -1.15, 0.7), (-1.2, 0.75, 0.6), 24, cabeza_d, (0, 0, 0), None),
        ("4F", 1291, (1.35, -0.55, 0.25), (-1.3, 0.75, 0.5), 28, (negra, "Head"), (0, 0, 0), None),
        ("4G", 1401, (0.35, -0.75, 0.35), (-2.2, 0.7, 0.75), 24, (negra, "Head"), (-0.1, 0.05, 0), None),
        # 5. La puerta.
        ("5A", 1501, (-0.35, -0.35, 0.22), (-2.5, 0.65, 0.9), 24, cabeza_d, (0, 0, 0), None),
        ("5B", 1561, (-1.98, 1.93, 0.62), (-2.25, 0.7, 0.2), 22, (negra, "Head"), (0, 0, 0), None),
        ("5C", 1661, (-1.15, 0.3, 0.22), (-2.2, 0.85, 0.3), 32, (negra, "Head"), (0.02, 0.01, 0), None),
        # 6. La espera.
        ("6A", 1741, (0.95, -1.25, 0.55), (-1.9, 0.75, 0.35), 24, (negra, "Head"), (0, 0, 0), None),
        ("6B", 1861, (-1.05, 0.72, 0.3), (-2.45, 0.75, 0.4), 32, (negra, "Head"), (0, 0, 0), None),
        *planos_regreso,  # 7 y 8
    ]
    finales = [p[1] for p in planos[1:]] + [s.frame_end + 1]
    for (nombre, inicio, desde, hacia_, lente, foco, empuje, seguir), fin in zip(planos, finales):
        bpy.ops.object.camera_add(location=desde)
        cam = bpy.context.object
        cam.name, cam.data.lens, cam.data.clip_start = f"Cámara {nombre}", lente, 0.02
        cam.rotation_euler = (Vector(hacia_) - Vector(desde)).to_track_quat("-Z", "Y").to_euler()
        if foco:
            cam.data.dof.use_dof = True
            cam.data.dof.aperture_fstop = 2.8
            if isinstance(foco[0], bpy.types.Object):
                cam.data.dof.focus_object = foco[0]
                cam.data.dof.focus_subtarget = foco[1]
            else:
                cam.data.dof.focus_distance = (Vector(foco) - Vector(desde)).length
        if seguir:
            c = cam.constraints.new("DAMPED_TRACK")
            c.target, c.subtarget, c.track_axis = seguir[0], seguir[1], "TRACK_NEGATIVE_Z"
        cam.keyframe_insert("location", frame=inicio)  # empuje lento de cámara durante el plano
        cam.location += Vector(empuje)
        cam.keyframe_insert("location", frame=fin - 1)
        # Opacidad de los bigotes (ver bigotes()): cuántos píxeles cubre su grosor a esta distancia.
        if inicio <= ESCENAS[1][1]:
            distancia = (cabezas - Vector(desde)).length
        else:
            s.frame_set((inicio + fin) // 2)
            distancia = min((cabeza_de(a) - cam.matrix_world.translation).length for a in (negra, cafe))
        cubre = GROSOR_BIGOTE * lente * s.render.resolution_x / (distancia * cam.data.sensor_width)
        s["bigotes"] = min(1.0, 1.5 * cubre)
        s.keyframe_insert('["bigotes"]', frame=inicio)
        s.keyframe_insert('["bigotes"]', frame=fin - 1)
        s.timeline_markers.new(nombre, frame=inicio).camera = cam
    # El estornudo sacude la cámara.
    cam = bpy.data.objects["Cámara 4E"]
    s.frame_set(1233)
    base = cam.location.copy()
    for f, d in ((1233, (0, 0, 0)), (1235, (0.03, 0, 0.02)), (1237, (-0.025, 0.01, -0.015)),
                 (1239, (0.015, 0, 0.01)), (1242, (0, 0, 0))):
        cam.location = base + Vector(d)
        cam.keyframe_insert("location", frame=f)
    s.camera = bpy.data.objects["Cámara 1A"]


def configurar_render(s):
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y = ANCHO, ALTO
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, FPS * SEGUNDOS
    s.render.use_motion_blur = True
    s.view_settings.exposure = 0.7
    e = s.eevee
    e.taa_render_samples = 32  # con 64 tarda 1,4 veces más y no se nota la diferencia
    e.use_raytracing = True
    e.use_fast_gi = True
    e.use_shadows = True
    e.use_volumetric_shadows = True
    e.volumetric_tile_size, e.volumetric_samples = "8", 32  # el polvo es tenue: no necesita más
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
    if "--rapido" in args:  # para revisar cuadros: la mitad de resolución, pocas muestras y poco pelo
        s.render.resolution_percentage = 50
        s.eevee.taa_render_samples = 8
        s.render.use_motion_blur = False
        for st in bpy.data.particles:
            if st.rendered_child_count > 1:
                st.rendered_child_count = 60
    if "--cuadro" in args:
        renderizar_cuadros(s, [int(n) for n in args[args.index("--cuadro") + 1].split(",")])
    elif "--escena" in args:  # una escena por archivo: el corto entero son horas de render
        n = int(args[args.index("--escena") + 1])
        s.frame_start, s.frame_end = ESCENAS[n]
        s.render.use_motion_blur = n not in (3, 6, 8)  # escenas quietas: el desenfoque cuesta ~5 s por cuadro
        s.render.filepath = os.path.join(AQUI, "render", f"escena-{n}.mp4")
        bpy.ops.render.render(animation=True)
    else:
        bpy.ops.render.render(animation=True)
