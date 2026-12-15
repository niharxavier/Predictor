"""Offline reference task. Future labels are never passed to the predictor."""
import unittest
from datetime import datetime
from statistics import mean


def reference_forecast(evidence):
    """Is the expected decision strictly before the last confirmed deadline?"""
    expected, deadline = evidence["expected"], evidence["deadline"]
    if not expected or not deadline:
        return None
    return float(datetime.fromisoformat(expected) < datetime.fromisoformat(deadline))


def evaluate(predict, cases):
    errors = []
    for evidence, observed in cases:
        p = predict(evidence.copy())
        if p is None:
            continue
        if not 0 <= p <= 1:
            raise ValueError("Invalid probability")
        errors.append((p - observed) ** 2)
    return len(errors) / len(cases), mean(errors) if errors else None


class ForecastTests(unittest.TestCase):
    def setUp(self):
        self.case = dict(expected="2027-01-08T16:00-05:00", deadline="2027-01-08T22:00+00:00")

    def test_boundary_and_time_zone(self):
        self.assertEqual(reference_forecast(self.case), 1)
        self.case["deadline"] = "2027-01-08T21:00+00:00"
        self.assertEqual(reference_forecast(self.case), 0)

    def test_request_is_not_an_extension(self):
        self.case.update(deadline="2027-01-07T22:00Z", requested="2027-01-10T22:00Z")
        self.assertEqual(reference_forecast(self.case), 0)
        self.case["deadline"] = self.case["requested"]
        self.assertEqual(reference_forecast(self.case), 1)

    def test_score_includes_surprises_and_reports_abstentions(self):
        cases = [(self.case, 1), (self.case, 0), (dict(self.case, expected=None), 1)]
        self.assertEqual(evaluate(reference_forecast, cases), (2 / 3, 0.5))
        self.assertEqual(evaluate(lambda _: None, cases), (0, None))
        with self.assertRaises(ValueError):
            evaluate(lambda _: 1.1, cases)
