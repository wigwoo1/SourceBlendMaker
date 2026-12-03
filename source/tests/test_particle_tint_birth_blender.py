"""Verify per-particle light queries reach distinct saved mesh colors."""

import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import test_particle_child_cp_blender as fixture

bpy = fixture.bpy


@unittest.skipIf(bpy is None, 'Run with Blender Python')
class MapLightBirthTests(unittest.TestCase):
    def test_mesh_colors_follow_each_particle_birth_position(self):
        from particle_bake import bake
        from particle_sprite_state import linear_color
        from particle_tint_provider import SceneTintProvider

        base = fixture.ChildControlPointBakeTests()
        base.setUp()
        origin = next(o for o in base.scene.objects if o.get('sfm_transform_id') == 'cp0')
        origin.location.x = 5.
        definition = fixture.definition('lit birth fixture', 0, None,
                                        fixture.module('emit_instantaneously', num_to_emit=3), (0, 0, 0))
        definition['modules']['initializers'][0] = fixture.module('Position Within Box Random', min=(-2, 0, 0), max=(2, 0, 0))
        definition['modules']['initializers'].append(fixture.module('Color Lit Per Particle', **{'light bias': 1.}))

        def query(cp, position, time):
            self.assertIsNone(cp)
            return round(position[0] * 30), 80, 120, 0

        def unexpected_control_query(cp, time):
            self.fail('Per-particle lighting sampled the control point cache')

        provider = SceneTintProvider([definition], unexpected_control_query, query,
                                     scale=1., context_position=(0., 0., 0.))
        descriptor = {'definitions': [definition], 'control_points': [{'id': 'cp0'}], 'random_seed': 1}
        records = bake(fixture.System(), descriptor, fixture.Shot(), base.scene, [1], [0.], 10.,
                       {'fixture.vmt': base.material}, fixture.Curves, scale=1., tint_provider=provider)
        record, = records
        self.assertIsNone(record.get('reason'), records)
        self.assertEqual(record['particle_map_light'], {'light_bias': 1., 'samples_birth_position': True})
        self.assertEqual(provider.particle_queries, {0: 3})
        samples = provider.particle_query_samples
        self.assertEqual(len({s['packed'][0] for s in samples}), 3)
        mesh = next(obj.data for obj in base.scene.objects if obj.get('sfm_baked_frame') == 1)
        self.assertEqual(len(mesh.polygons), 3)
        colors = mesh.color_attributes['sfm_particle_color'].data
        for face, sample in zip(mesh.polygons, samples):
            center_x = sum(mesh.vertices[index].co.x for index in face.vertices) / len(face.vertices)
            self.assertAlmostEqual(center_x, sample['point'][0], places=5)
            for got, expected in zip(colors[face.loop_start].color, linear_color(sample['packed'])):
                self.assertAlmostEqual(got, expected, places=6)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)
