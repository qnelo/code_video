"""Banda sonora de "Las gatas y el dragón", compuesta por código.

Toma los tiempos de escena.py (sin Blender), escribe la partitura como eventos MIDI y la toca con
libfluidsynth y el banco GeneralUser GS. La música subraya la acción en el cuadro en que ocurre: los
golpes en la puerta, el portazo, el susto, el salto, los zarpazos, el estornudo y el clic.

    python3 musica.py                      # -> render/musica.wav (80 s, 48 kHz, estéreo)
    ./unir.sh                              # la mezcla en render/video.mp4
"""
import ast
import ctypes
import os

import numpy as np
from scipy.io import wavfile

AQUI = os.path.dirname(os.path.abspath(__file__))
SF2 = os.path.join(AQUI, "recursos", "musica", "GeneralUser-GS.sf2")
SALIDA = os.path.join(AQUI, "render", "musica.wav")
TASA = 48000


def constantes(*nombres):
    """Las constantes de módulo de escena.py, leídas sin importarlo (necesita bpy)."""
    valores = {}
    for nodo in ast.parse(open(os.path.join(AQUI, "escena.py")).read()).body:
        if not isinstance(nodo, ast.Assign):
            continue
        for destino in nodo.targets:
            pares = zip(destino.elts, nodo.value.elts) if isinstance(destino, ast.Tuple) else [(destino, nodo.value)]
            for d, v in pares:
                if isinstance(d, ast.Name) and d.id in nombres:
                    valores[d.id] = ast.literal_eval(v)
    return valores


E = constantes("FPS", "SEGUNDOS", "ESCENAS", "PORTAZO", "SUSTO", "CIERRE", "LLEGA", "CARICIA")


def s(f):
    """Segundo del video en que se ve el cuadro f (el cuadro 1 es el segundo 0)."""
    return (f - 1) / E["FPS"]


# --- notación -----------------------------------------------------------------------------------

def tono(n):
    """"C4" -> 60, "Bb3" -> 58, "F#5" -> 78. Un entero pasa tal cual."""
    if isinstance(n, int):
        return n
    alteracion = n[1:].count("#") - n[1:].count("b")
    return 12 * (int(n[1:].strip("#b")) + 1) + "C D EF G A B".index(n[0]) + alteracion


assert (tono("C4"), tono("Bb3"), tono("F#5"), tono("A0")) == (60, 58, 78, 21)

FA_MAYOR = {5, 7, 9, 10, 0, 2, 4}  # también re menor natural
RE_ARMONICA = {2, 4, 5, 7, 9, 10, 1}


def escala(a, b, grados=FA_MAYOR):
    a, b = tono(a), tono(b)
    paso = 1 if b >= a else -1
    return [k for k in range(a, b + paso, paso) if k % 12 in grados]


EVENTOS = []  # (segundo, orden, acción, argumentos); a igual tiempo, lo de orden 0 va primero


def ev(t, orden, accion, *args):
    assert 0 <= t <= E["SEGUNDOS"] + 5, (t, accion, args)
    EVENTOS.append((t, orden, accion, args))


def cc(t, c, numero, valor):
    ev(t, 0, "cc", c, numero, max(0, min(127, int(valor))))


SONANDO = {}  # (canal, tono): (inicio, índice del noteoff) de la última nota


def nota(t, c, n, dur, vel=80):
    k = tono(n)
    previa = SONANDO.get((c, k))
    if previa and previa[0] <= t < EVENTOS[previa[1]][0]:  # si no, su noteoff apagaría a esta
        EVENTOS[previa[1]] = (t,) + EVENTOS[previa[1]][1:]
    ev(t, 1, "on", c, k, max(1, min(127, int(vel))))
    SONANDO[(c, k)] = (t, len(EVENTOS))
    ev(t + dur, 0, "off", c, k)


def acorde(t, c, notas, dur, vel=80):
    for n in notas.split("+"):
        nota(t, c, n, dur, vel)


def frase(t0, unidad, c, texto, vel=80, ligado=0.95):
    """Notas separadas por espacios: "A4/2" dura 2 unidades (1 si no se indica), "-" es silencio,
    "F3+A3" es un acorde y "|" es solo una barra de compás. Devuelve el segundo en que termina."""
    t = t0
    for token in texto.split():
        if token == "|":
            continue
        nombre, _, dur = token.partition("/")
        d = float(dur or 1) * unidad
        if nombre != "-":
            acorde(t, c, nombre, d * ligado, vel)
        t += d
    return t


