import math
import random
import unittest

try:
    from mathutils import Matrix
except ImportError:
    Matrix = None


@unittest.skipIf(Matrix is None, 'Requires Blender mathutils')
class InitialSpinTests(unittest.TestCase):
    def sample(self, parameters, radius=55, spin=20, creation_time=0.):
        from particle_sprite_state import sample
        definition = {'parameters': {'rotation_speed': spin}, 'modules': {
            'initializers': [{'function': 'Remap Initial Scalar', 'parameters': parameters}],
            'operators': []}}
        return sample(definition, random.Random(17), 1, Matrix.Identity(3),
                      creation_time=creation_time, radius=radius)

    def test_reversed_radius_range_retains_remapped_spin(self):
        state = self.sample({'input field': 3, 'input minimum': 75, 'input maximum': 35,
                             'output field': 5, 'output minimum': 0, 'output maximum': 1})
        self.assertAlmostEqual(state['rotation_speed'], math.degrees(.5))

    def test_multiplicative_remap_has_initial_spin(self):
        state = self.sample({'input field': 3, 'input minimum': 75, 'input maximum': 35,
                             'output field': 5, 'output minimum': 0, 'output maximum': 1,
                             'output is scalar of initial random range': True})
        self.assertEqual(state['rotation_speed'], 10)

    def test_disabled_remap_preserves_existing_spin(self):
        state = self.sample({'operator enabled': False})
        self.assertEqual(state['rotation_speed'], 20)

    def test_birth_time_sets_speed_in_native_radians_per_second(self):
        parameters = {'input field': 8, 'input minimum': 1., 'input maximum': 3.,
                      'output field': 5, 'output minimum': -.1, 'output maximum': .1}
        for creation, speed in ((.5, -.1), (1.5, -.05), (2., 0.), (3.5, .1)):
            actual = self.sample(parameters, creation_time=creation)['rotation_speed']
            self.assertAlmostEqual(math.radians(actual), speed)


class SpinBoundaryTests(unittest.TestCase):
    def test_rotation_random_strength_is_a_birth_gate(self):
        from particle_distribution import rotation_angle
        initializers = {'Rotation Random': {'rotation_offset_min': 30., 'rotation_offset_max': 30.,
                                             'randomly_flip_direction': False,
                                             'operator start fadeout': 8., 'operator end fadeout': 15.}}
        rng = random.Random(17)
        self.assertAlmostEqual(rotation_angle(initializers, rng, creation_time=11.5), math.radians(30.))
        prior = rng.getstate()
        self.assertEqual(rotation_angle(initializers, rng, creation_time=15.), 0.)
        self.assertEqual(rotation_angle(initializers, rng, creation_time=16.), 0.)
        self.assertEqual(rng.getstate(), prior)

    def test_native_speed_input_maps_to_radius(self):
        from particle_sprite_state import remap_scalars
        fields=remap_scalars({3:1.,5:180.,8:0.},[{'function':'Remap Initial Scalar',
            'parameters':{'input field':5,'input minimum':0.,'input maximum':math.pi,
                          'output field':3,'output minimum':2.,'output maximum':4.}}])
        self.assertAlmostEqual(fields[3],4.)

    def test_consecutive_speed_writes_do_not_double_convert(self):
        from particle_sprite_state import remap_scalars
        modules=[{'function':'Remap Initial Scalar','parameters':{
            'input field':3,'input minimum':0.,'input maximum':1.,'output field':5,
            'output minimum':.5,'output maximum':.5}},
            {'function':'Remap Initial Scalar','parameters':{
            'input field':5,'input minimum':0.,'input maximum':1.,'output field':5,
            'output minimum':0.,'output maximum':2.}}]
        fields=remap_scalars({3:1.,5:0.,8:0.},modules)
        self.assertAlmostEqual(math.radians(fields[5]),1.)

