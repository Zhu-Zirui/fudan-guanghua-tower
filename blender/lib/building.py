"""Guanghua Tower (复旦大学光华楼) - massing, facades and the entrance portico.

Axes: +X east, +Y north (the ceremonial front faces the lawn / Handan Road), +Z up.
z = 0 is the portico floor; the lawn is 2.6 m lower.  Everything is in metres.

Vertical program (scaled off the frontal photographs, anchored to the published
142 m / 30 storeys - see docs/research.md):

    0.0 - 11.0    ground-floor colonnade (lobby glass set back behind it)
    11.0 - 13.5   portico canopy / entablature
    13.5 - 27.2   two tall storeys with engaged golden columns (tall-window band)
    27.2 - 28.5   cornice
    28.5 - 124.0  21 standard storeys @ 4.55 m (2.0 m spandrel + 2.55 m window)
    124.0 - 125.7 cornice
    125.7 - 138.7 open colonnade crown (8 tapered fins per face)
    138.7 - 142.0 roof slab + parapet, penthouse and two masts above
"""
import math

import bpy

from geom import (MeshBuilder, cylinder_verts, instance_mesh, make_object, pyramid_verts,
                  shade_smooth_by_angle, sphere_verts)

# ---------------------------------------------------------------- dimensions
Z_TOP = 142.0
TOWER_W = 32.1
TOWER_D = 32.1
GAP_W = 15.2
TOWER_CX = GAP_W / 2 + TOWER_W / 2
PIER_OUT = 4.4
PIER_IN = 4.5
SLOT_W = 2.5
N_WIN = 8
WIN_ZONE = TOWER_W - PIER_OUT - PIER_IN - SLOT_W      # 20.7
PIER_BACK = TOWER_W - PIER_OUT - WIN_ZONE             # 7.0 plain pier on the other faces
MULLION_W = 0.55
PROJ = 0.35

Z_COL_TOP = 11.0
Z_CANOPY = 13.5
Z_BAND_TOP = 27.2
Z_CORNICE1 = 28.5
N_STD = 21
Z_STD_TOP = 124.0
FH = (Z_STD_TOP - Z_CORNICE1) / N_STD
SPANDREL_H = 2.0
Z_CORNICE2 = 125.7
Z_CROWN_TOP = 138.7
Z_ROOF = 140.0

WING_BAYS = 5
WING_GLASS = 7.4
WING_PIER = 1.2
WING_END_PIER = 0.9
WING_W = WING_BAYS * WING_GLASS + (WING_BAYS - 1) * WING_PIER + 2 * WING_END_PIER    # 43.6
WING_D = 26.0
WING_FLOORS = 4
WING_SPANDREL = 1.25
Z_WING_ATTIC = Z_CANOPY + WING_FLOORS * FH           # 31.7
Z_WING_TOP = Z_WING_ATTIC + 2.6 + 1.0                # attic wall + cornice slab
OUTER_FLOORS = 3
Z_OUT_ATTIC = Z_CANOPY + OUTER_FLOORS * FH           # 27.1
Z_OUT_TOP = Z_OUT_ATTIC + 2.2 + 1.0

WING_X0 = GAP_W / 2 + TOWER_W                        # 39.7 inner edge of the wings
Y_FRONT = TOWER_D / 2                                # 16.05 common front plane

CONN_Y_FRONT = Y_FRONT - 4.05                        # connector is set back from the tower fronts
CONN_X = GAP_W / 2
Z_CONN_CORNICE = 51.0
Z_CONN_COL_BASE = 53.4
Z_CONN_COL_TOP = 65.4
Z_CONN_TOP = 67.1

Z_LAWN = -2.6
STAIR_RUN = 8.0
STAIR_STEPS = 15


class Face:
    """A vertical wall plane: origin, unit tangent (CCW around the building) and
    the outward unit normal.  ``u`` runs along the wall, ``d`` outward."""

    def __init__(self, ox, oy, tx, ty):
        self.o = (ox, oy)
        self.t = (tx, ty)
        self.n = (ty, -tx)

    def p(self, u, d=0.0, z=0.0):
        return (self.o[0] + self.t[0] * u + self.n[0] * d,
                self.o[1] + self.t[1] * u + self.n[1] * d, z)

    def c(self, u, d=0.0):
        return self.p(u, d, 0.0)


