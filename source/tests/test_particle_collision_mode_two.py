import unittest

from particle_brush_trace import PreparedBrushTracer
from particle_collision_cache import CollisionCaches, ModeTwoCache
from particle_collision_settings import cached_settings
from particle_chronological import Graph, HOST_INTERVAL


def wall(distance=0.):
    return PreparedBrushTracer([{'index': 0, 'contents': 1,
        'sides': [{'normal': (1, 0, 0), 'distance': distance}]}])


class ModeTwoCollisionTests(unittest.TestCase):
    def test_exact_single_direction_and_offset_then_permanent_hit(self):
        calls = []
        def trace(a, b):
            calls.append((a, b))
            return wall()(a, b)
        cache = ModeTwoCache()
        self.assertTrue(cache.update(0., {0: (10, 0, 2)}, trace, offset=(0, 3, 4)))
        self.assertEqual(calls, [((10., 3., 6.), (-990., 3., 6.))])
        self.assertEqual(cache.crossing((2, 0, 2), (-2, 0, 2)),
                         {'fraction': .5, 'normal': (1., 0., 0.)})
        self.assertFalse(cache.update(.1, {0: (9000, 0, 2)}, trace, tolerance=0))
        self.assertEqual(len(calls), 1)

    def test_first_miss_is_permanent_even_after_control_moves(self):
        calls = []
        def trace(a, b):
            calls.append((a, b))
            return wall(-2000)(a, b)
        cache = ModeTwoCache()
        cache.update(.1, {0: (10, 0, 2)}, trace)
        self.assertEqual(cache.planes, ())
        cache.update(.2, {0: (-1990, 0, 2)}, trace, tolerance=0)
        self.assertEqual(len(calls), 1)
        self.assertIsNone(cache.crossing((-1990, 0, 2), (-2010, 0, 2)))

    def test_modes_have_separate_slots_but_same_immediate_owner(self):
        contexts = CollisionCaches([{'instance_id': 'root', 'parent_instance_id': None},
                                    {'instance_id': 'child', 'parent_instance_id': 'root'}])
        self.assertIs(contexts.for_mode('root', 2), contexts.for_mode('child', 2))
        self.assertIsNot(contexts.mode_one('root'), contexts.for_mode('root', 2))

    def test_cached_wall_response_uses_existing_buffer_formula(self):
        cache = ModeTwoCache()
        cache.update(.1, {0: (10, 0, 2)}, wall())
        self.assertEqual(cache.resolve((-2, 0, 2), (2, 0, 2), bounce=2),
                         ((1., 0., 2.), (-1., 0., 2.)))

    def test_mode_two_graph_and_kill_use_their_native_cache(self):
        for kill in (False, True):
            definition = {'name': 'mode2', 'instance_id': 0, 'parent_instance_id': None,
                'parameters': {}, 'modules': {'initializers': [], 'forces': [], 'renderers': [],
                    'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 0}}],
                    'operators': [{'function': 'Movement Basic', 'parameters': {}}],
                    'constraints': [{'function': 'Collision via traces', 'parameters': {
                        'collision mode': 2, 'amount of bounce': 2., 'kill particle on collision': kill}}]}}
            graph = Graph({'definitions': [definition]}, (10, 0, 2), collision_trace=wall())
            part = graph.collections[0]
            part.clock.interval = HOST_INTERVAL
            part.particles.append({'current': (2., 0., 2.), 'previous': (6., 0., 2.),
                'creation': 0., 'lifetime': 5., 'radius': 0.})
            graph.advance_to(.015, lambda time: ((10, 0, 2), None))
            particle, = part.particles
            self.assertIsInstance(part.collision_cache, ModeTwoCache)
            self.assertEqual(particle['current'], (-2., 0., 2.) if kill else (1., 0., 2.))
            self.assertEqual(particle['lifetime'], 0. if kill else 5.)

    def test_only_verified_modes_and_queries_are_accepted(self):
        self.assertEqual(cached_settings({'collision mode': 2})['collision mode'], 2)
        for params in ({'collision mode': 3}, {'collision mode': True},
                       {'collision mode': 2, 'Confirm Collision': True}):
            with self.assertRaises(ValueError):
                cached_settings(params)
