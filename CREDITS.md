# Credits — The Three Seals: Light of 742 assets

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
