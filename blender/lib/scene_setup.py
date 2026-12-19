"""Sky, sun, cameras, render settings and lighting profiles.

Brightness is calibrated rather than guessed: ``measure_sky`` renders a white
Lambertian plate under the physical sky (sun off) and reads back its radiance,
which equals (horizontal sky irradiance) / pi.  A profile then sets the sun lamp
from a direct/diffuse irradiance ratio and the exposure from where the sky should
sit on the display curve, so day / golden hour / dusk / night stay consistent.
"""
import math
import os
import tempfile

import bpy
from mathutils import Vector

import building as B

Z = B.Z_LAWN

# name, location, aim point (x, y are used for the yaw; z for free cameras), lens (mm), options
#   level + shift_y : architectural shift lens, verticals stay parallel
#   pitch           : camera tilted up by that many degrees (natural "standing on the lawn" view)
#   profile         : lighting profile this camera is meant to be rendered with
# The north front never gets direct sun at 31 N, so cameras looking at it use the
# sky-lit "day" look, the NW view uses the low evening sun on the west faces and
# the NE views use morning sun on the east faces.
CAMERAS = [
    ('hero_front',      (6.0, 156.0, Z + 1.7),     (0.0, 16.0, 0.0),          20.0, dict(pitch=21.5, profile='day')),
    ('three_quarter',   (-118.0, 150.0, Z + 1.7),  (-14.0, 16.0, 0.0),        24.0, dict(pitch=20.5, profile='golden')),
    ('plaza_low',       (62.0, 60.0, Z + 2.6),     (21.0, 16.0, 56.0),        20.0, dict(free=True, profile='morning')),
    ('aerial',          (238.0, 305.0, 168.0),     (0.0, -16.0, 46.0),        45.0, dict(free=True, profile='morning')),
    ('crown_detail',    (94.0, 120.0, 106.0),      (6.0, 0.0, 131.0),         50.0, dict(free=True, profile='morning')),
    ('south_elevation', (-30.0, -200.0, Z + 1.7),  (0.0, -10.0, 0.0),         28.0, dict(pitch=17.0, profile='morning')),
    # orthographic elevation: no perspective, so proportions can be checked against the photos
    # (an ortho camera only "stands" somewhere for occlusion - keep it inside the lawn)
    ('north_elevation', (0.0, 150.0, 69.0),        (0.0, 16.0, 0.0),         50.0, dict(ortho=272.0, res=(2160, 1215), profile='day')),
]

PROFILES_ORDER = ('auto', 'day', 'morning', 'golden', 'dusk', 'night')


def camera_profile(name, requested):
    """Profile for a camera: the requested one, or the camera's own when 'auto'."""
    if requested != 'auto':
        return requested
    for cam_name, _, _, _, opt in CAMERAS:
        if cam_name == name:
            return opt.get('profile', 'day')
    return 'day'

# dni_dhi = direct normal / diffuse horizontal irradiance (clear sky ~7.5 at 30 deg,
# ~5 near the horizon, 2.5 around sunset); sky_ref = display-referred sky radiance
# after exposure (0.45 is a bright but still saturated blue under AgX).
PROFILES = {
    'day':     dict(az=240.0, el=32.0, dni_dhi=7.5, sky_ref=0.45, lit=0.0, lamp=0.0, sun_color=(1.0, 0.965, 0.91)),
    'morning': dict(az=118.0, el=38.0, dni_dhi=7.5, sky_ref=0.45, lit=0.0, lamp=0.0, sun_color=(1.0, 0.97, 0.92)),
    'golden':  dict(az=256.0, el=15.0, dni_dhi=6.5, sky_ref=0.42, lit=0.5, lamp=0.0, sun_color=(1.0, 0.84, 0.66)),
    'dusk':    dict(az=262.0, el=3.0, dni_dhi=2.5, sky_ref=0.30, lit=4.0, lamp=25.0, sun_color=(1.0, 0.55, 0.30)),
    'night':   dict(az=262.0, el=-6.0, dni_dhi=0.0, sky_ref=0.12, lit=5.0, lamp=40.0, sun_color=(1.0, 0.70, 0.50)),
}


