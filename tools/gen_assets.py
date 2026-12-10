#!/usr/bin/env python3
"""Generate the full The Three Seals: Light of 742 web-game asset set.

All images and audio are original, deterministic, procedurally generated for this
project.  No third-party art or audio is bundled.  Run with:

    python3 tools/gen_assets.py

Outputs a stable set under assets/ plus assets/manifest.js and CREDITS.md.
Requires Pillow, NumPy and ffmpeg (libvorbis) on PATH.
"""
from __future__ import annotations

import json
import math
import os
import random
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
TMP = Path("/tmp/utm-assets-build")
S = 4  # supersampling for flat art
INK = (27, 26, 23, 255)
PAPER = (232, 220, 196, 255)
PAPER_2 = (214, 196, 166, 255)
GOLD = (201, 164, 92, 255)
GOLD_DARK = (146, 112, 61, 255)
JADE = (63, 95, 69, 255)
INDIGO = (47, 74, 90, 255)
CRIMSON = (140, 47, 36, 255)
ASH = (107, 98, 87, 255)
SKY = (40, 48, 52, 255)


def load_data():
    script = r"""
const fs = require('fs');
const vm = require('vm');
const ctx = { window: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('js/data.js', 'utf8'), ctx);
process.stdout.write(JSON.stringify(ctx.window.TM_DATA));
"""
    out = subprocess.check_output(["node", "-e", script], cwd=ROOT)
    return json.loads(out)


def font(size: int, bold: bool = False) -> ImageFont.Font:
    name = "DejaVuSerif-Bold.ttf" if bold else "DejaVuSerif.ttf"
    path = Path("/usr/share/fonts/truetype/dejavu") / name
    if path.exists():
        return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()


def save(img: Image.Image, path: Path, optimize: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "PNG", optimize=optimize)


def rgba_noise(size, seed, alpha=18):
    rnd = np.random.default_rng(seed)
    arr = rnd.integers(0, 256, size=(size[1], size[0], 4), dtype=np.uint8)
    arr[..., 3] = rnd.integers(0, alpha + 1, size=(size[1], size[0]), dtype=np.uint8)
    return Image.fromarray(arr, "RGBA")


def paper_texture(w, h, seed=1, base=(226, 212, 186), dark=(190, 172, 142)):
    rnd = np.random.default_rng(seed)
    top = np.array(base, dtype=np.float32)
    bottom = np.array(dark, dtype=np.float32)
    y = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    arr = np.empty((h, w, 3), dtype=np.float32)
    arr[:] = top[None, None, :] * (1 - y) + bottom[None, None, :] * y
    # subtle vertical/horizontal variation
    arr += (rnd.random((h, w, 3), dtype=np.float32) - 0.5) * 10
    # fibers
    fiber = np.zeros((h, w), dtype=np.float32)
    for _ in range(180):
        x0 = int(rnd.integers(0, w))
        y0 = int(rnd.integers(0, h))
        ln = int(rnd.integers(8, 80))
        ang = rnd.choice([-0.35, 0.0, 0.35])
        for i in range(ln):
            xx = int(x0 + math.cos(ang) * i)
            yy = int(y0 + math.sin(ang) * i)
            if 0 <= xx < w and 0 <= yy < h:
                fiber[yy, xx] += 1
    arr[..., 0] += np.clip(fiber * 1.2, 0, 18)
    arr[..., 1] += np.clip(fiber * 0.8, 0, 14)
    arr[..., 2] += np.clip(fiber * 0.4, 0, 8)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def vignette(img, strength=0.35):
    w, h = img.size
    yy, xx = np.ogrid[:h, :w]
    cx, cy = w / 2, h / 2
    dist = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    mask = np.clip(1 - strength * np.maximum(0, dist - 0.45) * 1.8, 0, 1)[..., None]
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) * mask
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def icon_base(size, bg=INK, border=GOLD, ring=True):
    S = 4
    img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # dark tile
    d.rounded_rectangle([0, 0, size * S - 1, size * S - 1], radius=int(28 * S), fill=bg)
    if ring:
        d.ellipse([int(10 * S), int(10 * S), size * S - int(10 * S), size * S - int(10 * S)],
                  outline=border, width=int(4 * S))
        d.ellipse([int(22 * S), int(22 * S), size * S - int(22 * S), size * S - int(22 * S)],
                  outline=(255, 255, 255, 28), width=int(1 * S))
    return img, d, S


def finish(img, size, path, code=None, code_size=22):
    img = img.resize((size, size), Image.Resampling.LANCZOS)
    if code:
        d = ImageDraw.Draw(img)
        f = font(code_size, True)
        bbox = d.textbbox((0, 0), code, font=f)
        tw = bbox[2] - bbox[0]
        d.text(((size - tw) / 2 - bbox[0], size - code_size - 10), code, font=f, fill=GOLD)
    save(img, path)


