"""El dueño de las gatas (escena 7). Solo se ven sus piernas (pantalón y zapatos) y su mano derecha
con la manga. Las mallas son las "Human Base Meshes" de Blender Studio (CC0, ver CREDITOS.md): se
recortan, se visten y se arman por código con un esqueleto mínimo.

Las piernas son un armature en el origen cuyos huesos se posan en coordenadas del mundo: la cadera
(raíz) y un control IK por pie, en el tobillo. La mano es otro armature (antebrazo, palma y dedos):
se mueve el objeto y se doblan la muñeca y los dedos."""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
HUMANO = os.path.join(AQUI, "recursos", "humano", "human_base_meshes_bundle.blend")
CINTURA, DOBLADILLO, CANA = 1.02, 0.065, 0.12  # alturas de corte del pantalón y del zapato
# La malla de la mano cuelga con los dedos a -z, la palma a +y y el pulgar a +x. En el armature de la
# mano, los dedos van a +y y la palma a -z (mano derecha apoyada): el pulgar queda a -x.
GIRO_MANO = Matrix(((-1, 0, 0), (0, 0, -1), (0, -1, 0)))


def cargar(nombre, multires=False):
    with bpy.data.libraries.load(HUMANO) as (_, datos):
        datos.objects = [nombre]
    o = datos.objects[0]
    bpy.context.collection.objects.link(o)
    o.location = (0, 0, 0)
    if not multires:  # el cuerpo trae 3 niveles (670 mil caras): basta la malla base suavizada
        o.modifiers.clear()
    o.data = o.data.copy()  # cada objeto recorta su propia copia
    return o


def suave(a, b, x):
    """0 en a, 1 en b, con transición suave."""
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def recortar(o, quedar):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not quedar(v.co)], context="VERTS")
    bm.to_mesh(o.data)
    bm.free()


def alisar(bm, veces, factor=0.5):
    """Suaviza sin mover los bordes abiertos (si no, el dobladillo y la cintura se encogen)."""
    interior = [v for v in bm.verts if not v.is_boundary]
    for _ in range(veces):
        bmesh.ops.smooth_vert(bm, verts=interior, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)


def esqueleto(nombre, huesos):
    """Armature en el origen. huesos: [(nombre, cabeza, cola, padre, conectado)]."""
    arm = bpy.data.objects.new(nombre, bpy.data.armatures.new(nombre))
    bpy.context.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for n, cabeza, cola, padre, conectado in huesos:
        b = eb.new(n)
        b.head, b.tail = cabeza, cola
        if padre:
            b.parent, b.use_connect = eb[padre], conectado
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def atar(o, arm, pesos):
    """Deforma o con los huesos de arm. pesos: punto (espacio del objeto) -> {hueso: peso}."""
    grupos = {}
    for v in o.data.vertices:
        for hueso, w in pesos(v.co).items():
            if w > 0.001:
                if hueso not in grupos:
                    grupos[hueso] = o.vertex_groups.new(name=hueso)
                grupos[hueso].add([v.index], w, "REPLACE")
    o.modifiers.new("esqueleto", "ARMATURE").object = arm
    o.parent = arm


