"""Reemplaza la textura de un GLB por una versión recomprimida (WebP) sin tocar
geometría, skin ni animaciones.

   python3 repack_glb.py <src.glb> <textura.webp> image/webp <dst.glb>

Reordena los bufferViews en el binario, recalcula byteOffset (alineado a 4) y
byteLength del buffer. Verificar después la suma de triángulos y los clips.
"""
import json
import struct
import sys

src, tex, mime, dst = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
b = open(src, "rb").read()
clen = struct.unpack("<I", b[12:16])[0]
j = json.loads(b[20:20 + clen])
bin_start = 20 + clen + 8
bin_len = struct.unpack("<I", b[20 + clen:20 + clen + 4])[0]
bin_data = b[bin_start:bin_start + bin_len]
nueva = open(tex, "rb").read()

img_bv = j["images"][0]["bufferView"]
out = bytearray()
for i, bv in enumerate(j["bufferViews"]):
    if i == img_bv:
        data = nueva
        bv["byteLength"] = len(data)
    else:
        off = bv.get("byteOffset", 0)
        data = bin_data[off:off + bv["byteLength"]]
    while len(out) % 4:
        out.append(0)
    bv["byteOffset"] = len(out)
    out += data

j["images"][0]["mimeType"] = mime
j["buffers"][0]["byteLength"] = len(out)
jb = json.dumps(j, separators=(",", ":")).encode("utf-8")
while len(jb) % 4:
    jb += b" "

total = 12 + 8 + len(jb) + 8 + len(out)
with open(dst, "wb") as f:
    f.write(struct.pack("<III", 0x46546C67, 2, total))
    f.write(struct.pack("<II", len(jb), 0x4E4F534A))
    f.write(jb)
    f.write(struct.pack("<II", len(out), 0x004E4942))
    f.write(out)
print("repack", src, "->", dst, len(b), "->", total, "bytes (textura", len(nueva), "bytes", mime + ")")
