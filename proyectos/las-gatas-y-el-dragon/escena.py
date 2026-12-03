"""Las gatas y el dragón, escenas 1 a 8 (con el regreso del dueño y los créditos). El guión está en
guion.md. Usa los nuevos modelos procedurales propios del repo (`modelos/gato` con presets NEGRA y
CAFE tuerta, y `modelos/dragon` Dragón Chino). El render completo son horas: se renderiza por escena
y se unen con unir.sh.

    ./render.sh proyectos/las-gatas-y-el-dragon --escena 2                -> render/escena-2.mp4
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,150           -> render/cuadro-60.png, ...
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60,150 --rapido  -> igual, en borrador
    ./render.sh proyectos/las-gatas-y-el-dragon --cuadro 60 --cycles      -> fuerza Cycles CPU
    proyectos/las-gatas-y-el-dragon/unir.sh                               -> render/video.mp4
"""
import ctypes.util
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
for _p in (AQUI, RAIZ):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from dragon import DRAGON_PRESET, dragon, objetos_dragon  # noqa: E402
import dueno  # noqa: E402
from modelos.dragon import poses as DP  # noqa: E402
from modelos.dragon.efectos import disparar_resoplido  # noqa: E402
from modelos.gato import poses as GP  # noqa: E402
from modelos.gato.generar_gato import crear_gato  # noqa: E402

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


def _ocultar_curvas_en_viewport(ocultar_mod: bool):
    """Desactiva temporalmente deformadores de Hair Curves durante el horneado de claves."""
    for o in bpy.data.objects:
        if o.type == "CURVES":
            for m in o.modifiers:
                m.show_viewport = not ocultar_mod


def escena(s, cantidad_pelo=48000, cantidad_melena=11000, preset_dragon=DRAGON_PRESET):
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
    negra = gata("Negra", preset="NEGRA", donde=(-0.82, 1.44), giro=30, fase=0, lado=1, altura=SOFA,
                 cantidad_pelo=cantidad_pelo, hornear=True, semilla=42)
    cafe = gata("Café", preset="CAFE", donde=(-0.54, 1.46), giro=42, fase=2, lado=-1, altura=SOFA,
                cantidad_pelo=cantidad_pelo, hornear=False, semilla=107,
                contextura=0.25, largo_pelo=1.12)
    oreja(negra, 176)
    s.frame_set(1)  # los keyframes del susto dejan cargada la pose alerta: se mide dormida
    cabezas = sum((cabeza_de(a) for a in (negra, cafe)), Vector()) / 2
    # Relleno suave desde el lado de las cámaras: el sol entra por detrás y deja las caras a oscuras.
    relleno = luz("Relleno de caras", "AREA", cabezas + Vector((0.7, -0.6, 0.35)), 3, (1.0, 0.88, 0.75))
    relleno.rotation_euler = (cabezas - relleno.location).to_track_quat("-Z", "Y").to_euler()
    relleno.data.size, relleno.data.volume_factor = 0.8, 0

    iluminacion_global(s)
    compositor(s)

    # Escenas 2 a 8, armadas después de hornear la luz del living.
    _ocultar_curvas_en_viewport(True)  # armar la animación evalúa la escena cientos de veces: sin pelo es rápido
    sonda = bano()
    drag_data = dragon_en_pasillo(cantidad_melena=cantidad_melena, preset=preset_dragon)
    drag = drag_data["armature"]
    _ocultar_curvas_en_viewport(True)  # también desactiva la melena recién creada del dragón
    animar_dragon(drag)
    cerrar_puerta(puerta_principal)
    animar_gatas(s, negra, cafe, drag, puerta_principal)
    luces_de_la_tarde(s)
    humo_del_dragon(s, drag)
    hornear_bano(s, sonda)
    planos = el_regreso(s, negra, cafe, puerta_principal)
    camaras(s, cabezas, negra, cafe, drag_data, planos)
    creditos(s)
    _ocultar_curvas_en_viewport(False)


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


def iluminacion_global(s):
    """Sonda de volumen horneada en el living (solo en EEVEE; Cycles calcula GI nativamente)."""
    sonda = bpy.data.objects.new("GI", bpy.data.lightprobes.new("GI", "VOLUME"))
    bpy.context.collection.objects.link(sonda)
    sonda.location, sonda.scale = (0, 0, H / 2), ((X1 - X0) / 2, (Y1 - Y0) / 2, H / 2)
    sonda.data.resolution_x, sonda.data.resolution_y, sonda.data.resolution_z = 16, 12, 8
    if s.render.engine == "BLENDER_EEVEE":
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
# Modelo genérico de gato doméstico (`modelos/gato`), escala 1:1 en metros, mira hacia -Y y pisa en
# Z = 0. Incluye Hair Curves, bigotes, párpados reales, pupila animable y preset CAFE (torbie tuerta).
GROSOR_BIGOTE = 0.00014  # diámetro en la raíz, en metros (controla s["bigotes"] en camaras())
GATAS_DATA = {}


def es_tuerta_der(arm):
    return arm.get("tuerta_R", 0.0) > 0.5


def fijar_ojos(arm, blink=None, squint=None, wide=None, pupila=None):
    """Configura los ojos respetando el ojo derecho cerrado de Café (`tuerta_R = 1.0`)."""
    tuerta = es_tuerta_der(arm)
    if blink is not None:
        arm["blink_L"] = float(blink)
        arm["blink_R"] = 0.0 if tuerta else float(blink)
    if squint is not None:
        arm["squint_L"] = float(squint)
        arm["squint_R"] = 0.0 if tuerta else float(squint)
    if wide is not None:
        arm["wide_eyes"] = float(wide)
    if pupila is not None:
        arm["pupil_dilation"] = float(pupila)
    arm.update_tag()


def gata(nombre, preset, donde, giro, fase, lado, altura=0, cantidad_pelo=48000, hornear=False, semilla=42,
         contextura=0.0, largo_pelo=1.0):
    """Agrega una instancia del modelo genérico de gato dormida en esfinge sobre el sofá o piso."""
    col = bpy.data.collections.new(f"Gata_{nombre}")
    bpy.context.scene.collection.children.link(col)
    datos = crear_gato(
        coleccion=col,
        nombre=nombre,
        preset=preset,
        cantidad_pelo=cantidad_pelo,
        largo_pelo=largo_pelo,
        contextura=contextura,
        hornear_acciones=hornear,
        semilla=semilla,
    )
    arm = datos["armature"]
    arm.name = nombre
    GATAS_DATA[nombre] = datos

    # Desactivar temporalmente Hair Curves mientras armamos las poses de la escena 1
    for obj_h in (datos["pelaje"], datos["bigotes"]):
        for m in obj_h.modifiers:
            m.show_viewport = False

    ubicar(arm, donde[0], donde[1], altura, giro)
    GP.pose_esfinge(arm, lado=lado, dormido=True)
    cola_enroscada_piso(arm, lado)
    retraer_garras(arm)
    fijar_ojos(arm, blink=1.0, squint=0.0, wide=0.0, pupila=0.25)
    clave(arm, 1)
    clave(arm, SUSTO)

    # Susto en SUSTO: levantan la cabeza de golpe con ojos abiertos y pupilas dilatadas
    GP.pose_esfinge(arm, lado=lado, dormido=False)
    cola_enroscada_piso(arm, lado)
    retraer_garras(arm)
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.65, pupila=0.95)
    arm["whiskers_mood"] = 0.65
    clave(arm, SUSTO + 5)

    respiracion(arm, fase)

    for obj_h in (datos["pelaje"], datos["bigotes"]):
        for m in obj_h.modifiers:
            m.show_viewport = True
    bpy.context.view_layer.update()
    return arm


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


def oreja(arm, frame):
    """Dos tics rápidos de la oreja izquierda, como cuando un gato dormido oye algo."""
    bpy.context.scene.frame_set(frame)
    pb = arm.pose.bones["ear_base.L"]
    reposo_q = pb.rotation_quaternion.copy()
    giro = reposo_q @ Euler((math.radians(-22), math.radians(32), math.radians(-14)), "XYZ").to_quaternion()
    for dt, q in ((0, reposo_q), (3, giro), (7, reposo_q), (11, giro), (14, reposo_q)):
        pb.rotation_quaternion = q
        pb.keyframe_insert("rotation_quaternion", frame=frame + dt)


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
PUSH_R = {"Negra": 0.56, "Café": 0.28}  # a qué distancia de la bisagra empuja cada una en dos patas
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
    """La sonda del baño se hornea en la escena 3 (solo en EEVEE)."""
    if s.render.engine != "BLENDER_EEVEE":
        return
    s.frame_set(700)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    sonda.select_set(True)
    bpy.context.view_layer.objects.active = sonda
    bpy.ops.object.lightprobe_cache_bake(subset="ACTIVE")


# --- el dragón ---------------------------------------------------------------------------------

DRAGON_ESCALA = 0.85  # cabeza ~64 cm y cornamenta ~57 cm: pasa limpia por la puerta de 90 cm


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


def dragon_en_pasillo(cantidad_melena=11000, preset=DRAGON_PRESET):
    """El Dragón Chino, en el pasillo y mirando a la puerta (+x). Su cuerpo queda en el pasillo y
    solo entran el cuello serpentino (IK + stretch), la cabeza, melena y bigotes. Oculto en escena 1
    (allí es solo sombra) y después de irse."""
    col = bpy.data.collections.new("Dragon_Chino")
    bpy.context.scene.collection.children.link(col)
    datos = dragon(preset=preset, cantidad_melena=cantidad_melena, con_efectos=True, coleccion=col)
    arm = datos["armature"]
    arm.scale = (DRAGON_ESCALA,) * 3
    arm.rotation_mode = "XYZ"
    arm.rotation_euler.z = math.radians(90)  # local -Y -> mundo +X (hacia el living)
    arm.location = (-5.3, 0.65, 0.0)
    DP.reset_pose(arm)
    arm["head_ik_influence"] = 1.0
    arm["neck_stretch"] = 0.55
    arm["eye_track_influence"] = 0.0  # los ojos miran donde apunta la cabeza (más limpio con IK)
    arm["pupil_dilation"] = 0.30
    # Recoger suavemente las manitos delanteras en el pasillo para que solo entren cuello y cabeza
    for suf, signo in ((".L", 1.0), (".R", -1.0)):
        arm[f"ik_arm_{suf[1]}"] = 0.0
        arm.pose.bones[f"upper_arm{suf}"].rotation_euler = (math.radians(-35.0), 0.0, math.radians(-18.0 * signo))
        arm.pose.bones[f"forearm{suf}"].rotation_euler = (math.radians(38.0), 0.0, 0.0)
    # Sutil onda natural en la cola/tronco para que la silueta en el pasillo se sienta orgánica
    for i, gz in enumerate((2, 3, 2, 0, -2, -3, -2, 0), start=1):
        arm.pose.bones[f"spine_{i:02d}"].rotation_euler.z = math.radians(gz)
    ocultar(objetos_dragon(datos), desde=421, hasta=1560)
    ocultar([bpy.data.objects["sombra del dragón"]], hasta=420)
    bpy.context.view_layer.update()
    return datos


def mira(yaw, pitch=0):
    """Dirección en el mundo: yaw desde +x hacia +y, pitch hacia arriba (grados)."""
    y, p = math.radians(yaw), math.radians(pitch)
    return Vector((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))


def cabeza_dragon(arm, f, punto, direccion, boca=0, snarl=0.0, brow_angry=0.0, brow_curious=0.0, pupil=0.30):
    """Lleva `ctrl_head_target` (IK de 7 vértebras + rotación de `head`) a `punto` del mundo con la
    cabeza mirando a `direccion`, abre la mandíbula `boca` grados y ondula los bigotes. Clave en f."""
    bpy.context.scene.frame_set(f)  # el cuerpo se mueve: el espacio del armature depende del cuadro
    pb = arm.pose.bones["ctrl_head_target"]
    inv = arm.matrix_world.inverted()
    d_loc = (inv.to_3x3() @ Vector(direccion)).normalized()
    q = d_loc.to_track_quat("Y", "Z")  # +Y local del hueso apunta a `direccion`, +Z arriba
    pb.matrix = Matrix.Translation(inv @ Vector(punto)) @ q.to_matrix().to_4x4()
    pb.keyframe_insert("location", frame=f)
    pb.keyframe_insert("rotation_euler", frame=f)

    DP.abrir_boca(arm, boca, snarl=snarl)
    mandibula = arm.pose.bones["jaw"]
    mandibula.keyframe_insert("rotation_euler", frame=f)

    # Bigotes largos (lóngxū): barridos ligeramente hacia atrás en la pelea (4C) para despejar el hocico
    DP.ondular_bigotes(arm, fase=f * 0.08, amplitud_deg=9.0 + 0.2 * boca)
    barrido = math.radians(-28.0) if 1060 <= f <= 1115 else 0.0
    for suf, signo in ((".L", 1.0), (".R", -1.0)):
        if barrido:
            arm.pose.bones[f"whisker_01{suf}"].rotation_euler.z += barrido * signo
            arm.pose.bones[f"whisker_02{suf}"].rotation_euler.z += barrido * 0.5 * signo
        for k in range(1, 6):
            arm.pose.bones[f"whisker_{k:02d}{suf}"].keyframe_insert("rotation_euler", frame=f)

    for prop, val in (
        ("snarl_roar", snarl),
        ("brow_angry", brow_angry),
        ("brow_curious", brow_curious),
        ("pupil_dilation", pupil),
    ):
        arm[prop] = float(val)
        arm.keyframe_insert(f'["{prop}"]', frame=f)


def parpadeo(arm, f, nictitante=False):
    """Parpadeo real con párpados topológicos del dragón (y membrana nictitante opcional)."""
    for df, k in ((-1, 0.0), (2, 1.0), (3, 1.0), (6, 0.0)):
        for prop in ("blink_L", "blink_R"):
            arm[prop] = k
            arm.keyframe_insert(f'["{prop}"]', frame=f + df)
    if nictitante:
        for df, k in ((-1, 0.0), (2, 0.9), (4, 0.9), (7, 0.0)):
            for prop in ("nictitating_L", "nictitating_R"):
                arm[prop] = k
                arm.keyframe_insert(f'["{prop}"]', frame=f + df)