def draw_sect_motif(d, size, idx, palette):
    """Draw a readable emblem in a 1024-ish coordinate box (size is supersampled)."""
    c = size / 2
    ink = palette.get("ink", INK)
    gold = palette.get("gold", GOLD)
    paper = palette.get("paper", PAPER)
    w = size * 0.42
    h = size * 0.42
    d.ellipse([size * 0.18, size * 0.18, size * 0.82, size * 0.82], outline=paper, width=int(size * 0.012))
    d.ellipse([size * 0.24, size * 0.24, size * 0.76, size * 0.76], outline=gold, width=int(size * 0.006))
    # generic ring of small marks
    for i in range(12):
        a = 2 * math.pi * i / 12 - math.pi / 2
        x = c + math.cos(a) * size * 0.34
        y = c + math.sin(a) * size * 0.34
        d.ellipse([x - size * 0.008, y - size * 0.008, x + size * 0.008, y + size * 0.008], fill=gold)

    if idx == 0:      # sword
        d.line([c - w * 0.55, c + h * 0.55, c + w * 0.55, c - h * 0.55], fill=gold, width=int(size * 0.055))
        d.line([c - w * 0.32, c + h * 0.32, c + w * 0.32, c - h * 0.32], fill=paper, width=int(size * 0.018))
        d.polygon([(c - w * 0.5, c + h * 0.52), (c + w * 0.5, c - h * 0.52), (c + w * 0.36, c - h * 0.42), (c - w * 0.34, c + h * 0.42)], fill=ink, outline=gold)
        d.rectangle([c - w * 0.18, c + h * 0.12, c + w * 0.18, c + h * 0.34], fill=CRIMSON)
    elif idx == 1:    # leaf
        d.arc([c - w, c - h * 0.6, c + w, c + h * 0.8], 200, 340, fill=gold, width=int(size * 0.035))
        for s in (-1, 1):
            d.pieslice([c - w * 0.55, c - h * 0.25 + s * h * 0.18, c + w * 0.55, c + h * 0.75 + s * h * 0.18], 30, 150 if s > 0 else 210, fill=paper, outline=gold)
        d.line([c, c - h * 0.65, c, c + h * 0.72], fill=ink, width=int(size * 0.025))
    elif idx == 2:    # crane
        d.arc([c - w, c - h * 0.2, c + w * 0.9, c + h * 1.1], 200, 340, fill=gold, width=int(size * 0.035))
        d.ellipse([c + w * 0.28, c - h * 0.72, c + w * 0.72, c - h * 0.28], fill=paper, outline=ink)
        d.polygon([(c + w * 0.62, c - h * 0.55), (c + w * 1.05, c - h * 0.72), (c + w * 0.6, c - h * 0.38)], fill=CRIMSON)
        d.line([c - w * 0.7, c + h * 0.65, c - w * 0.1, c + h * 0.1], fill=ink, width=int(size * 0.025))
        d.line([c - w * 0.55, c + h * 0.82, c - w * 0.2, c + h * 0.82], fill=ink, width=int(size * 0.018))
    elif idx == 3:    # tiger head
        d.ellipse([c - w, c - h * 0.55, c + w, c + h * 0.75], fill=paper, outline=ink, width=int(size * 0.018))
        for sx in (-1, 1):
            d.polygon([(c + sx * w * 0.55, c - h * 0.45), (c + sx * w * 0.85, c - h * 0.95), (c + sx * w * 0.95, c - h * 0.4)], fill=paper, outline=ink)
        d.line([c - w * 0.7, c - h * 0.1, c - w * 0.25, c - h * 0.05], fill=ink, width=int(size * 0.012))
        d.line([c + w * 0.7, c - h * 0.1, c + w * 0.25, c - h * 0.05], fill=ink, width=int(size * 0.012))
        d.ellipse([c - w * 0.28, c - h * 0.12, c - w * 0.02, c + h * 0.12], fill=ink)
        d.ellipse([c + w * 0.02, c - h * 0.12, c + w * 0.28, c + h * 0.12], fill=ink)
        d.arc([c - w * 0.25, c + h * 0.08, c + w * 0.25, c + h * 0.42], 20, 160, fill=ink, width=int(size * 0.018))
    elif idx == 4:    # bell
        d.pieslice([c - w * 0.62, c - h * 0.55, c + w * 0.62, c + h * 0.72], 180, 360, fill=paper, outline=gold)
        d.rectangle([c - w * 0.72, c + h * 0.12, c + w * 0.72, c + h * 0.3], fill=gold)
        d.ellipse([c - w * 0.12, c + h * 0.52, c + w * 0.12, c + h * 0.92], fill=CRIMSON)
        d.rectangle([c - w * 0.8, c - h * 0.68, c + w * 0.8, c - h * 0.55], fill=gold)
    elif idx == 5:    # wave
        for k, off in enumerate([-0.28, 0.0, 0.28]):
            d.arc([c - w, c - h * 0.5 + off * h, c + w, c + h * 0.9 + off * h], 200, 340, fill=[gold, paper, ASH][k], width=int(size * 0.045))
        d.rectangle([c - w * 0.7, c + h * 0.62, c + w * 0.7, c + h * 0.72], fill=ink)
    elif idx == 6:    # mountain
        d.polygon([(c - w, c + h * 0.7), (c - w * 0.1, c - h * 0.7), (c + w * 0.35, c + h * 0.1), (c + w, c + h * 0.7)], fill=paper, outline=ink)
        d.polygon([(c - w * 0.1, c - h * 0.7), (c + w * 0.1, c - h * 0.2), (c - w * 0.35, c + h * 0.1)], fill=CRIMSON, outline=gold)
        d.ellipse([c + w * 0.35, c - h * 0.9, c + w * 0.75, c - h * 0.5], fill=GOLD)
    elif idx == 7:    # flame
        d.pieslice([c - w * 0.55, c - h * 0.2, c + w * 0.55, c + h * 1.05], 180, 360, fill=CRIMSON, outline=gold)
        d.pieslice([c - w * 0.3, c + h * 0.08, c + w * 0.3, c + h * 0.82], 180, 360, fill=GOLD)
        d.ellipse([c - w * 0.12, c + h * 0.4, c + w * 0.12, c + h * 0.95], fill=PAPER)
    elif idx == 8:    # book
        d.polygon([(c - w, c - h * 0.45), (c, c - h * 0.15), (c, c + h * 0.75), (c - w, c + h * 0.45)], fill=paper, outline=ink)
        d.polygon([(c + w, c - h * 0.45), (c, c - h * 0.15), (c, c + h * 0.75), (c + w, c + h * 0.45)], fill=(190, 172, 142, 255), outline=ink)
        for k in range(4):
            d.line([c - w * 0.78, c - h * 0.18 + k * h * 0.22, c - w * 0.12, c - h * 0.02 + k * h * 0.22], fill=ink, width=int(size * 0.012))
            d.line([c + w * 0.12, c - h * 0.02 + k * h * 0.22, c + w * 0.78, c - h * 0.18 + k * h * 0.22], fill=ink, width=int(size * 0.012))
    elif idx == 9:    # bridge
        d.arc([c - w, c - h * 0.1, c + w, c + h * 1.1], 180, 360, fill=gold, width=int(size * 0.05))
        for x in (-0.55, 0, 0.55):
            d.rectangle([c + w * x - w * 0.08, c + h * 0.1, c + w * x + w * 0.08, c + h * 0.85], fill=paper, outline=ink)
        d.line([c - w, c - h * 0.15, c + w, c - h * 0.15], fill=CRIMSON, width=int(size * 0.035))
    elif idx == 10:   # scroll
        d.ellipse([c - w, c - h * 0.55, c - w * 0.35, c + h * 0.65], fill=paper, outline=gold)
        d.ellipse([c + w * 0.35, c - h * 0.55, c + w, c + h * 0.65], fill=paper, outline=gold)
        d.rectangle([c - w * 0.35, c - h * 0.35, c + w * 0.35, c + h * 0.45], fill=(214, 196, 166, 255), outline=ink)
        for k in range(3):
            d.line([c - w * 0.25, c - h * 0.15 + k * h * 0.24, c + w * 0.25, c - h * 0.15 + k * h * 0.24], fill=ink, width=int(size * 0.014))
    elif idx == 11:   # moon
        d.ellipse([c - w * 0.55, c - h * 0.7, c + w * 0.55, c + h * 0.5], fill=GOLD)
        d.ellipse([c - w * 0.1, c - h * 0.82, c + w * 0.95, c + h * 0.38], fill=ink)
        for i in range(5):
            a = i * 1.7 + 0.4
            x = c + math.cos(a) * w * 0.95
            y = c + math.sin(a) * h * 0.75
            d.ellipse([x - size * 0.018, y - size * 0.018, x + size * 0.018, y + size * 0.018], fill=paper)
    elif idx == 12:   # cloud
        d.ellipse([c - w * 0.8, c - h * 0.1, c - w * 0.1, c + h * 0.55], fill=paper, outline=ink)
        d.ellipse([c - w * 0.25, c - h * 0.5, c + w * 0.45, c + h * 0.45], fill=paper, outline=ink)
        d.ellipse([c + w * 0.2, c - h * 0.25, c + w * 0.95, c + h * 0.65], fill=paper, outline=ink)
        d.rectangle([c - w * 0.8, c + h * 0.35, c + w * 0.95, c + h * 0.65], fill=paper, outline=ink)
    elif idx == 13:   # serpent
        d.arc([c - w, c - h * 0.4, c + w, c + h * 1.1], 180, 540, fill=gold, width=int(size * 0.05))
        d.ellipse([c + w * 0.55, c - h * 0.9, c + w * 1.05, c - h * 0.55], fill=paper, outline=ink)
        d.line([c + w * 0.95, c - h * 0.72, c + w * 1.25, c - h * 0.8], fill=CRIMSON, width=int(size * 0.025))
        d.line([c - w * 0.8, c + h * 0.7, c - w * 0.2, c + h * 0.35], fill=paper, width=int(size * 0.02))
    elif idx == 14:   # drum
        d.rectangle([c - w * 0.7, c - h * 0.4, c + w * 0.7, c + h * 0.55], fill=paper, outline=ink, width=int(size * 0.02))
        d.rectangle([c - w * 0.82, c - h * 0.52, c + w * 0.82, c - h * 0.36], fill=gold)
        d.rectangle([c - w * 0.82, c + h * 0.42, c + w * 0.82, c + h * 0.58], fill=gold)
        for x in (-0.45, 0, 0.45):
            d.ellipse([c + w * x - w * 0.1, c - h * 0.3, c + w * x + w * 0.1, c + h * 0.5], fill=CRIMSON, outline=gold)
    elif idx == 15:   # fan
        d.pieslice([c - w, c - h, c + w, c + h * 1.2], 180, 360, fill=paper, outline=gold)
        for k in range(5):
            a = math.pi + (k / 4) * math.pi
            d.line([c, c + h * 0.2, c + math.cos(a) * w * 1.1, c + math.sin(a) * h * 1.1], fill=ink, width=int(size * 0.012))
        d.ellipse([c - w * 0.18, c - h * 0.18, c + w * 0.18, c + h * 0.22], fill=CRIMSON)
    elif idx == 16:   # tower
        d.rectangle([c - w * 0.45, c - h * 0.75, c + w * 0.45, c + h * 0.8], fill=paper, outline=ink)
        d.rectangle([c - w * 0.3, c - h * 0.45, c + w * 0.3, c + h * 0.8], fill=(214, 196, 166, 255), outline=gold)
        d.polygon([(c - w * 0.65, c - h * 0.75), (c, c - h * 1.25), (c + w * 0.65, c - h * 0.75)], fill=CRIMSON, outline=gold)
        d.rectangle([c - w * 0.55, c + h * 0.55, c + w * 0.55, c + h * 0.75], fill=gold)
    elif idx == 17:   # well
        d.ellipse([c - w * 0.7, c - h * 0.2, c + w * 0.7, c + h * 1.0], fill=paper, outline=ink, width=int(size * 0.025))
        d.ellipse([c - w * 0.45, c + h * 0.02, c + w * 0.45, c + h * 0.82], fill=ink)
        d.arc([c - w * 0.95, c - h * 0.9, c + w * 0.95, c + h * 0.35], 200, 340, fill=gold, width=int(size * 0.045))
        d.line([c - w * 0.9, c - h * 0.62, c + w * 0.9, c - h * 0.62], fill=CRIMSON, width=int(size * 0.03))
    elif idx == 18:   # lantern
        d.rectangle([c - w * 0.45, c - h * 0.45, c + w * 0.45, c + h * 0.55], fill=GOLD, outline=ink)
        d.rectangle([c - w * 0.28, c - h * 0.25, c + w * 0.28, c + h * 0.35], fill=PAPER)
        d.rectangle([c - w * 0.6, c - h * 0.62, c + w * 0.6, c - h * 0.42], fill=paper, outline=ink)
        d.rectangle([c - w * 0.6, c + h * 0.55, c + w * 0.6, c + h * 0.75], fill=paper, outline=ink)
        for a in range(0, 360, 45):
            x = c + math.cos(math.radians(a)) * w * 0.95
            y = c + math.sin(math.radians(a)) * h * 0.95
            d.ellipse([x - size * 0.018, y - size * 0.018, x + size * 0.018, y + size * 0.018], fill=GOLD)
    elif idx == 19:   # plum
        d.line([c - w * 0.8, c + h * 0.8, c - w * 0.1, c - h * 0.3], fill=ink, width=int(size * 0.035))
        d.line([c - w * 0.2, c - h * 0.1, c + w * 0.55, c - h * 0.8], fill=ink, width=int(size * 0.025))
        for x, y, r in [(c - w * 0.6, c + h * 0.3, w * 0.25), (c - w * 0.05, c - h * 0.45, w * 0.22), (c + w * 0.55, c - h * 0.75, w * 0.18)]:
            d.ellipse([x - r, y - r, x + r, y + r], fill=(214, 120, 130, 255), outline=gold)
    elif idx == 20:   # bamboo
        for x in (-0.45, 0.05, 0.5):
            d.line([c + w * x, c + h * 0.8, c + w * (x + 0.05), c - h * 0.8], fill=paper, width=int(size * 0.07))
            for yy in (-0.35, 0.15, 0.65):
                d.line([c + w * (x - 0.1), c + h * yy, c + w * (x + 0.2), c + h * yy], fill=gold, width=int(size * 0.018))
    elif idx == 21:   # phoenix / feathers
        for k in range(3):
            d.arc([c - w + k * w * 0.25, c - h * 0.6 + k * h * 0.18, c + w + k * w * 0.25, c + h * 0.9 + k * h * 0.18], 200, 340, fill=[CRIMSON, GOLD, ASH][k], width=int(size * 0.04))
        d.ellipse([c - w * 0.4, c - h * 0.5, c + w * 0.5, c + h * 0.4], fill=paper, outline=ink)
        d.polygon([(c + w * 0.45, c - h * 0.35), (c + w * 1.05, c - h * 0.7), (c + w * 0.6, c - h * 0.1)], fill=CRIMSON)
    elif idx == 22:   # compass
        for k in range(4):
            a = k * math.pi / 2
            d.line([c, c, c + math.cos(a) * w * 1.1, c + math.sin(a) * h * 1.1], fill=gold, width=int(size * 0.025))
        d.ellipse([c - w * 0.35, c - h * 0.35, c + w * 0.35, c + h * 0.35], fill=paper, outline=ink)
        d.polygon([(c, c - h * 0.55), (c + w * 0.25, c), (c, c + h * 0.55), (c - w * 0.25, c)], fill=CRIMSON)
        d.ellipse([c - size * 0.035, c - size * 0.035, c + size * 0.035, c + size * 0.035], fill=ink)
    else:             # triad / nine knots
        for i, (dx, dy, r) in enumerate([(-0.34, -0.18, 0.22), (0.34, -0.18, 0.22), (0, 0.3, 0.26)]):
            d.ellipse([c + w * dx - w * r, c + h * dy - h * r, c + w * dx + w * r, c + h * dy + h * r], fill=paper, outline=gold, width=int(size * 0.018))
        d.line([c - w * 0.55, c + h * 0.55, c + w * 0.55, c - h * 0.55], fill=CRIMSON, width=int(size * 0.035))
        d.line([c - w * 0.55, c - h * 0.55, c + w * 0.55, c + h * 0.55], fill=ASH, width=int(size * 0.025))