class Cells:
    """Running id so every window gets its own random tone."""

    def __init__(self, start=1):
        self.n = start

    def next(self):
        self.n += 1
        return (self.n, 0)


# ---------------------------------------------------------------- small helpers
def slab(stone, f, u0, u1, z0, z1, proj=PROJ, depth=1.0):
    """Stone slab on a face from u0..u1, ``depth`` into the wall and ``proj`` out."""
    stone.obox(f.c((u0 + u1) / 2.0, -depth), f.t, f.n, u1 - u0, depth + proj, z1 - z0, z_base=z0)


def band(stone, f, u0, u1, z0, z1, proj=0.25, depth=0.5):
    band_box = (u0, u1, z0, z1)
    slab(stone, f, band_box[0], band_box[1], band_box[2], band_box[3], proj=proj, depth=depth)


def cbox(mb, f, u, d_center, size, z0, h):
    """Box centred on a point (u, d_center) of the face - for capitals and bases."""
    mb.obox(f.c(u, d_center - size / 2.0), f.t, f.n, size, size, h, z_base=z0)


def glass_quad(glass, f, u0, u1, z0, z1, d=-0.3, cell=None, uv_scale=None):
    if uv_scale is None:
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    else:
        uvs = [(0, 0), (uv_scale[0], 0), (uv_scale[0], uv_scale[1]), (0, uv_scale[1])]
    glass.quad(f.p(u0, d, z0), f.p(u1, d, z0), f.p(u1, d, z1), f.p(u0, d, z1), uvs=uvs, cell=cell)


def ring(mb, x0, y0, x1, y1, t, z0, z1):
    """Rectangular parapet ring of thickness ``t``."""
    mb.box(x0, y0, x1, y0 + t, z0, z1)
    mb.box(x0, y1 - t, x1, y1, z0, z1)
    mb.box(x0, y0 + t, x0 + t, y1 - t, z0, z1)
    mb.box(x1 - t, y0 + t, x1, y1 - t, z0, z1)


# ---------------------------------------------------------------- tower facades
def window_grid(stone, glass, f, u_start, floors, cells, spandrel_h, n=N_WIN, zone=WIN_ZONE):
    """Standard storeys: stone spandrel + sill, stone mullions, recessed glass."""
    mod = zone / n
    for z0, z1 in floors:
        zs = z0 + spandrel_h
        band(stone, f, u_start, u_start + zone, z0, zs, proj=0.22)
        band(stone, f, u_start, u_start + zone, zs - 0.14, zs, proj=0.34)
        for k in range(1, n):
            uc = u_start + k * mod
            slab(stone, f, uc - MULLION_W / 2, uc + MULLION_W / 2, zs, z1, proj=0.3, depth=0.5)
        for k in range(n):
            u0 = u_start + k * mod + MULLION_W / 2
            glass_quad(glass, f, u0, u0 + mod - MULLION_W, zs, z1, cell=cells.next())


def tall_band(stone, glass, gold, f, u_start, z0, z1, cells, n=N_WIN, zone=WIN_ZONE):
    """The two-storey band above the canopy: tall windows between engaged golden columns."""
    mod = zone / n
    for k in range(n):
        u0 = u_start + k * mod + MULLION_W / 2
        glass_quad(glass, f, u0, u0 + mod - MULLION_W, z0 + 0.5, z1 - 0.5, cell=cells.next())
    band(stone, f, u_start, u_start + zone, z0, z0 + 0.5, proj=0.3)
    band(stone, f, u_start, u_start + zone, (z0 + z1) / 2 - 0.12, (z0 + z1) / 2 + 0.12, proj=0.3)
    for k in range(n + 1):
        uc = u_start + k * mod
        c = f.c(uc, 0.35)
        gold.cylinder(c[0], c[1], 0.34, z0 + 0.45, z1 - 1.0, seg=20)
        cbox(gold, f, uc, 0.35, 0.95, z0, 0.45)
        cbox(gold, f, uc, 0.35, 0.95, z1 - 1.0, 0.6)


