import unittest
from particle_alpha_decay import update


class CombinedFadeTests(unittest.TestCase):
    def test_outgoing_cubic_uses_birth_alpha_not_current(self):
        value,expired=update({},.625,1,.1,.8)
        self.assertAlmostEqual(value,.675)
        self.assertFalse(expired)

    def test_incoming_cubic(self):
        self.assertAlmostEqual(update({'start_alpha':0},.125,1,.9,.8)[0],.125)

    def test_outside_windows_preserves_other_operator_write(self):
        p={'start_fade_in_time':.2,'end_fade_in_time':.4,
           'start_fade_out_time':.6,'end_fade_out_time':.8}
        for age in (0.,.4,.5,.8,.9):
            self.assertEqual(update(p,age,1,.23,.8),(.23,False))

    def test_outgoing_overwrites_overlapping_incoming(self):
        p={'end_fade_in_time':1,'start_alpha':0,'start_fade_out_time':0}
        self.assertAlmostEqual(update(p,.25,1,.2,.8)[0],.675)

    def test_death_boundary_does_not_write_alpha(self):
        self.assertEqual(update({},2,2,.3,.8),(.3,True))
        self.assertFalse(update({},1.999,2,.3,.8)[1])

    def test_empty_reversed_windows_and_invalid_lifetime(self):
        p={'start_fade_in_time':.5,'end_fade_in_time':.5,
           'start_fade_out_time':1,'end_fade_out_time':0}
        self.assertEqual(update(p,.5,1,.3,.8),(.3,False))
        self.assertEqual(update({},0,0,1,1),(1,True))
        for life in (-1,float('nan')):
            with self.assertRaises(ValueError):update({},0,life,1,1)
