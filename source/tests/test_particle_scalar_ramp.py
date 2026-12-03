import unittest,random
from particle_scalar_ramp import sample_operators,validate_radius,validate_supported,settings,simple_settings,step
from particle_radius_remap import radius,scalar_state
def m(name,p):return {'function':name,'parameters':p}
class RampIntegrationTests(unittest.TestCase):
 def test_authored_overwrite_order(self):
  ramp=m('Ramp Scalar Linear Random',{'ramp rate min':2,'ramp rate max':2})
  scale=m('Radius Scale',{'start_time':0,'end_time':1,'radius_start_scale':3,'radius_end_scale':3})
  self.assertEqual(radius([ramp,scale],.5,1,1,0,step=.25),3)
  self.assertEqual(radius([scale,ramp],.5,1,1,0,step=.25),3.5)
 def test_birth_samples_and_unsampled_rejection(self):
  module=m('Ramp Scalar Linear Random',{'ramp rate min':1,'ramp rate max':3})
  samples=sample_operators([module],random.Random(4))
  self.assertEqual(samples[0]['ramp rate min'],samples[0]['ramp rate max'])
  with self.assertRaisesRegex(ValueError,'birth-sampled'):radius([module],.5,1,1,0)
 def test_disabled_preserves_random_stream(self):
  rng=random.Random(4);expected=random.Random(4).random()
  self.assertEqual(sample_operators([m('Ramp Scalar Linear Random',{'operator enabled':False})],rng),{})
  self.assertEqual(rng.random(),expected)
 def test_reject_unintegrated_context(self):
  with self.assertRaises(ValueError):validate_radius({'ramp field':4})
  with self.assertRaises(ValueError):validate_radius({'operator start fadein':1})
 def test_sampling_preserves_original_window_gate(self):
  class ZeroRandom:
   def random(self):return 0.
  module=m('Ramp Scalar Linear Random',{'start time min':0,'start time max':.5,'end time min':1,'end time max':2})
  sampled=sample_operators([module],ZeroRandom())[0]
  self.assertTrue(settings(sampled,(0,0,0))['gated'])
 def test_trail_ramp_uses_persistent_draw_and_clamps_duration_at_zero(self):
  class LastDraw:
   def random(self):return 1.
  trail=m('Ramp Scalar Linear Random',{'ramp field':10,'ramp rate max':-1.,
         'start time min':.5,'start time max':.5})
  sampled=m(trail['function'],sample_operators([trail],LastDraw())[0])
  self.assertEqual(scalar_state([sampled],.25,1.,2.,0.,step=.25,initial_trail=.375),(2.,.375))
  self.assertEqual(scalar_state([sampled],.5,1.,2.,0.,step=.25,initial_trail=.375),(2.,.125))
  self.assertEqual(scalar_state([sampled],.75,1.,2.,0.,step=.25,initial_trail=.375),(2.,0.))

 def test_simple_ramp_always_gates_normalized_lifetime_and_preserves_rng(self):
  config=simple_settings({'ramp rate':-2.,'start time':.25,'end time':.75})
  self.assertEqual(step(config,3.,.49,2.,.25),3.)
  self.assertEqual(step(config,3.,.5,2.,.25),2.5)
  self.assertEqual(step(config,3.,1.5,2.,.25),3.)
  default=simple_settings({'ramp rate':1.})
  self.assertEqual(step(default,3.,2.,2.,.25),3.)
  rng=random.Random(28)
  self.assertEqual(sample_operators([m('Ramp Scalar Linear Simple',{})],rng),{})
  self.assertEqual(rng.random(),random.Random(28).random())

 def test_simple_opacity_ramp_preserves_authored_operator_order(self):
  from particle_alpha_history import alpha
  ramp=m('Ramp Scalar Linear Simple',{'ramp field':7,'ramp rate':-1.})
  remap=m('Remap Scalar',{'input field':1,'input minimum':0.,'input maximum':2.,
                         'output field':7,'output minimum':.75,'output maximum':.75})
  front={'modules':{'operators':[ramp,remap]}}
  back={'modules':{'operators':[remap,ramp]}}
  state={'alpha':1.,'creation_simulation_time':0.}
  self.assertEqual(alpha(front,state,.5,1.,step=.25),.75)
  self.assertEqual(alpha(back,state,.5,1.,step=.25),.5)
  with self.assertRaisesRegex(ValueError,'end-cap history'):
   validate_supported({'operator end cap state':1},simple=True)