def animar_dragon(arm):
    """La cabeza entra, busca, olfatea el sofá, recibe a las gatas, estornuda y se va."""
    # El tronco y las manitos quedan siempre dentro del pasillo detrás del muro (x < -2.74 m)
    for f, lx in ((421, -5.3), (440, -4.9), (470, -4.55), (480, -4.35), (540, -4.20), (610, -4.05),
                  (1380, -4.05), (1500, -4.55), (1530, -5.1), (1555, -6.0)):
        arm.location.x = lx
        arm.keyframe_insert("location", index=0, frame=f)

    # Respiración sutil del tórax durante toda su estancia
    br = arm.pose.bones["breathing"]
    for f in range(421, 1561, 15):
        inh = 0.5 + 0.5 * math.sin((f - 421) * 2.0 * math.pi / 72.0)
        br.scale = (1.0 + 0.06 * inh, 1.0 + 0.03 * inh, 1.0 + 0.06 * inh)
        br.keyframe_insert("scale", frame=f)

    claves_cab = [
        # (frame, punto, direccion, boca, snarl, brow_angry, brow_curious, pupil)
        # escena 2: entra por el pasillo, asoma, busca, ve a las gatas y olfatea el sofá
        (421, (-3.4, 0.65, 1.25), mira(0, -10), 0, 0.0, 0.0, 0.4, 0.35),
        (440, (-2.9, 0.63, 1.20), mira(0, -10), 0, 0.0, 0.0, 0.5, 0.35),
        (470, (-2.2, 0.62, 1.10), mira(3, -12), 5, 0.1, 0.0, 0.6, 0.35),
        (480, (-2.0, 0.60, 1.05), mira(5, -12), 0, 0.0, 0.0, 0.7, 0.30),
        (486, (-1.95, 0.65, 1.02), mira(36, -8), 0, 0.0, 0.0, 0.8, 0.28),
        (500, (-1.92, 0.60, 1.00), mira(0, -14), 0, 0.0, 0.0, 0.8, 0.25),
        (513, (-1.94, 0.55, 0.98), mira(-38, -15), 0, 0.0, 0.0, 0.7, 0.25),
        (525, (-1.88, 0.66, 0.94), mira(26, -20), 4, 0.1, 0.1, 0.6, 0.42),
        (540, (-1.80, 0.70, 0.85), mira(25, -20), 12, 0.2, 0.2, 0.5, 0.40),
        (560, (-1.72, 0.60, 0.80), mira(-12, -18), 0, 0.0, 0.0, 0.6, 0.35),
        (590, (-1.70, 0.55, 0.78), mira(-32, -16), 0, 0.0, 0.0, 0.6, 0.35),
        (610, (-1.52, 0.84, 0.82), mira(28, -16), 0, 0.0, 0.0, 0.8, 0.45),
        (620, (-1.45, 0.88, 0.76), mira(32, -20), 0, 0.0, 0.0, 0.8, 0.45),
        (628, (-1.50, 0.85, 0.81), mira(30, -16), 0, 0.0, 0.0, 0.8, 0.45),
        (636, (-1.43, 0.90, 0.75), mira(34, -21), 0, 0.0, 0.0, 0.8, 0.45),
        (644, (-1.49, 0.86, 0.80), mira(30, -16), 0, 0.0, 0.0, 0.7, 0.45),
        (655, (-1.44, 0.89, 0.76), mira(33, -19), 0, 0.0, 0.0, 0.7, 0.45),
        # escena 3 (fuera de cuadro): sigue husmeando el living
        (700, (-1.45, 0.90, 0.70), mira(10, -18), 0, 0.0, 0.0, 0.5, 0.35),
        (800, (-1.40, 0.80, 0.65), mira(-15, -18), 0, 0.0, 0.0, 0.5, 0.35),
        (900, (-1.45, 0.85, 0.62), mira(0, -15), 0, 0.0, 0.0, 0.5, 0.35),
        (960, (-1.45, 0.82, 0.62), mira(-15, -15), 0, 0.0, 0.0, 0.5, 0.35),
        # escena 4: ve venir a las gatas; Negra le cae encima y Café le araña la nariz
        (990, (-1.40, 0.80, 0.62), mira(-20, -18), 0, 0.0, 0.2, 0.4, 0.40),
        (1018, (-1.35, 0.78, 0.60), mira(-18, -16), 0, 0.1, 0.3, 0.3, 0.50),
        (1043, (-1.36, 0.78, 0.60), mira(-18, -16), 0, 0.1, 0.3, 0.2, 0.55),
        (1046, (-1.40, 0.80, 0.54), mira(-18, -22), 8, 0.3, 0.5, 0.0, 0.65),
        (1054, (-1.37, 0.79, 0.59), mira(-18, -16), 0, 0.2, 0.5, 0.0, 0.50),
        (1074, (-1.37, 0.79, 0.59), mira(-18, -16), 0, 0.2, 0.5, 0.0, 0.45),
        (1077, (-1.42, 0.80, 0.64), mira(-10, -5), 14, 0.6, 0.7, 0.0, 0.65),
        (1082, (-1.38, 0.79, 0.60), mira(-18, -14), 0, 0.3, 0.6, 0.0, 0.45),
        (1086, (-1.38, 0.79, 0.60), mira(-18, -14), 0, 0.3, 0.6, 0.0, 0.45),
        (1089, (-1.43, 0.81, 0.65), mira(-8, -4), 16, 0.7, 0.8, 0.0, 0.70),
        (1094, (-1.38, 0.79, 0.60), mira(-18, -14), 0, 0.3, 0.6, 0.0, 0.45),
        (1098, (-1.38, 0.79, 0.60), mira(-18, -14), 0, 0.3, 0.6, 0.0, 0.45),
        (1101, (-1.44, 0.81, 0.66), mira(-6, -2), 18, 0.8, 0.8, 0.0, 0.75),
        (1110, (-1.38, 0.79, 0.60), mira(-18, -15), 0, 0.2, 0.5, 0.0, 0.50),
        (1130, (-1.38, 0.79, 0.60), mira(-14, -15), 0, 0.1, 0.4, 0.2, 0.40),
        (1135, (-1.40, 0.79, 0.64), mira(-18, -8), 6, 0.3, 0.4, 0.2, 0.50),
        (1142, (-1.38, 0.79, 0.60), mira(-20, -15), 0, 0.1, 0.3, 0.2, 0.45),
        (1155, (-1.38, 0.79, 0.60), mira(-16, -15), 0, 0.1, 0.3, 0.2, 0.45),
        (1158, (-1.40, 0.79, 0.64), mira(-18, -8), 6, 0.3, 0.3, 0.2, 0.50),
        (1166, (-1.38, 0.79, 0.60), mira(-18, -15), 0, 0.1, 0.2, 0.2, 0.45),
        # el estornudo: "ah... ah... ¡chú!"
        (1175, (-1.38, 0.79, 0.60), mira(-18, -15), 0, 0.1, 0.1, 0.3, 0.45),
        (1198, (-1.50, 0.78, 0.80), mira(-15, 15), 16, 0.4, 0.2, 0.5, 0.55),
        (1204, (-1.50, 0.78, 0.81), mira(-15, 16), 16, 0.4, 0.2, 0.5, 0.55),
        (1226, (-1.58, 0.77, 0.90), mira(-14, 28), 24, 0.6, 0.3, 0.6, 0.60),
        (1229, (-1.58, 0.77, 0.91), mira(-14, 29), 26, 0.7, 0.3, 0.6, 0.60),
        (1233, (-1.25, 0.79, 0.52), mira(-18, -30), 42, 0.9, 0.8, 0.0, 0.15),
        (1240, (-1.32, 0.79, 0.58), mira(-18, -15), 10, 0.3, 0.4, 0.2, 0.40),
        (1260, (-1.38, 0.80, 0.62), mira(-18, -10), 0, 0.0, 0.1, 0.4, 0.50),
        # aturdido; se retira de a poco
        (1300, (-1.40, 0.80, 0.64), mira(-5, -8), 0, 0.0, 0.0, 0.5, 0.55),
        (1320, (-1.42, 0.79, 0.62), mira(-25, -12), 4, 0.1, 0.0, 0.5, 0.55),
        (1340, (-1.40, 0.80, 0.65), mira(-10, -6), 0, 0.0, 0.0, 0.5, 0.50),
        (1380, (-1.45, 0.80, 0.67), mira(-12, -8), 0, 0.0, 0.0, 0.4, 0.45),
        (1500, (-2.00, 0.68, 0.95), mira(-5, -6), 0, 0.0, 0.0, 0.3, 0.40),
        # escena 5: sale por la puerta
        (1530, (-2.70, 0.66, 1.10), mira(0, -5), 0, 0.0, 0.0, 0.2, 0.35),
        (1555, (-3.60, 0.65, 1.20), mira(0, -5), 0, 0.0, 0.0, 0.1, 0.35),
    ]
    for f, punto, direccion, boca_, sn, ba, bc, pup in claves_cab:
        cabeza_dragon(arm, f, punto, direccion, boca_, snarl=sn, brow_angry=ba, brow_curious=bc, pupil=pup)
    for f, nict in ((1122, False), (1150, True), (1228, False), (1302, False), (1318, True)):
        parpadeo(arm, f, nictitante=nict)


# --- las gatas ----------------------------------------------------------------------------------

ACCIONES = {}
HUESOS_COLA_DRIVEN = {f"tail_{i:02d}" for i in range(2, 11)}
MAPA_COLAS = {"baja": "relajada", "atras": "atras", "arriba": "arriba", "erizada": "erizada"}


def curvas(accion):
    """Las F-curves de una acción: en Blender 5 viven en capas, tiras y bolsas de canales."""
    return [fc for capa in accion.layers for tira in capa.strips for cb in tira.channelbags for fc in cb.fcurves]


def _cerrar_ciclo(accion, ciclo):
    """Copia el valor del cuadro 1 en el cuadro `ciclo + 1` para evaluar el ciclo sin saltos."""
    for fc in curvas(accion):
        val = fc.evaluate(1.0)
        fc.keyframe_points.insert(ciclo + 1, val)
        fc.update()


def cargar_acciones():
    """Carga las acciones horneadas por `modelos/gato` (`Correr` y `Caminar`) y elige el cuadro de salto."""
    ACCIONES["Correr"] = bpy.data.actions["Correr"]
    ACCIONES["Caminar"] = bpy.data.actions["Caminar"]
    ACCIONES["run"] = ACCIONES["Correr"]
    ACCIONES["Walk"] = ACCIONES["Caminar"]
    _cerrar_ciclo(ACCIONES["Correr"], 10)
    _cerrar_ciclo(ACCIONES["Caminar"], 24)

    # Cuadro más extendido del galope (delanteras hacia -Y adelante y traseras hacia +Y atrás)
    def abierta(t):
        v = {f"{fc.data_path}{fc.array_index}": fc.evaluate(t) for fc in curvas(ACCIONES["Correr"])}
        g = lambda h: v.get(f'pose.bones["{h}"].location1', 0.0)  # noqa: E731
        return -g("ik_paw_front.L") - g("ik_paw_front.R") + g("ik_paw_back.L") + g("ik_paw_back.R")
    ACCIONES["salto"] = max(range(1, 11), key=abierta)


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


def clave(arm, f, huesos=True):
    """Clave de la transformación de la gata y, con huesos=True, de todos sus huesos y propiedades."""
    arm.keyframe_insert("location", frame=f)
    arm.keyframe_insert("rotation_euler", frame=f)
    if huesos:
        for pb in arm.pose.bones:
            if pb.name == "breathing":  # conducido por el driver de respiración/jadeo
                continue
            pb.keyframe_insert("location", frame=f)
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if pb.name not in HUESOS_COLA_DRIVEN:  # escala X/Z conducida por el driver tail_puff
                pb.keyframe_insert("scale", frame=f)
        tuerta = es_tuerta_der(arm)
        for prop in GP.PROPS_ANIMABLES:
            if prop in arm:
                if tuerta and prop in ("blink_R", "squint_R"):
                    arm[prop] = 0.0
                arm.keyframe_insert(f'["{prop}"]', frame=f)


def accion_en(arm, nombre, t):
    """Pone los huesos como los deja una acción del modelo (`Correr`/`Caminar`) en el cuadro t."""
    for fc in curvas(ACCIONES[nombre]):
        if fc.data_path.startswith("pose.bones"):
            hueso = fc.data_path.split('"')[1]
            if hueso == "breathing":
                continue
            attr = fc.data_path.rsplit(".", 1)[1]
            if attr == "scale" and hueso in HUESOS_COLA_DRIVEN:
                continue
            pb = arm.pose.bones.get(hueso)
            if pb:
                getattr(pb, attr)[fc.array_index] = fc.evaluate(t)
    if es_tuerta_der(arm):
        arm["blink_R"] = 0.0
        arm["squint_R"] = 0.0
    arm.update_tag()
    bpy.context.view_layer.update()


def poner_cola(arm, estilo, inflada=1.0):
    """Orienta la cola de 10 segmentos y aplica el erizado (`tail_puff` y `erizado`)."""
    loc, rot = arm.location.copy(), arm.rotation_euler.copy()
    puff = max(0.0, min(1.0, (inflada - 1.0) / 0.8))
    nombre = MAPA_COLAS.get(estilo, estilo) if isinstance(estilo, str) else estilo
    GP.poner_cola(arm, nombre, puff=puff)
    arm["erizado"] = puff * 0.9
    arm.update_tag()
    bpy.context.view_layer.update()
    # Evita que arm.update_tag() re-evalúe las F-curves en frame_current y sobreescriba location/rotation
    arm.location, arm.rotation_euler = loc, rot


def orejas(arm, atras):
    """atras = 0: orejas paradas; 1: aplastadas hacia atrás y afuera (miedo o enojo)."""
    GP.poner_orejas(arm, atras=atras)


def boca(arm, abierta):
    """Abre la boca (bufido) de 0 a 1 con retracción labial y colmillos."""
    arm.pose.bones["jaw"].rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    if abierta > 0.0:
        GP.rotar_armature(arm, "jaw", "X", 42.0 * abierta)
    arm["snarl_hiss"] = float(abierta)
    arm.update_tag()
    bpy.context.view_layer.update()


def cabeza_de(arm):
    """Centro del rostro (entre los ojos) en coordenadas del mundo."""
    pb = arm.pose.bones["head"]
    return arm.matrix_world @ pb.head.lerp(pb.tail, 0.55)


def mirar(arm, punto):
    """Gira suavemente cuello y cabeza para que la gata mire a `punto` del mundo."""
    ojos = cabeza_de(arm)
    d = dir_local(arm, Vector(punto) - ojos)
    for hueso, cuanto, max_deg in (("neck_2", 0.25, 22.0), ("neck_3", 0.35, 25.0), ("head", 0.90, 52.0)):
        pb, b = arm.pose.bones[hueso], arm.data.bones[hueso]
        frente = (pb.matrix.to_3x3() @ (b.matrix_local.to_3x3().inverted() @ Vector((0, -1, 0)))).normalized()
        q_full = frente.rotation_difference(d)
        ang = min(q_full.angle * cuanto, math.radians(max_deg))
        if ang > 1e-4:
            q = Quaternion(q_full.axis, ang)
            pb.matrix = Matrix.Translation(pb.head) @ q.to_matrix().to_4x4() @ Matrix.Translation(-pb.head) @ pb.matrix
            bpy.context.view_layer.update()


# Poses. Cada una ubica la gata, arma sus huesos desde el reposo y deja la clave a cargo de quien llama.

def retraer_garras(arm, nivel=-0.85):
    """Esconde por completo las garras dentro de las fundas cuando la gata está relajada/dormida."""
    for k in ("claws_front_L", "claws_front_R", "claws_back_L", "claws_back_R"):
        arm[k] = float(nivel)


def cola_enroscada_piso(arm, lado):
    """Acomoda la cola rodeando el costado `lado` apoyada suavemente en el piso/sofá (sin flotar)."""
    s = 1.0 if lado >= 0 else -1.0
    dirs = [
        (0.32 * s, 0.72, -0.62),
        (0.62 * s, 0.56, -0.55),
        (0.86 * s, 0.32, -0.40),
        (0.96 * s, -0.10, -0.18),
        (0.84 * s, -0.52, -0.05),
        (0.58 * s, -0.81, 0.0),
        (0.28 * s, -0.96, 0.0),
        (0.02 * s, -1.00, 0.0),
        (-0.24 * s, -0.97, 0.0),
        (-0.48 * s, -0.88, 0.0),
    ]
    GP.poner_cola(arm, dirs, puff=0.0)


def esfinge(arm, x, y, rumbo, lado, piso=0, cabeceo=0, dormido=False):
    """Echada en esfinge (con la cabeza en alto por defecto, como queda tras el susto)."""
    GP.pose_esfinge(arm, lado=lado, dormido=dormido)
    cola_enroscada_piso(arm, lado)
    retraer_garras(arm)
    if dormido:
        fijar_ojos(arm, blink=1.0, squint=0.0, wide=0.0, pupila=0.25)
    else:
        fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.25, pupila=0.60)
    ubicar(arm, x, y, piso, rumbo, cabeceo)


def parada(arm, x, y, rumbo, piso=0, cola="baja", inflada=1.0):
    """De pie en las cuatro patas, con la cola acomodada y leve arqueo si está erizada."""
    GP.pose_reposo(arm)
    if inflada >= 1.5:
        GP.doblar_columna(arm, flexion=24.0)
        arm["claws_front_L"] = 0.5
        arm["claws_front_R"] = 0.5
    else:
        retraer_garras(arm)
    poner_cola(arm, cola, inflada)
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.35 if inflada >= 1.4 else 0.0,
               pupila=0.80 if inflada >= 1.4 else 0.45)
    # Ubicar al final para que arm.update_tag() interno de GP/poner_cola no re-evalúe F-curves previas
    ubicar(arm, x, y, piso, rumbo)


