import copy
import unittest

from particle_alpha_decay import update
from particle_brush_trace import PreparedBrushTracer
from particle_collision_cache import ModeOneCache
from particle_chronological import Graph, HOST_INTERVAL
from particle_spin import tick as spin_tick


class CollisionDeathTests(unittest.TestCase):
    def setUp(self):
        trace = PreparedBrushTracer([{'index': 0, 'contents': 1,
            'sides': [{'normal': (0, 0, 1), 'distance': 0}]}])
        self.cache = ModeOneCache()
        self.cache.update(.1, {0: (0, 0, 10)}, trace)

    def particle(self, current, previous, radius=0):
        return {'current': current, 'previous': previous, 'radius': radius,
                'lifetime': 5., 'alpha': .7, 'identity': 'unchanged'}

    def test_collision_marks_lifetime_without_removal_or_motion_response(self):
        particle = self.particle((0, 0, -2), (0, 0, 2))
        particles = [particle]
        before = copy.deepcopy(particle)
        self.assertEqual(self.cache.mark_deaths(particles), [0])
        self.assertEqual(len(particles), 1)
        self.assertIs(particles[0], particle)
        self.assertEqual(particle, {**before, 'lifetime': 0.})
        alpha, expired = update({}, .1, particle['lifetime'], particle['alpha'], 1.)
        self.assertTrue(expired)
        self.assertEqual(alpha, .7)

    def test_only_hit_lanes_are_marked(self):
        particles = [self.particle((0, 0, 3), (0, 0, 4)),
                     self.particle((0, 0, -2), (0, 0, 2)),
                     self.particle((0, 0, 3), (0, 0, -2))]
        self.assertEqual(self.cache.mark_deaths(particles), [1])
        self.assertEqual([p['lifetime'] for p in particles], [5., 0., 5.])

    def test_stationary_particles_are_not_killed_even_with_radius_overlap(self):
        particles = [self.particle((0, 0, .1), (0, 0, .1), 1.)]
        self.assertEqual(self.cache.mark_deaths(particles), [])
        self.assertEqual(particles[0]['lifetime'], 5.)

    def test_radius_extended_query_can_mark_before_center_crosses(self):
        particles = [self.particle((0, 0, 1), (0, 0, 2), 1.)]
        self.assertEqual(self.cache.mark_deaths(particles, radius_scale=2.), [0])
        self.assertEqual(particles[0]['current'], (0, 0, 1))

    def test_zero_lifetime_decay_is_inclusive_at_zero_age(self):
        self.assertEqual(update({}, 0., 0., .5, 1.), (.5, True))
        self.assertEqual(update({}, .1, 0., .5, 1.), (.5, True))
        with self.assertRaises(ValueError):
            update({}, .1, -1., .5, 1.)

    def graph(self, names):
        definition = {'name': 'deferred-kill', 'instance_id': 0, 'parent_instance_id': None,
            'parameters': {}, 'modules': {
                'initializers': [], 'forces': [], 'renderers': [],
                'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 0}}],
                'operators': [{'function': name, 'parameters': parameters} for name, parameters in names],
                'constraints': [{'function': 'Collision via traces', 'parameters': {
                    'collision mode': 1, 'kill particle on collision': True, 'amount of bounce': 2.}}]}}
        graph = Graph({'definitions': [definition]}, (0, 0, 10), collision_trace=lambda a, b: None)
        part = graph.collections[0]
        part.collision_cache = self.cache
        part.clock.interval = HOST_INTERVAL
        particle = self.particle((0, 0, 2), (0, 0, 6))
        particle.update(initial_alpha=.7, creation=0., initial_radius=2., radius=.1,
                        initial_rgb=(1., 0., 0.), rgb=(.2, .3, .4), angle=.1, rotation_speed=0.)
        part.particles.append(particle)
        return graph, part

    def test_decay_before_collision_defers_removal_until_next_tick(self):
        graph, part = self.graph([('Alpha Fade and Decay', {}), ('Movement Basic', {}),
            ('Radius Scale', {'radius_end_scale': 10.}), ('Color Fade', {'color_fade': (0, 255, 0, 255)}),
            ('Rotation Spin Roll', {'spin_rate_degrees': 90.})])
        graph.advance_to(.015, lambda time: ((0, 0, 10), None))
        self.assertEqual(len(part.particles), 1)
        p = part.particles[0]
        self.assertEqual(p['lifetime'], 0.)
        self.assertEqual(p['current'], (0., 0., -2.))
        self.assertEqual(p['previous'], (0., 0., 2.))
        self.assertEqual(p['radius'], .1)
        self.assertEqual(p['rgb'], (.2, .3, .4))
        self.assertGreater(p['angle'], .1)
        self.assertEqual(part.collision_lifetime_writes, 1)
        graph.advance_to(.030, lambda time: ((0, 0, 10), None))
        self.assertEqual(part.particles, [])

    def test_decay_after_collision_removes_during_same_tick(self):
        graph, part = self.graph([('Movement Basic', {}), ('Lifespan Decay', {})])
        graph.advance_to(.015, lambda time: ((0, 0, 10), None))
        self.assertEqual(part.particles, [])
        self.assertEqual(part.collision_lifetime_writes, 1)

    def test_no_decay_preserves_zero_lifetime_particle(self):
        graph, part = self.graph([('Movement Basic', {})])
        graph.advance_to(.015, lambda time: ((0, 0, 10), None))
        self.assertEqual(len(part.particles), 1)
        self.assertEqual(part.particles[0]['lifetime'], 0.)

    def test_zero_lifetime_spin_and_undefined_zero_age_case(self):
        for rate, minimum in ((90., 10.), (-90., -10.)):
            angle = spin_tick((rate, .5, minimum), .1, .1, 0., .015, 1.)
            self.assertGreater(angle, .1) if minimum > 0 else self.assertLess(angle, .1)
        self.assertEqual(spin_tick((0., .5, 0.), .1, 0., 0., .015, 1.), .1)
        with self.assertRaisesRegex(ValueError, 'native NaN'):
            spin_tick((90., .5, 0.), .1, 0., 0., .015, 1.)
