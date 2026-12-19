"""Low-level mesh construction helpers.

Everything here is plain bpy/bmesh: boxes, extruded outlines, cylinders and a
MeshBuilder that merges many pieces into one mesh, so repeated facade elements
cost one object instead of thousands.  Faces can carry two UV layers:

* ``UVMap``  - metric / 0-1 coordinates used by shaders (panel joints, mullion grid)
* ``cell``   - a constant (column, floor) id per window used for per-window random
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector


# ---------------------------------------------------------------------------
# outlines (2D, counter-clockwise)
# ---------------------------------------------------------------------------
def rounded_rect(w, d, r, seg=8, cx=0.0, cy=0.0, radii=None):
    """Rectangle w x d centred on (cx, cy) with rounded corners."""
    radii = radii or {}
    hw, hd = w / 2.0, d / 2.0
    corners = (
        ("ne", hw, hd, 0.0),
        ("nw", -hw, hd, 90.0),
        ("sw", -hw, -hd, 180.0),
        ("se", hw, -hd, 270.0),
    )
    pts = []
    for name, sx, sy, start in corners:
        cr = float(radii.get(name, r))
        if cr <= 1e-6:
            pts.append((cx + sx, cy + sy))
            continue
        ccx = cx + sx - math.copysign(cr, sx)
        ccy = cy + sy - math.copysign(cr, sy)
        n = max(seg, 1)
        for i in range(n + 1):
            a = math.radians(start + 90.0 * i / n)
            pts.append((ccx + cr * math.cos(a), ccy + cr * math.sin(a)))
    return _dedupe(pts)


def _dedupe(pts, eps=1e-6):
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > eps or abs(p[1] - out[-1][1]) > eps):
            out.append((float(p[0]), float(p[1])))
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) < eps and abs(out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def rect(x0, y0, x1, y1):
    return [(x1, y1), (x0, y1), (x0, y0), (x1, y0)]


def perimeter(pts):
    n = len(pts)
    return sum(math.dist(pts[i], pts[(i + 1) % n]) for i in range(n))


def sample_outline(pts, s):
    """Point / tangent / outward normal at arc length ``s`` of a closed CCW outline."""
    n = len(pts)
    total = perimeter(pts)
    s %= total
    acc = 0.0
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        ln = math.dist(a, b)
        if acc + ln >= s:
            t = (s - acc) / max(ln, 1e-9)
            tx, ty = (b[0] - a[0]) / max(ln, 1e-9), (b[1] - a[1]) / max(ln, 1e-9)
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (tx, ty), (ty, -tx)
        acc += ln
    a, b = pts[0], pts[1]
    ln = max(math.dist(a, b), 1e-9)
    tx, ty = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
    return a, (tx, ty), (ty, -tx)


# ---------------------------------------------------------------------------
# raw vertex / face lists
# ---------------------------------------------------------------------------
def box_verts(x0, y0, x1, y1, z0, z1):
    v = [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
    ]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def oriented_box(center, tangent, normal, w, d, h, z_base=None, w_top=None, d_top=None):
    """Box of width ``w`` along ``tangent`` and depth ``d`` along the outward
    ``normal`` growing away from the wall plane; height ``h``.  ``w_top`` /
    ``d_top`` taper the top (used for the crown fins)."""
    cx, cy = center[0], center[1]
    z0 = center[2] if z_base is None else z_base
    z1 = z0 + h
    wt = w if w_top is None else w_top
    dt = d if d_top is None else d_top
    tx, ty = tangent
    nx, ny = normal

    def ring(width, depth):
        hw = width / 2.0
        return [
            (cx - tx * hw, cy - ty * hw),
            (cx + tx * hw, cy + ty * hw),
            (cx + tx * hw + nx * depth, cy + ty * hw + ny * depth),
            (cx - tx * hw + nx * depth, cy - ty * hw + ny * depth),
        ]

    b = ring(w, d)
    t = ring(wt, dt)
    v = [(x, y, z0) for x, y in b] + [(x, y, z1) for x, y in t]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return v, f


def prism_verts(outline, z0, z1):
    n = len(outline)
    v = [(x, y, z0) for x, y in outline] + [(x, y, z1) for x, y in outline]
    f = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    for i in range(n):
        j = (i + 1) % n
        f.append((i, j, n + j, n + i))
    return v, f


def cylinder_verts(cx, cy, r, z0, z1, seg=24, r_top=None, cap=True):
    """Cylinder / truncated cone with its own cap vertices (clean normals)."""
    rt = r if r_top is None else r_top
    v, f = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        v.append((cx + r * c, cy + r * s, z0))
        v.append((cx + rt * c, cy + rt * s, z1))
    for i in range(seg):
        j = (i + 1) % seg
        f.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
    if cap:
        b = len(v)
        for i in range(seg):
            a = 2 * math.pi * i / seg
            c, s = math.cos(a), math.sin(a)
            v.append((cx + r * c, cy + r * s, z0))
            v.append((cx + rt * c, cy + rt * s, z1))
        f.append(tuple(b + 2 * i for i in range(seg - 1, -1, -1)))
        f.append(tuple(b + 2 * i + 1 for i in range(seg)))
    return v, f


def sphere_verts(cx, cy, cz, r, seg=16, rings=10, sx=1.0, sy=1.0, sz=1.0):
    v, f = [], []
    for j in range(rings + 1):
        phi = math.pi * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            v.append((cx + r * sx * math.sin(phi) * math.cos(a),
                      cy + r * sy * math.sin(phi) * math.sin(a),
                      cz + r * sz * math.cos(phi)))
    for j in range(rings):
        for i in range(seg):
            i2 = (i + 1) % seg
            f.append((j * seg + i, j * seg + i2, (j + 1) * seg + i2, (j + 1) * seg + i))
    return v, f


def pyramid_verts(cx, cy, half, z0, z1):
    v = [(cx - half, cy - half, z0), (cx + half, cy - half, z0), (cx + half, cy + half, z0), (cx - half, cy + half, z0), (cx, cy, z1)]
    f = [(3, 2, 1, 0), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return v, f


# ---------------------------------------------------------------------------
# mesh builder
# ---------------------------------------------------------------------------
class MeshBuilder:
    """Accumulates raw vertex / face lists (+ optional per-face UVs) into one mesh."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.mat = []
        self.uv = []
        self.cell = []

    def add(self, verts, faces, mat=0, uvs=None, cell=None, matrix=None):
        base = len(self.verts)
        if matrix is None:
            self.verts.extend(tuple(v) for v in verts)
        else:
            self.verts.extend(tuple(matrix @ Vector(v)) for v in verts)
        for k, f in enumerate(faces):
            self.faces.append(tuple(base + i for i in f))
            self.mat.append(mat)
            self.uv.append(uvs[k] if uvs else None)
            self.cell.append(cell)
        return self

    def box(self, x0, y0, x1, y1, z0, z1, mat=0):
        v, f = box_verts(x0, y0, x1, y1, z0, z1)
        return self.add(v, f, mat=mat)

    def obox(self, origin, tangent, normal, w, d, h, mat=0, z_base=None, w_top=None, d_top=None):
        v, f = oriented_box(origin, tangent, normal, w, d, h, z_base, w_top, d_top)
        return self.add(v, f, mat=mat)

    def prism(self, outline, z0, z1, mat=0):
        v, f = prism_verts(outline, z0, z1)
        return self.add(v, f, mat=mat)

    def cylinder(self, cx, cy, r, z0, z1, seg=24, mat=0, r_top=None):
        v, f = cylinder_verts(cx, cy, r, z0, z1, seg, r_top)
        return self.add(v, f, mat=mat)

    def quad(self, p0, p1, p2, p3, mat=0, uvs=None, cell=None):
        return self.add([p0, p1, p2, p3], [(0, 1, 2, 3)], mat=mat,
                        uvs=[uvs] if uvs else None, cell=cell)

    def build(self, name, collection=None, materials=(), smooth_angle=None, bevel=None,
              box_uv=False):
        return make_object(
            name, self.verts, self.faces, collection, materials,
            smooth_angle=smooth_angle, bevel=bevel, mat_index=self.mat,
            uvs=self.uv, cells=self.cell, box_uv=box_uv,
        )


