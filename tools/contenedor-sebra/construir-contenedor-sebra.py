"""Construye el contenedor SeBra (v2): anillo cerrado por REFLEJO y placa
«SEOOND BRAIN» replicada en 4 caras.

Entrada : referencia-contenedor-SeBra.glb (export Tripo)
Salida  : contenedor-sebra.glb

Anillo: el arco existente se refleja (z -> -z, es decir θ -> -θ) y se recorta al
hueco [232°, 306°] con las dos paredes verticales (+0,6° de solape). Al ser un
espejo, la pieza encaja con el mismo patrón del arco original en vez de una copia
girada 180°.

Placas: las caras de la placa frontal (logo + SEOOND BRAIN + 9D U1) se copian
rotadas 90°, 180° y 270° sobre Y, de modo que el texto se lee en las 4 caras.

Uso: python construir-v2.py <entrada.glb> <salida.glb> --escala 5.2 --tex 2048
"""
import sys, math, json, io, os, struct
import numpy as np
from PIL import Image, ImageFilter

CT = {5120: ('b', 1), 5121: ('B', 1), 5122: ('h', 2), 5123: ('H', 2), 5125: ('I', 4), 5126: ('f', 4)}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def leer(p):
    d = open(p, 'rb').read()
    jlen, _ = struct.unpack('<I4s', d[12:20]); j = json.loads(d[20:20 + jlen])
    off = 20 + jlen
    blen, _ = struct.unpack('<I4s', d[off:off + 8])
    return j, d[off + 8:off + 8 + blen]


def acc(j, b, i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    fmt, sz = CT[a['componentType']]; n = NC[a['type']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride') or sz * n
    return [struct.unpack_from('<' + fmt * n, b, off + k * stride) for k in range(a['count'])]


def img_bytes(j, b, idx):
    im = j['images'][idx]; bv = j['bufferViews'][im['bufferView']]
    o = bv.get('byteOffset', 0)
    return b[o:o + bv['byteLength']], im.get('mimeType', 'image/jpeg')


def escribir(path, j, bin_):
    bin_ = bytearray(bin_)
    while len(bin_) % 4: bin_ += b'\x00'
    j['buffers'] = [{'byteLength': len(bin_)}]
    js = json.dumps(j, separators=(',', ':')).encode('utf8')
    while len(js) % 4: js += b' '
    total = 12 + 8 + len(js) + 8 + len(bin_)
    with open(path, 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, total))
        f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js)
        f.write(struct.pack('<I4s', len(bin_), b'BIN\x00')); f.write(bytes(bin_))
    return total


class Constructor:
    def __init__(self, j, bin_):
        self.j = j; self.bin = bytearray(bin_)
        while len(self.bin) % 4: self.bin += b'\x00'

    def vista(self, datos, target=None):
        while len(self.bin) % 4: self.bin += b'\x00'
        off = len(self.bin); self.bin += datos
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(datos)}
        if target: bv['target'] = target
        self.j['bufferViews'].append(bv)
        return len(self.j['bufferViews']) - 1

    def accesor(self, datos, comp, tipo, count, minmax=False, target=None):
        bv = self.vista(datos, target)
        a = {'bufferView': bv, 'componentType': comp, 'count': count, 'type': tipo}
        if minmax:
            v = np.frombuffer(datos, dtype=np.float32).reshape(-1, 3)
            a['min'] = [float(x) for x in v.min(0)]; a['max'] = [float(x) for x in v.max(0)]
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1


# ---------------------------------------------------------------- recorte
def recortar(poly, a, signo):
    sa, ca = math.sin(math.radians(a)), math.cos(math.radians(a))
    f = lambda v: signo * (-sa * v['p'][0] + ca * v['p'][2])
    out, n = [], len(poly)
    for i in range(n):
        v1, v2 = poly[i], poly[(i + 1) % n]
        d1, d2 = f(v1), f(v2)
        if d1 >= 0: out.append(v1)
        if (d1 > 0 > d2) or (d2 > 0 > d1):
            t = d1 / (d1 - d2)
            out.append({'p': [v1['p'][k] + t * (v2['p'][k] - v1['p'][k]) for k in range(3)],
                        'n': [v1['n'][k] + t * (v2['n'][k] - v1['n'][k]) for k in range(3)],
                        'uv': [v1['uv'][k] + t * (v2['uv'][k] - v1['uv'][k]) for k in range(2)]})
    return out