def crown(stone, glass, f, u_zone0, n=N_WIN, zone=WIN_ZONE):
    """Open colonnade crown: tapered fins, glass behind, between the cheek walls."""
    mod = zone / n
    for k in range(n):
        uc = u_zone0 + (k + 0.5) * mod
        stone.obox(f.c(uc, -0.2), f.t, f.n, 1.0, 1.1, Z_CROWN_TOP - Z_CORNICE2,
                   z_base=Z_CORNICE2, w_top=1.3, d_top=1.1)
    glass_quad(glass, f, u_zone0, u_zone0 + zone, Z_CORNICE2, Z_CROWN_TOP, d=-1.3,
               uv_scale=(zone, Z_CROWN_TOP - Z_CORNICE2))


def grid_face(stone, glass, dark, gold, curtain, f, p_near, p_far, cells, slot=None, canopy=False):
    """One tower face between its two corners: piers, lobby, tall band, 21 storeys, crown.

    ``slot`` = 'near' / 'far' puts the full-height shadow slot next to that pier;
    ``canopy`` marks the front face where the portico roof covers 11-13.5 m.
    """
    fc = p_near + WIN_ZONE + p_far                 # u of the far corner
    slot_near, slot_far = slot == 'near', slot == 'far'
    if slot_near:
        dark.obox(f.c(SLOT_W / 2.0, -0.85), f.t, f.n, SLOT_W, 0.25, Z_STD_TOP, z_base=0.0)
        slab(stone, f, SLOT_W, p_near, 0.0, Z_ROOF)
    else:
        slab(stone, f, -PROJ + 0.02, p_near, 0.0, Z_ROOF)
    if slot_far:
        dark.obox(f.c(fc - SLOT_W / 2.0, -0.85), f.t, f.n, SLOT_W, 0.25, Z_STD_TOP, z_base=0.0)
        slab(stone, f, fc - SLOT_W - p_far, fc - SLOT_W, 0.0, Z_ROOF)
    else:
        slab(stone, f, fc - p_far, fc + PROJ - 0.02, 0.0, Z_ROOF)

    glass_quad(curtain, f, p_near + 0.2, p_near + WIN_ZONE - 0.2, 0.0, Z_COL_TOP,
               uv_scale=(WIN_ZONE - 0.4, Z_COL_TOP))
    if not canopy:
        band(stone, f, p_near, p_near + WIN_ZONE, Z_COL_TOP, Z_CANOPY, proj=0.25)
    tall_band(stone, glass, gold, f, p_near, Z_CANOPY, Z_BAND_TOP, cells)
    floors = [(Z_CORNICE1 + i * FH, Z_CORNICE1 + (i + 1) * FH) for i in range(N_STD)]
    window_grid(stone, glass, f, p_near, floors, cells, SPANDREL_H)

    # crown cheeks (the slot stops at the cornice)
    pc = 0.5
    slab(stone, f, -pc + 0.02, p_near + (SLOT_W if slot_near else 0.0), Z_STD_TOP, Z_ROOF, proj=pc)
    slab(stone, f, fc - p_far - (SLOT_W if slot_far else 0.0), fc + pc - 0.02, Z_STD_TOP, Z_ROOF, proj=pc)
    crown(stone, curtain, f, p_near)


