import math
import random
import unittest
from particle_sprite_state import sphere_direction, sphere_speed

try:
    from mathutils import Matrix
except ImportError:
    Matrix=None


class DirectionTests(unittest.TestCase):
    def test_speed_exponent_uses_authored_distribution(self):
        class HalfRandom:
            def random(self): return .5
            def uniform(self,a,b): return a+(b-a)*.5
        self.assertEqual(sphere_speed({'speed_min':100,'speed_max':500,'speed_random_exponent':2},HalfRandom()),200)
        self.assertEqual(sphere_speed({'speed_min':100,'speed_max':500},HalfRandom()),300)
        with self.assertRaises(ValueError):
            sphere_speed({'speed_random_exponent':float('nan')},HalfRandom())

    @unittest.skipIf(Matrix is None,'Requires Blender mathutils')
    def test_ordered_birth_matches_legacy_position_and_speed(self):
        from particle_sprite_state import sample
        from particle_initializer_spatial import bind
        p={'distance_min':10,'distance_max':10,'speed_min':100,'speed_max':500,
           'speed_random_exponent':2,'distance_bias':(4,1,0),
           'distance_bias_absolute_value':(1,0,0)}
        module={'function':'Position Within Sphere Random','parameters':p}
        definition={'parameters':{},'modules':{'initializers':[module],'operators':[]}}
        for seed in range(20):
            state=sample(definition,random.Random(seed),1,Matrix.Identity(3))
            velocities=[]
            bound=bind(random.Random(seed),lambda _:((0,0,0),Matrix.Identity(3)),0,velocity_sink=velocities.append)
            _,position=bound(0,module,{},(0,0,0))
            for actual,expected in zip(position,state['offset']):self.assertAlmostEqual(actual,expected,places=5)
            for actual,expected in zip(velocities[0],state['velocity']):self.assertAlmostEqual(actual,expected,places=4)

    def test_bias_changes_direction_not_radius(self):
        v=sphere_direction((.6,.8,0),{'distance_bias':(4,1,0)})
        self.assertAlmostEqual(math.hypot(*v),1)
        self.assertAlmostEqual(v[0]/v[1],3)

    def test_absolute_applied_before_negative_bias(self):
        v=sphere_direction((-.6,-.8,0),{'distance_bias':(-1,1,1),
                          'distance_bias_absolute_value':(1,0,0)})
        self.assertAlmostEqual(v[0],-.6)
        self.assertAlmostEqual(v[1],-.8)

    def test_collapsed_bias_is_finite_zero(self):
        self.assertEqual(sphere_direction((1,0,0),{'distance_bias':(0,0,0)}),(0,0,0))

    @unittest.skipIf(Matrix is None,'Requires Blender mathutils')
    def test_production_sampler_position_and_radial_velocity_agree(self):
        from particle_sprite_state import sample
        definition={'parameters':{},'modules':{'initializers':[{'function':'Position Within Sphere Random',
            'parameters':{'distance_min':10,'distance_max':10,'speed_min':100,'speed_max':100,
                          'distance_bias':(4,1,0),'distance_bias_absolute_value':(1,0,0)}}],
            'operators':[]}}
        for seed in range(20):
            state=sample(definition,random.Random(seed),1,Matrix.Identity(3))
            self.assertAlmostEqual(state['offset'].length,10,places=4)
            self.assertAlmostEqual(state['velocity'].length,100,places=3)
            self.assertLess((state['velocity']-state['offset']*10).length,.0001)
            self.assertGreaterEqual(state['offset'].x,0)