def generate_sects(data):
    for i, s in enumerate(data["sects"]):
        size = 256
        img, d, _ = icon_base(size, bg=(27, 26, 23, 255))
        palette = {"ink": (27, 26, 23, 255), "gold": GOLD, "paper": PAPER}
        # vary the background subtly by faction/type
        if i % 3 == 0:
            d.rectangle([0, 0, size * S - 1, size * S - 1], fill=(31, 35, 30, 255))
        elif i % 3 == 1:
            d.rectangle([0, 0, size * S - 1, size * S - 1], fill=(35, 30, 27, 255))
        else:
            d.rectangle([0, 0, size * S - 1, size * S - 1], fill=(27, 31, 38, 255))
        draw_sect_motif(d, size * S, i, palette)
        finish(img, size, ASSETS / "icons/sects" / f"{s['code']}.png", code=s["code"])


def draw_weapon_motif(d, size, idx):
    c = size / 2
    gold = GOLD
    paper = PAPER
    ink = INK
    if idx == 0:      # straight sword
        d.line([c - size * 0.42, c + size * 0.42, c + size * 0.42, c - size * 0.42], fill=gold, width=int(size * 0.055))
        d.line([c - size * 0.22, c + size * 0.22, c + size * 0.22, c - size * 0.22], fill=paper, width=int(size * 0.018))
        d.rectangle([c - size * 0.16, c - size * 0.12, c + size * 0.16, c + size * 0.18], fill=CRIMSON)
        d.line([c - size * 0.55, c + size * 0.55, c + size * 0.55, c - size * 0.55], fill=ASH, width=int(size * 0.025))
    elif idx == 1:    # spear
        d.line([c + size * 0.45, c - size * 0.5, c - size * 0.45, c + size * 0.5], fill=paper, width=int(size * 0.035))
        d.polygon([(c - size * 0.45, c + size * 0.5), (c - size * 0.7, c + size * 0.62), (c - size * 0.45, c + size * 0.75)], fill=gold)
        d.line([c - size * 0.5, c + size * 0.2, c + size * 0.5, c - size * 0.2], fill=ASH, width=int(size * 0.018))
    elif idx == 2:    # bow
        d.arc([c - size * 0.55, c - size * 0.75, c + size * 0.55, c + size * 0.75], 200, 340, fill=gold, width=int(size * 0.045))
        d.line([c - size * 0.55, c - size * 0.2, c + size * 0.55, c - size * 0.2], fill=paper, width=int(size * 0.012))
        d.line([c - size * 0.55, c + size * 0.2, c + size * 0.55, c + size * 0.2], fill=paper, width=int(size * 0.012))
        d.line([c, c - size * 0.75, c + size * 0.15, c - size * 1.05], fill=CRIMSON, width=int(size * 0.025))
    elif idx == 3:    # staff
        d.line([c - size * 0.15, c + size * 0.65, c + size * 0.15, c - size * 0.75], fill=paper, width=int(size * 0.09))
        d.ellipse([c - size * 0.38, c - size * 0.95, c + size * 0.38, c - size * 0.45], fill=gold, outline=ink)
        for k in range(3):
            d.line([c - size * 0.45, c - size * 0.45 + k * size * 0.25, c + size * 0.45, c - size * 0.45 + k * size * 0.25], fill=ASH, width=int(size * 0.015))
    elif idx == 4:    # halberd
        d.line([c + size * 0.4, c - size * 0.65, c - size * 0.4, c + size * 0.6], fill=paper, width=int(size * 0.04))
        d.polygon([(c - size * 0.4, c + size * 0.6), (c - size * 0.85, c + size * 0.42), (c - size * 0.55, c + size * 0.85)], fill=gold)
        d.rectangle([c - size * 0.15, c - size * 0.2, c + size * 0.15, c + size * 0.3], fill=CRIMSON)
    elif idx == 5:    # sabre
        d.line([c - size * 0.35, c + size * 0.5, c + size * 0.5, c - size * 0.35], fill=gold, width=int(size * 0.06))
        d.line([c - size * 0.15, c + size * 0.3, c + size * 0.3, c - size * 0.15], fill=paper, width=int(size * 0.02))
        d.line([c - size * 0.65, c + size * 0.65, c + size * 0.65, c - size * 0.65], fill=ASH, width=int(size * 0.03))
        d.arc([c - size * 0.4, c - size * 0.4, c + size * 0.4, c + size * 0.4], 200, 340, fill=CRIMSON, width=int(size * 0.025))
    elif idx == 6:    # whip
        d.arc([c - size * 0.7, c - size * 0.7, c + size * 0.7, c + size * 0.7], 200, 340, fill=paper, width=int(size * 0.035))
        d.line([c + size * 0.5, c + size * 0.5, c + size * 0.95, c + size * 0.95], fill=gold, width=int(size * 0.025))
        d.line([c - size * 0.4, c + size * 0.1, c + size * 0.4, c - size * 0.4], fill=ASH, width=int(size * 0.015))
    elif idx == 7:    # fan
        d.pieslice([c - size * 0.65, c - size * 0.8, c + size * 0.65, c + size * 0.8], 180, 360, fill=paper, outline=gold)
        for k in range(5):
            a = math.pi + (k / 4) * math.pi
            d.line([c, c, c + math.cos(a) * size * 0.95, c + math.sin(a) * size * 0.95], fill=ink, width=int(size * 0.015))
        d.ellipse([c - size * 0.2, c - size * 0.2, c + size * 0.2, c + size * 0.2], fill=CRIMSON)
    elif idx == 8:    # shield
        d.pieslice([c - size * 0.55, c - size * 0.7, c + size * 0.55, c + size * 0.8], 180, 360, fill=paper, outline=gold, width=int(size * 0.03))
        d.rectangle([c - size * 0.55, c - size * 0.15, c + size * 0.55, c + size * 0.2], fill=gold)
        d.line([c, c - size * 0.55, c, c + size * 0.65], fill=CRIMSON, width=int(size * 0.035))
    elif idx == 9:    # axe
        d.line([c - size * 0.35, c + size * 0.55, c + size * 0.45, c - size * 0.45], fill=paper, width=int(size * 0.07))
        d.polygon([(c + size * 0.35, c - size * 0.55), (c + size * 0.95, c - size * 0.8), (c + size * 0.75, c - size * 0.15)], fill=gold, outline=ink)
        d.rectangle([c - size * 0.2, c - size * 0.1, c + size * 0.2, c + size * 0.25], fill=CRIMSON)
    elif idx == 10:   # mace
        d.rectangle([c - size * 0.12, c - size * 0.2, c + size * 0.12, c + size * 0.75], fill=paper, width=int(size * 0.08))
        d.ellipse([c - size * 0.55, c - size * 0.95, c + size * 0.55, c - size * 0.15], fill=gold, outline=ink)
        d.line([c - size * 0.35, c - size * 0.55, c + size * 0.35, c - size * 0.55], fill=paper, width=int(size * 0.02))
    elif idx == 11:   # dagger
        d.line([c - size * 0.2, c + size * 0.7, c + size * 0.55, c - size * 0.45], fill=paper, width=int(size * 0.07))
        d.polygon([(c + size * 0.55, c - size * 0.45), (c + size * 0.9, c - size * 0.8), (c + size * 0.65, c - size * 0.3)], fill=gold)
        d.rectangle([c - size * 0.25, c + size * 0.45, c + size * 0.1, c + size * 0.75], fill=CRIMSON)
    elif idx == 12:   # crossbow
        d.rectangle([c - size * 0.55, c - size * 0.15, c + size * 0.55, c + size * 0.35], fill=paper, outline=ink)
        d.line([c - size * 0.55, c - size * 0.15, c + size * 0.55, c - size * 0.15], fill=gold, width=int(size * 0.035))
        d.line([c, c - size * 0.15, c, c - size * 0.85], fill=ASH, width=int(size * 0.035))
        d.polygon([(c - size * 0.15, c - size * 0.85), (c + size * 0.15, c - size * 0.85), (c, c - size * 1.05)], fill=CRIMSON)
    elif idx == 13:   # trident
        d.line([c, c + size * 0.75, c, c - size * 0.55], fill=paper, width=int(size * 0.055))
        for dx in (-0.45, 0, 0.45):
            d.polygon([(c + dx * size - size * 0.12, c - size * 0.55), (c + dx * size + size * 0.12, c - size * 0.55), (c + dx * size, c - size * 0.9)], fill=gold)
        d.rectangle([c - size * 0.18, c + size * 0.2, c + size * 0.18, c + size * 0.4], fill=CRIMSON)
    elif idx == 14:   # hook
        d.arc([c - size * 0.65, c - size * 0.65, c + size * 0.65, c + size * 0.65], 200, 340, fill=paper, width=int(size * 0.06))
        d.line([c + size * 0.45, c + size * 0.45, c + size * 0.9, c + size * 0.9], fill=gold, width=int(size * 0.04))
        d.line([c - size * 0.3, c + size * 0.3, c + size * 0.3, c - size * 0.3], fill=ASH, width=int(size * 0.02))
    elif idx == 15:   # chain
        for k in range(6):
            a = k / 6 * math.pi * 2
            x = c + math.cos(a) * size * 0.45
            y = c + math.sin(a) * size * 0.45
            d.ellipse([x - size * 0.12, y - size * 0.12, x + size * 0.12, y + size * 0.12], outline=gold, width=int(size * 0.035))
        d.line([c - size * 0.5, c + size * 0.5, c + size * 0.5, c - size * 0.5], fill=paper, width=int(size * 0.035))
    elif idx == 16:   # pole
        d.line([c - size * 0.2, c + size * 0.75, c + size * 0.2, c - size * 0.8], fill=paper, width=int(size * 0.1))
        d.line([c - size * 0.5, c - size * 0.2, c + size * 0.5, c - size * 0.2], fill=gold, width=int(size * 0.05))
        d.ellipse([c - size * 0.3, c - size * 0.5, c + size * 0.3, c - size * 0.05], fill=CRIMSON)
    elif idx == 17:   # bow (recurve)
        d.arc([c - size * 0.7, c - size * 0.8, c + size * 0.7, c + size * 0.8], 200, 340, fill=gold, width=int(size * 0.04))
        d.line([c - size * 0.7, c - size * 0.25, c + size * 0.7, c - size * 0.25], fill=paper, width=int(size * 0.012))
        d.line([c - size * 0.7, c + size * 0.25, c + size * 0.7, c + size * 0.25], fill=paper, width=int(size * 0.012))
        d.line([c + size * 0.3, c - size * 0.8, c + size * 0.55, c - size * 1.1], fill=CRIMSON, width=int(size * 0.025))
    elif idx == 18:   # hammer
        d.line([c - size * 0.15, c + size * 0.8, c + size * 0.15, c - size * 0.45], fill=paper, width=int(size * 0.12))
        d.rectangle([c - size * 0.75, c - size * 0.95, c + size * 0.75, c - size * 0.35], fill=gold, outline=ink)
        d.line([c - size * 0.55, c - size * 0.7, c + size * 0.55, c - size * 0.7], fill=paper, width=int(size * 0.025))
    elif idx == 19:   # cannon
        d.rectangle([c - size * 0.75, c - size * 0.25, c + size * 0.75, c + size * 0.45], fill=paper, outline=ink)
        d.polygon([(c + size * 0.7, c - size * 0.25), (c + size * 1.15, c), (c + size * 0.7, c + size * 0.25)], fill=gold)
        d.rectangle([c - size * 0.5, c - size * 0.05, c - size * 0.1, c + size * 0.25], fill=CRIMSON)
    elif idx == 20:   # lantern staff
        d.line([c, c + size * 0.8, c, c - size * 0.5], fill=paper, width=int(size * 0.06))
        d.rectangle([c - size * 0.4, c - size * 0.2, c + size * 0.4, c + size * 0.45], fill=GOLD, outline=ink)
        d.rectangle([c - size * 0.22, c, c + size * 0.22, c + size * 0.3], fill=PAPER)
        d.rectangle([c - size * 0.55, c - size * 0.38, c + size * 0.55, c - size * 0.2], fill=paper, outline=ink)
    elif idx == 21:   # twin blades
        d.line([c - size * 0.55, c + size * 0.55, c + size * 0.45, c - size * 0.45], fill=gold, width=int(size * 0.05))
        d.line([c + size * 0.55, c + size * 0.55, c - size * 0.45, c - size * 0.45], fill=gold, width=int(size * 0.05))
        d.line([c - size * 0.3, c + size * 0.3, c + size * 0.3, c - size * 0.3], fill=paper, width=int(size * 0.018))
        d.line([c - size * 0.65, c + size * 0.65, c + size * 0.65, c - size * 0.65], fill=ASH, width=int(size * 0.02))
    elif idx == 22:   # quarterstaff + ring
        d.line([c - size * 0.1, c + size * 0.8, c + size * 0.1, c - size * 0.8], fill=paper, width=int(size * 0.08))
        d.ellipse([c - size * 0.65, c - size * 0.65, c + size * 0.65, c + size * 0.65], outline=gold, width=int(size * 0.045))
        d.line([c - size * 0.45, c, c + size * 0.45, c], fill=CRIMSON, width=int(size * 0.035))
    else:             # celtic knot-ish swirl
        d.arc([c - size * 0.65, c - size * 0.65, c + size * 0.65, c + size * 0.65], 200, 340, fill=gold, width=int(size * 0.055))
        d.arc([c - size * 0.4, c - size * 0.4, c + size * 0.4, c + size * 0.4], 340, 200, fill=paper, width=int(size * 0.04))
        d.ellipse([c - size * 0.18, c - size * 0.18, c + size * 0.18, c + size * 0.18], fill=CRIMSON)