def tower(M, cx, cells):
    """One main tower centred on ``cx``; M holds one MeshBuilder per material role."""
    s = 1 if cx > 0 else -1          # sign of the side away from the gap
    hx, hy = TOWER_W / 2, TOWER_D / 2
    stone, glass, dark, gold, curtain = M['stone'], M['glass'], M['dark'], M['gold'], M['curtain']
    x0, x1, y0, y1 = cx - hx, cx + hx, -hy, hy
    M['core'].box(x0 + 0.9, y0 + 0.9, x1 - 0.9, y1 - 0.9, 0.0, Z_ROOF)

    # faces run CCW seen from above; the front gets PIER_IN + slot on the gap side,
    # every side face gets a 4.5 m pier at its front corner and 7.0 m at the back
    front = Face(x1, y1, -1, 0)
    if s > 0:
        grid_face(stone, glass, dark, gold, curtain, front, PIER_IN, PIER_OUT, cells, slot='near', canopy=True)
    else:
        grid_face(stone, glass, dark, gold, curtain, front, PIER_OUT, PIER_IN, cells, slot='far', canopy=True)
    side_a = Face(cx - s * hx, s * hy, 0, -s)     # gap side, front corner -> back corner
    grid_face(stone, glass, dark, gold, curtain, side_a, 4.5, PIER_BACK, cells)
    side_b = Face(cx + s * hx, -s * hy, 0, s)     # outer side, back corner -> front corner
    grid_face(stone, glass, dark, gold, curtain, side_b, PIER_BACK, 4.5, cells)
    back = Face(x0, y0, 1, 0)
    if s > 0:
        grid_face(stone, glass, dark, gold, curtain, back, PIER_BACK, PIER_OUT, cells)
    else:
        grid_face(stone, glass, dark, gold, curtain, back, PIER_OUT, PIER_BACK, cells)

    # cornices, roof slab, parapet ring and roof deck
    for z0, z1 in ((Z_BAND_TOP, Z_CORNICE1), (Z_STD_TOP, Z_CORNICE2)):
        stone.box(x0 - 0.9, y0 - 0.9, x1 + 0.9, y1 + 0.9, z0, z1)
    stone.box(x0 - 1.5, y0 - 1.5, x1 + 1.5, y1 + 1.5, Z_CROWN_TOP, Z_ROOF)
    ring(stone, x0 - 1.3, y0 - 1.3, x1 + 1.3, y1 + 1.3, 0.6, Z_ROOF, Z_TOP)
    M['roof'].box(x0 - 0.7, y0 - 0.7, x1 + 0.7, y1 + 0.7, Z_ROOF, Z_ROOF + 0.25)

    # penthouse, louvre panels and the two masts
    M['cream'].box(cx - 1.7, -1.4, cx + 1.7, 1.4, Z_ROOF + 0.25, Z_ROOF + 2.9)
    M['metal'].box(cx - 0.9, -0.7, cx + 0.9, 0.7, Z_ROOF + 2.9, Z_ROOF + 3.5)
    for dx in (-5.2, 5.2):
        M['blue'].box(cx + dx - 1.4, -0.7, cx + dx + 1.4, 0.7, Z_ROOF + 0.25, Z_ROOF + 1.25)
    M['metal'].cylinder(cx, 0.0, 0.14, Z_ROOF + 3.5, 151.5, seg=12, r_top=0.04)
    M['metal'].cylinder(cx - s * 12.2, 0.0, 0.14, Z_TOP, 149.5, seg=12, r_top=0.04)