def carrera(arm, x, y, rumbo, t, piso=0, cabeceo=0, nombre="Correr"):
    """Un cuadro del ciclo de carrera (`Correr`) o caminata (`Caminar`) del nuevo modelo."""
    ubicar(arm, x, y, piso, rumbo, cabeceo)
    GP.reposo(arm)
    accion_en(arm, nombre, t)
    retraer_garras(arm)
    es_correr = nombre in ("Correr", "run")
    poner_cola(arm, "atras" if es_correr else "baja")
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.25 if es_correr else 0.0,
               pupila=0.75 if es_correr else 0.40)
    bpy.context.view_layer.update()


def sentada(arm, x, y, rumbo, lado, piso=0, inflada=1.0):
    """Sentada con la cola rodeando las patas (pose biomecánica de `modelos/gato`)."""
    GP.pose_sentado(arm, lado=lado)
    retraer_garras(arm)
    puff = max(0.0, min(1.0, (inflada - 1.0) / 0.8))
    arm["tail_puff"] = puff
    arm["erizado"] = puff * 0.7
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.0, pupila=0.45)
    arm.update_tag()
    ubicar(arm, x, y, piso, rumbo)


def rampante(arm, apoyo, rumbo, garra=None):
    """Parada en las patas traseras lanzando un zarpazo con la mano derecha y garras afuera."""
    ubicar(arm, apoyo[0], apoyo[1], 0.0, rumbo)
    loc, rot = arm.location.copy(), arm.rotation_euler.copy()
    GP.pose_rampante(arm)
    arm.location, arm.rotation_euler = loc, rot
    bpy.context.view_layer.update()
    if garra is not None:
        hombro = arm.pose.bones["humerus.R"].head
        objetivo = a_local(arm, garra)
        delta = objetivo - hombro
        # Limitar el alcance al largo real del brazo (~22 cm) para no estirar ni desprender el hombro
        if delta.length > 0.22:
            objetivo = hombro + delta.normalized() * 0.22
        GP.mover_a(arm, "ik_paw_front.R", objetivo, rot_x_deg=-35.0, rot_z_deg=18.0)
        mirar(arm, garra)
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.45, pupila=0.90)
    arm["claws_front_R"] = 1.0
    arm["claws_front_L"] = 0.8
    arm.update_tag()
    bpy.context.view_layer.update()
    arm.location, arm.rotation_euler = loc, rot


def empujando_puerta(arm, contacto, normal, paso_fase, puff=0.75):
    """Parada en dos patas traseras empujando la puerta con ambas patas delanteras apoyadas en la hoja."""
    rumbo = hacia(-normal.x, -normal.y)
    lateral = Vector((-normal.y, normal.x, 0.0)).normalized()  # izquierda (+X local) de la gata mirando a la puerta
    base = Vector((contacto.x, contacto.y, 0.0)) + normal * 0.21
    ubicar(arm, base.x, base.y, 0.0, rumbo)
    loc, rot = arm.location.copy(), arm.rotation_euler.copy()
    GP.reposo(arm)
    arm.location, arm.rotation_euler = loc, rot
    bpy.context.view_layer.update()
    retraer_garras(arm)

    # Cuerpo erguido inclinado hacia la puerta haciendo fuerza
    GP.mover_a(arm, "cog", Vector((0.0, 0.055, 0.270)), rot_x_deg=-52.0)
    GP.doblar_columna(arm, flexion=12.0)

    # Pasitos alternados sobre las patas traseras mientras la puerta gira
    for suf, s, desfase in ((".L", 1, 0.0), (".R", -1, math.pi)):
        phi = paso_fase + desfase
        step_y = 0.022 * math.sin(phi)
        step_z = max(0.0, 0.018 * math.cos(phi))
        GP.mover_a(arm, f"ik_paw_back{suf}", Vector((s * 0.038, 0.115 + step_y, 0.012 + step_z)))
        GP.rotar_armature(arm, f"ctrl_hock_pivot{suf}", "X", -12.0)

    # Ambas patas delanteras apoyadas planas sobre la hoja de madera
    h_apoyo = 0.32 + 0.008 * math.sin(paso_fase)
    for suf, s in ((".L", 1), (".R", -1)):
        pt_mundo = Vector((contacto.x, contacto.y, 0.0)) + normal * 0.018 + lateral * (s * 0.044) + Vector((0.0, 0.0, h_apoyo))
        hombro = arm.pose.bones[f"humerus{suf}"].head
        objetivo = a_local(arm, pt_mundo)
        delta = objetivo - hombro
        if delta.length > 0.21:
            objetivo = hombro + delta.normalized() * 0.21
        GP.mover_a(arm, f"ik_paw_front{suf}", objetivo, rot_x_deg=-76.0)
        GP.rotar_armature(arm, f"ctrl_wrist_pivot{suf}", "X", -30.0)

    # Cabeza mirando la puerta con determinación, orejas atentas y cola erizada atrás de contrapeso
    GP.mirar_cuello(arm, ((0, -0.50, 0.86), (0, -0.58, 0.81), (0, -0.78, 0.62), (0, -0.96, 0.18)))
    orejas(arm, 0.35)
    GP.poner_cola(arm, "atras", puff=puff)
    arm["erizado"] = puff * 0.8
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.25, pupila=0.75)
    arm.update_tag()
    bpy.context.view_layer.update()
    arm.location, arm.rotation_euler = loc, rot


def _suave(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def _interpolar_tramos(f, claves_t):
    """Interpolación suave por tramos sobre [(frame, valor), ...]."""
    if f <= claves_t[0][0]:
        return claves_t[0][1]
    if f >= claves_t[-1][0]:
        return claves_t[-1][1]
    for (f0, v0), (f1, v1) in zip(claves_t, claves_t[1:]):
        if f0 <= f <= f1:
            t = _suave((f - f0) / (f1 - f0)) if f1 > f0 else 1.0
            return v0 + (v1 - v0) * t
    return claves_t[-1][1]


def caricia_cabeza(arm, x, y, rumbo, avance_cuello=0.0, pitch_deg=0.0, roll_deg=0.0, yaw_deg=0.0,
                   squint=0.75, oreja_atras=0.35, cog_z=0.175, patas_mundo=None, pasos_activos=None,
                   peso_caricia=1.0):
    """Pose de caricia felina / marcaje de olor (frente -> oreja -> mejilla -> cuello).

    Si recibe `patas_mundo` (dict hueso -> (Vector_mundo, pitch_deg)), fija cada pata IK en su
    posición exacta del mundo para garantizar pisadas reales sin deslizamiento sobre el piso.
    """
    ubicar(arm, x, y, 0.0, rumbo)
    GP.reposo(arm)
    retraer_garras(arm)

    # Sutil balanceo de peso al levantar una pata + arco natural al frotar
    despl_x = 0.0
    if pasos_activos:
        for hueso, elev in pasos_activos.items():
            despl_x += (-0.008 if hueso.endswith(".L") else 0.008) * elev
    flex = (-3.0 + 9.0 * avance_cuello) * peso_caricia
    lat = 13.0 * avance_cuello * peso_caricia
    GP.mover_a(arm, "cog", Vector((despl_x, -0.010 - 0.018 * avance_cuello * peso_caricia, cog_z)),
               rot_x_deg=2.0 * peso_caricia)
    GP.doblar_columna(arm, flexion=flex, lateral=lat)

    if patas_mundo is not None:
        for hueso, (pt_m, rot_x) in patas_mundo.items():
            GP.mover_a(arm, hueso, a_local(arm, pt_m), rot_x_deg=rot_x)
    else:
        for suf, s in ((".L", 1), (".R", -1)):
            b_f = arm.data.bones[f"ik_paw_front{suf}"].head
            b_b = arm.data.bones[f"ik_paw_back{suf}"].head
            GP.mover_a(arm, f"ik_paw_front{suf}", Vector((b_f.x, b_f.y - 0.01 * avance_cuello, 0.012)))
            GP.mover_a(arm, f"ik_paw_back{suf}", Vector((b_b.x, b_b.y, 0.012)))

    # Cuello extendido suavemente y ladeado hacia Café (+X local = izquierda de Negra -> hacia Café!)
    if peso_caricia > 0.01:
        k = peso_caricia
        GP.mirar_cuello(arm, ((0.06 * avance_cuello * k, -0.92, 0.38 * k + 0.15 * (1 - k)),
                              (0.10 * avance_cuello * k, -0.95, 0.28 * k + 0.12 * (1 - k)),
                              (0.12 * avance_cuello * k, -0.97, 0.18 * k + 0.08 * (1 - k)),
                              (0.0, -0.99, -0.05 * k)))
        GP.rotar_armature(arm, "neck_2", "Z", yaw_deg * 0.30 * k)
        GP.rotar_armature(arm, "neck_3", "Z", yaw_deg * 0.30 * k)
        GP.rotar_armature(arm, "head", "Z", yaw_deg * 0.40 * k)
        GP.rotar_armature(arm, "head", "X", pitch_deg * k)
        GP.rotar_armature(arm, "head", "Y", roll_deg * k)
    orejas(arm, oreja_atras)
    GP.poner_cola(arm, "relajada", puff=0.0)
    fijar_ojos(arm, blink=0.0, squint=squint, wide=0.0, pupila=0.45)
    arm.update_tag()
    bpy.context.view_layer.update()


def animar_caricia_3b(s, negra, cafe, rumbo_puerta):
    """Anima 3B cuadro a cuadro con pisadas reales en el mundo (cero arrastre de patas):
    Negra se incorpora, gira dando pasos hacia Café, camina suavemente frotando frente -> oreja ->
    mejilla -> cuello, gira de vuelta dando pasos y vuelve a echarse junto a Café."""
    rumbo_car = hacia(-0.22, -0.97)  # ~12.8°, tangente junto al rostro de Café
    # Diferencia angular más corta (de ~124.3° hacia ~12.8° = giro horario de -111.5°)
    delta_r = ((rumbo_car - rumbo_puerta + 180.0) % 360.0) - 180.0
    rumbo_car_cont = rumbo_puerta + delta_r

    # Trayectoria continua del cuerpo de Negra (760..840)
    cx_k = [(760, NEGRA_BANO[0]), (766, NEGRA_BANO[0]), (786, 3.96), (796, 3.94),
            (806, 3.91), (816, 3.88), (834, NEGRA_BANO[0]), (840, NEGRA_BANO[0])]
    cy_k = [(760, NEGRA_BANO[1]), (766, NEGRA_BANO[1]), (786, -0.99), (796, -1.05),
            (806, -1.12), (816, -1.18), (834, NEGRA_BANO[1]), (840, NEGRA_BANO[1])]
    rm_k = [(760, rumbo_puerta), (766, rumbo_puerta), (786, rumbo_car_cont),
            (816, rumbo_car_cont), (834, rumbo_puerta), (840, rumbo_puerta)]
    cz_k = [(760, 0.120), (768, 0.202), (786, 0.184), (796, 0.174),
            (806, 0.172), (816, 0.184), (834, 0.198), (840, 0.120)]

    # Expresión de caricia (solo activa cuando está junto a Café, 782..820)
    w_car_k = [(760, 0.0), (778, 0.0), (786, 1.0), (816, 1.0), (824, 0.0), (840, 0.0)]
    av_k    = [(760, 0.0), (786, 0.0), (796, 0.35), (806, 0.75), (816, 1.0), (826, 0.0)]
    pit_k   = [(760, 0.0), (786, 4.0), (796, 18.0), (806, 6.0), (816, -12.0), (826, 0.0)]
    rol_k   = [(760, 0.0), (786, 10.0), (796, 34.0), (806, 42.0), (816, 26.0), (826, 0.0)]
    yaw_k   = [(760, 0.0), (786, 18.0), (796, 14.0), (806, -10.0), (816, -22.0), (826, 0.0)]
    sq_k    = [(760, 0.0), (786, 0.30), (796, 0.75), (806, 0.88), (816, 0.65), (826, 0.0)]
    or_k    = [(760, 0.90), (772, 0.30), (786, 0.20), (796, 0.35), (806, 0.55), (816, 0.25), (834, 0.20)]

    huesos_pata = ("ik_paw_front.L", "ik_paw_front.R", "ik_paw_back.L", "ik_paw_back.R")
    # Postura anatómica de apoyo en espacio del armature (`head_local`, no `head` que es relativo al padre `root`)
    local_base = {h: Vector((negra.data.bones[h].head_local.x, negra.data.bones[h].head_local.y, 0.012)) for h in huesos_pata}

    def postura_ideal_mundo(f_eval, hueso):
        x = _interpolar_tramos(f_eval, cx_k)
        y = _interpolar_tramos(f_eval, cy_k)
        r = math.radians(_interpolar_tramos(f_eval, rm_k))
        lb = local_base[hueso]
        wx = x + lb.x * math.cos(r) - lb.y * math.sin(r)
        wy = y + lb.x * math.sin(r) + lb.y * math.cos(r)
        return Vector((wx, wy, 0.012))

    # Posición inicial exacta de las 4 patas en el mundo en f = 760 (esfinge)
    s.frame_set(760)
    pata_actual = {}
    for h in huesos_pata:
        pw = negra.matrix_world @ negra.pose.bones[h].head
        pata_actual[h] = Vector((pw.x, pw.y, 0.012))

    # Calendario de pasos alternados (siempre al menos 2-3 patas firmes en el piso):
    # - Giro hacia Café (765..785): 2 pasos traseros + pivote delantero
    # - Caminata suave durante la caricia (786..816): paso cuadrúpedo FL -> BR -> FR -> BL -> FL
    # - Giro de regreso a la puerta (816..835): 2 pasos traseros + pivote delantero
    calendario = {
        "ik_paw_back.L":  [(765, 771), (773, 780), (804, 811), (820, 826), (829, 835)],
        "ik_paw_front.R": [(767, 773), (778, 784), (798, 805), (818, 824), (829, 835)],
        "ik_paw_back.R":  [(768, 774), (776, 783), (791, 798), (816, 822), (826, 833)],
        "ik_paw_front.L": [(772, 779), (786, 793), (810, 816), (824, 830)],
    }

    # Precomputar origen y destino en el mundo de cada paso para continuidad exacta sin saltos
    pasos_info = {}
    for h, ventanas in calendario.items():
        pos_prev = pata_actual[h].copy()
        lista = []
        for fs, fe in ventanas:
            dest = postura_ideal_mundo(fe, h)
            lista.append((fs, fe, pos_prev.copy(), dest.copy()))
            pos_prev = dest
        pasos_info[h] = lista

    def evaluar_pata(h, f):
        pos = pata_actual[h]
        for fs, fe, orig, dest in pasos_info[h]:
            if f < fs:
                return pos, 0.0, 0.0
            if fs <= f <= fe:
                u = (f - fs) / (fe - fs) if fe > fs else 1.0
                su = _suave(u)
                elev = math.sin(math.pi * u)
                # Altura de paso proporcional al desplazamiento (mínimo 2,6 cm para leerse claro)
                d_xy = (dest - orig).length
                alto = min(0.042, max(0.026, 0.022 + 0.10 * d_xy))
                pt = orig.lerp(dest, su) + Vector((0.0, 0.0, alto * elev))
                return pt, -22.0 * elev, elev
            pos = dest
        return pos, 0.0, 0.0

    # Hornear cuadro por cuadro 761..836 con patas bloqueadas en el mundo
    cabeza_en = {}
    for f in range(761, 837):
        x = _interpolar_tramos(f, cx_k)
        y = _interpolar_tramos(f, cy_k)
        r = _interpolar_tramos(f, rm_k)
        cz = _interpolar_tramos(f, cz_k)
        patas_m = {}
        activos = {}
        for h in huesos_pata:
            pt, rx, elev = evaluar_pata(h, f)
            patas_m[h] = (pt, rx)
            if elev > 0.01:
                activos[h] = elev
        # Leve vaivén vertical natural con cada zancada
        bob_z = -0.004 * sum(activos.values())
        caricia_cabeza(
            negra, x, y, r,
            avance_cuello=_interpolar_tramos(f, av_k),
            pitch_deg=_interpolar_tramos(f, pit_k),
            roll_deg=_interpolar_tramos(f, rol_k),
            yaw_deg=_interpolar_tramos(f, yaw_k),
            squint=_interpolar_tramos(f, sq_k),
            oreja_atras=_interpolar_tramos(f, or_k),
            cog_z=cz + bob_z,
            patas_mundo=patas_m,
            pasos_activos=activos,
            peso_caricia=_interpolar_tramos(f, w_car_k),
        )
        # Al girar de ida y vuelta, Negra mantiene la vista puesta en Café
        if f <= 780 or f >= 822:
            mirar(negra, cabeza_de(cafe))
        clave(negra, f)
        if f in (774, 786, 796, 806, 816, 832):
            cabeza_en[f] = cabeza_de(negra).copy()

    # Negra vuelve a acomodarse en esfinge con la cola hacia el lado opuesto a Café (lado=-1)
    pose_en(negra, 842, esfinge, *NEGRA_BANO, rumbo_puerta, -1)
    con(negra, 844, lambda: mirar(negra, cabeza_de(cafe)))

    # Reacción de Café siguiendo a Negra con la mirada y entrecerrando su único ojo durante el roce
    con(cafe, 774, lambda: mirar(cafe, cabeza_en[774]))
    clave(cafe, 784)
    con(cafe, 796, lambda: (mirar(cafe, cabeza_en[796] + Vector((0, 0, -0.01))), fijar_ojos(cafe, squint=0.55)))
    con(cafe, 806, lambda: (mirar(cafe, cabeza_en[806] + Vector((0, 0, 0.01))), fijar_ojos(cafe, squint=0.72)))
    con(cafe, 816, lambda: (mirar(cafe, cabeza_en[816]), fijar_ojos(cafe, squint=0.25)))
    con(cafe, 832, lambda: (mirar(cafe, cabeza_en[832]), fijar_ojos(cafe, squint=0.0)))


def _pose_salto_dinamico(arm, x, y, z, rumbo, cabeceo, cog_y, cog_z, flex,
                         fl_loc, fr_loc, bl_loc, br_loc,
                         rot_f=0.0, rot_b=0.0, garras_f=0.0, puff=0.0,
                         oreja_atras=0.5, boca_v=0.0, cola_modo="atras", mirar_pt=None):
    """Pose paramétrica de salto/aterrizaje (impulso, extensión aérea, alcance y amortiguación)."""
    ubicar(arm, x, y, z, rumbo, cabeceo)
    loc, rot = arm.location.copy(), arm.rotation_euler.copy()
    GP.reposo(arm)
    retraer_garras(arm)
    GP.mover_a(arm, "cog", Vector((0.0, cog_y, cog_z)), rot_x_deg=0.0)
    GP.doblar_columna(arm, flexion=flex, lateral=0.0)
    GP.mover_a(arm, "ik_paw_front.L", fl_loc, rot_x_deg=rot_f)
    GP.mover_a(arm, "ik_paw_front.R", fr_loc, rot_x_deg=rot_f)
    GP.mover_a(arm, "ik_paw_back.L", bl_loc, rot_x_deg=rot_b)
    GP.mover_a(arm, "ik_paw_back.R", br_loc, rot_x_deg=rot_b)
    GP.poner_cola(arm, cola_modo, puff=puff)
    arm["erizado"] = puff * 0.75
    arm["claws_front_L"] = garras_f
    arm["claws_front_R"] = garras_f
    orejas(arm, oreja_atras)
    boca(arm, boca_v)
    fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.45, pupila=0.90)
    if mirar_pt is not None:
        mirar(arm, mirar_pt)
    arm.update_tag()
    bpy.context.view_layer.update()
    arm.location, arm.rotation_euler = loc, rot


