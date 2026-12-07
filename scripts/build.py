#!/usr/bin/env python3
"""Render the SVG assets of the profile README and refresh its numbers.

Needs the `gh` CLI, logged in with the `user` and `admin:org` scopes
(billing usage is only read). Writes assets/*.svg and the block between
the STATS markers in README.md. Only totals are published, never the names
of private repositories.

Usage: python3 -I scripts/build.py
"""
import base64
import datetime
import html
import json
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


def gh(*args):
    out = subprocess.run(["gh", *args], check=True, capture_output=True, text=True)
    return json.loads(out.stdout) if out.stdout.strip() else None


def gh_ok(*args):
    try:
        return gh(*args)
    except subprocess.CalledProcessError:
        return None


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

def header(theme):
    t = THEMES[theme]
    w, h = 880, 210
    style = (".b{animation:drift 18s ease-in-out infinite alternate;transform-box:fill-box;"
             "transform-origin:center}.b2{animation-duration:23s;animation-delay:-6s}"
             ".b3{animation-duration:29s;animation-delay:-12s}"
             "@keyframes drift{0%{transform:translate(0,0) scale(1)}"
             "50%{transform:translate(-40px,18px) scale(1.12)}"
             "100%{transform:translate(30px,-14px) scale(.94)}}")
    o = [svg_open(w, h, "Thomas. Infrastructure, self-hosting and native apps. IT consultant in Austria.", style),
         '<defs><filter id="blur" x="-50%" y="-50%" width="200%" height="200%">'
         '<feGaussianBlur stdDeviation="38"/></filter>'
         f'<clipPath id="c"><rect width="{w}" height="{h}" rx="16"/></clipPath>'
         '<pattern id="dots" width="18" height="18" patternUnits="userSpaceOnUse">'
         f'<circle cx="1.5" cy="1.5" r="1.1" fill="{t["border"]}"/></pattern>'
         '<linearGradient id="fade" x1="0" x2="1"><stop offset=".35" stop-color="#fff" stop-opacity="0"/>'
         '<stop offset="1" stop-color="#fff" stop-opacity="1"/></linearGradient>'
         '<mask id="m"><rect width="880" height="210" fill="url(#fade)"/></mask></defs>',
         f'<g clip-path="url(#c)"><rect width="{w}" height="{h}" fill="{t["card"]}"/>',
         f'<rect width="{w}" height="{h}" fill="url(#dots)" mask="url(#m)"/>',
         '<g filter="url(#blur)" opacity=".85">',
         f'<circle class="b" cx="690" cy="70" r="90" fill="{t["glow1"]}"/>',
         f'<circle class="b b2" cx="790" cy="150" r="70" fill="{t["glow2"]}"/>',
         f'<circle class="b b3" cx="600" cy="170" r="60" fill="{t["glow3"]}"/>',
         '</g></g>',
         f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="15.5" fill="none" stroke="{t["border"]}"/>',
         f'<text x="44" y="92" font-size="46" font-weight="700" letter-spacing="-1" fill="{t["text"]}">Thomas</text>',
         f'<text x="46" y="128" font-size="18" fill="{t["text"]}">Infrastructure, self-hosting and native apps.</text>',
         f'<text x="46" y="160" font-size="13" class="mono" fill="{t["muted"]}">IT consultant · Austria</text>',
         '</svg>']
    return "".join(o)


# ---------------------------------------------------------------- cards

def latest_version(repo):
    rel = gh_ok("api", f"repos/{repo}/releases/latest")
    if rel and rel.get("tag_name"):
        return rel["tag_name"]
    tags = gh_ok("api", f"repos/{repo}/tags?per_page=1") or []
    return tags[0]["name"] if tags else None


def repo_meta(repo):
    r = gh("api", f"repos/{repo}")
    return dict(lang=r.get("language") or "", version=latest_version(repo))


def icon_markup(theme):
    """App icon from the encrypted-memories repo, inlined as a nested SVG."""
    name = "EncryptedMemories-dark.svg" if theme == "dark" else "EncryptedMemories.svg"
    raw = gh("api", f"repos/{FEATURED['repo']}/contents/Branding/{name}")["content"]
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

def private_repos(owner):
    rows = gh("repo", "list", owner, "--limit", "500", "--json", "name,isPrivate")
    return {r["name"] for r in rows if r["isPrivate"]}


def collect(kind, name):
    """Per-month minutes {YYYY-MM: n}, total minutes and public-repo minutes.

    The billing report renames history when a repository is renamed and keeps
    the name after deletion, so only repositories that are private now count
    as private. Renamed or deleted repositories count as public.
    """
    private = private_repos(name)
    monthly, total, public = defaultdict(float), 0.0, 0.0
    today = datetime.date.today()
    for year in range(FIRST_YEAR, today.year + 1):
        # The yearly report attributes minutes to the wrong repositories;
        # only the monthly report has correct repository names.
        if not gh("api", f"{kind}/{name}/settings/billing/usage?year={year}").get("usageItems"):
            continue
        items = []
        for month in range(1, 13 if year < today.year else today.month + 1):
            items += gh("api", f"{kind}/{name}/settings/billing/usage?year={year}&month={month}").get("usageItems", [])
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

    accounts = [(USER, *collect("users", USER))] + [(o, *collect("orgs", o)) for o in ORGS]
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