# ---------------------------------------------------------------------------
# connector between the towers
# ---------------------------------------------------------------------------
def connector(M, cells):
    stone, curtain, gold = M['stone'], M['curtain'], M['gold']
    x0, x1 = -CONN_X, CONN_X
    y0, y1 = -TOWER_D / 2, CONN_Y_FRONT
    M['core'].box(x0, y0, x1, y1, 0.0, Z_CONN_COL_TOP)
    w = GAP_W
    pier_w = (w - 4 * 3.0) / 3.0          # 3 stone piers between 4 curtain-wall bays
    floors_z = [Z_CANOPY + k * (Z_CONN_CORNICE - Z_CANOPY) / 9.0 for k in range(10)]

    for f in (Face(x1, y1, -1, 0), Face(x0, y0, 1, 0)):
        glass_quad(curtain, f, 0.0, w, 0.0, Z_COL_TOP, uv_scale=(w, Z_COL_TOP))
        glass_quad(curtain, f, 0.0, w, Z_CANOPY, Z_CONN_CORNICE, uv_scale=(w, Z_CONN_CORNICE - Z_CANOPY))
        for k in range(3):
            uc = 3.0 + pier_w / 2 + k * (3.0 + pier_w)
            slab(stone, f, uc - pier_w / 2, uc + pier_w / 2, Z_CANOPY, Z_CONN_CORNICE, proj=0.45)
        for z in floors_z[1:-1]:
            band(stone, f, 0.0, w, z - 0.35, z + 0.25, proj=0.3)
        # the open colonnade: the linking corridor that was only ever built as a frame
        glass_quad(curtain, f, 0.0, w, Z_CONN_COL_BASE, Z_CONN_COL_TOP, d=-1.2,
                   uv_scale=(w, Z_CONN_COL_TOP - Z_CONN_COL_BASE))
        pitch = w / 8.0
        for k in range(8):
            u = pitch * (k + 0.5)
            c = f.c(u, 0.9)
            gold.cylinder(c[0], c[1], 0.36, Z_CONN_COL_BASE + 0.4, Z_CONN_COL_TOP - 0.5, seg=20)
            cbox(gold, f, u, 0.9, 1.0, Z_CONN_COL_BASE, 0.4)
            cbox(gold, f, u, 0.9, 1.0, Z_CONN_COL_TOP - 0.5, 0.5)
    for z0, z1, over in ((Z_CONN_CORNICE, Z_CONN_COL_BASE, 1.0), (Z_CONN_COL_TOP, Z_CONN_TOP, 1.2)):
        stone.box(x0 - over, y0 - over, x1 + over, y1 + over, z0, z1)
    M['roof'].box(x0 - 0.2, y0 - 0.2, x1 + 0.2, y1 + 0.2, Z_CONN_TOP, Z_CONN_TOP + 0.2)
    rooftop_units(M, x0 + 0.5, y0 + 2.0, x1 - 0.5, y1 - 4.0, Z_CONN_TOP + 0.2, 2)

    # entrance doors in the lobby glass
    M['dark'].box(-3.2, y1 - 0.5, 3.2, y1 - 0.3, 0.0, 3.8)
    for a, b in ((-3.6, -3.2), (3.2, 3.6)):
        M['gold'].box(a, y1 - 0.45, b, y1 - 0.25, 0.0, 4.2)
    M['gold'].box(-3.6, y1 - 0.45, 3.6, y1 - 0.25, 3.8, 4.2)


# ---------------------------------------------------------------------------
# wings and outer blocks (curtain-wall bays between stone piers)
# ---------------------------------------------------------------------------
def wing_face(M, f, n_floors, z_attic, attic_h, z_top, total, bay_w, with_ground_colonnade):
    stone, curtain = M['stone'], M['curtain']
    nb = max(1, round((total - 2 * WING_END_PIER + WING_PIER) / (bay_w + WING_PIER)))
    gw = (total - 2 * WING_END_PIER - (nb - 1) * WING_PIER) / nb
    glass_quad(curtain, f, 0.0, total, 0.0, Z_COL_TOP, uv_scale=(total, Z_COL_TOP))
    u = WING_END_PIER
    for b in range(nb):
        if not with_ground_colonnade:
            band(stone, f, u, u + gw, Z_COL_TOP, Z_CANOPY, proj=0.25)
        z0 = Z_CANOPY
        for fl in range(n_floors):
            band(stone, f, u, u + gw, z0, z0 + WING_SPANDREL, proj=0.25)
            glass_quad(curtain, f, u, u + gw, z0 + WING_SPANDREL, z0 + FH, uv_scale=(gw, FH - WING_SPANDREL))
            z0 += FH
        u += gw + WING_PIER
    # piers, attic and cornice
    slab(stone, f, -PROJ + 0.02, WING_END_PIER, 0.0, z_attic)
    u = WING_END_PIER + gw
    for b in range(nb - 1):
        slab(stone, f, u, u + WING_PIER, 0.0, z_attic)
        u += gw + WING_PIER
    slab(stone, f, total - WING_END_PIER, total + PROJ - 0.02, 0.0, z_attic)
    band(stone, f, -PROJ, total + PROJ, z_attic, z_top - 1.0, proj=PROJ, depth=0.6)