def animar_salto_al_hocico(s, negra, drag):
    """Salto realista de Negra al hocico del dragón (1026..1052):
    agachada de impulso -> empuje con patas traseras extendidas -> arco aéreo estirado ->
    extensión delantera para alcanzar el hocico -> aterrizaje y amortiguación con las 4 patas."""
    p_dest, r_dest, cab_dest = sobre_la_cabeza(drag, 1043)
    inicio = Vector((-0.30, 0.55, 0.0))
    r_salto = hacia(p_dest.x - inicio.x, p_dest.y - inicio.y)
    # Posiciones anatómicas de apoyo en el piso al despegar (fijas en el mundo durante el impulso)
    ubicar(negra, inicio.x, inicio.y, 0.0, r_salto)
    huesos = ("ik_paw_front.L", "ik_paw_front.R", "ik_paw_back.L", "ik_paw_back.R")
    base_loc = {h: Vector((negra.data.bones[h].head_local.x, negra.data.bones[h].head_local.y, 0.012)) for h in huesos}
    # Patas plantadas al agacharse (traseras ligeramente metidas adelante listas para impulsarse)
    crouch_loc = {
        "ik_paw_front.L": Vector((base_loc["ik_paw_front.L"].x * 1.15, -0.125, 0.012)),
        "ik_paw_front.R": Vector((base_loc["ik_paw_front.R"].x * 1.15, -0.125, 0.012)),
        "ik_paw_back.L":  Vector((base_loc["ik_paw_back.L"].x * 1.15,   0.105, 0.012)),
        "ik_paw_back.R":  Vector((base_loc["ik_paw_back.R"].x * 1.15,   0.105, 0.012)),
    }
    patas_suelo_w = {h: negra.matrix_world @ crouch_loc[h] for h in huesos}

    # 1) Anticipación / agachada de impulso (1026..1031): baja el cuerpo cargando los cuartos traseros
    for f in range(1027, 1032):
        u = _suave((f - 1026) / 5.0)
        cog_z = 0.215 - 0.105 * u      # baja hasta 0.110 m bien agachada
        cog_y = -0.010 + 0.048 * u     # carga el peso hacia las patas traseras
        flex = 16.0 * u                # lomo recogido listo para resorte
        cab = -12.0 * u                # mira hacia arriba al hocico del dragón
        _pose_salto_dinamico(
            negra, inicio.x, inicio.y, 0.0, r_salto, cab, cog_y, cog_z, flex,
            base_loc["ik_paw_front.L"].lerp(crouch_loc["ik_paw_front.L"], u),
            base_loc["ik_paw_front.R"].lerp(crouch_loc["ik_paw_front.R"], u),
            base_loc["ik_paw_back.L"].lerp(crouch_loc["ik_paw_back.L"], u),
            base_loc["ik_paw_back.R"].lerp(crouch_loc["ik_paw_back.R"], u),
            garras_f=0.4 * u, puff=0.35 * u, oreja_atras=0.75, cola_modo="atras", mirar_pt=p_dest,
        )
        clave(negra, f)

    # 2) Despegue explosivo + vuelo en arco + alcance con patas extendidas (1032..1042)
    #    En 1032-1033 las patas traseras siguen empujando contra el suelo mientras despega el pecho;
    #    en 1034-1038 vuela estirada; en 1039-1042 extiende las patas delanteras hacia el hocico.
    for f in range(1032, 1043):
        u = (f - 1032) / 11.0  # 0.0 -> 0.91 (aterriza en 1043)
        # Curva horizontal suave + arco parabólico de salto
        p = inicio.lerp(p_dest, u)
        z_arco = p.z + 0.30 * 4.0 * u * (1.0 - u)
        # Rotación gradual hacia el rumbo final sobre el hocico
        dr = ((r_dest - r_salto + 180.0) % 360.0) - 180.0
        r_f = r_salto + dr * _suave(max(0.0, (u - 0.35) / 0.65))

        if f <= 1033:
            # Empuje explosivo: patas traseras empujando en el piso, delanteras ya se lanzan arriba-adelante
            k = (f - 1031) / 2.0  # 0.5, 1.0
            cab = -12.0 - 20.0 * k  # nariz arriba (-32°)
            ubicar(negra, p.x, p.y, z_arco, r_f, cab)
            bl_l = a_local(negra, patas_suelo_w["ik_paw_back.L"])
            br_l = a_local(negra, patas_suelo_w["ik_paw_back.R"])
            fl_l = Vector((0.032, -0.215 - 0.045 * k, 0.085 + 0.055 * k))
            fr_l = Vector((-0.032, -0.215 - 0.045 * k, 0.085 + 0.055 * k))
            _pose_salto_dinamico(
                negra, p.x, p.y, z_arco, r_f, cab, -0.025, 0.195 + 0.02 * k, -10.0 * k,
                fl_l, fr_l, bl_l, br_l, rot_f=-28.0, rot_b=32.0,
                garras_f=0.9, puff=0.45, oreja_atras=0.85, boca_v=0.25, cola_modo="atras", mirar_pt=p_dest,
            )
        else:
            # Fase aérea (1034..1042): de nariz arriba estirada (-30°) a descenso alcanzando con patas (+14°)
            v = (f - 1034) / 8.0  # 0..1
            cab = -30.0 * (1.0 - v) + (cab_dest + 14.0) * v
            flex = -12.0 * (1.0 - v) + 4.0 * v
            # Delanteras: siempre bien extendidas adelante buscando el hocico, bajando en la segunda mitad
            fl_l = Vector((0.034, -0.255 + 0.055 * v, 0.135 * (1.0 - v) + 0.005 * v))
            fr_l = Vector((-0.034, -0.255 + 0.055 * v, 0.135 * (1.0 - v) + 0.005 * v))
            # Traseras: primero extendidas atrás del impulso, luego recogen suavemente hacia abajo para caer
            bl_l = Vector((0.036, 0.255 * (1.0 - v) + 0.135 * v, 0.055 * (1.0 - v) + 0.035 * v))
            br_l = Vector((-0.036, 0.255 * (1.0 - v) + 0.135 * v, 0.055 * (1.0 - v) + 0.035 * v))
            rot_f = -25.0 * (1.0 - v) + (-8.0) * v
            rot_b = 35.0 * (1.0 - v) + (-10.0) * v
            _pose_salto_dinamico(
                negra, p.x, p.y, z_arco, r_f, cab, -0.020, 0.215, flex,
                fl_l, fr_l, bl_l, br_l, rot_f=rot_f, rot_b=rot_b,
                garras_f=1.0, puff=0.5, oreja_atras=0.95, boca_v=0.35, cola_modo="atras", mirar_pt=p_dest,
            )
        clave(negra, f)

    # 3) Aterrizaje y amortiguación real sobre el hocico del dragón (1043..1051):
    #    Medimos por raycast la altura real de la piel del dragón bajo patas delanteras (cresta
    #    frontal/cejas) y traseras (puente nasal) para apoyar las 4 patas SIN atravesar la piel.
    p_ref, r_ref, cab_ref = sobre_la_cabeza(drag, 1050)
    ubicar(negra, p_ref.x, p_ref.y, p_ref.z, r_ref, cab_ref)
    dg = bpy.context.evaluated_depsgraph_get()
    dc = bpy.data.objects.get("Dragon_Cuerpo")
    fl_z_ap, fr_z_ap, bl_z_ap, br_z_ap = 0.085, 0.085, 0.015, 0.015
    if dc is not None:
        dc_ev = dc.evaluated_get(dg)
        inv_dc = dc_ev.matrix_world.inverted()
        abajo_dc = (inv_dc.to_3x3() @ (negra.matrix_world.to_3x3() @ Vector((0, 0, -1)))).normalized()
        arriba_w = (negra.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        def _altura_piel_pata(lx, ly, fallback):
            pw = negra.matrix_world @ Vector((lx, ly, 0.0))
            ok, loc_h, _, _ = dc_ev.ray_cast(inv_dc @ (pw + arriba_w * 0.35), abajo_dc)
            if ok:
                loc_n = a_local(negra, dc_ev.matrix_world @ loc_h)
                return max(0.014, loc_n.z + 0.016)
            return fallback
        fl_z_ap = _altura_piel_pata( 0.042, -0.125, 0.085)
        fr_z_ap = _altura_piel_pata(-0.042, -0.125, 0.085)
        bl_z_ap = _altura_piel_pata( 0.044,  0.125, 0.015)
        br_z_ap = _altura_piel_pata(-0.044,  0.125, 0.015)
    cog_base = max(0.165, max(fl_z_ap, fr_z_ap) + 0.105)
    cz_land = [
        (1043, cog_base + 0.070),
        (1044, cog_base + 0.032),
        (1046, cog_base - 0.028),
        (1049, cog_base),
        (1051, cog_base + 0.005),
    ]
    fl_z_k  = [(1043, fl_z_ap + 0.008), (1044, fl_z_ap), (1051, fl_z_ap)]
    fr_z_k  = [(1043, fr_z_ap + 0.008), (1044, fr_z_ap), (1051, fr_z_ap)]
    bl_z_k  = [(1043, bl_z_ap + 0.042), (1044, bl_z_ap), (1051, bl_z_ap)]
    br_z_k  = [(1043, br_z_ap + 0.042), (1044, br_z_ap), (1051, br_z_ap)]
    fl_y_k  = [(1043, -0.150), (1045, -0.132), (1051, -0.125)]
    bl_y_k  = [(1043, 0.140), (1046, 0.125), (1051, 0.125)]
    flex_k  = [(1043, -2.0), (1046, 14.0), (1051, 9.0)]

    for f in range(1043, 1052):
        p, rumbo, cab = sobre_la_cabeza(drag, f)
        cz = _interpolar_tramos(f, cz_land)
        fy = _interpolar_tramos(f, fl_y_k)
        by = _interpolar_tramos(f, bl_y_k)
        _pose_salto_dinamico(
            negra, p.x, p.y, p.z, rumbo, cab, -0.015, cz, _interpolar_tramos(f, flex_k),
            Vector((0.042, fy, _interpolar_tramos(f, fl_z_k))),
            Vector((-0.042, fy, _interpolar_tramos(f, fr_z_k))),
            Vector((0.044, by, _interpolar_tramos(f, bl_z_k))),
            Vector((-0.044, by, _interpolar_tramos(f, br_z_k))),
            rot_f=-14.0 if f == 1043 else -8.0, rot_b=-12.0 if f == 1043 else 0.0,
            garras_f=1.0, puff=0.55, oreja_atras=1.0, boca_v=0.5, cola_modo="atras",
        )
        clave(negra, f)


def animar_voltereta_y_caida(s, negra, drag):
    """Voltereta de Negra al estornudo del dragón (1233..1276):
    sale disparada -> giro 360° en el aire -> reflejo felino extendiendo las 4 patas hacia el suelo ->
    aterrizaje amortiguado con patas fijas en el piso -> rebote a guardia erizada."""
    p0, r0, cab0 = sobre_la_cabeza(drag, 1233)
    aterriza = Vector((0.02, 0.28, 0.0))
    final_xy = Vector((0.08, 0.25, 0.0))
    r_fin = hacia(-1.4, 0.55)
    dr = ((r_fin - r0 + 180.0) % 360.0) - 180.0

    # 1) Vuelo + voltereta 360° (1233..1250):
    #    - 1233..1236: lanzada con patas abiertas del susto
    #    - 1237..1245: voltereta rápida completando el giro antes de tocar el piso
    #    - 1246..1250: ya derecha en el aire, extiende las 4 patas hacia abajo buscando el suelo
    for f in range(1233, 1251):
        u = (f - 1233) / 18.0  # 0.0 -> 0.944 (toca suelo en 1251)
        p = p0.lerp(aterriza, u)
        z_arco = p.z + 0.34 * 4.0 * u * (1.0 - u)
        r_f = r0 + dr * _suave(u)
        # Completa los -360° para el frame 1246 y luego inclina suave +12° nariz abajo para aterrizar
        if f <= 1246:
            t_spin = _suave((f - 1233) / 13.0)
            cab = cab0 - 360.0 * t_spin
        else:
            t_prep = _suave((f - 1246) / 4.0)
            cab = (cab0 - 360.0) * (1.0 - t_prep) + (-360.0 + 12.0) * t_prep

        if f <= 1236:
            # Lanzamiento sorprendido: patas algo abiertas
            k = (f - 1233) / 3.0
            fl_l = Vector((0.048, -0.155 - 0.04 * k, 0.04 + 0.04 * k))
            fr_l = Vector((-0.048, -0.155 - 0.04 * k, 0.04 + 0.04 * k))
            bl_l = Vector((0.048, 0.155 + 0.04 * k, 0.04 + 0.04 * k))
            br_l = Vector((-0.048, 0.155 + 0.04 * k, 0.04 + 0.04 * k))
            cz, flex, rf, rb = 0.20, -8.0 * k, -15.0, 20.0
        elif f <= 1245:
            # Pico de la voltereta: cuerpo recogido girando ágilmente
            k = math.sin(math.pi * (f - 1236) / 9.0)
            fl_l = Vector((0.036, -0.115 + 0.035 * k, 0.085 + 0.045 * k))
            fr_l = Vector((-0.036, -0.115 + 0.035 * k, 0.085 + 0.045 * k))
            bl_l = Vector((0.038, 0.115 - 0.035 * k, 0.085 + 0.045 * k))
            br_l = Vector((-0.038, 0.115 - 0.035 * k, 0.085 + 0.045 * k))
            cz, flex, rf, rb = 0.185, 18.0 * k, -35.0 * k, -25.0 * k
        else:
            # Reflejo felino de aterrizaje (1246..1250): extiende las 4 patas rectas hacia el piso!
            k = _suave((f - 1245) / 5.0)
            fl_l = Vector((0.036, -0.135 - 0.045 * k, 0.075 * (1.0 - k) - 0.010 * k))
            fr_l = Vector((-0.036, -0.135 - 0.045 * k, 0.075 * (1.0 - k) - 0.010 * k))
            bl_l = Vector((0.040, 0.125 + 0.015 * k, 0.085 * (1.0 - k) + 0.012 * k))
            br_l = Vector((-0.040, 0.125 + 0.015 * k, 0.085 * (1.0 - k) + 0.012 * k))
            cz, flex, rf, rb = 0.205 + 0.025 * k, -4.0 * k, -14.0 * k, -8.0 * k

        _pose_salto_dinamico(
            negra, p.x, p.y, z_arco, r_f, cab, -0.010, cz, flex,
            fl_l, fr_l, bl_l, br_l, rot_f=rf, rot_b=rb,
            garras_f=0.8, puff=0.85, oreja_atras=1.0, boca_v=0.45 if f < 1245 else 0.2,
            cola_modo="erizada",
        )
        clave(negra, f)

    # 2) Contacto con el piso + amortiguación profunda + rebote a guardia erizada (1251..1274):
    #    - 1251: tocan las delanteras extendidas (cuerpo alto) con mínimo frenado (0.30 -> 0.35 en 2f)
    #    - 1252..1256: apoyan las 4 patas FIJAS en el mundo y baja cog_z hasta 0.112 m amortiguando
    #    - 1257..1274: rebota erguida hacia su pose de guardia con cola erizada (sin deslizar patas)
    ubicar(negra, final_xy.x, final_xy.y, 0.0, r_fin, -360.0)
    huesos = ("ik_paw_front.L", "ik_paw_front.R", "ik_paw_back.L", "ik_paw_back.R")
    patas_fijas_w = {
        h: negra.matrix_world @ Vector((negra.data.bones[h].head_local.x * 1.15,
                                        negra.data.bones[h].head_local.y, 0.012))
        for h in huesos
    }
    cz_k   = [(1251, 0.228), (1252, 0.185), (1255, 0.112), (1258, 0.135), (1266, 0.212), (1274, 0.215)]
    cab_k  = [(1251, -352.0), (1253, -358.0), (1256, -360.0), (1274, -360.0)]
    flex_k = [(1251, -4.0), (1255, 16.0), (1266, 4.0), (1274, 0.0)]
    cy_k   = [(1251, -0.025), (1255, 0.018), (1266, -0.010), (1274, -0.010)]

    for f in range(1251, 1275):
        u_freno = _suave(min(1.0, (f - 1251) / 2.0))
        pos = aterriza.lerp(final_xy, u_freno)
        cab = _interpolar_tramos(f, cab_k)
        cz = _interpolar_tramos(f, cz_k)
        cy = _interpolar_tramos(f, cy_k)
        ubicar(negra, pos.x, pos.y, 0.0, r_fin, cab)
        fl_l = a_local(negra, patas_fijas_w["ik_paw_front.L"])
        fr_l = a_local(negra, patas_fijas_w["ik_paw_front.R"])
        # En 1251 las traseras están terminando de bajar (3.5 cm sobre el piso) y plantan en 1252
        dz_b = 0.036 if f == 1251 else 0.0
        bl_l = a_local(negra, patas_fijas_w["ik_paw_back.L"] + Vector((0.0, 0.0, dz_b)))
        br_l = a_local(negra, patas_fijas_w["ik_paw_back.R"] + Vector((0.0, 0.0, dz_b)))
        _pose_salto_dinamico(
            negra, pos.x, pos.y, 0.0, r_fin, cab, cy, cz, _interpolar_tramos(f, flex_k),
            fl_l, fr_l, bl_l, br_l,
            rot_f=-6.0 if f == 1251 else 0.0, rot_b=-14.0 if f == 1251 else 0.0,
            garras_f=0.7 if f <= 1256 else 0.2, puff=0.85, oreja_atras=1.0,
            boca_v=0.35 if f <= 1260 else 0.15, cola_modo="erizada",
        )
        clave(negra, f)

    # Envolver -360° -> 0° en X sin giro intermedio para el resto del corto (1275+)
    negra.rotation_euler.x = 0.0
    negra.keyframe_insert("rotation_euler", index=0, frame=1275)
    if negra.animation_data and negra.animation_data.action:
        for fc in curvas(negra.animation_data.action):
            if fc.data_path == "rotation_euler" and fc.array_index == 0:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - 1274.0) < 0.1:
                        kp.interpolation = "CONSTANT"