def tela(nombre, rgb, rugosidad, trama, relieve=0.15, brillo=0.3):
    """Tela con trama fina (ruido estirado) y brillo aterciopelado en el borde."""
    m = bpy.data.materials.new(nombre)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rugosidad
    b.inputs["Sheen Weight"].default_value = brillo
    b.inputs["Specular IOR Level"].default_value = 0.3
    ruido = nt.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = trama
    ruido.inputs["Detail"].default_value = 4
    escala = nt.nodes.new("ShaderNodeMapping")
    escala.inputs["Scale"].default_value = (1, 1, 4)  # hilos verticales
    nt.links.new(nt.nodes.new("ShaderNodeTexCoord").outputs["Object"], escala.inputs["Vector"])
    nt.links.new(escala.outputs["Vector"], ruido.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = relieve
    nt.links.new(ruido.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def material(nombre, rgb, rugosidad, **entradas):
    m = bpy.data.materials.new(nombre)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rugosidad
    for k, v in entradas.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m


def suavizar(o, niveles=2):
    for p in o.data.polygons:
        p.use_smooth = True
    sub = o.modifiers.new("suave", "SUBSURF")
    sub.levels, sub.render_levels = 1, niveles


# --- piernas ---------------------------------------------------------------------------------

def articulaciones(malla):
    """Cadera, rodilla y tobillo de cada pierna (centro del anillo de la malla a esa altura) y la
    planta del pie. La malla mira a -y; su izquierda (L) está en +x."""
    def anillo(z, lado):
        sel = [v.co for v in malla.vertices if abs(v.co.z - z) < 0.015 and 0.02 < v.co.x * lado < 0.3]
        return sum(sel, Vector()) / len(sel)
    j = {}
    for lado, suf in ((1, "L"), (-1, "R")):
        tobillo = anillo(0.09, lado)
        j[suf] = dict(cadera=Vector((lado * 0.09, 0.0, 0.88)), rodilla=anillo(0.47, lado) + Vector((0, -0.01, 0)),
                      tobillo=tobillo, planta=Vector((tobillo.x + lado * 0.01, tobillo.y - 0.13, 0.025)))
    return j


def eje_pierna(j, z):
    """Centro de la pierna a la altura z, sobre la línea cadera-rodilla-tobillo."""
    a, b = (j["rodilla"], j["cadera"]) if z > j["rodilla"].z else (j["tobillo"], j["rodilla"])
    return a.lerp(b, max(0.0, min(1.0, (z - a.z) / (b.z - a.z))))


def pesos_pierna(j):
    def pesos(p):
        w = {}
        cadera = suave(j["L"]["cadera"].z - 0.14, j["L"]["cadera"].z + 0.02, p.z)
        if abs(p.x) < 0.035:  # la entrepierna se reparte entre las dos piernas y la cadera
            cadera = max(cadera, suave(j["L"]["rodilla"].z + 0.15, j["L"]["cadera"].z - 0.05, p.z))
        w["Cadera"] = cadera
        resto = 1 - cadera
        izq = suave(-0.035, 0.035, p.x)
        for suf, parte in (("L", izq), ("R", 1 - izq)):
            jj = j[suf]
            pie = 1 - suave(jj["tobillo"].z - 0.02, jj["tobillo"].z + 0.03, p.z)
            muslo = suave(jj["rodilla"].z - 0.05, jj["rodilla"].z + 0.05, p.z)
            w[f"Pie.{suf}"] = resto * parte * pie
            w[f"Muslo.{suf}"] = resto * parte * (1 - pie) * muslo
            w[f"Pierna.{suf}"] = resto * parte * (1 - pie) * (1 - muslo)
        return w
    return pesos


def pantalon(j):
    o = cargar("GEO-body_male_realistic")
    o.name = "pantalón"
    recortar(o, lambda c: DOBLADILLO < c.z < CINTURA and abs(c.x) < 0.27)  # sin las manos, que cuelgan al costado
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    for v in bm.verts:
        jj = j["L" if v.co.x > 0 else "R"]
        # Del muslo para arriba la tela sigue el cuerpo a 1,5 cm; de la rodilla para abajo cae recta,
        # como un tubo de 6,5 cm de radio que tapa la pantorrilla.
        holgado = v.co + v.normal * 0.015
        c = eje_pierna(jj, v.co.z)
        r = Vector((v.co.x - c.x, v.co.y - c.y, 0))
        tubo = v.co + r.normalized() * (max(r.length + 0.01, 0.066) - r.length) if r.length > 1e-6 else holgado
        v.co = tubo.lerp(holgado, suave(jj["rodilla"].z - 0.02, jj["rodilla"].z + 0.18, v.co.z))
    alisar(bm, 6)
    for v in bm.verts:  # bordes parejos: el dobladillo y la cintura quedan horizontales
        if v.is_boundary:
            v.co.z = DOBLADILLO if v.co.z < 0.5 else CINTURA
    bm.to_mesh(o.data)
    bm.free()
    o.modifiers.new("grosor", "SOLIDIFY").thickness = 0.004
    suavizar(o)
    o.data.materials.append(tela("Pantalón", (0.11, 0.11, 0.12), 0.8, 900))
    return o


def zapatos():
    o = cargar("GEO-body_male_realistic")
    o.name = "zapatos"
    suelas = []
    recortar(o, lambda c: c.z < CANA)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * 0.007
    alisar(bm, 10)  # los dedos se funden en la puntera
    for v in bm.verts:
        v.co.z = max(v.co.z, 0.022)  # la capellada se apoya en la suela
    # Suela: el contorno de cada pie, un poco más ancho, extruido 2,2 cm.
    for lado in (1, -1):
        huella = [v.co.xy for v in bm.verts if v.co.z < 0.04 and v.co.x * lado > 0]
        centro = sum(huella, Vector((0, 0))) / len(huella)
        tmp = bmesh.new()
        for p in huella:
            q = centro + (p - centro) * 1.06
            tmp.verts.new((q.x, q.y, 0.0))
            tmp.verts.new((q.x, q.y, 0.024))
        bmesh.ops.convex_hull(tmp, input=tmp.verts)
        malla = bpy.data.meshes.new("suela")
        tmp.to_mesh(malla)
        tmp.free()
        suela = bpy.data.objects.new(f"suela {'izq' if lado > 0 else 'der'}", malla)  # aparte: otro material
        bpy.context.collection.objects.link(suela)
        suela.modifiers.new("bisel", "BEVEL").width = 0.004
        suela.data.materials.append(material("Suela", (0.05, 0.032, 0.02), 0.65))
        suelas.append(suela)
    bm.to_mesh(o.data)
    bm.free()
    suavizar(o)
    cuero = material("Cuero", (0.018, 0.014, 0.012), 0.32, Coat_Weight=0.4, Coat_Roughness=0.15)
    o.data.materials.append(cuero)
    return [o, *suelas]


def piernas():
    """Armature 'Dueño' con el pantalón y los zapatos. Huesos: Cadera (raíz), Muslo, Pierna y Pie de
    cada lado, y los controles IK.L / IK.R en los tobillos (el pie copia su giro)."""
    ref = cargar("GEO-body_male_realistic")
    j = articulaciones(ref.data)
    bpy.data.objects.remove(ref)
    huesos = [("Cadera", Vector((0, 0.0, 0.88)), Vector((0, 0.0, 1.02)), None, False)]
    for suf, jj in j.items():
        huesos += [(f"Muslo.{suf}", jj["cadera"], jj["rodilla"], "Cadera", False),
                   (f"Pierna.{suf}", jj["rodilla"], jj["tobillo"], f"Muslo.{suf}", True),
                   (f"Pie.{suf}", jj["tobillo"], jj["planta"], f"Pierna.{suf}", True),
                   (f"IK.{suf}", jj["tobillo"], jj["planta"], None, False),
                   (f"Polo.{suf}", jj["rodilla"] + Vector((0, -0.5, 0)), jj["rodilla"] + Vector((0, -0.6, 0)), None, False)]
    arm = esqueleto("Dueño", huesos)
    for suf in j:
        ik = arm.pose.bones[f"Pierna.{suf}"].constraints.new("IK")
        ik.target, ik.subtarget, ik.chain_count = arm, f"IK.{suf}", 2
        # Sin polo, al bajar la cadera y juntar los pies (la malla está en pose A) las rodillas se
        # cerraban hacia adentro. El eje x de estos huesos apunta al costado: el polo va a -90°.
        ik.pole_target, ik.pole_subtarget, ik.pole_angle = arm, f"Polo.{suf}", math.radians(-90)
        rot = arm.pose.bones[f"Pie.{suf}"].constraints.new("COPY_ROTATION")
        rot.target, rot.subtarget = arm, f"IK.{suf}"
    pesos = pesos_pierna(j)
    pant = pantalon(j)
    atar(pant, arm, pesos)
    for o in zapatos():  # rígidos: todo al hueso del pie
        atar(o, arm, lambda p: {"Pie.L" if p.x > 0 else "Pie.R": 1.0})
    arm["articulaciones"] = {k: {n: list(v) for n, v in jj.items()} for k, jj in j.items()}
    return arm


def poner_hueso(arm, hueso, punto, rumbo, cabeceo=0):
    """Lleva un hueso (cabeza) a un punto del mundo, girado `rumbo` grados en z desde su reposo (la
    persona mira a -y en reposo) y `cabeceo` grados de punta arriba."""
    b = arm.data.bones[hueso]
    giro = Matrix.Rotation(math.radians(rumbo), 3, "Z")
    if cabeceo:
        lateral = giro @ Vector((1, 0, 0))
        giro = Matrix.Rotation(math.radians(-cabeceo), 3, lateral) @ giro
    arm.pose.bones[hueso].matrix = Matrix.Translation(punto) @ (giro @ b.matrix_local.to_3x3()).to_4x4()


def postura(arm, f, cadera, rumbo, pies, cabeceos=(0, 0), girar_cadera=0):
    """Pose de las piernas en f. cadera: punto del hueso Cadera; pies: tobillos (L, R) en el mundo."""
    poner_hueso(arm, "Cadera", cadera, rumbo + girar_cadera)
    frente = Matrix.Rotation(math.radians(rumbo), 3, "Z") @ Vector((0, -1, 0))
    for suf, p, c in zip(("L", "R"), pies, cabeceos):
        poner_hueso(arm, f"IK.{suf}", p, rumbo, c)
        lado = Vector(arm["articulaciones"][suf]["cadera"]).x  # el polo, delante de la rodilla
        rodilla = (cadera + Matrix.Rotation(math.radians(rumbo), 3, "Z") @ Vector((lado, 0, 0)) + p) / 2
        poner_hueso(arm, f"Polo.{suf}", rodilla + frente * 0.6, rumbo)
    bpy.context.view_layer.update()
    for n in ("Cadera", "IK.L", "IK.R", "Polo.L", "Polo.R"):
        pb = arm.pose.bones[n]
        pb.keyframe_insert("location", frame=f)
        pb.keyframe_insert("rotation_quaternion", frame=f)


def parado(arm, f, punto, rumbo, alto_cadera=0.86):
    """De pie con los pies juntos (a la ancho de la cadera) bajo `punto` (x, y). Clave en f.
    Devuelve la cadera y los tobillos."""
    lateral = Matrix.Rotation(math.radians(rumbo), 3, "Z") @ Vector((1, 0, 0))
    j = arm["articulaciones"]
    pies = {}
    for s, signo in (("L", 1), ("R", -1)):
        pies[s] = Vector((*punto, 0)) + lateral * 0.11 * signo
        pies[s].z = j[s]["tobillo"][2]
    cadera = Vector((*punto, alto_cadera))
    postura(arm, f, cadera, rumbo, (pies["L"], pies["R"]))
    return cadera, pies


def caminar(arm, f0, inicio, rumbo, pasos, cuadros=15, alto_cadera=0.86):
    """Camina en línea recta desde `inicio` (punto del piso bajo la cadera) en la dirección `rumbo`.
    pasos: largo de cada paso (el primero lo da el pie izquierdo); después junta los pies con un paso
    corto. Devuelve el cuadro en que termina, la cadera y los tobillos."""
    giro = Matrix.Rotation(math.radians(rumbo), 3, "Z")
    frente, lateral = giro @ Vector((0, -1, 0)), giro @ Vector((1, 0, 0))
    j = arm["articulaciones"]
    tob = {s: Vector(j[s]["tobillo"]) for s in ("L", "R")}
    ancho = 0.11
    base = Vector((*inicio, 0))
    pie = {"L": base + lateral * ancho, "R": base - lateral * ancho}
    for s in pie:
        pie[s].z = tob[s].z
    f = f0
    avance = 0.0
    for i, largo in enumerate([*pasos, 0]):  # el último (0) lleva el pie de atrás junto al otro
        s = "L" if i % 2 == 0 else "R"
        otro = "R" if s == "L" else "L"
        avance += largo
        desde = pie[s].copy()
        hasta = base + frente * avance + (lateral if s == "L" else -lateral) * ancho
        hasta.z = tob[s].z
        for k in range(cuadros):
            u = k / cuadros
            e = u * u * (3 - 2 * u)
            p = desde.lerp(hasta, e)
            p.z += 0.07 * math.sin(math.pi * u)
            cabeceo = -12 * math.sin(math.pi * u) if u < 0.5 else 14 * math.sin(math.pi * u) * (1 - u) * 2
            pie_actual = {s: p, otro: pie[otro]}
            sep = (pie_actual["L"] - pie_actual["R"]).dot(frente)
            centro = (pie_actual["L"] + pie_actual["R"]) / 2
            cadera = Vector((centro.x, centro.y, alto_cadera - 0.06 * (sep / 0.6) ** 2))
            cadera += lateral * (0.012 if s == "R" else -0.012)  # se carga sobre el pie de apoyo
            cab = {s: cabeceo, otro: 0}
            postura(arm, f, cadera, rumbo, (pie_actual["L"], pie_actual["R"]), (cab["L"], cab["R"]))
            f += 1
        pie[s] = hasta
    centro = (pie["L"] + pie["R"]) / 2
    cadera = Vector((centro.x, centro.y, alto_cadera))
    postura(arm, f, cadera, rumbo, (pie["L"], pie["R"]))
    return f, cadera, pie


# --- la mano -----------------------------------------------------------------------------------

def manga(nombre, y0, y1, rx, rz, mat, arrugas=0.0, centro=(0, 0)):
    """Tubo abierto a lo largo de -y (del puño al codo), de sección elíptica, con arrugas."""
    bm = bmesh.new()
    n, filas = 28, 18
    anillos = []
    for i in range(filas + 1):
        y = y0 + (y1 - y0) * i / filas
        ensancha = 1 + 0.12 * i / filas
        fila = []
        for k in range(n):
            a = 2 * math.pi * k / n
            pliegue = 1 + arrugas * (math.sin(3 * a + 40 * y) * 0.6 + math.sin(5 * a - 23 * y) * 0.4)
            fila.append(bm.verts.new((centro[0] + rx * ensancha * pliegue * math.cos(a), y,
                                      centro[1] + rz * ensancha * pliegue * math.sin(a))))
        anillos.append(fila)
    for a, b in zip(anillos, anillos[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    malla = bpy.data.meshes.new(nombre)
    bm.to_mesh(malla)
    bm.free()
    o = bpy.data.objects.new(nombre, malla)
    bpy.context.collection.objects.link(o)
    o.modifiers.new("grosor", "SOLIDIFY").thickness = 0.003
    suavizar(o)
    o.data.materials.append(mat)
    return o


def piel():
    m = material("Piel", (0.5, 0.31, 0.22), 0.42, Subsurface_Weight=0.3, Subsurface_Scale=0.008)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Subsurface Radius"].default_value = (1.0, 0.35, 0.2)
    ruido = m.node_tree.nodes.new("ShaderNodeTexNoise")  # poros y arrugas finas
    ruido.inputs["Scale"].default_value = 2500
    bump = m.node_tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    m.node_tree.links.new(ruido.outputs["Fac"], bump.inputs["Height"])
    m.node_tree.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def mano():
    """Armature 'Mano' (antebrazo, palma, dedos) con la mano derecha, el puño de la camisa y la manga
    de la chaqueta. Su origen es la muñeca; los dedos apuntan a +y y la palma a -z."""
    o = cargar("Hand  - Realistic", multires=True)
    o.name = "mano"
    muneca = [v.co for v in o.data.vertices if -0.01 < v.co.z < 0.03]
    muneca = sum(muneca, Vector()) / len(muneca)
    arm = esqueleto("Mano", [("Antebrazo", (0, -0.35, 0), (0, 0, 0), None, False),
                             ("Palma", (0, 0, 0), (0, 0.10, 0), "Antebrazo", True),
                             ("Dedos", (0, 0.10, 0), (0, 0.19, 0), "Palma", True)])
    o.data.materials.append(piel())

    def pesos(co):
        p = GIRO_MANO @ (co - muneca)
        palma = suave(-0.015, 0.015, p.y)
        dedos = suave(0.10, 0.125, p.y)
        return {"Antebrazo": 1 - palma, "Palma": palma * (1 - dedos), "Dedos": palma * dedos}
    atar(o, arm, pesos)
    o.matrix_parent_inverse = Matrix()
    o.matrix_basis = GIRO_MANO.to_4x4() @ Matrix.Translation(-muneca)
    suavizar(o, 1)
    ancho = [GIRO_MANO @ (v.co - muneca) for v in o.data.vertices if v.co.z > 0.05]
    cx = sum(p.x for p in ancho) / len(ancho)
    cz = sum(p.z for p in ancho) / len(ancho)
    camisa = manga("puño camisa", -0.025, -0.09, 0.040, 0.033, tela("Camisa", (0.75, 0.75, 0.72), 0.7, 1500, 0.05), centro=(cx, cz))
    chaqueta = manga("manga chaqueta", -0.05, -0.75, 0.050, 0.043, tela("Chaqueta", (0.035, 0.045, 0.08), 0.75, 700),
                     arrugas=0.05, centro=(cx, cz))
    for t in (camisa, chaqueta):
        atar(t, arm, lambda p: {"Antebrazo": 1.0})
    return arm


def ubicar_mano(arm, f, muneca, dedos, palma, doblar=0, cerrar=0):
    """Pone la mano en f: la muñeca en un punto del mundo, el antebrazo apuntando a `dedos` (con la
    palma hacia `palma`), la muñeca doblada `doblar` grados (+: el dorso sube) y los dedos cerrados
    `cerrar` grados. Clave en f."""
    y = Vector(dedos).normalized()
    z = -Vector(palma)
    z = (z - y * z.dot(y)).normalized()
    x = y.cross(z)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = muneca
    arm.rotation_mode = "XYZ"
    previo = arm.rotation_euler.copy()
    arm.location = muneca
    arm.rotation_euler = m.to_euler("XYZ", previo)
    arm.pose.bones["Palma"].rotation_quaternion = Matrix.Rotation(math.radians(doblar), 4, "X").to_quaternion()
    arm.pose.bones["Dedos"].rotation_quaternion = Matrix.Rotation(math.radians(-cerrar), 4, "X").to_quaternion()
    arm.keyframe_insert("location", frame=f)
    arm.keyframe_insert("rotation_euler", frame=f)
    for n in ("Palma", "Dedos"):
        arm.pose.bones[n].keyframe_insert("rotation_quaternion", frame=f)