def block(M, x0, x1, y0, y1, n_floors, z_top, attic_h, front_colonnade=True, sides='both'):
    """Rectangular wing / end block with the wing facade on its exposed faces."""
    stone = M['stone']
    z_attic = Z_CANOPY + n_floors * FH
    M['core'].box(x0 + 0.6, y0 + 0.6, x1 - 0.6, y1 - 0.6, 0.0, z_top - 0.9)
    w, d = x1 - x0, y1 - y0
    wing_face(M, Face(x1, y1, -1, 0), n_floors, z_attic, attic_h, z_top, w, WING_GLASS, front_colonnade)
    wing_face(M, Face(x0, y0, 1, 0), n_floors, z_attic, attic_h, z_top, w, WING_GLASS, False)
    faces = {'east': Face(x1, y0, 0, 1), 'west': Face(x0, y1, 0, -1)}
    for name in (('east', 'west') if sides == 'both' else ((sides,) if sides else ())):
        wing_face(M, faces[name], n_floors, z_attic, attic_h, z_top, d, WING_GLASS, False)
    stone.box(x0 - 0.8, y0 - 0.8, x1 + 0.8, y1 + 0.8, z_top - 1.0, z_top)
    M['roof'].box(x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3, z_top, z_top + 0.2)
    rooftop_units(M, x0 + 0.3, y0 + 0.3, x1 - 0.3, y1 - 0.3, z_top + 0.2, 2)


def rooftop_units(M, x0, y0, x1, y1, z, n):
    """Air-handling units / hatch boxes so roofs are not blank slabs."""
    w, d = x1 - x0, y1 - y0
    for k in range(n):
        cx = x0 + w * (0.28 + 0.42 * k)
        cy = y0 + d * (0.62 - 0.3 * (k % 2))
        uw, ud = (5.2, 3.0) if k % 2 == 0 else (3.4, 2.4)
        M['metal'].box(cx - uw / 2 - 0.25, cy - ud / 2 - 0.25, cx + uw / 2 + 0.25, cy + ud / 2 + 0.25, z, z + 0.25)
        M['cream'].box(cx - uw / 2, cy - ud / 2, cx + uw / 2, cy + ud / 2, z + 0.25, z + 1.9)
        M['metal'].box(cx - uw / 2 + 0.3, cy - ud / 2 + 0.3, cx + uw / 2 - 0.3, cy + ud / 2 - 0.3, z + 1.9, z + 2.15)


def pavilion(M, cx, cy, z_base):
    """Glass pyramid lantern on the outer corner of each end block."""
    M['stone'].box(cx - 7.0, cy - 7.0, cx + 7.0, cy + 7.0, z_base, z_base + 2.6)
    M['stone'].box(cx - 7.5, cy - 7.5, cx + 7.5, cy + 7.5, z_base + 2.6, z_base + 3.1)
    v, f = pyramid_verts(cx, cy, 7.5, z_base + 3.1, z_base + 8.3)
    M['pyramid'].add(v, f)
    apex = (cx, cy, z_base + 8.3)
    corners = [(cx - 7.5, cy - 7.5), (cx + 7.5, cy - 7.5), (cx + 7.5, cy + 7.5), (cx - 7.5, cy + 7.5)]
    for px, py in corners:
        _strut(M['metal'], (px, py, z_base + 3.1), apex, 0.18)
    v, f = sphere_verts(cx, cy, z_base + 8.8, 0.45)
    M['metal'].add(v, f)
    M['metal'].cylinder(cx, cy, 0.06, z_base + 9.2, z_base + 10.4, seg=10)


