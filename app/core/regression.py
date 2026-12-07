"""Linear regression and statistical analysis for log-log fractal dimension estimation."""

import math

import numpy as np
from scipy import stats


def linear_regression(
    x: np.ndarray, y: np.ndarray
) -> dict:
    """Perform OLS linear regression using scipy.stats.linregress.

    Returns {slope, intercept, r_squared, standard_error, confidence_interval,
             fitted_values, residuals}.
    """
    result = stats.linregress(x, y)
    slope = result.slope
    intercept = result.intercept
    r_value = result.rvalue
    stderr = result.stderr  # standard error of the slope

    if math.isnan(slope) or math.isinf(slope) or slope < 0.5 or slope > 2.1:
        raise ValueError("Degenerate result: threshold value produces an image with too little variation for reliable box-counting. Try a higher threshold value.")

    r_squared = r_value ** 2
    fitted_values = slope * x + intercept
    residuals = y - fitted_values

    df = len(x) - 2
    if df > 0 and math.isfinite(stderr):
        t_crit = float(stats.t.ppf(0.975, df))
        margin = t_crit * float(stderr)
        standard_error: float | None = float(stderr)
        confidence_interval: list[float] | None = [
            float(slope - margin),
            float(slope + margin),
        ]
    else:
        # With N <= 2 scales (df <= 0), slope SE and t-interval are undefined
        # (SciPy >= 1.18 yields stderr=inf, which is not valid JSON).
        standard_error = None
        confidence_interval = None

    return {
        "slope": float(slope),
        "intercept": float(intercept),
        "r_squared": float(r_squared),
        "standard_error": standard_error,
        "confidence_interval": confidence_interval,
        "fitted_values": fitted_values.tolist(),
        "residuals": residuals.tolist(),
    }


def compute_r_squared(y_actual: np.ndarray, y_predicted: np.ndarray) -> float:
    """Compute the coefficient of determination (R²)."""
    ss_res = np.sum((y_actual - y_predicted)**2)
    ss_tot = np.sum((y_actual - np.mean(y_actual))**2)
    return float(1 - (ss_res / ss_tot)) if ss_tot > 0 else 0.0


def compute_confidence_interval(
    slope: float,
    standard_error: float,
    confidence: float = 0.95,
    df: int | None = None,
) -> tuple[float, float] | None:
    """Compute a confidence interval for the slope (fractal dimension).

    Uses Student's t critical value when *df* (``N - 2``) is provided (returning
    ``None`` for ``df <= 0`` or non-finite *standard_error*), and falls back to
    the asymptotic normal quantile only when *df* is omitted.
    """
    if not math.isfinite(standard_error):
        return None
    alpha_tail = (1.0 + confidence) / 2.0
    if df is not None:
        if df <= 0:
            return None
        crit = float(stats.t.ppf(alpha_tail, df))
    else:
        crit = float(stats.norm.ppf(alpha_tail))
    margin = crit * standard_error
    return (float(slope - margin), float(slope + margin))


def compute_log_values(
    box_sizes: list[int], box_counts: list[int]
) -> tuple[np.ndarray, np.ndarray]:
    """Compute log(1/box_size) and log(box_count) arrays for regression."""
    x = -np.log(box_sizes)
    y = np.log(box_counts)
    return x, y
