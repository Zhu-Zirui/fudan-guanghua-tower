"""Render finished stills from the saved scene (run headless).

    blender -b scenes/guanghua_tower.blend --python blender/render.py -- \
        [--camera hero_front ...] [--profile auto|day|morning|golden|dusk|night]
        [--samples 160] [--res 1920x1080] [--out renders]

Without --camera every camera in scene_setup.CAMERAS is rendered.  With the
default profile 'auto' each camera uses its own lighting (see CAMERAS); an
explicit profile is applied to all rendered cameras and gets a name suffix
(hero_front_dusk.png ...) so lighting sets can live side by side.
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'lib'))

import bpy  # noqa: E402

import scene_setup  # noqa: E402

ROOT = os.path.dirname(HERE)


def parse_args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser(description='Render Guanghua Tower stills')
    ap.add_argument('--camera', action='append', help='camera name (repeatable)')
    ap.add_argument('--profile', default='auto', choices=scene_setup.PROFILES_ORDER,
                    help="lighting profile; 'auto' uses each camera's own profile")
    ap.add_argument('--samples', type=int, default=160)
    ap.add_argument('--res', default='1920x1080')
    ap.add_argument('--out', default=os.path.join(ROOT, 'renders'))
    return ap.parse_args(argv)


def main():
    a = parse_args()
    res = tuple(int(v) for v in a.res.lower().split('x'))
    scene_setup.render_settings(samples=a.samples, resolution=res)
    os.makedirs(a.out, exist_ok=True)
    current = None
    for name, _, _, _, opt in scene_setup.CAMERAS:
        if a.camera and name not in a.camera:
            continue
        cam = bpy.data.objects.get('CAM_' + name)
        if cam is None:
            raise SystemExit('camera not found: ' + name)
        profile = scene_setup.camera_profile(name, a.profile)
        if profile != current:
            scene_setup.apply_profile(profile)
            current = profile
        suffix = '' if profile == 'day' else '_' + profile
        path = os.path.join(a.out, name + suffix + '.png')
        cam_res = tuple(opt['res']) if 'res' in opt else res
        t0 = time.time()
        scene_setup.render_camera(cam, path, cam_res, a.samples)
        print('RENDERED %s in %.0fs' % (path, time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