def animar_saltito_atras(arm, f0, f1, desde, hasta, rumbo, alto=0.09, puff=0.9):
    """Saltito reactivo hacia atrás (para Café al estornudo) con extensión y amortiguación real."""
    a, b = Vector((desde[0], desde[1], 0.0)), Vector((hasta[0], hasta[1], 0.0))
    ubicar(arm, b.x, b.y, 0.0, rumbo)
    huesos = ("ik_paw_front.L", "ik_paw_front.R", "ik_paw_back.L", "ik_paw_back.R")
    base_b = {h: Vector((arm.data.bones[h].head_local.x, arm.data.bones[h].head_local.y, 0.012)) for h in huesos}
    # 1) Vuelo corto hacia atrás (f0..f1-4)
    f_land = f1 - 4
    for f in range(f0, f_land + 1):
        u = (f - f0) / max(1, f_land - f0)
        p = a.lerp(b, _suave(u))
        z = alto * 4.0 * u * (1.0 - u)
        ext = math.sin(math.pi * u)
        cab = -10.0 * ext
        fl_l = base_b["ik_paw_front.L"] + Vector((0, -0.04 * ext, 0.03 * ext))
        fr_l = base_b["ik_paw_front.R"] + Vector((0, -0.04 * ext, 0.03 * ext))
        bl_l = base_b["ik_paw_back.L"]  + Vector((0,  0.04 * ext, 0.02 * ext))
        br_l = base_b["ik_paw_back.R"]  + Vector((0,  0.04 * ext, 0.02 * ext))
        _pose_salto_dinamico(
            arm, p.x, p.y, z, rumbo, cab, -0.01, 0.205, 8.0 * ext,
            fl_l, fr_l, bl_l, br_l, garras_f=0.4, puff=puff, oreja_atras=1.0, cola_modo="erizada",
        )
        clave(arm, f)
    # 2) Amortiguación al tocar el suelo (f_land+1..f1)
    for f in range(f_land + 1, f1 + 1):
        u = (f - f_land) / max(1, f1 - f_land)
        dip = math.sin(math.pi * u)
        _pose_salto_dinamico(
            arm, b.x, b.y, 0.0, rumbo, 0.0, -0.01, 0.215 - 0.065 * dip, 10.0 * dip,
            base_b["ik_paw_front.L"], base_b["ik_paw_front.R"],
            base_b["ik_paw_back.L"], base_b["ik_paw_back.R"],
            garras_f=0.2, puff=puff, oreja_atras=1.0, cola_modo="erizada",
        )
        clave(arm, f)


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


def correr(arm, f0, f1, camino, nombre="Correr", derrape=None, periodo=None):
    """Corre (`Correr`) o camina (`Caminar`) por la polilínea de f0 a f1 a velocidad pareja."""
    en, total = recorrido(camino)
    es_correr = nombre in ("Correr", "run")
    ciclo = 10 if es_correr else 24
    periodo = periodo or ciclo
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        p, d = en(u * total)
        _, d2 = en(min(total, u * total + 0.15))  # mira un poco adelante: los giros salen suaves
        dd = d + d2
        rumbo = hacia(dd.x, dd.y)
        if derrape and derrape[0] <= f <= derrape[1]:
            rumbo += derrape[2] * math.sin(math.pi * (f - derrape[0]) / (derrape[1] - derrape[0]))
        carrera(arm, p.x, p.y, rumbo, 1.0 + ((f - f0) * ciclo / periodo) % ciclo, nombre=nombre)
        clave(arm, f)


def saltar(arm, f0, f1, desde, hasta, alto, rumbo, vuelta=0):
    """Salto en arco entre dos puntos (x, y, z del piso), con las patas estiradas."""
    a, b = Vector(desde), Vector(hasta)
    for f in range(f0, f1 + 1):
        u = (f - f0) / (f1 - f0)
        p = a.lerp(b, u)
        carrera(arm, p.x, p.y, rumbo, ACCIONES["salto"], piso=p.z + 4 * alto * u * (1 - u),
                cabeceo=vuelta * u, nombre="Correr")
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
    """Respira tranquila en el hueso `breathing`; jadea después de correr (escenas 3 y 5)."""
    def ventana(a, b):
        return f"max(0, min(min(1, (frame - {a}) / 10), ({b} - frame) / 30))"
    pb = arm.pose.bones["breathing"]
    try:
        pb.driver_remove("location", 1)
    except Exception:
        pass
    fc = pb.driver_add("location", 1)
    fc.driver.expression = (f"-0.0028 * (0.5 + 0.5 * sin(frame / 14 + {fase}))"
                            f" - 0.0024 * (0.5 + 0.5 * sin(frame / 3.2 + {fase})) * "
                            f"({ventana(600, 960)} + {ventana(1290, 1820)})")


def entrecerrar(arm, f, cuanto, parpadeo_real=False):
    """Entrecierra (squint) o cierra (blink) los ojos reales del modelo. Clave en f."""
    tuerta = es_tuerta_der(arm)
    prop_base = "blink" if parpadeo_real else "squint"
    arm[f"{prop_base}_L"] = float(cuanto)
    arm.keyframe_insert(f'["{prop_base}_L"]', frame=f)
    if not tuerta:
        arm[f"{prop_base}_R"] = float(cuanto)
        arm.keyframe_insert(f'["{prop_base}_R"]', frame=f)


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
    """Dónde va Negra montada en el puente del hocico del Dragón Chino en el cuadro f."""
    bpy.context.scene.frame_set(f)
    pb = drag.pose.bones["head"]
    base, punta = drag.matrix_world @ pb.head, drag.matrix_world @ pb.tail
    d = (punta - base).normalized()
    arriba = (drag.matrix_world.to_3x3() @ pb.matrix.to_3x3().col[2]).normalized()
    p = base.lerp(punta, 0.64) + arriba * (0.125 * DRAGON_ESCALA)
    u = -d  # mira hacia los ojos del dragón
    return p, hacia(u.x, u.y), -math.degrees(math.asin(max(-1, min(1, u.z))))