def corrida(t0, t1, c, notas, vel, dur=0.12):
    """Notas repartidas parejo entre t0 y t1: la primera cae en t0 y la última en t1."""
    paso = (t1 - t0) / max(1, len(notas) - 1)
    for i, n in enumerate(notas):
        nota(t0 + i * paso, c, n, dur, vel)


def redoble(t0, t1, c, n, v0, v1, paso=0.055):
    """Redoble (timbal, platillo, caja) que va de la intensidad v0 a v1."""
    k = max(1, int((t1 - t0) / paso))
    for i in range(k + 1):
        nota(t0 + i * paso, c, n, paso * 0.9, v0 + (v1 - v0) * i / k + (3 if i % 2 else -3))


def rampa(t0, t1, c, v0, v1, numero=11, paso=0.02):
    """Crescendo o diminuendo con el control de expresión (u otro control)."""
    k = max(1, int((t1 - t0) / paso))
    for i in range(k + 1):
        cc(t0 + (t1 - t0) * i / k, c, numero, v0 + (v1 - v0) * i / k)


def glissando(t0, t1, c, s0, s1, paso=0.01):
    """Desliza la altura de s0 a s1 semitonos (sensibilidad de la rueda: 12 semitonos)."""
    k = max(1, int((t1 - t0) / paso))
    for i in range(k + 1):
        st = s0 + (s1 - s0) * i / k
        ev(t0 + (t1 - t0) * i / k, 0, "bend", c, max(0, min(16383, round(8192 + st / 12 * 8191))))


def pedal(t, c, abajo):
    cc(t + (0.005 if abajo else 0), c, 64, 127 if abajo else 0)


def programa(t, c, numero, banco=0):
    ev(t, 0, "prog", c, banco, numero)


# --- la orquesta ----------------------------------------------------------------------------------

CEL, ARPA, CUERDAS, ARCOS, PIZZ, TREM, TIMP, CORNO, TUBA, BAT, TROMB, FAG, CLAR, FLAU, XIL, GOLPE = range(16)
ORQUESTA = {  # canal: (programa GM, volumen, paneo, reverberación)
    CEL: (8, 100, 84, 90), ARPA: (46, 108, 38, 80), CUERDAS: (49, 92, 62, 100), ARCOS: (48, 100, 50, 80),
    PIZZ: (45, 104, 44, 70), TREM: (44, 92, 70, 85), TIMP: (47, 112, 74, 70), CORNO: (60, 98, 80, 90),
    TUBA: (58, 104, 84, 70), BAT: (0, 92, 64, 70), TROMB: (57, 96, 72, 75), FAG: (70, 106, 66, 65),
    CLAR: (71, 100, 56, 80), FLAU: (73, 98, 48, 80), XIL: (13, 92, 92, 65), GOLPE: (55, 92, 64, 80),
}
CRASH, CRASH2, CAJA, BOMBO, CHINO, MADERA, MADERA_GRAVE = 49, 57, 38, 35, 52, 76, 77
CORCHEA = 1.75 / 6  # la canción de cuna va en 6/8, un compás cada 1,75 s


def preparar():
    for c, (prog, vol, pan, rev) in ORQUESTA.items():
        programa(0, c, prog, 128 if c == BAT else 0)
        for numero, valor in ((7, vol), (10, pan), (91, rev), (93, 0), (11, 127)):
            cc(0, c, numero, valor)
        ev(0, 0, "sens", c, 12)


def cuna(t0, c_melodia, vel, octava=0, compas4="G4/6", final="C2 G2 C3 E3 G3 C4", arpa=60, pad=55):
    """La canción de cuna (4 compases de 6/8): melodía, arpegios de arpa y cuerdas F | C/E | Dm | C."""
    sube = lambda texto: " ".join(  # noqa: E731
        f"{n[0]}{n[1:-1]}{int(n[-1]) + octava}/{d}" if d else f"{n[0]}{n[1:-1]}{int(n[-1]) + octava}"
        for n, _, d in (t.partition("/") for t in texto.split()))
    frase(t0, CORCHEA, c_melodia, sube(f"A4/2 C5 F5/3 E5/2 D5 C5/3 D5/2 C5 Bb4/2 A4 {compas4}"), vel)
    for i, notas in enumerate(["F2 C3 A3 C4 A3 C3", "E2 C3 G3 C4 G3 C3", "D2 A2 F3 A3 F3 A2"]):
        pedal(t0 + i * 1.75, ARPA, False)
        pedal(t0 + i * 1.75, ARPA, True)
        frase(t0 + i * 1.75, CORCHEA, ARPA, notas, arpa, 0.9)
    pedal(t0 + 5.25, ARPA, False)
    pedal(t0 + 5.25, ARPA, True)
    corrida(t0 + 5.25, t0 + 5.5, ARPA, final.split(), arpa - 5, 1.2)
    pedal(t0 + 7.0, ARPA, False)
    bajos = ["F3+A3+C4", "E3+G3+C4", "D3+F3+A3", final.split()[0][0] + "3+E3+G3"]
    for i, b in enumerate(bajos):
        acorde(t0 + i * 1.75, CUERDAS, b, 1.72, pad)