# ---------------------------------------------------------------- anillo
def cerrar_anillo(P, N, UV, I, hueco, y_ring=0.70, solape=0.6, modo='espejo'):
    """Cierra el arco: refleja (modo='espejo', θ -> -θ) o gira 180° (modo='giro')
    el anillo existente y recorta la copia a las dos paredes del hueco."""
    anillo = I[(P[I][:, :, 1] >= y_ring).all(axis=1)]
    a1, a2 = hueco[0] - solape, hueco[1] + solape
    np_, nn, nuv, ntri = [], [], [], []
    for tri in anillo:
        poly = []
        for vi in tri:
            p, n = P[vi], N[vi]
            if modo == 'espejo':
                poly.append({'p': [p[0], p[1], -p[2]], 'n': [n[0], n[1], -n[2]], 'uv': UV[vi].copy()})
            else:
                poly.append({'p': [-p[0], p[1], -p[2]], 'n': [-n[0], n[1], -n[2]], 'uv': UV[vi].copy()})
        poly = recortar(poly, a1, +1)
        if len(poly) < 3: continue
        poly = recortar(poly, a2, -1)
        if len(poly) < 3: continue
        i0 = len(np_)
        for v in poly:
            np_.append(v['p']); nn.append(v['n']); nuv.append(v['uv'])
        orden = (i0, i0 + 2, i0 + 1) if modo == 'espejo' else (i0, i0 + 1, i0 + 2)
        for k in range(1, len(poly) - 1):
            if modo == 'espejo':
                ntri.append((i0, i0 + k + 1, i0 + k))     # reflejo: invertir el orden
            else:
                ntri.append((i0, i0 + k, i0 + k + 1))
    base = len(P)
    P2 = np.vstack([P, np.array(np_, np.float32)])
    N2 = np.vstack([N, np.array(nn, np.float32)])
    UV2 = np.vstack([UV, np.array(nuv, np.float32)])
    I2 = np.vstack([I, np.array(ntri, np.int64) + base])
    print(f"  anillo ({modo}): {len(anillo)} tris -> injerto {len(ntri)} tris / {len(np_)} verts")
    return P2, N2, UV2, I2


# ---------------------------------------------------------------- placas
def replicar_placas_limpio(P, N, UV, I, destinos, ref=90.0, dang=13.0, y0=0.085, y1=0.205, rmin=0.405):
    cen = P[I].mean(1)
    th = np.degrees(np.arctan2(cen[:, 2], cen[:, 0])) % 360
    r = np.hypot(cen[:, 0], cen[:, 2])
    d = ((th - ref + 180) % 360) - 180
    sel = I[(np.abs(d) <= dang) & (cen[:, 1] >= y0) & (cen[:, 1] <= y1) & (r >= rmin)]
    print(f"  placa: {len(sel)} caras seleccionadas -> destinos {destinos}")
    np_, nn, nuv, ntri = [], [], [], []
    for dest in destinos:
        g = math.radians(dest - ref)
        cg, sg = math.cos(g), math.sin(g)
        base_local = len(np_)
        mapa = {}
        for tri in sel:
            idx = []
            for v in tri:
                v = int(v)
                if v not in mapa:
                    p, n = P[v], N[v]
                    px, pz = p[0] * cg + p[2] * sg, -p[0] * sg + p[2] * cg
                    nx, nz = n[0] * cg + n[2] * sg, -n[0] * sg + n[2] * cg
                    mapa[v] = len(np_)
                    np_.append([px, p[1], pz]); nn.append([nx, n[1], nz]); nuv.append(UV[v])
                idx.append(mapa[v])
            ntri.append(tuple(idx))
    base = len(P)
    P2 = np.vstack([P, np.array(np_, np.float32)])
    N2 = np.vstack([N, np.array(nn, np.float32)])
    UV2 = np.vstack([UV, np.array(nuv, np.float32)])
    I2 = np.vstack([I, np.array(ntri, np.int64) + base])
    print(f"    +{len(ntri)} tris / {len(np_)} verts")
    return P2, N2, UV2, I2