def _strut(mb, a, b, r, seg=8):
    """Square-section strut between two points (pyramid ridge caps)."""
    ax, ay, az = a
    bx, by, bz = b
    L = math.sqrt((bx - ax) ** 2 + (by - ay) ** 2 + (bz - az) ** 2)
    ux, uy, uz = (bx - ax) / L, (by - ay) / L, (bz - az) / L
    px, py, pz = (-uy, ux, 0.0) if (ux or uy) else (1.0, 0.0, 0.0)
    n = math.sqrt(px * px + py * py + pz * pz)
    px, py, pz = px / n, py / n, pz / n
    qx, qy, qz = uy * pz - uz * py, uz * px - ux * pz, ux * py - uy * px
    verts = []
    for base in (a, b):
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            verts.append((base[0] + px * r * i + qx * r * j, base[1] + py * r * i + qy * r * j,
                          base[2] + pz * r * i + qz * r * j))
    faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(verts, faces)


# ---------------------------------------------------------------------------
# entrance portico, stylobate and the grand stair
# ---------------------------------------------------------------------------
def column_mesh(name, material, r=0.95, h=Z_COL_TOP):
    """Round limestone column: plinth, base, tapered shaft, echinus, abacus."""
    mb = MeshBuilder()
    mb.box(-1.3, -1.3, 1.3, 1.3, 0.0, 0.5)
    mb.cylinder(0, 0, r * 1.1, 0.5, 0.8, seg=36)
    mb.cylinder(0, 0, r, 0.8, h - 1.0, seg=36, r_top=r * 0.9)
    mb.cylinder(0, 0, r * 0.9, h - 1.0, h - 0.55, seg=36, r_top=r * 1.18)
    mb.box(-1.2, -1.2, 1.2, 1.2, h - 0.55, h)
    me = bpy.data.meshes.new(name)
    me.from_pydata(mb.verts, [], mb.faces)
    me.validate()
    me.update()
    me.materials.append(material)
    shade_smooth_by_angle(me, 35.0)
    return me