# --- las escenas ----------------------------------------------------------------------------------

def siesta():
    """1: canción de cuna; al cortar a la puerta, dos golpes, el portazo, el resplandor y el susto."""
    rampa(0, 1.2, CUERDAS, 30, 90)
    cuna(0, CEL, 72)
    rampa(6.5, 7.0, CUERDAS, 90, 0)
    cc(7.05, CUERDAS, 11, 127)

    acorde(7.0, TREM, "D2+A2", 0.95, 45)  # algo anda mal
    for f in (221, 227):  # los dos golpes (portazo() en escena.py)
        nota(s(f), TIMP, "D2", 0.4, 115)
        nota(s(f), BAT, BOMBO, 0.3, 105)

    tp = s(E["PORTAZO"])
    acorde(tp, GOLPE, "D3+F3+A3+D4", 0.6, 122)
    nota(tp, TIMP, "D2", 1.0, 127)
    for k, v in ((CRASH, 122), (CRASH2, 105), (BOMBO, 127)):
        nota(tp, BAT, k, 1.5, v)
    acorde(tp, TUBA, "D2", 0.7, 112)
    acorde(tp, TROMB, "D3+A3", 0.7, 105)
    acorde(tp, CORNO, "D4+F4", 0.7, 96)

    # Resplandor y sombra: trémolo grave y el motivo del dragón en la tuba.
    acorde(8.1, TREM, "D3+F3+A3", 3.3, 75)
    rampa(8.1, 9.6, TREM, 40, 105)
    rampa(9.6, 11.3, TREM, 105, 35)  # se apaga antes del susto para que el golpe se note
    frase(8.8, 0.4, TUBA, "D2 A2 Bb2/2 A2/2", 100)
    frase(8.8, 0.4, FAG, "D3 A3 Bb3/2 A3/2", 70)
    redoble(10.5, s(E["SUSTO"]) - 0.3, BAT, CRASH, 15, 55, 0.05)

    ts = s(E["SUSTO"])  # levantan la cabeza de golpe
    corrida(ts - 0.24, ts - 0.02, XIL, escala("A5", "A6", RE_ARMONICA), 80, 0.1)
    acorde(ts, GOLPE, "A3+C#4+E4", 0.3, 112)
    nota(ts, BAT, BOMBO, 0.3, 110)
    acorde(ts, ARCOS, "A4+C#5+E5+G5", 0.25, 122)
    acorde(ts, PIZZ, "A2+E3+A3", 0.3, 120)
    nota(ts, BAT, CAJA, 0.2, 110)
    nota(ts, BAT, CRASH2, 1.0, 95)
    nota(ts, TIMP, "A2", 0.5, 118)
    cc(ts, TREM, 11, 60)
    frase(ts + 0.1, 0.4, TREM, "A3+C#4 Bb3+D4 B3+D#4 C4+E4 C#4+F4 D4+F#4", 85, 1.0)
    rampa(ts + 0.1, 14.0, TREM, 60, 127)
    nota(ts + 0.1, FAG, "A2", 2.4, 75)
    redoble(12.4, 13.97, TIMP, "A2", 30, 112)