def _collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def _aim(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def create_cameras(col):
    cams = {}
    for name, loc, aim, lens, opt in CAMERAS:
        cam = bpy.data.cameras.new(name)
        cam.lens = lens
        cam.sensor_width = 36.0
        cam.sensor_fit = 'HORIZONTAL'
        cam.clip_start = 0.5
        cam.clip_end = 6000.0
        obj = bpy.data.objects.new('CAM_' + name, cam)
        col.objects.link(obj)
        obj.location = loc
        if 'ortho' in opt:
            cam.type = 'ORTHO'
            cam.ortho_scale = opt['ortho']
        if opt.get('free'):
            _aim(obj, aim)
        else:
            dx, dy = aim[0] - loc[0], aim[1] - loc[1]
            obj.rotation_euler = (math.radians(90.0 + opt.get('pitch', 0.0)), 0.0, math.atan2(-dx, dy))
            if 'shift_y' in opt:
                cam.shift_y = opt['shift_y']
        cams[name] = obj
    bpy.context.scene.camera = cams['hero_front']
    return cams


def _try_set(obj, attr, value):
    try:
        setattr(obj, attr, value)
        return True
    except (TypeError, ValueError, AttributeError):
        return False


def lighting(col, sun_azimuth=240.0, sun_elevation=32.0, sky_strength=1.0):
    """Physical sky (no sun disc) + a Sun lamp; the lamp's energy is set by apply_profile."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new('Guanghua_Sky')
    scene.world = world
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = next(n for n in nodes if n.type == 'BACKGROUND')
    sky = nodes.new('ShaderNodeTexSky')
    sky.name = 'SKY'
    for st in ('MULTIPLE_SCATTERING', 'NISHITA', 'SINGLE_SCATTERING', 'HOSEK_WILKIE'):
        if _try_set(sky, 'sky_type', st):
            break
    sky.sun_disc = False
    _try_set(sky, 'altitude', 8.0)
    apply_sun_geometry(sky, sun_azimuth, sun_elevation)
    links.new(sky.outputs['Color'], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = sky_strength

    sun_data = bpy.data.lights.new('Sun', 'SUN')
    sun_data.energy = 0.0
    sun_data.angle = math.radians(0.53)
    sun_data.color = (1.0, 0.965, 0.91)
    sun = bpy.data.objects.new('SUN', sun_data)
    col.objects.link(sun)
    aim_sun(sun, sun_azimuth, sun_elevation)
    return sun


def apply_sun_geometry(sky, azimuth, elevation):
    """Point the sky model's bright patch the same way as the sun lamp."""
    _try_set(sky, 'sun_elevation', math.radians(elevation))
    _try_set(sky, 'sun_rotation', math.radians(azimuth))
    _try_set(sky, 'sun_intensity', 1.0)


def aim_sun(sun, azimuth, elevation):
    a, e = math.radians(azimuth), math.radians(elevation)
    to_sun = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))
    sun.rotation_euler = (-to_sun).to_track_quat('-Z', 'Y').to_euler()


def measure_sky(sun_azimuth, sun_elevation, samples=48):
    """Radiance of a white Lambertian plate under the sky alone (= E_horizontal / pi)."""
    scene = bpy.context.scene
    state = (scene.camera, scene.render.resolution_x, scene.render.resolution_y,
             scene.render.resolution_percentage, scene.cycles.samples,
             scene.render.image_settings.file_format, scene.render.image_settings.color_depth,
             scene.render.image_settings.color_mode, scene.view_settings.view_transform,
             scene.view_settings.look, scene.view_settings.exposure, scene.render.filepath,
             scene.render.use_persistent_data)
    sun = bpy.data.objects.get('SUN')
    sun_energy = sun.data.energy if sun else None
    if sun:
        sun.data.energy = 0.0
    apply_sun_geometry(scene.world.node_tree.nodes['SKY'], sun_azimuth, sun_elevation)

    # the rig sits 5 km up, far from everything in the scene (only the sky lights it)
    zc = 5000.0
    me = bpy.data.meshes.new('CAL_plate')
    me.from_pydata([(-5000, -5000, zc), (5000, -5000, zc), (5000, 5000, zc), (-5000, 5000, zc)], [], [(0, 1, 2, 3)])
    me.update()
    mat = bpy.data.materials.new('CAL_white')
    p = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value = (1.0, 1.0, 1.0, 1.0)
    p.inputs['Roughness'].default_value = 1.0
    p.inputs['Specular IOR Level'].default_value = 0.0
    me.materials.append(mat)
    plate = bpy.data.objects.new('CAL_plate', me)
    scene.collection.objects.link(plate)
    cam = bpy.data.cameras.new('CAL_cam')
    cam.lens = 50.0
    cam.clip_end = 20000.0
    camOb = bpy.data.objects.new('CAL_cam', cam)
    scene.collection.objects.link(camOb)
    camOb.location = (0.0, 0.0, zc + 50.0)
    scene.camera = camOb

    scene.render.resolution_x = scene.render.resolution_y = 32
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = 'OPEN_EXR'
    scene.render.image_settings.color_depth = '32'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'Standard'
    _try_set(scene.view_settings, 'look', 'None')
    scene.view_settings.exposure = 0.0
    scene.render.use_persistent_data = False
    fd, path = tempfile.mkstemp(suffix='.exr')
    os.close(fd)
    scene.render.filepath = path
    bpy.ops.render.render('EXEC_DEFAULT', write_still=True)
    img = bpy.data.images.load(path)
    px = img.pixels[:]
    n = len(px) // 4
    radiance = sum(px[4 * i] + px[4 * i + 1] + px[4 * i + 2] for i in range(n)) / (3.0 * n)
    bpy.data.images.remove(img)
    try:
        os.remove(path)
    except OSError:
        pass

    bpy.data.objects.remove(camOb, do_unlink=True)
    bpy.data.objects.remove(plate, do_unlink=True)
    bpy.data.meshes.remove(me)
    bpy.data.materials.remove(mat)

    if sun:
        sun.data.energy = sun_energy
    (scene.camera, scene.render.resolution_x, scene.render.resolution_y,
     scene.render.resolution_percentage, scene.cycles.samples,
     scene.render.image_settings.file_format, scene.render.image_settings.color_depth,
     scene.render.image_settings.color_mode, scene.view_settings.view_transform,
     scene.view_settings.look, scene.view_settings.exposure, scene.render.filepath,
     scene.render.use_persistent_data) = state
    return radiance


