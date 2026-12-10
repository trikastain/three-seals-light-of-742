#!/usr/bin/env python3
"""Verify the generated The Three Seals: Light of 742 asset set without a browser.

Run: python3 tools/verify_assets.py
Checks expected counts, dimensions, non-blank pixels, manifest consistency,
unique portraits, and audio durations/levels.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageStat

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
EXPECTED = {
    "icons/sects": 24,
    "icons/weapons": 24,
    "portraits": 37,
    "sigils": 12,
    "banners": 20,
    "realms": 18,
    "icons/terrains": 12,
    "bg": 3,
    "ui": 3,
    "provinces": 45,
    "districts": 135,
    "subdistricts": 405,
    "villages": 1215,
    "factions": 10,
}
SIZES = {
    "icons/sects": (256, 256),
    "icons/weapons": (256, 256),
    "portraits": (384, 480),
    "sigils": (256, 256),
    "banners": (512, 256),
    "realms": (512, 256),
    "icons/terrains": (128, 128),
    "bg": (1600, 900),
    "ui": (512, 512),
    "provinces": (640, 360),
    "districts": (256, 256),
    "subdistricts": (256, 256),
    "villages": (192, 192),
    "factions": (256, 256),
}
failures = []
passes = []


def ok(cond, msg):
    (passes if cond else failures).append(msg)


def main():
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    ok(manifest["counts"]["sects"] == 24, "manifest: 24 sects")
    ok(manifest["counts"]["weapons"] == 24, "manifest: 24 weapons")
    ok(manifest["counts"]["heroes"] == 37, "manifest: 37 heroes")
    ok(manifest["counts"]["secrets"] == 12, "manifest: 12 secrets")
    ok(manifest["counts"]["wars"] == 20, "manifest: 20 wars")
    ok(manifest["counts"]["provinces"] == 45, "manifest: 45 provinces")
    ok(manifest["counts"]["kabupaten"] == 135, "manifest: 135 kabupaten")
    ok(manifest["counts"]["kecamatan"] == 405, "manifest: 405 kecamatan")
    ok(manifest["counts"]["desa"] == 1215, "manifest: 1,215 desa")
    ok(manifest["counts"]["factions"] == 10, "manifest: 10 factions")

    images = list(ASSETS.rglob("*.png"))
    ok(len(images) == 1963, f"1963 PNG files (found {len(images)})")
    ok(len(manifest["images"]) == 1963, "manifest lists 1963 images")
    ok(len(manifest["audio"]) == 23, "manifest lists 23 audio files")

    for folder, expected in EXPECTED.items():
        files = list((ASSETS / folder).glob("*"))
        ok(len(files) == expected, f"{folder}: {expected} files (found {len(files)})")
        want = SIZES.get(folder)
        for p in files:
            if folder == "ui":
                want = {"ui/seal.png": (128, 128), "ui/divider.png": (1200, 80)}.get(str(p.relative_to(ASSETS)))
            try:
                im = Image.open(p).convert("RGBA")
            except Exception as e:
                failures.append(f"{p}: unreadable ({e})")
                continue
            if want and im.size != want:
                failures.append(f"{p}: expected {want}, got {im.size}")
            st = ImageStat.Stat(im.convert("RGB"))
            if max(st.stddev) < 2 or sum(st.mean) / 3 < 4:
                failures.append(f"{p}: appears blank/near-black (stddev={st.stddev}, mean={st.mean})")

    # Portraits must be unique; a reused placeholder is not a full set.
    import hashlib

    hashes = {}
    for p in sorted((ASSETS / "portraits").glob("*.png")):
        hashes.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(), []).append(p.name)
    dups = {h: names for h, names in hashes.items() if len(names) > 1}
    ok(len(hashes) == 37 and not dups, f"37 unique portraits (found {len(hashes)}, duplicates={len(dups)})")

    # Every generated image should be unique; a reused tile means a generation bug.
    all_hashes = {}
    for p in sorted(ASSETS.rglob("*.png")):
        all_hashes.setdefault(hashlib.sha256(p.read_bytes()).hexdigest(), []).append(p.name)
    all_dups = {h: names for h, names in all_hashes.items() if len(names) > 1}
    ok(len(all_hashes) == 1963 and not all_dups,
       f"1963 unique images (found {len(all_hashes)}, duplicates={len(all_dups)})")

    # Audio: decode/format check and loudness.
    audio = list((ASSETS / "audio").glob("*"))
    ok(len(audio) == 23, f"23 audio files (found {len(audio)})")
    sfx_count = 0
    for p in sorted(audio):
        try:
            probe = json.loads(subprocess.check_output([
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "json", str(p),
            ], text=True))
            dur = float(probe["format"]["duration"])
        except Exception as e:
            failures.append(f"{p}: ffprobe failed ({e})")
            continue
        ok(dur > 0, f"{p.name}: duration {dur:.3f}s")
        if p.name.startswith("music_"):
            ok(abs(dur - 24.0) < 0.2, f"{p.name}: 24s loop")
        else:
            sfx_count += 1
            ok(dur < 3.0, f"{p.name}: short SFX ({dur:.2f}s)")
        try:
            vol = subprocess.check_output([
                "ffmpeg", "-hide_banner", "-i", str(p), "-af", "volumedetect",
                "-f", "null", "-"
            ], stderr=subprocess.STDOUT, text=True)
            peak = float([line for line in vol.splitlines() if "max_volume" in line][0].split(":")[1].split("dB")[0])
            ok(peak > -40, f"{p.name}: audible (peak {peak:.1f} dBFS)")
        except Exception as e:
            failures.append(f"{p.name}: loudness check failed ({e})")
    ok(sfx_count == 20, f"20 SFX (found {sfx_count})")

    # Manifest paths must resolve.
    for item in manifest["images"]:
        ok((ASSETS / item["file"]).exists(), f"manifest image exists: {item['file']}")
    for item in manifest["audio"]:
        ok((ASSETS / item).exists(), f"manifest audio exists: {item}")

    for msg in passes:
        print("ok -", msg)
    for msg in failures:
        print("FAIL -", msg)
    print(f"\n{len(passes)} passed, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())