#!/usr/bin/env python3
"""Generate canonical administrative and faction art for The Three Seals: Light of 742.

The game world lives in js/world.js (45 provinces, 135 kabupaten, 405
kecamatan, 1,215 desa, 10 factions). This script renders one readable image
per entity from that same source, so the art cannot drift from the canon.

Run after tools/gen_assets.py (npm run genassets). It reuses the drawing
helpers in tools/gen_assets.py and rewrites the asset manifest.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
sys.path.insert(0, str(ROOT / "tools"))
import gen_assets as base  # noqa: E402


PALETTES = [
    {"ink": (28, 34, 46), "gold": (201, 164, 92), "paper": (232, 220, 190)},
    {"ink": (44, 36, 42), "gold": (190, 145, 92), "paper": (235, 222, 196)},
    {"ink": (30, 44, 50), "gold": (143, 187, 164), "paper": (228, 224, 198)},
    {"ink": (52, 34, 30), "gold": (198, 130, 104), "paper": (232, 214, 188)},
    {"ink": (34, 32, 44), "gold": (166, 151, 205), "paper": (228, 222, 208)},
    {"ink": (42, 40, 32), "gold": (196, 176, 112), "paper": (236, 226, 202)},
]

ART_KEYWORDS = (
    ("jalan", 9), ("derap", 9), ("pasar", 10), ("toko", 10), ("loteng", 11),
    ("air", 5), ("irigasi", 5), ("sumur", 5), ("banjir", 5), ("gunung", 6),
    ("hutan", 1), ("pohon", 1), ("danau", 5), ("laut", 5), ("pesisir", 5),
    ("gurun", 12), ("gua", 13), ("salju", 14), ("rawa", 15), ("pulau", 16),
    ("kota", 17), ("desa", 18), ("pertanian", 18), ("sawah", 18),
)


def load_world():
    """Read js/world.js in a VM and return the canonical world object."""
    js = ROOT / "js" / "world.js"
    script = (
        "const fs=require('fs'),vm=require('vm');"
        "const ctx={window:{}};vm.createContext(ctx);"
        "vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx);"
        "console.log(JSON.stringify(ctx.window.TM_WORLD));"
    )
    out = subprocess.run(
        ["node", "-e", script, str(js)], check=True, capture_output=True, text=True
    ).stdout
    return json.loads(out)


def motif_for(text: str, fallback: int) -> int:
    low = (text or "").lower()
    for needle, idx in ART_KEYWORDS:
        if needle in low:
            return idx
    return fallback % 24


def fit_text(d: ImageDraw.ImageDraw, text: str, font, max_w: int) -> str:
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def icon_base_ss(size: int, ss: int, bg, border=(201, 164, 92)):
    img = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size * ss - 1, size * ss - 1], radius=int(size * 0.14 * ss), fill=bg)
    d.ellipse([int(10 * ss), int(10 * ss), size * ss - int(10 * ss), size * ss - int(10 * ss)],
              outline=border, width=int(3 * ss))
    d.ellipse([int(22 * ss), int(22 * ss), size * ss - int(22 * ss), size * ss - int(22 * ss)],
              outline=(255, 255, 255, 30), width=int(1 * ss))
    return img, d, ss


def finish_icon(img, size: int, path: Path, lines, accent=(201, 164, 92)):
    """Downscale, add a legible ink label strip, and save."""
    img = img.resize((size, size), Image.Resampling.LANCZOS)
    d = ImageDraw.Draw(img)
    panel = int(size * 0.28)
    d.rectangle([0, size - panel, size, size], fill=(20, 18, 14, 232))
    d.line([0, size - panel, size, size - panel], fill=accent, width=max(1, int(size * 0.008)))
    y = size - panel + int(size * 0.055)
    for text, font, fill in lines:
        text = fit_text(d, text, font, size - 24)
        d.text((size / 2, y), text, font=font, fill=fill, anchor="ma")
        y += int(font.size * 1.22)
    base.save(img, path)


def generate_provinces(world):
    for idx, p in enumerate(world["provinces"]):
        W, H, ss = 640, 360, 2
        pal = PALETTES[idx % len(PALETTES)]
        top = pal["ink"]
        bottom = tuple(min(255, int(c * 1.75)) for c in pal["paper"])
        img = Image.new("RGBA", (W * ss, H * ss), (18, 18, 20, 255))
        d = ImageDraw.Draw(img)
        for y in range(H * ss):
            t = y / max(1, H * ss - 1)
            col = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3)) + (255,)
            d.line([(0, y), (W * ss, y)], fill=col)
        # sun / moon
        d.ellipse([int(W * ss * 0.74), int(H * ss * 0.12), int(W * ss * 0.9), int(H * ss * 0.3)],
                  fill=(232, 202, 142, 240))
        # hills and a river
        d.polygon([(0, int(H * ss * 0.72)), (int(W * ss * 0.18), int(H * ss * 0.55)),
                   (int(W * ss * 0.4), int(H * ss * 0.78)), (int(W * ss * 0.62), int(H * ss * 0.6)),
                   (int(W * ss * 0.84), int(H * ss * 0.8)), (W * ss, int(H * ss * 0.64)),
                   (W * ss, H * ss), (0, H * ss)], fill=(36, 52, 42, 255))
        d.polygon([(int(W * ss * 0.12), int(H * ss * 0.8)), (int(W * ss * 0.3), int(H * ss * 0.62)),
                   (int(W * ss * 0.52), int(H * ss * 0.84)), (int(W * ss * 0.74), int(H * ss * 0.68)),
                   (int(W * ss * 0.92), int(H * ss * 0.88)), (W * ss, int(H * ss * 0.78)),
                   (W * ss, H * ss), (0, H * ss)], fill=(48, 70, 62, 255))
        d.line([(int(W * ss * 0.38), int(H * ss * 0.82)), (int(W * ss * 0.52), int(H * ss * 0.62)),
                (int(W * ss * 0.6), int(H * ss * 0.5)), (int(W * ss * 0.7), int(H * ss * 0.38))],
               fill=(143, 187, 164, 255), width=max(2, int(W * ss * 0.012)))
        base.draw_sect_motif(d, int(W * ss * 0.92), idx % 24, pal)
        # banner / label
        d.rectangle([0, int(H * ss * 0.74), W * ss, H * ss], fill=(22, 20, 16, 236))
        img = img.resize((W, H), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(img)
        d.text((24, 248), p["name"], font=base.font(34, True), fill=(242, 230, 204))
        d.text((27, 300), p["code"], font=base.font(18, False), fill=(201, 164, 92))
        detail = f"{p['terrain']} · {p['livelihood']}"
        d.text((27, 328), fit_text(d, detail, base.font(14, False), 380),
               font=base.font(14, False), fill=(212, 202, 182))
        conflict = "Konflik: " + str(p.get("conflict", ""))
        d.text((W - 330, 250), fit_text(d, conflict, base.font(12, False), 300),
               font=base.font(12, False), fill=(220, 180, 160))
        base.save(img, ASSETS / "provinces" / f"{p['code']}.png")


def generate_districts(world):
    for pi, p in enumerate(world["provinces"]):
        for ki, kab in enumerate(p["kabupaten"]):
            size, ss = 256, 3
            pal = PALETTES[(pi + ki) % len(PALETTES)]
            img, d, s = icon_base_ss(size, ss, (30, 32, 42), pal["gold"])
            idx = motif_for(kab.get("terrain", "") + " " + p.get("terrain", ""), pi * 3 + ki)
            base.draw_sect_motif(d, size * ss, idx, pal)
            finish_icon(
                img, size, ASSETS / "districts" / f"{kab['code']}.png",
                [
                    (kab["name"], base.font(25, True), (242, 230, 204)),
                    (kab["code"], base.font(15, False), pal["gold"]),
                ],
                accent=pal["gold"],
            )


def generate_subdistricts(world):
    for pi, p in enumerate(world["provinces"]):
        for ki, kab in enumerate(p["kabupaten"]):
            for ci, ke in enumerate(kab["kecamatan"]):
                size, ss = 256, 3
                pal = PALETTES[(pi + ki + ci) % len(PALETTES)]
                img, d, s = icon_base_ss(size, ss, (28, 30, 38), pal["gold"])
                idx = motif_for(ke.get("art", "") + " " + p.get("terrain", ""), pi + ki * 5 + ci)
                base.draw_sect_motif(d, size * ss, idx, pal)
                finish_icon(
                    img, size, ASSETS / "subdistricts" / f"{ke['code']}.png",
                    [
                        (ke["name"], base.font(23, True), (242, 230, 204)),
                        (ke["code"], base.font(14, False), pal["gold"]),
                        (ke.get("art", ""), base.font(12, False), (212, 202, 182)),
                    ],
                    accent=pal["gold"],
                )


def generate_villages(world):
    for pi, p in enumerate(world["provinces"]):
        for ki, kab in enumerate(p["kabupaten"]):
            for ci, ke in enumerate(kab["kecamatan"]):
                for vi, desa in enumerate(ke["desa"]):
                    size, ss = 192, 2
                    pal = PALETTES[(pi + ki + ci + vi) % len(PALETTES)]
                    img, d, s = icon_base_ss(size, ss, (30, 32, 42), pal["gold"])
                    idx = motif_for(desa + " " + ke.get("art", ""), pi * 17 + ki * 11 + ci * 5 + vi)
                    base.draw_sect_motif(d, size * ss, idx, pal)
                    finish_icon(
                        img, size, ASSETS / "villages" / f"{ke['code']}_{vi + 1:02d}.png",
                        [
                            (desa, base.font(15, True), (242, 230, 204)),
                            (ke["code"], base.font(10, False), pal["gold"]),
                        ],
                        accent=pal["gold"],
                    )


def generate_factions(world):
    for fi, f in enumerate(world["factions"]):
        size, ss = 256, 3
        pal = PALETTES[fi % len(PALETTES)]
        img, d, s = icon_base_ss(size, ss, (30, 32, 42), pal["gold"])
        base.draw_sect_motif(d, size * ss, fi % 24, pal)
        finish_icon(
            img, size, ASSETS / "factions" / f"F{fi + 1:02d}.png",
            [
                (f"F{fi + 1:02d}", base.font(16, False), pal["gold"]),
                (f["faction"], base.font(23, True), (242, 230, 204)),
                (str(f.get("wants", "")), base.font(13, False), (212, 202, 182)),
            ],
            accent=pal["gold"],
        )


def main():
    if not (ROOT / "js" / "world.js").exists():
        raise SystemExit("run this from the project: tools/gen_world_assets.py")
    world = load_world()
    for sub in ["provinces", "districts", "subdistricts", "villages", "factions"]:
        p = ASSETS / sub
        shutil.rmtree(p, ignore_errors=True)
        p.mkdir(parents=True, exist_ok=True)
    generate_provinces(world)
    generate_districts(world)
    generate_subdistricts(world)
    generate_villages(world)
    generate_factions(world)
    data = base.load_data()
    base.manifest(data, world)
    base.credits()
    print("world assets:", len(world["provinces"]), "provinces,",
          sum(len(p["kabupaten"]) for p in world["provinces"]), "kabupaten,",
          sum(len(k["kecamatan"]) for p in world["provinces"] for k in p["kabupaten"]),
          "kecamatan,",
          sum(len(c["desa"]) for p in world["provinces"] for k in p["kabupaten"] for c in k["kecamatan"]),
          "desa,", len(world["factions"]), "factions")
    print("images:", len(list(ASSETS.rglob("*.png"))))


if __name__ == "__main__":
    main()