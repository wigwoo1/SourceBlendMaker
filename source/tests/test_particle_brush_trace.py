import unittest
from particle_brush_trace import sweep,trace_brushes,PreparedBrushTracer

def box(low,high):
    sides=[]
    for axis in range(3):
        for sign,value in ((1,high[axis]),(-1,-low[axis])):
            normal=[0,0,0];normal[axis]=sign
            sides.append({'normal':normal,'distance':value})
    return sides

class BrushTraceTests(unittest.TestCase):
    def test_thin_surface_crossed_between_samples(self):
        hit=sweep((0,0,10),(0,0,-10),box((-5,-5,-.1),(5,5,.1)))
        self.assertAlmostEqual(hit['fraction'],.495)
        self.assertEqual(hit['normal'],(0,0,1))
    def test_radius_hits_before_center_and_parallel_miss(self):
        sides=box((-1,-1,-1),(1,1,1))
        self.assertAlmostEqual(sweep((-5,0,0),(5,0,0),sides,1)['fraction'],.3)
        self.assertIsNone(sweep((-5,3,0),(5,3,0),sides,1))
    def test_initial_inside_and_exit(self):
        sides=box((-1,-1,-1),(1,1,1))
        self.assertTrue(sweep((0,0,0),(.5,0,0),sides)['all_solid'])
        hit=sweep((0,0,0),(5,0,0),sides)
        self.assertTrue(hit['start_solid']);self.assertFalse(hit['all_solid'])
    def test_mask_and_nearest_brush(self):
        brushes=[{'index':0,'contents':1,'sides':box((3,-1,-1),(4,1,1))},
                 {'index':1,'contents':32,'sides':box((0,-1,-1),(1,1,1))},
                 {'index':2,'contents':1,'sides':box((1,-1,-1),(2,1,1))}]
        self.assertEqual(trace_brushes((-5,0,0),(5,0,0),brushes)['brush_index'],2)
        self.assertEqual(trace_brushes((-5,0,0),(5,0,0),brushes,contents_mask=32)['brush_index'],1)
    def test_prepared_matches_reference_across_seeded_segments(self):
        import random
        rng=random.Random(817)
        brushes=[{'index':0,'contents':1,'sides':box((-1,-2,-3),(1,2,3))},
                 {'index':1,'contents':1,'sides':box((3,-1,-1),(4,1,1))}]
        prepared=PreparedBrushTracer(brushes)
        for _ in range(200):
            a=[rng.uniform(-6,6) for _ in range(3)];b=[rng.uniform(-6,6) for _ in range(3)];r=rng.random()
            self.assertEqual(prepared(a,b,r),trace_brushes(a,b,brushes,r))

    def test_tree_preserves_ties_and_fallback_planes(self):
        brushes=[{'index':i,'contents':1,'sides':box((i*10,-1,-1),(i*10+2,1,1))} for i in range(40)]
        # An unbounded half-space cannot be culled using a fabricated box.
        brushes.insert(0,{'index':100,'contents':1,'sides':[{'normal':(0,0,2),'distance':0}]})
        brushes.insert(1,dict(brushes[1],index=101))
        prepared=PreparedBrushTracer(brushes)
        for a,b,r in [((0,0,0),(0,0,0),0),((-10,0,1),(500,0,-1),0),
                      ((-1,2,0),(400,2,0),1),((100,0,3),(100,0,-3),.2)]:
            self.assertEqual(prepared(a,b,r),trace_brushes(a,b,brushes,r))

    def test_tree_randomized_long_short_stationary_and_radius_sweeps(self):
        import random
        rng=random.Random(11204)
        brushes=[]
        for i in range(160):
            low=[rng.uniform(-1000,1000) for _ in range(3)]
            high=[v+rng.uniform(.01,70) for v in low]
            brushes.append({'index':i,'contents':1,'sides':box(low,high)})
        prepared=PreparedBrushTracer(brushes)
        for i in range(300):
            a=tuple(rng.uniform(-1100,1100) for _ in range(3))
            b=a if i%3==0 else tuple(v+rng.uniform(-50,50) for v in a) if i%3==1 else tuple(rng.uniform(-1100,1100) for _ in range(3))
            radius=rng.choice((0,.1,10,200))
            self.assertEqual(prepared(a,b,radius),trace_brushes(a,b,brushes,radius))
        self.assertLess(len(prepared._candidates((10000,0,0),(10001,0,0),0)),len(brushes))

    def test_tree_grazing_boundary_and_large_coordinates(self):
        for offset in (0.,1e12):
            brushes=[{'index':i,'contents':1,'sides':box((offset+i*10,-1,-1),(offset+i*10+2,1,1))} for i in range(30)]
            prepared=PreparedBrushTracer(brushes)
            for y in (1.,1.+1e-15,2.):
                for radius in (0.,1.):
                    a=(offset-5,y,0);b=(offset+305,y,0)
                    self.assertEqual(prepared(a,b,radius),trace_brushes(a,b,brushes,radius))
