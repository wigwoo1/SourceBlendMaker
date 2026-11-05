import unittest
from particle_alpha_history import alpha,History
from test_particle_initial_only import definition
from test_particle_scalar_oscillation import parameters

class AlphaHistoryTests(unittest.TestCase):
    def test_cache_does_not_replay_completed_ticks(self):
        from unittest.mock import patch
        import particle_alpha_decay
        d=definition(1);d['modules']['operators']=[{'function':'Alpha Fade and Decay','parameters':{}}]
        state={'alpha':.8};history=History(d,state,3)
        with patch('particle_alpha_decay.update',wraps=particle_alpha_decay.update) as update:
            for tick in range(241):history.query(tick/120)
            # Float representation may add a fractional evaluation, but must
            # never turn this into quadratic replay of the preceding ticks.
            self.assertLessEqual(update.call_count,482)
            count=update.call_count
            history.query(1.)
            self.assertEqual(update.call_count,count)
        for age in (.257,1.001,1.999):
            self.assertAlmostEqual(history.query(age),alpha(d,state,age,3),places=12)

    def test_cached_queries_match_replay_including_backwards_and_subticks(self):
        d=self.setup_definition()
        d['modules']['operators'].append({'function':'Alpha Fade and Decay','parameters':{}})
        state={'alpha':.8};history=History(d,state,2,step=.1)
        for age in (0,.17,.2,.45,.31,1.27,1.2,1.8,.9):
            self.assertAlmostEqual(history.query(age),alpha(d,state,age,2,step=.1),places=12)
        size=len(history.values)
        history.query(.17)
        self.assertEqual(len(history.values),size)

    def test_combined_fade_respects_remap_order_and_inactive_windows(self):
        d=definition(1)
        remap={'function':'Remap Scalar','parameters':{'input field':7,'output field':7,
            'input minimum':0,'input maximum':1,'output minimum':.2,'output maximum':.2}}
        fade={'function':'Alpha Fade and Decay','parameters':{'end_fade_in_time':.25}}
        state={'alpha':.8,'creation_simulation_time':0}
        d['modules']['operators']=[remap,fade]
        self.assertAlmostEqual(alpha(d,state,.625,1),.675)
        self.assertAlmostEqual(alpha(d,state,.375,1),.2)
        d['modules']['operators']=[fade,remap]
        self.assertAlmostEqual(alpha(d,state,.625,1),.2)

    def setup_definition(self):
        d=definition(1);p=parameters();p['oscillation field']=7
        d['modules']['operators']=[{'function':'Oscillate Scalar','parameters':p}]
        return d
    def test_alpha_clamps_every_step(self):
        d=self.setup_definition()
        self.assertEqual(alpha(d,{'alpha':.9},.2,1,step=.1),1)
        p=d['modules']['operators'][0]['parameters'];p['oscillation rate min']=p['oscillation rate max']=-2
        self.assertEqual(alpha(d,{'alpha':.1},.2,1,step=.1),0)
    def test_remap_before_and_after_oscillation(self):
        d=self.setup_definition();osc=d['modules']['operators'][0]
        remap={'function':'Remap Scalar','parameters':{'input field':7,'output field':7,'input minimum':0,'input maximum':1,'output minimum':.2,'output maximum':.2}}
        d['modules']['operators']=[remap,osc]
        state={'alpha':.5,'creation_simulation_time':0}
        self.assertAlmostEqual(alpha(d,state,.1,1,step=.1),.4,places=6)
        d['modules']['operators']=[osc,remap]
        self.assertAlmostEqual(alpha(d,state,.1,1,step=.1),.2,places=6)
    def test_unsampled_random_alpha_rejected(self):
        d=self.setup_definition();d['modules']['operators'][0]['parameters']['oscillation rate max']=3
        with self.assertRaises(ValueError):alpha(d,{'alpha':.5},.2,1)
    def test_disabled_operator_keeps_sample_index(self):
        d=self.setup_definition();osc=d['modules']['operators'][0]
        sampled=dict(osc['parameters']);sampled['oscillation rate min']=sampled['oscillation rate max']=1
        d['modules']['operators'].insert(0,{'function':'Oscillate Scalar','parameters':{'operator enabled':False}})
        self.assertAlmostEqual(alpha(d,{'alpha':.1,'scalar_oscillations':{1:sampled}},.2,1),.3,places=6)

    def test_simple_fade_preserves_lower_current_alpha(self):
        d=definition(1)
        d['modules']['operators']=[
            {'function':'Remap Scalar','parameters':{'input field':7,'output field':7,'input minimum':0,'input maximum':1,'output minimum':.05,'output maximum':.05}},
            {'function':'Alpha Fade Out Simple','parameters':{}}]
        self.assertEqual(alpha(d,{'alpha':.8,'creation_simulation_time':0},.9375,1),.05)

    def test_simple_fade_in_stops_writing_after_interval(self):
        d=definition(1)
        d['modules']['operators']=[
            {'function':'Remap Scalar','parameters':{'input field':7,'output field':7,'input minimum':0,'input maximum':1,'output minimum':.4,'output maximum':.4}},
            {'function':'Alpha Fade In Simple','parameters':{}}]
        self.assertEqual(alpha(d,{'alpha':.8,'creation_simulation_time':0},.0625,1),.125)
        self.assertEqual(alpha(d,{'alpha':.8,'creation_simulation_time':0},.5,1),.4)
