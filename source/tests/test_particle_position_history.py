import unittest

from particle_position_history import Positions


class TrailHistoryTests(unittest.TestCase):
    def test_clamped_and_fractional_lookback_does_not_mutate_history(self):
        history = Positions(0., (0, 0, 0))
        history.append(.1, (2, 4, 6))
        history.append(.2, (4, 0, 2))
        self.assertEqual(history.at(-1), (0, 0, 0))
        self.assertEqual(history.at(1), (4, 0, 2))
        self.assertEqual(history.at(.05), (1, 2, 3))
        self.assertEqual(history.at(.15), (3, 2.0000000000000004, 4))
        self.assertEqual(history.times, [0., .1, .2])

    def test_repeated_tick_replaces_final_position_and_rewind_fails(self):
        history = Positions(0., (0, 0, 0))
        history.append(.1, (1, 2, 3))
        history.append(.1, (4, 5, 6))
        self.assertEqual(history.at(.1), (4, 5, 6))
        self.assertEqual(len(history.times), 2)
        with self.assertRaises(ValueError):
            history.append(.05, (0, 0, 0))
