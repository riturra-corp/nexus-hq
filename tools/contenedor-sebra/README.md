# Contenedor SeBra (escena Nexus)

`contenedor-sebra.glb` es el contenedor central de la escena: base de 5,2 m, dos
brazos y anillo superior cerrado. Lo invoca el visitante desde la web/app y toma
el color del agente que tiene el control de la esfera.

| Archivo | Qué es |
| --- | --- |
| `referencia-contenedor-SeBra.glb` | export crudo de Tripo Studio (10 505 tris, 1 material, baseColor 4096², 4,3 MB) |
| `construir-contenedor-sebra.py` | build reproducible (geometría + texturas + GLB). Necesita `numpy` y `Pillow` |
| `contenedor-sebra.glb` | resultado que se sirve en `escena/assets/` (11 207 tris, 1,67 MB) |
| `preview.png` | captura de la escena con Vector (azul) en el control |

## Lo que hace el build

1. **Cierra el anillo.** El export salió como arco de ~290°: el histograma angular
   de los vértices del anillo (y ≥ 0,70) deja 74° vacíos entre 232° y 306°
   (θ = atan2(z, x), glTF). Se copia el arco frontal simétrico (rotación 180°
   sobre Y), se recorta con las dos paredes verticales del hueco —con 0,6° de
   solape para que no queden rendijas— y se une al original: 2 446 + 702 tris.
   Comprobación: histograma de 5° sin ningún bin vacío.
2. **Separa el acento sin partir la malla.** La baseColor trae las bobinas, tiras
   y LEDs en ámbar (H 3–64°, S>0,10, V>0,06 → 4,8 % de los píxeles). Esos
   píxeles pasan a gris claro conservando su luminancia y la máscara se guarda
   como `emissiveTexture` (2048², con el detalle de la bobina).
3. **Un solo material** `cuerpo`: baseColor neutra + `emissiveTexture` + `emissiveFactor`
   ámbar. En la escena el acento se tiñe por `emissive` (reposo 0,9 ámbar / con
   agente 1,7 color del agente); teñir `color` pintaría todo el cuerpo.
4. **Escala de escena** aplicada a la geometría (×5,2 → base de 5,2 m, anillo en
   y 3,64–4,55 con radio interior 1,37; la esfera de malla de 1,6 flota en y 2,8).

## Reproducir

```sh
python construir-contenedor-sebra.py referencia-contenedor-SeBra.glb contenedor-sebra.glb --escala 5.2 --tex 2048
```

Salida verificada: 11 207 tris, 16 389 verts, 1,67 MB (albedo 748 KB + máscara
237 KB), byte a byte idéntica a la que está en `escena/assets/`.

## Pendiente conocido

La costura del injerto (dos paredes a 232° y 306°) se lee como una junta más del
anillo segmentado; con la cámara de juego no se distingue un hueco, pero en
primer plano hay un escalón de ~1 cm. Si Rick quiere el anillo perfecto, la vía
es regenerar el anillo completo en Tripo (una generación, 15–30 cr) y repetir
este build.
