from datetime import datetime, timedelta
import unittest

from scripts.repeat_model import CUTOFFS, HORIZON, snapshot


class RepeatModelContracts(unittest.TestCase):
    def test_labels_are_half_open_and_future_does_not_change_features(self):
        date = datetime(2011, 3, 1)
        previous = (date - timedelta(days=2), date - timedelta(days=1), 100, 2)
        crosses_cutoff = (date - timedelta(seconds=1), date, 200, 3)
        boundary = (date, date, 1000, 10)
        too_late = (date + HORIZON, date + HORIZON, 3000, 5)
        base, labels = snapshot({'A': [previous, crosses_cutoff, too_late], 'B': [boundary]}, date)
        mutated, after = snapshot({'A': [previous, crosses_cutoff, boundary, too_late], 'B': [boundary]}, date)
        self.assertEqual(base, [(1.0, 1, 100, 1, 100, 2.0)])
        self.assertEqual(base, mutated)
        self.assertEqual(labels, [0])
        self.assertEqual(after, [1])

    def test_label_windows_complete_and_disjoint(self):
        train, validation, test = CUTOFFS.values()
        self.assertLessEqual(train + HORIZON, validation)
        self.assertLessEqual(validation + HORIZON, test)
        self.assertLessEqual(test + HORIZON, datetime(2011, 12, 1))
