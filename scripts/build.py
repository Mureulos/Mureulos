"""Draws every card in assets/ and writes README.md.  Run: python3 scripts/build.py"""
import json
import os
import random
import re
import textwrap
import urllib.request
from collections import Counter
from pathlib import Path

from glyphs import Font

USER = "Mureulos"
ROOT = Path(__file__).resolve().parent.parent
SANS = Font(ROOT / "scripts/fonts/LiberationSans-Bold.ttf")
MONO = Font(ROOT / "scripts/fonts/LiberationMono-Regular.ttf")

BG, CARD, LINE = "#0a0a0a", "#141414", "#2a2a2a"
INK, DIM, ACCENT = "#f2f1ee", "#8a8a86", "#2fe071"

# Edit these to change the text on the cards.
STACK = [
    ("BACKEND", [".NET", "JAVA"]),
    ("FRONTEND", ["ANGULAR", "REACT", "TYPESCRIPT"]),
    ("DATABASE", ["POSTGRES", "SQL SERVER"]),
    ("MESSAGING", ["RABBITMQ", "KAFKA"]),
    ("CACHE", ["REDIS"]),
    ("CONTAINERS", ["DOCKER"]),
    ("PROCESS", ["SCRUM", "KANBAN"]),
    ("VERSIONING / CLOUD", ["GIT", "AZURE"]),
    ("AI_COPILOTS", ["CLAUDE", "GEMINI", "COPILOT"]),
]
ABOUT = [
    "A young full-stack dev with a dream to grow",
    "and become the best of me.",
    "",
    "Assistant developer at a technology company.",
    "Studying systems analysis and development at",
    "Fatec SP. Systems development technician,",
    "Etec de Itaquera I.",
    "",
    "Coding since 2020, out of curiosity.",
]
SHOW_REPOS = False  # set to True to bring the project cards back
# The four most recently pushed repositories are featured automatically.
# Optional nicer text for a repo: name -> (tag, [line, line]). Others use their GitHub description.
NOTES = {
    "chess-console": ("C# // SIGNALR", ["Chess in the terminal and as a", "real-time multiplayer web app."]),
    "translate-app-web": ("ANGULAR // TAILWIND", ["Front end for translating text and", "files, with personal history."]),
    "translate-app-api": (".NET 9 // OLLAMA", ["Clean Architecture + CQRS API with", "translations from a local AI model."]),
    "btg-pactual-challenge": ("JAVA", ["BTG Pactual back-end", "challenge."]),
}
LINKS = [("linkedin", "LINKEDIN", "https://linkedin.com/in/murilo-jgs/"),
         ("repos", "ALL REPOSITORIES", f"https://github.com/{USER}?tab=repositories")]


# ---------- drawing ----------
def text(s, x, y, size, fill=INK, font=MONO, track=0, sx=1.0, anchor="start"):
    if anchor == "end":
        x -= font.width(s, size, track, sx)
    elif anchor == "middle":
        x -= font.width(s, size, track, sx) / 2
    return f'<path fill="{fill}" d="{font.path(s, x, y, size, track, sx)}"/>'


def head(s, x, y, size, fill=INK, sx=0.86, **kw):
    return text(s, x, y, size, fill, SANS, -size * 0.015, sx, **kw)


