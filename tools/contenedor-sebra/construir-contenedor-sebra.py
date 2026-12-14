"""Construye el GLB del contenedor SeBra (`contenedor-sebra.glb`) desde el export
crudo de Tripo Studio (`referencia-contenedor-SeBra.glb`).

Qué hace:
 1. Cierra el anillo superior. El export es un arco de ~290° con un hueco de 74°
    centrado en la espalda (θ = atan2(z,x) en glTF, 232°..306°). Copia el arco
    frontal simétrico (rotación 180° sobre Y), lo recorta con las dos paredes
    verticales del hueco (+0,6° de solape) y lo une al original.
 2. Deriva dos texturas de la baseColor 4096² del export:
      - albedo neutro: los píxeles ámbar (H 3–64°, S>0,10, V>0,06; bobinas,
        tiras, LEDs, anillos dorados: 4,8 %) pasan a gris con su luminancia,
      - máscara: esos mismos píxeles con el detalle de la bobina (emissiveMap).
 3. Un solo material `cuerpo`: baseColor neutra + emissiveTexture = máscara +
    emissiveFactor ámbar. La escena tiñe `emissive` con el color del agente.
 4. Aplica la escala de escena en la geometría (por defecto 5,2 → base de 5,2 m).

Uso (necesita numpy y Pillow):
    python construir-contenedor-sebra.py referencia-contenedor-SeBra.glb contenedor-sebra.glb --escala 5.2 --tex 2048
"""
import sys, math, json, io, os
import numpy as np
from PIL import Image, ImageFilter


import json, struct

CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def leer(p):
    d = open(p, 'rb').read()
    jlen, _ = struct.unpack('<I4s', d[12:20])
    j = json.loads(d[20:20 + jlen])
    off = 20 + jlen
    blen, _ = struct.unpack('<I4s', d[off:off + 8])
    return j, d[off + 8:off + 8 + blen]


def acc(j, b, i):
    a = j['accessors'][i]
    bv = j['bufferViews'][a['bufferView']]
    fmt, sz = CT[a['componentType']]
    n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or sz * n
    return [struct.unpack_from('<' + fmt * n, b, off + k * stride) for k in range(a['count'])]


def img_bytes(j, b, idx):
    im = j['images'][idx]
    bv = j['bufferViews'][im['bufferView']]
    o = bv.get('byteOffset', 0)
    return b[o:o + bv['byteLength']], im.get('mimeType', 'image/jpeg')


def escribir(path, j, bin_):
    """Escribe GLB 2.0 con un solo chunk BIN a partir del dict JSON (ya con bufferViews/accessors)."""
    bin_ = bytearray(bin_)
    while len(bin_) % 4:
        bin_ += b'\x00'
    j['buffers'] = [{'byteLength': len(bin_)}]
    js = json.dumps(j, separators=(',', ':')).encode('utf8')
    while len(js) % 4:
        js += b' '
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON'))
        f.write(js)
        f.write(struct.pack('<I4s', len(bin_), b'BIN\x00'))
        f.write(bytes(bin_))
    return total


class Constructor:
    """Acumula bufferViews/accessors nuevos con alineado a 4."""

    def __init__(self, j, bin_):
        self.j = j
        self.bin = bytearray(bin_)
        while len(self.bin) % 4:
            self.bin += b'\x00'

    def vista(self, datos, target=None):
        while len(self.bin) % 4:
            self.bin += b'\x00'
        off = len(self.bin)
        self.bin += datos
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(datos)}
        if target:
            bv['target'] = target
        self.j['bufferViews'].append(bv)
        return len(self.j['bufferViews']) - 1

    def accesor(self, datos, comp, tipo, count, minmax=False, target=None):
        bv = self.vista(datos, target)
        a = {'bufferView': bv, 'componentType': comp, 'count': count, 'type': tipo}
        if minmax:
            import numpy as np
            v = np.frombuffer(datos, dtype=np.float32).reshape(-1, 3)
            a['min'] = [float(x) for x in v.min(0)]
            a['max'] = [float(x) for x in v.max(0)]
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1

"""Construye el contenedor SeBra listo para la escena Nexus.

Entrada : referencia-contenedor-SeBra.glb (export Tripo, 10 505 tris, 1 material, 1 textura 4096²)
Salida  : contenedor-sebra.glb
  - anillo superior cerrado (injerto del arco frontal rotado 180° recortado al hueco de 74°)
  - material único `cuerpo` con:
      * baseColor neutra: los píxeles ámbar (bobinas, tiras, LEDs) pasan a gris claro
        conservando su luminancia, así el tinte lo pone la emisión y no el albedo
      * emissiveTexture = máscara de esos píxeles (con el detalle de la bobina)
      * emissiveFactor = ámbar (estado en reposo)
  - escala de escena aplicada en la geometría (--escala)
Uso: python construir.py <entrada.glb> <salida.glb> --escala 5.2 [--tex 2048]
"""
import sys, math, json, io, os
import numpy as np
from PIL import Image, ImageFilter