def generate_weapons(data):
    for i, w in enumerate(data["weapons"]):
        size = 256
        img, d, _ = icon_base(size, bg=(25, 24, 22, 255))
        d.rectangle([0, 0, size * S - 1, size * S - 1], fill=(32, 30, 27, 255))
        # faint grid
        for k in range(1, 8):
            d.line([k * size * S / 8, 0, k * size * S / 8, size * S], fill=(255, 255, 255, 18), width=int(S * 0.5))
            d.line([0, k * size * S / 8, size * S, k * size * S / 8], fill=(255, 255, 255, 18), width=int(S * 0.5))
        draw_weapon_motif(d, size * S, i % 24)
        finish(img, size, ASSETS / "icons/weapons" / f"{w['code']}.png", code=w["code"])


def generate_portraits(data):
    for i, h in enumerate(data["heroes"]):
        size = 384
        W, H = size, int(size * 1.25)
        S2 = 2
        img = Image.new("RGBA", (W * S2, H * S2), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        # draw in supersampled coordinates
        sw, sh = W * S2, H * S2
        # Re-call the variant with a scaled canvas: simplest is to draw at final size with anti-aliased shapes.
        # Use a helper that takes final dims and draws at 2x by scaling coordinates.
        draw_portrait(d, sw, sh, i, 1000 + i)
        img = img.resize((W, H), Image.Resampling.LANCZOS)
        # subtle paper edge and seal already included
        save(img, ASSETS / "portraits" / f"{h['code']}.png")


def draw_portrait(d, W, H, idx, seed):
    # Each hero gets a distinct skin tone, hair/headgear, background, collar
    # and a small background emblem, so the 37 portraits are not duplicates.
    rnd = random.Random(seed)
    skins = [
        (196, 148, 114), (184, 132, 100), (210, 166, 132),
        (166, 118, 88), (222, 180, 150), (176, 126, 104)
    ]
    skin = skins[rnd.randrange(len(skins))]
    skin_dark = tuple(max(0, c - 30) for c in skin)
    hair_cols = [
        (38, 32, 27), (58, 42, 32), (92, 58, 44),
        (120, 112, 104), (44, 36, 32), (74, 54, 40)
    ]
    hair = hair_cols[rnd.randrange(len(hair_cols))]
    bgs = [
        ((208, 194, 168), (166, 148, 124)),
        ((188, 190, 178), (142, 150, 142)),
        ((196, 178, 158), (150, 126, 110)),
        ((176, 184, 196), (128, 144, 160)),
        ((204, 186, 170), (160, 132, 120)),
        ((186, 176, 196), (142, 132, 158))
    ]
    top, bottom = bgs[rnd.randrange(len(bgs))]
    for y in range(H):
        t = y / H
        col = (int(top[0] * (1 - t) + bottom[0] * t),
               int(top[1] * (1 - t) + bottom[1] * t),
               int(top[2] * (1 - t) + bottom[2] * t))
        d.line([(0, y), (W, y)], fill=col + (255,))
    d.ellipse([W * 0.62, H * 0.06, W * 0.94, H * 0.36], fill=(226, 208, 166, 235))
    # background emblem, faded so it does not compete with the face
    em = (176, 138, 69, 120)
    if idx % 6 == 0:
        d.line([W * 0.08, H * 0.18, W * 0.28, H * 0.18], fill=em, width=6)
        d.line([W * 0.18, H * 0.08, W * 0.18, H * 0.28], fill=em, width=6)
    elif idx % 6 == 1:
        d.arc([W * 0.72, H * 0.1, W * 0.92, H * 0.3], 200, 340, fill=em, width=6)
    elif idx % 6 == 2:
        d.ellipse([W * 0.08, H * 0.14, W * 0.24, H * 0.3], outline=em, width=5)
    elif idx % 6 == 3:
        d.polygon([(W * 0.76, H * 0.12), (W * 0.86, H * 0.2), (W * 0.76, H * 0.28), (W * 0.66, H * 0.2)], fill=em)
    elif idx % 6 == 4:
        d.arc([W * 0.1, H * 0.12, W * 0.3, H * 0.32], 200, 340, fill=em, width=6)
    else:
        d.line([W * 0.74, H * 0.2, W * 0.86, H * 0.2], fill=em, width=6)
        d.line([W * 0.8, H * 0.14, W * 0.8, H * 0.26], fill=em, width=6)

    shoulders_list = [(52, 46, 40), (62, 54, 46), (48, 58, 52), (68, 54, 50)]
    shoulders = shoulders_list[rnd.randrange(len(shoulders_list))]
    d.polygon([(0, H), (0, H * 0.8), (W * 0.2, H * 0.67), (W * 0.5, H * 0.73), (W * 0.82, H * 0.65), (W, H * 0.8), (W, H)], fill=shoulders + (255,))
    d.rectangle([W * 0.44, H * 0.57, W * 0.56, H * 0.75], fill=skin_dark + (255,))

    hx = W * 0.5 + (idx % 3 - 1) * W * 0.012
    hy = H * 0.37 + (idx % 2 - 0.5) * H * 0.008
    hr = W * 0.205 * (0.97 + 0.06 * ((idx % 4) / 3))
    # long back hair for styles 8/9, drawn before the face
    if idx % 12 in (8, 9):
        d.rectangle([hx - hr * 1.22, hy - hr * 0.9, hx - hr * 0.52, hy + hr * 1.65], fill=hair + (255,))
        d.rectangle([hx + hr * 0.52, hy - hr * 0.9, hx + hr * 1.22, hy + hr * 1.65], fill=hair + (255,))
        d.ellipse([hx - hr * 1.15, hy - hr * 1.25, hx + hr * 1.15, hy - hr * 0.45], fill=hair + (255,))

    # head and ears
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=skin + (255,))
    d.ellipse([hx - hr - W * 0.035, hy + H * 0.02, hx - hr + W * 0.035, hy + hr * 0.5], fill=skin + (255,))
    d.ellipse([hx + hr - W * 0.035, hy + H * 0.02, hx + hr + W * 0.035, hy + hr * 0.5], fill=skin + (255,))

    style = idx % 12
    if style == 0:   # official topknot
        d.ellipse([hx - hr * 0.9, hy - hr * 1.35, hx + hr * 0.9, hy - hr * 0.45], fill=hair + (255,))
        d.rectangle([hx - hr * 0.25, hy - hr * 1.5, hx + hr * 0.25, hy - hr * 1.15], fill=GOLD[:3] + (255,))
    elif style == 1:  # hood
        d.pieslice([hx - hr * 1.25, hy - hr * 1.35, hx + hr * 1.25, hy + hr * 0.7], 180, 360, fill=(48, 58, 55, 255))
    elif style == 2:  # crown
        d.rectangle([hx - hr * 0.9, hy - hr * 1.25, hx + hr * 0.9, hy - hr * 0.8], fill=(58, 48, 39, 255))
        for k in range(3):
            d.polygon([(hx - hr * (0.8 - k * 0.3), hy - hr * 1.2), (hx - hr * (0.65 - k * 0.3), hy - hr * 1.65), (hx - hr * (0.5 - k * 0.3), hy - hr * 1.2)], fill=GOLD[:3] + (255,))
    elif style == 3:  # turban
        d.ellipse([hx - hr * 1.2, hy - hr * 1.35, hx + hr * 1.2, hy - hr * 0.55], fill=(92, 68, 48, 255))
        d.ellipse([hx - hr * 0.5, hy - hr * 1.5, hx + hr * 0.5, hy - hr * 1.05], fill=(64, 49, 36, 255))
    elif style == 4:  # helmet
        d.pieslice([hx - hr * 1.1, hy - hr * 1.3, hx + hr * 1.1, hy + hr * 0.4], 180, 360, fill=(69, 76, 82, 255))
        d.rectangle([hx - hr * 1.1, hy - hr * 0.35, hx + hr * 1.1, hy - hr * 0.15], fill=(38, 42, 47, 255))
        d.line([hx, hy - hr * 1.25, hx + hr * 0.55, hy - hr * 1.75], fill=(176, 138, 69, 255), width=max(3, int(hr * 0.08)))
    elif style == 5:  # scarf / hair down
        d.ellipse([hx - hr * 1.15, hy - hr * 1.15, hx + hr * 1.15, hy - hr * 0.45], fill=(86, 58, 54, 255))
        d.rectangle([hx - hr * 0.8, hy + hr * 0.2, hx + hr * 0.8, hy + hr * 0.9], fill=(86, 58, 54, 255))
    elif style == 6:  # bun
        d.ellipse([hx - hr * 1.05, hy - hr * 1.35, hx + hr * 1.05, hy - hr * 0.55], fill=hair + (255,))
        d.ellipse([hx + hr * 0.55, hy - hr * 0.95, hx + hr * 1.25, hy - hr * 0.55], fill=hair + (255,))
    elif style == 7:  # cape / bare head
        d.ellipse([hx - hr * 1.1, hy - hr * 1.25, hx + hr * 1.1, hy - hr * 0.5], fill=(70, 62, 52, 255))
    elif style == 8:  # long hair, framed face
        d.ellipse([hx - hr * 1.2, hy - hr * 1.2, hx - hr * 0.55, hy + hr * 1.45], fill=hair + (255,))
        d.ellipse([hx + hr * 0.55, hy - hr * 1.2, hx + hr * 1.2, hy + hr * 1.45], fill=hair + (255,))
        d.rectangle([hx - hr * 1.05, hy - hr * 0.5, hx + hr * 1.05, hy + hr * 1.15], fill=hair + (255,))
    elif style == 9:  # bun with circlet
        d.ellipse([hx - hr * 1.05, hy - hr * 1.35, hx + hr * 1.05, hy - hr * 0.55], fill=hair + (255,))
        d.ellipse([hx + hr * 0.55, hy - hr * 0.95, hx + hr * 1.3, hy - hr * 0.5], fill=hair + (255,))
        d.arc([hx - hr * 0.95, hy - hr * 1.2, hx + hr * 0.95, hy - hr * 0.1], 200, 340, fill=GOLD[:3] + (255,), width=max(3, int(hr * 0.06)))
    elif style == 10:  # crown with mantle
        d.rectangle([hx - hr * 0.9, hy - hr * 1.25, hx + hr * 0.9, hy - hr * 0.8], fill=(58, 48, 39, 255))
        for k in range(3):
            d.polygon([(hx - hr * (0.8 - k * 0.3), hy - hr * 1.2), (hx - hr * (0.65 - k * 0.3), hy - hr * 1.65), (hx - hr * (0.5 - k * 0.3), hy - hr * 1.2)], fill=GOLD[:3] + (255,))
        d.polygon([(0, H * 0.8), (W * 0.18, H * 0.7), (W * 0.34, H * 0.8), (W * 0.5, H * 0.74), (W * 0.66, H * 0.8), (W * 0.82, H * 0.7), (W, H * 0.8), (W, H)], fill=(74, 62, 54, 255))
    else:  # hood with mantle
        d.pieslice([hx - hr * 1.25, hy - hr * 1.35, hx + hr * 1.25, hy + hr * 0.7], 180, 360, fill=(48, 58, 55, 255))
        d.polygon([(0, H * 0.8), (W * 0.18, H * 0.7), (W * 0.34, H * 0.8), (W * 0.5, H * 0.74), (W * 0.66, H * 0.8), (W * 0.82, H * 0.7), (W, H * 0.8), (W, H)], fill=(66, 74, 70, 255))

    # face: calm, abstract, with a little variation in eye colour and brows
    eye_y = hy + hr * 0.12
    iris = [(60, 42, 30), (40, 62, 70), (92, 58, 44)][rnd.randrange(3)]
    for sx in (-1, 1):
        ex = hx + sx * hr * 0.32
        d.ellipse([ex - hr * 0.11, eye_y - hr * 0.11, ex + hr * 0.11, eye_y + hr * 0.11], fill=(35, 30, 27, 255))
        d.ellipse([ex - hr * 0.055, eye_y - hr * 0.055, ex + hr * 0.055, eye_y + hr * 0.055], fill=iris + (255,))
        d.ellipse([ex - hr * 0.025, eye_y - hr * 0.025, ex + hr * 0.025, eye_y + hr * 0.025], fill=(240, 230, 210, 255))
        d.line([ex - hr * 0.14, eye_y - hr * 0.22, ex + hr * 0.14, eye_y - hr * 0.22], fill=hair + (255,), width=max(2, int(hr * 0.045)))
    d.arc([hx - hr * 0.35, hy + hr * 0.28, hx + hr * 0.35, hy + hr * 0.72], 20, 160, fill=skin_dark + (255,), width=max(2, int(hr * 0.06)))

    # collar and seal, both vary by hero
    collar_list = [(92, 66, 54), (74, 84, 72), (110, 72, 60), (66, 72, 86)]
    collar = collar_list[rnd.randrange(len(collar_list))]
    d.polygon([(W * 0.3, H * 0.66), (W * 0.5, H * 0.74), (W * 0.7, H * 0.66), (W * 0.78, H * 0.82), (W * 0.5, H * 0.9), (W * 0.22, H * 0.82)], fill=collar + (255,))
    seal_list = [(140, 47, 36), (47, 74, 90), (63, 95, 69)]
    seal_col = seal_list[rnd.randrange(len(seal_list))]
    d.rectangle([W * 0.84, H * 0.82, W * 0.95, H * 0.93], fill=seal_col + (255,))
    d.rectangle([W * 0.86, H * 0.84, W * 0.93, H * 0.91], outline=(232, 220, 196, 255), width=2)


