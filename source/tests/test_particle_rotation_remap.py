import math
import unittest

from particle_rotation_remap import (
    basic_rotation_fades, late_write_angle_correction, remap_speed, rotation_elapsed,
)


class RotationRemapTests(unittest.TestCase):
    def test_creation_time_remaps_to_rotation_speed(self):
        parameters = {
            'input field': 8, 'output field': 5,
            'input minimum': 0, 'input maximum': 1,
            'output minimum': -1, 'output maximum': 1,
        }
        self.assertAlmostEqual(remap_speed(parameters, 0.75, 0), math.degrees(0.5))

    def test_native_output_with_nonzero_current_speed(self):
        parameters = {'input field':8,'output field':5,'input minimum':0,'input maximum':1,
                      'output minimum':0,'output maximum':math.pi}
        self.assertAlmostEqual(remap_speed(parameters,1,90),180)

    def test_ordered_late_write_applies_after_one_tick(self):
        correction = late_write_angle_correction(0, 1, 1, True)
        self.assertAlmostEqual(correction, math.radians(1) * (1 - 1/120))
        self.assertEqual(late_write_angle_correction(0, 1, 1, False), 0)

    def test_rotation_fades_use_global_collection_age_and_hold_after_shutdown(self):
        fades = basic_rotation_fades({'operator end fadeout': 3.})
        self.assertAlmostEqual(rotation_elapsed(fades, 0., 0., 6.), 1.5)
        self.assertAlmostEqual(rotation_elapsed(fades, 1., 0., 6.), 2 / 3)
        self.assertEqual(rotation_elapsed(fades, 3., 0., 6.), 0.)
        self.assertAlmostEqual(late_write_angle_correction(
            0, 90, 4., True, step=.5, fades=fades, creation_time=1.), math.pi * .1875)

    def test_rotation_strength_respects_instant_fade_and_source_shortcut(self):
        fades = basic_rotation_fades({'operator start fadeout': 2., 'operator end fadeout': 2.})
        self.assertEqual(rotation_elapsed(fades, 0., 0., 4.), 2.)
        shortcut = basic_rotation_fades({'operator end fadein': 2.})
        self.assertEqual(rotation_elapsed(shortcut, 0., 0., 4.), 4.)
        with self.assertRaisesRegex(ValueError, 'unsupported shared'):
            basic_rotation_fades({'operator time scale max': 2.})

    def test_periodic_rotation_integrates_normalized_phase_across_wraps(self):
        from particle_chronological_emission import strength

        parameters = {'operator start fadein': .25, 'operator end fadein': .5,
                      'operator start fadeout': .75, 'operator end fadeout': 1.,
                      'operator fade oscillate': 2.}
        fades = basic_rotation_fades(parameters)
        self.assertAlmostEqual(strength(parameters, .75), .5)
        self.assertAlmostEqual(strength(parameters, 2.75), .5)
        self.assertEqual(strength(parameters, 2.), 0.)
        self.assertAlmostEqual(rotation_elapsed(fades, .75, 0., 4.), 2.)
        outside_cycle = basic_rotation_fades({'operator start fadeout': 5.,
                                             'operator end fadeout': 15., 'operator fade oscillate': 1.})
        self.assertAlmostEqual(rotation_elapsed(outside_cycle, .8, 0., 9.), 9.)

    def test_unsupported_fields_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Only creation-time'):
            remap_speed({'input field': 7, 'output field': 5}, 0, 0)
        with self.assertRaises(ValueError):
            late_write_angle_correction(0, 1, -1, True)


if __name__ == '__main__':
    unittest.main()
