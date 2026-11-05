import math,unittest
from particle_maintained_alpha import build
from particle_alpha_history import alpha


def scalar(op,a,b=0):
    return {'ADD':lambda:a+b,'SUBTRACT':lambda:a-b,'MULTIPLY':lambda:a*b,
            'DIVIDE':lambda:a/b if b else 0.,'MINIMUM':lambda:min(a,b),
            'MAXIMUM':lambda:max(a,b),'LESS_THAN':lambda:float(a<b),
            'FLOOR':lambda:math.floor(a),'CEIL':lambda:math.ceil(a)}[op]()


class MaintainedAlphaTests(unittest.TestCase):
    def test_matches_history_across_windows_overlaps_and_operator_order(self):
        combined=lambda p:{'function':'Alpha Fade and Decay','parameters':p}
        random={'function':'Alpha Fade Out Random','parameters':{'proportional 0/1':True}}
        cases=[
            [combined({'start_alpha':0})],
            [combined({'start_fade_in_time':.1,'end_fade_in_time':.3,'start_alpha':0,
                       'start_fade_out_time':.5,'end_fade_out_time':.7})],
            [combined({'end_fade_in_time':.8,'start_fade_out_time':.2,'start_alpha':0})],
            [combined({}),random],[random,combined({})],
            [combined({'end_fade_out_time':.7}),combined({'start_alpha':.3,'end_fade_in_time':.2,
                       'start_fade_out_time':.4,'end_fade_out_time':.6})]]
        for ops in cases:
            d={'modules':{'operators':ops}}
            durations={i:.4 for i,o in enumerate(ops) if o['function'].endswith('Random')}
            for life in (.83,1.,2.13):
                for fraction in (0,.037,.125,.25,.375,.5,.625,.75,.875,.99):
                    age=life*fraction
                    with self.subTest(ops=ops,life=life,age=age):
                        expected=alpha(d,{'alpha':.8},age,life,durations)
                        self.assertAlmostEqual(build(scalar,ops,age,life,.8,lambda _: .4),expected,places=10)

    def test_dead_and_unborn_particles_are_invisible(self):
        ops=[{'function':'Alpha Fade and Decay','parameters':{}}]
        for age in (-1,1,2):self.assertEqual(build(scalar,ops,age,1,.8,lambda _: .4),0)

    def test_inactive_and_disabled_windows_preserve_initial(self):
        ops=[{'function':'Alpha Fade and Decay','parameters':{'operator enabled':False}}]
        self.assertEqual(build(scalar,ops,.3,1,.8,lambda _: .4),.8)
