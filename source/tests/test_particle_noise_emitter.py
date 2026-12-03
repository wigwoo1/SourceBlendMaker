import unittest,json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from particle_noise_emitter import births,rate,validate
from particle_emitters import births as merge_births
from particle_sim import Segment
tables=[t['values'] for t in json.loads(Path(__file__).resolve().parents[1].joinpath('particle_noise_tables.json').read_text())['tables']]

class BirthTests(unittest.TestCase):
 def test_constant_count(self):
  result=births({},[Segment(0,1)],tables,rate_function=lambda _:20)
  self.assertEqual(len(result),20)
  self.assertTrue(all(0<b.time<=1 for b in result))
 def test_emission_window(self):
  result=births({'emission_start_time':.2,'emission_duration':.3},[Segment(0,1)],tables,rate_function=lambda _:100)
  self.assertEqual(len(result),30)
  self.assertTrue(all(.2<b.time<=.5 for b in result))
 def test_paused_gate(self):
  segments=[Segment(0,.5),Segment(.5,1,False,False),Segment(1,1.5)]
  result=births({},segments,tables,rate_function=lambda _:20)
  self.assertEqual(len(result),20)
  self.assertFalse(any(.5<b.time<=1 for b in result))
 def test_authored_rate_varies(self):
  parameters={'emission minimum':5,'emission maximum':50,'time noise coordinate scale':1000}
  samples=[rate(parameters,i/120,tables) for i in range(100)]
  self.assertTrue(all(5<=v<=50 for v in samples))
  self.assertGreater(max(samples)-min(samples),10)
 def test_scaled_noise_rejected(self):
  for key in ('world time noise coordinate scale','scale emission to used control points'):
   with self.assertRaises(ValueError):rate({key:1},0,tables)
 def test_capacity_limit(self):
  with self.assertRaises(ValueError):births({},[Segment(0,1)],tables,max_particles=2,rate_function=lambda _:20)

 def test_fading_strength_scales_each_tick_before_count_rounding(self):
  result=births({'operator end fadeout':1.},[Segment(0,1)],tables,tick_rate=4,rate_function=lambda _:8)
  self.assertEqual([birth.time for birth in result],[.25,.5,.75])

 def test_periodic_strength_restarts_on_collection_clock_after_pause(self):
  p={'operator start fadeout':.5,'operator end fadeout':.5,'operator fade oscillate':1.}
  segments=[Segment(0,.5),Segment(.5,1.5,simulating=False),Segment(1.5,3.)]
  result=births(p,segments,tables,tick_rate=4,rate_function=lambda _:8)
  times=[.125,.25,.375,.5,.875,1.,1.125,1.25,1.375,1.5,1.875,2.]
  self.assertEqual([birth.simulation_time for birth in result],times)
  self.assertEqual([birth.time for birth in result],[t+1. if t>.5 else t for t in times])

 def test_noise_and_continuous_emitters_keep_independent_cycles(self):
  noise={'function':'emit noise','parameters':{'emission minimum':60.,'emission maximum':60.,
         'operator start fadeout':.25,'operator end fadeout':.25,'operator fade oscillate':1.}}
  continuous={'function':'emit_continuously','parameters':{'emission_rate':32.,
              'operator start fadein':.5,'operator end fadein':.5,
              'operator start fadeout':.75,'operator end fadeout':.75,'operator fade oscillate':1.}}
  result=merge_births([noise,continuous],[Segment(0,.9)],seed='cable')
  self.assertEqual(len(result),23)
  self.assertTrue(all(b.simulation_time<=.25 for b in result[:15]))
  self.assertTrue(all(.5<b.simulation_time<=.75 for b in result[15:]))

 def test_cable_sparks_capacity_gets_monotonic_clocks(self):
  noise={'function':'emit noise','parameters':{'emission maximum':1000.,'time noise coordinate scale':1.,
         'operator start fadeout':.20000000298023224,'operator end fadeout':.20000000298023224,
         'operator fade oscillate':1.}}
  continuous=[{'function':'emit_continuously','parameters':{'operator start fadeout':fade,
              'operator end fadeout':fade,'operator fade oscillate':period}}
              for fade,period in ((.20000000298023224,.5),(.15000000596046448,2.0999999046325684))]
  result=merge_births([*continuous,noise],[Segment(0,5)],seed='cable')
  self.assertEqual(len(result),1003)
  for field in ('time','simulation_time'):
   times=[getattr(b,field) for b in result]
   self.assertEqual(times,sorted(times))

 def test_noise_strength_rejects_unbound_transforms(self):
  with self.assertRaisesRegex(ValueError,'unsupported clock'):
   validate({'operator strength scale control point':0})

 def test_noise_rate_clamps_to_installed_limit(self):
  self.assertEqual(rate({'emission minimum':3e9,'emission maximum':3e9},0,tables),2**31)

if __name__=='__main__':unittest.main()
