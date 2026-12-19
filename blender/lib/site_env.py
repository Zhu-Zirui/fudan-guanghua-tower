"""Site around Guanghua Tower: the front lawn, walkways, Handan Road, trees, lamps
and a low-poly campus backdrop.  Ground level equals the lawn (z = -2.6)."""
import math
import random

import bpy

import building as B
from geom import MeshBuilder, cylinder_verts, instance_mesh, sphere_verts

Z = B.Z_LAWN
STAIR_END = 23.6 + B.STAIR_RUN                 # 31.6 north foot of the grand stair
X_HALF = B.WING_X0 + 2 * B.WING_W + 1.5        # 128.4 outer edge of stylobate / stair
LAWN_X = 150.0
LAWN_Y0, LAWN_Y1 = 44.0, 158.0
FENCE_Y = 158.3
SIDEWALK_Y0, SIDEWALK_Y1 = 158.6, 163.5
ROAD_Y0, ROAD_Y1 = 163.5, 170.5
SIDEWALK2_Y1 = 174.5
BAR_Y = -78.0


# ---------------------------------------------------------------- trees
def _basis(d):
    dx, dy, dz = d
    n = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    dx, dy, dz = dx / n, dy / n, dz / n
    hx, hy, hz = (0.0, 0.0, 1.0) if abs(dz) < 0.9 else (1.0, 0.0, 0.0)
    px, py, pz = dy * hz - dz * hy, dz * hx - dx * hz, dx * hy - dy * hx
    pn = math.sqrt(px * px + py * py + pz * pz)
    px, py, pz = px / pn, py / pn, pz / pn
    qx, qy, qz = dy * pz - dz * py, dz * px - dx * pz, dx * py - dy * px
    return (px, py, pz), (qx, qy, qz)


def _tube(mb, p0, p1, r0, r1, seg=8, mat=0):
    (px, py, pz), (qx, qy, qz) = _basis((p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]))
    verts, faces = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        verts.append((p0[0] + r0 * (px * c + qx * s), p0[1] + r0 * (py * c + qy * s), p0[2] + r0 * (pz * c + qz * s)))
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        verts.append((p1[0] + r1 * (px * c + qx * s), p1[1] + r1 * (py * c + qy * s), p1[2] + r1 * (pz * c + qz * s)))
    for i in range(seg):
        j = (i + 1) % seg
        faces.append((i, j, seg + j, seg + i))
    faces.append(tuple(range(seg - 1, -1, -1)))
    faces.append(tuple(range(seg, 2 * seg)))
    mb.add(verts, faces, mat=mat)


def _lumpy(x, y, z, r, rnd, seg=16, rings=10, lump=0.14):
    """Ellipsoid with a smooth pseudo-noise displacement so crowns are not lollipops."""
    sx, sy, sz = rnd.uniform(0.9, 1.2), rnd.uniform(0.9, 1.2), rnd.uniform(0.7, 0.95)
    ph = rnd.uniform(0, 6.28)
    verts, faces = [], []
    for j in range(rings + 1):
        phi = math.pi * j / rings
        for i in range(seg):
            a = 2 * math.pi * i / seg
            k = 1.0 + lump * (math.sin(3 * a + ph) * math.sin(2 * phi) + 0.6 * math.sin(5 * a + 2 * phi + ph)
                              + 0.4 * math.cos(7 * a - 3 * phi))
            verts.append((x + r * k * sx * math.sin(phi) * math.cos(a),
                          y + r * k * sy * math.sin(phi) * math.sin(a),
                          z + r * k * sz * math.cos(phi)))
    for j in range(rings):
        for i in range(seg):
            i2 = (i + 1) % seg
            faces.append((j * seg + i, j * seg + i2, (j + 1) * seg + i2, (j + 1) * seg + i))
    return verts, faces