def huida():
    """2: entra el hocico (motivo del dragón), el ojo busca, ellas saltan, corren, patinan y se
    esconden; la cabeza olfatea el sofá."""
    t0 = s(421)
    acorde(t0, GOLPE, "D2+D3", 0.5, 100)
    nota(t0, TIMP, "D2", 0.8, 120)
    nota(t0, BAT, BOMBO, 0.5, 110)
    frase(t0 + 0.1, 0.38, TUBA, "D2 A2 Bb2/2 A2/2", 110)
    frase(t0 + 0.1, 0.38, TROMB, "D3 A3 Bb3/2 A3/2", 85)
    acorde(t0, TREM, "D3+A3+Eb4", 3.5, 62)
    for t in (14.85, 15.6, 16.35, 17.1):  # latido
        nota(t, TIMP, "D2", 0.3, 72)
        nota(t + 0.2, TIMP, "D2", 0.3, 55)
    nota(s(481), TREM, "A5", 1.5, 55)  # 2B: el ojo amarillo
    for f in (495, 510):  # mira a un lado y al otro
        acorde(s(f), PIZZ, "D3+D4", 0.2, 75)

    corrida(s(526), s(526) + 0.25, XIL, ["D5", "F5", "A5", "D6"], 95)  # saltan del sofá
    corrida(s(530), s(530) + 0.25, PIZZ, ["A3", "D4", "F4", "A4"], 85)
    t, fin = s(542), s(612)  # la carrera, en corcheas a 160
    figura = "D5 E5 F5 E5 D5 C#5 D5 A4 Bb4 A4 G4 A4".split()
    i = 0
    while t < fin - 0.05:
        nota(t, PIZZ, figura[i % 12], 0.15, 92 if i % 2 == 0 else 72)
        nota(t, XIL, tono(figura[i % 12]) + 12, 0.1, 60)
        if i % 2 == 0:
            nota(t, ARCOS, "D3" if i % 4 == 0 else "A2", 0.14, 92)
        else:
            nota(t, BAT, CAJA, 0.1, 45)
        t += 0.1875
        i += 1
    nota(s(578), FLAU, "C6", 0.66, 92)  # patinan
    glissando(s(578), s(598), FLAU, 0, -12)
    glissando(s(600), s(601), FLAU, 0, 0)
    acorde(s(612), PIZZ, "D4+A4", 0.25, 100)  # adentro del baño
    nota(s(612), XIL, "D6", 0.2, 90)
    nota(s(612), BAT, MADERA, 0.2, 100)
    for f in (620, 636):  # olfatea el sofá
        nota(s(f), FAG, "D3", 0.09, 98)
        nota(s(f) + 0.14, FAG, "D3", 0.09, 85)
        nota(s(f), TUBA, "D2", 0.45, 60)


def animo():
    """3: el baño en penumbra, el cabezazo (vuelve la cuna), el ojo decidido y las colas en alto."""
    rampa(21.6, 22.6, CUERDAS, 0, 70)
    acorde(21.6, CUERDAS, "D3+F3+A3", 5.0, 52)
    cc(26.62, CUERDAS, 11, 70)
    for t in np.arange(22.4, 26.4, 1.0):  # latido
        nota(t, TIMP, "D2", 0.3, 55)
        nota(t + 0.22, TIMP, "D2", 0.3, 40)
    frase(23.0, 0.4, CLAR, "A4/2 G4 F4 E4/3 D4/2", 66)
    nota(s(772), ARPA, "A5", 1.0, 58)  # se miran

    tc = s(800)  # el cabezazo: la cuna en la celesta, sobre fa mayor
    acorde(tc, CUERDAS, "F3+A3+C4+F4", 2.0, 66)
    rampa(tc, tc + 1.0, CUERDAS, 70, 95)
    frase(tc, CORCHEA, CEL, "A4/2 C5 F5/3", 72)

    td = s(861)  # el único ojo se entrecierra, decidido
    acorde(s(850), CUERDAS, "Bb2+D3+F3+Bb3", 1.9, 70)
    frase(td, CORCHEA, CORNO, "C4 F4 A4/4", 92)
    redoble(td + 0.2, 31.97, BAT, CAJA, 18, 90)
    acorde(s(918), ARCOS, "C3+G3+C4+E4", 0.7, 88)  # se paran
    acorde(s(918), CORNO, "G3+C4", 0.7, 85)
    tcola = s(940)  # colas en alto
    corrida(tcola, tcola + 0.35, ARPA, escala("C4", "C6"), 85, 0.3)
    redoble(tcola, 31.97, TIMP, "C2", 40, 118)