def portico(M, col, cream, x_half):
    """Colonnade, canopy, railing, stylobate and stair across the whole front."""
    stone, metal, pavers = M['stone'], M['metal'], M['pavers']
    me = column_mesh('PorticoColumn', cream)
    pitch = 8.6
    n = int((x_half - 4.3 + 1e-6) // pitch) + 1
    for k in range(n):
        for sx in (-1, 1):
            instance_mesh('PorticoColumn.%02d%s' % (k, 'E' if sx > 0 else 'W'), me, col,
                          location=(sx * (4.3 + pitch * k), 22.0, 0.0))
    stone.box(-x_half - 0.6, 15.0, x_half + 0.6, 23.4, Z_COL_TOP, Z_CANOPY)
    stone.box(-9.0, 11.5, 9.0, 15.0, Z_COL_TOP, Z_CANOPY)          # porch ceiling in front of the connector
    stone.box(-x_half - 1.0, 14.9, x_half + 1.0, 23.8, Z_CANOPY - 0.5, Z_CANOPY)
    # railing along the front edge of the canopy roof
    rail_y = 23.1
    metal.box(-x_half - 0.3, rail_y - 0.04, x_half + 0.3, rail_y + 0.04, Z_CANOPY + 1.05, Z_CANOPY + 1.13)
    metal.box(-x_half - 0.3, rail_y - 0.03, x_half + 0.3, rail_y + 0.03, Z_CANOPY + 0.55, Z_CANOPY + 0.6)
    posts = int((2 * x_half + 0.6) / 2.15)
    for i in range(posts + 1):
        x = -x_half - 0.3 + i * (2 * x_half + 0.6) / posts
        metal.box(x - 0.03, rail_y - 0.03, x + 0.03, rail_y + 0.03, Z_CANOPY, Z_CANOPY + 1.05)
    # stylobate and steps down to the lawn
    pavers.box(-x_half - 1.5, 10.0, x_half + 1.5, 23.6, Z_LAWN, 0.0)
    rise = -Z_LAWN / STAIR_STEPS
    run = STAIR_RUN / STAIR_STEPS
    for k in range(STAIR_STEPS):
        top = -rise * (k + 1)
        pavers.box(-x_half - 1.5, 23.6 + run * k, x_half + 1.5, 23.6 + STAIR_RUN, Z_LAWN - 0.01, top)
    for sx in (-1, 1):
        x = sx * (x_half + 1.5)
        x0, x1 = sorted((x, x + sx * 1.4))
        stone.box(x0, 23.6, x1, 23.6 + STAIR_RUN, Z_LAWN, 0.5)
        stone.box(min(x, x + sx * 1.6), 23.4, max(x, x + sx * 1.6), 23.6 + STAIR_RUN + 0.2, 0.5, 0.75)


# ---------------------------------------------------------------------------
def build(mats, col):
    """Create the whole building into collection ``col``; returns {role: object}."""
    roles = ('stone', 'glass', 'curtain', 'dark', 'gold', 'core', 'metal', 'roof', 'cream',
             'blue', 'pyramid', 'pavers', 'bg')
    M = {k: MeshBuilder() for k in roles}
    cells = Cells()
    tower(M, -TOWER_CX, cells)
    tower(M, TOWER_CX, cells)
    connector(M, cells)

    x_out0 = WING_X0 + WING_W                 # 83.3 inner edge of the end blocks
    x_end = x_out0 + WING_W                   # 126.9
    for sx in (-1, 1):
        a, b = sorted((sx * WING_X0, sx * x_out0))
        block(M, a, b, Y_FRONT - WING_D, Y_FRONT, WING_FLOORS, Z_WING_TOP, 2.6, front_colonnade=True, sides=None)
        a, b = sorted((sx * x_out0, sx * x_end))
        block(M, a, b, Y_FRONT - WING_D, Y_FRONT, OUTER_FLOORS, Z_OUT_TOP, 2.2, front_colonnade=True,
              sides=('west' if sx < 0 else 'east'))
        # the end blocks continue south as a bar framing the courtyard
        y_bar, c = -78.0, Y_FRONT - WING_D
        M['bg'].box(a, y_bar, b, c + 0.01, 0.0, Z_OUT_TOP - 1.0)
        M['stone'].box(a - 0.8, y_bar - 0.8, b + 0.8, c, Z_OUT_TOP - 1.02, Z_OUT_TOP - 0.02)
        M['roof'].box(a - 0.3, y_bar - 0.3, b + 0.3, c + 0.3, Z_OUT_TOP - 0.02, Z_OUT_TOP + 0.18)
        rooftop_units(M, a, y_bar + 2.0, b, c - 4.0, Z_OUT_TOP + 0.18, 2)
        pavilion(M, sx * (x_end - 9.0), Y_FRONT - 9.0, Z_OUT_TOP + 0.2)

    portico(M, col, mats['cream'], x_end)

    out = {}
    builders = {
        'stone': ('Guanghua_Stone', [mats['stone']], dict(box_uv=True)),
        'glass': ('Guanghua_WindowGlass', [mats['tower_glass']], dict()),
        'curtain': ('Guanghua_CurtainWall', [mats['curtain']], dict()),
        'dark': ('Guanghua_ShadowSlots', [mats['slot']], dict(box_uv=True)),
        'gold': ('Guanghua_GoldenColumns', [mats['gold']], dict(smooth_angle=35.0)),
        'core': ('Guanghua_Core', [mats['dark']], dict()),
        'metal': ('Guanghua_Metalwork', [mats['metal']], dict(smooth_angle=35.0)),
        'roof': ('Guanghua_Roofs', [mats['roof']], dict()),
        'cream': ('Guanghua_Penthouse', [mats['cream']], dict()),
        'blue': ('Guanghua_LouvrePanels', [mats['blue_panel']], dict()),
        'pyramid': ('Guanghua_GlassPyramids', [mats['pyramid']], dict(smooth_angle=20.0)),
        'pavers': ('Guanghua_GraniteSteps', [mats['pavers']], dict(box_uv=True)),
        'bg': ('Guanghua_CourtyardBlocks', [mats['facade_grid']], dict(box_uv=True)),
    }
    for key, (name, materials, kw) in builders.items():
        if len(M[key].faces):
            out[key] = M[key].build(name, col, materials, **kw)
    return out