def generate_sigils(data):
    motifs = {
        0: "key", 1: "rope", 2: "mirror", 3: "bell", 4: "leaf", 5: "lock",
        6: "map", 7: "lantern", 8: "sword", 9: "scroll", 10: "seed", 11: "wave"
    }
    for s in data["secrets"]:
        n = int(s["num"])
        size = 256
        img, d, _ = icon_base(size, bg=(32, 29, 25, 255))
        d.rectangle([0, 0, size * S - 1, size * S - 1], fill=(38, 33, 28, 255))
        c = size * S / 2
        col = [GOLD, PAPER, CRIMSON, JADE, INDIGO][n % 5]
        # double ring
        d.ellipse([size * S * 0.16, size * S * 0.16, size * S * 0.84, size * S * 0.84], outline=col, width=int(S * 8))
        d.ellipse([size * S * 0.24, size * S * 0.24, size * S * 0.76, size * S * 0.76], outline=(232, 220, 196, 180), width=int(S * 2))
        # motif
        if motifs[n % 12] == "key":
            d.ellipse([c - size * S * 0.18, c - size * S * 0.18, c + size * S * 0.18, c + size * S * 0.18], outline=col, width=int(S * 8))
            d.line([c + size * S * 0.15, c + size * S * 0.15, c + size * S * 0.7, c + size * S * 0.7], fill=col, width=int(S * 8))
            d.line([c + size * S * 0.45, c + size * S * 0.45, c + size * S * 0.7, c + size * S * 0.7], fill=col, width=int(S * 8))
        elif motifs[n % 12] == "rope":
            d.arc([c - size * S * 0.55, c - size * S * 0.55, c + size * S * 0.55, c + size * S * 0.55], 200, 340, fill=col, width=int(S * 8))
            d.line([c - size * S * 0.5, c + size * S * 0.5, c + size * S * 0.5, c - size * S * 0.5], fill=col, width=int(S * 6))
        elif motifs[n % 12] == "mirror":
            d.polygon([(c - size * S * 0.45, c - size * S * 0.65), (c + size * S * 0.45, c - size * S * 0.35), (c + size * S * 0.35, c + size * S * 0.65), (c - size * S * 0.45, c + size * S * 0.4)], fill=PAPER, outline=col, width=int(S * 6))
        elif motifs[n % 12] == "bell":
            d.pieslice([c - size * S * 0.45, c - size * S * 0.35, c + size * S * 0.45, c + size * S * 0.85], 180, 360, fill=col, outline=col, width=int(S * 5))
            d.rectangle([c - size * S * 0.6, c + size * S * 0.05, c + size * S * 0.6, c + size * S * 0.2], fill=col)
        elif motifs[n % 12] == "leaf":
            d.arc([c - size * S * 0.55, c - size * S * 0.45, c + size * S * 0.55, c + size * S * 0.85], 200, 340, fill=col, width=int(S * 7))
            d.line([c, c - size * S * 0.6, c, c + size * S * 0.8], fill=col, width=int(S * 5))
        elif motifs[n % 12] == "lock":
            d.rectangle([c - size * S * 0.45, c - size * S * 0.05, c + size * S * 0.45, c + size * S * 0.7], fill=PAPER, outline=col, width=int(S * 6))
            d.arc([c - size * S * 0.25, c - size * S * 0.55, c + size * S * 0.25, c + size * S * 0.05], 180, 360, fill=col, width=int(S * 6))
        elif motifs[n % 12] == "map":
            d.polygon([(c - size * S * 0.6, c - size * S * 0.4), (c - size * S * 0.1, c - size * S * 0.6), (c + size * S * 0.6, c - size * S * 0.2), (c + size * S * 0.2, c + size * S * 0.6), (c - size * S * 0.5, c + size * S * 0.4)], fill=None, outline=col, width=int(S * 6))
            d.line([c - size * S * 0.3, c - size * S * 0.1, c + size * S * 0.1, c + size * S * 0.15], fill=col, width=int(S * 5))
        elif motifs[n % 12] == "lantern":
            d.rectangle([c - size * S * 0.35, c - size * S * 0.2, c + size * S * 0.35, c + size * S * 0.65], fill=col, outline=col, width=int(S * 4))
            d.rectangle([c - size * S * 0.55, c - size * S * 0.45, c + size * S * 0.55, c - size * S * 0.2], fill=PAPER, outline=col, width=int(S * 5))
        elif motifs[n % 12] == "sword":
            d.line([c - size * S * 0.45, c + size * S * 0.55, c + size * S * 0.45, c - size * S * 0.45], fill=col, width=int(S * 10))
            d.line([c - size * S * 0.2, c + size * S * 0.2, c + size * S * 0.2, c - size * S * 0.2], fill=PAPER, width=int(S * 4))
        elif motifs[n % 12] == "scroll":
            d.ellipse([c - size * S * 0.6, c - size * S * 0.45, c - size * S * 0.2, c + size * S * 0.6], fill=PAPER, outline=col, width=int(S * 5))
            d.ellipse([c + size * S * 0.2, c - size * S * 0.45, c + size * S * 0.6, c + size * S * 0.6], fill=PAPER, outline=col, width=int(S * 5))
            d.line([c - size * S * 0.18, c - size * S * 0.2, c + size * S * 0.18, c - size * S * 0.2], fill=col, width=int(S * 5))
        elif motifs[n % 12] == "seed":
            d.ellipse([c - size * S * 0.35, c - size * S * 0.65, c + size * S * 0.35, c + size * S * 0.55], fill=col, outline=PAPER, width=int(S * 4))
            d.arc([c - size * S * 0.3, c - size * S * 0.5, c + size * S * 0.3, c + size * S * 0.45], 200, 340, fill=PAPER, width=int(S * 4))
        else:
            for k in range(3):
                d.arc([c - size * S * (0.55 - k * 0.12), c - size * S * (0.55 - k * 0.12), c + size * S * (0.55 - k * 0.12), c + size * S * (0.55 - k * 0.12)], 200, 340, fill=col, width=int(S * (7 - k * 2)))
        finish(img, size, ASSETS / "sigils" / f"{n:02d}.png", code=f"{n:02d}")


