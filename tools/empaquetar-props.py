"""Empaqueta el props.glb definitivo del lote 1 (opción A) a partir de los -norm.

   blender --background --python empaquetar-props.py -- <est.glb> <base.glb> <dst.glb>

- estación: giro -90° en Y (el export de Tripo mira a +X) y escala uniforme a
  2,52 m de ancho -> 2,52 x 1,376 x 1,43. Nodo 'estacion'.
- base: escala en planta ×2,08 (sin tocar la altura) -> 3,66 x 0,34 x 3,68.
  Nodo 'base'.
Sin compresión (sin EXT_meshopt): el cargador de la escena no trae decodificador.
"""
import bpy
import math
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
EST, BASE, DST = argv[0], argv[1], argv[2]

bpy.ops.wm.read_factory_settings(use_empty=True)

def importar(path, nombre, rot_y=0.0, escala=(1, 1, 1)):
    antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    nuevos = [o for o in bpy.data.objects if o not in antes]
    mallas = [o for o in nuevos if o.type == "MESH"]
    for ob in mallas:
        ob.rotation_mode = "XYZ"        # el import de glTF deja cuaterniones: euler no aplica
        ob.rotation_euler[2] += rot_y
        ob.scale = [s * escala[i] for i, s in enumerate(ob.scale)]
    bpy.context.view_layer.update()
    for ob in mallas:
        bpy.context.view_layer.objects.active = ob
        for o in bpy.data.objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.name = nombre
        ob.data.name = nombre
    return mallas

# estación: 1,02 de ancho -> 2,52 => k = 2,4706
e = importar(EST, "estacion", rot_y=-math.pi / 2, escala=(2.4706, 2.4706, 2.4706))
# Blender es Z-arriba: planta = X e Y; el alto es Z y no se toca.
b = importar(BASE, "base", rot_y=0.0, escala=(2.0847, 2.0745, 1.0))

for ob in e + b:
    ob.data.calc_loop_triangles()
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    print(f"NODO {ob.name}: {len(ob.data.loop_triangles)} tris | X {max(xs)-min(xs):.3f} "
          f"Y {max(ys)-min(ys):.3f} Z {max(zs)-min(zs):.3f} | zmin {min(zs):.3f}")

bpy.ops.object.select_all(action="DESELECT")
for ob in e + b:
    ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", use_selection=True,
                          export_apply=False, export_yup=True)
print("EXPORTADO", DST)
