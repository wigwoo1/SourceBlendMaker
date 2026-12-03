import unittest
from unittest.mock import patch

from particle_chronological import Graph


def descriptor(extra=()):
    return {'control_models': [{'id': 'model'}], 'definitions': [{
        'name': 'model birth fixture', 'instance_id': 0, 'parent_instance_id': None,
        'parameters': {}, 'modules': {
            'initializers': [{'function': 'Position on Model Random', 'parameters': {}}, *extra],
            'operators': [], 'forces': [], 'constraints': [], 'renderers': [],
            'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 1}}]}}]}


class ChronologicalModelBirthTests(unittest.TestCase):
    def test_model_birth_uses_both_buffers_and_preserves_spawn_offset_velocity(self):
        calls = []
        def birth(time, rng):
            calls.append(time)
            return (10., 20., 30.), (8., 20., 30.)
        graph = Graph(descriptor(), (99., 99., 99.), model_births={0: birth})
        state = {'offset': (1., 2., 3.), 'velocity': (10., 0., 0.),
                 'radius': 1., 'alpha': .5, 'rgb': (1., 1., 1.)}
        with patch('particle_chronological.sample', return_value=state):
            graph.advance_to(.015, lambda t: ((99., 99., 99.), None))
        particle, = graph.collections[0].particles
        self.assertEqual(calls, [0.])
        self.assertEqual(particle['current'], (11., 22., 33.))
        # The first native previous interval is .05. Model history and the
        # additive velocity shift both survive; CP0 is not the birth position.
        self.assertAlmostEqual(particle['previous'][0], 8.5)
        self.assertEqual(particle['previous'][1:], (22., 33.))

    def test_missing_binding_does_not_fall_back_to_control_position(self):
        with self.assertRaisesRegex(ValueError, 'evaluated model binding'):
            Graph(descriptor(), (0., 0., 0.))

    def test_mixed_spatial_initializers_are_rejected(self):
        for name in ('Position Within Sphere Random', 'Position From Parent Particles',
                     'Position Within Box Random', 'Velocity Inherit from Control Point'):
            with self.assertRaisesRegex(ValueError, 'Combined model'):
                Graph(descriptor([{'function': name, 'parameters': {}}]), (0., 0., 0.),
                      model_births={0: lambda time, rng: ((0., 0., 0.), (0., 0., 0.))})
