#!/usr/bin/env python3
"""Render the SVG assets of the profile README and refresh its numbers.

Writes assets/*.svg and the block between the STATS markers in README.md.
Only totals are published, never the names of private repositories.

Authentication, per account (USER and every entry of ORGS):
- If GH_TOKEN_<ACCOUNT> is set (account name in upper case, every other
  character than A-Z and 0-9 replaced by "_", e.g. GH_TOKEN_ONCLOUD_AT),
  every request about that account uses this token. The workflow
  .github/workflows/update.yml sets these from repository secrets.
- If it is not set, the request uses the login of the `gh` CLI.
Each fine-grained token needs "All repositories" with the repository
permission "Metadata: read" (private ones included, to tell public from
private minutes) and read access to billing usage: "Plan: read" for a
user, "Administration: read" for an org.

Usage: python3 -I scripts/build.py
"""
import base64
import datetime
import html
import json
import math
import os
import random
import re
import subprocess
from collections import defaultdict
from pathlib import Path

USER = "traktuner"
ORGS = ["OnCloud-at"]
FIRST_YEAR = 2021  # account creation year; billing data starts later
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
ASSETS = ROOT / "assets"
START, END = "<!-- STATS:START -->", "<!-- STATS:END -->"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,monospace"

THEMES = {
    "light": dict(bg="#ffffff", card="#f6f8fa", border="#d1d9e0", text="#1f2328",
                  muted="#59636e", grid="#e3e8ec", chip="#eef1f4",
                  a="#7d8ea3", b="#2f8f9a", glow1="#8dd4d1", glow2="#ffd08a", glow3="#a9c4ff"),
    "dark": dict(bg="#0d1117", card="#151b23", border="#30363d", text="#f0f6fc",
                 muted="#9198a1", grid="#262c34", chip="#212830",
                 a="#6e7f94", b="#4fb3bd", glow1="#246674", glow2="#7a5a2a", glow3="#2b3f73"),
}
LANG_COLORS = {"Swift": "#F05138", "TypeScript": "#3178c6", "Shell": "#89e051",
               "Rust": "#dea584", "Go": "#00ADD8"}

FEATURED = dict(
    repo="OnCloud-at/encrypted-memories",
    title="Encrypted Memories",
    tagline="Private memories. One calm, native experience.",
    lines=["An end-to-end encrypted photo library for Proton Drive.",
           "Native on Mac, iPhone and iPad."],
    chips=["Swift", "macOS · iOS · iPadOS", "AGPL-3.0"],
)
PROJECTS = [
    dict(repo="traktuner/docker-proton-drive-backup", title="Proton Drive Backup",
         lines=["Two-pane web app that backs up local folders",
                "to Proton Drive, built on the official SDK."]),
    dict(repo="traktuner/mediathekview-docker", title="MediathekView in Docker",
         lines=["The MediathekView desktop app in a container,",
                "used from the browser. Made for home servers."]),
    dict(repo="traktuner/docker-pass-cli", title="Proton Pass Broker",
         lines=["Resolves scoped Proton Pass secrets for automation",
                "over a Unix socket, without handing out the session."]),
    dict(repo="traktuner/docker-pgupgrade-go", title="Postgres Upgrade",
         lines=["Moves Postgres containers to a new major version:",
                "streamed dump and restore, then verification."]),
]

REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


def token_env(account):
    return "GH_TOKEN_" + re.sub(r"[^A-Z0-9]", "_", account.upper())


def gh(account, *args):
    """Run `gh` for one account and return its JSON output.

    Uses GH_TOKEN_<ACCOUNT> when it is set, else the gh CLI login.
    Raises GhError with gh's message when gh fails.
    """
    env = dict(os.environ)
    token = os.environ.get(token_env(account))
    if token:
        env["GH_TOKEN"] = token
    out = subprocess.run(["gh", *args], capture_output=True, text=True, env=env)
    if out.returncode:
        raise GhError(f"gh {' '.join(args)} failed for {account}: {out.stderr.strip()}")
    return json.loads(out.stdout) if out.stdout.strip() else None


class GhError(RuntimeError):
    pass


def gh_optional(account, *args):
    """Like gh(), but returns None when the resource does not exist (HTTP 404).

    Any other failure (auth, rate limit, network) still raises, so a broken
    token can never publish a card without its version.
    """
    try:
        return gh(account, *args)
    except GhError as e:
        if "HTTP 404" in str(e):
            return None
        raise


def esc(s):
    return html.escape(str(s), quote=True)


def num(n):
    """Group digits with a thin space: unambiguous in English and German."""
    return f"{round(n):,}".replace(",", " ")


