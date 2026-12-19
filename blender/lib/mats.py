"""Procedural materials for the Guanghua Tower scene.

No external textures: everything is built from noise / brick / white-noise
nodes driven by the two UV layers written by ``geom.MeshBuilder``.
"""
import bpy


def _principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def _set(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


def _mix(nodes, blend='MIX', data='RGBA'):
    """ShaderNodeMix with sockets located by identifier (names are ambiguous)."""
    n = nodes.new('ShaderNodeMix')
    n.data_type = data
    n.blend_type = blend
    ins = {s.identifier: s for s in n.inputs}
    outs = {s.identifier: s for s in n.outputs}
    key = 'Float' if data == 'FLOAT' else 'Color'
    return n, ins['Factor_Float'], ins['A_' + key], ins['B_' + key], outs['Result_' + key]


def _math(nodes, op, a=None, b=None, c=None):
    n = nodes.new('ShaderNodeMath')
    n.operation = op
    for idx, val in enumerate((a, b, c)):
        if val is None:
            continue
        if idx >= len(n.inputs):
            break
        if hasattr(val, 'links'):
            n.id_data.links.new(val, n.inputs[idx])
        else:
            n.inputs[idx].default_value = val
    return n.outputs[0]


def _vmath(nodes, op, a=None, b=None):
    n = nodes.new('ShaderNodeVectorMath')
    n.operation = op
    if a is not None:
        n.id_data.links.new(a, n.inputs[0])
    if b is not None:
        n.inputs[1].default_value = b
    return n.outputs['Vector']


def _ramp(nodes, stops):
    n = nodes.new('ShaderNodeValToRGB')
    cr = n.color_ramp
    while len(cr.elements) > 1:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = (*stops[0][1], 1.0)
    for pos, col in stops[1:]:
        e = cr.elements.new(pos)
        e.color = (*col, 1.0)
    return n


def simple(name, color, rough=0.5, metal=0.0, spec=0.5, coat=0.0, emission=None, emit_strength=0.0,
           coat_ior=1.5, coat_tint=(1.0, 1.0, 1.0)):
    mat = bpy.data.materials.new(name)
    p = _principled(mat)
    _set(p, 'Base Color', (*color, 1.0))
    _set(p, 'Roughness', rough)
    _set(p, 'Metallic', metal)
    _set(p, 'Specular IOR Level', spec)
    _set(p, 'Coat Weight', coat)
    _set(p, 'Coat IOR', coat_ior)
    _set(p, 'Coat Tint', (*coat_tint, 1.0))
    _set(p, 'Coat Roughness', 0.03)
    if emission is not None:
        _set(p, 'Emission Color', (*emission, 1.0))
        _set(p, 'Emission Strength', emit_strength)
    return mat


# ---------------------------------------------------------------------------
# stone
# ---------------------------------------------------------------------------
def stone_panels(name, base=(0.60, 0.58, 0.54), joint=(0.22, 0.21, 0.20), panel=(1.6, 2.2),
                 rough=0.42, variation=0.10):
    """Light granite panels with recessed joints; uses metric box UVs."""
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    uv.location = (-900, 200)

    brick = nodes.new('ShaderNodeTexBrick')
    brick.offset = 0.0
    brick.inputs['Scale'].default_value = 1.0
    brick.inputs['Mortar Size'].default_value = 0.03
    brick.inputs['Mortar Smooth'].default_value = 0.08
    brick.inputs['Brick Width'].default_value = panel[0]
    brick.inputs['Row Height'].default_value = panel[1]
    brick.inputs['Color1'].default_value = (*base, 1.0)
    brick.inputs['Color2'].default_value = (base[0] * 0.97, base[1] * 0.975, base[2] * 0.98, 1.0)
    brick.inputs['Mortar'].default_value = (*joint, 1.0)
    links.new(uv.outputs['UV'], brick.inputs['Vector'])

    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 0.06
    noise.inputs['Detail'].default_value = 1.0
    links.new(uv.outputs['UV'], noise.inputs['Vector'])
    tone = _ramp(nodes, [(0.35, (1 - variation,) * 3), (0.7, (1 + variation,) * 3)])
    links.new(noise.outputs['Fac'], tone.inputs['Fac'])

    _, fac, a, b, out = _mix(nodes, 'MULTIPLY')
    fac.default_value = 1.0
    links.new(brick.outputs['Color'], a)
    links.new(tone.outputs['Color'], b)
    links.new(out, p.inputs['Base Color'])
    _set(p, 'Roughness', rough)
    _set(p, 'Specular IOR Level', 0.5)

    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.25
    bump.inputs['Distance'].default_value = 0.02
    links.new(brick.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return mat


def limestone(name, base=(0.80, 0.76, 0.68), rough=0.5):
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    tc = nodes.new('ShaderNodeTexCoord')
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 1.2
    noise.inputs['Detail'].default_value = 4.0
    links.new(tc.outputs['Object'], noise.inputs['Vector'])
    tone = _ramp(nodes, [(0.4, (base[0] * 0.93, base[1] * 0.93, base[2] * 0.93)), (0.6, base)])
    links.new(noise.outputs['Fac'], tone.inputs['Fac'])
    links.new(tone.outputs['Color'], p.inputs['Base Color'])
    _set(p, 'Roughness', rough)
    return mat


# ---------------------------------------------------------------------------
# glass
# ---------------------------------------------------------------------------
def tower_glass(name, glass=(0.17, 0.27, 0.40), frame=(0.05, 0.06, 0.08), lit=(1.0, 0.82, 0.55),
                lit_fraction=0.45):
    """Punched window unit: UVMap is 0-1 across the pane, 'cell' is a per-window id.

    * a dark centre mullion + transom and an outer frame are drawn from the 0-1 UVs
    * the cell id drives a per-window interior tone (dark rooms, lighter rooms, blinds)
    * a second cell-random decides which windows glow at night; strength comes
      from the Value node named ``LIT_STRENGTH`` (0 by day).
    """
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)

    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(uv.outputs['UV'], sep.inputs['Vector'])
    u, v = sep.outputs['X'], sep.outputs['Y']
    du = _math(nodes, 'SUBTRACT', u, 0.5)
    du = _math(nodes, 'ABSOLUTE', du)
    mull = _math(nodes, 'LESS_THAN', du, 0.03)
    dv = _math(nodes, 'SUBTRACT', v, 0.5)
    dv = _math(nodes, 'ABSOLUTE', dv)
    trans = _math(nodes, 'LESS_THAN', dv, 0.018)
    um = _math(nodes, 'MINIMUM', u, _math(nodes, 'SUBTRACT', 1.0, u))
    vm = _math(nodes, 'MINIMUM', v, _math(nodes, 'SUBTRACT', 1.0, v))
    edge = _math(nodes, 'MAXIMUM', _math(nodes, 'LESS_THAN', um, 0.045), _math(nodes, 'LESS_THAN', vm, 0.035))
    frame_mask = _math(nodes, 'MAXIMUM', _math(nodes, 'MAXIMUM', mull, trans), edge)

    cell = nodes.new('ShaderNodeUVMap')
    cell.uv_map = 'cell'
    wn = nodes.new('ShaderNodeTexWhiteNoise')
    wn.noise_dimensions = '3D'
    links.new(cell.outputs['UV'], wn.inputs['Vector'])
    wn2 = nodes.new('ShaderNodeTexWhiteNoise')
    wn2.noise_dimensions = '3D'
    links.new(_vmath(nodes, 'ADD', cell.outputs['UV'], (17.3, 5.1, 0.0)), wn2.inputs['Vector'])

    # base = dark interior (a few rooms lighter / with blinds); the sky is mirrored by the coat
    tone = _ramp(nodes, [
        (0.0, (0.008, 0.010, 0.014)),
        (0.45, (0.02, 0.035, 0.06)),
        (0.82, (0.06, 0.09, 0.13)),
        (0.90, (0.28, 0.27, 0.24)),
        (1.0, (0.40, 0.38, 0.34)),
    ])
    links.new(wn.outputs['Value'], tone.inputs['Fac'])

    _, fac, a, b, base_col = _mix(nodes)
    links.new(frame_mask, fac)
    links.new(tone.outputs['Color'], a)
    b.default_value = (*frame, 1.0)
    links.new(base_col, p.inputs['Base Color'])
    _set(p, 'Metallic', 0.0)
    links.new(_math(nodes, 'MULTIPLY_ADD', frame_mask, 0.25, 0.12), p.inputs['Roughness'])
    _set(p, 'Specular IOR Level', 0.2)
    _coat(nodes, links, p, frame_mask)

    lit_strength = nodes.new('ShaderNodeValue')
    lit_strength.name = 'LIT_STRENGTH'
    lit_strength.label = 'LIT_STRENGTH'
    lit_strength.outputs[0].default_value = 0.0
    is_lit = _math(nodes, 'GREATER_THAN', wn2.outputs['Value'], lit_fraction)
    strength = _math(nodes, 'MULTIPLY', is_lit, lit_strength.outputs[0])
    links.new(strength, p.inputs['Emission Strength'])
    _set(p, 'Emission Color', (*lit, 1.0))
    return mat


def curtain_glass(name, glass=(0.11, 0.24, 0.38), mullion=(0.10, 0.11, 0.12), cell=1.2):
    """Curtain wall: UVMap in metres, mullion grid every ``cell`` metres, per-pane tone."""
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    grid = _vmath(nodes, 'DIVIDE', uv.outputs['UV'], (cell, cell, 1.0))
    frac = _vmath(nodes, 'FRACTION', grid)
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(frac, sep.inputs['Vector'])
    fx, fy = sep.outputs['X'], sep.outputs['Y']
    mx = _math(nodes, 'MINIMUM', fx, _math(nodes, 'SUBTRACT', 1.0, fx))
    my = _math(nodes, 'MINIMUM', fy, _math(nodes, 'SUBTRACT', 1.0, fy))
    mask = _math(nodes, 'MAXIMUM', _math(nodes, 'LESS_THAN', mx, 0.05), _math(nodes, 'LESS_THAN', my, 0.035))

    cid = _vmath(nodes, 'FLOOR', grid)
    wn = nodes.new('ShaderNodeTexWhiteNoise')
    links.new(cid, wn.inputs['Vector'])
    tone = _ramp(nodes, [
        (0.0, (0.008, 0.012, 0.018)),
        (0.75, (0.03, 0.06, 0.09)),
        (0.92, (0.07, 0.12, 0.16)),
        (0.97, (0.30, 0.31, 0.29)),
    ])
    links.new(wn.outputs['Value'], tone.inputs['Fac'])

    _, fac, a, b, out = _mix(nodes)
    links.new(mask, fac)
    links.new(tone.outputs['Color'], a)
    b.default_value = (*mullion, 1.0)
    links.new(out, p.inputs['Base Color'])
    _set(p, 'Metallic', 0.0)
    links.new(_math(nodes, 'MULTIPLY_ADD', mask, 0.28, 0.12), p.inputs['Roughness'])
    _set(p, 'Specular IOR Level', 0.2)
    _coat(nodes, links, p, mask)
    return mat


def _coat(nodes, links, p, frame_mask, ior=3.0, tint=(0.82, 0.93, 1.0)):
    """Anti-reflection-coated architectural glass: a tinted mirror coat over the base.

    IOR 3 gives ~25 % normal-incidence reflectance (like a blue solar-control
    coating) rising to a full mirror at grazing angles; frames get only a sheen.
    """
    links.new(_math(nodes, 'MULTIPLY_ADD', frame_mask, -0.75, 1.0), p.inputs['Coat Weight'])
    _set(p, 'Coat Roughness', 0.03)
    _set(p, 'Coat IOR', ior)
    _set(p, 'Coat Tint', (*tint, 1.0))


# ---------------------------------------------------------------------------
# site
# ---------------------------------------------------------------------------
def lawn(name, c_dark=(0.05, 0.13, 0.02), c_light=(0.15, 0.30, 0.045)):
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    tc = nodes.new('ShaderNodeTexCoord')
    big = nodes.new('ShaderNodeTexNoise')
    big.inputs['Scale'].default_value = 0.12
    big.inputs['Detail'].default_value = 2.0
    links.new(tc.outputs['Object'], big.inputs['Vector'])
    fine = nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 14.0
    fine.inputs['Detail'].default_value = 2.0
    links.new(tc.outputs['Object'], fine.inputs['Vector'])
    ramp = _ramp(nodes, [(0.30, c_dark), (0.70, c_light)])
    links.new(big.outputs['Fac'], ramp.inputs['Fac'])
    _, fac, a, b, out = _mix(nodes, 'MULTIPLY')
    fac.default_value = 1.0
    links.new(ramp.outputs['Color'], a)
    fine_ramp = _ramp(nodes, [(0.3, (0.50, 0.56, 0.45)), (0.7, (1.35, 1.35, 1.2))])
    links.new(fine.outputs['Fac'], fine_ramp.inputs['Fac'])
    links.new(fine_ramp.outputs['Color'], b)
    links.new(out, p.inputs['Base Color'])
    _set(p, 'Roughness', 0.8)
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.5
    bump.inputs['Distance'].default_value = 0.04
    links.new(fine.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return mat


def pavers(name, base=(0.40, 0.39, 0.37), joint=(0.22, 0.22, 0.21), size=(0.9, 0.45), rough=0.5):
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    tc = nodes.new('ShaderNodeTexCoord')
    brick = nodes.new('ShaderNodeTexBrick')
    brick.offset = 0.5
    brick.inputs['Scale'].default_value = 1.0
    brick.inputs['Mortar Size'].default_value = 0.012
    brick.inputs['Brick Width'].default_value = size[0]
    brick.inputs['Row Height'].default_value = size[1]
    brick.inputs['Color1'].default_value = (*base, 1.0)
    brick.inputs['Color2'].default_value = (base[0] * 0.9, base[1] * 0.9, base[2] * 0.92, 1.0)
    brick.inputs['Mortar'].default_value = (*joint, 1.0)
    links.new(tc.outputs['Object'], brick.inputs['Vector'])
    links.new(brick.outputs['Color'], p.inputs['Base Color'])
    _set(p, 'Roughness', rough)
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.2
    bump.inputs['Distance'].default_value = 0.01
    links.new(brick.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], p.inputs['Normal'])
    return mat


def foliage(name, c_dark=(0.03, 0.085, 0.015), c_mid=(0.08, 0.20, 0.03), c_light=(0.17, 0.33, 0.05)):
    """Leaves: diffuse + translucency so sun-lit crowns glow; coarse patches x fine speckle."""
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for n in list(nodes):
        nodes.remove(n)
    out = nodes.new('ShaderNodeOutputMaterial')
    mix = nodes.new('ShaderNodeMixShader')
    diff = nodes.new('ShaderNodeBsdfDiffuse')
    trans = nodes.new('ShaderNodeBsdfTranslucent')
    mix.inputs['Fac'].default_value = 0.3
    tc = nodes.new('ShaderNodeTexCoord')
    coarse = nodes.new('ShaderNodeTexNoise')
    coarse.inputs['Scale'].default_value = 0.45
    coarse.inputs['Detail'].default_value = 1.0
    coarse.inputs['Roughness'].default_value = 0.6
    links.new(tc.outputs['Object'], coarse.inputs['Vector'])
    fine = nodes.new('ShaderNodeTexNoise')
    fine.inputs['Scale'].default_value = 7.0
    fine.inputs['Detail'].default_value = 2.0
    links.new(tc.outputs['Object'], fine.inputs['Vector'])
    ramp = _ramp(nodes, [(0.25, c_dark), (0.55, c_mid), (0.80, c_light)])
    links.new(coarse.outputs['Fac'], ramp.inputs['Fac'])
    speck = _ramp(nodes, [(0.3, (0.55, 0.60, 0.50)), (0.7, (1.40, 1.40, 1.25))])
    links.new(fine.outputs['Fac'], speck.inputs['Fac'])
    _, fac, a, b, col = _mix(nodes, 'MULTIPLY')
    fac.default_value = 1.0
    links.new(ramp.outputs['Color'], a)
    links.new(speck.outputs['Color'], b)
    links.new(col, diff.inputs['Color'])
    links.new(col, trans.inputs['Color'])
    links.new(diff.outputs['BSDF'], mix.inputs[1])
    links.new(trans.outputs['BSDF'], mix.inputs[2])
    links.new(mix.outputs['Shader'], out.inputs['Surface'])
    return mat


def facade_grid(name, wall=(0.46, 0.44, 0.40), win=(0.06, 0.10, 0.15), bay=(3.6, 3.0), win_frac=(0.6, 0.55)):
    """Cheap window grid for secondary / background blocks (metric box UVs)."""
    mat = bpy.data.materials.new(name)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    p = _principled(mat)
    uv = nodes.new('ShaderNodeUVMap')
    uv.uv_map = 'UVMap'
    sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(uv.outputs['UV'], sep.inputs['Vector'])
    fu = _math(nodes, 'FRACT', _math(nodes, 'DIVIDE', sep.outputs['X'], bay[0]))
    fv = _math(nodes, 'FRACT', _math(nodes, 'DIVIDE', sep.outputs['Y'], bay[1]))
    du = _math(nodes, 'ABSOLUTE', _math(nodes, 'SUBTRACT', fu, 0.5))
    dv = _math(nodes, 'ABSOLUTE', _math(nodes, 'SUBTRACT', fv, 0.5))
    mask = _math(nodes, 'MULTIPLY',
                 _math(nodes, 'LESS_THAN', du, win_frac[0] * 0.5),
                 _math(nodes, 'LESS_THAN', dv, win_frac[1] * 0.5))
    _, fac, a, b, out = _mix(nodes)
    a.default_value = (*wall, 1.0)
    b.default_value = (*win, 1.0)
    links.new(mask, fac)
    links.new(out, p.inputs['Base Color'])
    links.new(_math(nodes, 'MULTIPLY_ADD', mask, -0.4, 0.7), p.inputs['Roughness'])
    links.new(_math(nodes, 'MULTIPLY_ADD', mask, 0.6, 0.0), p.inputs['Metallic'])
    return mat
