import json,unittest
from types import SimpleNamespace as N
from particle_sim import Segment
from particle_physics_clock import encode,unit_rate_origin
from particle_physics_capture import Capture


class PhysicsClockTests(unittest.TestCase):
    def test_offset_shot_and_delayed_birth(self):
        clock=encode([Segment(10,15),Segment(15,20,emitting=False)])
        self.assertEqual(unit_rate_origin(clock,{'birth_time':17.5,'simulation_time':7.5}),17.5)

    def test_pause_and_ramped_clock_are_saved_but_rejected_for_moving_collisions(self):
        for segment in (Segment(10,20,simulating=False),Segment(10,20,speed_start=1,speed_end=2),Segment(10,20,speed_start=.5,speed_end=.5)):
            clock=encode([segment]);self.assertEqual(len(clock),1)
            with self.assertRaisesRegex(ValueError,'paused or non-unit'):unit_rate_origin(clock,{'birth_time':10,'simulation_time':0})

    def test_invalid_or_missing_clock_does_not_guess_birth_zero(self):
        for clock,body in (([],{}),(encode([Segment(10,20)]),{}),(encode([Segment(10,20)]),{'birth_time':5,'simulation_time':0}),
                           (encode([Segment(10,20)]),{'birth_time':15,'simulation_time':0}),
                           (encode([Segment(10,11),Segment(12,20)]),{'birth_time':15,'simulation_time':5})):
            with self.assertRaises(ValueError):unit_rate_origin(clock,body)

    def test_version_one_remains_valid_for_static_rebakes(self):
        body={'position':[0,0,1],'velocity':[0,0,0],'radius':.1}
        capture=Capture.load(json.dumps({'version':1,'bodies':{'a':body},'frames':[]}))
        self.assertEqual(capture.apply(N(objects={}),lambda *args:None)['bodies'],1)
        class Timed:
            requires_time=True
        with self.assertRaisesRegex(ValueError,'reconvert'):capture.apply(N(objects={}),Timed())

    def test_version_two_roundtrip_keeps_shared_clock_and_birth_data(self):
        obj=N(name='frame',data=N(vertices=[N(co=(1,2,3))]))
        sample={'birth':1,'position':[1,2,3],'velocity':[0,0,0],'radius':.1,'age':0,
                'birth_time':17,'simulation_time':7,'center':[1,2,3],'vertices':[0]}
        capture=Capture();clock=[Segment(10,20)]
        capture.add(obj,'group',[sample],clock);capture.add(obj,'group',[sample],clock)
        saved=Capture.load(capture.dump());self.assertEqual(len(saved.clocks),1)
        self.assertEqual(unit_rate_origin(saved.clocks['group'],saved.bodies['group:1']),17)
        self.assertEqual(saved.dump(),capture.dump())
