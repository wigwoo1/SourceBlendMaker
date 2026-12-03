import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from particle_path import PathShape, SequentialPhase, curve_point, fraction, point, saved_path, validate

class PathTests(unittest.TestCase):
    def parameters(self,loop=False):return {'bulge':0,'maximum distance':0,'particles to map from start to end':3,'restart behavior (0 = bounce, 1 = loop )':loop}
    def test_bounce_and_loop(self):
        self.assertEqual([fraction(i,self.parameters()) for i in range(6)],[0,.5,1,.5,0,.5])
        self.assertEqual([fraction(i,self.parameters(True)) for i in range(6)],[0,.5,1,0,.5,1])
    def test_world_endpoints(self):
        self.assertEqual(point(1,self.parameters(),(10,20,30),(30,40,50)),(20,30,40))
    def test_unsupported_or_invalid_path_is_reported(self):
        for change in ({'bulge':1},{'maximum distance':2},{'particles to map from start to end':1},{'particles to map from start to end':2.5},{'Save Offset':True}):
            with self.assertRaises(ValueError):validate(self.parameters()|change)

    def test_paired_saved_phase_uses_local_fractions_and_bounces(self):
        shape = PathShape(0, 5, True, 1, .5, .5)
        cursor = SequentialPhase(shape, 32, False)
        samples = [cursor.birth() for _ in range(33)]
        self.assertEqual([samples[i][0] for i in (0, 6, 7, 13, 19, 25, 31, 32)], [0, 0, 1, 2, 3, 4, 4, 4])
        self.assertAlmostEqual(samples[7][1], 4 / 31, places=6)
        self.assertAlmostEqual(samples[31][1], 1., places=6)
        self.assertEqual(samples[32][1], 0.8387091755867004)

    def test_curve_midpoint_uses_endpoint_forward_and_path_length(self):
        controls = {0: ((0., 0., 0.), (0., 1., 0.)), 1: ((8., 0., 0.), (1., 0., 0.))}
        from_start = PathShape(0, 1, False, 1, .5, .25).curves(controls)
        from_end = PathShape(0, 1, False, 2, .5, .25).curves(controls)
        self.assertEqual(curve_point(from_start[0], .5), (3., 2., 0.))
        self.assertEqual(curve_point(from_end[0], .5), (3., 0., 0.))

    def test_lock_displacement_moves_only_the_selected_path_segment(self):
        shape = PathShape(0, 2, True, 0, 4., .5)
        birth = {i: ((i * 2., 0., 0.), (1., 0., 0.)) for i in range(3)}
        current = {**birth, 2: ((4., 6., 0.), (1., 0., 0.))}
        old_curves = shape.curves(birth, displacement=True)
        new_curves = shape.curves(current, displacement=True)
        self.assertEqual(curve_point(old_curves[0], .75), curve_point(new_curves[0], .75))
        self.assertEqual(curve_point(new_curves[1], .75), (3.5, 4.5, 0.))

    def test_lock_requires_saved_offset_and_matching_control_range(self):
        with self.assertRaisesRegex(ValueError, 'Save Offset'):
            saved_path(self.parameters(), {})
        with self.assertRaisesRegex(ValueError, 'matching control'):
            saved_path(self.parameters() | {'Save Offset': True}, {'end control point number': 2})