def pelea():
    """4: galope heroico; el salto, los zarpazos, el parpadeo, el estornudo y la marcha que lo echa."""
    t0 = s(961)
    acorde(t0, GOLPE, "D3+A3+D4", 0.4, 112)
    nota(t0, BAT, CRASH, 1.2, 112)
    nota(t0, TIMP, "D2", 0.6, 122)
    negra = 0.4  # 150 por minuto

    def galope(desde, hasta, bajos, vel):
        t, i = desde, 0
        while t < hasta - 0.05:
            b = bajos[i % len(bajos)]
            for dt, v in ((0, vel), (0.2, vel - 18), (0.3, vel - 12)):
                nota(t + dt, ARCOS, b, 0.09, v)
            t += negra
            i += 1

    galope(t0, s(1030), ["D3", "D3", "Bb2", "Bb2", "C3", "C3"], 96)  # calla en el salto
    galope(s(1043) + 0.4, s(1066), ["D3", "D3"], 80)
    frase(t0, negra, CORNO, "D4/0.5 F4/0.5 A4/1.5 G4/0.5 F4 E4", 100)
    frase(t0, negra, TROMB, "D3/0.5 F3/0.5 A3/1.5 G3/0.5 F3 E3", 78)
    for k, t in enumerate(np.arange(t0, s(1030), negra)):
        nota(t, TIMP, "D2" if k % 2 == 0 else "A2", 0.3, 95)
        if k % 2:
            nota(t, BAT, CAJA, 0.1, 70)

    corrida(s(1030), s(1042), ARPA, escala("D4", "D6"), 88, 0.2)  # Negra salta al hocico
    corrida(s(1030), s(1042), XIL, escala("D5", "D7"), 75, 0.1)
    tc = s(1043)  # cae encima
    acorde(tc, GOLPE, "D3+F3+A3", 0.5, 118)
    acorde(tc, TROMB, "D3+F3+A3", 0.3, 115)
    nota(tc, BAT, CRASH, 1.2, 118)
    nota(tc, TIMP, "D2", 0.5, 125)

    for k, t in enumerate(np.arange(s(1066), s(1111), 0.2)):  # 4C: pulso de pizzicato
        nota(t, PIZZ, "D3" if k % 2 == 0 else "A3", 0.15, 62)
    for i, f in enumerate((1072, 1084, 1096)):  # zarpazos, y el dragón se encoge cada vez
        t = s(f)
        corrida(t - 0.09, t, ARCOS, ["A5", "C6", "E6"], 112, 0.08)
        nota(t, BAT, CAJA, 0.1, 105)
        nota(s(f + 5), TROMB, tono("Bb2") + i, 0.18, 108)
        nota(s(f + 5), FAG, tono("Bb2") + i, 0.18, 90)

    acorde(s(1111), TREM, "D2+A2", 2.0, 50)  # 4D: el ojo
    for t in (37.0, 37.8, 38.6):
        nota(t, TIMP, "D2", 0.3, 60)
    for f in (1122, 1150):  # parpadea
        nota(s(f), XIL, "E6", 0.1, 72)
        nota(s(f) + 0.12, PIZZ, "B4", 0.1, 70)
    acorde(s(1140), ARCOS, "D4+Eb4+A4", 0.3, 115)  # Café le bufa
    nota(s(1140), BAT, CHINO, 0.4, 85)

    # 4E. El estornudo: "ah..." (1175-1198), "ah..." (1204-1226), un silencio y "¡chú!" (1233).
    corrida(s(1175), s(1198), CLAR, escala("A4", "D5", set(range(12))), 85, 0.16)
    acorde(s(1175), TREM, "A3+D4", s(1226) - s(1175), 80)
    rampa(s(1175), s(1198), TREM, 40, 100)
    redoble(s(1180), s(1198), BAT, CRASH, 15, 60, 0.05)
    corrida(s(1204), s(1226), CLAR, escala("D5", "A5", set(range(12))), 100, 0.12)
    corrida(s(1204), s(1226), FLAU, escala("D6", "A6", set(range(12))), 80, 0.12)
    acorde(s(1204), TREM, "C#4+E4+A4", s(1226) - s(1204), 90)
    rampa(s(1204), s(1226), TREM, 60, 127)
    redoble(s(1204), s(1226), TIMP, "A2", 30, 112)
    redoble(s(1210), s(1226), BAT, CRASH, 20, 85, 0.05)
    tch = s(1233)
    acorde(tch, GOLPE, "D3+F3+A3+D4", 0.7, 127)
    for k, v in ((CRASH, 127), (CRASH2, 120), (BOMBO, 127)):
        nota(tch, BAT, k, 1.5, v)
    nota(tch, TIMP, "D2", 1.0, 127)
    nota(tch, TUBA, "D2", 0.6, 112)
    nota(tch, TROMB, "F3", 0.95, 115)  # "uaaa" del trombón, cómico
    glissando(tch + 0.12, tch + 0.9, TROMB, 0, -7)
    glissando(tch + 1.0, tch + 1.01, TROMB, 0, 0)
    corrida(tch + 0.05, s(1250), XIL, escala("D7", "D5"), 92, 0.1)  # Negra sale volando y gira
    nota(s(1262), PIZZ, "D3", 0.2, 112)  # aterriza
    nota(s(1262), BAT, MADERA_GRAVE, 0.2, 105)
    frase(s(1266), 0.2, FAG, "D3 C#3 D3 C#3", 70, 1.0)  # el dragón, aturdido

    th = s(1298)  # 4F: le bufan con la cola erizada
    acorde(th, ARCOS, "D4+Eb4+Ab4", 0.35, 122)
    nota(th, BAT, CHINO, 0.5, 100)
    nota(th, BAT, CAJA, 0.1, 92)
    for f in (1302, 1318):
        nota(s(f), XIL, "E6", 0.1, 60)
    acorde(43.5, TREM, "D3+A3", 3.15, 70)
    rampa(43.5, 46.6, TREM, 50, 105)
    for k, t in enumerate(np.arange(44.0, 46.6, negra)):
        nota(t, TIMP, "D2", 0.3, 50 + 6 * k)
    frase(44.4, negra, CORNO, "A3 D4/2", 88)
    frase(45.6, negra, CORNO, "C4 F4/2", 95)

    t, fin = s(1401), s(1501)  # 4G: lo arrean hasta la puerta, en marcha y en fa mayor
    pulso = (fin - t) / 8
    frase(t, pulso, CORNO, "A4 C5 F5/2 E5 D5 C5/2", 100)
    frase(t, pulso, ARCOS, "A4 C5 F5/2 E5 D5 C5/2", 88)
    frase(t, pulso, TUBA, "F2 C3 F2 C3 C2 G2 C2 G2", 96, 0.7)
    for k in range(8):
        nota(t + k * pulso, BAT, CAJA, 0.1, 85)
        nota(t + (k + 0.5) * pulso, BAT, CAJA, 0.1, 60)
        nota(t + (k + 0.75) * pulso, BAT, CAJA, 0.1, 62)
        if k % 2 == 0:
            nota(t + k * pulso, TIMP, "F2" if k < 4 else "C2", 0.3, 100)


