# Contenedor SeBra (escena Nexus)

`contenedor-sebra.glb` es el contenedor central de la escena: base de 5,2 m, dos
brazos y anillo superior cerrado. Toma el color del agente que tiene el control
de la esfera.

| Archivo | Qué es |
| --- | --- |
| `referencia-contenedor-SeBra.glb` | export crudo de Tripo Studio (10 505 tris, 1 material, baseColor 4096², 4,3 MB) |
| `construir-contenedor-sebra.py` | build reproducible (geometría + texturas + GLB). Necesita `numpy` y `Pillow` |
| `contenedor-sebra.glb` | resultado que se sirve en `escena/assets/` (11 550 tris, 1,69 MB) |
| `preview.png` | captura de la escena desde atrás (placa trasera + anillo cerrado) |

## Reproducir

```sh
python construir-contenedor-sebra.py referencia-contenedor-SeBra.glb contenedor-sebra.glb \
  --escala 5.2 --tex 2048 --modo giro --hueco 231.55,308.10 --solape 0.02 --placas 0,180,270
```

Salida verificada: 11 550 tris, 16 943 verts, 1,69 MB, byte a byte idéntica a la
que está en `escena/assets/`.

## 1. Anillo: el hueco real mide 76,55°, no 74°

Medido sobre las caras del anillo (y ≥ 0,70): el arco existente acaba en
**231,55°** y retoma en **308,10°** (θ = atan2(z, x) en glTF; 90° = frente).

- El anillo es **exactamente simétrico bajo giro de 180° sobre Y**: la sección en
  el plano 51,3° coincide con el tope de 231,3° con distancia **0,0000** (media y
  máxima), y lo mismo en 128,3° ↔ 308,3°. Por eso el injerto correcto es una
  copia girada 180° recortada a esos dos topes: reconstrucción exacta, sin
  escalón de sección.
- El espejo z → −z que se probó como alternativa da 0,0037 de distancia media
  (≈3 mm de modelo) y no mejora la unión: **el giro de 180° ya era la
  transformación correcta**.
- El defecto de la primera entrega fue de **cotas**, no de transformación: se
  recortó el injerto a [232°, 306°] (el hueco medido en bins de 2°), lo que
  dejaba una **rendija de 1,5°** en el tope de 308°. Ahora la copia va de
  231,53° a 308,12° (solape de 0,02° para evitar grietas de coma flotante) y la
  unión no tiene hueco (verificado con zoom en la escena a zoom 4,5).

## 2. Placa «SEOOND BRAIN» en 4 caras

Las caras de la placa frontal (logo del cerebro + «SEOOND BRAIN» + «9D U1»,
110 tris, θ ±13°, y 0,085–0,205, r ≥ 0,405) se copian **rotadas sobre Y** a
0°, 180° y 270°; con la original en 90° el texto queda en las 4 caras.

- La copia de 0°/180° aterriza por fuera del módulo lateral (r 0,447 contra
  0,43 del módulo): se lee como una placa montada, sin z-fighting.
- La de 270° queda 2,5 cm fuera de la placa trasera original del export (r 0,422,
  oscura): ahora las cuatro dicen lo mismo.
- El logo y la línea ámbar de la placa entran en la máscara de acento: giran con
  el color del agente igual que las bobinas.

## 3. Acento ámbar por máscara (sin partir la malla)

De la baseColor 4096² se derivan dos texturas: albedo **neutro** en las zonas
ámbar (H 3–64°, S>0,10, V>0,06 → 4,8 %) y la **máscara** de esas zonas como
`emissiveTexture`, con `emissiveFactor` ámbar. La escena tiñe sólo `emissive`
(0,9 en reposo ámbar / 1,7 con el color del agente): teñir `color` pintaría todo
el cuerpo.

## 4. Escala de escena

Aplicada a la geometría (×5,2): base de 5,2 m, anillo en y 3,64–4,55 con radio
interior 1,37; la esfera de malla de 1,6 flota en y 2,8 (se apoya en el dais).

## Pendientes

- En el tope de 231,55° el perfil del arco original es un poco más estrecho que
  el del bloque contiguo: es la forma del propio export, no un hueco. Si se
  quisiera perfecto habría que regenerar el anillo en Tripo (15–30 cr).
