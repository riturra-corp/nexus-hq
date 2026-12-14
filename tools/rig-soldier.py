"""Rig + gestos para el soldado de Tripo. Headless:
   blender --background --python tools/rig-soldier.py

Entrada  assets/soldier.glb          (T-pose, un solo mesh, sin huesos)
Salida   assets/soldier-rigged.glb   (armature + pesos + 10 clips)

Pitfalls que este script evita a propósito:
 · export_apply=True hornea modificadores y MATA el skin -> se exporta sin aplicar.
 · El glTF exporta la pose de reposo, no la pose actual: los brazos abajo se
   hornean con armature_apply() para que el reposo ya sea natural.
 · Los clips van como acciones con export_animation_mode='ACTIONS' y postura
   base arms-down, así three.js los reproduce con AnimationMixer.
"""
import bpy
import math
import os
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "soldier.glb")
DST = os.path.join(ROOT, "assets", "soldier-rigged.glb")
R = math.radians

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
mesh = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]

def caja(ob):
    mw = ob.matrix_world
    pts = [mw @ v.co for v in ob.data.vertices]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))

# Escalar y aplicar ANTES de crear huesos: escalar después del bind rompe las
# matrices inversas del skin y el GLB termina con el tamaño equivocado.
(x0, x1), (y0, y1), (z0, z1) = caja(mesh)
k0 = 1.80 / (z1 - z0)
bpy.context.view_layer.objects.active = mesh
mesh.select_set(True)
mesh.scale = [c * k0 for c in mesh.scale]  # multiplicar, el objeto ya trae escala
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
(x0, x1), (y0, y1), (z0, z1) = caja(mesh)
mesh.location = (-(x0 + x1) / 2, -(y0 + y1) / 2, -z0)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
print(f"NORMALIZADO a 1.80 m (k={k0:.4f})")

(xs0, xs1), (ys0, ys1), (zs0, zs1) = caja(mesh)
minx, maxx, zmin, zmax = xs0, xs1, zs0, zs1
H, W = zmax - zmin, maxx - minx
print(f"BBOX H={H:.3f} W={W:.3f} z0={zmin:.3f}")

# ---------------------------------------------------------------- armature
arm_data = bpy.data.armatures.new("rig")
arm = bpy.data.objects.new("rig", arm_data)
bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")
eb = arm_data.edit_bones

def bone(name, head, tail, parent=None, connect=False):
    b = eb.new(name); b.head = Vector(head); b.tail = Vector(tail)
    if parent:
        b.parent = eb[parent]; b.use_connect = connect
    return b

hip_z, chest_z, neck_z = zmin + H * .46, zmin + H * .60, zmin + H * .74
top_z, sh_z = zmin + H * .99, chest_z + H * .12
sh_x, elbow_x, wrist_x, leg_x = W * .115, W * .29, W * .455, W * .105

bone("hips", (0, 0, hip_z), (0, 0, chest_z))
bone("spine", (0, 0, chest_z), (0, 0, neck_z), "hips", True)
bone("head", (0, 0, neck_z), (0, 0, top_z), "spine", True)
for s, tag in ((-1, "L"), (1, "R")):
    bone(f"shoulder.{tag}", (s * sh_x * .35, 0, sh_z), (s * sh_x, 0, sh_z), "spine")
    bone(f"upperarm.{tag}", (s * sh_x, 0, sh_z), (s * elbow_x, 0, sh_z), f"shoulder.{tag}", True)
    bone(f"forearm.{tag}", (s * elbow_x, 0, sh_z), (s * wrist_x, 0, sh_z), f"upperarm.{tag}", True)
    bone(f"thigh.{tag}", (s * leg_x, 0, hip_z), (s * leg_x, 0, zmin + H * .25), "hips")
    bone(f"shin.{tag}", (s * leg_x, 0, zmin + H * .25), (s * leg_x, 0, zmin + H * .045), f"thigh.{tag}", True)
    bone(f"foot.{tag}", (s * leg_x, 0, zmin + H * .045), (s * leg_x, -H * .09, zmin + H * .02), f"shin.{tag}", True)
bpy.ops.object.mode_set(mode="OBJECT")

# Pesos por distancia al segmento del hueso (rígido con mezcla en las juntas).
# Bone Heat falla en mallas generativas de una sola pieza, así que se calcula a mano:
# es determinista y para una armadura dura se ve mejor que un reparto difuso.
def distancia_a_segmento(p, a, b):
    ab = b - a
    den = ab.dot(ab)
    t = 0.0 if den == 0 else max(0.0, min(1.0, (p - a).dot(ab) / den))
    return (p - (a + ab * t)).length

segmentos = [(b.name, arm.matrix_world @ b.head_local, arm.matrix_world @ b.tail_local)
             for b in arm_data.bones]

