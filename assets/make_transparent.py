#!/usr/bin/env python3
"""Make glowing logos transparent: exterior black -> alpha by luminance (keeps glow), interior stays opaque."""
import sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi

def process(src, dst, thr=40, band=14):
    im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    mx = im.max(axis=2)
    dark = mx < thr
    lab, n = ndi.label(dark)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    ext = np.isin(lab, list(border))
    ext = ndi.binary_dilation(ext, iterations=band) & ~ndi.binary_erosion(~ext, iterations=0)
    # don't let the dilation swallow the opaque bright ring: only alter pixels in ext
    alpha = np.where(ext, np.clip(mx / 255.0 * 1.15, 0, 1), 1.0)
    # unpremultiply colour where alpha < 1
    a = np.maximum(alpha, 1e-3)[..., None]
    rgb = np.where((alpha < 1)[..., None], np.clip(im / (a * 255.0) * 255.0 * 1.0, 0, 255), im)
    # keep colour scale sane: im/(alpha) can exceed; clip handled
    out = np.dstack([rgb, alpha * 255]).astype(np.uint8)
    Image.fromarray(out, "RGBA").save(dst)

if __name__ == "__main__":
    process(sys.argv[1], sys.argv[2])
