"""Tests for the threshold sensitivity module."""

import numpy as np

from app.core.sensitivity import run_rotation_sensitivity, run_threshold_sensitivity


def test_threshold_sensitivity_checkerboard():
    """Run threshold sensitivity on a synthetic checkerboard pattern."""
    # Create a 64x64 checkerboard grayscale image
    gray = np.zeros((64, 64), dtype=np.uint8)
    for i in range(64):
        for j in range(64):
            if (i // 8 + j // 8) % 2 == 0:
                gray[i, j] = 200
            else:
                gray[i, j] = 50

    result = run_threshold_sensitivity(
        grayscale_image=gray,
        computed_threshold=128,
        base_box_sizes=[4, 8, 16],
    )

    assert result is not None
    assert "thresholds_tested" in result
    assert "dimensions" in result
    assert "std_deviation" in result
    assert "is_stable" in result
    assert isinstance(result["is_stable"], bool)
    assert len(result["thresholds_tested"]) == 3
    assert len(result["dimensions"]) == 3


def test_threshold_sensitivity_none_for_adaptive():
    """If computed_threshold is None (adaptive mode), should return None."""
    gray = np.zeros((64, 64), dtype=np.uint8)
    result = run_threshold_sensitivity(
        grayscale_image=gray,
        computed_threshold=None,
        base_box_sizes=[4, 8, 16],
    )
    assert result is None


def test_threshold_sensitivity_respects_invert():
    """Inverting a mostly-dark image should yield valid sensitivity dimensions on the flipped mask."""
    gray = np.full((64, 64), 20, dtype=np.uint8)
    for i in range(0, 64, 8):
        gray[i : i + 2, :] = 220
    normal = run_threshold_sensitivity(gray, 120, [4, 8, 16], invert=False)
    inverted = run_threshold_sensitivity(gray, 120, [4, 8, 16], invert=True)
    assert normal is not None and inverted is not None
    assert normal["dimensions"] != inverted["dimensions"]


def test_rotation_sensitivity_checkerboard():
    """Rotation sensitivity evaluates all 5 default angles (single-origin, D1-independent)."""
    binary = np.zeros((128, 128), dtype=np.uint8)
    for i in range(128):
        for j in range(128):
            if (i // 8 + j // 8) % 2 == 0:
                binary[i, j] = 255
    result = run_rotation_sensitivity(binary, [4, 8, 16, 32])
    assert result["angles_tested"] == [0.0, 15.0, 30.0, 45.0, 90.0]
    assert len(result["dimensions"]) == 5
    assert all(d is not None for d in result["dimensions"])
    assert result["std_deviation"] is not None
    assert isinstance(result["is_stable"], bool)
