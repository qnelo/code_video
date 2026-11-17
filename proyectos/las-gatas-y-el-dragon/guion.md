# Las gatas y el dragón

Corto realista, horizontal 16:9 (1920×1080, 30 fps), de unos 80 s. Dos gatas, **Negra** y **Café**
(café atigrada, tuerta), duermen en un departamento pequeño. Un dragón enorme mete la cabeza por la
puerta: ellas huyen al baño, se dan ánimo, lo echan, cierran la puerta y esperan al dueño.

- La cámara va casi siempre a la altura de una gata.
- El dragón no cabe: solo asoman su cabeza y su cuello.
- Al dueño solo se le ven los zapatos, las piernas y una mano.

| # | Escena | Tiempo | Planos |
|---|--------|--------|--------|
| 1 | **Siesta** | 0:00–0:14 | **1A** (0–4 s) Plano general bajo: departamento chico de tarde, sol por la ventana, polvo en el aire. Las gatas duermen enroscadas juntas sobre una alfombra junto al sofá; respiran. **1B** (4–7 s) Primer plano de las caras dormidas; Café con su cicatriz. A Negra le tiembla una oreja. **1C** (7–11 s) Plano desde el suelo hacia la puerta principal: dos golpes y la puerta se abre de un portazo. Entra un resplandor naranja y una sombra enorme cruza el piso. **1D** (11–14 s) Las dos levantan la cabeza de golpe, con las pupilas dilatadas (Café con un solo ojo). |
| 2 | **Huida** | 0:14–0:22 | El hocico del dragón entra por la puerta, con humo en las narinas y un ojo amarillo que mira el living. Las gatas salen corriendo, patinan en el piso de madera y se meten al baño. La cabeza olfatea el sofá. |
| 3 | **Ánimo** | 0:22–0:32 | En el baño en penumbra, escondidas detrás del inodoro, se miran. Negra le da un cabezazo cariñoso a Café, y el único ojo de Café se entrecierra decidido. Levantan la cola. |
| 4 | **Pelea** | 0:32–0:50 | Cortes rápidos con desenfoque de movimiento: Negra salta al hocico y Café le araña la nariz. Primer plano de las garras. El dragón parpadea, resopla, estornuda una nube de humo (el momento cómico) y retrocede. |
| 5 | **La puerta** | 0:50–0:58 | La cabeza sale. Las dos empujan la puerta juntas hasta que se cierra con un clic. Se sientan jadeando, con la cola esponjada. |
| 6 | **Espera** | 0:58–1:05 | Time-lapse: la luz del sol recorre el piso y pasa de naranja a azul. Ellas siguen sentadas mirando la puerta. |
| 7 | **El regreso** | 1:05–1:15 | Suenan llaves y se abre la puerta. Entran zapatos y piernas, las gatas se frotan contra ellas y baja una mano a acariciarlas. Remate: la mano se detiene sobre una marca de quemadura en la puerta, y las gatas ponen cara de inocentes. |
| 8 | **Créditos** | 1:15–1:20 | Atribución de los modelos (ver `CREDITOS.md`). |

## Estado

- Escena 1 en `escena.py`, completa:
  - Departamento, luz, portazo, resplandor y sombra del dragón, cuatro cámaras con cortes.
  - Gatas con el modelo de BlendSwap, recoloreadas, con pelo que varía de hebra en hebra, bigotes y
    ojos con pupila. Duermen en esfinge con ojos cerrados (párpado pintado), respiran, a Negra le
    tiembla la oreja, y se despiertan con el susto.
  - Negra es negra pareja al sol (sin manchas de la textura ni parches de especular). Los bigotes se
    desvanecen según la distancia de cada plano.
- Dragón: look listo en `probar_dragon.py` (paleta repintada, escamas, ojo de reptil); falta
  llevarlo a la escena 2 y animar la cabeza por la puerta.
- Pendiente para escenas siguientes:
  - Ciclos de correr y caminar: el modelo trae `run` (15 cuadros) y `Walk` (28).
  - El dueño: zapatos, piernas y mano, idealmente de MakeHuman (CC0).
- Lo que el material ya no arregla del modelo de la gata: el hocico algo de roedor, el anca trasera
  abultada en la pose de esfinge y las manchas de calicó que hereda Café de la textura original.
- El audio (música y efectos) queda para cuando el corto esté armado.
