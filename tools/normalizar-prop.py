"""Normaliza un prop de Tripo para la escena: escala 1:1 en metros, centrado en
X/Z, apoyado en y = 0, y lo decima al presupuesto de triángulos.

   blender --background --python normalizar-prop.py -- <src.glb> <dst.glb> <ancho> <alto> <fondo> [<max_tris>]

Blender trabaja con Z arriba: ancho = X, fondo = Y, alto = Z (el export lo pasa
a Y arriba). Escala uniforme para que la dimensión mayor coincida con la cota
mayor del pedido; imprime las tres cotas resultantes y su desvío para aceptar o
rechazar la pieza antes de integrarla.
"""
import bpy
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC = argv[0]
DST = argv[1]
W, H, D = float(argv[2]), float(argv[3]), float(argv[4])
MAX_TRIS = int(argv[5]) if len(argv) > 5 else 6000

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

mallas = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if not mallas:
    raise SystemExit("sin mallas en " + SRC)

def bbox():
    xs, ys, zs = [], [], []
    for ob in mallas:
        mw = ob.matrix_world
        for v in ob.data.vertices:
            p = mw @ v.co
            xs.append(p.x); ys.append(p.y); zs.append(p.z)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)

x0, x1, y0, y1, z0, z1 = bbox()
cw, cd, ch, = x1 - x0, y1 - y0, z1 - z0
# Contención: la pieza cabe dentro de la caja pedida (min). Con max se pasaba de
# ancho cuando la proporción de Tripo difería. El desvío se imprime para decidir.
k = min(W / cw, H / ch, D / cd)
# escala uniforme en el espacio de la pieza (objetos raíz)
for ob in bpy.context.scene.objects:
    if ob.parent is None:
        ob.scale = [c * k for c in ob.scale]
bpy.context.view_layer.update()
for ob in mallas:
    ob.select_set(True)
bpy.context.view_layer.objects.active = mallas[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

x0, x1, y0, y1, z0, z1 = bbox()
# centrar en X/Z (en Blender X e Y) y apoyar en z = 0
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
for ob in mallas:
    ob.location.x -= cx
    ob.location.y -= cy
    ob.location.z -= z0
bpy.context.view_layer.update()
x0, x1, y0, y1, z0, z1 = bbox()

tris = 0
for ob in mallas:
    ob.data.calc_loop_triangles()
    tris += len(ob.data.loop_triangles)
if tris > MAX_TRIS:
    ratio = MAX_TRIS / tris
    for ob in mallas:
        mod = ob.modifiers.new("dec", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = ratio
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)

tris2 = 0
for ob in mallas:
    ob.data.calc_loop_triangles()
    tris2 += len(ob.data.loop_triangles)

bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", export_apply=False, export_yup=True)

nw, nd, nh = x1 - x0, y1 - y0, z1 - z0
print(f"BBOX {nw:.2f} x {nd:.2f} x {nh:.2f} m (pedido {W} x {D} x {H})")
print(f"DESVIO ancho {100*(nw-W)/W:+.0f}% fondo {100*(nd-D)/D:+.0f}% alto {100*(nh-H)/H:+.0f}%")
print(f"TRIS {tris} -> {tris2} (tope {MAX_TRIS})  PESO {os.path.getsize(DST)} bytes")
print("EXPORTADO", DST)
