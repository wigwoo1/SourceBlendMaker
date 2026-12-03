import unittest
from unittest.mock import patch

from particle_chronological import Graph, HOST_INTERVAL
from particle_vector_history import sample as vector_sample
from test_particle_chronological_startup import definition


def oscillator(**parameters):
    return {'function': 'Oscillate Vector', 'parameters': {
        'oscillation rate min': (1., 0., 0.), 'oscillation rate max': (1., 0., 0.),
        'oscillation frequency min': (0., 0., 0.), 'oscillation frequency max': (0., 0., 0.),
        **parameters}}


def birth(definition, rng, *args, **kwargs):
    return {'offset': (0., 0., 0.), 'velocity': (0., 0., 0.), 'radius': 1.,
            'alpha': 1., 'rgb': (.5, .5, .5),
            'vector_oscillations': {i: vector_sample(m['parameters'], rng)
                        for i, m in enumerate(definition['modules']['operators'])
                        if m['function'] == 'Oscillate Vector' and m['parameters'].get('operator enabled', True)}}


@patch('particle_chronological.sample', side_effect=birth)
class ChronologicalVectorTests(unittest.TestCase):
    def graph(self, operators, *, emit=False):
        d = definition(initial=0 if emit else 1, emit=False)
        d['modules']['operators'] = operators
        if emit:
            d['modules']['emitters'] = [{'function': 'emit_continuously',
                                         'parameters': {'emission_rate': 100.}}]
        return Graph({'definitions': [d]}, (0., 0., 0.))

    def advance(self, graph, seconds=.015):
        graph.advance_to(seconds, lambda t: ((0., 0., 0.), None))
        return graph.collections[0].particles[0]

    def test_acceleration_and_offset_modes_write_different_buffers(self, _):
        move = {'function': 'Movement Basic', 'parameters': {}}
        for offset in (False, True):
            with self.subTest(offset=offset):
                before = self.advance(self.graph([oscillator(**{'offset instead of accelerate position': offset}), move]))
                after = self.advance(self.graph([move, oscillator(**{'offset instead of accelerate position': offset})]))
                # With no velocity, updating both buffers produces translation;
                # updating only current position adds a displacement to movement.
                self.assertAlmostEqual(after['current'][0], HOST_INTERVAL, places=6)
                # Collection startup retains Source's 50 ms previous interval;
                # the first movement scales displacement by 15/50 ms.
                self.assertAlmostEqual(before['current'][0], HOST_INTERVAL if offset else HOST_INTERVAL*(1.+HOST_INTERVAL/.05), places=6)
                self.assertAlmostEqual(after['previous'][0], HOST_INTERVAL if offset else 0., places=6)

    def test_strength_scales_full_step_even_for_newborns(self, _):
        graph = self.graph([oscillator(**{'operator start fadeout': 0., 'operator end fadeout': .03})], emit=True)
        self.advance(graph)
        self.assertTrue(any(p['creation'] == graph.collections[0].clock.time for p in graph.collections[0].particles))
        for particle in graph.collections[0].particles:
            self.assertAlmostEqual(particle['current'][0], HOST_INTERVAL*.5, places=6)

    def test_color_clamps_and_keeps_operator_order(self, _):
        color = oscillator(**{'oscillation field': 6, 'oscillation rate min': (100., -100., 0.),
                             'oscillation rate max': (100., -100., 0.)})
        fade = {'function': 'Color Fade', 'parameters': {'color_fade': (0, 0, 0, 255),
                'fade_start_time': 0., 'fade_end_time': .001}}
        self.assertEqual(self.advance(self.graph([fade, color]))['rgb'], (1., 0., 0.))
        self.assertEqual(self.advance(self.graph([color, fade]))['rgb'], (0., 0., 0.))

    def test_zero_lifetime_from_a_preceding_collision_writer_skips_oscillation(self, _):
        graph = self.graph([oscillator()])
        particle = self.advance(graph)
        particle['lifetime'] = 0.
        before = dict(particle)
        self.advance(graph, .03)
        self.assertEqual(particle, before)

    def test_output_sampling_does_not_change_random_samples_or_motion(self, _):
        parameters = {'oscillation rate min': (5., 4., 3.), 'oscillation rate max': (-5., -4., -3.),
                      'oscillation frequency min': (1., 1., 1.), 'oscillation frequency max': (.5, .5, .5)}
        a = self.graph([oscillator(**parameters)])
        b = self.graph([oscillator(**parameters)])
        self.advance(a, .09)
        for time in (0., .012, .03, .031, .06, .09):
            b.advance_to(time, lambda t: ((0., 0., 0.), None))
        self.assertEqual(a.collections[0].particles, b.collections[0].particles)

    def test_full_translation_lock_and_vector_update_run_in_order(self, _):
        d = definition(initial=1, emit=False)
        d['modules']['operators'] = [oscillator(**{'offset instead of accelerate position': True}),
            {'function': 'Movement Lock to Control Point', 'parameters': {}}]
        graph = Graph({'definitions': [d]}, (1., 0., 0.))
        graph.advance_to(.03, lambda t: ((1.+10.*t, 0., 0.), None))
        p = graph.collections[0].particles[0]
        self.assertAlmostEqual(p['current'][0], 1.+.03+.15, places=5)
        self.assertEqual(p['current'], p['previous'])

    def test_unverified_fields_and_dispatch_transforms_still_fail(self, _):
        for parameters in ({'oscillation field': 2}, {'operator time scale min': 2.}):
            with self.subTest(parameters=parameters), self.assertRaises(ValueError):
                self.graph([oscillator(**parameters)])

    def test_disabled_operators_keep_original_birth_sample_indices(self, _):
        disabled = oscillator(**{'operator enabled': False})
        graph = self.graph([disabled, {'function': 'Movement Basic', 'parameters': {}}, oscillator()])
        particle = self.advance(graph)
        self.assertEqual(set(particle['vector_oscillations']), {2})
        self.assertAlmostEqual(particle['current'][0], HOST_INTERVAL, places=6)


if __name__ == '__main__':
    unittest.main()