def make_object(name, verts, faces, collection=None, materials=(), smooth_angle=None,
                bevel=None, mat_index=None, uvs=None, cells=None, box_uv=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    if len(me.polygons) != len(faces):
        raise RuntimeError('%s: %d faces requested, %d created' % (name, len(faces), len(me.polygons)))
    if mat_index is not None:
        for p, mi in zip(me.polygons, mat_index):
            p.material_index = mi
    me.update()
    for m in materials:
        me.materials.append(m)

    # UV layer "UVMap": explicit per-face uvs or a box projection in metres
    need_uv = box_uv or any(u is not None for u in (uvs or []))
    if need_uv:
        layer = me.uv_layers.new(name="UVMap")
        for p in me.polygons:
            fu = uvs[p.index] if (uvs and p.index < len(uvs)) else None
            for k, li in enumerate(p.loop_indices):
                if fu is not None:
                    layer.data[li].uv = fu[k]
                else:
                    layer.data[li].uv = _box_uv(me.vertices[me.loops[li].vertex_index].co, p.normal)
    if cells is not None and any(c is not None for c in cells):
        layer2 = me.uv_layers.new(name="cell")
        for p in me.polygons:
            c = cells[p.index]
            for li in p.loop_indices:
                layer2.data[li].uv = (float(c[0]), float(c[1])) if c else (0.0, 0.0)

    if bevel:
        bevel_mesh(me, **bevel)
    if smooth_angle is not None:
        shade_smooth_by_angle(me, smooth_angle)
    me.validate(verbose=False)
    obj = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def _box_uv(co, normal):
    ax, ay, az = abs(normal.x), abs(normal.y), abs(normal.z)
    if az >= ax and az >= ay:
        return (co.x, co.y)
    if ax >= ay:
        return (co.y, co.z)
    return (co.x, co.z)


def shade_smooth_by_angle(me, angle_deg=30.0):
    """Smooth faces; edges sharper than ``angle_deg`` stay crisp."""
    bm = bmesh.new()
    bm.from_mesh(me)
    thr = math.radians(angle_deg)
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        e.smooth = len(e.link_faces) == 2 and e.calc_face_angle(0.0) <= thr
    bm.to_mesh(me)
    bm.free()
    me.update()


def bevel_mesh(me, width=0.05, segments=2, angle_deg=30.0):
    bm = bmesh.new()
    bm.from_mesh(me)
    thr = math.radians(angle_deg)
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thr]
    if edges:
        bmesh.ops.bevel(
            bm, geom=edges, offset=width, offset_type='OFFSET', segments=segments,
            profile=0.5, affect='EDGES', clamp_overlap=True, miter_outer='MITER_ARC',
        )
    bm.to_mesh(me)
    bm.free()
    me.update()


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def instance_mesh(name, mesh, collection, location=(0, 0, 0), rotation=0.0, scale=1.0, parent=None):
    """Linked duplicate: many objects sharing one mesh datablock."""
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    obj.location = location
    obj.rotation_euler = (0.0, 0.0, rotation)
    if isinstance(scale, (int, float)):
        obj.scale = (scale, scale, scale)
    else:
        obj.scale = scale
    if parent is not None:
        obj.parent = parent
    return obj


def reset_scene():
    """Empty the file (used when building from the GUI startup scene)."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras,
                  bpy.data.curves, bpy.data.images, bpy.data.node_groups, bpy.data.worlds):
        for item in list(block):
            if item.users == 0:
                block.remove(item)
