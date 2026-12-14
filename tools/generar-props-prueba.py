"""Genera un props.glb SINTÉTICO para probar la tubería de integración antes de
que exista el prop real de Tripo. Nombres de nodo y materiales son el contrato:

  estacion : caja 2,52 x 1,02 x 2,18 m, origen en el centro de la huella, apoyada en y=0
  base     : cilindro octogonal 3,68 m de diámetro x 0,34 m, origen en el centro

Materiales: 'cuerpo' (gris azulado) y 'acento' (se tiñe por agente en runtime).

   blender --background --python generar-props-prueba.py -- /tmp/props.glb
"""
import bpy
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DST = argv[0] if argv else "/tmp/props.glb"

bpy.ops.wm.read_factory_settings(use_empty=True)

def material(nombre, color):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = 0.7
    return m

cuerpo = material("cuerpo", (0.16, 0.22, 0.32))
acento = material("acento", (0.3, 0.6, 0.9))

def origin_al_piso(ob):
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    ob.location = (0, 0, ob.dimensions.z / 2)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# estación
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
e = bpy.context.object
e.name = "estacion"
e.dimensions = (2.52, 1.02, 2.18)
bpy.ops.object.transform_apply(scale=True)
origin_al_piso(e)
e.data.materials.append(cuerpo)
# franja de acento: caja fina en el borde frontal
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.5, 1.03))
a = bpy.context.object
a.name = "acento_estacion"
a.dimensions = (2.4, 0.02, 0.06)
bpy.ops.object.transform_apply(scale=True)
a.data.materials.append(acento)
a.parent = e

# base
bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=1.84, depth=0.34, location=(0, 0, 0))
b = bpy.context.object
b.name = "base"
origin_al_piso(b)
b.data.materials.append(cuerpo)

bpy.ops.export_scene.gltf(filepath=DST, export_format="GLB", export_apply=False, export_yup=True)
print("SINTETICO", DST)