mesh.vertex_groups.clear()
grupos = {n: mesh.vertex_groups.new(name=n) for n, _, _ in segmentos}
mw = mesh.matrix_world
for v in mesh.data.vertices:
    p = mw @ v.co
    ds = sorted(((distancia_a_segmento(p, a, b), n) for n, a, b in segmentos))[:2]
    (d1, n1), (d2, n2) = ds[0], ds[1]
    w1 = 1.0 / (d1 + 1e-4) ** 2
    w2 = 1.0 / (d2 + 1e-4) ** 2
    total = w1 + w2
    grupos[n1].add([v.index], w1 / total, "REPLACE")
    if n2 != n1:
        grupos[n2].add([v.index], w2 / total, "REPLACE")

mod = mesh.modifiers.new("Armature", "ARMATURE")
mod.object = arm
mesh.parent = arm
mesh.matrix_parent_inverse = arm.matrix_world.inverted()
print("MODS", [m.type for m in mesh.modifiers], "grupos", len(mesh.vertex_groups))

# Los brazos abajo viven en CADA clip, no en el reposo: hornear la pose con
# armature_apply deja el mesh en T y anula la rotación (el bind la compensa).
# Verificado en el navegador: el eje que baja el brazo es el Z local (el X no mueve
# el hueso, y el Y es torsión porque corre a lo largo del hueso).
BASE = {"upperarm.L": (0, 0, -72), "upperarm.R": (0, 0, 72),
        "forearm.L": (0, 0, -14), "forearm.R": (0, 0, 14)}
print("BASE", BASE)

# ------------------------------------------------------------------- clips
# Cada gesto es una acción con dos o tres claves; los huesos giran en local.
# Los valores de brazo son DELTAS sobre BASE (brazos abajo): sumar en vez de
# reemplazar es lo que evita que cualquier gesto devuelva al muñeco a la T-pose.
# Eje Z del brazo: sube hacia adelante / baja. Eje X: adelante-atrás tipo péndulo.
POSES = {
    "idle":     {"0.5": {"spine": (1, 0, 0), "head": (0, 0, -1)},
                 "1.0": {"spine": (2.6, 0, 0), "head": (-1, 0, 1)},
                 "1.6": {"spine": (3.4, 0, 0), "head": (-1.4, 0, 1.6)},
                 "2.4": {"spine": (1.2, 0, 0), "head": (0.4, 0, -0.6)},
                 "3.0": {"spine": (2.6, 0, 0), "head": (-1, 0, 1)}},
    "walk":     {"1.0": {"thigh.L": (26, 0, 0), "thigh.R": (-26, 0, 0), "shin.L": (-20, 0, 0),
                         "upperarm.L": (-14, 0, 0), "upperarm.R": (14, 0, 0)},
                 "2.0": {"thigh.L": (-26, 0, 0), "thigh.R": (26, 0, 0), "shin.R": (-20, 0, 0),
                         "upperarm.L": (14, 0, 0), "upperarm.R": (-14, 0, 0)},
                 "3.0": {"thigh.L": (26, 0, 0), "thigh.R": (-26, 0, 0), "shin.L": (-20, 0, 0),
                         "upperarm.L": (-14, 0, 0), "upperarm.R": (14, 0, 0)}},
    "run":      {"1.0": {"thigh.L": (48, 0, 0), "thigh.R": (-42, 0, 0), "shin.L": (-56, 0, 0), "shin.R": (-22, 0, 0),
                         "upperarm.L": (-36, 0, 0), "upperarm.R": (36, 0, 0), "spine": (16, 0, 0)},
                 "2.0": {"thigh.L": (-42, 0, 0), "thigh.R": (48, 0, 0), "shin.R": (-56, 0, 0), "shin.L": (-22, 0, 0),
                         "upperarm.L": (36, 0, 0), "upperarm.R": (-36, 0, 0), "spine": (16, 0, 0)},
                 "3.0": {"thigh.L": (48, 0, 0), "thigh.R": (-42, 0, 0), "shin.L": (-56, 0, 0), "shin.R": (-22, 0, 0),
                         "upperarm.L": (-36, 0, 0), "upperarm.R": (36, 0, 0), "spine": (16, 0, 0)}},
    # Trabajo = escribir en el tablero: brazos DEBAJO del hombro (base -72 + 40),
    # antebrazos doblados y alternancia izquierda/derecha. Antes sumaba +84 sobre
    # la base y dejaba los brazos en cruz, que es lo que hacía parecer un maniquí.
    "work":     {"0.4": {"upperarm.L": (0, 0, 40), "upperarm.R": (0, 0, -40),
                         "forearm.L": (0, 0, -46), "forearm.R": (0, 0, 58),
                         "spine": (7, 0, 0), "head": (6, 0, 0)},
                 "0.9": {"upperarm.L": (0, 0, 36), "upperarm.R": (0, 0, -44),
                         "forearm.L": (0, 0, -58), "forearm.R": (0, 0, 44),
                         "spine": (8, 0, 0), "head": (7, 0, -2)},
                 "1.4": {"upperarm.L": (0, 0, 44), "upperarm.R": (0, 0, -36),
                         "forearm.L": (0, 0, -44), "forearm.R": (0, 0, 58),
                         "spine": (7, 0, 0), "head": (6, 0, 2)},
                 "2.0": {"upperarm.L": (0, 0, 40), "upperarm.R": (0, 0, -40),
                         "forearm.L": (0, 0, -46), "forearm.R": (0, 0, 58),
                         "spine": (7, 0, 0), "head": (6, 0, 0)}},
    "repair":   {"1.0": {"thigh.L": (40, 0, 0), "thigh.R": (26, 0, 0), "shin.L": (-66, 0, 0), "shin.R": (-44, 0, 0),
                         "spine": (30, 0, 0), "upperarm.R": (0, 0, -56), "forearm.R": (0, 0, 54)},
                 "1.6": {"thigh.L": (40, 0, 0), "thigh.R": (26, 0, 0), "shin.L": (-66, 0, 0), "shin.R": (-44, 0, 0),
                         "spine": (34, 0, 0), "upperarm.R": (0, 0, -44), "forearm.R": (0, 0, 68)},
                 "2.2": {"thigh.L": (40, 0, 0), "thigh.R": (26, 0, 0), "shin.L": (-66, 0, 0), "shin.R": (-44, 0, 0),
                         "spine": (30, 0, 0), "upperarm.R": (0, 0, -56), "forearm.R": (0, 0, 54)}},
    "attack":   {"1.0": {"upperarm.R": (0, 0, -112), "forearm.R": (0, 0, -18), "spine": (0, 0, 24), "thigh.R": (-14, 0, 0)},
                 "1.4": {"upperarm.R": (0, 0, -30), "forearm.R": (0, 0, 12), "spine": (0, 0, -28), "thigh.R": (18, 0, 0)},
                 "2.0": {"upperarm.R": (0, 0, -112), "forearm.R": (0, 0, -18), "spine": (0, 0, 24)}},
    "defend":   {"1.0": {"upperarm.L": (0, 0, 76), "upperarm.R": (0, 0, -76),
                         "forearm.L": (0, 0, -78), "forearm.R": (0, 0, 78),
                         "spine": (-12, 0, 0), "thigh.L": (20, 0, 0), "thigh.R": (20, 0, 0),
                         "shin.L": (-30, 0, 0), "shin.R": (-30, 0, 0)}},
    "hit":      {"1.0": {"spine": (-28, 0, 0), "head": (-24, 0, 0),
                         "upperarm.L": (0, 0, -34), "upperarm.R": (0, 0, 34)},
                 "1.4": {"spine": (-14, 0, 0), "head": (-10, 0, 0),
                         "upperarm.L": (0, 0, -18), "upperarm.R": (0, 0, 18)},
                 "2.0": {"spine": (0, 0, 0), "head": (0, 0, 0)}},
    "die":      {"1.0": {"spine": (-18, 0, 0), "thigh.L": (12, 0, 0), "thigh.R": (12, 0, 0)},
                 "1.8": {"hips": (-80, 0, 0), "spine": (-16, 0, 0),
                         "upperarm.L": (0, 0, -46), "upperarm.R": (0, 0, 46),
                         "thigh.L": (26, 0, 0), "thigh.R": (-16, 0, 0)}},
    "spawn":    {"0.6": {"spine": (-4, 0, 0), "upperarm.L": (0, 0, 16), "upperarm.R": (0, 0, -16)},
                 "1.4": {"spine": (1, 0, 0), "upperarm.L": (0, 0, -4), "upperarm.R": (0, 0, 4)},
                 "2.0": {"spine": (0, 0, 0)}},
}
LARGO = {"idle": 3.0, "walk": 3.0, "run": 3.0, "repair": 2.0, "work": 2.0,
         "attack": 2.0, "defend": 1.0, "hit": 2.0, "die": 1.8, "spawn": 2.0}

