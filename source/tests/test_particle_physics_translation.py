import unittest
from particle_physics import BounceHistory
from particle_physics_mesh import TriangleTracer
from particle_physics_translation import TranslatingTracer,CombinedTracer

FLOOR=((-100,-100,0),(100,-100,0),(100,100,0)),((-100,-100,0),(100,100,0),(-100,100,0))


class TranslatingPhysicsTests(unittest.TestCase):
    def test_rising_floor_transfers_velocity_with_elastic_bounce(self):
        tracer=TranslatingTracer(TriangleTracer(FLOOR),lambda t:(0,0,t))
        body=BounceHistory((0,0,1),(0,0,0),tracer,radius=.1,restitution=1,step=.1)
        p,v=body.sample(1)
        self.assertAlmostEqual(body.contacts[0]['age'],.9)
        self.assertAlmostEqual(v[2],2)
        self.assertAlmostEqual(p[2],1.2,places=5)

    def test_moving_floor_friction_uses_relative_tangential_velocity(self):
        tracer=TranslatingTracer(TriangleTracer(FLOOR),lambda t:(2*t,0,t))
        body=BounceHistory((0,0,1),(0,0,0),tracer,radius=.1,restitution=0,friction=1,step=.1)
        p,v=body.sample(1)
        self.assertAlmostEqual(v[0],2);self.assertAlmostEqual(v[2],1)
        self.assertAlmostEqual(p[0],.2,places=5)
        self.assertAlmostEqual(p[2],1.1,places=5)

    def test_receding_floor_cannot_hit_stationary_particle(self):
        tracer=TranslatingTracer(TriangleTracer(FLOOR),lambda t:(0,0,-t))
        body=BounceHistory((0,0,1),(0,0,0),tracer,radius=.1)
        self.assertEqual(body.sample(1),((0.,0.,1.),(0.,0.,0.)))
        self.assertEqual(body.contacts,[])

    def test_birth_time_is_not_assumed_to_be_zero(self):
        tracer=TranslatingTracer(TriangleTracer(FLOOR),lambda t:(0,0,t))
        body=BounceHistory((0,0,6),(0,0,0),tracer,radius=.1,restitution=1,step=.1,time_origin=5)
        p,v=body.sample(1)
        self.assertAlmostEqual(body.contacts[0]['age'],.9)
        self.assertAlmostEqual(p[2],6.2,places=5)
        self.assertAlmostEqual(v[2],2)

    def test_combined_static_and_moving_surfaces_choose_first_contact(self):
        static=TriangleTracer(FLOOR)
        moving=TranslatingTracer(static,lambda t:(0,0,1+t))
        hit=CombinedTracer((static,moving)).trace_time((0,0,3),(0,0,-1),0,0,1)
        self.assertEqual(hit['surface_index'],1);self.assertAlmostEqual(hit['fraction'],.4)
        self.assertEqual(hit['surface_velocity'],(0.,0.,1.))

    def test_static_sweeps_are_identical_with_zero_translation(self):
        static=TriangleTracer(FLOOR)
        moving=TranslatingTracer(static,lambda t:(0,0,0))
        a=BounceHistory((0,0,1),(1,0,-3),static,acceleration=(0,0,-10))
        b=BounceHistory((0,0,1),(1,0,-3),moving,acceleration=(0,0,-10))
        self.assertEqual(a.sample(1),b.sample(1));self.assertEqual(a.contacts,b.contacts)

    def test_scrubbing_order_does_not_change_moving_contacts(self):
        def create():return BounceHistory((0,0,1),(0,0,-2),TranslatingTracer(TriangleTracer(FLOOR),lambda t:(0,0,t/2)),restitution=.5)
        a=create();b=create()
        for t in (.003,.301,.1,.8):a.sample(t)
        self.assertEqual(a.sample(1),b.sample(1));self.assertEqual(a.contacts,b.contacts)

    def test_invalid_times_and_surface_velocity_fail_explicitly(self):
        tracer=TranslatingTracer(TriangleTracer(FLOOR),lambda t:(0,0,t))
        for a,b in ((1,0),(0,float('nan'))):
            with self.assertRaises(ValueError):tracer.trace_time((0,0,1),(0,0,-1),0,a,b)
        def bad(a,b,r):
            hit=TriangleTracer(FLOOR)(a,b,r)
            return {**hit,'surface_velocity':(float('nan'),0,0)} if hit else None
        body=BounceHistory((0,0,1),(0,0,-10),bad,step=.2)
        with self.assertRaisesRegex(ValueError,'surface velocity'):body.sample(.2)
        self.assertEqual(len(body.states),1)
