import numpy as np

from app.core.image_processing import (
    adaptive_threshold,
    apply_denoise,
    apply_gaussian_blur,
    manual_threshold,
    mode_boundary,
    mode_texture,
    otsu_threshold,
    resize_if_needed,
    to_grayscale,
)


def test_to_grayscale():
    bgr_img = np.zeros((10, 10, 3), dtype=np.uint8)
    bgr_img[:, :, 0] = 255 # Blue
    gray_img = to_grayscale(bgr_img)
    assert gray_img.shape == (10, 10)
    assert len(gray_img.shape) == 2

def test_manual_threshold():
    gray_img = np.zeros((20, 20), dtype=np.uint8)
    gray_img[5:15, 5:15] = 120
    gray_img[0:5, 0:5] = 200
    binary, tv = manual_threshold(gray_img, 150)
    assert tv == 150
    assert binary[2, 2] == 0
    assert binary[10, 10] == 255

def test_adaptive_threshold():
    gray_img = np.full((20, 20), 128, dtype=np.uint8)
    binary, tv = adaptive_threshold(gray_img)
    assert tv is None
    assert binary.shape == (20, 20)
    assert binary.dtype == np.uint8

def test_mode_boundary():
    gray_img = np.zeros((30, 30), dtype=np.uint8)
    gray_img[5:25, 5:25] = 255
    edges, tv = mode_boundary(gray_img)
    assert tv is None
    assert edges.shape == (30, 30)
    assert np.any(edges > 0)

def test_mode_texture():
    gray_img = np.zeros((20, 20), dtype=np.uint8)
    gray_img[5:15, 5:15] = 255
    texture, tv = mode_texture(gray_img)
    assert tv is None
    assert texture.shape == (20, 20)
    assert len(np.unique(texture)) <= 2

def test_otsu_threshold():
    gray_img = np.zeros((20, 20), dtype=np.uint8)
    gray_img[5:15, 5:15] = 255
    thresh_val, binary = otsu_threshold(gray_img)
    assert 0 <= thresh_val <= 255
    assert binary[0, 0] == 255
    assert binary[10, 10] == 0

def test_resize_if_needed():
    img = np.zeros((200, 300, 3), dtype=np.uint8)
    resized = resize_if_needed(img, 150)
    assert resized.shape[:2] == (100, 150)
    not_resized = resize_if_needed(img, 500)
    assert not_resized.shape == img.shape


def test_apply_gaussian_blur():
    gray = np.zeros((32, 32), dtype=np.uint8)
    gray[16, 16] = 255
    assert np.array_equal(apply_gaussian_blur(gray, 0), gray)
    blurred = apply_gaussian_blur(gray, 2)
    assert blurred.shape == gray.shape
    assert blurred[16, 16] < 255
    assert blurred[15, 16] > 0


def test_apply_denoise():
    rng = np.random.default_rng(0)
    gray = np.full((32, 32), 128, dtype=np.uint8)
    noisy = np.clip(gray.astype(np.int16) + rng.integers(-15, 16, gray.shape), 0, 255).astype(
        np.uint8
    )
    denoised = apply_denoise(noisy)
    assert denoised.shape == noisy.shape
    assert denoised.dtype == np.uint8
    assert np.std(denoised) <= np.std(noisy)