def rect(x, y, w, h, fill, r=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {extra}/>'


def card(x, y, w, h, fill=CARD):
    return rect(x + .5, y + .5, w - 1, h - 1, fill, 14, f'stroke="{LINE}"')


def ruler(x, y, w, mark=0.15):
    out = "".join(rect(x + i, y, 1, 10 if i % 40 == 0 else 5, "#4a4a48") for i in range(0, int(w), 8))
    marker = rect(x + int(w * mark), y - 8, 2, 26, ACCENT)
    return out + anim("scan", marker, extra=f";--d:{int(w * (1 - 2 * mark))}px")


def cross(x, y, c=DIM):
    return rect(x - 7, y, 15, 1, c) + rect(x, y - 7, 1, 15, c)


def barcode(x, y, w, h, seed, fill=INK):
    rng, out, pos = random.Random(seed), [], 0
    while pos < w - 4:
        bar = rng.choice((1.5, 1.5, 3, 4.5))
        out.append(rect(round(x + pos, 1), y, bar, h, fill))
        pos += bar + rng.choice((1.5, 2, 3))
    return "".join(out)


# CSS animations run inside GitHub's <img>. Every element's resting state is its final state,
# so the cards still read correctly when motion is off.
CSS = """
.in{animation:in .7s cubic-bezier(.2,.7,.2,1) both}
@keyframes in{from{opacity:0;transform:translateY(14px)}}
.cell{animation:fade .5s ease-out both}
@keyframes fade{from{opacity:0}}
.grow{transform-box:fill-box;transform-origin:left;animation:grow 1.1s cubic-bezier(.2,.7,.2,1) both}
@keyframes grow{from{transform:scaleX(0)}}
.scan{animation:scan 7s ease-in-out infinite alternate}
@keyframes scan{from{transform:translateX(0)}to{transform:translateX(var(--d))}}
.blink{animation:blink 1.1s steps(1) infinite}
@keyframes blink{50%{opacity:0}}
.nudge{animation:nudge 1.4s ease-in-out infinite}
@keyframes nudge{50%{transform:translateX(12px)}}
.hot{opacity:0;animation:hot 9s linear infinite}
@keyframes hot{0%,10%{opacity:1}11%,100%{opacity:0}}
.pulse{animation:pulse 2.4s ease-in-out infinite}
@keyframes pulse{50%{opacity:.25}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def anim(cls, body, delay=0.0, extra=""):
    return f'<g class="{cls}" style="animation-delay:{delay:.2f}s{extra}">{body}</g>'


def save(name, w, h, body, label):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'role="img" aria-label="{label}"><title>{label}</title><style>{CSS}</style>{"".join(body)}</svg>')
    (ROOT / "assets" / f"{name}.svg").write_text(svg)


# ---------- data ----------
def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-builder", **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def api(path):
    token = os.environ.get("GITHUB_TOKEN")
    return json.loads(get("https://api.github.com" + path, {"Authorization": f"Bearer {token}"} if token else None))


def contributions():
    html = get(f"https://github.com/users/{USER}/contributions", {"X-Requested-With": "XMLHttpRequest"})
    tips = dict(re.findall(r'<tool-tip[^>]*?for="([^"]+)"[^>]*>\s*([\d,]+|No) contribution', html))
    days = []
    for tag in re.findall(r'<td[^>]*data-date[^>]*>', html):
        attr = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        n = tips.get(attr["id"], "No")
        days.append((attr["data-date"], int(attr["data-level"]), 0 if n == "No" else int(n.replace(",", ""))))
    if len(days) < 300:
        raise SystemExit("could not read the contribution calendar; GitHub's markup may have changed")
    return sorted(days)


# ---------- cards ----------
def hero():
    W, H = 1000, 380
    b = [card(0, 0, W, H, BG), cross(500, 30, ACCENT), rect(40, 30, 440, 1, LINE), rect(520, 30, 440, 1, LINE),
         text("01. MANIFESTO", 40, 66, 15, DIM, track=1),
         text("INDEX_CODE: MRL_v.01", 960, 66, 13, DIM, anchor="end"),
         ruler(40, 84, 920)]
    size = 150
    sx = min(0.86, 920 / SANS.width("MURILO GONZAGA", size, -size * .015))
    b += [anim("in", head("MURILO GONZAGA", 36, 232, size, sx=sx), .1),
          text("INITIALIZATION PHASE:", 40, 290, 27, INK),
          anim("in", text("FULL STACK DEV", 40 + MONO.width("INITIALIZATION PHASE: ", 27), 290, 27, ACCENT), .5),
          anim("blink", rect(48 + MONO.width("INITIALIZATION PHASE: FULL STACK DEV", 27), 268, 14, 26, ACCENT)),
          rect(40, 318, 920, 1, LINE),
          text("[LOC: SAO PAULO, BR]   [SINCE: 2020]   [USER: @MUREULOS]", 40, 351, 13, DIM),
          barcode(770, 332, 190, 28, "hero", DIM)]
    save("hero", W, H, b, "Murilo Gonzaga, full-stack developer in Sao Paulo")


def about():
    W, H = 1000, 400
    b = [card(0, 0, 636, H), text(f"{USER} / README.md", 32, 46, 13, DIM),
         head("HEY, WHAT'S UP?", 30, 108, 46)]
    b += [text(line, 32, 154 + 27 * i, 17, "#c9c8c4") for i, line in enumerate(ABOUT) if line]
    # accent signal patch
    x = 652
    b += [rect(x, 0, W - x, H, ACCENT, 14),
          text("WAYFINDING_ACTIVE", x + 28, 38, 13, BG),
          head("ZONE SP", x + 26, 134, 96, BG, sx=min(.8, 292 / SANS.width("ZONE SP", 96, -1.4))),
          rect(x + 28, 154, 292, 3, BG),
          head("CURRENTLY", x + 28, 198, 30, BG), head("STUDYING", x + 28, 230, 30, BG),
          text("ANGULAR / C# / SQL SERVER", x + 28, 262, 15, BG),
          anim("nudge", f'<path fill="{BG}" d="M{x+240} 184h26l30 29-30 29h-26l20-20h-40v-18h40z"/>'),
          barcode(x + 28, 290, 292, 66, "zone", BG),
          text("REF: SL_MRL_BR_012", x + 28, 378, 12, BG)]
    save("about", W, H, b, "About me: " + " ".join(l for l in ABOUT if l))


def stack():
    cols, tw, th = 3, 304, 104
    W, H = 1000, 74 + th * ((len(STACK) + cols - 1) // cols) + 12 * ((len(STACK) - 1) // cols) + 28
    b = [card(0, 0, W, H), text("02. LOADOUT", 32, 40, 15, DIM, track=1),
         text("STACK_MANIFEST", 968, 40, 13, DIM, anchor="end"), ruler(32, 54, 936)]
    for i, (group, items) in enumerate(STACK):
        x, y = 32 + (i % cols) * (tw + 12), 80 + (i // cols) * (th + 12)
        label = " / ".join(items)
        size = min(30, 30 * (tw - 32) / SANS.width(label, 30, -30 * .015, .86))

        def tile(bg, small, big, stroke=""):
            return (rect(x, y, tw, th, bg, 8, stroke) + text(f"{i+1:02d}  {group}", x + 16, y + 28, 12, small)
                    + head(label, x + 15, y + 78, size, big))

        # an accent highlight travels across the tiles, one per second
        b.append(anim("in", tile(BG, DIM, INK, f'stroke="{LINE}"') + anim("hot", tile(ACCENT, BG, BG), i), i * .08))
    save("stack", W, H, b, "Stack: " + ". ".join(f"{g}: {', '.join(n)}" for g, n in STACK))


def activity(days):
    W, H = 1000, 250
    total = sum(n for *_, n in days)
    label = f"{total:,}"
    b = [card(0, 0, W, H), head(label, 30, 62, 44, ACCENT),
         head("CONTRIBUTIONS IN THE LAST YEAR", 44 + SANS.width(label, 44, -.66, .86), 62, 24),
         text("03. ACTIVITY_LOG", 968, 58, 13, DIM, anchor="end")]
    import datetime as dt
    first = dt.date.fromisoformat(days[0][0])
    origin = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    colors = ["#222221", "#0f4a27", "#17783d", "#22b358", "#4dff8e"]
    weeks = (dt.date.fromisoformat(days[-1][0]) - origin).days // 7 + 1
    step = 936 / weeks
    month, last_x = None, -100
    for date, level, _ in days:
        d = dt.date.fromisoformat(date)
        week, dow = divmod((d - origin).days, 7)
        x = 32 + week * step
        if d.month != month:
            month = d.month
            if x - last_x > 40 and week < weeks - 1:
                b.append(text(d.strftime("%b").upper(), x, 96, 11, DIM))
                last_x = x
        cell = rect(round(x, 1), round(108 + dow * step, 1), round(step - 3.5, 1), round(step - 3.5, 1), colors[level], 2)
        if level == 4:
            cell = anim("pulse", cell, dow * .2)
        b.append(anim("cell", cell, week * .025 + dow * .02))
    save("activity", W, H, b, f"{total} contributions in the last year")


def metrics(user, repos):
    W, H = 1000, 230
    own = [r for r in repos if not r["fork"]]
    b = []
    for i, (name, value) in enumerate((("PUBLIC_REPOS", user["public_repos"]), ("FOLLOWERS", user["followers"]))):
        x = i * 196
        b += [card(x, 0, 180, H), text(name, x + 20, 36, 13, DIM),
              head(f"{value:02d}", x + 90, 150, 104, INK, anchor="middle"),
              barcode(x + 20, 184, 140, 24, name, DIM)]
    x = 392
    b += [card(x, 0, W - x, H), text("REPOS_BY_LANGUAGE", x + 24, 36, 13, DIM)]
    langs = Counter(r["language"] for r in own if r["language"]).most_common(5)
    top = langs[0][1] if langs else 1
    for i, (lang, n) in enumerate(langs):
        y = 58 + i * 32
        b += [text(lang.upper(), x + 24, y + 15, 14),
              rect(x + 160, y + 3, 380, 14, BG, 2),
              anim("grow", rect(x + 160, y + 3, round(380 * n / top, 1), 14, ACCENT if i == 0 else INK, 2), i * .12),
              text(f"{n:02d}", W - 24, y + 15, 14, DIM, anchor="end")]
    summary = ", ".join(f"{l} {n}" for l, n in langs)
    save("metrics", W, H, b, f"{user['public_repos']} public repos, {user['followers']} followers. {summary}")


def featured(repos):
    mine = [r for r in repos if not r["fork"] and not r["archived"] and r["name"] != USER]
    return sorted(mine, key=lambda r: r["pushed_at"], reverse=True)[:4]


def wrap(s, width=36):
    lines = textwrap.wrap(s, width)
    if len(lines) > 2:
        lines = [lines[0], lines[1][:width - 3] + "..."]
    return lines


def repo_cards(repos):
    W, H = 492, 190
    for i, r in enumerate(featured(repos)):
        name, lang = r["name"], (r["language"] or "CODE").upper()
        tag, desc = NOTES.get(name, (lang, wrap(r["description"] or f"{lang.title()} repository.")))
        title = name.upper().replace("-", "_")
        b = [card(0, 0, W, H), anim("grow", rect(24, 0, 56, 5, ACCENT), .2),
             text(f"04.{i+1}", 24, 34, 12, DIM), text(tag, W - 24, 34, 12, ACCENT, anchor="end"),
             head(title, 22, 80, 31, sx=min(.86, 444 / SANS.width(title, 31, -31 * .015)))]
        b += [text(line, 24, 112 + 21 * j, 14, "#b5b4b0") for j, line in enumerate(desc)]
        b += [barcode(24, 156, 120, 18, name, DIM), text("OPEN", W - 48, 170, 13, INK, anchor="end"),
              anim("nudge", text("->", W - 40, 170, 13, ACCENT))]
        save(f"repo-{i+1}", W, H, b, f"{name}: {' '.join(desc)}")


def buttons():
    for slug, label, _ in LINKS:
        W, H = 492, 72
        save(f"link-{slug}", W, H, [rect(0, 0, W, H, ACCENT, 14), head(label, 24, 47, 30, BG),
             head("->", W - 24, 47, 30, BG, anchor="end")], label.title())


def readme(repos):
    img = lambda n, alt, w="100%": f'<img src="assets/{n}.svg" width="{w}" alt="{alt}">'
    out = ["<!-- Generated by scripts/build.py: edit that file, not this one. -->",
           img("hero", "Murilo Gonzaga, full-stack developer"),
           img("about", "About me: assistant developer, studying at Fatec SP, currently learning Angular, C# and SQL Server"),
           img("stack", "Stack: " + ", ".join(n for _, items in STACK for n in items)),
           img("activity", "Contributions in the last year"),
           img("metrics", "Repository and language statistics")]
    cells = [f'<a href="{r["html_url"]}">{img(f"repo-{i+1}", r["name"], "49%")}</a>'
             for i, r in enumerate(featured(repos) if SHOW_REPOS else [])]
    out += [f'<p align="center">{" ".join(cells[i:i+2])}</p>' for i in range(0, len(cells), 2)]
    out.append('<p align="center">' + " ".join(
        f'<a href="{url}">{img("link-" + slug, label.title(), "49%")}</a>' for slug, label, url in LINKS) + "</p>")
    (ROOT / "README.md").write_text("\n\n".join(out) + "\n")


if __name__ == "__main__":
    (ROOT / "assets").mkdir(exist_ok=True)
    days, user, repos = contributions(), api(f"/users/{USER}"), api(f"/users/{USER}/repos?per_page=100")
    for old in (ROOT / "assets").glob("repo-*.svg"):
        old.unlink()
    hero(); about(); stack(); activity(days); metrics(user, repos)
    if SHOW_REPOS:
        repo_cards(repos)
    buttons(); readme(repos)
    print("built", len(list((ROOT / "assets").glob("*.svg"))), "cards")
