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


def box_descriptor(control_point=2, **box):
    return {'definitions': [{'name': 'CP2 box', 'instance_id': 0, 'parent_instance_id': None,
        'parameters': {}, 'modules': {
            'emitters': [{'function': 'emit_instantaneously', 'parameters': {'num_to_emit': 1}}],
            'initializers': [{'function': 'Position Within Box Random', 'parameters': {
                'control point number': control_point, 'min': (0., 0., 0.),
                'max': (0., 0., 0.), **box}}],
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

    def test_world_box_birth_uses_authored_control_instead_of_zero(self):
        points = {0: (100., 200., 300.), 2: (10., 20., 30.)}
        graph = Graph(box_descriptor(), points)
        state = {'offset': (1., 2., 3.), 'velocity': (0., 0., 0.),
                 'radius': 1., 'alpha': 1., 'rgb': (1., 1., 1.)}
        with patch('particle_chronological.sample', return_value=state):
            graph.advance_to(.015, lambda time: (points, None))
        self.assertEqual(graph.collections[0].particles[0]['current'], (11., 22., 33.))
        self.assertIn(2, graph.force_control_points)

    def test_box_birth_requires_a_present_valid_control_point(self):
        with self.assertRaisesRegex(ValueError, 'missing control point 2'):
            Graph(box_descriptor(), {0: (0., 0., 0.)})
        for control_point in (True, -1, 64, 1.5):
            with self.subTest(control_point=control_point):
                with self.assertRaisesRegex(ValueError, 'one valid control point'):
                    Graph(box_descriptor(control_point), {0: (0., 0., 0.), 2: (1., 0., 0.)})

    def test_mixed_sphere_and_box_birth_positions_are_rejected(self):
        mixed = descriptor()
        mixed['definitions'][0]['modules']['initializers'][0]['parameters']['control_point_number'] = 0
        mixed['definitions'][0]['modules']['initializers'].append({
            'function': 'Position Within Box Random',
            'parameters': {'control point number': 2, 'min': (0., 0., 0.), 'max': (0., 0., 0.)},
        })
        with self.assertRaisesRegex(ValueError, 'Mixed sphere and box birth positions'):
            Graph(mixed, {0: (0., 0., 0.), 2: (1., 0., 0.)})

    def test_local_box_transform_and_parent_box_dispatch_are_not_guessed(self):
        with self.assertRaisesRegex(ValueError, 'Local-space box births'):
            Graph(box_descriptor(**{'use local space': True}), {0: (0., 0., 0.), 2: (1., 0., 0.)})
        mixed = box_descriptor()
        child = mixed['definitions'][0]
        child['parent_instance_id'] = 1
        child['modules']['initializers'].insert(0, {
            'function': 'Position From Parent Particles', 'parameters': {}})
        with self.assertRaisesRegex(ValueError, 'ordered initializer dispatch'):
            Graph(mixed, {0: (0., 0., 0.), 2: (1., 0., 0.)})

    def test_ordinary_planner_retains_the_authored_box_control_name(self):
        from particle_bake import plan
        d = box_descriptor()['definitions'][0]
        d['modules']['renderers'] = [{'function': 'render_animated_sprites', 'parameters': {}}]
        self.assertEqual(plan(d)['control_point'], 2)
        d['modules']['initializers'][0]['parameters']['use local space'] = True
        with self.assertRaisesRegex(ValueError, 'Local-space box births'):
            plan(d)
