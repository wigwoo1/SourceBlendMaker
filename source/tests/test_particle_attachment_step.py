import math
import unittest
from unittest.mock import patch

from particle_attachment_step import FadingTranslationStep, attachment, powered_unit, settings
from particle_chronological import Graph
from test_particle_chronological_startup import definition, sample


def params(**extra):
    return {'start_fadeout_min': .25, 'start_fadeout_max': .25,
            'end_fadeout_min': .75, 'end_fadeout_max': .75, **extra}


def particle(age=.5, lifetime=1.):
    return {'creation': .5-age, 'lifetime': lifetime,
            'current': (10., 2., 1.), 'previous': (8., 3., 1.)}


class AttachmentStepTests(unittest.TestCase):
    def lock(self, **extra):
        lock = FadingTranslationStep(params(**extra), 7, .5)
        lock.previous_control = (2., 1., 1.)
        return lock

    def test_remaining_attachment_updates_both_buffers(self):
        lock = self.lock()
        p = particle()
        lock.apply([p], (10., 5., 3.), .5, .125)
        self.assertEqual(p['current'], (14., 4., 2.))
        self.assertEqual(p['previous'], (12., 5., 2.))
        self.assertEqual(lock.random_draws, 8)

    def test_newborn_only_receives_motion_since_creation(self):
        lock = self.lock()
        p = particle(age=.03125)
        lock.apply([p], (10., 5., 3.), .5, .125)
        self.assertEqual(p['current'], (12., 3., 1.5))

    def test_received_motion_stays_after_detachment(self):
        lock = self.lock()
        p = particle()
        lock.apply([p], (10., 5., 3.), .5, .125)
        previous = dict(p)
        lock.apply([p], (20., 10., 10.), .875, .125)
        self.assertEqual(p, previous)

    def test_jump_threshold_zero_disables_jump_bypass(self):
        for threshold, expected in ((0., 0.), (4., 8.), (8., 0.)):
            with self.subTest(threshold=threshold):
                lock = self.lock(**{'instant jump threshold': threshold})
                p = particle(age=1.)
                lock.apply([p], (10., 1., 1.), .5, .125)
                self.assertEqual(p['current'][0], 10.+expected)

    def test_maximum_step_bypasses_fading(self):
        lock = self.lock()
        p = particle(age=1.)
        lock.apply([p], (10., 1., 1.), .5, .5)
        self.assertEqual(p['current'][0], 18.)

    def test_zero_sentinel_initializes_control_without_moving_particles(self):
        lock = FadingTranslationStep(params(), 1, .5)
        p = particle(age=.1)
        lock.apply([p], (10., 2., 1.), .5, .125)
        self.assertEqual(p['current'], (10., 2., 1.))
        self.assertEqual(lock.random_draws, 8)
        lock.apply([p], (0., 0., 0.), .625, .125)
        saved = dict(p)
        lock.apply([p], (20., 0., 0.), .75, .125)
        self.assertEqual(p, saved)

    def test_fresh_thresholds_and_four_lane_draw_schedule(self):
        lock = self.lock(**{'start_fadeout_min': .25, 'start_fadeout_max': .5,
                            'end_fadeout_min': .5, 'end_fadeout_max': 1.})
        draws = iter([0.]*8+[1.]*8)
        lock.rng.random = lambda: next(draws)
        p = particle()
        lock.apply([p], (6., 1., 1.), .5, .125)  # At first sampled end=.5: detached.
        self.assertEqual(p['current'][0], 10.)
        lock.apply([p], (10., 1., 1.), .625, .125)  # New end=1, start=.5.
        self.assertEqual(p['current'][0], 13.)
        self.assertEqual(lock.random_draws, 16)
        lock = self.lock()
        lock.apply([particle() for _ in range(5)], (2., 1., 1.), .5, .125)
        self.assertEqual(lock.random_draws, 16)  # Draws persist even with zero control motion.

    def test_zero_lifetime_and_coincident_fade_boundaries(self):
        self.assertEqual(attachment(.5, 0., .25, .75), 0.)
        self.assertEqual(attachment(0., 0., .25, .75), 0.)
        self.assertEqual(attachment(.5, 0., .25, .75, True), 1.)
        for age, expected in ((.25, 1.), (.5, 0.), (.75, 0.)):
            self.assertEqual(attachment(age, 1., .5, .5), expected)

    def test_quarter_exponents_include_zero_and_native_quantization(self):
        self.assertEqual(powered_unit(.25, 0), 1.)
        self.assertEqual(powered_unit(.25, 2), .5)
        self.assertEqual(powered_unit(.25, 4), .25)
        self.assertEqual(powered_unit(.25, 8), .0625)
        self.assertEqual(settings(params(start_fadeout_exponent=.49))['start_quarter'], 1)

    def test_unverified_rotation_distance_and_ranges_remain_rejected(self):
        for extra in ({'lock rotation': True}, {'distance fade range': 4.},
                      {'start_fadeout_max': .8}, {'end_fadeout_exponent': -1.},
                      {'control_point_number': True}, {'instant jump threshold': math.inf}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.lock(**extra)


class AttachmentGraphOptionTests(unittest.TestCase):
    @patch('particle_chronological.sample', side_effect=sample)
    def test_option_is_required_and_control_point_retained(self, _):
        d = definition(initial=1, emit=False)
        d['modules']['operators'] = [{'function': 'Movement Lock to Control Point',
                                      'parameters': params(control_point_number=2)}]
        points = {0: (0., 0., 0.), 2: (1., 2., 3.)}
        with self.assertRaisesRegex(ValueError, 'Partial control-point locks'):
            Graph({'definitions': [d]}, points)
        graph = Graph({'definitions': [d]}, points, allow_partial_lock=True)
        self.assertIn(2, graph.lock_control_points)
        graph.advance_to(.03, lambda t: ({**points, 2: (1.+t, 2., 3.)}, None))
        self.assertTrue(graph.collections[0].attachment_fades)
        self.assertEqual(graph.collections[0].translation_lock.random_draws, 16)

    @patch('particle_chronological.sample', side_effect=sample)
    def test_extra_output_samples_do_not_change_randomness_or_motion(self, _):
        d = definition(initial=1, emit=False)
        d['modules']['operators'] = [{'function': 'Movement Lock to Control Point',
            'parameters': params(start_fadeout_max=.5, end_fadeout_max=1.)}]
        graphs = [Graph({'definitions': [d]}, (1., 0., 0.), allow_partial_lock=True) for _ in range(2)]
        control = lambda time: ((1.+time*10., 0., 0.), None)
        graphs[0].advance_to(.9, control)
        for time in (0., .012, .033, .25, .501, .9):
            graphs[1].advance_to(time, control)
        self.assertEqual(graphs[0].collections[0].particles, graphs[1].collections[0].particles)
        self.assertEqual(graphs[0].collections[0].translation_lock.random_draws,
                         graphs[1].collections[0].translation_lock.random_draws)


if __name__ == '__main__':
    unittest.main()
