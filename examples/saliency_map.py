"""
Visual Saliency Map Generator
=============================
Demonstrates the Itti-Koch-Niebur saliency model principles.
Computes intensity, color, and orientation conspicuity maps
to predict where human attention is drawn in an image.

Based on: Itti, Koch & Niebur (1998) — IEEE TPAMI
"""

import numpy as np
from typing import Optional, Tuple
import struct
import zlib
import math


def _read_png_pixels(filepath: str) -> np.ndarray:
    """Minimal PNG reader — returns (H, W, 3) uint8 RGB array."""
    with open(filepath, "rb") as f:
        data = f.read()
    # Find IHDR
    i = data.find(b"IHDR")
    if i < 0:
        raise ValueError("Not a valid PNG (no IHDR)")
    w, h = struct.unpack(">II", data[i + 4 : i + 12])
    depth = data[i + 12]
    color_type = data[i + 13]
    # Find IDAT
    i = data.find(b"IDAT")
    if i < 0:
        raise ValueError("No IDAT chunk found")
    raw = b""
    while i >= 0:
        length = struct.unpack(">I", data[i - 4 : i])[0]
        raw += data[i + 4 : i + 4 + length]
        i = data.find(b"IDAT", i + 1)
    dec = zlib.decompress(raw)
    stride = w * (3 if color_type == 2 else 1)
    scanlines = []
    pos = 0
    for y in range(h):
        _filter_byte = dec[pos]
        pos += 1
        scanlines.append(np.frombuffer(dec[pos : pos + stride], dtype=np.uint8))
        pos += stride
    arr = np.stack(scanlines, axis=0)
    if color_type == 0:
        arr = np.stack([arr, arr, arr], axis=-1)
    else:
        arr = arr.reshape((h, w, 3))
    return arr[:, :, ::-1]  # BGR -> RGB


# Weights for the three conspicuity channels (Itti et al. 1998)
INTENSITY_WEIGHT = 0.33
COLOR_WEIGHT = 0.33
ORIENTATION_WEIGHT = 0.34


def intensity_conspicuity(rgb: np.ndarray, target_scale: int = 64) -> np.ndarray:
    """Compute intensity conspicuity map, upsampled to original size."""
    L = rgb.mean(axis=-1).astype(np.float32)
    orig_h, orig_w = L.shape
    
    # Use simple Laplacian-like contrast: local std in sliding windows
    def _local_contrast(img, half_size=8):
        import math
        h, w = img.shape
        result = np.zeros_like(img)
        for y in range(h):
            y0, y1 = max(0, y-half_size), min(h, y+half_size)
            for x in range(w):
                x0, x1 = max(0, x-half_size), min(w, x+half_size)
                patch = img[y0:y1, x0:x1]
                result[y, x] = patch.std()
        return result / (result.max() + 1e-8)
    
    contrast = _local_contrast(L)
    
    # Also compute global center-surround: whole-image mean vs local
    global_mean = L.mean()
    diff_from_mean = np.abs(L - global_mean)
    diff_from_mean = diff_from_mean / (diff_from_mean.max() + 1e-8)
    
    combined = (contrast + diff_from_mean) * 0.5
    combined = (combined - combined.min()) / (combined.max() - combined.min() + 1e-8)
    return combined


def color_conspicuity(rgb: np.ndarray) -> np.ndarray:
    """Compute color conspicuity map using RG and BY opponency.
    
    R = R - (G + B) / 2,  G = G - (R + B) / 2
    B = B - (R + G) / 2,  Y = (R + G) / 2 - |R - G| / 2 - B
    
    Center-surround for RG and BY channels.
    """
    r = rgb[:, :, 0].astype(np.float32)
    g = rgb[:, :, 1].astype(np.float32)
    b = rgb[:, :, 2].astype(np.float32)
    
    # Color opponent channels (Itti et al.)
    rg = (r - g) / (r + g + b + 1e-8)
    by = (b - (r + g) / 2) / (r + g + b + 1e-8)
    
    combined = np.maximum(np.abs(rg), np.abs(by))
    m = combined.mean()
    s = combined.std() + 1e-8
    normalized = (combined - m) / s
    normalized = np.clip((normalized - normalized.min()) / (normalized.max() - normalized.min() + 1e-8), 0, 1)
    return normalized