def svg_open(w, h, label, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" '
            f'height="{h}" role="img" aria-label="{esc(label)}">'
            f'<style>text{{font-family:{FONT}}} .mono{{font-family:{MONO}}}{style}{REDUCED}</style>')


def chip(x, y, label, t, dot=None):
    w = len(label) * 6.7 + (34 if dot else 22)
    out = f'<rect x="{x}" y="{y}" width="{w:.0f}" height="24" rx="12" fill="{t["chip"]}"/>'
    tx = x + 11
    if dot:
        out += f'<circle cx="{x + 15}" cy="{y + 12}" r="4.5" fill="{dot}"/>'
        tx = x + 25
    out += (f'<text x="{tx}" y="{y + 16.5}" font-size="12" fill="{t["muted"]}">'
            f'{esc(label)}</text>')
    return out, w


# ---------------------------------------------------------------- header

W, H = 880, 210
GROUND = 196

COL = {
    "light": dict(alps="#c6cce6", snow="#ffffff", snowshade="#e9ecf7", hills="#a9b2d8", city="#4a5275",
                  sun="#ffcf7a", glow="#ffd99a", flood="#f8ead0", lancet="#2b3050", pane="#6a73a0", cloud="#ffffff", rail="#4a5275", gondola="#c8102e",
                  roof=("#c9962e", "#2f6b4f", "#2a2f45", "#efe6cf")),
    "dark": dict(alps="#28324a", snow="#c9d3e6", snowshade="#9aa6bf", hills="#1d2536", city="#0a0e14",
                 sun="#ece6c6", glow="#8f8a6a", flood="#f2c86b", lancet="#0a0e14", pane=None, cloud="#2a3346", rail="#0a0e14", gondola="#9e2a33",
                 roof=("#9a7426", "#2b5a45", "#05070b", "#8d8571")),
}


def pts(seq):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in seq)


def alps():
    # Far range; the Grossglockner (3798 m) is the steep summit at x=738 with the
    # Kleinglockner shoulder and the Glocknerscharte notch to its left.
    p = [(300, GROUND), (300, 156), (340, 146), (380, 140), (430, 132), (452, 112), (470, 120), (500, 98), (520, 108), (545, 88),
         (566, 102), (590, 84), (612, 96), (640, 104), (664, 96), (690, 108), (708, 84), (720, 64),
         (726, 57), (730, 63), (733, 60), (738, 36), (745, 52), (752, 60), (766, 80), (784, 96), (802, 88),
         (826, 102), (852, 94), (880, 104), (880, GROUND)]
    return p


def snowline():
    rnd = random.Random(2)
    line = []
    x = 300.0
    while x <= 880:
        y = 100 + rnd.uniform(-6, 6) - (18 if 715 < x < 760 else 0)
        line.append((x, y))
        x += 9
    return [(300, 0)] + line + [(880, 0)]


def hills():
    d = f"M300 {GROUND} L300 170"
    x, y = 300, 170
    rnd = random.Random(4)
    while x < 880:
        nx = min(880, x + rnd.uniform(60, 110))
        ny = 158 + rnd.uniform(-8, 10)
        d += f" Q{(x + nx) / 2:.0f} {min(y, ny) - 16:.0f} {nx:.0f} {ny:.0f}"
        x, y = nx, ny
    return d + f" L880 {GROUND} Z"


WIN_W, WIN_H = 1.8, 4.2      # one tall, narrow Altbau window
WIN_GAP_X, WIN_GAP_Y = 2.6, 3.0
WIN_SIDE, WIN_BASE, WIN_EAVE = 3.4, 4.0, 2.6  # free wall at the sides, above the ground, below the eaves
WARM = ("#f6cf7a", "#ffe2a6", "#eab35c")       # three lamp tones


