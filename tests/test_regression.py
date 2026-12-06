import numpy as np
from scipy import stats

from app.core.regression import (
    compute_confidence_interval,
    compute_log_values,
    linear_regression,
)


def test_linear_regression():
    # y = 2x + 1
    x = np.array([1, 2, 3, 4, 5])
    y = np.array([3, 5, 7, 9, 11])

    res = linear_regression(x, y)
    assert np.isclose(res["slope"], 2.0)
    assert np.isclose(res["intercept"], 1.0)
    assert np.isclose(res["r_squared"], 1.0)
    assert np.allclose(res["fitted_values"], y)
    assert np.allclose(res["residuals"], 0.0)

def test_compute_log_values():
    box_sizes = [2, 4, 8]
    box_counts = [4, 4, 1]

    x, y = compute_log_values(box_sizes, box_counts)
    assert np.allclose(x, -np.log(box_sizes))
    assert np.allclose(y, np.log(box_counts))


def test_linear_regression_uses_student_t_interval():
    x = -np.log(np.array([4, 8, 16, 32, 64]))
    y = np.log(np.array([120, 45, 18, 7, 3]))

    res = linear_regression(x, y)
    assert res["standard_error"] is not None
    assert res["confidence_interval"] is not None

    df = len(x) - 2
    t_crit = float(stats.t.ppf(0.975, df))
    expected_half = t_crit * res["standard_error"]
    actual_half = (res["confidence_interval"][1] - res["confidence_interval"][0]) / 2.0

    assert np.isclose(actual_half, expected_half)
    assert actual_half > 1.96 * res["standard_error"]


def test_linear_regression_two_points_returns_none_ci():
    x = -np.log(np.array([4, 8]))
    y = np.log(np.array([16, 4]))

    res = linear_regression(x, y)
    assert np.isclose(res["slope"], 2.0)
    assert res["confidence_interval"] is None
    assert res["standard_error"] is None


def test_compute_confidence_interval_student_t_and_guards():
    ci = compute_confidence_interval(1.5, 0.02, confidence=0.95, df=4)
    assert ci is not None
    t_crit = float(stats.t.ppf(0.975, 4))
    assert np.isclose(ci[1] - 1.5, t_crit * 0.02)
    assert compute_confidence_interval(1.5, 0.02, df=0) is None
    assert compute_confidence_interval(1.5, float("inf"), df=4) is None