# ---------------------------------------------------------------- texturas
def texturas(img_bytes_, tex):
    im = Image.open(io.BytesIO(img_bytes_)).convert('RGB')
    a = np.asarray(im).astype(np.float32) / 255.0
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx, mn = a.max(-1), a.min(-1); dd = mx - mn; v = mx
    s = np.where(mx > 0, dd / np.maximum(mx, 1e-6), 0)
    h = np.zeros_like(mx)
    m = (mx == r) & (dd > 0); h[m] = (60 * ((g - b)[m] / dd[m])) % 360
    m2 = (mx == g) & (dd > 0) & ~m; h[m2] = 60 * ((b - r)[m2] / dd[m2]) + 120
    m3 = (mx == b) & (dd > 0) & ~m & ~m2; h[m3] = 60 * ((r - g)[m3] / dd[m3]) + 240
    en_h = (h >= 3.0) & (h < 64.0)
    w = np.clip((s - 0.10) / 0.22, 0, 1) * np.clip((v - 0.06) / 0.14, 0, 1) * en_h
    w = np.asarray(Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
    print(f"  acento: {100*float((w>0.5).mean()):.2f}% de la textura")
    L = 0.299 * r + 0.587 * g + 0.114 * b
    gris = np.clip(L * 1.05, 0, 1)[..., None].repeat(3, -1)
    neutro = Image.fromarray((np.clip(a * (1 - w[..., None]) + gris * w[..., None], 0, 1) * 255).astype(np.uint8))
    mascara = Image.fromarray((np.clip(w * np.clip(0.30 + L * 1.35, 0, 1), 0, 1) * 255).astype(np.uint8))
    if neutro.size[0] != tex:
        neutro = neutro.resize((tex, tex), Image.LANCZOS)
        mascara = mascara.resize((tex, tex), Image.LANCZOS)
    b1 = io.BytesIO(); neutro.save(b1, 'JPEG', quality=88, optimize=True)
    b2 = io.BytesIO(); mascara.save(b2, 'JPEG', quality=90, optimize=True)
    print(f"  texturas {tex}²: albedo {len(b1.getvalue())//1024} KB, máscara {len(b2.getvalue())//1024} KB")
    return b1.getvalue(), b2.getvalue()


def main():
    src, dst = sys.argv[1], sys.argv[2]
    ap = lambda k, d: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
    escala = float(ap('--escala', '1'))
    tex = int(ap('--tex', '2048'))
    modo = ap('--modo', 'espejo')
    placas = [float(x) for x in ap('--placas', '0,180,270').split(',') if x.strip()] if '--placas' in sys.argv else [0.0, 180.0, 270.0]
    hueco = tuple(float(x) for x in ap('--hueco', '232,306').split(','))
    solape = float(ap('--solape', '0.6'))

    j, b = leer(src)
    pr = j['meshes'][0]['primitives'][0]
    P = np.array(acc(j, b, pr['attributes']['POSITION']), np.float32)
    N = np.array(acc(j, b, pr['attributes']['NORMAL']), np.float32)
    UV = np.array(acc(j, b, pr['attributes']['TEXCOORD_0']), np.float32)
    I = np.array([x[0] for x in acc(j, b, pr['indices'])], np.int64).reshape(-1, 3)
    print(f"entrada: {len(P)} verts, {len(I)} tris")

    P, N, UV, I = cerrar_anillo(P, N, UV, I, hueco, solape=solape, modo=modo)
    if placas:
        P, N, UV, I = replicar_placas_limpio(P, N, UV, I, placas)

    cen = P[I].mean(1); top = cen[:, 1] >= 0.70
    hh = np.histogram(np.degrees(np.arctan2(cen[top][:, 2], cen[top][:, 0])) % 360, bins=72, range=(0, 360))[0]
    print("  bins de 5° vacíos en el anillo:", [i * 5 for i, c in enumerate(hh) if c == 0])

    if escala != 1.0:
        P = P * escala
    out = {
        'asset': {'version': '2.0', 'generator': 'Pacman · contenedor SeBra v2'},
        'scene': 0, 'scenes': [{'nodes': [0]}],
        'nodes': [{'name': 'contenedor', 'children': [1]}, {'name': 'sebra', 'mesh': 0}],
        'meshes': [{'name': 'sebra', 'primitives': [{'attributes': {}, 'indices': None, 'material': 0}]}],
        'materials': [{'name': 'cuerpo',
                       'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0.0, 'roughnessFactor': 0.9},
                       'emissiveTexture': {'index': 1}, 'emissiveFactor': [1.0, 0.46, 0.10]}],
        'textures': [{'source': 0, 'sampler': 0}, {'source': 1, 'sampler': 0}],
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
        'images': [], 'accessors': [], 'bufferViews': [],
    }
    c = Constructor(out, b'')
    ip = c.accesor(P.astype('<f4').tobytes(), 5126, 'VEC3', len(P), minmax=True, target=34962)
    inn = c.accesor(N.astype('<f4').tobytes(), 5126, 'VEC3', len(N), target=34962)
    iu = c.accesor(UV.astype('<f4').tobytes(), 5126, 'VEC2', len(UV), target=34962)
    ii = c.accesor(I.astype('<u4').ravel().tobytes(), 5125, 'SCALAR', I.size, target=34963)
    out['meshes'][0]['primitives'][0].update({'attributes': {'POSITION': ip, 'NORMAL': inn, 'TEXCOORD_0': iu}, 'indices': ii})
    datos_base, _ = img_bytes(j, b, 0)
    albedo, mascara = texturas(datos_base, tex)
    for datos, mime, nom in [(albedo, 'image/jpeg', 'sebra_basecolor.jpg'), (mascara, 'image/jpeg', 'sebra_acento_mask.jpg')]:
        out['images'].append({'name': nom, 'mimeType': mime, 'bufferView': c.vista(datos)})
    total = escribir(dst, out, c.bin)
    print(f"escrito {dst}: {total/1e6:.2f} MB | {len(I)} tris | {len(P)} verts | escala {escala}")


if __name__ == '__main__':
    main()