def la_puerta():
    """5: la cabeza se va, ellas empujan la puerta paso a paso hasta el clic, y jadean aliviadas."""
    t0 = s(1501)
    nota(t0, BAT, CRASH, 1.0, 90)
    nota(t0, TIMP, "C2", 0.4, 105)
    acorde(t0, CORNO, "C4+E4+G4", 0.4, 95)
    frase(t0 + 0.3, 0.3, TUBA, "A2 Bb2 A2 D2/3", 90)  # el motivo del dragón, al revés y alejándose
    frase(t0 + 0.3, 0.3, FAG, "A3 Bb3 A3 D3/3", 62)
    rampa(t0 + 0.3, t0 + 2.1, TUBA, 127, 50)
    cc(t0 + 2.3, TUBA, 11, 127)
    corrida(s(1522), s(1548), PIZZ, ["F4", "G4", "A4", "Bb4", "C5", "D5"], 72)  # corren a la puerta

    c0, c1 = s(E["CIERRE"][0]), s(E["CIERRE"][1])  # la empujan: un paso por empujón
    paso = (c1 - c0) / 8
    for i, n in enumerate(["C3", "D3", "E3", "F3", "G3", "A3", "Bb3", "B3"]):
        nota(c0 + i * paso, ARCOS, n, paso * 0.6, 76 + 3 * i)
        nota(c0 + i * paso, FAG, n, paso * 0.6, 62 + 3 * i)
        if i % 2 == 0:
            nota(c0 + i * paso, TIMP, "C2" if i < 6 else "G2", 0.3, 76 + 5 * i)
    nota(c1, BAT, MADERA, 0.2, 127)  # clic
    nota(c1, BAT, 75, 0.2, 120)  # claves
    nota(c1, XIL, "C7", 0.2, 115)
    acorde(c1, PIZZ, "F3+C4+A4", 0.3, 115)
    acorde(c1 + 0.03, CUERDAS, "F2+C3+F3+A3+C4", 57.9 - c1, 75)  # alivio
    rampa(c1 + 0.03, c1 + 0.8, CUERDAS, 50, 100)
    rampa(57.2, 57.95, CUERDAS, 100, 0)
    cc(58.0, CUERDAS, 11, 127)
    acorde(c1 + 0.1, CORNO, "F3+A3", 1.4, 70)

    for k, t in enumerate(np.arange(s(1661) + 0.2, 57.8, 0.25)):  # 5C: jadean
        nota(t, PIZZ, "C5" if k % 2 == 0 else "A4", 0.12, 52)
    frase(56.0, 0.35, FLAU, "A5 C6 F6/2", 72)


def espera():
    """6: la cuna en la caja de música, con un tic-tac; anochece y cierra en la menor."""
    t0 = s(1741)
    programa(t0 - 0.1, CEL, 10)
    rampa(t0, t0 + 0.6, CUERDAS, 20, 75)
    cuna(t0, CEL, 76, octava=1, compas4="G4/6", final="A2 E3 A3 C4 E4 A4", arpa=48, pad=50)
    rampa(64.2, 64.95, CUERDAS, 75, 0)
    cc(65.0, CUERDAS, 11, 127)
    for k in range(8):  # tic-tac
        nota(t0 + k * 0.875, BAT, MADERA if k % 2 == 0 else MADERA_GRAVE, 0.1, 52)