def generate_banners(data):
    for i, w in enumerate(data["wars"]):
        n = int(w["num"])
        W, H = 512, 256
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        col = [CRIMSON, INDIGO, JADE, (92, 74, 52, 255), (74, 58, 86, 255)][i % 5]
        # banner pole
        d.rectangle([W * 0.08, H * 0.08, W * 0.12, H * 0.92], fill=(72, 58, 42, 255))
        d.ellipse([W * 0.055, H * 0.04, W * 0.145, H * 0.145], fill=GOLD[:3] + (255,))
        # cloth
        d.polygon([(W * 0.14, H * 0.16), (W * 0.9, H * 0.06), (W * 0.9, H * 0.82), (W * 0.14, H * 0.9)], fill=col, outline=(20, 18, 16, 255))
        d.polygon([(W * 0.14, H * 0.16), (W * 0.9, H * 0.06), (W * 0.9, H * 0.2), (W * 0.14, H * 0.3)], fill=(255, 255, 255, 26))
        # emblem
        ccx, ccy = W * 0.55, H * 0.46
        d.ellipse([ccx - W * 0.12, ccy - H * 0.22, ccx + W * 0.12, ccy + H * 0.22], outline=PAPER, width=8)
        d.ellipse([ccx - W * 0.07, ccy - H * 0.14, ccx + W * 0.07, ccy + H * 0.14], outline=GOLD, width=5)
        d.text((W * 0.52, H * 0.78), f"{n:02d}", font=font(42, True), fill=PAPER, anchor="mm")
        # fringe
        for k in range(9):
            x = W * 0.16 + k * W * 0.085
            d.polygon([(x, H * 0.86), (x + W * 0.045, H * 0.86), (x + W * 0.025, H * 0.98)], fill=col, outline=(20, 18, 16, 255))
        save(img, ASSETS / "banners" / f"W{n:02d}.png")


def generate_realms():
    codes = [f"B{i:02d}" for i in range(1, 10)] + [f"U{i:02d}" for i in range(1, 4)] + [f"T{i:02d}" for i in range(1, 4)] + ["B", "U", "T"]
    colors = [JADE, INDIGO, CRIMSON]
    for i, code in enumerate(codes):
        W, H = 512, 256
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        col = colors[i % 3]
        d.rectangle([0, 0, W, H], fill=(28, 25, 21, 255))
        d.rectangle([0, 0, W, H], outline=col, width=10)
        d.rectangle([18, 18, W - 18, H - 18], outline=(232, 220, 196, 120), width=3)
        # emblem: stars/knots
        ccx, ccy = W * 0.25, H * 0.5
        for k in range(8):
            a = k / 8 * math.pi * 2
            d.line([ccx, ccy, ccx + math.cos(a) * W * 0.18, ccy + math.sin(a) * H * 0.18], fill=col, width=8)
        d.ellipse([ccx - W * 0.1, ccy - H * 0.1, ccx + W * 0.1, ccy + H * 0.1], outline=PAPER, width=5)
        d.text((W * 0.5, H * 0.46), code, font=font(86, True), fill=PAPER, anchor="mm")
        d.text((W * 0.5, H * 0.72), "THE THREE SEALS", font=font(24), fill=GOLD, anchor="mm")
        save(img, ASSETS / "realms" / f"{code}.png")


def generate_terrains():
    terrains = [
        ("pegunungan", "mountain"), ("hutan", "forest"), ("danau", "lake"), ("gurun", "desert"),
        ("pesisir", "coast"), ("dataran", "plain"), ("gua", "cave"), ("salju", "snow"),
        ("rawa", "swamp"), ("gunung", "mountain2"), ("pulau", "island"), ("kota", "city")
    ]
    for label, key in terrains:
        size = 128
        img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, size * S, size * S], fill=(36, 33, 28, 255))
        c = size * S / 2
        col = [GOLD, JADE, INDIGO, CRIMSON][zlib.crc32(key.encode()) % 4]
        if "mountain" in key:
            d.polygon([(c - size * S * 0.5, c + size * S * 0.4), (c - size * S * 0.1, c - size * S * 0.5), (c + size * S * 0.3, c + size * S * 0.1), (c + size * S * 0.55, c + size * S * 0.4)], fill=PAPER, outline=col, width=int(S * 4))
        elif "forest" in key:
            for k in range(5):
                x = c - size * S * 0.45 + k * size * S * 0.22
                d.polygon([(x, c + size * S * 0.4), (x - size * S * 0.18, c - size * S * 0.2), (x + size * S * 0.18, c - size * S * 0.2)], fill=JADE, outline=col, width=int(S * 3))
        elif "lake" in key:
            d.ellipse([c - size * S * 0.5, c - size * S * 0.15, c + size * S * 0.5, c + size * S * 0.55], fill=INDIGO, outline=col, width=int(S * 4))
        elif "desert" in key:
            d.arc([c - size * S * 0.6, c - size * S * 0.2, c + size * S * 0.6, c + size * S * 0.9], 200, 340, fill=col, width=int(S * 6))
        elif "coast" in key:
            d.arc([c - size * S * 0.6, c - size * S * 0.6, c + size * S * 0.6, c + size * S * 0.6], 0, 180, fill=INDIGO, width=int(S * 6))
        elif "plain" in key:
            d.line([c - size * S * 0.6, c + size * S * 0.2, c + size * S * 0.6, c + size * S * 0.2], fill=col, width=int(S * 8))
            d.line([c - size * S * 0.5, c + size * S * 0.45, c + size * S * 0.5, c + size * S * 0.45], fill=PAPER, width=int(S * 4))
        elif "cave" in key:
            d.arc([c - size * S * 0.55, c - size * S * 0.4, c + size * S * 0.55, c + size * S * 0.8], 0, 180, fill=col, width=int(S * 8))
        elif "snow" in key:
            for k in range(3):
                d.line([c - size * S * 0.4 + k * size * S * 0.4, c + size * S * 0.5, c - size * S * 0.4 + k * size * S * 0.4, c - size * S * 0.2], fill=PAPER, width=int(S * 5))
        elif "swamp" in key:
            d.ellipse([c - size * S * 0.6, c - size * S * 0.1, c + size * S * 0.6, c + size * S * 0.6], fill=(54, 78, 54, 255), outline=col, width=int(S * 4))
        elif "island" in key:
            d.ellipse([c - size * S * 0.55, c - size * S * 0.25, c + size * S * 0.55, c + size * S * 0.6], fill=JADE, outline=col, width=int(S * 4))
            d.ellipse([c - size * S * 0.25, c - size * S * 0.05, c + size * S * 0.25, c + size * S * 0.35], fill=INDIGO)
        else:
            d.rectangle([c - size * S * 0.45, c - size * S * 0.35, c + size * S * 0.45, c + size * S * 0.5], fill=PAPER, outline=col, width=int(S * 4))
            d.line([c, c - size * S * 0.5, c, c + size * S * 0.5], fill=col, width=int(S * 4))
        img = img.resize((size, size), Image.Resampling.LANCZOS)
        save(img, ASSETS / "icons/terrains" / f"{key}.png")


def generate_backgrounds():
    specs = [
        ("home", (196, 176, 138), (120, 100, 74), (90, 110, 90), "warm"),
        ("jejak", (42, 44, 48), (24, 26, 30), (58, 72, 78), "dark"),
        ("peta", (38, 36, 32), (22, 21, 19), (76, 82, 74), "map"),
    ]
    for name, top, bottom, hills, style in specs:
        W, H = 1600, 900
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        for y in range(H):
            t = y / H
            col = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
            d.line([(0, y), (W, y)], fill=col)
        # moon/sun
        if style == "dark":
            d.ellipse([W * 0.72, H * 0.1, W * 0.9, H * 0.28], fill=(224, 214, 190, 255))
        else:
            d.ellipse([W * 0.12, H * 0.12, W * 0.34, H * 0.34], fill=(224, 196, 140, 255))
        # hills/mountains
        for k in range(5):
            pts = [(0, H)]
            base = H * (0.55 + k * 0.06)
            amp = H * (0.12 - k * 0.012)
            for xi in range(13):
                x = xi * W / 12
                y = base - amp * math.sin(x / W * math.pi * (2 + k) + k) - H * 0.08 * (k % 2)
                pts.append((x, y))
            pts.append((W, H))
            d.polygon(pts, fill=(hills[0] - k * 4, hills[1] - k * 4, hills[2] - k * 3, 255))
        # river / path
        if style == "map":
            d.arc([W * 0.15, H * 0.2, W * 0.95, H * 0.95], 200, 340, fill=(120, 130, 118, 120), width=18)
        else:
            d.arc([W * 0.2, H * 0.1, W * 0.9, H * 1.0], 200, 340, fill=(92, 112, 104, 110), width=26)
        # pine silhouettes
        for k in range(28):
            x = (k * 197) % W
            y = H * (0.68 + ((k * 37) % 100) / 300)
            h = H * (0.08 + ((k * 13) % 40) / 500)
            d.polygon([(x, y - h), (x - h * 0.5, y), (x + h * 0.5, y)], fill=(34, 40, 36, 220))
        # grain
        arr = np.asarray(img, dtype=np.float32)
        rnd = np.random.default_rng(sum(ord(c) for c in name))
        arr += rnd.normal(0, 5, arr.shape).astype(np.float32)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
        img = vignette(img, 0.35)
        img.save(ASSETS / "bg" / f"{name}.png", optimize=True)