Y_RING = 0.70
HUECO = (232.0, 306.0)
SOLAPE = 0.6
AMBAR_LINEAL = [1.0, 0.46, 0.10]      # emissiveFactor (lineal) del estado en reposo


def recortar(poly, a, signo):
    sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
    f = lambda v: signo * (-sa * v['p'][0] + ca * v['p'][2])
    out, n = [], len(poly)
    for i in range(n):
        v1, v2 = poly[i], poly[(i + 1) % n]
        d1, d2 = f(v1), f(v2)
        if d1 >= 0:
            out.append(v1)
        if (d1 > 0 > d2) or (d2 > 0 > d1):
            t = d1 / (d1 - d2)
            out.append({
                'p': [v1['p'][k] + t * (v2['p'][k] - v1['p'][k]) for k in range(3)],
                'n': [v1['n'][k] + t * (v2['n'][k] - v1['n'][k]) for k in range(3)],
                'uv': [v1['uv'][k] + t * (v2['uv'][k] - v1['uv'][k]) for k in range(2)],
            })
    return out


def injertar_anillo(P, N, UV, I, giro=180.0, solape=SOLAPE):
    es_anillo = (P[I][:, :, 1] >= Y_RING).all(axis=1)
    anillo = I[es_anillo]
    a1, a2 = HUECO[0] - solape, HUECO[1] + solape
    cg, sg = math.cos(math.radians(giro)), math.sin(math.radians(giro))
    np_, nn, nuv, ntri = [], [], [], []
    for tri in anillo:
        poly = []
        for vi in tri:
            p, n = P[vi], N[vi]
            # rotación `giro` sobre el eje Y (glTF): x' = x cos + z sin ; z' = -x sin + z cos
            px, pz = p[0] * cg + p[2] * sg, -p[0] * sg + p[2] * cg
            nx, nz = n[0] * cg + n[2] * sg, -n[0] * sg + n[2] * cg
            poly.append({'p': [px, p[1], pz], 'n': [nx, n[1], nz], 'uv': UV[vi].copy()})
        poly = recortar(poly, a1, +1)
        if len(poly) < 3:
            continue
        poly = recortar(poly, a2, -1)
        if len(poly) < 3:
            continue
        i0 = len(np_)
        for v in poly:
            np_.append(v['p']); nn.append(v['n']); nuv.append(v['uv'])
        for k in range(1, len(poly) - 1):
            ntri.append((i0, i0 + k, i0 + k + 1))
    base = len(P)
    P2 = np.vstack([P, np.array(np_, np.float32)])
    N2 = np.vstack([N, np.array(nn, np.float32)])
    UV2 = np.vstack([UV, np.array(nuv, np.float32)])
    I2 = np.vstack([I, np.array(ntri, np.int64) + base])
    print(f"  anillo: {len(anillo)} tris -> injerto {len(ntri)} tris / {len(np_)} verts")
    return P2, N2, UV2, I2


