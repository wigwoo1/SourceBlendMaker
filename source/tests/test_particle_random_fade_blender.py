"""Verify baked vertex opacity against the installed random fade-out curve."""

import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import test_particle_child_cp_blender as fixture

bpy = fixture.bpy


@unittest.skipIf(bpy is None, 'Run with Blender Python')
class RandomFadeBakeTests(unittest.TestCase):
    def test_authored_bias_does_not_override_easing_or_birth_alpha(self):
        from particle_bake import bake

        for ease in (False, True):
            with self.subTest(ease=ease):
                base = fixture.ChildControlPointBakeTests()
                base.setUp()
                definition = fixture.definition('random fade fixture', 0, None,
                    fixture.module('emit_instantaneously', num_to_emit=1), (0, 0, 0))
                definition['modules']['initializers'].append(
                    fixture.module('Alpha Random', alpha_min=192, alpha_max=192))
                definition['modules']['operators'].append(fixture.module('Alpha Fade Out Random', **{
                    'fade bias': .85, 'ease in and out': ease, 'fade out time min': .5,
                    'fade out time max': .5, 'proportional 0/1': False}))
                shot = fixture.Shot()
                shot.duration = 2.
                report, = bake(fixture.System(), {'definitions': [definition],
                    'control_points': [{'id': 'cp0'}], 'random_seed': 1}, shot, base.scene,
                    [1, 16], [0., 1.875], 8., {'fixture.vmt': base.material}, fixture.Curves, scale=1.)
                self.assertIsNone(report.get('reason'), report)
                self.assertEqual(report['random_alpha_fade_out'][0]['authored_bias'], .85)
                expected = (192 / 255) * (.15625 if ease else .25)
                for frame, opacity in ((1, 192 / 255), (16, expected)):
                    mesh = next(obj.data for obj in base.scene.objects if obj.get('sfm_baked_frame') == frame)
                    alpha = mesh.color_attributes['sfm_particle_color'].data[0].color[3]
                    self.assertAlmostEqual(alpha, opacity, places=6)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