def tree_mesh(name, materials, seed, scale=1.0):
    """Plane-tree-like tree: trunk, five branches, lumpy crown.  mat 0 = bark, 1 = leaves."""
    rnd = random.Random(seed)
    mb = MeshBuilder()
    s = scale
    h = rnd.uniform(4.0, 4.8) * s
    mb.add(*cylinder_verts(0, 0, 0.42 * s, 0.0, 0.6 * s, seg=10, r_top=0.32 * s), mat=0)
    _tube(mb, (0, 0, 0.5 * s), (0, 0, h), 0.32 * s, 0.22 * s, seg=10, mat=0)
    tips = []
    for i in range(5):
        a = 2 * math.pi * i / 5 + rnd.uniform(-0.35, 0.35)
        tilt = rnd.uniform(0.45, 0.8)
        L = rnd.uniform(3.0, 4.2) * s
        p0 = (0, 0, h * 0.9)
        d1 = (math.sin(tilt) * math.cos(a), math.sin(tilt) * math.sin(a), math.cos(tilt))
        p1 = (p0[0] + d1[0] * L * 0.55, p0[1] + d1[1] * L * 0.55, p0[2] + d1[2] * L * 0.55)
        t2 = tilt * 1.7
        d2 = (math.sin(t2) * math.cos(a + 0.25), math.sin(t2) * math.sin(a + 0.25), math.cos(t2))
        p2 = (p1[0] + d2[0] * L * 0.45, p1[1] + d2[1] * L * 0.45, p1[2] + d2[2] * L * 0.45)
        _tube(mb, p0, p1, 0.17 * s, 0.12 * s, mat=0)
        _tube(mb, p1, p2, 0.12 * s, 0.06 * s, mat=0)
        tips.append(p2)
    blobs = []
    for t in tips:                       # two clumps around the end of every branch
        for _ in range(2):
            ox, oy, oz = rnd.uniform(-1.3, 1.3), rnd.uniform(-1.3, 1.3), rnd.uniform(-0.6, 1.3)
            blobs.append((t[0] + ox * s, t[1] + oy * s, t[2] + (1.4 + oz) * s, rnd.uniform(1.2, 1.8) * s))
    cz0, rx, rz = h + 2.6 * s, 4.6 * s, 3.0 * s      # the crown: clumps on an ellipsoid shell
    for _ in range(34):
        while True:
            u, v, w = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)
            d2 = u * u + v * v + w * w
            if 0.25 <= d2 <= 1.0:
                break
        blobs.append((u * rx, v * rx, cz0 + w * rz, rnd.uniform(1.1, 1.8) * s))
    for x, y, z, r in blobs:
        mb.add(*_lumpy(x, y, z, r, rnd, seg=10, rings=6, lump=0.22), mat=1)
    return _orphan_mesh(mb.build(name, None, materials, smooth_angle=60.0))


def _orphan_mesh(obj):
    """Keep only the mesh of a freshly built object (it gets instanced afterwards)."""
    me = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    return me


def scatter_trees(col, materials, spots, seed=7):
    rnd = random.Random(seed)
    meshes = [tree_mesh('TreeMesh_%d' % i, materials, 100 + i, scale=0.9 + 0.2 * i) for i in range(3)]
    for i, (x, y, sc) in enumerate(spots):
        instance_mesh('Tree.%03d' % i, rnd.choice(meshes), col, location=(x, y, Z - 0.05),
                      rotation=rnd.uniform(0, 6.28), scale=sc * rnd.uniform(0.85, 1.15))


def tree_spots():
    spots = []
    # rows framing the lawn (east / west edges)
    for sx in (-1, 1):
        for k in range(8):
            spots.append((sx * (LAWN_X + 6.0), 56 + k * 14.0, 1.05))
    # street trees along both sides of Handan Road
    for k in range(-14, 15):
        spots.append((k * 14.0, SIDEWALK2_Y1 - 1.5, 1.0))
    for k in list(range(-13, -10)) + list(range(11, 14)):
        spots.append((k * 14.0, SIDEWALK_Y0 + 2.2, 1.0))
    # courtyard behind the building and the campus belt beyond
    for k in range(7):
        spots.append((-70 + k * 23.3, BAR_Y - 9.0, 0.95))
    for k in range(9):
        spots.append((-175.0, 40 - k * 22.0, 1.0))
        spots.append((175.0, 40 - k * 22.0, 1.0))
    r2 = random.Random(21)
    for sx in (-1, 1):                 # groves at the four corners of the site
        for k in range(5):
            spots.append((sx * 192.0, -128 + k * 24.0, r2.uniform(0.9, 1.2)))
            spots.append((sx * 205.0, 20 + k * 24.0, r2.uniform(0.9, 1.2)))
    rnd = random.Random(3)
    for k in range(26):
        spots.append((rnd.choice([-1, 1]) * rnd.uniform(200, 330), rnd.uniform(-150, 110), rnd.uniform(0.9, 1.2)))
    for k in range(14):
        spots.append((rnd.uniform(-150, 150), rnd.uniform(-200, -120), rnd.uniform(0.9, 1.2)))
    return spots


