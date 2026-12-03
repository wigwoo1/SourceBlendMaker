import copy
import unittest

from particle_brush_trace import PreparedBrushTracer
from particle_chronological import Graph, HOST_INTERVAL


def module(name, **parameters):
    return {'function': name, 'parameters': parameters}


def definition(identity='root', parent=None, operators=None):
    return {'name': 'fixture', 'instance_id': identity, 'parent_instance_id': parent,
            'parameters': {}, 'modules': {
                'emitters': [module('emit_instantaneously', num_to_emit=0)],
                'initializers': [], 'operators': operators or [module('Movement Basic')],
                'forces': [], 'renderers': [],
                'constraints': [module('Collision via traces', **{
                    'collision mode': 1, 'amount of bounce': 2.})]}}


def floor():
    return PreparedBrushTracer([{'index': 0, 'contents': 1,
        'sides': [{'normal': (0, 0, 1), 'distance': 0}]}])


def seed(collection):
    # A prepared native-buffer fixture isolates operator dispatch from RNG and
    # initializers. Equal previous/current dt makes the unforced move 2 -> -2.
    collection.clock.interval = HOST_INTERVAL
    collection.particles.append({'current': (0., 0., 2.), 'previous': (0., 0., 6.),
        'radius': 0., 'creation': 0., 'lifetime': 5., 'identity': 0})


class OrderedCollisionTests(unittest.TestCase):
    def test_normal_graph_requires_explicit_trace_provider(self):
        with self.assertRaisesRegex(ValueError, 'collision constraints'):
            Graph({'definitions': [definition()]}, (0, 0, 10))

    def test_graph_step_bounces_and_keeps_velocity_for_next_step(self):
        graph = Graph({'definitions': [definition()]}, (0, 0, 10), collision_trace=floor())
        part = graph.collections['root']
        seed(part)
        graph.advance_to(.015, lambda t: ((0, 0, 10), None))
        self.assertEqual(part.particles[0]['current'], (0., 0., 1.))
        self.assertEqual(part.particles[0]['previous'], (0., 0., -1.))
        graph.advance_to(.030, lambda t: ((0, 0, 10), None))
        self.assertEqual(part.particles[0]['current'], (0., 0., 3.))

    def test_speed_limit_consumes_bounced_history_in_authored_order(self):
        speed = module('Movement Max Velocity', **{'Maximum Velocity': 10.})
        outputs = []
        for operators in ([module('Movement Basic'), speed], [speed, module('Movement Basic')]):
            graph = Graph({'definitions': [definition(operators=operators)]}, (0, 0, 10), collision_trace=floor())
            part = graph.collections['root']
            seed(part)
            graph.advance_to(.015, lambda t: ((0, 0, 10), None))
            outputs.append(part.particles[0]['current'][2])
        # The native limiter preserves the bounce's previous buffer (-1), so
        # limiting to .15 displacement yields -.85. Do not snap it to a floor.
        self.assertAlmostEqual(outputs[0], -.85, places=5)
        self.assertAlmostEqual(outputs[1], 5.7, places=5)

    def test_parent_child_step_uses_one_shared_cache_refresh(self):
        calls = []
        tracer = floor()
        def trace(a, b):
            calls.append((a, b))
            return tracer(a, b)
        graph = Graph({'definitions': [definition(), definition('child', 'root')]},
                      (0, 0, 10), collision_trace=trace)
        for part in graph.collections.values():
            seed(part)
        graph.advance_to(.015, lambda t: ((0, 0, 10), None))
        self.assertEqual(len(calls), 52)
        self.assertEqual([p.particles[0]['current'] for p in graph.collections.values()],
                         [(0., 0., 1.), (0., 0., 1.)])

    def test_output_sampling_does_not_change_collision_state(self):
        descriptor = {'definitions': [definition()]}
        batch = Graph(copy.deepcopy(descriptor), (0, 0, 10), collision_trace=floor())
        sampled = Graph(copy.deepcopy(descriptor), (0, 0, 10), collision_trace=floor())
        seed(batch.collections['root'])
        seed(sampled.collections['root'])
        control = lambda t: ((0, 0, 10), None)
        batch.advance_to(.12, control)
        for i in range(1, 13):
            sampled.advance_to(i/100, control)
        self.assertEqual(batch.collections['root'].particles, sampled.collections['root'].particles)

    def test_zero_response_single_constraint_stops_and_preserves_previous(self):
        for passes in (1, 3, 20):
            d = definition(operators=[module('Movement Basic', **{'max constraint passes': passes})])
            d['modules']['constraints'][0]['parameters']['amount of bounce'] = 0.
            graph = Graph({'definitions': [d]}, (0, 0, 10), collision_trace=floor())
            part = graph.collections['root']
            seed(part)
            graph.advance_to(.015, lambda t: ((0, 0, 10), None))
            self.assertEqual(part.particles[0]['current'], (0., 0., 0.))
            self.assertEqual(part.particles[0]['previous'], (0., 0., 2.))

    def test_zero_passes_skip_iterative_constraint_but_not_final_bounce(self):
        for passes in (0, -1):
            for bounce, expected in ((0., -2.), (2., 1.)):
                d = definition(operators=[module('Movement Basic', **{'max constraint passes': passes})])
                d['modules']['constraints'][0]['parameters']['amount of bounce'] = bounce
                graph = Graph({'definitions': [d]}, (0, 0, 10), collision_trace=floor())
                part = graph.collections['root']
                seed(part)
                graph.advance_to(.015, lambda t: ((0, 0, 10), None))
                self.assertEqual(part.particles[0]['current'][2], expected)

    def test_unverified_query_options_and_multiple_constraints_remain_rejected(self):
        for overrides in ({'Confirm Collision': True}, {'minimum speed to kill on collision': 10.}):
            d = definition()
            d['modules']['constraints'][0]['parameters'].update(overrides)
            with self.assertRaises(ValueError):
                Graph({'definitions': [d]}, (0, 0, 10), collision_trace=floor())
        d = definition()
        d['modules']['constraints'] *= 2
        with self.assertRaisesRegex(ValueError, 'collision constraints'):
            Graph({'definitions': [d]}, (0, 0, 10), collision_trace=floor())


if __name__ == '__main__':
    unittest.main()
