"""Tests for dynamic fractal dimension interpretation bands."""

import pytest

from app.core.interpretation import get_fractal_interpretation


@pytest.mark.parametrize(
    "d_value,expected_class",
    [
        (0.63, "Simple / Linear"),
        (1.26, "Low Complexity"),
        (1.50, "Moderate Complexity"),
        (1.72, "High Complexity"),
        (1.93, "Very High Complexity"),
    ],
)
def test_interpretation_bands(d_value: float, expected_class: str) -> None:
    """Each D-value maps to its expected complexity classification."""
    res = get_fractal_interpretation(d_value=d_value, r_squared=0.995)
    assert res["complexity_class"] == expected_class
    assert "low R²" not in res["interpretation"]


def test_low_r_squared_appends_warning_note() -> None:
    """R² below 0.95 appends the low-fit approximation caveat."""
    res = get_fractal_interpretation(d_value=1.65, r_squared=0.91)
    assert res["complexity_class"] == "High Complexity"
    assert "low R²" in res["interpretation"]