# ---------------------------------------------------------------- street furniture
def fence(mb):
    """White picket fence along the north edge of the lawn."""
    y = FENCE_Y
    n = int(2 * LAWN_X / 2.5)
    for i in range(n + 1):
        x = -LAWN_X + i * 2.5
        mb.box(x - 0.06, y - 0.06, x + 0.06, y + 0.06, Z, Z + 1.25)
        mb.box(x - 0.09, y - 0.09, x + 0.09, y + 0.09, Z + 1.25, Z + 1.33)
    mb.box(-LAWN_X, y - 0.03, LAWN_X, y + 0.03, Z + 0.35, Z + 0.40)
    mb.box(-LAWN_X, y - 0.03, LAWN_X, y + 0.03, Z + 0.95, Z + 1.00)
    m = int(2 * LAWN_X / 0.25)
    for i in range(m + 1):
        x = -LAWN_X + i * 0.25
        mb.box(x - 0.025, y - 0.02, x + 0.025, y + 0.02, Z + 0.08, Z + 1.12)


def bollards(mb_stone, mb_metal):
    for k in range(-25, 26):
        x = k * 6.0
        mb_metal.cylinder(x, SIDEWALK_Y1 - 0.8, 0.12, Z, Z + 0.45, seg=10)
        mb_stone.add(*sphere_verts(x, SIDEWALK_Y1 - 0.8, Z + 0.75, 0.30, seg=14, rings=9))


def road_markings(mb):
    for k in range(-60, 61):
        x = k * 6.0
        mb.box(x - 1.5, (ROAD_Y0 + ROAD_Y1) / 2 - 0.075, x + 1.5, (ROAD_Y0 + ROAD_Y1) / 2 + 0.075, Z + 0.012, Z + 0.02)
    mb.box(-400, ROAD_Y0 + 0.4, 400, ROAD_Y0 + 0.52, Z + 0.012, Z + 0.02)
    mb.box(-400, ROAD_Y1 - 0.52, 400, ROAD_Y1 - 0.4, Z + 0.012, Z + 0.02)


def lamp_mesh(name, materials):
    """Park lamp: dark pole + opal globe (mat 1 glows at dusk)."""
    mb = MeshBuilder()
    mb.cylinder(0, 0, 0.16, 0.0, 0.25, seg=12, mat=0)
    mb.cylinder(0, 0, 0.07, 0.25, 4.3, seg=10, r_top=0.05, mat=0)
    mb.add(*sphere_verts(0, 0, 4.55, 0.26, seg=14, rings=9), mat=1)
    return _orphan_mesh(mb.build(name, None, materials, smooth_angle=40.0))


def lamps(col, materials):
    me = lamp_mesh('LampMesh', materials)
    spots = [(sx * x, 40.5) for sx in (-1, 1) for x in (24.0, 68.0, 112.0)]
    spots += [(sx * (LAWN_X + 3.0), y) for sx in (-1, 1) for y in (70.0, 110.0)]
    for i, (x, y) in enumerate(spots):
        instance_mesh('Lamp.%02d' % i, me, col, location=(x, y, Z))


# ---------------------------------------------------------------- ground + backdrop
def surfaces(M):
    M['ground'].box(-2600, -2600, 2600, 2600, Z - 0.6, Z - 0.02)
    M['pavers'].box(-X_HALF - 24, STAIR_END, X_HALF + 24, LAWN_Y0, Z - 0.3, Z + 0.0)
    M['pavers'].box(-LAWN_X - 12, LAWN_Y0, -LAWN_X, FENCE_Y, Z - 0.3, Z + 0.0)
    M['pavers'].box(LAWN_X, LAWN_Y0, LAWN_X + 12, FENCE_Y, Z - 0.3, Z + 0.0)
    M['pavers'].box(-420, SIDEWALK_Y0, 420, SIDEWALK_Y1, Z - 0.3, Z + 0.02)
    M['pavers'].box(-420, ROAD_Y1, 420, SIDEWALK2_Y1, Z - 0.3, Z + 0.02)
    M['pavers'].box(-420, STAIR_END, -X_HALF - 24, SIDEWALK_Y0, Z - 0.3, Z + 0.0)
    M['pavers'].box(X_HALF + 24, STAIR_END, 420, SIDEWALK_Y0, Z - 0.3, Z + 0.0)
    M['lawn'].box(-LAWN_X, LAWN_Y0 - 0.01, LAWN_X, FENCE_Y, Z - 0.3, Z + 0.03)
    M['asphalt'].box(-420, ROAD_Y0, 420, ROAD_Y1, Z - 0.3, Z + 0.01)
    # courtyard between the south bars and the campus belt
    x_in = B.WING_X0 + B.WING_W
    M['lawn'].box(-x_in, BAR_Y, x_in, B.Y_FRONT - B.WING_D + 0.05, Z - 0.3, Z + 0.03)
    M['pavers'].box(-4.5, BAR_Y, 4.5, B.Y_FRONT - B.WING_D, Z - 0.3, Z + 0.05)
    M['lawn'].box(-420, -420, 420, BAR_Y, Z - 0.3, Z + 0.01)
    M['lawn'].box(-420, BAR_Y, -x_in, STAIR_END, Z - 0.3, Z + 0.01)
    M['lawn'].box(x_in, BAR_Y, 420, STAIR_END, Z - 0.3, Z + 0.01)
    # paved aprons along both ends of the complex and a car park to the south-east
    for sx in (-1, 1):
        a, b = sorted((sx * 134.0, sx * 166.0))
        M['pavers'].box(a, BAR_Y, b, STAIR_END, Z - 0.3, Z + 0.02)
    M['asphalt'].box(168, -182, 262, -104, Z - 0.3, Z + 0.012)
    for k in range(11):
        x = 176 + k * 8.0
        M['marks'].box(x, -166, x + 0.15, -154, Z + 0.012, Z + 0.02)
        M['marks'].box(x, -132, x + 0.15, -120, Z + 0.012, Z + 0.02)