def regreso():
    """7: llaves, la puerta se abre y la cuna vuelve en las cuerdas; se corta en seco cuando la mano
    toca la quemadura ("uh-oh" del fagot) y las gatas ponen cara de inocentes."""
    programa(64.95, CEL, 8)
    programa(64.95, XIL, 9)  # glockenspiel: las llaves
    nota(s(1958), PIZZ, "A4", 0.15, 60)  # paran las orejas
    for k, t in enumerate(np.arange(s(1962), s(1980), 0.045)):
        nota(t, XIL, "A6" if k % 2 == 0 else "C7", 0.04, 48 + (k * 7) % 20)
    for f in (1965, 1974):  # la manilla baja dos veces
        nota(s(f), BAT, MADERA_GRAVE, 0.1, 75)

    ta = s(E["LLEGA"])  # la puerta se abre
    corrida(ta, s(2006), ARPA, escala("F3", "F6"), 78, 0.4)
    t1 = s(2006)  # entra la cuna, ahora en las cuerdas, el clarinete y el arpa
    rampa(ta, t1 + 0.6, CUERDAS, 0, 90)
    frase(t1, CORCHEA, ARCOS, "A4/2 C5 F5/3 E5/2 D5 C5/3 D5/2 C5 Bb4/2 A4 G4/3", 84, 0.98)
    frase(t1, CORCHEA, CLAR, "A3/2 C4 F4/3 E4/2 D4 C4/3 D4/2 C4 Bb3/2 A3 G3/3", 60, 0.98)
    for i, notas in enumerate(["F2 C3 A3 C4 A3 C3", "E2 C3 G3 C4 G3 C3", "D2 A2 F3 A3 F3 A2"]):
        pedal(t1 + i * 1.75, ARPA, False)
        pedal(t1 + i * 1.75, ARPA, True)
        frase(t1 + i * 1.75, CORCHEA, ARPA, notas, 62, 0.9)
    tq = s(2188)  # la mano se detiene sobre la quemadura
    pedal(tq, ARPA, False)
    for i, b in enumerate(["F3+A3+C4", "E3+G3+C4", "D3+F3+A3", "C3+E3+G3"]):
        acorde(t1 + i * 1.75, CUERDAS, b, min(1.72, tq - (t1 + i * 1.75)), 62)
    nota(s(2023), CEL, "F6", 0.6, 55)  # se enciende la lámpara
    nota(s(2023) + 0.06, CEL, "A6", 0.6, 50)
    nota(s(2023) + 0.12, CEL, "C7", 0.6, 45)

    frase(tq + 0.05, 0.22, FAG, "G3 E3/1.6", 92)  # uh-oh
    nota(s(2204), PIZZ, "Eb3", 0.2, 72)  # los dedos se encogen
    cc(tq, CUERDAS, 11, 127)

    acorde(s(2211), PIZZ, "F4+C5", 0.2, 52)  # 7E: sentaditas, inocentes
    nota(s(2222), FLAU, "C6", 0.28, 66)  # Negra ladea la cabeza
    glissando(s(2222) + 0.05, s(2222) + 0.25, FLAU, 0, 2)
    glissando(s(2222) + 0.3, s(2222) + 0.31, FLAU, 0, 0)
    nota(s(2226), CEL, "A5", 0.4, 58)  # parpadeo lento: cierran
    nota(s(2240), CEL, "F6", 0.6, 58)  # y abren


def creditos():
    """8: la frase final de la cuna y el acorde de fa que se apaga."""
    t0 = s(E["ESCENAS"][8][0])
    frase(t0, CORCHEA, CEL, "C5 F5 A5 G5/2 E5 F5/6", 72)
    frase(t0, CORCHEA, CLAR, "C4 F4 A4 G4/2 E4 F4/6", 50)
    pedal(t0, ARPA, True)
    frase(t0, CORCHEA, ARPA, "F2 C3 A3 C2 G2 E3", 58, 0.9)
    pedal(t0 + 1.75, ARPA, False)
    pedal(t0 + 1.75, ARPA, True)
    corrida(t0 + 1.75, t0 + 2.3, ARPA, "F2 C3 F3 A3 C4 F4 A4 C5".split(), 58, 3.0)
    rampa(t0, t0 + 0.5, CUERDAS, 40, 80)
    acorde(t0, CUERDAS, "F3+A3+C4", 0.875, 55)
    acorde(t0 + 0.875, CUERDAS, "E3+G3+Bb3+C4", 0.875, 55)
    acorde(t0 + 1.75, CUERDAS, "F2+C3+F3+A3", E["SEGUNDOS"] - t0 - 1.75, 58)
    nota(t0 + 2.6, CEL, "C7", 1.0, 40)