def generate_ui():
    # paper tile
    p = paper_texture(512, 512, seed=7, base=(232, 220, 196), dark=(206, 188, 158))
    p.save(ASSETS / "ui" / "paper.png", optimize=True)
    # seal
    size = 128
    img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([S * 8, S * 8, size * S - S * 8, size * S - S * 8], fill=(140, 47, 36, 255), outline=(232, 220, 196, 255), width=int(S * 5))
    d.ellipse([S * 18, S * 18, size * S - S * 18, size * S - S * 18], outline=(232, 220, 196, 180), width=int(S * 2))
    d.text((size * S / 2, size * S / 2), "TM", font=font(int(size * S * 0.22), True), fill=(232, 220, 196, 255), anchor="mm")
    img = img.resize((size, size), Image.Resampling.LANCZOS)
    save(img, ASSETS / "ui" / "seal.png")
    # divider ornament
    W, H = 1200, 80
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(0, H / 2), (W * 0.4, H / 2)], fill=(146, 112, 61, 220), width=4)
    d.line([(W * 0.6, H / 2), (W, H / 2)], fill=(146, 112, 61, 220), width=4)
    d.ellipse([W * 0.46, H / 2 - 18, W * 0.54, H / 2 + 18], outline=(201, 164, 92, 255), width=5)
    d.ellipse([W * 0.48, H / 2 - 8, W * 0.52, H / 2 + 8], fill=(201, 164, 92, 255))
    save(img, ASSETS / "ui" / "divider.png")


def audio_env(duration, sr):
    n = int(duration * sr)
    t = np.arange(n, dtype=np.float32) / sr
    return t, n


def normalize(x, peak=0.89):
    m = float(np.max(np.abs(x))) or 1.0
    return (x / m * peak).astype(np.float32)


def write_audio(path, x, sr, ogg=True):
    tmp = TMP / (path.stem + ".wav")
    TMP.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(x, -1, 1)
    # 16-bit PCM
    wav = (pcm * 32767).astype(np.int16)
    import wave
    with wave.open(str(tmp), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(wav.tobytes())
    if ogg:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-c:a", "libvorbis", "-q:a", "3", str(path)], check=True)
    else:
        shutil.copyfile(tmp, path)
    # verify decode
    probe = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)], text=True).strip()
    if not probe or float(probe) <= 0:
        raise RuntimeError(f"audio failed: {path}")


