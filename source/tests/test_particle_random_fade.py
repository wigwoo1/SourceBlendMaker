import unittest
from types import SimpleNamespace

from particle_random_fade import RandomFade


class RandomFadeTests(unittest.TestCase):
    def test_fade_in_uses_smoothstep_and_preserves_inactive_opacity(self):
        fade = RandomFade('Alpha Fade In Random', {})
        duration = fade.sample(None)
        self.assertAlmostEqual(fade.opacity(duration, .125, 2., .1, .8), .125)
        self.assertEqual(fade.opacity(duration, .5, 2., .3, .8), .3)
        self.assertEqual(fade.opacity(duration, 1.5, 2., .2, .8), .2)
        self.assertAlmostEqual(fade.opacity(2., 1.2, 1., .1, .8), .4)

    def test_fade_out_reads_birth_alpha_and_honors_absolute_time(self):
        fade = RandomFade('Alpha Fade Out Random', {
            'proportional 0/1': False, 'ease in and out': False,
            'fade out time min': .5, 'fade out time max': .5})
        duration = fade.sample(None)
        self.assertEqual(fade.opacity(duration, 1.5, 2., .1, .8), .1)
        self.assertAlmostEqual(fade.opacity(duration, 1.625, 2., .01, .8), .6)

    def test_default_fade_out_is_smooth_and_fixed_zero_has_epsilon_duration(self):
        fade = RandomFade('Alpha Fade Out Random', {})
        self.assertAlmostEqual(fade.opacity(.25, .8125, 1., .94, .64), .54)
        instant = RandomFade('Alpha Fade Out Random', {
            'fade out time min': 0., 'fade out time max': 0.})
        self.assertEqual(instant.sample(None), 2. ** -23)
        self.assertEqual(instant.opacity(instant.sample(None), 1., 1., .5, .8), 0.)

    def test_sampling_retains_endpoint_order_and_quarter_exponent(self):
        fade = RandomFade('Alpha Fade In Random', {
            'fade in time min': .75, 'fade in time max': .25, 'fade in time exponent': 1.24})
        self.assertEqual(fade.sample(SimpleNamespace(random=lambda: .25)), .625)

    def test_nonneutral_field_selects_the_installed_neutral_fade(self):
        for bias in (0., .2, .5, .8, 1.):
            fade=RandomFade('Alpha Fade Out Random',{'fade bias':bias,'ease in and out':False})
            self.assertAlmostEqual(fade.opacity(.5,.875,1.,.4,.8),.2)
        for bias in (-.1,1.1,float('inf')):
            with self.assertRaises(ValueError):
                RandomFade('Alpha Fade Out Random',{'fade bias':bias})
