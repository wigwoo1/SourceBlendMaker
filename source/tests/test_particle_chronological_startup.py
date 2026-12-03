import unittest
from unittest.mock import patch

from particle_chronological import Graph, HOST_INTERVAL


def definition(identity=0, parent=None, initial=3, capacity=1000, emit=True, **extra):
    return {'name': 'startup', 'instance_id': identity, 'parent_instance_id': parent,
            'parameters': {'initial_particles': initial, 'max_particles': capacity},
            'modules': {'emitters': [{'function': 'emit_instantaneously',
                                     'parameters': {'num_to_emit': 3}}] if emit else [],
                        'initializers': [], 'operators': [], 'forces': [],
                        'constraints': [], 'renderers': []}, **extra}


def sample(*args, **kwargs):
    return {'offset': (0., 0., 0.), 'velocity': (20., 0., 0.),
            'radius': 1., 'alpha': 1., 'rgb': (1., 1., 1.)}


@patch('particle_chronological.sample', side_effect=sample)
class StartupTests(unittest.TestCase):
    def test_startup_and_regular_burst_both_survive_and_have_unique_ids(self, _):
        graph = Graph({'definitions': [definition()]}, (0., 0., 0.))
        control = lambda time: ((0., 0., 0.), None)
        graph.advance_to(0., control)
        part = graph.collections[0]
        self.assertEqual(part.birth_count, 3)
        self.assertEqual(part.emitter.remaining, 3)
        self.assertEqual([p['creation'] for p in part.particles], [0.] * 3)
        # Startup velocity uses the stored 50 ms interval, before any tick.
        self.assertEqual(part.particles[0]['previous'], (-1., 0., 0.))
        graph.advance_to(.015, control)
        self.assertEqual(part.birth_count, 6)
        self.assertEqual([p['identity'] for p in part.particles], list(range(6)))
        graph.advance_to(.045, control)
        self.assertEqual(part.birth_count, 6)

    def test_batches_share_capacity_without_losing_emitter_accounting(self, _):
        graph = Graph({'definitions': [definition(capacity=5)]}, (0., 0., 0.))
        graph.advance_to(.015, lambda time: ((0., 0., 0.), None))
        part = graph.collections[0]
        self.assertEqual(len(part.particles), 5)
        self.assertEqual(part.birth_count, 5)
        self.assertEqual(part.emitter.remaining, 0)

    def test_initial_only_collection_is_not_finished_and_still_runs_operators(self, _):
        d = definition(emit=False)
        d['parameters']['lifetime'] = .03
        d['modules']['operators'] = [{'function': 'Lifespan Decay', 'parameters': {}}]
        graph = Graph({'definitions': [d]}, (0., 0., 0.))
        self.assertFalse(graph.finished())
        graph.advance_to(0., lambda time: ((0., 0., 0.), None))
        self.assertEqual(len(graph.collections[0].particles), 3)
        graph.advance_to(.06, lambda time: ((0., 0., 0.), None))
        self.assertEqual(graph.collections[0].birth_count, 3)
        self.assertTrue(graph.finished())

    def test_zero_rate_emitter_does_not_disable_startup(self, _):
        d = definition()
        d['modules']['emitters'] = [{'function': 'emit_continuously',
                                    'parameters': {'emission_rate': 0}}]
        graph = Graph({'definitions': [d]}, (0., 0., 0.))
        graph.advance_to(.015, lambda time: ((0., 0., 0.), None))
        self.assertEqual(graph.collections[0].birth_count, 3)

    def test_delay_crossing_waits_until_next_call_then_stamps_local_time(self, _):
        parent = definition(initial=0, emit=False)
        child = definition(1, 0, emit=False, child_link_parameters={'delay': .02})
        graph = Graph({'definitions': [parent, child]}, (0., 0., 0.))
        control = lambda time: ((time * 100., 0., 0.), None)
        graph.advance_to(.03, control)
        part = graph.collections[1]
        self.assertFalse(part.started)
        self.assertEqual(part.birth_count, 0)
        creation = part.clock.time
        self.assertGreater(creation, 0.)
        graph.advance_to(.045, control)
        self.assertTrue(part.started)
        self.assertEqual([p['creation'] for p in part.particles], [creation] * 3)
        self.assertAlmostEqual(part.particles[0]['previous'][0], 4.5 - 20. * HOST_INTERVAL, places=5)

    def test_startup_count_respects_installed_capacity_limit(self, _):
        graph = Graph({'definitions': [definition(initial=6000, capacity=8000, emit=False)]}, (0., 0., 0.))
        part = graph.collections[0]
        self.assertEqual(part.capacity, 5000)
        self.assertEqual(part.initial_count, 5000)

    def test_fractional_or_invalid_startup_count_is_rejected(self, _):
        for count in (-1, 1.5, float('nan')):
            with self.assertRaises(ValueError):
                Graph({'definitions': [definition(initial=count)]}, (0., 0., 0.))


if __name__ == '__main__':
    unittest.main()
