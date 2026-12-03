import unittest
from particle_chronological import Graph
from particle_chronological_bake import _prepare
from particle_bake import plan


def descriptor():
    return {'definitions': [{'name': 'rope fixture', 'instance_id': 0, 'parent_instance_id': None,
        'parameters': {'initial_particles': 3, 'material': 'fixture.vmt', 'lifetime': 2., 'radius': 1.},
        'modules': {'emitters': [], 'forces': [], 'constraints': [],
            'initializers': [{'function': 'Position Within Box Random', 'parameters': {}}],
            'operators': [], 'renderers': [{'function': 'render_rope',
                                          'parameters': {'subdivision_count': 3}}]}}]}


class ChronologicalRopeTests(unittest.TestCase):
    def test_spline_material_requires_existing_experimental_option(self):
        graph = Graph(descriptor(), (0., 0., 0.))
        materials = {'fixture.vmt': {'sfm_particle_shader': 'spritecard', 'sfm_particle_material_spline_type': 1}}
        with self.assertRaisesRegex(ValueError, 'Experimental spline ropes'):
            _prepare(graph, materials, plan)
        passes, records = _prepare(graph, materials, plan, allow_spline=True)
        self.assertTrue(passes[0][3]['chronological_spline'])
        self.assertEqual(records[0]['chronological_rope']['point_order'], 'collection_buffer')

    def test_plain_ribbon_reuses_supported_renderer_settings(self):
        graph = Graph(descriptor(), (0., 0., 0.))
        passes, records = _prepare(graph, {'fixture.vmt': {'sfm_particle_shader': 'unlitgeneric'}}, plan)
        self.assertFalse(passes[0][3]['chronological_spline'])
        self.assertEqual(passes[0][2]['subdivision_count'], 3)

    def test_unsupported_mapping_and_degenerate_subdivision_are_rejected(self):
        for spline, subdivision, renderer_extra in ((2, 3, {}), (1, 0, {}),
                (1, 3, {'scale texture by CP distance': True})):
            d = descriptor()
            d['definitions'][0]['modules']['renderers'][0]['parameters'].update(
                subdivision_count=subdivision, **renderer_extra)
            graph = Graph(d, (0., 0., 0.))
            with self.subTest(spline=spline, subdivision=subdivision, extra=renderer_extra), self.assertRaises(ValueError):
                _prepare(graph, {'fixture.vmt': {'sfm_particle_shader': 'spritecard',
                    'sfm_particle_material_spline_type': spline}}, plan, allow_spline=True)


if __name__ == '__main__':
    unittest.main()