# --- tocar y mezclar ------------------------------------------------------------------------------

def tocar():
    fs = ctypes.CDLL("libfluidsynth.so.3")
    p = ctypes.c_void_p
    fs.new_fluid_settings.restype = p
    fs.new_fluid_synth.restype = p
    fs.new_fluid_synth.argtypes = [p]
    fs.fluid_settings_setnum.argtypes = [p, ctypes.c_char_p, ctypes.c_double]
    fs.fluid_settings_setint.argtypes = [p, ctypes.c_char_p, ctypes.c_int]
    fs.fluid_synth_sfload.argtypes = [p, ctypes.c_char_p, ctypes.c_int]
    fs.fluid_synth_write_float.argtypes = [p, ctypes.c_int, p, ctypes.c_int, ctypes.c_int, p, ctypes.c_int,
                                           ctypes.c_int]
    for nombre, n in (("noteon", 3), ("noteoff", 2), ("cc", 3), ("pitch_bend", 2), ("pitch_wheel_sens", 2),
                      ("program_select", 4)):
        getattr(fs, f"fluid_synth_{nombre}").argtypes = [p] + [ctypes.c_int] * n

    ajustes = fs.new_fluid_settings()
    for clave, valor in (("synth.sample-rate", TASA), ("synth.gain", 0.5), ("synth.reverb.room-size", 0.62),
                         ("synth.reverb.damp", 0.35), ("synth.reverb.width", 0.9), ("synth.reverb.level", 0.8)):
        fs.fluid_settings_setnum(ajustes, clave.encode(), valor)
    fs.fluid_settings_setint(ajustes, b"synth.chorus.active", 0)
    fs.fluid_settings_setint(ajustes, b"synth.polyphony", 512)
    synth = fs.new_fluid_synth(ajustes)
    banco = fs.fluid_synth_sfload(synth, SF2.encode(), 1)
    assert banco >= 0, f"no pude cargar {SF2}"

    total = int(E["SEGUNDOS"] * TASA)
    izq, der = np.zeros(total, np.float32), np.zeros(total, np.float32)
    pos = 0

    def escribir(hasta):
        nonlocal pos
        if hasta > pos:
            fs.fluid_synth_write_float(synth, hasta - pos, izq.ctypes.data + 4 * pos, 0, 1,
                                       der.ctypes.data + 4 * pos, 0, 1)
            pos = hasta

    acciones = {
        "on": fs.fluid_synth_noteon, "off": fs.fluid_synth_noteoff, "cc": fs.fluid_synth_cc,
        "bend": fs.fluid_synth_pitch_bend, "sens": fs.fluid_synth_pitch_wheel_sens,
        "prog": lambda sy, c, b, n: fs.fluid_synth_program_select(sy, c, banco, b, n),
    }
    for t, _, accion, args in sorted(EVENTOS, key=lambda e: e[:2]):
        escribir(min(total, int(round(t * TASA))))
        if pos < total:
            acciones[accion](synth, *args)
    escribir(total)
    return np.stack([izq, der], axis=1)


def mezclar(audio):
    """Normaliza el pico a -1 dBFS y apaga el final."""
    audio = audio / np.abs(audio).max() * 0.89
    n = len(audio)
    fin = int((E["SEGUNDOS"] - 1.4) * TASA)
    audio[fin:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n - fin)))[:, None]
    audio[:240] *= np.linspace(0, 1, 240)[:, None]
    return audio


if __name__ == "__main__":
    preparar()
    for parte in (siesta, huida, animo, pelea, la_puerta, espera, regreso, creditos):
        parte()
    audio = mezclar(tocar())
    assert np.isfinite(audio).all()
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    wavfile.write(SALIDA, TASA, (audio * 32767).astype(np.int16))
    rms = [float(np.sqrt((audio[int(i * TASA):int((i + 1) * TASA)] ** 2).mean())) for i in range(E["SEGUNDOS"])]
    print(f"{SALIDA}: {len(EVENTOS)} eventos, {len(audio) / TASA:.1f} s")
    print("dBFS por segundo:", " ".join(f"{20 * np.log10(r + 1e-9):.0f}" for r in rms))