def backdrop(M):
    """Low-poly context: residential slabs north of Handan Road and campus blocks around."""
    rnd = random.Random(11)
    slabs = [(-250, 208, 70, 15, 33), (-150, 212, 70, 15, 30), (-58, 206, 60, 14, 36),
             (58, 206, 60, 14, 36), (150, 212, 70, 15, 30), (250, 208, 70, 15, 33)]
    for x, y, w, d, h in slabs:
        M['bg'].box(x - w / 2, y - d / 2, x + w / 2, y + d / 2, Z, Z + h)
        M['bg_roof'].box(x - w / 2 - 0.3, y - d / 2 - 0.3, x + w / 2 + 0.3, y + d / 2 + 0.3, Z + h, Z + h + 0.6)
        M['bg_roof'].box(x - 3, y - 3, x + 3, y + 3, Z + h + 0.6, Z + h + 3.0)
    blocks = []
    for k in range(4):
        blocks.append((-340, 60 - k * 55, 46, 22, rnd.uniform(14, 26)))
        blocks.append((340, 60 - k * 55, 46, 22, rnd.uniform(14, 26)))
    for k in range(4):
        blocks.append((-170 + k * 115, -290, 70, 24, rnd.uniform(14, 24)))
    for k in range(3):
        blocks.append((-330, 150 - k * 70, 40, 30, rnd.uniform(18, 40)))
        blocks.append((330, 150 - k * 70, 40, 30, rnd.uniform(18, 40)))
    for x, y, w, d, h in blocks:
        M['bg'].box(x - w / 2, y - d / 2, x + w / 2, y + d / 2, Z, Z + h)
        M['bg_roof'].box(x - w / 2 - 0.3, y - d / 2 - 0.3, x + w / 2 + 0.3, y + d / 2 + 0.3, Z + h, Z + h + 0.6)


def build(mats, col, col_veg):
    roles = ('ground', 'pavers', 'lawn', 'asphalt', 'marks', 'fence', 'bollard', 'bg', 'bg_roof', 'lamp_metal')
    M = {k: MeshBuilder() for k in roles}
    surfaces(M)
    road_markings(M['marks'])
    fence(M['fence'])
    bollards(M['bollard'], M['lamp_metal'])
    backdrop(M)
    out = {}
    for key, name, mat, kw in (
        ('ground', 'Site_Ground', 'campus', dict()),
        ('pavers', 'Site_Paving', 'pavers', dict(box_uv=True)),
        ('lawn', 'Site_Lawns', 'lawn', dict()),
        ('asphalt', 'Site_Road', 'asphalt', dict()),
        ('marks', 'Site_RoadMarkings', 'white', dict()),
        ('fence', 'Site_Fence', 'fence_white', dict()),
        ('bollard', 'Site_Bollards', 'cream', dict(smooth_angle=40.0)),
        ('bg', 'Backdrop_Buildings', 'facade_grid', dict(box_uv=True)),
        ('bg_roof', 'Backdrop_Roofs', 'roof', dict()),
        ('lamp_metal', 'Site_StreetFurniture', 'metal', dict(smooth_angle=40.0)),
    ):
        if len(M[key].faces):
            out[key] = M[key].build(name, col, [mats[mat]], **kw)
    scatter_trees(col_veg, [mats['bark'], mats['leaves']], tree_spots())
    lamps(col_veg, [mats['metal'], mats['lamp_globe']])
    return out
