import unittest
from particle_physics import BounceHistory
from particle_brush_trace import PreparedBrushTracer


def floor(start,end,radius):
    a=start[2]-radius;b=end[2]-radius
    if a<=0:return {'start_solid':True,'fraction':0,'normal':None}
    if b>0:return None
    return {'start_solid':False,'fraction':a/(a-b),'normal':(0,0,1)}


class PhysicsTests(unittest.TestCase):
    def test_free_fall_matches_ballistic_solution_at_fixed_steps(self):
        h=BounceHistory((1,2,10),(2,-3,4),lambda *args:None,acceleration=(0,0,-10),step=.01)
        p,v=h.sample(1)
        for actual,expected in zip(p,(3,-1,9)):self.assertAlmostEqual(actual,expected)
        for actual,expected in zip(v,(2,-3,-6)):self.assertAlmostEqual(actual,expected)

    def test_impact_time_radius_and_elastic_energy(self):
        h=BounceHistory((0,0,2),(0,0,-10),floor,radius=1,restitution=1,step=.2)
        p,v=h.sample(.2)
        self.assertAlmostEqual(h.contacts[0]['age'],.1)
        self.assertAlmostEqual(p[2],2,places=5);self.assertEqual(v[2],10)
        # Interior samples must follow the reflected path, not a line between
        # endpoints that would hide the collision.
        self.assertAlmostEqual(h.sample(.1)[0][2],1,places=5)
        self.assertAlmostEqual(h.sample(.15)[0][2],1.5,places=5)
        self.assertEqual(h.sample(.15)[1][2],10)

    def test_friction_and_restitution_are_independent(self):
        h=BounceHistory((0,0,1),(4,0,-10),floor,restitution=.5,friction=.25,step=.2)
        _,v=h.sample(.2)
        self.assertEqual(v,(3.,0.,5.))

    def test_multiple_impacts_in_one_step_and_no_tunneling(self):
        def corridor(a,b,r):
            if a[0]<=r or a[0]>=1-r:return {'start_solid':True}
            if b[0]<r:return {'fraction':(r-a[0])/(b[0]-a[0]),'normal':(1,0,0)}
            if b[0]>1-r:return {'fraction':(1-r-a[0])/(b[0]-a[0]),'normal':(-1,0,0)}
        h=BounceHistory((.5,0,0),(10,0,0),corridor,restitution=1,step=.2)
        self.assertAlmostEqual(h.sample(.2)[0][0],.5,places=4)
        self.assertEqual(len(h.contacts),2)
        for i in range(201):self.assertTrue(0<h.sample(i/1000)[0][0]<1)

    def test_query_order_and_backwards_scrubbing_are_identical(self):
        def create():return BounceHistory((0,0,1),(1,0,-3),floor,acceleration=(0,0,-10),restitution=.6)
        a=create();b=create()
        for t in (.003,.2,.701,.01,.9):a.sample(t)
        self.assertEqual(a.sample(1),b.sample(1))
        self.assertEqual(a.contacts,b.contacts)
        for t in (.5,.15,.999):self.assertEqual(a.sample(t),b.sample(t))

    def test_resting_contact_remains_above_floor(self):
        h=BounceHistory((0,0,1),(0,0,0),floor,acceleration=(0,0,-10),restitution=0)
        for i in range(1,241):self.assertGreaterEqual(h.sample(i/120)[0][2],0)

    def test_real_brush_protocol_and_impact_limit_error(self):
        tracer=PreparedBrushTracer([{'index':0,'contents':1,'sides':[{'normal':(0,0,1),'distance':0}]}])
        h=BounceHistory((0,0,1),(0,0,-10),tracer,restitution=1,step=.2)
        self.assertGreater(h.sample(.2)[0][2],.99)
        with self.assertRaisesRegex(ValueError,'inside'):
            BounceHistory((0,0,-1),(0,0,0),tracer).sample(0)
        limited=BounceHistory((0,0,1),(0,0,-10),floor,step=.2,max_impacts=1)
        self.assertGreater(limited.sample(.2)[0][2],0)
        def narrow(a,b,r):
            if a==b:return None
            if b[2]<0:return {'fraction':a[2]/(a[2]-b[2]),'normal':(0,0,1)}
            if b[2]>1:return {'fraction':(1-a[2])/(b[2]-a[2]),'normal':(0,0,-1)}
        with self.assertRaisesRegex(ValueError,'impact limit'):
            BounceHistory((0,0,.5),(0,0,-10),narrow,step=.2,restitution=1,max_impacts=1).sample(.2)

    def test_invalid_settings_and_trace_cannot_poison_cache(self):
        for settings in ({'restitution':1.1},{'friction':-1},{'step':0},{'radius':float('nan')},{'skin':0}):
            with self.assertRaises(ValueError):BounceHistory((0,0,1),(0,0,0),floor,**settings)
        h=BounceHistory((0,0,1),(0,0,-10),lambda a,b,r: None if a==b else {'fraction':float('nan')},step=.2)
        with self.assertRaisesRegex(ValueError,'fraction'):h.sample(.2)
        self.assertEqual(len(h.states),1);self.assertEqual(h.contacts,[])
