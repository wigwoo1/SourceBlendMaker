import unittest

from particle_brush_trace import PreparedBrushTracer
from particle_collision_cache import CollisionCaches, ModeOneCache
from particle_collision_settings import settings


def floor():
    return PreparedBrushTracer([{'index': 0, 'contents': 1,
        'sides': [{'normal': (0, 0, 1), 'distance': 0}]}])


class CachedCollisionTests(unittest.TestCase):
    def test_immediate_parent_ownership_and_graph_lifetime(self):
        definitions = [dict(instance_id=i, parent_instance_id=p)
                       for i, p in [('root', None), ('a', 'root'), ('b', 'root'),
                                    ('aa', 'a'), ('ab', 'a'), ('other', None)]]
        caches = CollisionCaches(definitions)
        self.assertIs(caches.mode_one('root'), caches.mode_one('a'))
        self.assertIs(caches.mode_one('a'), caches.mode_one('b'))
        self.assertIs(caches.mode_one('aa'), caches.mode_one('ab'))
        self.assertIsNot(caches.mode_one('root'), caches.mode_one('aa'))
        self.assertIsNot(caches.mode_one('root'), caches.mode_one('other'))
        self.assertIsNot(caches.mode_one('root'), CollisionCaches(definitions).mode_one('root'))

    def test_shared_clock_suppression_and_threshold(self):
        caches = CollisionCaches([dict(instance_id=i, parent_instance_id=p)
                                  for i, p in [('root', None), ('child', 'root')]])
        calls = []
        def trace(a, b):
            calls.append((a, b))
        cache = caches.mode_one('root')
        self.assertTrue(cache.update(0, {0: (0, 0, 10), 1: (99, 99, 99)}, trace))
        self.assertEqual(len(calls), 52)
        self.assertEqual(len(set(b for a, b in calls)), 26)
        self.assertEqual({a for a, b in calls}, {(0., 0., 10.)})
        self.assertFalse(caches.mode_one('child').update(0, {0: (100, 0, 10)}, trace))
        self.assertTrue(cache.update(.1, {0: (0, 0, 10)}, trace))
        self.assertFalse(cache.update(.2, {0: (4, 0, 10)}, trace))
        self.assertTrue(cache.update(.3, {0: (5, 0, 10)}, trace))
        self.assertEqual(len(calls), 156)

    def test_delayed_child_local_clock_can_differ(self):
        cache = ModeOneCache()
        cache.update(1., {0: (0, 0, 10)}, floor())
        self.assertFalse(cache.update(.5, {0: (0, 0, 10)}, floor()))
        self.assertEqual(cache.last_time, .5)

    def test_second_query_pass_is_observable_and_wins(self):
        calls = 0
        def trace(a, b):
            nonlocal calls
            calls += 1
            return {'fraction': .5, 'normal': (0, 0, 1)} if calls <= 26 else None
        cache = ModeOneCache()
        cache.update(.1, {0: (0, 0, 10)}, trace)
        self.assertEqual(calls, 52)
        self.assertIsNone(cache.crossing((0, 0, 20), (0, 0, -20)))

    def test_real_brush_slide_updates_both_buffers(self):
        cache = ModeOneCache()
        cache.update(.1, {0: (0, 0, 10)}, floor())
        self.assertEqual(cache.resolve((2, 0, -2), (0, 0, 2), slide=1),
                         ((2, 0, 0), (0, 0, 0)))
        self.assertEqual(cache.resolve((0, 0, 2), (0, 0, -2), bounce=1),
                         ((0, 0, 2), (0, 0, -2)))

    def test_bounce_uses_normalized_direction_and_preserves_next_velocity(self):
        cache = ModeOneCache()
        cache.update(.1, {0: (0, 0, 10)}, floor())
        current, previous = cache.resolve((0, 0, -2), (0, 0, 2), bounce=2)
        self.assertEqual((current, previous), ((0, 0, 1), (0, 0, -1)))
        self.assertEqual(current[2] - previous[2], 2)

    def test_radius_extends_query_but_not_response_displacement(self):
        cache = ModeOneCache()
        cache.update(.1, {0: (0, 0, 10)}, floor())
        current, previous = cache.resolve((0, 0, 1), (0, 0, 2), radius=2)
        self.assertAlmostEqual(current[2], 4/3)
        self.assertEqual(previous, (0, 0, 2))

    def test_failed_refresh_preserves_previous_complete_state(self):
        cache = ModeOneCache()
        cache.update(.1, {0: (0, 0, 10)}, floor())
        before = cache.planes
        calls = 0
        def trace(a, b):
            nonlocal calls
            calls += 1
            if calls == 30:
                raise ValueError('provider failed')
        with self.assertRaisesRegex(ValueError, 'provider failed'):
            cache.update(.2, {0: (10, 0, 10)}, trace)
        self.assertIs(cache.planes, before)
        self.assertEqual(cache.last_time, .1)
        self.assertEqual(cache.origin, (0, 0, 10))

    def test_start_solid_and_malformed_graph_fail_explicitly(self):
        with self.assertRaisesRegex(ValueError, 'starting in solid'):
            ModeOneCache().update(.1, {0: (0, 0, -10)}, floor())
        for definitions in ([dict(instance_id='a', parent_instance_id='missing')],
                            [dict(instance_id='a', parent_instance_id='a')],
                            [dict(instance_id='a', parent_instance_id=None)] * 2):
            with self.assertRaises(ValueError):
                CollisionCaches(definitions)

    def test_mode_one_is_not_enabled_by_cache_implementation(self):
        with self.assertRaisesRegex(ValueError, 'Only standard trace collision mode'):
            settings({'collision mode': 1, 'amount of bounce': .5})


if __name__ == '__main__':
    unittest.main()
