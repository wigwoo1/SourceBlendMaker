import unittest
from particle_force_history import ForceHistory
from particle_forces import displacement
from particle_random_force_history import history as acceleration_history, timed_strength
from test_particle_forces import force

class ForceHistoryTests(unittest.TestCase):
    def test_small_positive_drag_preserves_reference_exactly(self):
        modules=force([-100,-100,-50],[100,100,100])
        for drag in (1.1e-8,1e-7,1e-6,1e-5,.0001,.001,.00999):
            history=ForceHistory(modules,42,drag)
            for age in (.003,.1,.7,1,5,15,14.99,.1,15.1):
                self.assertEqual(history.query(age),displacement(modules,42,age,drag))
    def test_matches_existing_force_model_and_rewind(self):
        modules=force([-5,-3,-2],[7,4,3])
        for drag in (0,.2,2):
            history=ForceHistory(modules,42,drag)
            for age in (0,.003,.02,.1,.2,.3,1,4,4.003,3.99,.1,4.1):
                expected=displacement(modules,42,age,drag)
                for a,b in zip(history.query(age),expected):self.assertAlmostEqual(a,b,places=10)
            self.assertLessEqual(max(len(h['samples']) for h in history.histories),8)
    def test_module_index_and_disabled_force_keep_seed_stream(self):
        modules=force([1,2,3],[4,5,6])*2
        modules=[{'function':'ignored','parameters':{}},*modules]
        history=ForceHistory(modules,13)
        for a,b in zip(history.query(.731),displacement(modules,13,.731)):self.assertAlmostEqual(a,b,places=12)

    def test_force_strength_uses_collection_time_instead_of_particle_age(self):
        modules = force([6, -4, 2], [6, -4, 2])
        modules[0]['parameters'].update({'operator start fadein': .5, 'operator end fadein': 1.})
        acceleration = acceleration_history(modules, 13)
        self.assertEqual(acceleration(.1, .25), (0., 0., 0.))
        self.assertEqual(acceleration(.1, .75), (3., -2., 1.))
        self.assertEqual(acceleration(.1, 1.25), (6., -4., 2.))

    def test_oscillation_without_an_activation_boundary_keeps_full_strength(self):
        modules = force([6, 0, 0], [6, 0, 0])
        parameters = modules[0]['parameters']
        parameters['operator fade oscillate'] = .2
        self.assertFalse(timed_strength(parameters))
        acceleration = acceleration_history(modules, 13)
        self.assertEqual(acceleration(.25, 4.75), (6., 0., 0.))
        parameters.update({'operator start fadeout': 2., 'operator fade oscillate': -.2})
        with self.assertRaisesRegex(ValueError, 'oscillation'):
            timed_strength(parameters)

    def test_timed_force_cache_matches_uncached_motion_on_rewind(self):
        modules = force([6, 2, 4], [8, 6, 9])
        modules[0]['parameters'].update({'operator start fadeout': 1., 'operator end fadeout': 2.})
        for drag in (0., 1e-5, .3):
            history = ForceHistory(modules, 23, drag, creation_time=.75)
            for age in (.2, .75, 2., .05, 4.):
                expected = displacement(modules, 23, age, drag, creation_time=.75)
                for actual, reference in zip(history.query(age), expected):
                    self.assertAlmostEqual(actual, reference, places=9)