def apply_profile(profile='day', sun_azimuth=None, sun_elevation=None):
    """Day / golden / dusk / night.  Returns the measured sky radiance."""
    p = dict(PROFILES[profile])
    if sun_azimuth is not None:
        p['az'] = sun_azimuth
    if sun_elevation is not None:
        p['el'] = sun_elevation
    scene = bpy.context.scene
    sky = scene.world.node_tree.nodes['SKY']
    radiance = measure_sky(p['az'], p['el'])

    sun = bpy.data.objects['SUN']
    sun.data.energy = p['dni_dhi'] * math.pi * radiance
    sun.data.color = p['sun_color']
    aim_sun(sun, p['az'], p['el'])
    apply_sun_geometry(sky, p['az'], p['el'])
    for n in scene.world.node_tree.nodes:
        if n.type == 'BACKGROUND':
            n.inputs['Strength'].default_value = 1.0

    lit = bpy.data.materials.get('TowerWindowGlass')
    lit_node = lit.node_tree.nodes.get('LIT_STRENGTH') if lit else None
    if lit_node:
        lit_node.outputs[0].default_value = p['lit']
    globe = bpy.data.materials.get('LampGlobe')
    if globe:
        gp = next(n for n in globe.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        gp.inputs['Emission Strength'].default_value = p['lamp']
    scene.view_settings.exposure = math.log2(p['sky_ref'] / max(radiance, 1e-6))
    print('PROFILE %s sky_radiance=%.4f sun=%.2f exposure=%.2f' % (profile, radiance, sun.data.energy, scene.view_settings.exposure))
    return radiance


def render_settings(samples=256, resolution=(1920, 1080)):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    cy = scene.cycles
    cy.device = 'CPU'
    cy.samples = samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.03
    cy.use_denoising = True
    for attr, val in (('denoiser', 'OPENIMAGEDENOISE'), ('denoising_input_passes', 'RGB_ALBEDO_NORMAL'),
                      ('denoising_prefilter', 'FAST'), ('denoising_use_gpu', False)):
        _try_set(cy, attr, val)
    cy.max_bounces = 6
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 3
    cy.transmission_bounces = 2
    cy.transparent_max_bounces = 4
    cy.volume_bounces = 0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 1.0
    cy.sample_clamp_indirect = 40.0      # the sky model is physically scaled: sunlit walls are bright
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'
    scene.render.image_settings.compression = 25
    vs = scene.view_settings
    for vt in ('AgX', 'Filmic', 'Standard'):
        if _try_set(vs, 'view_transform', vt):
            break
    items = [e.identifier for e in vs.bl_rna.properties['look'].enum_items]
    for cand in items:
        if 'Medium High Contrast' in cand:
            _try_set(vs, 'look', cand)
            break
    vs.exposure = 0.0
    vs.gamma = 1.0


def render_camera(cam_obj, path, resolution, samples):
    scene = bpy.context.scene
    scene.camera = cam_obj
    scene.render.resolution_x, scene.render.resolution_y = resolution
    scene.cycles.samples = samples
    scene.render.filepath = path
    # EXEC_DEFAULT keeps the render synchronous inside the interactive window
    bpy.ops.render.render('EXEC_DEFAULT', write_still=True)
    return path
