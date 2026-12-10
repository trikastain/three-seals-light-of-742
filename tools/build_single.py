#!/usr/bin/env python3
"""Build a single portable HTML5 file from the multi-file The Three Seals: Light of 742 source.

The source stays multi-file. This script reads index.html, both stylesheets,
all JavaScript, and the asset manifest; compresses PNGs to WebP, embeds every
image/audio as a data URI, and writes the-three-seals.html.

Run: python3 tools/build_single.py
"""

from __future__ import annotations

import base64
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUT = ROOT / "the-three-seals.html"
EXPECTED_IMAGES = 1963
EXPECTED_AUDIO = 23


def webp_data_uri(path: Path) -> str:
    im = Image.open(path)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA") or "transparency" in im.info else "RGB")
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=90, method=4)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def ogg_data_uri(path: Path) -> str:
    return "data:audio/ogg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise SystemExit("BUILD FAILED: " + msg)


def main():
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    require(len(manifest["images"]) == EXPECTED_IMAGES,
            f"manifest images {len(manifest['images'])} != {EXPECTED_IMAGES}")
    require(len(manifest["audio"]) == EXPECTED_AUDIO,
            f"manifest audio {len(manifest['audio'])} != {EXPECTED_AUDIO}")

    print("embedding assets (WebP q90 + OGG)...")
    inline: dict[str, str] = {}
    for i, item in enumerate(manifest["images"], 1):
        p = ASSETS / item["file"]
        require(p.exists(), f"missing image {p}")
        inline["assets/" + item["file"]] = webp_data_uri(p)
        if i % 250 == 0:
            print(f"  images {i}/{EXPECTED_IMAGES}")
    for item in manifest["audio"]:
        p = ASSETS / item
        require(p.exists(), f"missing audio {p}")
        inline["assets/" + item] = ogg_data_uri(p)
    require(len(inline) == EXPECTED_IMAGES + EXPECTED_AUDIO, "asset map size mismatch")

    css = (ROOT / "styles.css").read_text(encoding="utf-8")
    css += "\n" + (ROOT / "css" / "strategy.css").read_text(encoding="utf-8")

    data_js = (ROOT / "js" / "data.js").read_text(encoding="utf-8")
    world_js = (ROOT / "js" / "world.js").read_text(encoding="utf-8")
    app_js = (ROOT / "js" / "app.js").read_text(encoding="utf-8")

    # Encyclopedia card images must be inlined on the first paint, not only
    # after a MutationObserver callback (which would already trigger a request).
    app_js = app_js.replace(
        "if (kind === 'sekte') return 'assets/icons/sects/' + encodeURIComponent(item.code) + '.png';",
        "if (kind === 'sekte') return assetUrl('assets/icons/sects/' + encodeURIComponent(item.code) + '.png');",
    )
    app_js = app_js.replace(
        "if (kind === 'senjata') return 'assets/icons/weapons/' + encodeURIComponent(item.code) + '.png';",
        "if (kind === 'senjata') return assetUrl('assets/icons/weapons/' + encodeURIComponent(item.code) + '.png');",
    )
    app_js = app_js.replace(
        "if (kind === 'tokoh') return 'assets/portraits/' + encodeURIComponent(item.code) + '.png';",
        "if (kind === 'tokoh') return assetUrl('assets/portraits/' + encodeURIComponent(item.code) + '.png');",
    )
    app_js = app_js.replace(
        "if (kind === 'rahasia') return 'assets/sigils/' + pad2(item.num) + '.png';",
        "if (kind === 'rahasia') return assetUrl('assets/sigils/' + pad2(item.num) + '.png');",
    )
    app_js = app_js.replace(
        "return 'assets/banners/W' + pad2(item.num) + '.png';",
        "return assetUrl('assets/banners/W' + pad2(item.num) + '.png');",
    )
    strategy_js = (ROOT / "js" / "strategy.js").read_text(encoding="utf-8")

    # Rewrite initial <img> src expressions so the browser never requests the
    # external assets folder: the first paint must already contain data URIs.
    def patch_image_srcs(js):
        replacements = [
            ('src="assets/provinces/\' + esc(p.code) + \'.png"',
             'src="\' + assetUrl("assets/provinces/" + esc(p.code) + ".png") + \'"'),
            ('src="assets/districts/\' + esc(kab.code) + \'.png"',
             'src="\' + assetUrl("assets/districts/" + esc(kab.code) + ".png") + \'"'),
            ('src="assets/subdistricts/\' + esc(ke.code) + \'.png"',
             'src="\' + assetUrl("assets/subdistricts/" + esc(ke.code) + ".png") + \'"'),
            ('src="assets/villages/\' + esc(ke.code) + \'_\' + String(vi + 1).padStart(2, \'0\') + \'.png"',
             'src="\' + assetUrl("assets/villages/" + esc(ke.code) + "_" + String(vi + 1).padStart(2, \'0\') + ".png") + \'"'),
            ('src="assets/factions/\' + code + \'.png"',
             'src="\' + assetUrl("assets/factions/" + code + ".png") + \'"'),
        ]
        for old, new in replacements:
            require(old in js, "image src marker not found: " + old[:60])
            js = js.replace(old, new)
        return js

    strategy_js = patch_image_srcs(strategy_js)
    audio_js = (ROOT / "js" / "audio.js").read_text(encoding="utf-8")

    # The strategy app needs its own container and modal IDs inside the combined shell.
    old_app = "document.getElementById('app')"
    require(strategy_js.count(old_app) == 1, "strategy app container marker not unique")
    strategy_js = strategy_js.replace(old_app, "document.getElementById('app-peta')")
    for old, new in [
        ("event-modal", "peta-event-modal"),
        ("event-title", "peta-event-title"),
        ("event-body", "peta-event-body"),
        ("event-choices", "peta-event-choices"),
    ]:
        needle = f"getElementById('{old}')"
        require(strategy_js.count(needle) == 1, f"strategy marker {old} not unique")
        strategy_js = strategy_js.replace(needle, f"getElementById('{new}')")

    # Audio must use the inline map and follow the visible mode.
    require("function makeAudio(name)" in audio_js, "audio makeAudio marker missing")
    audio_js = audio_js.replace(
        "var a = new Audio(BASE + name + '.ogg');",
        "var a = new Audio(assetUrl(BASE + name + '.ogg'));",
    )
    require("var a = new Audio(assetUrl(BASE + name + '.ogg'));" in audio_js, "audio src patch failed")
    old_track = "return /peta\\.html$/i.test(location.pathname) ? 'music_peta' : 'music_jejak';"
    require(old_track in audio_js, "audio track marker missing")
    audio_js = audio_js.replace(
        old_track,
        "return document.body.classList.contains('mode-peta') ? 'music_peta' : 'music_jejak';",
    )

    inline_js = (
        "window.INLINE_ASSETS = " + json.dumps(inline, ensure_ascii=False, separators=(",", ":")) + ";\n"
        "function assetUrl(p) {\n"
        "  return (window.INLINE_ASSETS && Object.prototype.hasOwnProperty.call(window.INLINE_ASSETS, p))\n"
        "    ? window.INLINE_ASSETS[p] : p;\n"
        "}\n"
        "new MutationObserver(function (mutations) {\n"
        "  for (var mi = 0; mi < mutations.length; mi++) {\n"
        "    var m = mutations[mi];\n"
        "    if (m.type === 'attributes') {\n"
        "      if (m.attribute === 'src' && m.target.tagName === 'IMG') {\n"
        "        var old = m.target.getAttribute('src');\n"
        "        if (old && old.indexOf('assets/') === 0) m.target.src = assetUrl(old);\n"
        "      }\n"
        "    } else if (m.type === 'childList') {\n"
        "      for (var ni = 0; ni < m.addedNodes.length; ni++) {\n"
        "        var n = m.addedNodes[ni];\n"
        "        if (n.nodeType !== 1) continue;\n"
        "        if (n.tagName === 'IMG' && n.getAttribute('src') && n.getAttribute('src').indexOf('assets/') === 0) n.src = assetUrl(n.getAttribute('src'));\n"
        "        if (n.querySelectorAll) {\n"
        "          var imgs = n.querySelectorAll('img');\n"
        "          for (var ii = 0; ii < imgs.length; ii++) {\n"
        "            var s = imgs[ii].getAttribute('src');\n"
        "            if (s && s.indexOf('assets/') === 0) imgs[ii].src = assetUrl(s);\n"
        "          }\n"
        "        }\n"
        "      }\n"
        "    }\n"
        "  }\n"
        "}).observe(document, {childList: true, subtree: true, attributes: true, attributeFilter: ['src']});\n"
    )

    mode_js = """
(function () {
  var body = document.body;
  function setMode(mode) {
    body.classList.remove('mode-peta', 'mode-encyclopedia');
    body.classList.add('mode-' + mode);
    var buttons = document.querySelectorAll('[data-mode]');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute('aria-pressed', buttons[i].getAttribute('data-mode') === mode ? 'true' : 'false');
    }
  }
  document.addEventListener('click', function (e) {
    var modeBtn = e.target.closest && e.target.closest('[data-mode]');
    if (modeBtn) {
      e.preventDefault();
      setMode(modeBtn.getAttribute('data-mode'));
      return;
    }
    if (body.classList.contains('mode-peta')) {
      var link = e.target.closest && e.target.closest('a[href^="#/"]');
      if (link) {
        setMode('encyclopedia');
        var hash = link.getAttribute('href');
        setTimeout(function () { location.hash = hash; }, 0);
      }
    }
  });
  window.TM_setMode = setMode;
  setMode('peta');
})();
"""

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    html = re.sub(r'\s*<link[^>]+rel="stylesheet"[^>]*>', '', html, flags=re.I)
    require('href="styles.css"' not in html and "href='styles.css'" not in html, "styles.css link not removed")
    old_peta_link = '<a href="peta.html">Peta</a>'
    require(html.count(old_peta_link) == 1, "Peta nav link marker missing")
    html = html.replace(
        old_peta_link,
        '<span class="mode-switch" aria-label="Pindah halaman">'
        '<button type="button" class="mode-btn" data-mode="peta" aria-pressed="true">Peta</button>'
        '<button type="button" class="mode-btn" data-mode="encyclopedia" aria-pressed="false">Ensiklopedia</button>'
        '</span>',
    )
    require(html.count('<body>') == 1, "body tag marker missing")
    html = html.replace('<body>', '<body class="mode-peta">')

    peta_shell = """
  <section id="peta-shell" aria-label="Game Peta">
    <div class="wrap">
      <div id="app-peta"></div>
    </div>
    <div id="peta-event-modal" class="modal" hidden>
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="peta-event-title">
        <p class="kicker">Berkas tengah</p>
        <h2 id="peta-event-title">Peristiwa</h2>
        <div id="peta-event-body" class="scene-text"></div>
        <div id="peta-event-choices" class="choice-list"></div>
      </div>
    </div>
  </section>
"""
    marker = '  <footer class="footer">'
    require(html.count(marker) == 1, "footer marker missing")
    html = html.replace(marker, peta_shell + "\n" + marker)

    mode_css = """<style>
""" + css + """
</style>
<style>
      #peta-shell { display: none; }
      body.mode-peta #app { display: none; }
      body.mode-peta #peta-shell { display: block; }
      body.mode-encyclopedia #peta-shell { display: none; }
      body.mode-encyclopedia #app { display: block; }
      body.mode-peta .searchbar, body.mode-peta .footer { display: none; }
      .mode-switch { display: inline-flex; gap: 6px; align-items: center; }
      .mode-btn {
        appearance: none;
        border: 1px solid var(--line, #4a3d2d);
        background: var(--bg-2, #241f19);
        color: var(--ink, #e6d9bd);
        padding: 5px 9px;
        border-radius: 3px;
        font: inherit;
        font-size: 12.5px;
        cursor: pointer;
      }
      .mode-btn[aria-pressed="true"] { border-color: var(--gold-2, #b08a45); color: var(--gold, #d8b773); }
      .mode-btn[aria-pressed="false"] { opacity: .68; }
      @media (max-width: 700px) {
        .mode-switch { width: 100%; justify-content: flex-end; }
        .mode-btn { font-size: 11.5px; padding: 4px 7px; }
      }
    </style>
"""
    html = html.replace("</head>", mode_css + "</head>")

    # Remove source script tags; append inline scripts in dependency order.
    html = re.sub(r'\s*<script src="js/[^"]+"></script>', '', html)
    scripts = (
        "<script>\n" + inline_js + "\n</script>\n"
        "<script>\n" + data_js + "\n</script>\n"
        "<script>\n" + world_js + "\n</script>\n"
        "<script>\n" + app_js + "\n</script>\n"
        "<script>\n" + strategy_js + "\n</script>\n"
        "<script>\n" + audio_js + "\n</script>\n"
        "<script>\n" + mode_js + "\n</script>\n"
    )
    require(html.count("</body>") == 1, "body end marker missing")
    html = html.replace("</body>", scripts + "</body>")

    # Syntax-check each embedded script as a standalone JS file.
    checks = [
        ("inline_assets.js", inline_js),
        ("data.js", data_js),
        ("world.js", world_js),
        ("app.js", app_js),
        ("strategy.js", strategy_js),
        ("audio.js", audio_js),
        ("mode.js", mode_js),
    ]
    for name, code in checks:
        tmp = ROOT / ".build-check.js"
        tmp.write_text(code, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(tmp)], capture_output=True, text=True)
        tmp.unlink(missing_ok=True)
        require(r.returncode == 0, f"{name} syntax: {r.stderr.strip()}")

    # Guard against accidental external runtime references in the markup itself.
    markup = re.sub(r'<script\b.*?</script>', '', html, flags=re.S | re.I)
    require('<script src=' not in markup, "leftover external script tag")
    require('href="css/' not in markup and "href='css/" not in markup, "leftover CSS link")
    require("url(assets/" not in css, "CSS still references assets/")
    require(not re.search(r'<img[^>]+src=["\']assets/', markup, flags=re.I), "leftover image src")
    require('<title>The Three Seals: Light of 742' in html, "new title not found in index.html")

    OUT.write_text(html, encoding="utf-8")
    print("wrote", OUT.relative_to(ROOT), f"{OUT.stat().st_size / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()