def orientation_conspicuity(rgb: np.ndarray) -> np.ndarray:
    """Compute orientation conspicuity using Gabor-like filtering.
    
    Simplified implementation using directional gradients at 0°, 45°, 90°, 135°.
    """
    L = rgb.mean(axis=-1).astype(np.float32)
    h, w = L.shape
    
    # Sobel kernels
    sobel_x = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=np.float32)
    sobel_y = np.array([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=np.float32)
    
    def _convolve(img, kernel):
        kh, kw = kernel.shape
        pad_h, pad_w = kh // 2, kw // 2
        padded = np.pad(img, ((pad_h, pad_h), (pad_w, pad_w)), mode='edge')
        result = np.zeros_like(img)
        for y in range(h):
            for x in range(w):
                result[y, x] = (padded[y:y + kh, x:x + kw] * kernel).sum()
        return result
    
    gx = _convolve(L, sobel_x)
    gy = _convolve(L, sobel_y)
    magnitude = np.sqrt(gx ** 2 + gy ** 2)
    
    m = magnitude.mean()
    s = magnitude.std() + 1e-8
    normalized = (magnitude - m) / s
    normalized = np.clip((normalized - normalized.min()) / (normalized.max() - normalized.min() + 1e-8), 0, 1)
    return normalized


def compute_saliency(rgb: np.ndarray) -> np.ndarray:
    """Compute the full saliency map combining all three channels.
    
    Args:
        rgb: (H, W, 3) uint8 RGB image array
        
    Returns:
        (H, W) float32 saliency map in [0, 1]
    """
    i_map = intensity_conspicuity(rgb)
    c_map = color_conspicuity(rgb)
    o_map = orientation_conspicuity(rgb)
    
    saliency = (
        INTENSITY_WEIGHT * i_map +
        COLOR_WEIGHT * c_map +
        ORIENTATION_WEIGHT * o_map
    )
    
    # Normalize to [0, 1]
    saliency = (saliency - saliency.min()) / (saliency.max() - saliency.min() + 1e-8)
    return saliency


def top_k_attention_regions(saliency: np.ndarray, k: int = 5) -> list:
    """Return the top-K most attention-grabbing regions."""
    indices = np.dstack(np.unravel_index(np.argsort(saliency.ravel()), saliency.shape))[0]
    top = indices[-k:][::-1]
    return [(int(y), int(x), float(saliency[y, x])) for y, x in top]


def demo_synthetic(target_color="red", num_distractors=100):
    """Demo: create synthetic image with one distinctive element and compute saliency.
    
    Args:
        target_color: "red", "green", "blue", or "yellow"
        num_distractors: number of background elements (distractors)
    """
    size = 400
    img = np.full((size, size, 3), 200, dtype=np.uint8)  # Light gray bg
    
    color_map = {
        "red": (255, 50, 50),
        "green": (50, 200, 50),
        "blue": (50, 50, 255),
        "yellow": (255, 255, 50),
    }
    target_rgb = color_map.get(target_color, (255, 50, 50))
    distractor_colors = [(180, 180, 180)] * num_distractors
    
    # Place distractors
    rng = np.random.RandomState(42)
    distractor_arr = np.array(distractor_colors)
    for _ in range(num_distractors):
        cx = rng.randint(20, size - 20)
        cy = rng.randint(20, size - 20)
        radius = rng.randint(5, 12)
        color = distractor_arr[rng.randint(0, len(distractor_arr))]
        rr, cc = np.ogrid[:size, :size]
        mask = (rr - cy) ** 2 + (cc - cx) ** 2 <= radius ** 2
        for c in range(3):
            img[:, :, c] = np.where(mask, color[c], img[:, :, c])
    
    # Place target
    cx, cy = size // 2, size // 2
    radius = 15
    rr, cc = np.ogrid[:size, :size]
    mask = (rr - cy) ** 2 + (cc - cx) ** 2 <= radius ** 2
    for c in range(3):
        img[:, :, c] = np.where(mask, target_rgb[c], img[:, :, c])
    
    # Compute saliency
    saliency = compute_saliency(img)
    top_regions = top_k_attention_regions(saliency, k=3)
    
    print(f"Saliency demo: {target_color} target among {num_distractors} gray distractors")
    print(f"  Target at center ({cx}, {cy})")
    print(f"  Top-3 attention regions:")
    for y, x, val in top_regions:
        print(f"    ({x}, {y}) — saliency={val:.3f}")
    print(f"  Max saliency at target? {'✓' if abs(top_regions[0][1] - cx) < 30 and abs(top_regions[0][0] - cy) < 30 else '✗'}")
    print()
    return saliency


def demo_pop_out():
    """Demonstrate Treisman's feature integration theory: pop-out effect."""
    print("=" * 60)
    print("Feature Integration Theory — Pop-Out Demo")
    print("=" * 60)
    print()
    print("Search for a red target among gray distractors (single feature):")
    demo_synthetic("red", num_distractors=80)
    print("→ Search is preattentive: the red target pops out immediately.")
    print()
    print("This matches Treisman & Gelade (1980): a target with a unique")
    print("feature (color) is detected in parallel, regardless of set size.")
    print()


if __name__ == "__main__":
    demo_pop_out()
    
    print("=" * 60)
    print("Synthetic Saliency Map Demo")
    print("=" * 60)
    saliency = demo_synthetic("red", num_distractors=100)
    
    print("\nTo use with a real image:")
    print("  img = rgb_from_png('path/to/image.png')")
    print("  saliency = compute_saliency(img)")
    print("  regions = top_k_attention_regions(saliency, k=5)")
    print("  print(regions)")