def texturas(img_bytes, tex):
    im = Image.open(io.BytesIO(img_bytes)).convert('RGB')
    w0, h0 = im.size
    a = np.asarray(im).astype(np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1)
    d = mx - mn
    v = mx
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(mx)
    m = (mx == r) & (d > 0); h[m] = (60 * ((g - b)[m] / d[m])) % 360
    m2 = (mx == g) & (d > 0) & ~m; h[m2] = 60 * ((b - r)[m2] / d[m2]) + 120
    m3 = (mx == b) & (d > 0) & ~m & ~m2; h[m3] = 60 * ((r - g)[m3] / d[m3]) + 240
    H0, H1 = 3.0, 64.0
    en_h = (h >= H0) & (h < H1)
    w = np.clip((s - 0.10) / 0.22, 0, 1) * np.clip((v - 0.06) / 0.14, 0, 1) * en_h
    w = np.asarray(Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
    print(f"  acento: {100*float((w>0.5).mean()):.2f}% de la textura")

    L = 0.299 * r + 0.587 * g + 0.114 * b
    gris = np.clip(L * 1.05, 0, 1)[..., None].repeat(3, -1)
    neutro = a * (1 - w[..., None]) + gris * w[..., None]
    neutro_im = Image.fromarray((np.clip(neutro, 0, 1) * 255).astype(np.uint8))
    mascara = np.clip(w * np.clip(0.30 + L * 1.35, 0, 1), 0, 1)
    mascara_im = Image.fromarray((mascara * 255).astype(np.uint8), 'L')

    if neutro_im.size[0] != tex:
        neutro_im = neutro_im.resize((tex, tex), Image.LANCZOS)
        mascara_im = mascara_im.resize((tex, tex), Image.LANCZOS)
    b1 = io.BytesIO(); neutro_im.save(b1, 'JPEG', quality=88, optimize=True)
    b2 = io.BytesIO(); mascara_im.save(b2, 'JPEG', quality=90, optimize=True)
    print(f"  texturas {tex}²: albedo {len(b1.getvalue())//1024} KB, máscara {len(b2.getvalue())//1024} KB")
    return b1.getvalue(), b2.getvalue()


def main():
    src, dst = sys.argv[1], sys.argv[2]
    escala = float(sys.argv[sys.argv.index('--escala') + 1]) if '--escala' in sys.argv else 1.0
    tex = int(sys.argv[sys.argv.index('--tex') + 1]) if '--tex' in sys.argv else 2048

    j, b = leer(src)
    prim = j['meshes'][0]['primitives'][0]
    P = np.array(acc(j, b, prim['attributes']['POSITION']), np.float32)
    N = np.array(acc(j, b, prim['attributes']['NORMAL']), np.float32)
    UV = np.array(acc(j, b, prim['attributes']['TEXCOORD_0']), np.float32)
    I = np.array([x[0] for x in acc(j, b, prim['indices'])], np.int64).reshape(-1, 3)
    print(f"entrada: {len(P)} verts, {len(I)} tris")

    giro = float(sys.argv[sys.argv.index('--giro') + 1]) if '--giro' in sys.argv else 180.0
    solape = float(sys.argv[sys.argv.index('--solape') + 1]) if '--solape' in sys.argv else SOLAPE
    P2, N2, UV2, I2 = injertar_anillo(P, N, UV, I, giro, solape)

    # cobertura angular del anillo (glTF: y arriba)
    cen = P2[I2].mean(1)
    top = cen[:, 1] >= Y_RING
    hh = np.histogram(np.degrees(np.arctan2(cen[top][:, 2], cen[top][:, 0])) % 360, bins=72, range=(0, 360))[0]
    print("  bins de 5° vacíos en el anillo:", [i * 5 for i, c in enumerate(hh) if c == 0])

    if escala != 1.0:
        P2 = P2 * escala
    # normalizar -0.0 y recalcular min/max
    out = {
        'asset': {'version': '2.0', 'generator': 'Pacman · contenedor SeBra'},
        'scene': 0, 'scenes': [{'nodes': [0]}],
        'nodes': [{'name': 'contenedor', 'children': [1]}, {'name': 'sebra', 'mesh': 0}],
        'meshes': [{'name': 'sebra', 'primitives': [{'attributes': {}, 'indices': None, 'material': 0}]}],
        'materials': [{
            'name': 'cuerpo',
            'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.0, 'roughnessFactor': 0.9},
            'emissiveTexture': {'index': 1},
            'emissiveFactor': AMBAR_LINEAL,
        }],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
        'images': [], 'accessors': [], 'bufferViews': [],
    }
    c = Constructor(out, b'')
    i_p = c.accesor(P2.astype('<f4').tobytes(), 5126, 'VEC3', len(P2), minmax=True, target=34962)
    i_n = c.accesor(N2.astype('<f4').tobytes(), 5126, 'VEC3', len(N2), target=34962)
    i_uv = c.accesor(UV2.astype('<f4').tobytes(), 5126, 'VEC2', len(UV2), target=34962)
    i_idx = c.accesor(I2.astype('<u4').ravel().tobytes(), 5125, 'SCALAR', I2.size, target=34963)
    out['meshes'][0]['primitives'][0].update({
        'attributes': {'POSITION': i_p, 'NORMAL': i_n, 'TEXCOORD_0': i_uv}, 'indices': i_idx})

    base_jpg, _ = img_bytes(j, b, 0)
    albedo, mascara = texturas(base_jpg, tex)
    for k, (datos, mime, nom) in enumerate([
            (albedo, 'image/jpeg', 'sebra_basecolor.jpg'),
            (mascara, 'image/jpeg', 'sebra_acento_mask.jpg')]):
        bv = c.vista(datos)
        out['images'].append({'name': nom, 'mimeType': mime, 'bufferView': bv})

    total = escribir(dst, out, c.bin)
    print(f"escrito {dst}: {total/1e6:.2f} MB | {len(I2)} tris | {len(P2)} verts | escala {escala}")


if __name__ == '__main__':
    main()
