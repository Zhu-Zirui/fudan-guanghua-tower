"""Build the Guanghua Tower scene from scratch and save it as scenes/guanghua_tower.blend.

    blender --python blender/build_scene.py            # interactive round, window stays open
    blender --background --python build_scene.py       # headless rebuild

Environment knobs (all optional):
    GH_PREVIEW_DIR     folder for quick preview renders of every camera (default ../_scratch/preview)
    GH_PREVIEW_RES     preview resolution, default 640x360
    GH_PREVIEW_SAMPLES preview samples, default 16
    GH_NO_PREVIEW=1    skip previews
    GH_PROFILE         lighting: auto (each camera's own) | day | morning | golden | dusk | night
    GH_MARKER          file that is written only after save + previews succeeded
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'lib'))

import bpy  # noqa: E402

import building  # noqa: E402
import geom  # noqa: E402
import mats  # noqa: E402
import scene_setup  # noqa: E402
import site_env  # noqa: E402

ROOT = os.path.dirname(HERE)
BLEND_PATH = os.environ.get('GH_BLEND_PATH', os.path.join(ROOT, 'scenes', 'guanghua_tower.blend'))


def make_materials():
    m = {}
    m['stone'] = mats.stone_panels('GranitePanels')
    m['tower_glass'] = mats.tower_glass('TowerWindowGlass')
    m['curtain'] = mats.curtain_glass('CurtainWallGlass')
    m['slot'] = mats.stone_panels('ShadowSlotStone', base=(0.30, 0.29, 0.28), joint=(0.12, 0.12, 0.12), panel=(1.2, 2.2))
    m['gold'] = mats.simple('GoldenColumns', (0.76, 0.62, 0.40), rough=0.32, metal=0.45, coat=0.2)
    m['dark'] = mats.simple('DarkInterior', (0.015, 0.015, 0.018), rough=0.9)
    m['metal'] = mats.simple('Metalwork', (0.22, 0.22, 0.23), rough=0.35, metal=0.85)
    m['roof'] = mats.simple('RoofMembrane', (0.33, 0.34, 0.35), rough=0.85)
    m['cream'] = mats.limestone('PenthouseCladding', base=(0.72, 0.71, 0.68), rough=0.5)
    m['blue_panel'] = mats.simple('LouvrePanelsBlue', (0.20, 0.42, 0.68), rough=0.35, metal=0.6)
    m['pyramid'] = mats.simple('PyramidGlass', (0.02, 0.05, 0.09), rough=0.25, coat=1.0,
                               coat_ior=3.0, coat_tint=(0.82, 0.93, 1.0))
    m['pavers'] = mats.pavers('GranitePaving')
    m['facade_grid'] = mats.facade_grid('BackdropFacade')
    m['campus'] = mats.lawn('CampusGround', c_dark=(0.13, 0.16, 0.10), c_light=(0.27, 0.29, 0.22))
    m['lawn'] = mats.lawn('Lawn')
    m['asphalt'] = mats.simple('Asphalt', (0.035, 0.035, 0.037), rough=0.85)
    m['white'] = mats.simple('RoadPaint', (0.80, 0.80, 0.78), rough=0.6)
    m['fence_white'] = mats.simple('FencePaint', (0.85, 0.85, 0.83), rough=0.4)
    m['bark'] = mats.simple('Bark', (0.17, 0.14, 0.12), rough=0.9)
    m['leaves'] = mats.foliage('Leaves')
    m['lamp_globe'] = mats.simple('LampGlobe', (0.9, 0.9, 0.86), rough=0.25, emission=(1.0, 0.8, 0.55))
    return m


def scene_stats():
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.data.users == 1)
    tris += sum(o.data.users and sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.data.users > 1)
    return len(bpy.data.objects), len(objs), tris


def show_camera_view():
    """Interactive round only: put the 3D viewports into the hero camera with material preview."""
    if bpy.app.background:
        return
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != 'VIEW_3D':
                continue
            for space in area.spaces:
                if space.type == 'VIEW_3D':
                    space.region_3d.view_perspective = 'CAMERA'
                    space.shading.type = 'MATERIAL'
            area.tag_redraw()


def main():
    t0 = time.time()
    geom.reset_scene()
    scene = bpy.context.scene
    scene.name = 'Guanghua Tower'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.length_unit = 'METERS'

    c_building = geom.make_collection('Guanghua Tower')
    c_site = geom.make_collection('Site')
    c_veg = geom.make_collection('Vegetation')
    c_light = geom.make_collection('Lighting and Cameras')

    m = make_materials()
    building.build(m, c_building)
    site_env.build(m, c_site, c_veg)
    scene_setup.lighting(c_light)
    cams = scene_setup.create_cameras(c_light)
    scene_setup.render_settings(samples=256, resolution=(1920, 1080))
    scene_setup.apply_profile(scene_setup.camera_profile('hero_front', os.environ.get('GH_PROFILE', 'auto')))

    os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, compress=True)
    n_obj, n_mesh, tris = scene_stats()
    print('SCENE objects=%d meshes=%d tris=%d build=%.1fs' % (n_obj, n_mesh, tris, time.time() - t0))

    if not os.environ.get('GH_NO_PREVIEW'):
        pdir = os.environ.get('GH_PREVIEW_DIR', os.path.join(ROOT, '..', '_scratch', 'preview'))
        os.makedirs(pdir, exist_ok=True)
        res = tuple(int(v) for v in os.environ.get('GH_PREVIEW_RES', '640x360').lower().split('x'))
        spp = int(os.environ.get('GH_PREVIEW_SAMPLES', '16'))
        for name, cam in cams.items():
            path = os.path.join(pdir, name + '.png')
            t1 = time.time()
            scene_setup.apply_profile(scene_setup.camera_profile(name, os.environ.get('GH_PROFILE', 'auto')))
            scene_setup.render_camera(cam, path, res, spp)
            print('PREVIEW %s %.1fs' % (path, time.time() - t1), flush=True)

    marker = os.environ.get('GH_MARKER')
    if marker:
        with open(marker, 'w', encoding='utf-8') as fh:
            fh.write('ok %.1fs\n' % (time.time() - t0))
    print('BUILD_DONE total=%.1fs' % (time.time() - t0), flush=True)
    show_camera_view()


def _write(path, text):
    if path:
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(text)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        print(tb, file=sys.stderr)
        if not bpy.app.background:
            # keep the interactive window in a saved state so it closes without a prompt
            try:
                os.makedirs(os.path.dirname(BLEND_PATH), exist_ok=True)
                bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH, compress=True)
            except Exception:
                pass
        _write(os.environ.get('GH_LOG'), tb)
        _write(os.environ.get('GH_MARKER'), 'FAIL\n' + tb)
        raise
