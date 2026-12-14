"""Decima el rig del agente para que ocho clones quepan en el Unisoc.

   blender --background --python tools/decimar-rig.py -- <src.glb> <dst.glb> <caras_objetivo>

Por qué existe: soldier-rigged.glb pesa 99 384 triángulos. Con los 8 agentes
presentes la escena llega a 834 576 triángulos y 168 draw calls (medido con
window.Nexus.debug), imposible en el tablet. El contrato de assets pide
<= 15 000 triángulos por agente.

Pitfalls respetados (los mismos de rig-soldier.py):
 · export_apply=True hornea modificadores y MATA el skin -> se exporta sin aplicar.
 · El modificador Decimate COLLAPSE sí se aplica con object.modifier_apply y
   conserva los grupos de vértices, así que los pesos sobreviven.
 · Los clips se exportan como acciones (export_animation_mode='ACTIONS').
"""
import bpy
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SRC = argv[0] if len(argv) > 0 else "assets/soldier-rigged.glb"
DST = argv[1] if len(argv) > 1 else "assets/soldier-rigged-low.glb"
OBJETIVO = int(argv[2]) if len(argv) > 2 else 12000

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)

mallas = [o for o in bpy.context.scene.objects if o.type == "MESH"]
print("MALLAS", len(mallas), "acciones", len(bpy.data.actions))

antes = 0
for ob in mallas:
    ob.data.calc_loop_triangles()
    n = len(ob.data.loop_triangles)
    antes += n
    ratio = max(0.02, min(1.0, OBJETIVO / max(1, antes if len(mallas) == 1 else n)))
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    ob.data.calc_loop_triangles()
    print(f"  {ob.name}: {n} -> {len(ob.data.loop_triangles)} tris (ratio {ratio:.3f}), "
          f"grupos {len(ob.vertex_groups)}")

despues = 0
for ob in mallas:
    ob.data.calc_loop_triangles()
    despues += len(ob.data.loop_triangles)

bpy.ops.export_scene.gltf(
    filepath=DST,
    export_format="GLB",
    export_apply=False,
    export_animation_mode="ACTIONS",
    export_yup=True,
)
print("TRIANGULOS", antes, "->", despues)
print("EXPORTADO", DST, os.path.getsize(DST), "bytes")
