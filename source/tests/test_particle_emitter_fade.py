import math,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from particle_emitter_fade import continuous,settings
from particle_sim import Segment
from particle_emitters import births, validate

class EmitterFadeTests(unittest.TestCase):
    def test_fade_in_integrates_emission_instead_of_scaling_existing_particles(self):
        p={'operator end fadein':1}
        result=continuous([Segment(0,1)],4,p)
        self.assertEqual(len(result),2)
        self.assertAlmostEqual(result[0].time,math.sqrt(.5))
        self.assertAlmostEqual(result[1].time,1)

    def test_fade_out_and_segment_subdivision(self):
        p={'operator end fadeout':1}
        whole=continuous([Segment(0,2)],4,p)
        split=continuous([Segment(0,.25),Segment(.25,.75),Segment(.75,2)],4,p)
        self.assertEqual(len(whole),2);self.assertEqual(len(split),2)
        self.assertAlmostEqual(whole[0].time,1-math.sqrt(.5))
        for a,b in zip(whole,split):self.assertAlmostEqual(a.time,b.time,places=7)

    def test_clock_speed_and_pause(self):
        p={'operator end fadein':1}
        result=continuous([Segment(0,.25,speed_start=2,speed_end=2),
                           Segment(.25,1.25,simulating=False),
                           Segment(1.25,1.5,speed_start=2,speed_end=2)],4,p)
        self.assertEqual(len(result),2)
        self.assertAlmostEqual(result[0].time,1.25+(math.sqrt(.5)-.5)/2)
        self.assertAlmostEqual(result[1].time,1.5)

    def test_zero_end_disables_an_orphaned_emitter_fade_start(self):
        p={'operator start fadein':.17,'operator end fadein':0,
           'operator start fadeout':.2,'operator end fadeout':0}
        self.assertEqual(settings(p),(0.,0.,0.,0.))
        self.assertEqual(continuous([Segment(0,1)],4,p),
                         continuous([Segment(0,1)],4,{}))

    def test_unsupported_or_invalid_fades(self):
        for p in ({'operator end fadein':float('nan')},{'operator end fadeout':-1},
                  {'operator start fadein':2,'operator end fadein':1},
                  {'operator end fadein':2,'operator start fadeout':1,'operator end fadeout':3},
                  {'operator fade oscillate':1}):
            with self.assertRaises(ValueError):settings(p)

    def test_periodic_fade_restarts_and_uses_normalized_phase(self):
        parameters = {'operator end fadeout': .75, 'operator fade oscillate': 2., 'emission_rate': 4.}
        emitter = {'function': 'emit_continuously', 'parameters': parameters}
        result = births([emitter], [Segment(0, 4)], seed='loop')
        expected_first_cycle = [1.5 * (1. - math.sqrt(1. - count / 3.)) for count in (1, 2, 3)]
        expected = expected_first_cycle + [2. + time for time in expected_first_cycle]
        self.assertEqual(len(result), len(expected))
        for birth, time in zip(result, expected):
            self.assertAlmostEqual(birth.time, time)
            self.assertAlmostEqual(birth.simulation_time, time)

    def test_periodic_gate_preserves_fraction_and_freezes_when_simulation_pauses(self):
        parameters = {'operator start fadein': .25, 'operator end fadein': .25,
                      'operator start fadeout': .75, 'operator end fadeout': .75,
                      'operator fade oscillate': 2.}
        clock = [Segment(0, .75), Segment(.75, 1.25, simulating=False),
                 Segment(1.25, 2.25, emitting=False), Segment(2.25, 4.)]
        result = continuous(clock, 2., parameters)
        self.assertEqual(len(result), 2)
        for birth, time in zip(result, (3.25, 3.75)):
            self.assertAlmostEqual(birth.time, time)
            self.assertAlmostEqual(birth.simulation_time, time - .5)

    def test_periodic_window_crosses_many_repeats_without_discarding_remainder(self):
        parameters = {'operator start fadeout': .5, 'operator end fadeout': .5,
                      'operator fade oscillate': .5}
        whole = continuous([Segment(0, 1000.)], .01, parameters)
        split = continuous([Segment(0, 17.1), Segment(17.1, 663.4), Segment(663.4, 1000.)], .01, parameters)
        self.assertEqual(len(whole), 5)
        self.assertEqual(len(split), len(whole))
        for index, (left, right) in enumerate(zip(whole, split), 1):
            self.assertAlmostEqual(left.time, index * 200. - .25)
            self.assertAlmostEqual(left.time, right.time)

    def test_periodic_preflight_preserves_other_emitters_and_shared_shortcut(self):
        period_only = {'operator fade oscillate': 2., 'operator end fadein': .5}
        self.assertEqual(continuous([Segment(0, 2)], 3., period_only),
                         continuous([Segment(0, 2)], 3., {}))
        with self.assertRaisesRegex(ValueError, 'Oscillating emitter'):
            validate([{'function': 'emit_instantaneously', 'parameters': period_only}])
        with self.assertRaisesRegex(ValueError, 'unsupported clock'):
            settings({**period_only, 'operator time scale max': 2.}, allow_periodic=True)
