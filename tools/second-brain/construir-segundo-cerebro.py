"""Construye el GLB final 'segundo-cerebro.glb' a partir del export crudo de
Tripo Studio: reorienta, reescala y rehace el hueco de la base, afina y recentra
el anillo, recorta la parte baja, separa materiales cuerpo/acento/detalle, agrega
la placa frontal y las tiras de acento, y recompone la textura (atlas 1024x768 +
franja de placa 1024x256 = 1024x1024) sin cian horneado.

Uso: blender --background --python tools/second-brain/construir-segundo-cerebro.py
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DIR = "/Users/hermes/Desarrollos/nexus-hq/tools/second-brain"
SRC = os.path.join(DIR, "segundo-cerebro-tripo.glb")
DST = os.path.join(DIR, "segundo-cerebro.glb")
SCRATCH = "/Users/hermes/.hermes/profiles/videojuegos/cache/scratch"
TEX_ORIG = os.path.join(SCRATCH, "sb-tex.jpg")
LABEL_PNG = os.path.join(SCRATCH, "sb-label.png")
TEX_PNG = os.path.join(SCRATCH, "sb-final-tex.png")

# -------- parametros del contrato --------
BASE_D = 5.2
BASE_H = 0.55
HOLE_R = 1.75
RING_CY = 1.9
RING_R_IN = 1.95
RING_R_OUT = 2.23
RING_DEPTH = 0.30
RING_ZCUT = BASE_H
PLATE_W, PLATE_H, PLATE_T = 1.36, 0.34, 0.10
PLATE_Z0 = 0.14
UV_V_SCALE = 0.75

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
assert len(objs) == 1, objs
raw = objs[0]
bpy.context.view_layer.objects.active = raw
raw.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = raw.data
print("RAW verts", len(me.vertices), "polys", len(me.polygons))

img_o = bpy.data.images.load(TEX_ORIG)
W, H = img_o.size
px = np.array(img_o.pixels[:], dtype=np.float32).reshape(H, W, 4)
rgb = px[:, :, :3]

def sample(uv):
    x = min(W - 1, max(0, int(uv.x * W)))
    y = min(H - 1, max(0, int(uv.y * H)))
    return rgb[y, x]

def is_gold(c):
    r, g, b = float(c[0]), float(c[1]), float(c[2])
    return r > 0.40 and (r - b) > 0.20 and (g - b) > 0.10 and g < r * 0.92

bm = bmesh.new(); bm.from_mesh(me)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvlay = bm.loops.layers.uv.active

ring_pts = []
for f in bm.faces:
    c = f.calc_center_median()
    if c.z > 0.118:
        for v in f.verts:
            ring_pts.append((v.co.y, v.co.z))
ring_pts = np.array(ring_pts)
def fit_center(pts):
    A = np.stack([2*pts[:,0], 2*pts[:,1], np.ones(len(pts))], 1)
    b = pts[:,0]**2 + pts[:,1]**2
    s = np.linalg.lstsq(A, b, rcond=None)[0]
    cy, cz, cc = s
    return cy, cz, math.sqrt(cc + cy*cy + cz*cz)
cy, cz, R0 = fit_center(ring_pts)
rs = np.hypot(ring_pts[:,0]-cy, ring_pts[:,1]-cz)
rp = ring_pts[(rs > 0.32) & (rs < 0.48)]
cy, cz, R0 = fit_center(rp)
print("FIT anillo raw center y=%.4f z=%.4f R=%.4f" % (cy, cz, R0))

def face_is_ring(c):
    return abs(c.x) < 0.14 and (c.z > 0.125 or (c.z > 0.095 and abs(c.y) < 0.16))

todel = [f for f in bm.faces if math.hypot(f.calc_center_median().y - cy, f.calc_center_median().z - cz) < 0.30]
print("caras barra interior borradas:", len(todel))
bmesh.ops.delete(bm, geom=todel, context='FACES')

counts = [0, 0, 0]
for f in bm.faces:
    cols = [sample(l[uvlay].uv) for l in f.loops]
    ng = sum(1 for c in cols if is_gold(c))
    mi = 2 if ng * 2 > len(cols) else 0
    f.material_index = mi
    counts[mi] += 1
print("caras material cuerpo/acento/detalle:", counts)
bm.to_mesh(me); bm.free()

def copy_obj(src, name):
    o = src.copy(); o.data = src.data.copy(); o.name = name; o.data.name = name
    bpy.context.scene.collection.objects.link(o)
    return o

obj_base = copy_obj(raw, "base")
obj_aro = copy_obj(raw, "aro")

def trim_object(o, keep_ring, merge_dist=0.0002):
    bm = bmesh.new(); bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    todel = []
    for f in bm.faces:
        c = f.calc_center_median()
        if face_is_ring(c) != keep_ring:
            todel.append(f)
    bmesh.ops.delete(bm, geom=todel, context='FACES')
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=merge_dist)
    bm.to_mesh(o.data); bm.free()

trim_object(obj_base, False)
trim_object(obj_aro, True)
bpy.data.objects.remove(raw, do_unlink=True)

# -------- anillo --------
bm = bmesh.new(); bm.from_mesh(obj_aro.data)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvlay = bm.loops.layers.uv.active
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
xc = (min(xs) + max(xs)) / 2
thick_raw = max(xs) - min(xs)
ky = RING_DEPTH / thick_raw
print("ARO raw verts %d x %.3f..%.3f espesor %.3f ky %.3f z %.3f..%.3f" % (
    len(bm.verts), min(xs), max(xs), thick_raw, ky, min(zs), max(zs)))
R_LO, R_HI = 0.334, 0.430
for v in bm.verts:
    x, y, z = v.co
    u = y - cy; w = z - cz
    r = math.hypot(u, w)
    th = math.atan2(w, u)
    rn = RING_R_IN + (r - R_LO) * ((RING_R_OUT - RING_R_IN) / (R_HI - R_LO))
    rn = min(RING_R_OUT, max(RING_R_IN, rn))
    v.co = (rn * math.cos(th), -(x - xc) * ky, RING_CY + rn * math.sin(th))
geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5,
                       plane_co=(0, 0, RING_ZCUT), plane_no=(0, 0, 1),
                       clear_inner=True, clear_outer=False)
edges = [e for e in bm.edges if e.is_boundary]
if edges:
    bmesh.ops.holes_fill(bm, edges=edges, sides=0)
for f in bm.faces:
    for l in f.loops:
        l[uvlay].uv.y *= UV_V_SCALE
# tiras de acento en la cara frontal del anillo, conformadas por raycast
bvh_aro = BVHTree.FromBMesh(bm)
def ring_front_y(x, z):
    hit = bvh_aro.ray_cast(Vector((x, -1.0, z)), Vector((0, 1, 0)))
    if hit[0] is not None:
        return hit[0].y - 0.004
    return -(RING_DEPTH / 2) - 0.004
th_start, th_end = math.radians(-34), math.radians(214)
nseg = 13
step = (th_end - th_start) / nseg
r_i, r_o = 1.985, 2.075
for k in range(nseg):
    a0 = th_start + k * step + math.radians(2.0)
    a1 = a0 + math.radians(10.5)
    co = [(r_i * math.cos(a0), RING_CY + r_i * math.sin(a0)),
          (r_i * math.cos(a1), RING_CY + r_i * math.sin(a1)),
          (r_o * math.cos(a1), RING_CY + r_o * math.sin(a1)),
          (r_o * math.cos(a0), RING_CY + r_o * math.sin(a0))]
    vs_st = [bm.verts.new((x, ring_front_y(x, z), z)) for (x, z) in co]
    f = bm.faces.new(vs_st)
    f.normal_update()
    if f.normal.y > 0:
        f.normal_flip()
    f.material_index = 1
    for l in f.loops:
        l[uvlay].uv = Vector((0.5, 0.5))
bmesh.ops.triangulate(bm, faces=list(bm.faces))
tris_aro = sum(len(f.verts) - 2 for f in bm.faces)
print("ARO tris", tris_aro)
bm.to_mesh(obj_aro.data); bm.free()
obj_aro.data.validate()

# -------- base --------
bm = bmesh.new(); bm.from_mesh(obj_base.data)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvlay = bm.loops.layers.uv.active
def raw_r(v): return math.hypot(v.co.x, v.co.y)
todel = [f for f in bm.faces if max(raw_r(v) for v in f.verts) < 0.31]
print("BASE caras tapa/pared vieja borradas:", len(todel))
bmesh.ops.delete(bm, geom=todel, context='FACES')
bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0002)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
xs = [v.co.x for v in bm.verts]; ys = [v.co.y for v in bm.verts]; zs = [v.co.z for v in bm.verts]
x0, x1 = min(xs), max(xs); y0, y1 = min(ys), max(ys); z0, z1 = min(zs), max(zs)
print("BASE raw bbox x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f verts %d" % (x0,x1,y0,y1,z0,z1,len(bm.verts)))
cx_b = (x0 + x1) / 2; cy_b = (y0 + y1) / 2
sx = BASE_D / (y1 - y0); sy = BASE_D / (x1 - x0); sz = BASE_H / (z1 - z0)
for v in bm.verts:
    x, y, z = v.co
    nx = -(y - cy_b) * sx
    ny = (x - cx_b) * sy
    nz = (z - z0) * sz
    r = math.hypot(nx, ny)
    if r < HOLE_R:
        if r < 1e-6:
            nx, ny = HOLE_R, 0.0
        else:
            k = HOLE_R / r
            nx *= k; ny *= k
    v.co = (nx, ny, nz)
wall = 0
for f in bm.faces:
    rs = [math.hypot(v.co.x, v.co.y) for v in f.verts]
    if max(rs) < 1.78:
        for l in f.loops:
            l[uvlay].uv = Vector((0.80, 0.15))
        f.material_index = 0
        wall += 1
print("BASE caras borde hueco:", wall)
for f in bm.faces:
    for l in f.loops:
        l[uvlay].uv.y *= UV_V_SCALE
# tiras de acento en la corona superior de la base (anillo r 1.86..1.94), conformadas por raycast
bvh_base = BVHTree.FromBMesh(bm)
def base_top_z(x, y):
    hit = bvh_base.ray_cast(Vector((x, y, 2.0)), Vector((0, 0, -1)))
    return (hit[0].z + 0.004) if hit[0] is not None else (BASE_H - 0.01)
acc_faces = 0
nseg_a = 6
for k in range(8):
    ang_c = math.radians(22.5 + 45 * k)
    da = math.radians(9.0)
    rows = []
    for j in range(nseg_a + 1):
        aa = ang_c - da + (2 * da) * j / nseg_a
        pair = []
        for rr in (1.86, 1.94):
            x, y = rr * math.cos(aa), rr * math.sin(aa)
            pair.append(bm.verts.new((x, y, base_top_z(x, y))))
        rows.append(pair)
    for j in range(nseg_a):
        a_in, a_out = rows[j]
        b_in, b_out = rows[j + 1]
        f = bm.faces.new((a_in, b_in, b_out, a_out))
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
        f.material_index = 1
        for l in f.loops:
            l[uvlay].uv = Vector((0.5, 0.5))
        acc_faces += 1
print("BASE caras acento (corona):", acc_faces)
bmesh.ops.triangulate(bm, faces=list(bm.faces))
tris_base = sum(len(f.verts) - 2 for f in bm.faces)
print("BASE tris (sin placa)", tris_base)
bm.to_mesh(obj_base.data); bm.free()
obj_base.data.validate()

# -------- placa frontal (-Y) --------
bm = bmesh.new(); bm.from_mesh(obj_base.data)
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
uvlay = bm.loops.layers.uv.active
ys_b = [v.co.y for v in bm.verts]
front_y = min(ys_b)
print("FRONT_Y base", front_y)
x_a, x_b = -PLATE_W/2, PLATE_W/2
y_back, y_front = front_y + PLATE_T, front_y
z_lo, z_hi = PLATE_Z0, PLATE_Z0 + PLATE_H
vs = {}
for sx_ in (0, 1):
    for sy_ in (0, 1):
        for sz_ in (0, 1):
            vs[(sx_, sy_, sz_)] = bm.verts.new((x_b if sx_ else x_a, y_back if sy_ else y_front, z_hi if sz_ else z_lo))
def add_face(keys, uvs):
    f = bm.faces.new([vs[k] for k in keys])
    f.material_index = 0
    for l, uv in zip(f.loops, uvs):
        l[uvlay].uv = Vector(uv)
DARK = (0.50, 0.78)
add_face([(0,0,0),(1,0,0),(1,0,1),(0,0,1)], [(0.0,0.75),(1.0,0.75),(1.0,1.0),(0.0,1.0)])
add_face([(1,1,0),(0,1,0),(0,1,1),(1,1,1)], [DARK]*4)
add_face([(0,1,0),(0,0,0),(0,0,1),(0,1,1)], [DARK]*4)
add_face([(1,0,0),(1,1,0),(1,1,1),(1,0,1)], [DARK]*4)
add_face([(0,0,1),(1,0,1),(1,1,1),(0,1,1)], [DARK]*4)
add_face([(0,1,0),(1,1,0),(1,0,0),(0,0,0)], [DARK]*4)
bmesh.ops.triangulate(bm, faces=list(bm.faces))
tris_base2 = sum(len(f.verts) - 2 for f in bm.faces)
print("BASE tris con placa", tris_base2)
bm.to_mesh(obj_base.data); bm.free()
obj_base.data.validate()

# -------- textura final --------
work = rgb.copy()
r_, g_, b_ = work[:,:,0], work[:,:,1], work[:,:,2]
cyan_mask = (b_ > 0.30) & (g_ > 0.30) & ((b_ - r_) > 0.15) & ((g_ - r_) > 0.09)
print("pixeles cian desaturados: %d (%.2f%%)" % (int(cyan_mask.sum()), 100*cyan_mask.mean()))
lum = 0.2126*r_ + 0.7152*g_ + 0.0722*b_
for c, k in enumerate((0.78, 0.85, 0.95)):
    ch = work[:,:,c]
    ch[cyan_mask] = np.clip(0.10 + lum[cyan_mask] * 0.28, 0, 1) * k
src_rows = (np.arange(768) * (H / 768.0)).astype(int)
atlas768 = work[src_rows, :, :]
lab_img = bpy.data.images.load(LABEL_PNG)
LW, LH = lab_img.size
lab = np.array(lab_img.pixels[:], dtype=np.float32).reshape(LH, LW, 4)[:, :, :3]
lab_r = (np.arange(256) * (LH / 256.0)).astype(int)
lab256 = lab[lab_r, :, :]
new = np.zeros((1024, 1024, 4), dtype=np.float32)
new[0:768, :, :3] = atlas768
new[768:1024, :, :3] = lab256
new[:, :, 3] = 1.0
out_img = bpy.data.images.new("segundo-cerebro-basecolor", 1024, 1024, alpha=False)
out_img.pixels = new.reshape(-1)
out_img.filepath_raw = TEX_PNG
out_img.file_format = 'PNG'
out_img.save()
img_atlas = bpy.data.images.load(TEX_PNG)
img_atlas.pack()

# -------- materiales --------
def make_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; return m

mat_cuerpo = make_mat("cuerpo")
nt = mat_cuerpo.node_tree
bsdf = nt.nodes.get("Principled BSDF")
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img_atlas
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Metallic"].default_value = 0.45
bsdf.inputs["Roughness"].default_value = 0.55

mat_acento = make_mat("acento")
bsdf = mat_acento.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.25, 0.92, 1.0, 1.0)
bsdf.inputs["Metallic"].default_value = 0.0
bsdf.inputs["Roughness"].default_value = 0.40
for nm in ("Emission Color", "Emission"):
    if nm in bsdf.inputs:
        bsdf.inputs[nm].default_value = (0.12, 0.80, 0.95, 1.0)
        break
if "Emission Strength" in bsdf.inputs:
    bsdf.inputs["Emission Strength"].default_value = 1.0

mat_detalle = make_mat("detalle")
bsdf = mat_detalle.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Base Color"].default_value = (0.82, 0.60, 0.22, 1.0)
bsdf.inputs["Metallic"].default_value = 0.85
bsdf.inputs["Roughness"].default_value = 0.30

for o in (obj_base, obj_aro):
    saved = [p.material_index for p in o.data.polygons]
    o.data.materials.clear()
    o.data.materials.append(mat_cuerpo)
    o.data.materials.append(mat_acento)
    o.data.materials.append(mat_detalle)
    for p, mi in zip(o.data.polygons, saved):
        p.material_index = mi if mi in (0, 1, 2) else 0
        p.use_smooth = True

# -------- jerarquia --------
root = bpy.data.objects.new("contenedor", None)
bpy.context.scene.collection.objects.link(root)
obj_base.name = "base"; obj_base.data.name = "base"
obj_aro.name = "aro"; obj_aro.data.name = "aro"
for o in (obj_base, obj_aro):
    o.parent = root
    o.matrix_parent_inverse.identity()

def stats(o):
    o.data.calc_loop_triangles()
    xs = [v.co.x for v in o.data.vertices]; ys = [v.co.y for v in o.data.vertices]; zs = [v.co.z for v in o.data.vertices]
    return len(o.data.loop_triangles), (round(min(xs),3), round(max(xs),3)), (round(min(ys),3), round(max(ys),3)), (round(min(zs),3), round(max(zs),3))
for o in (obj_base, obj_aro):
    print("STATS", o.name, stats(o))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SCRATCH, "sb-build.blend"))
bpy.ops.export_scene.gltf(
    filepath=DST,
    export_format='GLB',
    export_yup=True,
    export_apply=True,
    export_texcoords=True,
    export_normals=True,
    export_materials='EXPORT',
    export_image_format='JPEG',
    export_jpeg_quality=88,
    export_animations=False,
    export_extras=False,
)
print("EXPORTADO", DST, os.path.getsize(DST))