def window_grid(x, w, h):
    """Window positions of one house: per floor, its y and the x of every column."""
    cols = int((w - 2 * WIN_SIDE + WIN_GAP_X) // (WIN_W + WIN_GAP_X))
    floors = int((h - WIN_BASE - WIN_EAVE + WIN_GAP_Y) // (WIN_H + WIN_GAP_Y))
    if cols < 1 or floors < 1:
        return []
    x0 = x + (w - (cols * WIN_W + (cols - 1) * WIN_GAP_X)) / 2
    return [(GROUND - WIN_BASE - WIN_H - f * (WIN_H + WIN_GAP_Y),
             [x0 + k * (WIN_W + WIN_GAP_X) for k in range(cols)]) for f in range(floors)]


def panes(c, x, w, h):
    """Windows of one house by day: every pane on the grid reflects the sky."""
    return "".join(f'<rect x="{wx:.1f}" y="{y:.1f}" width="{WIN_W}" height="{WIN_H}" fill="{c["pane"]}"/>'
                   for y, xs in window_grid(x, w, h) for wx in xs)


def windows(rnd, x, w, h):
    """Lit windows of one house at night.

    The windows sit on a grid of floors and columns, centred on the facade. Most
    floors stay dark. A lit floor is one flat: one or two neighbouring windows in
    one lamp tone. A few flats switch off for a while and a few switch on, each
    on its own slow cycle.
    """
    out = ""
    for y, xs in window_grid(x, w, h):
        cols = len(xs)
        roll = rnd.random()
        if roll < 0.16:
            cls = "on"
        elif roll < 0.21:
            cls = "off"   # lit, switches off for a while
        elif roll < 0.25:
            cls = "late"  # dark, switches on for a while
        else:
            continue
        n = min(cols, rnd.choice((1, 2, 2)))
        k0 = rnd.randrange(cols - n + 1)
        col = rnd.choice(WARM)
        anim = ""
        if cls != "on":
            anim = f' style="animation-duration:{rnd.uniform(16, 28):.1f}s;animation-delay:-{rnd.uniform(0, 28):.1f}s"'
        lit = ""
        for wx in xs[k0:k0 + n]:
            lit += (f'<rect x="{wx - 0.8:.1f}" y="{y - 0.8:.1f}" width="{WIN_W + 1.6:.1f}" height="{WIN_H + 1.6:.1f}" '
                      f'rx=".8" fill="{col}" opacity=".1"/>'
                      f'<rect x="{wx:.1f}" y="{y:.1f}" width="{WIN_W}" height="{WIN_H}" fill="{col}"/>')
        out += f'<g class="{cls}"{anim}>{lit}</g>'
    return out


def houses(c, theme):
    """Gabled houses along the ground. Each house carries its own windows, so a
    building in front (Stephansdom, Riesenrad) also covers the windows behind it."""
    rnd = random.Random(9)      # house shapes: the same in both themes
    lights = random.Random(10)  # windows: a separate stream, so they never move a house
    out = []
    x = 480
    skip = [(532, 690), (772, 864)]
    while x < 880:
        w = rnd.uniform(16, 30)
        h = rnd.uniform(12, 26)
        if not any(a < x + w / 2 < b for a, b in skip) or rnd.random() < 0.5:
            out.append(f'<path d="M{x:.1f} {GROUND} V{GROUND - h:.1f} L{x + w / 2:.1f} {GROUND - h - 8:.1f} '
                       f'L{x + w:.1f} {GROUND - h:.1f} V{GROUND}Z" fill="{c["city"]}"/>')
            out.append(windows(lights, x, w, h) if theme == "dark" else panes(c, x, w, h))
        x += w + rnd.uniform(-4, 3)
    return "".join(out)


def stephansdom(c, theme):
    """Stephansdom: gothic south tower and the steep zigzag tile roof."""
    f = c["city"]
    tx = 548  # south tower axis
    tower = [
        f'<rect x="{tx - 11}" y="146" width="22" height="{GROUND - 146}" fill="{f}"/>',
        f'<path d="M{tx - 13} 147 L{tx - 8} 136 L{tx - 3} 147 Z M{tx + 3} 147 L{tx + 8} 136 L{tx + 13} 147 Z '
        f'M{tx - 5} 147 L{tx} 132 L{tx + 5} 147 Z" fill="{f}"/>',
        f'<path d="M{tx - 9} 147 L{tx - 7.5} 118 H{tx + 7.5} L{tx + 9} 147 Z" fill="{f}"/>',
        f'<path d="M{tx - 9.5} 119 L{tx - 5.5} 109 L{tx - 1.5} 119 Z M{tx + 1.5} 119 L{tx + 5.5} 109 L{tx + 9.5} 119 Z" fill="{f}"/>',
    ]
    # spire with crockets (small outward ticks along both edges)
    left, right = [], []
    top_y, base_y, half = 56.0, 118.0, 5.2
    steps = 12
    for i in range(steps + 1):
        y = base_y - (base_y - top_y) * i / steps
        w = half * (1 - i / steps)
        left.append((tx - w, y))
        right.append((tx + w, y))
    d = f"M{tx - half} {base_y}"
    for (x, y) in left[1:]:
        d += f" L{x:.1f} {y + 2.2:.1f} L{x - 1.1:.1f} {y + 0.8:.1f} L{x:.1f} {y:.1f}"
    for (x, y) in reversed(right[:-1]):
        d += f" L{x + 1.1:.1f} {y - 1.4:.1f} L{x:.1f} {y:.1f}" if y < base_y else f" L{x:.1f} {y:.1f}"
    d += " Z"
    tower.append(f'<path d="{d}" fill="{f}"/>')
    tower.append(f'<path d="M{tx} {top_y} V{top_y - 7} M{tx - 2.5} {top_y - 4.5} H{tx + 2.5}" stroke="{f}" stroke-width="1.2"/>')
    # nave: walls and the steep roof with rows of coloured zigzag tiles
    x0, x1, wall, ridge = 560, 662, 160, 102
    roof_pts = f"{x0 - 4},{wall} {x0 + 14},{ridge} {x1 - 14},{ridge} {x1 + 4},{wall}"
    nave = (f'<rect x="{x0}" y="{wall}" width="{x1 + 22 - x0}" height="{GROUND - wall}" fill="{f}"/>'
            f'<clipPath id="roof-{theme}"><polygon points="{roof_pts}"/></clipPath>'
            f'<polygon points="{roof_pts}" fill="{c["roof"][2]}"/>')
    rows = ""
    for r, y in enumerate(range(ridge + 7, wall + 4, 8)):
        col = c["roof"][r % 4]
        zz = f"M{x0 - 10} {y}" + "".join(f" l5 -5 l5 5" for _ in range(13))
        rows += f'<path d="{zz}" fill="none" stroke="{col}" stroke-width="3.2" stroke-linejoin="miter"/>'
    nave += (f'<g clip-path="url(#roof-{theme})">{rows}</g>'
             f'<polygon points="{roof_pts}" fill="none" stroke="{f}" stroke-width="1.6"/>'
             # the east tower beside the nave
             # upright walls and a symmetric pointed roof on the same axis
             f'<rect x="{x1}" y="{wall}" width="22" height="{GROUND - wall}" fill="{f}"/>'
             f'<path d="M{x1 - 1} {wall} L{x1 + 11} {wall - 26} L{x1 + 23} {wall} Z" fill="{f}"/>')
    dom = nave + "".join(tower)
    # Light on the stone: floodlight from the ground at night, sunlight from
    # the sky by day. The same walls, tower and spire take the wash.
    lit = (f'<rect x="{tx - 11}" y="146" width="22" height="{GROUND - 146}"/>'
           f'<path d="M{tx - 9} 147 L{tx - 7.5} 118 H{tx + 7.5} L{tx + 9} 147 Z"/>'
           f'<path d="{d}"/>'
           # nave and east tower in one rect, so no seam shows where they meet
           f'<rect x="{x0}" y="{wall}" width="{x1 + 22 - x0}" height="{GROUND - wall}"/>')
    stops = ((0, ".2"), (.35, ".07"), (1, "0")) if theme == "dark" else ((0, ".06"), (.5, ".16"), (1, ".26"))
    dom += (f'<linearGradient id="wash-{theme}" gradientUnits="userSpaceOnUse" x1="0" y1="{GROUND}" x2="0" y2="50">'
            + "".join(f'<stop offset="{o}" stop-color="{c["flood"]}" stop-opacity="{a}"/>' for o, a in stops)
            + f'</linearGradient><g fill="url(#wash-{theme})">{lit}</g>')

    # Gothic lancet windows, dark against the lit stone.
    def lancet(cx, top, w, h):
        return (f'M{cx - w / 2:.1f} {top + h:.1f} V{top + w * 0.7:.1f} '
                f'Q{cx - w / 2:.1f} {top:.1f} {cx:.1f} {top - w * 0.3:.1f} '
                f'Q{cx + w / 2:.1f} {top:.1f} {cx + w / 2:.1f} {top + w * 0.7:.1f} V{top + h:.1f} Z')
    arches = "".join(lancet(x0 + 12 + i * 19.5, wall + 9, 5.2, 19) for i in range(5))
    arches += lancet(x1 + 11, wall + 9, 4.4, 17)
    arches += lancet(tx, 157, 6, 24) + lancet(tx, 124, 4, 15)
    dom += f'<path d="{arches}" fill="{c["lancet"]}" opacity=".85"/>'
    return dom


def riesenrad(c):
    f = c["rail"]
    cx, cy, r = 820, 130, 42
    legs = (f'<path d="M{cx} {cy} L{cx - 24} {GROUND} M{cx} {cy} L{cx + 24} {GROUND} '
            f'M{cx - 14} {cy + 38} H{cx + 14}" stroke="{f}" stroke-width="3" fill="none"/>')
    spokes = "".join(
        f'<line x1="{cx}" y1="{cy}" x2="{cx + r * math.cos(a):.1f}" y2="{cy + r * math.sin(a):.1f}" stroke="{f}" stroke-width=".9"/>'
        for a in (k * 2 * math.pi / 30 for k in range(30)))
    rim = (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{f}" stroke-width="2.2"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r - 5}" fill="none" stroke="{f}" stroke-width=".9"/>')
    gondolas = ""
    for k in range(15):
        a = k * 2 * math.pi / 15
        gx, gy = cx + r * math.cos(a), cy + r * math.sin(a)
        gondolas += (f'<g transform="translate({gx:.1f} {gy:.1f})"><g>'
                     '<animateTransform attributeName="transform" type="rotate" from="0" to="-360" dur="90s" repeatCount="indefinite"/>'
                     f'<rect x="-3.6" y="0.5" width="7.2" height="5.4" rx="1" fill="{c["gondola"]}"/></g></g>')
    wheel = (f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" '
             f'dur="90s" repeatCount="indefinite"/>{spokes}{rim}{gondolas}</g>')
    hub = f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="{f}"/>'
    return legs + wheel + hub


def header(theme):
    """Animated header: Grossglockner and the Alps behind Vienna."""
    t, c = THEMES[theme], COL[theme]
    rnd = random.Random(1)
    sky = ""
    if theme == "dark":
        for _ in range(34):
            x, y = rnd.uniform(420, 875), rnd.uniform(10, 84)
            sky += (f'<circle class="s" cx="{x:.0f}" cy="{y:.0f}" r="{rnd.choice((0.6, 0.9, 1.2))}" fill="#e6edf3" '
                    f'style="animation-delay:-{rnd.uniform(0, 5):.1f}s"/>')
        sky += (f'<g filter="url(#blur)" opacity=".55"><circle cx="852" cy="34" r="26" fill="{c["glow"]}"/></g>'
                f'<circle cx="852" cy="34" r="11" fill="{c["sun"]}"/>'
                f'<circle cx="856" cy="31" r="10" fill="{t["card"]}" opacity=".9"/>')
    else:
        sky += (f'<g filter="url(#blur)" opacity=".9"><circle class="pulse" cx="846" cy="40" r="34" fill="{c["glow"]}"/></g>'
                f'<circle cx="846" cy="40" r="13" fill="{c["sun"]}"/>')
        for k, (x, y, s) in enumerate(((560, 40, 1.0), (690, 26, 0.8))):
            sky += (f'<g class="cl c{k}" opacity=".9"><ellipse cx="{x}" cy="{y}" rx="{26 * s:.0f}" ry="{7 * s:.0f}" fill="{c["cloud"]}"/>'
                    f'<ellipse cx="{x + 10 * s:.0f}" cy="{y - 5 * s:.0f}" rx="{14 * s:.0f}" ry="{7 * s:.0f}" fill="{c["cloud"]}"/></g>')
    alps_pts = pts(alps())
    snow = (f'<clipPath id="ac"><polygon points="{alps_pts}"/></clipPath>')
    far = (f'<g class="far"><polygon points="{alps_pts}" fill="{c["alps"]}"/>'
           f'<g clip-path="url(#ac)"><polygon points="{pts(snowline())}" fill="{c["snow"]}"/>'
           f'<path d="M738 36 L745 52 L752 60 L766 80 L758 92 L744 84 L741 62 Z" fill="{c["snowshade"]}" opacity=".9"/></g></g>')
    near = f'<path d="{hills()}" fill="{c["hills"]}"/>'
    city = (houses(c, theme) + stephansdom(c, theme) + riesenrad(c) +
            f'<rect x="300" y="{GROUND - 1}" width="580" height="{H - GROUND + 1}" fill="{c["city"]}"/>')
    style = (".s{animation:tw 4.5s ease-in-out infinite}@keyframes tw{0%,100%{opacity:.2}50%{opacity:.95}}"
             ".off,.late{animation:lt 20s ease-in-out infinite}.late{opacity:0;animation-name:lt2}"
             "@keyframes lt{0%,62%{opacity:1}66%,94%{opacity:0}98%,100%{opacity:1}}"
             "@keyframes lt2{0%,62%{opacity:0}66%,94%{opacity:1}98%,100%{opacity:0}}"
             ".far{animation:par 40s ease-in-out infinite alternate}@keyframes par{to{transform:translateX(-14px)}}"
             ".pulse{animation:pl 6s ease-in-out infinite;transform-box:fill-box;transform-origin:center}"
             "@keyframes pl{0%,100%{transform:scale(1)}50%{transform:scale(1.12)}}"
             ".cl{animation:dr 60s linear infinite alternate}.c1{animation-duration:80s}"
             "@keyframes dr{to{transform:translateX(-70px)}}")
    defs = ('<filter id="blur" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="14"/></filter>'
            f'<clipPath id="c"><rect width="{W}" height="{H}" rx="16"/></clipPath>'
            '<linearGradient id="fade" x1="0" x2="1"><stop offset=".43" stop-color="#fff" stop-opacity="0"/>'
            '<stop offset=".56" stop-color="#fff"/></linearGradient>'
            f'<mask id="m"><rect width="{W}" height="{H}" fill="url(#fade)"/></mask>{snow}')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
        'aria-label="Thomas. Infrastructure, self-hosting and native apps. IT consultant in Austria. '
        'Illustration: Grossglockner and the Alps behind Vienna with the Stephansdom and the Riesenrad.">'
        f"<style>text{{font-family:{FONT}}}.mono{{font-family:{MONO}}}{style}{REDUCED}</style><defs>{defs}</defs>"
        f'<g clip-path="url(#c)"><rect width="{W}" height="{H}" fill="{t["card"]}"/>'
        f'<g mask="url(#m)">{sky}{far}{near}{city}</g></g>'
        f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="{t["border"]}"/>'
        f'<text x="44" y="92" font-size="46" font-weight="700" letter-spacing="-1" fill="{t["text"]}">Thomas</text>'
        f'<text x="46" y="128" font-size="18" fill="{t["text"]}">Infrastructure, self-hosting and native apps.</text>'
        f'<text x="46" y="160" font-size="13" class="mono" fill="{t["muted"]}">IT consultant · Austria</text>'
        "</svg>"
    )


# ---------------------------------------------------------------- cards

def latest_version(repo):
    owner = repo.split("/")[0]
    rel = gh_optional(owner, "api", f"repos/{repo}/releases/latest")
    if rel and rel.get("tag_name"):
        return rel["tag_name"]
    tags = gh_optional(owner, "api", f"repos/{repo}/tags?per_page=1") or []
    return tags[0]["name"] if tags else None


def repo_meta(repo):
    r = gh(repo.split("/")[0], "api", f"repos/{repo}")
    return dict(lang=r.get("language") or "", version=latest_version(repo))


def icon_markup(theme):
    """App icon from the encrypted-memories repo, inlined as a nested SVG."""
    name = "EncryptedMemories-dark.svg" if theme == "dark" else "EncryptedMemories.svg"
    raw = gh(FEATURED["repo"].split("/")[0], "api", f"repos/{FEATURED['repo']}/contents/Branding/{name}")["content"]
    svg = base64.b64decode(raw).decode()
    if re.search(r"<script|href=|on\w+=", svg, re.I):
        raise SystemExit(f"refusing to inline {name}: it contains scripts or links")
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S)
    inner = re.sub(r'id="', f'id="{theme}-', inner)
    inner = re.sub(r'url\(#', f'url(#{theme}-', inner)
    return inner


def featured(theme, meta):
    t = THEMES[theme]
    w, h = 880, 230
    p = FEATURED
    o = [svg_open(w, h, f"{p['title']}: {p['tagline']} {' '.join(p['lines'])}"),
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15.5" fill="{t["card"]}" stroke="{t["border"]}"/>',
         f'<svg x="36" y="40" width="150" height="150" viewBox="0 0 1024 1024">{icon_markup(theme)}</svg>',
         f'<text x="218" y="66" font-size="12" class="mono" fill="{t["muted"]}">{esc(p["repo"])}</text>',
         f'<text x="218" y="100" font-size="28" font-weight="700" letter-spacing="-.4" fill="{t["text"]}">{esc(p["title"])}</text>',
         f'<text x="218" y="128" font-size="16" fill="{t["text"]}">{esc(p["tagline"])}</text>']
    for i, line in enumerate(p["lines"]):
        o.append(f'<text x="218" y="{154 + i * 20}" font-size="14" fill="{t["muted"]}">{esc(line)}</text>')
    x = 218
    chips = p["chips"] + ([meta["version"]] if meta["version"] else [])
    for i, label in enumerate(chips):
        c, cw = chip(x, 184, label, t, LANG_COLORS.get(label) if i == 0 else None)
        o.append(c)
        x += cw + 8
    o.append("</svg>")
    return "".join(o)


def card(theme, p, meta):
    t = THEMES[theme]
    w, h = 430, 168
    o = [svg_open(w, h, f"{p['title']}: {' '.join(p['lines'])}"),
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="13.5" fill="{t["card"]}" stroke="{t["border"]}"/>',
         f'<text x="24" y="40" font-size="18" font-weight="650" letter-spacing="-.2" fill="{t["text"]}">{esc(p["title"])}</text>',
         f'<text x="24" y="60" font-size="11.5" class="mono" fill="{t["muted"]}">{esc(p["repo"])}</text>']
    for i, line in enumerate(p["lines"]):
        o.append(f'<text x="24" y="{90 + i * 19}" font-size="13.5" fill="{t["text"]}" opacity=".86">{esc(line)}</text>')
    if meta["lang"]:
        c, _ = chip(22, 124, meta["lang"], t, LANG_COLORS.get(meta["lang"], t["muted"]))
        o.append(c)
    if meta["version"]:
        vw = len(meta["version"]) * 7 + 22
        o.append(f'<rect x="{w - 22 - vw:.0f}" y="124" width="{vw:.0f}" height="24" rx="12" fill="none" stroke="{t["border"]}"/>'
                 f'<text x="{w - 22 - vw / 2:.0f}" y="140.5" font-size="11.5" class="mono" text-anchor="middle" '
                 f'fill="{t["muted"]}">{esc(meta["version"])}</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- runner minutes

def private_repos(owner, kind):
    """Names of the account's private repositories.

    A token without access to private repositories lists none, and their
    minutes would silently count as public. GitHub reports the number of
    private repositories of an organization, so a mismatch stops the build.
    For a user account a fine-grained token gets no such number; there the
    token must have "All repositories" with "Metadata: read".
    """
    rows = gh(owner, "repo", "list", owner, "--limit", "500", "--json", "name,isPrivate")
    private = {r["name"] for r in rows if r["isPrivate"]}
    if kind == "organizations":
        expected = gh(owner, "api", f"orgs/{owner}").get("total_private_repos")
        if expected is not None and expected != len(private):
            raise GhError(f"{owner}: the token lists {len(private)} of {expected} private repositories; "
                          "give it All repositories with Metadata: read")
    return private


def collect(kind, name):
    """Per-month minutes {YYYY-MM: n}, total minutes and public-repo minutes.

    The billing report renames history when a repository is renamed and keeps
    the name after deletion, so only repositories that are private now count
    as private. Renamed or deleted repositories count as public.
    """
    private = private_repos(name, kind)
    monthly, total, public = defaultdict(float), 0.0, 0.0
    today = datetime.date.today()
    for year in range(FIRST_YEAR, today.year + 1):
        # The yearly report attributes minutes to the wrong repositories;
        # only the monthly report has correct repository names.
        if not gh(name, "api", f"{kind}/{name}/settings/billing/usage?year={year}").get("usageItems"):
            continue
        items = []
        for month in range(1, 13 if year < today.year else today.month + 1):
            items += gh(name, "api", f"{kind}/{name}/settings/billing/usage?year={year}&month={month}").get("usageItems", [])
        for i in items:
            if i["product"] != "actions" or i["unitType"] != "Minutes":
                continue
            monthly[i["date"][:7]] += i["quantity"]
            total += i["quantity"]
            if i.get("repositoryName") not in private:
                public += i["quantity"]
    return monthly, total, public


def month_range(first, last):
    y, m = map(int, first.split("-"))
    ey, em = map(int, last.split("-"))
    while (y, m) <= (ey, em):
        yield f"{y:04d}-{m:02d}"
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def mlabel(m, year=False):
    d = datetime.date(int(m[:4]), int(m[5:]), 1)
    return d.strftime("%b ’%y") if year else d.strftime("%b")


def runner_chart(theme, months, series, totals_h, since, current):
    t = THEMES[theme]
    w, h = 880, 330
    left, right, top, bottom = 36, 36, 132, 44
    pw, ph = w - left - right, h - top - bottom
    stack = [sum(s["monthly"].get(m, 0) for s in series) / 60 for m in months]
    ymax = max(stack) * 1.08
    slot = pw / len(months)
    bw = slot * 0.64
    grand = sum(totals_h)
    o = [svg_open(w, h, f"{num(grand)} hours on GitHub-hosted runners since {since}"),
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15.5" fill="{t["card"]}" stroke="{t["border"]}"/>',
         f'<text x="{left}" y="44" font-size="11.5" font-weight="600" letter-spacing="1.4" fill="{t["muted"]}">GITHUB ACTIONS</text>',
         f'<text x="{left - 2}" y="92" font-size="44" font-weight="700" letter-spacing="-1.2" fill="{t["text"]}">{num(grand)}'
         f'<tspan font-size="20" font-weight="500" letter-spacing="0" fill="{t["muted"]}" dx="8">hours of runner time since {esc(since)}</tspan></text>']
    # legend, right aligned
    lx = w - right
    for s, hours in reversed(list(zip(series, totals_h))):
        label = f'{s["name"]}  {num(hours)} h'
        lw = len(label) * 6.9 + 18
        lx -= lw
        o.append(f'<rect x="{lx:.0f}" y="34" width="10" height="10" rx="3" fill="{t[s["key"]]}"/>'
                 f'<text x="{lx + 16:.0f}" y="43.5" font-size="12.5" fill="{t["muted"]}">{esc(label)}</text>')
        lx -= 18
    base_y = top + ph
    o.append(f'<line x1="{left}" x2="{w - right}" y1="{base_y + .5}" y2="{base_y + .5}" stroke="{t["border"]}"/>')
    peak = max(range(len(months)), key=lambda i: stack[i])
    for i, m in enumerate(months):
        x = left + i * slot + (slot - bw) / 2
        y = base_y
        segs = [(s["key"], s["monthly"].get(m, 0) / 60) for s in series]
        segs = [(k, v) for k, v in segs if v > 0]
        op = ' opacity=".5"' if m == current else ""
        o.append(f'<g{op}>'
                 f'<title>{mlabel(m, True)}: {num(stack[i])} h</title>')
        for j, (key, v) in enumerate(segs):
            hgt = max(ph * v / ymax, 1.5)
            y -= hgt
            if j == len(segs) - 1:
                r = min(4, hgt, bw / 2)
                o.append(f'<path d="M{x:.1f} {y + hgt:.1f}V{y + r:.1f}Q{x:.1f} {y:.1f} {x + r:.1f} {y:.1f}'
                         f'H{x + bw - r:.1f}Q{x + bw:.1f} {y:.1f} {x + bw:.1f} {y + r:.1f}V{y + hgt:.1f}Z" fill="{t[key]}"/>')
            else:
                o.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{hgt:.1f}" fill="{t[key]}"/>')
        o.append("</g>")
        if i == peak:
            o.append(f'<text x="{x + bw / 2:.1f}" y="{y - 10:.1f}" font-size="12" font-weight="600" '
                     f'text-anchor="end" fill="{t["text"]}" dx="{bw / 2:.1f}">{num(stack[i])} h</text>')
        if m[5:] in ("01", "07") or i == 0 or i == len(months) - 1:
            lab = "now" if m == current else mlabel(m, True)
            o.append(f'<text x="{x + bw / 2:.1f}" y="{h - 20}" font-size="11.5" text-anchor="middle" '
                     f'fill="{t["muted"]}">{lab}</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- main

def picture(name, alt, width=None):
    wattr = f' width="{width}"' if width else ""
    return ("<picture>"
            f'<source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark.svg">'
            f'<img alt="{esc(alt)}" src="assets/{name}-light.svg"{wattr}>'
            "</picture>")


def main():
    ASSETS.mkdir(exist_ok=True)
    fmeta = repo_meta(FEATURED["repo"])
    metas = [repo_meta(p["repo"]) for p in PROJECTS]

    accounts = [(USER, *collect("users", USER))] + [(o, *collect("organizations", o)) for o in ORGS]
    series = [dict(name=n, monthly=mo, key="a" if i == 0 else "b") for i, (n, mo, _, _) in enumerate(accounts)]
    totals_h = [tot / 60 for _, _, tot, _ in accounts]
    grand_min = sum(tot for _, _, tot, _ in accounts)
    public_pct = round(100 * sum(p for *_, p in accounts) / grand_min)
    today = datetime.date.today()
    current = f"{today.year}-{today.month:02d}"
    first = min(m for s in series for m in s["monthly"])
    months = list(month_range(first, current))
    since = datetime.date(int(first[:4]), int(first[5:]), 1).strftime("%B %Y")

    for theme in THEMES:
        (ASSETS / f"header-{theme}.svg").write_text(header(theme))
        (ASSETS / f"encrypted-memories-{theme}.svg").write_text(featured(theme, fmeta))
        for p, meta in zip(PROJECTS, metas):
            slug = p["repo"].split("/")[1]
            (ASSETS / f"{slug}-{theme}.svg").write_text(card(theme, p, meta))
        (ASSETS / f"runner-time-{theme}.svg").write_text(
            runner_chart(theme, months, series, totals_h, since, current))

    alt = (f"{num(grand_min / 60)} hours on GitHub-hosted runners since {since}: "
           + ", ".join(f"{n} {num(hh)} h" for (n, *_), hh in zip(accounts, totals_h)))
    block = "\n".join([
        START,
        picture("runner-time", alt),
        "",
        f"<sub>{public_pct} % of that ran in public repositories, where GitHub-hosted runners "
        f"are free. I hope it stays that way. Updated {today.isoformat()}.</sub>",
        END])
    text = README.read_text()
    README.write_text(re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S))
    print(f"assets written; {num(grand_min / 60)} h, {public_pct} % public")


if __name__ == "__main__":
    main()