bpy.ops.object.mode_set(mode="POSE")
arm.animation_data_create()
for nombre, claves in POSES.items():
    act = bpy.data.actions.new(nombre)
    act.use_fake_user = True
    arm.animation_data.action = act
    for f, huesos in claves.items():
        frame = int(round(float(f) * 24))
        mezcla = dict(BASE)
        for b, (rx, ry, rz) in huesos.items():
            base = BASE.get(b)
            mezcla[b] = ((base[0] + rx, base[1] + ry, base[2] + rz) if base else (rx, ry, rz))
        for nombre_hueso, (rx, ry, rz) in mezcla.items():
            pb = arm.pose.bones.get(nombre_hueso)
            if not pb:
                print("!! hueso inexistente", nombre_hueso); continue
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (R(rx), R(ry), R(rz))
            pb.keyframe_insert("rotation_euler", frame=frame)
    act.frame_range  # fuerza recálculo
arm.animation_data.action = None
bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.export_scene.gltf(
    filepath=DST,
    export_format="GLB",
    use_selection=False,
    export_apply=False,          # con True el skin se pierde
    export_skins=True,
    export_animations=True,
    export_animation_mode="ACTIONS",
    export_bake_animation=False,
    export_yup=True,
)
print("EXPORTADO", DST, os.path.getsize(DST), "acciones", len(bpy.data.actions))