def animar_gatas(s, negra, cafe, drag, bisagra):
    """Las escenas 2 a 6 de las dos gatas (sin ciclos de dependencia en `Rig_Gato`)."""
    cargar_acciones()
    s.frame_set(420)
    clave(negra, 420)
    clave(cafe, 420)

    puerta_pt = Vector((X0, 0.65, 1.0))
    N0, C0 = (-0.82, 1.44, 30), (-0.54, 1.46, 42)

    # Escena 2. Miran la puerta con las orejas atrás, saltan del sofá y corren al baño.
    for arm, (x, y, g), lado in ((negra, N0, 1), (cafe, C0, -1)):
        pose_en(arm, 458, esfinge, x, y, g, lado, piso=SOFA)
        esfinge(arm, x, y, g, lado, piso=SOFA)
        mirar(arm, puerta_pt)
        orejas(arm, 1.0)
        fijar_ojos(arm, blink=0.0, squint=0.0, wide=0.65, pupila=0.95)
        clave(arm, 468)
        clave(arm, 522)
    clave(cafe, 533)  # Café reacciona un instante después de Negra para no chocar en la corrida
    saltar(negra, 526, 539, (-0.82, 1.44, SOFA), (-0.42, 0.72, 0), 0.12, hacia(0.40, -0.72))
    correr(negra, 540, 595, [(-0.42, 0.72), (0.55, 0.08), (1.70, -0.42), (2.25, -0.40), (2.75, -0.40), (3.40, -0.72), (3.85, -1.12)],
           derrape=(560, 572, 30))
    saltar(cafe, 535, 549, (-0.54, 1.46, SOFA), (0.02, 0.92, 0), 0.12, hacia(0.56, -0.54))
    correr(cafe, 550, 610, [(0.02, 0.92), (0.85, 0.25), (1.72, -0.44), (2.25, -0.40), (2.75, -0.45), (3.25, -1.18), (3.95, -1.42)],
           derrape=(568, 580, 32))
    a_puerta = lambda p: hacia(2.5 - p[0], -0.2 - p[1])  # noqa: E731
    pose_en(negra, 608, esfinge, *NEGRA_BANO, a_puerta(NEGRA_BANO), -1)
    pose_en(cafe, 620, esfinge, *CAFE_BANO, a_puerta(CAFE_BANO), -1)
    for arm in (negra, cafe):
        con(arm, 640, lambda arm=arm: orejas(arm, 1.0))

    # Escena 3. Escondidas en el baño, se miran; Negra se incorpora dando pasos reales sobre el piso,
    # gira y camina suavemente haciendo la caricia felina de marcaje (frente -> oreja -> mejilla ->
    # cuello) sobre Café, vuelve dando pasos a su lugar; Café entrecierra su único ojo decidida y
    # ambas se paran con la cola en alto.
    for arm in (negra, cafe):
        clave(arm, 760)
    animar_caricia_3b(s, negra, cafe, a_puerta(NEGRA_BANO))
    clave(cafe, 845)
    con(cafe, 856, lambda: (mirar(cafe, Vector((2.5, -0.2, 0.3))), orejas(cafe, 0.0)))
    entrecerrar(cafe, 850, 0.0)
    entrecerrar(cafe, 861, 0.85)  # mirada decidida con su único ojo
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
    hocico = drag.matrix_world @ drag.pose.bones["head"].tail
    pose_en(negra, 1026, parada, -0.3, 0.55, hacia(hocico.x + 0.3, hocico.y - 0.55), cola="arriba")
    pose_en(cafe, 1030, parada, -0.4, 0.3, hacia(hocico.x + 0.4, hocico.y - 0.3), cola="arriba")
    animar_salto_al_hocico(s, negra, drag)
    for f in range(1052, 1233):  # va montada aferrada con las 4 patas: sigue a la cabeza cuadro a cuadro
        p, rumbo, cab = sobre_la_cabeza(drag, f)
        ubicar(negra, p.x, p.y, p.z, rumbo, cab)
        clave(negra, f, huesos=False)
    clave(negra, 1232)
    animar_voltereta_y_caida(s, negra, drag)
    pose_en(negra, 1284, parada, 0.08, 0.25, hacia(-1.4, 0.55), cola="arriba", inflada=1.6)
    clave(negra, 1290)

    # Café: zarpazos a la nariz (tres), luego le bufa.
    s.frame_set(1072)
    punta = drag.matrix_world @ drag.pose.bones["head"].tail
    al_hocico = Vector((punta.x + 0.4, punta.y - 0.3, 0)) - Vector((punta.x, punta.y, 0))
    apoyo = Vector((punta.x, punta.y, 0)) + al_hocico.normalized() * 0.22
    r_cafe = hacia(-al_hocico.x, -al_hocico.y)
    clave(cafe, 1062)
    pose_en(cafe, 1068, rampante, apoyo.xy, r_cafe)
    for f0 in (1072, 1084, 1096):
        s.frame_set(f0)
        punta = drag.matrix_world @ drag.pose.bones["head"].tail
        lat = Matrix.Rotation(math.radians(r_cafe), 3, "Z") @ Vector((1, 0, 0))
        punta += Vector((0, 0, 0.04))  # bulbo nasal del Dragón Chino
        for df, (l, z) in ((0, (-0.06, 0.06)), (3, (0.0, 0.02)), (6, (0.07, -0.02))):
            pose_en(cafe, f0 + df, rampante, apoyo.xy, r_cafe, garra=punta + lat * l + Vector((0, 0, z)))
    pose_en(cafe, 1112, parada, apoyo.x, apoyo.y, r_cafe, cola="arriba", inflada=1.4)
    con(cafe, 1118, lambda: (orejas(cafe, 1.0), mirar(cafe, drag.matrix_world @ drag.pose.bones["head"].head)))
    con(cafe, 1140, lambda: boca(cafe, 1.0))
    con(cafe, 1150, lambda: boca(cafe, 0.0))
    clave(cafe, 1231)
    animar_saltito_atras(cafe, 1232, 1244, (apoyo.x, apoyo.y), (apoyo.x + 0.35, apoyo.y - 0.3), r_cafe, alto=0.09, puff=1.0)
    pose_en(cafe, 1252, parada, apoyo.x + 0.35, apoyo.y - 0.3, r_cafe, cola="arriba", inflada=1.8)
    clave(cafe, 1290)
    s.frame_set(1290)  # los zarpazos movieron el cuadro: se vuelve a la pose de cada una
    for arm in (negra, cafe):  # le bufan con la cola erizada
        con(arm, 1298, lambda arm=arm: (orejas(arm, 1.0), boca(arm, 1.0), poner_cola(arm, "erizada", 1.8)))
        con(arm, 1330, lambda arm=arm: boca(arm, 0.0))
        clave(arm, 1400)
    correr(negra, 1405, 1495, [(0.08, 0.25), (-0.45, 0.35), (-1.0, 0.45)], nombre="Caminar")
    correr(cafe, 1410, 1500, [(apoyo.x + 0.35, apoyo.y - 0.3), (-0.6, 0.1), (-1.15, 0.2)], nombre="Caminar")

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
    for f in range(1561, CIERRE[1] + 1):  # paradas en dos patas detrás de la hoja, empujando con ambas manos
        th = angulo_puerta(bisagra, f - 0.6 if f == 1561 else f)
        hoja, normal = Vector((math.sin(th), -math.cos(th), 0)), Vector((math.cos(th), math.sin(th), 0))
        for arm in (negra, cafe):
            contacto = Vector((*BISAGRA, 0)) + hoja * PUSH_R[arm.name] + normal * 0.025
            fase_paso = (f - 1561) * 0.36 + (0.0 if arm == negra else 1.1)
            empujando_puerta(arm, contacto, normal, fase_paso, puff=0.80)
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
    for f, arm, cambio in ((1795, negra, lambda: orejas(negra, 0.0)), (1830, cafe, lambda: mirar(cafe, cabeza_de(negra))),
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
    """Humo procedural nativo por las fosas nasales del Dragón Chino + nube cómica del estornudo."""
    # Resoplidos directos desde ambas fosas nasales (`smoke_nostril_L/R` + `nostril_flare`)
    for f, intensidad, dur in (
        (445, 0.85, 26), (468, 0.90, 26), (541, 0.95, 28),
        (621, 0.75, 20), (637, 0.75, 20), (652, 0.80, 22),
        (1136, 0.90, 24), (1159, 0.95, 24), (1231, 1.00, 36), (1303, 0.80, 26),
    ):
        disparar_resoplido(drag, f, intensidad=intensidad, duracion=dur)

    # Destello cómico en la garganta al cargar el estornudo ("ah... ah... ¡chú!")
    for f, glow, infl in ((1190, 0.0, 0.0), (1228, 0.45, 0.85), (1233, 0.65, 0.50), (1244, 0.0, 0.0)):
        drag["throat_glow"] = glow
        drag["throat_inflate"] = infl
        drag.keyframe_insert('["throat_glow"]', frame=f)
        drag.keyframe_insert('["throat_inflate"]', frame=f)

    # Gran nube de humo del estornudo (frame 1233) saliendo del hocico
    s.frame_set(1233)
    pb = drag.pose.bones["head"]
    base, punta = drag.matrix_world @ pb.head, drag.matrix_world @ pb.tail
    d = (punta - base).normalized()
    horizontal = Vector((d.x, d.y, 0)).normalized()
    p = punta + d * 0.04 + Vector((0, 0, 0.04))
    bocanada("estornudo", 1233, p + horizontal * 0.1 + Vector((0, 0, 0.1)), horizontal * 0.9 + Vector((0, 0, 0.35)), 1.1, 30, 80)
    for i, (lado, alto) in enumerate(((0.35, 0.1), (-0.3, 0.2), (0.0, 0.45))):
        lat = Vector((-horizontal.y, horizontal.x, 0)) * lado
        bocanada(f"estornudo {i}", 1234 + 2 * i, p + horizontal * 0.2, horizontal * 0.7 + lat + Vector((0, 0, alto)), 0.7, 25, 70)


# --- escena 7: el regreso -------------------------------------------------------------------------
# Suenan las llaves y el dueño entra; las gatas se le frotan en las piernas, él acaricia a Negra y, al
# ir a cerrar, su mano se detiene sobre la quemadura que dejó el dragón. Ellas ponen cara de inocentes.

LLEGA = 1985  # el dueño empuja la puerta y empieza a caminar desde el pasillo
ABIERTA = 88  # grados de la puerta mientras el dueño está adentro (despeja espacio junto a pierna izq.)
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
    entrecerrar(cafe, ESCENAS[7][0], 0.85)
    entrecerrar(cafe, 1966, 0.0)
    s.frame_set(1958)
    for arm in (negra, cafe):
        con(arm, 1958, lambda arm=arm: (orejas(arm, 0.0), mirar(arm, manilla_pt)))
    retiro = {negra: [SENTADAS["Negra"], (-1.62, 0.42), (-1.30, 0.30)],
              cafe: [SENTADAS["Café"], (-1.65, 0.80), (-1.32, 0.90)]}
    for arm, camino in retiro.items():
        x, y = camino[0]
        pose_en(arm, 1970, parada, x, y, hacia(-1, 0))
        pose_en(arm, 1975, parada, x, y, -20)  # empieza a girar por el lado de la cámara
        correr(arm, 1977, 1999, camino, nombre="Caminar", periodo=14)
        x, y = camino[-1]
        al_pasillo = hacia(-2.5 - x, 0.62 - y)
        pose_en(arm, 2007, parada, x, y, al_pasillo)
        pose_en(arm, 2016, parada, x, y, al_pasillo, cola="arriba")  # lo reconocen: cola en alto
        s.frame_set(2026)
        con(arm, 2026, lambda arm=arm: mirar(arm, Vector((-2.2, 0.62, 0.3))))
        clave(arm, 2038)

    # 7B. Negra y Café hacen una vuelta circular analítica continua (C∞, sin ángulos de 90° ni saltos
    # de rumbo), curvando suavemente la columna (C-curve felina) para frotar mejilla y flanco pegadas
    # al pantalón del dueño sin atravesar la pierna, zapatos ni puerta abierta.
    def _animar_circulo_frote(arm, f0, f1, inicio, centro, rx, ry, phi_deg, th0_deg, th1_deg,
                              fin, rumbo_fin, lado_curva, periodo=22):
        """Recorrido elíptico analítico con tangente exacta, rumbo continuo desenvuelto y columna
        curvada hacia el interior del círculo + cola en alto."""
        cx, cy = centro
        phi = math.radians(phi_deg)
        cphi, sphi = math.cos(phi), math.sin(phi)

        def pt_y_tang(th):
            ct, st = math.cos(th), math.sin(th)
            ex, ey = rx * ct, ry * st
            px = cx + ex * cphi - ey * sphi
            py = cy + ex * sphi + ey * cphi
            # Derivada analítica respecto a θ (orientada según el sentido th0 -> th1)
            signo = 1.0 if th1_deg >= th0_deg else -1.0
            dex, dey = -rx * st * signo, ry * ct * signo
            tx = dex * cphi - dey * sphi
            ty = dex * sphi + dey * cphi
            return Vector((px, py)), Vector((tx, ty)).normalized()

        # Re-parametrizar por longitud de arco para velocidad pareja en toda la elipse
        n_tab = 160
        ths = [math.radians(th0_deg + (th1_deg - th0_deg) * (k / n_tab)) for k in range(n_tab + 1)]
        pts_tab = [pt_y_tang(t)[0] for t in ths]
        acum = [0.0]
        for a, b in zip(pts_tab, pts_tab[1:]):
            acum.append(acum[-1] + (b - a).length)
        tot_s = acum[-1]

        def th_de_u(u):
            dist = max(0.0, min(tot_s, u * tot_s))
            lo, hi = 0, n_tab
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if acum[mid] <= dist:
                    lo = mid
                else:
                    hi = mid
            seg = max(1e-6, acum[hi] - acum[lo])
            f_loc = (dist - acum[lo]) / seg
            return ths[lo] + (ths[hi] - ths[lo]) * f_loc

        p_ini = Vector(inicio)
        p_fin = Vector(fin)
        rumbo_prev = math.degrees(arm.rotation_euler.z)
        ciclo = 24
        # Huesos de columna/cuello para curvar suavemente el cuerpo siguiendo el círculo (C-curve real
        # con GP.rotar_armature sobre el eje Z del armature: ≤5° por vértebra, Macpherson & Ye 1998)
        curva_huesos = (
            ("spine_lumbar_1", 3.5), ("spine_lumbar_2", 3.5),
            ("spine_thoracic_1", 4.5), ("spine_thoracic_2", 3.5),
            ("neck_1", 3.5), ("neck_2", 3.0), ("head", 4.0),
        )
        for f in range(f0, f1 + 1):
            u = (f - f0) / max(1, f1 - f0)
            th = th_de_u(u)
            p_el, tang = pt_y_tang(th)
            # Mezcla suave C² al entrar desde `inicio` (primer 12 %) y al llegar a `fin` (último 12 %)
            if u < 0.12:
                w = _suave(u / 0.12)
                p = p_ini.lerp(p_el, w)
            elif u > 0.88:
                w = _suave((u - 0.88) / 0.12)
                p = p_el.lerp(p_fin, w)
            else:
                p = p_el
            r_raw = hacia(tang.x, tang.y)
            if u > 0.88:
                w = _suave((u - 0.88) / 0.12)
                dr = ((rumbo_fin - r_raw + 180.0) % 360.0) - 180.0
                r_raw = r_raw + dr * w
            # Desenvolver rumbo continuamente (jamás da saltos de 360° al cruzar ±180°)
            rumbo = rumbo_prev + (((r_raw - rumbo_prev + 180.0) % 360.0) - 180.0)
            rumbo_prev = rumbo

            t_ciclo = 1.0 + ((f - f0) * ciclo / periodo) % ciclo
            carrera(arm, p.x, p.y, rumbo, t_ciclo, nombre="Caminar")
            # Envolver suavemente el lomo/cuello en arco hacia el interior del círculo + cola en alto
            loc_g, rot_g = arm.location.copy(), arm.rotation_euler.copy()
            env = math.sin(math.pi * min(1.0, max(0.0, u))) ** 0.35
            for h_nom, deg in curva_huesos:
                GP.rotar_armature(arm, h_nom, "Z", deg * lado_curva * env)
            poner_cola(arm, "arriba")
            arm.location, arm.rotation_euler = loc_g, rot_g
            bpy.context.view_layer.update()
            clave(arm, f)
        return rumbo_prev

    # Negra: círculo antihorario suave desde (-1.30, 0.30) pasando rozando la pierna derecha del dueño
    # (R: centro (-1.725, 0.498), borde exterior Y=0.423, zapato X=-1.564) frotando mejilla y costado
    # derecho con ~1-2 cm de holgura limpia y completando el giro en O hasta (-1.22, 0.30) para 7C.
    r_negra_fin = hacia(-1.0, 0.28)
    r_negra_end = _animar_circulo_frote(
        negra, 2040, 2103,
        inicio=(-1.30, 0.30), centro=(-1.355, 0.165), rx=0.26, ry=0.16, phi_deg=-24.0,
        th0_deg=55.0, th1_deg=410.0,
        fin=(-1.22, 0.30), rumbo_fin=r_negra_fin, lado_curva=+1.0, periodo=20,
    )
    pose_en(negra, 2108, parada, -1.22, 0.30, r_negra_end, cola="arriba")

    # Café: círculo horario espejo desde (-1.32, 0.90) arrancando en 2046 (tras el último paso del dueño)
    # pasando rozando la pierna izquierda del dueño (L: centro (-1.725, 0.740), borde Y=0.815)
    # y completando su vuelta suave hasta (-1.26, 0.96).
    canilla = Vector((pies["L"].x, pies["L"].y, 0.22))
    hacia_pierna = canilla - Vector((-1.26, 0.96, 0.22))
    r_cafe_fin = hacia(hacia_pierna.x, hacia_pierna.y)
    clave(cafe, 2045)
    r_cafe_end = _animar_circulo_frote(
        cafe, 2046, 2106,
        inicio=(-1.32, 0.90), centro=(-1.355, 1.080), rx=0.26, ry=0.16, phi_deg=24.0,
        th0_deg=-55.0, th1_deg=-410.0,
        fin=(-1.26, 0.96), rumbo_fin=r_cafe_fin, lado_curva=-1.0, periodo=20,
    )
    pose_en(cafe, 2111, parada, -1.26, 0.96, r_cafe_end, cola="arriba")
    con(cafe, 2114, lambda: mirar(cafe, canilla + Vector((0, 0, 0.12))))
    clave(cafe, 2168)

    # 7C. Primero animamos a Negra (levanta la cabeza feliz, baja un poco las orejas y entrecierra los ojos)
    # para medir con precisión su malla real cuadro a cuadro al animar la caricia del dueño.
    s.frame_set(CARICIA)
    cab_ref = cabeza_de(negra)
    s.frame_set(CARICIA + 9)
    con(negra, CARICIA + 9, lambda: (mirar(negra, cab_ref + Vector((-0.22, 0.04, 0.16))), orejas(negra, 0.45)))
    clave(negra, 2160)
    entrecerrar(negra, CARICIA + 10, 0.0)
    entrecerrar(negra, CARICIA + 16, 0.80)
    entrecerrar(negra, 2158, 0.80)
    entrecerrar(negra, 2166, 0.0)

    # Brazo derecho entrando desde el costado derecho exterior del dueño (fuera de su muslo/rodilla R,
    # Y < 0.34) bajando en diagonal limpia hasta el lomo de Negra, sin atravesar pierna ni pelaje.
    antebrazo = Vector((0.38, 0.18, -0.78)).normalized()
    palma = Vector((0.0, 0.0, -1.0))
    adelante = Vector((antebrazo.x, antebrazo.y, 0.0)).normalized()
    lateral_m = Vector((-adelante.y, adelante.x, 0.0))
    cuerpo_negra = next((o for o in bpy.data.objects if o.parent == negra and "cuerpo" in o.name.lower()), None)
    malla_mano = next((o for o in bpy.data.objects if o.parent == mano and o.name == "mano"), None)

    # Perfil de la caricia: dos pasadas suaves desde la nuca hasta el lomo (frena antes de la cola en alto).
    tramos_t = [(CARICIA, 0.0), (CARICIA + 11, 0.05), (CARICIA + 24, 0.82), (CARICIA + 30, 0.40),
                (CARICIA + 36, 0.05), (CARICIA + 49, 0.82), (CARICIA + 57, 0.82)]
    tramos_h = [(CARICIA, 0.34), (CARICIA + 8, 0.07), (CARICIA + 11, 0.0), (CARICIA + 24, 0.0),
                (CARICIA + 30, 0.065), (CARICIA + 36, 0.0), (CARICIA + 49, 0.0), (CARICIA + 57, 0.34)]
    tramos_dob = [(CARICIA, 28.0), (CARICIA + 11, 52.0), (CARICIA + 24, 48.0), (CARICIA + 30, 42.0),
                  (CARICIA + 36, 52.0), (CARICIA + 49, 48.0), (CARICIA + 57, 28.0)]
    tramos_cer = [(CARICIA, 10.0), (CARICIA + 11, 6.0), (CARICIA + 24, 10.0), (CARICIA + 36, 6.0),
                  (CARICIA + 49, 10.0), (CARICIA + 57, 10.0)]

    # Bajar temporalmente Multires/Subsurf de `mano` durante la medición para que tome <0.5 s
    niveles_mano = []
    if malla_mano is not None:
        for mod in malla_mano.modifiers:
            if mod.type in ("MULTIRES", "SUBSURF"):
                niveles_mano.append((mod, mod.levels))
                mod.levels = 0

    for f in [*range(CARICIA, CARICIA + 57, 2), CARICIA + 57]:
        s.frame_set(f)
        t_car = _interpolar_tramos(f, tramos_t)
        h_ext = _interpolar_tramos(f, tramos_h)
        doblar = _interpolar_tramos(f, tramos_dob)
        cerrar = _interpolar_tramos(f, tramos_cer)

        # Puntos reales de la columna de Negra en este cuadro (desde detrás de las orejas hasta el lomo)
        p_nuca = negra.matrix_world @ negra.pose.bones["neck_3"].tail
        p_cruz = negra.matrix_world @ negra.pose.bones["spine_thoracic_1"].head
        p_lomo = negra.matrix_world @ negra.pose.bones["spine_lumbar_1"].head
        if t_car <= 0.5:
            p_base = p_nuca.lerp(p_cruz, t_car * 2.0)
        else:
            p_base = p_cruz.lerp(p_lomo, (t_car - 0.5) * 2.0)

        # Desplazamiento lateral en entrada/salida para bajar y subir limpia desde el hombro derecho
        desv_ent = _suave(max(0.0, min(1.0, h_ext / 0.34)))
        punto = p_base + Vector((-0.08 * desv_ent, -0.06 * desv_ent, 0.0))

        # Medir la altura real de la piel/orejas de Negra bajo la palma y dedos con ray_cast
        z_piel = p_base.z + 0.055
        if cuerpo_negra is not None:
            dg = bpy.context.evaluated_depsgraph_get()
            cn_ev = cuerpo_negra.evaluated_get(dg)
            inv_cn = cn_ev.matrix_world.inverted()
            abajo_cn = (inv_cn.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
            z_max = -1e9
            for du in (-0.03, 0.0, 0.04, 0.08, 0.12, 0.16):
                for dv in (-0.04, 0.0, 0.04):
                    orig_w = Vector((punto.x + adelante.x * du + lateral_m.x * dv,
                                     punto.y + adelante.y * du + lateral_m.y * dv, 0.90))
                    hit, loc, _, _ = cn_ev.ray_cast(inv_cn @ orig_w, abajo_cn, distance=0.90)
                    if hit:
                        zw = (cn_ev.matrix_world @ loc).z
                        if zw > z_max:
                            z_max = zw
            if z_max > 0.05:
                z_piel = z_max

        # Colocar la mano y ajustar su altura exacta midiendo los vértices más bajos de la palma/dedos
        muneca = Vector((punto.x - adelante.x * 0.075, punto.y - adelante.y * 0.075, z_piel + 0.045 + h_ext))
        dueno.ubicar_mano(mano, f, muneca, antebrazo, palma, doblar=doblar, cerrar=cerrar)
        if malla_mano is not None and h_ext < 0.15:
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            mm_ev = malla_mano.evaluated_get(dg)
            me_m = mm_ev.to_mesh()
            mw_m = mm_ev.matrix_world
            z_mano_min = min((mw_m @ v.co).z for v in me_m.vertices)
            mm_ev.to_mesh_clear()
            # Mantener la parte inferior de la palma/dedos a +1.5 cm sobre la piel (roza el pelaje sin atravesar!)
            dz = (z_piel + 0.015 + h_ext) - z_mano_min
            muneca.z += dz
            dueno.ubicar_mano(mano, f, muneca, antebrazo, palma, doblar=doblar, cerrar=cerrar)

    for mod, lvl in niveles_mano:
        mod.levels = lvl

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
        con(arm, 2210.6, lambda arm=arm: (orejas(arm, 0.0), mirar(arm, dueno_ojos)))
        clave(arm, 2250)
        entrecerrar(arm, 2226, 0.0, parpadeo_real=True)
        entrecerrar(arm, 2232, 1.0, parpadeo_real=True)
        entrecerrar(arm, 2240, 0.0, parpadeo_real=True)
    s.frame_set(2222)
    con(negra, 2222, lambda: girar_mundo(negra, "head", Vector((0, -1, 0)), 14))
    clave(negra, 2250)

    planos = [
        # nombre, inicio, desde, hacia, lente, foco, empuje, seguir
        # 7A, bajo: el pantalón termina en la cintura y no debe verse cuando el dueño está en el pasillo.
        ("7A", 1951, (-0.3, 0.58, 0.22), (-2.5, 0.68, 0.15), 40, (negra, "head"), (0.06, 0, 0), None),
        ("7B", 2031, (-0.78, -0.45, 0.28), (-1.58, 0.56, 0.28), 26, (negra, "head"), (-0.02, 0.02, 0), None),
        ("7C", CARICIA, (-1.05, -0.38, 0.34), (-1.34, 0.36, 0.33), 32, (negra, "head"), (0, 0, 0), None),
        ("7D", 2171, tuple(marca + normal * 0.7 + Vector((0, 0, 0.04))), tuple(marca - Vector((0, 0, 0.03))), 40,
         tuple(marca), (0, 0, 0), None),
        ("7E", 2211, tuple(dueno_ojos), (-1.6, 0.57, 0.2), 40, (negra, "head"), (0.02, 0, -0.02), None),
        ("8", ESCENAS[8][0], (0, 0, CREDITOS_Z + 3), (0, 0, CREDITOS_Z), 50, None, (0, 0, 0), None),
    ]
    return planos


# --- escena 8: créditos ---------------------------------------------------------------------------

CREDITOS_Z = -20  # bajo el piso, lejos de todo
CREDITOS = [
    # texto, tamaño, alto (y), tono, aparece
    ("Las gatas y el dragón", 0.11, 0.36, 1.0, 0),
    ("Gatas (Negra y Café): modelo genérico procedural en Blender", 0.034, 0.14, 0.9, 12),
    ("Dragón Chino (Lóng): modelo procedural original en Blender", 0.034, 0.05, 0.9, 20),
    ("Dueño: «Human Base Meshes», de Blender Studio · CC0", 0.034, -0.04, 0.9, 28),
    ("Departamento: modelos, texturas y cielo de Poly Haven · CC0", 0.034, -0.13, 0.9, 36),
    ("Música original por código · GeneralUser GS", 0.030, -0.21, 0.75, 42),
    ("Hecho con código y Blender", 0.03, -0.33, 0.65, 48),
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


def camaras(s, cabezas, negra, cafe, drag_data, planos_regreso):
    """Un plano por cámara; los marcadores del timeline hacen los cortes en un solo render.
    foco: un punto del mundo, o (objeto, hueso) para que el foco lo siga. seguir: (objeto, hueso) al
    que la cámara apunta todo el plano (paneo)."""
    drag = drag_data["armature"]
    puerta_pt = Vector((X0, sum(PUERTA[:2]) / 2, 0.55))
    ojo = drag_data["partes"]["ojo_l"]
    cabeza_d = (drag, "head")

    # Planos que se arman alrededor de dónde está alguien en ese momento.
    s.frame_set(500)
    ojo_2b = ojo.matrix_world.translation.copy()
    s.frame_set(850)
    m = cafe.matrix_world
    cara = cabeza_de(cafe)
    frente = (m.to_3x3() @ Vector((0, -1, 0))).normalized()
    izquierda = (m.to_3x3() @ Vector((1, 0, 0))).normalized()  # su ojo sano está a la izquierda (+x)
    cam_3c = cara + frente * 0.5 + izquierda * 0.2 + Vector((0, 0, 0.04))
    s.frame_set(1084)
    punta = drag.matrix_world @ drag.pose.bones["head"].tail + Vector((0, 0, 0.04))
    hacia_gata = (cafe.matrix_world.translation - punta)
    hacia_gata.z = 0
    hacia_gata.normalize()
    costado = Vector((-hacia_gata.y, hacia_gata.x, 0))
    cam_4c = punta + hacia_gata * 0.22 - costado * 0.90 + Vector((0, 0, 0.08))
    s.frame_set(1130)
    ojo_4d = ojo.matrix_world.translation.copy()
    pb = drag.pose.bones["head"]
    dir_cabeza = (drag.matrix_world.to_3x3() @ (pb.tail - pb.head)).normalized()
    cam_4d = ojo_4d + dir_cabeza * 0.75 + Vector((-dir_cabeza.y, dir_cabeza.x, 0)) * 0.45 + Vector((0, 0, 0.18))

    planos = [
        # nombre, inicio, desde, hacia, lente, foco, empuje, seguir
        ("1A", 1, (2.1, -1.75, 0.55), (-0.9, 1.0, 0.35), 22, None, (-0.2, 0.2, -0.05), None),
        ("1B", 121, tuple(cabezas + Vector((0.85, -1.05, 0.08))), cabezas, 85, cabezas, (0.04, 0.03, 0), None),
        ("1C", 211, (-0.6, -0.15, 0.1), puerta_pt, 24, puerta_pt, (0, 0, 0), None),
        ("1D", 331, (0.95, -0.45, 0.58), cabezas, 32, cabezas, (-0.08, 0.06, 0), None),
        # 2. El hocico entra, revisa el living sobre su nuca, las gatas huyen y olfatea el sofá.
        ("2A", 421, (-0.7, -0.45, 0.3), (-2.5, 0.7, 1.0), 26, cabeza_d, (0.06, -0.04, 0.02), None),
        ("2B", 481, (-2.22, 0.12, 2.05), (-1.10, 0.85, 0.62), 22, cabeza_d, (0.04, 0.02, -0.02), None),
        ("2C", 526, (1.80, -1.35, 0.30), (-0.55, 1.05, 0.36), 24, (negra, "head"), (0, 0, 0), None),
        ("2D", 591, (0.35, 0.55, 0.56), (-1.2, 1.15, 0.63), 35, cabeza_d, (-0.04, 0.02, 0), None),
        # 3. En el baño.
        ("3A", 661, (2.95, -0.15, 0.32), (4.05, -1.4, 0.15), 24, (negra, "head"), (0.05, -0.03, 0), None),
        ("3B", 751, (3.08, -0.96, 0.27), (3.94, -1.24, 0.18), 34, (cafe, "head"), (0.02, 0, 0), None),
        ("3C", 841, tuple(cam_3c), cara, 55, (cafe, "head"), (0, 0, 0), (cafe, "head")),
        ("3D", 901, (3.3, -0.7, 0.4), (4.05, -1.4, 0.25), 32, (cafe, "head"), (0, 0, 0), None),
        # 4. La pelea.
        ("4A", 961, (0.7, -0.62, 0.18), (2.5, -0.4, 0.2), 28, (negra, "head"), (0, 0, 0), (negra, "spine_thoracic_1")),
        ("4B", 1021, (-0.55, -0.95, 0.58), (-1.0, 0.7, 0.52), 28, (negra, "head"), (0, 0, 0), None),
        ("4C", 1066, tuple(cam_4c), punta, 35, punta, (0, 0, 0), None),
        ("4D", 1111, tuple(cam_4d), ojo_4d, 60, (ojo, ""), (0, 0, 0), (ojo, "")),
        ("4E", 1171, (0.45, -1.15, 0.7), (-1.2, 0.75, 0.6), 24, cabeza_d, (0, 0, 0), None),
        ("4F", 1291, (1.35, -0.55, 0.25), (-1.3, 0.75, 0.5), 28, (negra, "head"), (0, 0, 0), None),
        ("4G", 1401, (0.35, -0.75, 0.35), (-2.2, 0.7, 0.75), 24, (negra, "head"), (-0.1, 0.05, 0), None),
        # 5. La puerta.
        ("5A", 1501, (-0.35, -0.35, 0.22), (-2.5, 0.65, 0.9), 24, cabeza_d, (0, 0, 0), None),
        ("5B", 1561, (-1.92, 1.90, 0.56), (-2.22, 0.72, 0.28), 24, (negra, "head"), (0, 0, 0), None),
        ("5C", 1661, (-1.15, 0.3, 0.22), (-2.2, 0.85, 0.3), 32, (negra, "head"), (0.02, 0.01, 0), None),
        # 6. La espera.
        ("6A", 1741, (0.95, -1.25, 0.55), (-1.9, 0.75, 0.35), 24, (negra, "head"), (0, 0, 0), None),
        ("6B", 1861, (-1.05, 0.72, 0.3), (-2.45, 0.75, 0.4), 32, (negra, "head"), (0, 0, 0), None),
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
        # Opacidad de los bigotes (compatible con `modelos/gato/materiales.py`): fracción de píxel cubierta.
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
    # Paneo suave de 2C: sigue la corrida de ambas gatas y se detiene encuadrando la puerta del baño
    # (sin pasarse hacia la pared cuando Negra ya entró).
    bpy.ops.object.empty_add(location=(-0.55, 1.05, 0.36))
    blanco_2c = bpy.context.object
    blanco_2c.name = "blanco 2C"
    for f, p in (
        (526, (-0.55, 1.05, 0.36)),
        (544, (-0.15, 0.80, 0.32)),
        (560, (0.85, 0.12, 0.26)),
        (572, (1.85, -0.35, 0.25)),
        (582, (2.48, -0.36, 0.26)),
        (590, (2.48, -0.36, 0.26)),
    ):
        blanco_2c.location = p
        blanco_2c.keyframe_insert("location", frame=f)
    cam_2c = bpy.data.objects["Cámara 2C"]
    trk_2c = cam_2c.constraints.new("DAMPED_TRACK")
    trk_2c.target, trk_2c.track_axis = blanco_2c, "TRACK_NEGATIVE_Z"
    # El estornudo sacude la cámara.
    cam = bpy.data.objects["Cámara 4E"]
    s.frame_set(1233)
    base = cam.location.copy()
    for f, d in ((1233, (0, 0, 0)), (1235, (0.03, 0, 0.02)), (1237, (-0.025, 0.01, -0.015)),
                 (1239, (0.015, 0, 0.01)), (1242, (0, 0, 0))):
        cam.location = base + Vector(d)
        cam.keyframe_insert("location", frame=f)
    s.camera = bpy.data.objects["Cámara 1A"]


def _eevee_disponible():
    """En entornos Linux ARM64 headless sin libEGL.so.1, EEVEE falla al crear contexto OpenGL."""
    return ctypes.util.find_library("EGL") is not None


def configurar_render(s, usar_cycles=False, muestras=None):
    usar_cycles = usar_cycles or not _eevee_disponible()
    s.render.resolution_x, s.render.resolution_y = ANCHO, ALTO
    s.render.fps = FPS
    s.frame_start, s.frame_end = 1, FPS * SEGUNDOS
    s.render.use_motion_blur = True
    s.view_settings.exposure = 0.7
    if usar_cycles:
        s.render.engine = "CYCLES"
        s.cycles.device = "CPU"
        s.cycles.samples = muestras or 32
        s.cycles.use_animated_seed = True
        s.cycles.use_denoising = False
        s.cycles.use_adaptive_sampling = True
        s.cycles.adaptive_threshold = 0.03
        s.cycles.sample_clamp_direct = 10.0
        s.cycles.sample_clamp_indirect = 3.0
        s.cycles.max_bounces = 4
        s.cycles.diffuse_bounces = 2
        s.cycles.glossy_bounces = 2
        s.cycles.transmission_bounces = 2
        s.cycles.transparent_max_bounces = 4
        s.cycles.volume_bounces = 0
        s.cycles.volume_step_rate = 2.0
    else:
        s.render.engine = "BLENDER_EEVEE"
        e = s.eevee
        e.taa_render_samples = muestras or 32  # con 64 tarda 1,4 veces más y no se nota la diferencia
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


def _grupo_matcap_playblast():
    """NodeGroup ligero estilo BLENDER_WORKBENCH (Studio + rim) sobre Emission puro (0 rebotes)."""
    nombre = "Playblast_Matcap"
    if nombre in bpy.data.node_groups:
        return bpy.data.node_groups[nombre]
    ng = bpy.data.node_groups.new(nombre, "ShaderNodeTree")
    ng.interface.new_socket("Color", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    n_in = ng.nodes.new("NodeGroupInput")
    n_out = ng.nodes.new("NodeGroupOutput")
    geo = ng.nodes.new("ShaderNodeNewGeometry")

    # Luz clave + luz de relleno direccional por producto punto (sin sombras ni rayos secundarios)
    dot_key = ng.nodes.new("ShaderNodeVectorMath")
    dot_key.operation = "DOT_PRODUCT"
    dot_key.inputs[1].default_value = (0.43, -0.52, 0.74)
    ng.links.new(geo.outputs["Normal"], dot_key.inputs[0])

    clamp_key = ng.nodes.new("ShaderNodeMath")
    clamp_key.operation = "MAXIMUM"
    clamp_key.inputs[1].default_value = 0.0
    ng.links.new(dot_key.outputs["Value"], clamp_key.inputs[0])

    mul_key = ng.nodes.new("ShaderNodeMath")
    mul_key.operation = "MULTIPLY"
    mul_key.inputs[1].default_value = 0.65
    ng.links.new(clamp_key.outputs["Value"], mul_key.inputs[0])

    dot_fill = ng.nodes.new("ShaderNodeVectorMath")
    dot_fill.operation = "DOT_PRODUCT"
    dot_fill.inputs[1].default_value = (-0.65, 0.40, 0.64)
    ng.links.new(geo.outputs["Normal"], dot_fill.inputs[0])

    clamp_fill = ng.nodes.new("ShaderNodeMath")
    clamp_fill.operation = "MAXIMUM"
    clamp_fill.inputs[1].default_value = 0.0
    ng.links.new(dot_fill.outputs["Value"], clamp_fill.inputs[0])

    mul_fill = ng.nodes.new("ShaderNodeMath")
    mul_fill.operation = "MULTIPLY"
    mul_fill.inputs[1].default_value = 0.28
    ng.links.new(clamp_fill.outputs["Value"], mul_fill.inputs[0])

    # Borde suave tipo Fresnel para leer siluetas oscuras (Negra, sofá)
    dot_view = ng.nodes.new("ShaderNodeVectorMath")
    dot_view.operation = "DOT_PRODUCT"
    ng.links.new(geo.outputs["Normal"], dot_view.inputs[0])
    ng.links.new(geo.outputs["Incoming"], dot_view.inputs[1])

    abs_v = ng.nodes.new("ShaderNodeMath")
    abs_v.operation = "ABSOLUTE"
    ng.links.new(dot_view.outputs["Value"], abs_v.inputs[0])

    inv_v = ng.nodes.new("ShaderNodeMath")
    inv_v.operation = "SUBTRACT"
    inv_v.inputs[0].default_value = 1.0
    ng.links.new(abs_v.outputs["Value"], inv_v.inputs[1])

    rim_pow = ng.nodes.new("ShaderNodeMath")
    rim_pow.operation = "POWER"
    rim_pow.inputs[1].default_value = 2.2
    ng.links.new(inv_v.outputs["Value"], rim_pow.inputs[0])

    mul_rim = ng.nodes.new("ShaderNodeMath")
    mul_rim.operation = "MULTIPLY"
    mul_rim.inputs[1].default_value = 0.22
    ng.links.new(rim_pow.outputs["Value"], mul_rim.inputs[0])

    # Suma total: ambiente (0.28) + clave + relleno + rim
    add1 = ng.nodes.new("ShaderNodeMath")
    add1.operation = "ADD"
    add1.inputs[1].default_value = 0.28
    ng.links.new(mul_key.outputs["Value"], add1.inputs[0])

    add2 = ng.nodes.new("ShaderNodeMath")
    add2.operation = "ADD"
    ng.links.new(add1.outputs["Value"], add2.inputs[0])
    ng.links.new(mul_fill.outputs["Value"], add2.inputs[1])

    add3 = ng.nodes.new("ShaderNodeMath")
    add3.operation = "ADD"
    ng.links.new(add2.outputs["Value"], add3.inputs[0])
    ng.links.new(mul_rim.outputs["Value"], add3.inputs[1])

    mix_col = ng.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.inputs["Factor"].default_value = 1.0
    ng.links.new(n_in.outputs["Color"], mix_col.inputs["A"])
    ng.links.new(add3.outputs["Value"], mix_col.inputs["B"])

    emis = ng.nodes.new("ShaderNodeEmission")
    emis.inputs["Strength"].default_value = 1.0
    ng.links.new(mix_col.outputs["Result"], emis.inputs["Color"])
    ng.links.new(emis.outputs["Emission"], n_out.inputs["Shader"])
    return ng


def _color_playblast_objeto(obj):
    """Devuelve un color sólido legible para distinguir personajes y entorno en playblast."""
    n = obj.name.lower()
    if n.startswith("negra_"):
        if "ojo" in n:
            return (0.95, 0.78, 0.14)
        if "garra" in n or "diente" in n:
            return (0.90, 0.90, 0.88)
        if "lengua" in n:
            return (0.80, 0.35, 0.40)
        return (0.22, 0.24, 0.30)
    if n.startswith("café_") or n.startswith("cafe_"):
        if "ojo" in n:
            return (0.30, 0.82, 0.32)
        if "garra" in n or "diente" in n:
            return (0.90, 0.90, 0.88)
        if "lengua" in n:
            return (0.80, 0.35, 0.40)
        return (0.72, 0.42, 0.22)
    if n.startswith("dragon_") or "dragón" in n:
        if "ojo" in n:
            return (1.0, 0.80, 0.10)
        if "cuerno" in n or "cresta" in n or "placa" in n or "bigote" in n:
            return (0.86, 0.68, 0.26)
        if "diente" in n or "garra" in n:
            return (0.92, 0.90, 0.84)
        if "lengua" in n:
            return (0.78, 0.22, 0.28)
        return (0.62, 0.16, 0.18)
    if "puerta" in n:
        return (0.66, 0.48, 0.30)
    if "sofa" in n or "sofá" in n or "couch" in n or "chester" in n:
        return (0.36, 0.38, 0.44)
    if "cojin" in n or "cojín" in n or "pillow" in n or "cushion" in n:
        return (0.76, 0.38, 0.22)
    if "alfombra" in n:
        return (0.62, 0.62, 0.60)
    if "piso" in n:
        return (0.52, 0.38, 0.26)
    if "muro" in n or "techo" in n:
        return (0.68, 0.64, 0.56)
    if "inodoro" in n or "taza" in n or "tanque" in n or "bano" in n or "baño" in n:
        return (0.85, 0.86, 0.88)
    # Respaldo: leer Base Color del material original si existe
    if obj.data and getattr(obj.data, "materials", None):
        for m in obj.data.materials:
            if m and m.use_nodes:
                bsdf = m.node_tree.nodes.get("Principled BSDF")
                if bsdf:
                    c = bsdf.inputs["Base Color"].default_value
                    return (c[0], c[1], c[2])
    return (0.55, 0.55, 0.58)


def activar_playblast(s, ancho=640, alto=360, muestras=2):
    """Modo de previsualización ultrarrápida para revisar animación e interacciones.

    Usa `BLENDER_WORKBENCH` cuando hay EGL/OpenGL disponible, o un equivalente headless
    en Cycles CPU (Matcap Emission puro, 0 rebotes, sin luces, sombras, pelo ni volúmenes)
    con estampa de número de cuadro y cámara.
    """
    s.render.resolution_x, s.render.resolution_y = ancho, alto
    s.render.resolution_percentage = 100
    s.render.use_motion_blur = False
    s.render.use_compositing = False
    s.compositing_node_group = None
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 1

    # Estampa discreta en pantalla con cuadro y cámara para facilitar notas de animación
    s.render.use_stamp = True
    s.render.use_stamp_frame = True
    s.render.use_stamp_camera = True
    s.render.use_stamp_date = False
    s.render.use_stamp_time = False
    s.render.use_stamp_render_time = False
    s.render.use_stamp_filename = False
    s.render.use_stamp_scene = False
    s.render.use_stamp_marker = False
    s.render.use_stamp_memory = False
    s.render.stamp_font_size = 16
    s.render.stamp_background = (0.0, 0.0, 0.0, 0.55)
    s.render.stamp_foreground = (1.0, 1.0, 1.0, 1.0)

    # Ocultar pelo (CURVES), luces, volúmenes y mallas transparentes que tapan la vista
    ocultar_claves = ("polvo", "vidrio", "nict", "estornudo", "humo", "fuego", "brasa", "vapor", "chisp", "sombra")
    ocultos_pb = set()
    for obj in bpy.data.objects:
        if obj.type == "CAMERA":
            obj.data.dof.use_dof = False
            continue
        n = obj.name.lower()
        ocultar_obj = obj.type in ("CURVES", "LIGHT", "LIGHT_PROBE") or any(k in n for k in ocultar_claves)
        if not ocultar_obj and obj.type == "MESH" and obj.data and obj.data.materials:
            solo_volumen = True
            for m in obj.data.materials:
                if not m or not m.use_nodes:
                    solo_volumen = False
                    break
                out = next((nd for nd in m.node_tree.nodes if nd.type == "OUTPUT_MATERIAL"), None)
                if not out or out.inputs["Surface"].is_linked:
                    solo_volumen = False
                    break
            ocultar_obj = solo_volumen
        if ocultar_obj:
            obj.animation_data_clear()  # evita que frame_set() reanime hide_render=False
            obj.hide_render = True
            obj.hide_viewport = True
            ocultos_pb.add(obj)

    if _eevee_disponible():
        s.render.engine = "BLENDER_WORKBENCH"
        s.display.shading.light = "STUDIO"
        s.display.shading.color_type = "OBJECT"
        s.display.shading.show_shadows = False
        s.display.shading.show_cavity = True
        for obj in bpy.data.objects:
            if obj.type == "MESH":
                r, g, b = _color_playblast_objeto(obj)
                obj.color = (r, g, b, 1.0)
        return

    # Equivalente headless sin EGL: Cycles CPU con Matcap Emission (0 rebotes, sin ruido)
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = muestras
    s.cycles.use_adaptive_sampling = False
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 0
    s.cycles.diffuse_bounces = 0
    s.cycles.glossy_bounces = 0
    s.cycles.transmission_bounces = 0
    s.cycles.transparent_max_bounces = 0
    s.cycles.volume_bounces = 0
    s.cycles.use_light_tree = False
    s.view_settings.exposure = 0.0

    # Fondo plano neutro (sin HDRI ni volumen de mundo)
    if s.world and s.world.use_nodes:
        nt = s.world.node_tree
        nt.nodes.clear()
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Color"].default_value = (0.16, 0.18, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 1.0
        out = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    grupo = _grupo_matcap_playblast()
    cache = {}

    def mat_solido(rgb):
        key = tuple(round(v, 3) for v in rgb)
        if key not in cache:
            m = bpy.data.materials.new(f"PB_{key}")
            nt = m.node_tree
            nt.nodes.clear()
            g = nt.nodes.new("ShaderNodeGroup")
            g.node_tree = grupo
            g.inputs["Color"].default_value = (*key, 1.0)
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(g.outputs["Shader"], out.inputs["Surface"])
            cache[key] = m
        return cache[key]

    for obj in bpy.data.objects:
        # No filtrar por obj.hide_render: creditos() deja hide_render=True en todos los meshes al final de escena()
        if obj.type != "MESH" or obj in ocultos_pb or not obj.data:
            continue
        if obj.name.startswith("hueco en ") or obj.name == "fondo créditos":
            continue
        # En ojos: conservar la conexión procedural de iris/pupila si existe, sobre Matcap Emission
        if "ojo" in obj.name.lower() and obj.data.materials:
            m_ojo = obj.data.materials[0]
            if m_ojo and m_ojo.use_nodes:
                nt = m_ojo.node_tree
                bsdf = nt.nodes.get("Principled BSDF")
                out = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
                if bsdf and out and bsdf.inputs["Base Color"].is_linked:
                    src = bsdf.inputs["Base Color"].links[0].from_socket
                    g = nt.nodes.new("ShaderNodeGroup")
                    g.node_tree = grupo
                    nt.links.new(src, g.inputs["Color"])
                    for lk in list(out.inputs["Surface"].links):
                        nt.links.remove(lk)
                    nt.links.new(g.outputs["Shader"], out.inputs["Surface"])
                    continue
        m_pb = mat_solido(_color_playblast_objeto(obj))
        obj.data.materials.clear()
        obj.data.materials.append(m_pb)


def renderizar_cuadros(s, cuadros):
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    for n in cuadros:
        s.frame_set(n)  # también cambia la cámara según los marcadores
        s.render.filepath = os.path.join(AQUI, "render", f"cuadro-{n}.png")
        bpy.ops.render.render(write_still=True)


def renderizar_escena_por_cuadros(s, n, salida_mp4, sufijo_frames=""):
    """Renderiza una escena cuadro a cuadro en PNG (reanudable) y compila el MP4 con ffmpeg."""
    import subprocess
    f0, f1 = ESCENAS[n]
    carpeta = os.path.join(AQUI, "render", f"escena-{n}{sufijo_frames}-frames")
    os.makedirs(carpeta, exist_ok=True)
    s.render.image_settings.media_type = "IMAGE"
    s.render.image_settings.file_format = "PNG"
    for f in range(f0, f1 + 1):
        ruta = os.path.join(carpeta, f"cuadro-{f:04d}.png")
        if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
            continue
        s.frame_set(f)
        s.render.filepath = ruta
        bpy.ops.render.render(write_still=True)
    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(FPS),
        "-start_number", str(f0),
        "-i", os.path.join(carpeta, "cuadro-%04d.png"),
        "-frames:v", str(f1 - f0 + 1),
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        salida_mp4,
    ], check=True)


if __name__ == "__main__":  # se puede importar desde scripts de prueba sin renderizar
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    rapido = "--rapido" in args
    playblast = "--playblast" in args
    hd720 = "--720p" in args
    por_cuadros = "--por-cuadros" in args
    usar_cycles = "--cycles" in args
    muestras = int(args[args.index("--muestras") + 1]) if "--muestras" in args else None
    preset_dragon = args[args.index("--preset-dragon") + 1] if "--preset-dragon" in args else DRAGON_PRESET

    # --factory-startup trae la escena de ejemplo (cubo, cámara, luz): se parte de cero.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    s = bpy.context.scene
    configurar_render(s, usar_cycles=usar_cycles, muestras=muestras or (24 if hd720 else None))
    if hd720:
        s.render.resolution_x, s.render.resolution_y = 1280, 720
        s.render.resolution_percentage = 100
    escena(
        s,
        cantidad_pelo=64 if playblast else (24000 if rapido else (36000 if hd720 else 48000)),
        cantidad_melena=64 if playblast else (6000 if rapido else (8000 if hd720 else 11000)),
        preset_dragon=preset_dragon,
    )
    if playblast:
        activar_playblast(s, ancho=640, alto=360, muestras=muestras or 2)
    elif rapido:  # para revisar cuadros: la mitad de resolución y menos muestras
        s.render.resolution_percentage = 50
        s.render.use_motion_blur = False
        if s.render.engine == "BLENDER_EEVEE":
            s.eevee.taa_render_samples = muestras or 8
        else:
            s.cycles.samples = muestras or 16
    if "--cuadro" in args:
        renderizar_cuadros(s, [int(n) for n in args[args.index("--cuadro") + 1].split(",")])
    elif "--escena" in args:  # una escena por archivo: el corto entero son horas de render
        n = int(args[args.index("--escena") + 1])
        s.frame_start, s.frame_end = ESCENAS[n]
        s.render.use_motion_blur = (
            (not playblast)
            and (n not in (3, 6, 8))
            and not (hd720 and s.render.engine == "CYCLES")
        )
        suf = "-playblast" if playblast else ("-720p" if hd720 else "")
        salida = os.path.join(AQUI, "render", f"escena-{n}{suf}.mp4")
        if por_cuadros:
            renderizar_escena_por_cuadros(s, n, salida, sufijo_frames=suf)
        else:
            s.render.filepath = salida
            bpy.ops.render.render(animation=True)
    else:
        bpy.ops.render.render(animation=True)
