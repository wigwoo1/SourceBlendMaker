import math
import unittest

from mathutils import Matrix
from particle_chronological import Graph
from particle_distance_initializer import apply, settings
from particle_sprite_state import remap_scalars


class DistanceInitializerTests(unittest.TestCase):
    def params(self, **overrides):
        return {'control point': 1, 'output field': 7, 'distance minimum': 0.,
                'distance maximum': 10., 'output minimum': 1., 'output maximum': 0.,
                **overrides}

    def test_euclidean_distance_maps_to_alpha_and_clamps(self):
        fields = {7: 1.}
        apply(self.params(), fields, (0., 0., 0.), (0., 0., 0.),
              lambda cp: (3., 4., 0.))
        self.assertEqual(fields[7], .5)
        fields = {7: .7}
        apply(self.params(), fields, (0., 0., 0.), (0., 0., 0.),
              lambda cp: (20., 0., 0.))
        self.assertEqual(fields[7], 0.)

    def test_only_active_and_scalar_multiply_flags(self):
        fields = {7: .4}
        p = self.params(**{'only active within specified distance': True,
                           'output is scalar of initial random range': True})
        apply(p, fields, (0., 0., 0.), (0., 0., 0.), lambda cp: (20., 0., 0.))
        self.assertEqual(fields[7], .4)
        apply(p, fields, (0., 0., 0.), (0., 0., 0.), lambda cp: (5., 0., 0.))
        self.assertEqual(fields[7], .2)

    def test_line_of_sight_and_invalid_fields_fail_closed(self):
        with self.assertRaisesRegex(ValueError, 'line-of-sight'):
            settings(self.params(**{'ensure line of sight': True}))
        with self.assertRaisesRegex(ValueError, 'alpha output'):
            settings(self.params(**{'output field': 3}))
        with self.assertRaisesRegex(ValueError, 'ordered, nonnegative'):
            settings(self.params(**{'distance minimum': 3., 'distance maximum': 2.}))

    def test_scalar_dispatch_preserves_module_order(self):
        fields = {7: 1., 8: 0., 1: 2.}
        modules = [{'function': 'Remap Initial Distance to Control Point to Scalar',
                    'parameters': self.params()}]
        result = remap_scalars(fields, modules, birth_position=(0., 0., 0.),
            birth_offset=(0., 0., 0.), cp_vector_query=lambda cp: (5., 0., 0.))
        self.assertEqual(result[7], .5)

    def test_chronological_birth_uses_spawn_and_cp_positions_for_opacity(self):
        definition = {'name': 'distance fixture', 'instance_id': 0, 'parent_instance_id': None,
            'parameters': {'material': 'fixture.vmt', 'lifetime': 2., 'radius': 1.},
            'modules': {
                'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 1}}],
                'initializers': [
                    {'function': 'Position Within Box Random', 'parameters': {'min': [0., 0., 0.], 'max': [0., 0., 0.]}},
                    {'function': 'Remap Initial Scalar', 'parameters': {
                        'input field': 8, 'output field': 1, 'input minimum': 0.,
                        'input maximum': 1., 'output minimum': 2., 'output maximum': 4.}},
                    {'function': 'Remap Initial Distance to Control Point to Scalar', 'parameters': self.params()},
                ],
                'operators': [], 'forces': [], 'constraints': [], 'renderers': []}}
        points = {0: (10., 0., 0.), 1: (13., 4., 0.)}
        graph = Graph({'definitions': [definition]}, points)
        graph.advance_to(.015, lambda time: (points, Matrix.Identity(3).to_quaternion()))
        particle = graph.collections[0].particles[0]
        self.assertAlmostEqual(particle['initial_alpha'], .5)
        self.assertEqual(particle['lifetime'], 2.)
        self.assertEqual(particle['current'], (10., 0., 0.))
        self.assertIn(1, graph.force_control_points)

    def test_birth_position_initializer_after_distance_remap_is_rejected(self):
        definition = {'name': 'bad order', 'instance_id': 0, 'parent_instance_id': None,
            'parameters': {}, 'modules': {'emitters': [{'function': 'emit_instantaneously',
                'parameters': {'num_to_emit': 0}}], 'initializers': [
                {'function': 'Remap Initial Distance to Control Point to Scalar', 'parameters': self.params()},
                {'function': 'Position Modify Offset Random', 'parameters': {}}],
                'operators': [], 'forces': [], 'constraints': [], 'renderers': []}}
        with self.assertRaisesRegex(ValueError, 'must follow all birth-position'):
            Graph({'definitions': [definition]}, {0: (0., 0., 0.), 1: (1., 0., 0.)})

    def test_chronological_axis_rotation_graph_updates_scalar_oscillation(self):
        definition = {'name': 'scalar oscillator fixture', 'instance_id': 0, 'parent_instance_id': None,
            'parameters': {'initial_particles': 1, 'lifetime': 2., 'radius': 1.,
                           'color': [255, 255, 255, 25]},
            'modules': {'emitters': [], 'initializers': [], 'forces': [], 'constraints': [],
                'operators': [{'function': 'Oscillate Scalar', 'parameters': {
                    'oscillation field': 7, 'oscillation rate min': 1.,
                    'oscillation rate max': 1., 'oscillation frequency min': 1.,
                    'oscillation frequency max': 1., 'start time min': 0., 'start time max': 0.,
                    'end time min': 1., 'end time max': 1., 'proportional 0/1': True,
                    'start/end proportional': True, 'oscillation multiplier': 2.,
                    'oscillation start phase': .5}}], 'renderers': []}}
        graph = Graph({'definitions': [definition]}, (0., 0., 0.))
        control = lambda time: ((0., 0., 0.), Matrix.Identity(3).to_quaternion())
        graph.advance_to(0., control)
        particle = graph.collections[0].particles[0]
        initial = particle['alpha']
        graph.advance_to(.015, control)
        self.assertGreater(particle['alpha'], initial)


if __name__ == '__main__':
    unittest.main()
