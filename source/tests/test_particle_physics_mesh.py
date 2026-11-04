import math,unittest
from particle_physics_mesh import sweep_triangle,TriangleTracer
from particle_physics import BounceHistory

TRI=((0,0,0),(2,0,0),(0,2,0))


class MeshPhysicsTests(unittest.TestCase):
    def test_faces_are_two_sided_and_preserve_radius(self):
        for sign in (-1,1):
            hit=sweep_triangle((.5,.5,sign*2),(.5,.5,-sign*2),TRI,.2)
            self.assertAlmostEqual(hit['fraction'],.45)
            self.assertEqual(hit['normal'],(0,0,sign))
        self.assertAlmostEqual(sweep_triangle((.5,.5,2),(.5,.5,-2),TRI)['fraction'],.5)

    def test_edge_and_vertex_hits_when_center_ray_misses(self):
        edge=sweep_triangle((1,-.3,1),(1,-.3,-1),TRI,.5)
        self.assertAlmostEqual(edge['fraction'],.3)
        vertex=sweep_triangle((-.3,-.1,1),(-.3,-.1,-1),TRI,.5)
        self.assertAlmostEqual(vertex['fraction'],(1-math.sqrt(.15))/2)
        self.assertIsNone(sweep_triangle((1,-.3,1),(1,-.3,-1),TRI,0))

    def test_parallel_motion_and_zero_area_edges(self):
        hit=sweep_triangle((-1,1,.3),(2,1,.3),TRI,.5)
        self.assertAlmostEqual(hit['fraction'],.2)
        self.assertIsNotNone(sweep_triangle((1,-1,0),(1,1,0),((0,0,0),(2,0,0),(2,0,0)),.1))
        self.assertIsNone(sweep_triangle((1,-1,0),(1,1,0),((0,0,0),)*3,.1))

    def test_stationary_overlapping_and_nonoverlapping(self):
        self.assertTrue(sweep_triangle((.5,.5,.1),(.5,.5,.1),TRI,.2)['start_solid'])
        self.assertIsNone(sweep_triangle((.5,.5,1),(.5,.5,1),TRI,.2))

    def test_nearest_hit_and_same_time_order(self):
        upper=tuple((x,y,z+1) for x,y,z in TRI)
        tracer=TriangleTracer((TRI,upper,upper))
        self.assertEqual(tracer((.5,.5,3),(.5,.5,-1),.1)['triangle_index'],1)
        self.assertIsNone(tracer((100,100,3),(100,100,-1),.1))

    def test_thin_sheet_does_not_tunnel_and_works_with_bounce_solver(self):
        tracer=TriangleTracer((TRI,))
        history=BounceHistory((.5,.5,1),(0,0,-1000),tracer,radius=.1,restitution=1,step=.01)
        self.assertGreater(history.sample(.01)[0][2],9)
        self.assertAlmostEqual(history.contacts[0]['age'],.0009)

    def test_reversed_winding_and_translated_triangle(self):
        for tri in (TRI,tuple(reversed(TRI))):
            moved=tuple((x+123,y-456,z+78) for x,y,z in tri)
            hit=sweep_triangle((123.5,-455.5,80),(123.5,-455.5,76),moved,.2)
            self.assertAlmostEqual(hit['fraction'],.45)
            self.assertEqual(hit['normal'],(0,0,1))

    def test_invalid_inputs(self):
        for radius in (-1,float('inf'),float('nan')):
            with self.assertRaises(ValueError):TriangleTracer((TRI,))((0,0,1),(0,0,-1),radius)
        with self.assertRaises(ValueError):TriangleTracer((((0,0,0),(1,0,0)),))

    def test_spatial_tree_matches_full_triangle_scan(self):
        import random
        rng=random.Random(11205)
        triangles=[]
        for i in range(70):
            x,y,z=[rng.uniform(-10,10) for _ in range(3)]
            triangles.append(((x,y,z),(x+2,y,z),(x,y+2,z)))
        tracer=TriangleTracer(triangles)
        for i in range(100):
            a=tuple(rng.uniform(-12,12) for _ in range(3));b=tuple(rng.uniform(-12,12) for _ in range(3));radius=rng.choice((0.,.1,1.))
            expected=None
            for j,triangle in enumerate(triangles):
                hit=sweep_triangle(a,b,triangle,radius)
                if hit is not None and (expected is None or hit['fraction']<expected['fraction']):expected={**hit,'triangle_index':j}
            self.assertEqual(tracer(a,b,radius),expected)
