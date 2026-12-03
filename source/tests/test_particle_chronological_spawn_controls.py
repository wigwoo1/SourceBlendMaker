import unittest
from unittest.mock import patch

from particle_chronological import Graph


def descriptor(**sphere):
    return {'definitions': [{'name': 'CP1 sphere', 'instance_id': 0, 'parent_instance_id': None,
        'parameters': {}, 'modules': {
            'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 1}}],
            'initializers': [{'function': 'Position Within Sphere Random', 'parameters': {
                'control_point_number': 1, **sphere}}],
            'operators': [], 'forces': [], 'constraints': [], 'renderers': []}}]}


class SpawnControlTests(unittest.TestCase):
    def test_world_sphere_birth_uses_authored_control_instead_of_zero(self):
        points = {0: (100., 200., 300.), 1: (10., 20., 30.)}
        graph = Graph(descriptor(), points)
        state = {'offset': (1., 2., 3.), 'velocity': (0., 0., 0.),
                 'radius': 1., 'alpha': 1., 'rgb': (1., 1., 1.)}
        with patch('particle_chronological.sample', return_value=state):
            graph.advance_to(.015, lambda time: (points, None))
        self.assertEqual(graph.collections[0].particles[0]['current'], (11., 22., 33.))
        self.assertIn(1, graph.force_control_points)  # Retained by the scene-control sampler.

    def test_missing_authored_control_is_not_fabricated(self):
        with self.assertRaisesRegex(ValueError, 'missing control point 1'):
            Graph(descriptor(), (0., 0., 0.))

    def test_nonzero_local_orientation_and_random_control_selection_still_fail(self):
        for params in ({'bias in local system': True},
                       {'speed_in_local_coordinate_system_min': (1., 0., 0.)},
                       {'randomly distribute to highest supplied Control Point': True}):
            with self.assertRaises(ValueError):
                Graph(descriptor(**params), {0: (0., 0., 0.), 1: (10., 0., 0.)})