def generate_audio():
    sr = 22050
    TMP.mkdir(parents=True, exist_ok=True)
    # music loops: 24 s, frequencies are multiples of 1/24 for seamless looping
    def music_jejak():
        dur = 24.0
        t, n = audio_env(dur, sr)
        out = np.zeros(n, dtype=np.float32)
        # drone
        for freq, amp in [(72.0, 0.16), (110.0, 0.10), (146.83, 0.05)]:
            out += amp * np.sin(2 * np.pi * freq * t) * (0.65 + 0.35 * np.sin(2 * np.pi * t / dur))
        # slow pad chords every 4 s (frequencies loop-friendly)
        for start in range(0, 24, 4):
            for freq, amp in [(130.81, 0.045), (196.00, 0.035), (261.63, 0.025)]:
                env = np.exp(-((t - start) ** 2) / (2 * 2.5 ** 2)) * (t >= start - 0.2)
                out += amp * np.sin(2 * np.pi * freq * t) * env
        # sparse flute melody
        melody = [(1.0, 440.0), (3.0, 523.25), (5.0, 659.25), (8.0, 587.33), (11.0, 493.88), (14.0, 392.0), (17.0, 523.25), (21.0, 659.25)]
        for start, freq in melody:
            env = np.exp(-((t - start) ** 2) / (2 * 0.55 ** 2)) * (t >= start - 0.05)
            out += 0.055 * np.sin(2 * np.pi * freq * t) * env + 0.012 * np.sin(2 * np.pi * freq * 2 * t) * env
        # air / rain noise
        noise = np.random.default_rng(1).normal(0, 1, n).astype(np.float32)
        # simple one-pole lowpass
        a = 0.02
        out_noise = np.zeros_like(noise)
        for i in range(1, n):
            out_noise[i] = out_noise[i - 1] + a * (noise[i] - out_noise[i - 1])
        out += 0.012 * out_noise
        # crossfade loop edges
        xf = int(0.5 * sr)
        out[-xf:] = out[-xf:] * 0.5 + out[:xf] * 0.5
        return normalize(out)

    def music_peta():
        dur = 24.0
        t, n = audio_env(dur, sr)
        out = np.zeros(n, dtype=np.float32)
        # low pulse drone
        for freq, amp in [(55.0, 0.22), (82.5, 0.10), (110.0, 0.06)]:
            out += amp * np.sin(2 * np.pi * freq * t)
        # slow low strings
        for start in range(0, 24, 6):
            for freq, amp in [(98.0, 0.05), (146.83, 0.035)]:
                env = np.exp(-((t - start) ** 2) / (2 * 4.0 ** 2)) * (t >= start - 0.3)
                out += amp * np.sin(2 * np.pi * freq * t) * env
        # periodic heartbeat / pulse (every 1 s)
        beat = np.zeros(n, dtype=np.float32)
        for b in range(24):
            c = int(b * sr)
            if c + int(0.25 * sr) < n:
                tt = np.arange(int(0.25 * sr)) / sr
                beat[c:c + len(tt)] += 0.10 * np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 18)
        out += beat
        # occasional horn
        for start in (7.0, 15.0):
            env = np.exp(-((t - start) ** 2) / (2 * 0.8 ** 2)) * (t >= start - 0.1)
            out += 0.05 * np.sin(2 * np.pi * 220 * t) * env + 0.03 * np.sin(2 * np.pi * 330 * t) * env
        out += 0.006 * np.random.default_rng(2).normal(0, 1, n).astype(np.float32)
        xf = int(0.5 * sr)
        out[-xf:] = out[-xf:] * 0.5 + out[:xf] * 0.5
        return normalize(out)

    def music_perang():
        dur = 24.0
        t, n = audio_env(dur, sr)
        out = np.zeros(n, dtype=np.float32)
        # tension drone
        for freq, amp in [(65.4, 0.18), (98.0, 0.10), (130.8, 0.06)]:
            out += amp * np.sin(2 * np.pi * freq * t) * (0.8 + 0.2 * np.sin(2 * np.pi * t * 0.5))
        # war drums every 0.75 s
        drum = np.zeros(n, dtype=np.float32)
        step = 0.75
        for k in range(int(dur / step) + 1):
            c = int(k * step * sr)
            ln = int(0.32 * sr)
            if c + ln < n:
                tt = np.arange(ln) / sr
                drum[c:c + ln] += 0.18 * np.sin(2 * np.pi * (70 + 10 * math.sin(k)) * tt) * np.exp(-tt * 14)
        out += drum
        # brass stabs at bars
        for start in (3.0, 9.0, 15.0, 21.0):
            env = np.exp(-((t - start) ** 2) / (2 * 0.5 ** 2)) * (t >= start - 0.1)
            out += 0.055 * np.sin(2 * np.pi * 196 * t) * env + 0.04 * np.sin(2 * np.pi * 293.66 * t) * env
        # noise charge
        noise = np.random.default_rng(3).normal(0, 1, n).astype(np.float32)
        out += 0.012 * noise
        xf = int(0.5 * sr)
        out[-xf:] = out[-xf:] * 0.5 + out[:xf] * 0.5
        return normalize(out)

    write_audio(ASSETS / "audio" / "music_jejak.ogg", music_jejak(), sr)
    write_audio(ASSETS / "audio" / "music_peta.ogg", music_peta(), sr)
    write_audio(ASSETS / "audio" / "music_perang.ogg", music_perang(), sr)

    def sfx_click():
        sr2 = 22050
        t, n = audio_env(0.08, sr2)
        x = 0.25 * np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 60)
        return normalize(x)

    def sfx_choice():
        sr2 = 22050
        t, n = audio_env(0.55, sr2)
        x = np.zeros(n, dtype=np.float32)
        for start, freq, amp in [(0.0, 523.25, 0.22), (0.09, 659.25, 0.20), (0.18, 783.99, 0.18)]:
            env = np.exp(-((t - start) ** 2) / (2 * 0.12 ** 2)) * (t >= start - 0.02)
            x += amp * np.sin(2 * np.pi * freq * t) * env
        return normalize(x)

    def sfx_war():
        sr2 = 22050
        t, n = audio_env(1.1, sr2)
        x = 0.35 * np.sin(2 * np.pi * 70 * t) * np.exp(-t * 5)
        noise = np.random.default_rng(4).normal(0, 1, n).astype(np.float32)
        x += 0.18 * noise * np.exp(-t * 4)
        return normalize(x)

    def sfx_peace():
        sr2 = 22050
        t, n = audio_env(1.6, sr2)
        x = np.zeros(n, dtype=np.float32)
        for start, freq, amp in [(0.0, 392.0, 0.20), (0.35, 523.25, 0.18), (0.7, 659.25, 0.15)]:
            env = np.exp(-((t - start) ** 2) / (2 * 0.7 ** 2)) * (t >= start - 0.05)
            x += amp * np.sin(2 * np.pi * freq * t) * env
        return normalize(x)

    def sfx_level():
        sr2 = 22050
        t, n = audio_env(0.9, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, freq in enumerate([392.0, 523.25, 659.25, 783.99]):
            start = i * 0.12
            env = np.exp(-((t - start) ** 2) / (2 * 0.18 ** 2)) * (t >= start - 0.02)
            x += 0.16 * np.sin(2 * np.pi * freq * t) * env
        return normalize(x)

    def sfx_ui():
        sr2 = 22050
        t, n = audio_env(0.05, sr2)
        return normalize(0.18 * np.sin(2 * np.pi * 900 * t) * np.exp(-t * 80))

    def blip(x, t, freq, start, dur, amp=0.18, tau=0.08, harmonic=0.0):
        m = (t >= start) & (t < start + dur)
        tt = t[m] - start
        env = np.exp(-tt / tau)
        x[m] += amp * np.sin(2 * np.pi * freq * tt) * env
        if harmonic:
            x[m] += amp * harmonic * np.sin(2 * np.pi * freq * 2 * tt) * env

    def sfx_start():
        sr2 = 22050
        t, n = audio_env(1.5, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, f in enumerate([523.25, 659.25, 783.99, 1046.50]):
            blip(x, t, f, i * 0.11, 0.55, 0.18, 0.10, 0.25)
        for f in [261.63, 329.63, 392.00, 523.25]:
            blip(x, t, f, 0.45, 1.0, 0.08, 0.25)
        return normalize(x)

    def sfx_map():
        sr2 = 22050
        t, n = audio_env(0.22, sr2)
        x = np.zeros(n, dtype=np.float32)
        blip(x, t, 82.0, 0.0, 0.16, 0.30, 0.045)
        blip(x, t, 1560.0, 0.02, 0.06, 0.10, 0.025)
        return normalize(x)

    def sfx_advance():
        sr2 = 22050
        t, n = audio_env(1.8, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, f in enumerate([55.0, 65.4, 73.4, 82.4, 98.0]):
            blip(x, t, f, i * 0.22, 0.42, 0.20, 0.075)
        for i in range(9):
            blip(x, t, 1400.0 + (i % 3) * 120, i * 0.18, 0.05, 0.035, 0.018)
        return normalize(x)

    def sfx_recruit():
        sr2 = 22050
        t, n = audio_env(1.15, sr2)
        x = np.zeros(n, dtype=np.float32)
        blip(x, t, 73.42, 0.0, 0.45, 0.28, 0.09)
        for i, f in enumerate([220.0, 261.63, 329.63, 440.0]):
            blip(x, t, f, 0.08 + i * 0.09, 0.55, 0.14, 0.10, 0.2)
        return normalize(x)

    def sfx_military():
        sr2 = 22050
        t, n = audio_env(1.0, sr2)
        x = np.zeros(n, dtype=np.float32)
        blip(x, t, 65.41, 0.0, 0.55, 0.30, 0.10)
        for i, f in enumerate([196.0, 246.94, 293.66]):
            blip(x, t, f, 0.12 + i * 0.09, 0.5, 0.12, 0.12, 0.15)
        blip(x, t, 90.0, 0.62, 0.28, 0.22, 0.05)
        return normalize(x)

    def sfx_reform():
        sr2 = 22050
        t, n = audio_env(1.25, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, f in enumerate([523.25, 659.25, 783.99, 1046.50]):
            blip(x, t, f, i * 0.10, 0.7, 0.15, 0.13, 0.3)
        return normalize(x)

    def sfx_law():
        sr2 = 22050
        t, n = audio_env(1.35, sr2)
        x = np.zeros(n, dtype=np.float32)
        for f, a in [(261.63, 0.12), (329.63, 0.12), (392.00, 0.14), (523.25, 0.10)]:
            blip(x, t, f, 0.0, 1.1, a, 0.22, 0.15)
        blip(x, t, 1046.50, 0.35, 0.8, 0.09, 0.18)
        return normalize(x)

    def sfx_diplomacy():
        sr2 = 22050
        t, n = audio_env(1.5, sr2)
        x = np.zeros(n, dtype=np.float32)
        for f, a in [(293.66, 0.10), (369.99, 0.10), (440.00, 0.12), (587.33, 0.08)]:
            blip(x, t, f, 0.05, 1.3, a, 0.30, 0.2)
        blip(x, t, 880.0, 0.65, 0.7, 0.07, 0.22)
        return normalize(x)

    def sfx_declare():
        sr2 = 22050
        t, n = audio_env(1.45, sr2)
        x = np.zeros(n, dtype=np.float32)
        noise = np.random.default_rng(21).normal(0, 1, n).astype(np.float32)
        x += 0.20 * noise * np.exp(-t * 4.0)
        blip(x, t, 55.0, 0.0, 1.1, 0.35, 0.10)
        blip(x, t, 110.0, 0.02, 0.9, 0.22, 0.12)
        for i, f in enumerate([146.83, 220.0, 293.66]):
            blip(x, t, f, 0.12 + i * 0.10, 0.75, 0.14, 0.12, 0.2)
        return normalize(x)

    def sfx_save():
        sr2 = 22050
        t, n = audio_env(0.55, sr2)
        x = np.zeros(n, dtype=np.float32)
        blip(x, t, 659.25, 0.0, 0.28, 0.16, 0.12, 0.2)
        blip(x, t, 987.77, 0.12, 0.35, 0.14, 0.15, 0.2)
        return normalize(x)

    def sfx_load():
        sr2 = 22050
        t, n = audio_env(0.7, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, f in enumerate([523.25, 783.99, 1046.50]):
            blip(x, t, f, i * 0.12, 0.5, 0.14, 0.16, 0.25)
        return normalize(x)

    def sfx_reset():
        sr2 = 22050
        t, n = audio_env(0.85, sr2)
        x = np.zeros(n, dtype=np.float32)
        for i, f in enumerate([783.99, 659.25, 523.25, 392.00]):
            blip(x, t, f, i * 0.12, 0.55, 0.15, 0.12, 0.15)
        noise = np.random.default_rng(22).normal(0, 1, n).astype(np.float32)
        x += 0.04 * noise * np.exp(-t * 5.0)
        return normalize(x)

    def sfx_tab():
        sr2 = 22050
        t, n = audio_env(0.06, sr2)
        return normalize(0.16 * np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 110))

    def sfx_objective():
        sr2 = 22050
        t, n = audio_env(0.95, sr2)
        x = np.zeros(n, dtype=np.float32)
        blip(x, t, 783.99, 0.0, 0.8, 0.14, 0.22, 0.35)
        blip(x, t, 1174.66, 0.12, 0.75, 0.10, 0.25, 0.35)
        return normalize(x)

    write_audio(ASSETS / "audio" / "sfx_click.ogg", sfx_click(), sr)
    write_audio(ASSETS / "audio" / "sfx_choice.ogg", sfx_choice(), sr)
    write_audio(ASSETS / "audio" / "sfx_war.ogg", sfx_war(), sr)
    write_audio(ASSETS / "audio" / "sfx_peace.ogg", sfx_peace(), sr)
    write_audio(ASSETS / "audio" / "sfx_level.ogg", sfx_level(), sr)
    write_audio(ASSETS / "audio" / "sfx_ui.ogg", sfx_ui(), sr)
    write_audio(ASSETS / "audio" / "sfx_start.ogg", sfx_start(), sr)
    write_audio(ASSETS / "audio" / "sfx_map.ogg", sfx_map(), sr)
    write_audio(ASSETS / "audio" / "sfx_advance.ogg", sfx_advance(), sr)
    write_audio(ASSETS / "audio" / "sfx_recruit.ogg", sfx_recruit(), sr)
    write_audio(ASSETS / "audio" / "sfx_military.ogg", sfx_military(), sr)
    write_audio(ASSETS / "audio" / "sfx_reform.ogg", sfx_reform(), sr)
    write_audio(ASSETS / "audio" / "sfx_law.ogg", sfx_law(), sr)
    write_audio(ASSETS / "audio" / "sfx_diplomacy.ogg", sfx_diplomacy(), sr)
    write_audio(ASSETS / "audio" / "sfx_declare.ogg", sfx_declare(), sr)
    write_audio(ASSETS / "audio" / "sfx_save.ogg", sfx_save(), sr)
    write_audio(ASSETS / "audio" / "sfx_load.ogg", sfx_load(), sr)
    write_audio(ASSETS / "audio" / "sfx_reset.ogg", sfx_reset(), sr)
    write_audio(ASSETS / "audio" / "sfx_tab.ogg", sfx_tab(), sr)
    write_audio(ASSETS / "audio" / "sfx_objective.ogg", sfx_objective(), sr)


def manifest(data, world=None):
    folders = [
        "icons/sects", "icons/weapons", "portraits", "sigils", "banners",
        "realms", "icons/terrains", "bg", "ui",
        "provinces", "districts", "subdistricts", "villages", "factions",
    ]
    images = []
    for folder in folders:
        p = ASSETS / folder
        if not p.exists():
            continue
        for f in sorted(p.glob("*")):
            if f.suffix.lower() == ".png":
                images.append({"file": str(f.relative_to(ASSETS)), "folder": folder})
    audio = []
    for f in sorted((ASSETS / "audio").glob("*")):
        if f.suffix.lower() in (".ogg", ".wav"):
            audio.append(f"audio/{f.name}")
    m = {
        "game": "The Three Seals: Light of 742",
        "generated_by": "tools/gen_assets.py",
        "license": "original project assets; no third-party art/audio",
        "images": images,
        "audio": audio,
        "counts": {
            "sects": len(data["sects"]),
            "weapons": len(data["weapons"]),
            "heroes": len(data["heroes"]),
            "secrets": len(data["secrets"]),
            "wars": len(data["wars"]),
            "provinces": len(world["provinces"]) if world else 0,
            "kabupaten": sum(len(p["kabupaten"]) for p in world["provinces"]) if world else 0,
            "kecamatan": sum(len(k["kecamatan"]) for p in world["provinces"] for k in p["kabupaten"]) if world else 0,
            "desa": sum(len(c["desa"]) for p in world["provinces"] for k in p["kabupaten"] for c in k["kecamatan"]) if world else 0,
            "factions": len(world["factions"]) if world else 0,
        },
    }
    (ASSETS / "manifest.js").write_text("window.TM_ASSETS = " + json.dumps(m, indent=2, ensure_ascii=False) + ";\n", encoding="utf-8")
    (ASSETS / "manifest.json").write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")


def credits():
    text = """# Credits — The Three Seals: Light of 742 assets

All images and audio in `assets/` were generated for this project by
`tools/gen_assets.py` and `tools/gen_world_assets.py`. They are original work
created for The Three Seals: Light of 742; no third-party sprites, textures,
music, or sound effects are bundled.

- Images: deterministic procedural drawing with Pillow (paper, ink, gold, jade,
  indigo, crimson palette; silhouettes, emblems, banners, terrain icons,
  backgrounds, UI paper/seal/divider, and canonical administrative art for
  45 provinces, 135 kabupaten, 405 kecamatan, 1,215 desa, and 10 factions).
- Audio: synthesized with NumPy and encoded with FFmpeg (Vorbis). Loops are
  24 seconds and crossfaded at the edges; SFX are short one-shots (20 total).
- Fonts are not shipped as assets; browser text uses system fonts.

Re-generate:

```bash
python3 tools/gen_assets.py && python3 tools/gen_world_assets.py
```

The first script reads `js/data.js`; the second also reads `js/world.js` and
renders the canonical administrative and faction art. Both require Pillow,
NumPy, Node.js, and ffmpeg/ffprobe with libvorbis/ffprobe.
"""
    (ROOT / "CREDITS.md").write_text(text, encoding="utf-8")


def main():
    if not (ROOT / "js/data.js").exists():
        raise SystemExit("run this from the project: tools/gen_assets.py")
    data = load_data()
    TMP.mkdir(parents=True, exist_ok=True)
    for sub in ["icons/sects", "icons/weapons", "portraits", "sigils", "banners", "realms", "icons/terrains", "bg", "ui", "audio"]:
        (ASSETS / sub).mkdir(parents=True, exist_ok=True)
    generate_sects(data)
    generate_weapons(data)
    generate_portraits(data)
    generate_sigils(data)
    generate_banners(data)
    generate_realms()
    generate_terrains()
    generate_backgrounds()
    generate_ui()
    generate_audio()
    manifest(data)
    credits()
    print("assets written to", ASSETS.relative_to(ROOT))
    print("images:", len(list(ASSETS.rglob('*.png'))))
    print("audio:", len(list((ASSETS / 'audio').glob('*'))))


if __name__ == "__main__":
    main()