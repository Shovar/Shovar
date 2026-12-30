#!/usr/bin/env python3
"""Regenerate the profile README assets (pixel-font SVGs with twinkling stars).

Fonts: Press Start 2P and VT323 (SIL Open Font License 1.1), subset and embedded
as data URIs so the text renders in the pixel typeface inside GitHub's <img> sandbox.
Usage: python3 scripts/build_assets.py   (needs fonttools + Pillow + network access)
"""
import base64, html, io, random, re, urllib.request, zlib
from pathlib import Path
from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
CACHE = Path("/tmp/profile-fonts")
RAW = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FONTS = {"PS": "pressstart2p/PressStart2P-Regular.ttf", "VT": "vt323/VT323-Regular.ttf"}
UA = {"User-Agent": "profile-assets/1.0"}

W = 960
BG, PANEL, LINE, DIVIDER = "#090d20", "#171531", "#7666a8", "#403e75"
LILAC, BRIGHT, SOFT, INK, MUTED, DIM = "#c9a7ff", "#ffae85", "#91d8f7", "#f8f6ff", "#c7c9e6", "#799bd6"


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20).read()


def font_file(key):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / Path(FONTS[key]).name
    if not p.exists():
        p.write_bytes(get(RAW + FONTS[key]))
    return p


def esc(s):
    return html.escape(s, quote=True)


class Doc:
    """One SVG: collects body markup and the characters each font must contain."""

    def __init__(self, w, h, label):
        self.w, self.h, self.label = w, h, label
        self.body, self.chars = [], {"PS": set(), "VT": set()}

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, s, font, size, fill, anchor="start", cls="", style=""):
        self.chars[font].update(s)
        st = f' style="{style}"' if style else ""
        self.add(f'<text x="{x}" y="{y}" class="{(font.lower() + " " + cls).strip()}" font-size="{size}" fill="{fill}" '
                 f'text-anchor="{anchor}"{st}>{esc(s)}</text>')

    def rect(self, x, y, w, h, fill="none", stroke=None, extra=""):
        s = f' stroke="{stroke}" stroke-width="2"' if stroke else ""
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"{s} {extra}/>')

    def stars(self, n, seed, avoid=()):
        rnd = random.Random(seed)
        out = []
        while len(out) < n:
            x, y = rnd.randrange(8, self.w - 8, 2), rnd.randrange(8, self.h - 8, 2)
            if any(a <= x <= a + aw and b <= y <= b + ah for a, b, aw, ah in avoid):
                continue
            size = rnd.choice([2, 2, 2, 4])
            dur, delay = rnd.choice([5, 7, 9, 11]), rnd.uniform(0, 11)
            out.append(f'<rect class="s" x="{x}" y="{y}" width="{size}" height="{size}" fill="{rnd.choice([LILAC, BRIGHT, DIM])}" '
                       f'style="animation-duration:{dur}s;animation-delay:-{delay:.1f}s"/>')
        return "".join(out)

    def css(self):
        def face(key):
            f = TTFont(font_file(key))
            opts = subset.Options(); opts.flavor = "woff"; opts.layout_features = []
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(sorted(self.chars[key])) + " ")
            sub.subset(f)
            buf = io.BytesIO(); f.flavor = "woff"; f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            return f"@font-face{{font-family:'{key}';src:url(data:font/woff;base64,{b64}) format('woff')}}"
        return (face("PS") + face("VT") +
                ".ps{font-family:'PS',monospace}.vt{font-family:'VT',monospace}"
                "text{text-rendering:optimizeSpeed}"
                ".s{opacity:.3;animation:tw 7s ease-in-out infinite}"
                "@keyframes tw{0%,100%{opacity:.08}50%{opacity:.55}}"
                ".scan{opacity:.07;animation:sweep 9s linear infinite}"
                "@keyframes sweep{from{transform:translateY(-24px)}to{transform:translateY(300px)}}"
                ".cur{animation:blink 1.1s steps(1) infinite}"
                "@keyframes blink{50%{opacity:0}}"
                "@media (prefers-reduced-motion:reduce){.s{animation:none;opacity:.3}.scan,.cur{animation:none}.scan{opacity:0}}")

    def save(self, name):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
               f'role="img" aria-label="{esc(self.label)}"><style>{self.css()}</style>'
               + "".join(self.body) + "</svg>")
        (OUT / name).write_text(svg)
        print(f"{name:22s}{len(svg) / 1024:7.1f} KB")


_measure = {}


def width_of(s, font, size):
    key = (font, size)
    if key not in _measure:
        _measure[key] = ImageFont.truetype(str(font_file(font)), size)
    return _measure[key].getlength(s)


def fit(s, font, size, limit):
    if width_of(s, font, size) > limit:
        raise SystemExit(f"Text too wide ({width_of(s, font, size):.0f}>{limit}): {s}")


# ---------- icons ----------
def icon_paths(slug):
    if slug == "java":
        d = get("https://cdn.jsdelivr.net/gh/devicons/devicon@latest/icons/java/java-original.svg").decode()
        return 128, re.findall(r'<path\b[^>]*\bd="([^"]+)"', d)
    d = get(f"https://cdn.simpleicons.org/{slug}/C9A7FF").decode()
    return 24, re.findall(r'<path\b[^>]*\bd="([^"]+)"', d)


def draw_icon(doc, slug, cx, cy, size):
    if len(slug) == 1:  # letter mark for tools without a published logo
        doc.rect(cx - size / 2, cy - size / 2, size, size, "#25204a", LINE)
        doc.text(cx, cy + size * 0.18, slug, "PS", round(size * 0.45), BRIGHT, "middle")
        return
    vb, paths = icon_paths(slug)
    p = "".join(f'<path d="{d}" fill="{LILAC}"/>' for d in paths)
    doc.add(f'<g transform="translate({cx - size / 2:.1f} {cy - size / 2:.1f}) scale({size / vb:.4f})">{p}</g>')


# ---------- header ----------
def header():
    h = 360
    # Each entry is one bullet; a bullet may wrap onto continuation rows.
    role = "Software Engineer @CaixaBank Tech"
    bullets = [["Backend and platform engineering: Go, Python, C++, distributed systems"],
               ["Applied AI and LLMs: agents, local models,", "tool integration (MCP), AI-assisted coding"],
               ["Robotics and control: ROS 2, Nav2, SLAM, EKF, H∞"],
               ["DevOps: Kubernetes, Docker, GitOps, CI/CD, Grafana, Prometheus"],
               ["M.Sc. in Computer Engineering and Robotics & Automation"]]
    d = Doc(W, h, "Toni García Alcón. " + role + ". " + ". ".join(" ".join(b) for b in bullets) + ".")
    d.rect(0, 0, W, h, BG)
    d.add(d.stars(70, 11, avoid=[(36, 40, 660, 310)]))
    d.text(40, 92, "TONI GARCÍA ALCÓN", "PS", 28, INK)
    d.text(40, 142, role, "VT", 30, LILAC)
    y = 188
    for bullet in bullets:
        d.text(40, y, ">", "VT", 22, BRIGHT)
        for row in bullet:
            fit(row, "VT", 22, 650)
            d.text(64, y, row, "VT", 22, MUTED)
            y += 30
    last = bullets[-1][-1]
    d.add(f'<rect class="cur" x="{64 + width_of(last, "VT", 22) + 6:.0f}" y="{y - 30 - 16}" width="11" height="19" fill="{LILAC}"/>')
    # A ringed planet gives the header a retro space-poster silhouette.
    d.add('<defs><linearGradient id="planet" x1="0" y1="0" x2="0" y2="1">'
          '<stop stop-color="#ffbf8b"/><stop offset=".48" stop-color="#f37673"/>'
          '<stop offset="1" stop-color="#9b5baf"/></linearGradient></defs>')
    d.add('<ellipse cx="830" cy="180" rx="112" ry="31" fill="none" stroke="#799bd6" stroke-width="8" transform="rotate(-20 830 180)"/>')
    d.add('<circle cx="830" cy="180" r="68" fill="url(#planet)"/>')
    d.add('<path d="M760 211c25 15 75 13 126-6s82-44 83-61" fill="none" stroke="#ffae85" stroke-width="8"/>')
    d.rect(775, 168, 110, 4, "#e7898f")
    d.rect(786, 192, 88, 4, "#d075a2")
    d.add(f'<rect class="scan" x="0" y="0" width="{W}" height="14" fill="{LILAC}"/>')
    d.rect(0, h - 4, W, 4, DIVIDER)
    d.save("header.svg")


def chip(name, label, glyph):
    size = 22
    w = int(width_of(glyph + " " + label, "VT", size)) + 36
    d = Doc(w, 40, label)
    d.rect(1, 1, w - 2, 38, PANEL, LINE)
    d.text(18, 27, glyph, "VT", size, SOFT)
    d.text(18 + width_of(glyph + " ", "VT", size), 27, label, "VT", size, INK)
    d.save(name)


# ---------- section title ----------
def title(name, label):
    d = Doc(W, 56, label)
    d.rect(0, 0, W, 56, BG)
    d.add(d.stars(14, zlib.crc32(name.encode()) % 1000, avoid=[(0, 8, 420, 40)]))
    d.text(0, 36, ">", "PS", 18, BRIGHT)
    d.text(34, 36, label.upper(), "PS", 18, LILAC)
    d.rect(34, 47, 80, 3, BRIGHT)
    fit(label.upper(), "PS", 18, 880)
    d.save(name)


# ---------- panels ----------
def stack():
    cards = [
        ("Languages", [("Go", "go"), ("Python", "python"), ("Java", "java"), ("C++", "cplusplus"), ("Bash", "gnubash")]),
        ("Cloud-Native & Containers", [("Kubernetes", "kubernetes"), ("Docker", "docker"), ("Helm", "helm"), ("Istio", "istio")]),
        ("GitOps & CI/CD", [("Argo", "argo"), ("GitHub", "github"), ("GitLab", "gitlab"), ("Git", "git")]),
        ("Data & Observability", [("PostgreSQL", "postgresql"), ("Grafana", "grafana"), ("Prometheus", "prometheus")]),
        ("Robotics", [("ROS", "ros"), ("Gazebo", "G"), ("RViz", "R")]),
        ("AI & Agentic Tools", [("Copilot", "githubcopilot"), ("Claude", "claude"), ("Herdr", "H"), ("Orca", "O")]),
    ]
    cw, ch, gap = 300, 176, 30
    h = ch * 2 + gap
    names = ", ".join(l for _, it in cards for l, _ in it)
    d = Doc(W, h, "Tech stack: " + names)
    d.rect(0, 0, W, h, BG)
    boxes = []
    for i in range(6):
        boxes.append(((i % 3) * (cw + 30), (i // 3) * (ch + gap), cw, ch))
    d.add(d.stars(36, 5, avoid=boxes))
    for (x, y, w, hh), (ttl, items) in zip(boxes, cards):
        d.rect(x + 1, y + 1, w - 2, hh - 2, PANEL, LINE)
        d.text(x + 18, y + 32, ttl.upper(), "PS", 9, SOFT)
        fit(ttl.upper(), "PS", 9, w - 36)
        d.rect(x + 18, y + 46, w - 36, 2, DIVIDER)
        step = (w - 36) / max(len(items), 4) if len(items) < 5 else (w - 36) / 5
        for j, (label, slug) in enumerate(items):
            cx = x + 18 + step * j + step / 2
            draw_icon(d, slug, cx, y + 92, 34)
            d.text(cx, y + 148, label, "VT", 16, INK, "middle")
            fit(label, "VT", 16, step)
    d.save("tech-stack.svg")


def card_bullets(d, x, y, w, hh, head, meta, bullets):
    d.rect(x + 1, y + 1, w - 2, hh - 2, PANEL, LINE)
    d.text(x + 20, y + 40, head, "PS", 12, INK)
    d.text(x + 20, y + 70, meta, "VT", 22, MUTED)
    for i, b in enumerate(bullets):
        yy = y + 112 + i * 30
        d.rect(x + 22, yy - 12, 8, 8, LILAC)
        d.text(x + 42, yy, b, "VT", 22, INK)
        fit(b, "VT", 22, w - 64)


def work():
    jobs = [
        ("CaixaBank Tech", "Software Engineer · Apr 2025 – Present",
         ["Go microservices for multi-cluster K8s", "K8s service-publishing API + Istio + Vault",
          "GitOps automation (ArgoCD + webhooks)", "Distributed locking & write-behind cache", "Observability with Grafana"]),
        ("Ernst & Young (EY)", "Backend Developer · Sep 2022 – Apr 2025",
         ["Computer vision API (Python/OpenCV)", "Digital key SAP integration", "SAP interfaces & data pipelines"]),
    ]
    cw, h = 465, 260
    alt = " ".join(f"{a}. {b}. " + "; ".join(c) + "." for a, b, c in jobs)
    d = Doc(W, h, "Where I work. " + alt)
    d.rect(0, 0, W, h, BG)
    boxes = [(0, 0, cw, h), (cw + 30, 0, cw, h)]
    d.add(d.stars(8, 21, avoid=boxes))
    for (x, y, w, hh), (a, b, c) in zip(boxes, jobs):
        card_bullets(d, x, y, w, hh, a.upper(), b, c)
    d.save("work.svg")


def project():
    h = 470
    desc = ["Detects GNSS spoofing attacks on robot swarms by cross-checking GNSS distance",
            "against physical UWB radio distance — using a CUSUM sequential detector."]
    stats = ["Zero false positives", "~67ms detection", "2 simulated robots", "5 automated experiments"]
    ttl = "Collaborative GNSS Meaconing Detection via UWB + CUSUM"
    d = Doc(W, h, f"Featured project: {ttl}. Built with ROS 2, Gazebo, Python and Jupyter. {' '.join(desc)} "
                  "Flow: GNSS distance and UWB distance feed δ = D_UWB − D_GNSS, then CUSUM, then an alarm. "
                  + ", ".join(stats) + ". View full repository.")
    d.rect(0, 0, W, h, BG)
    d.rect(1, 1, W - 2, h - 2, PANEL, LINE)
    d.add(d.stars(26, 77, avoid=[(24, 20, W - 48, h - 40)]))
    d.text(24, 46, ttl.upper(), "PS", 13, BRIGHT)
    fit(ttl.upper(), "PS", 13, W - 48)
    x = 24
    for label, slug in [("ROS 2", "ros"), ("Gazebo", "G"), ("Python", "python"), ("Jupyter", "jupyter")]:
        w = int(width_of(label, "VT", 20)) + 52
        d.rect(x, 66, w, 36, BG, DIVIDER)
        draw_icon(d, slug, x + 20, 84, 18)
        d.text(x + 36, 91, label, "VT", 20, INK)
        x += w + 10
    for i, line in enumerate(desc):
        d.text(24, 138 + i * 28, line, "VT", 22, MUTED)
        fit(line, "VT", 22, W - 48)
    # detection flow, drawn with pixel boxes
    fy = 190
    def box(bx, by, bw, bh, label, font="VT", size=20, fill=INK):
        d.rect(bx, by, bw, bh, BG, LINE)
        d.text(bx + bw / 2, by + bh / 2 + size * .3, label, font, size, fill, "middle")
    def arrow(x1, x2, yy):
        d.rect(x1, yy - 1, x2 - x1 - 8, 3, LILAC)
        d.rect(x2 - 8, yy - 5, 3, 11, LILAC); d.rect(x2 - 5, yy - 3, 3, 7, LILAC); d.rect(x2 - 2, yy - 1, 3, 3, LILAC)
    box(24, fy, 190, 40, "GNSS distance"); box(24, fy + 56, 190, 40, "UWB distance")
    d.rect(214, fy + 19, 14, 3, LILAC); d.rect(214, fy + 75, 14, 3, LILAC); d.rect(227, fy + 19, 3, 59, LILAC)
    arrow(230, 280, fy + 48)
    d.rect(280, fy + 22, 330, 52, BG, LINE)
    d.chars["PS"].update("δ")
    d.add(f'<text x="445" y="{fy + 54}" text-anchor="middle" class="ps" font-size="12" fill="{LILAC}">δ = D_UWB - D_GNSS</text>')
    d.chars["PS"].update("δ = D_UWB - D_GNSS")
    arrow(610, 660, fy + 48)
    box(660, fy + 22, 130, 52, "CUSUM", "PS", 12, LILAC)
    arrow(790, 840, fy + 48)
    box(840, fy + 22, 96, 52, "ALARM", "PS", 11, BRIGHT)
    # stats
    sw = (W - 48 - 3 * 12) / 4
    for i, s in enumerate(stats):
        sx = 24 + i * (sw + 12)
        d.rect(sx, 330, sw, 48, BG, LINE)
        d.text(sx + sw / 2, 361, s, "VT", 20, SOFT, "middle")
        fit(s, "VT", 20, sw - 12)
    d.text(24, 430, "→ VIEW FULL REPOSITORY", "PS", 12, LILAC)
    d.rect(24, 438, width_of("→ VIEW FULL REPOSITORY", "PS", 12), 2, LILAC)
    d.save("project.svg")


def education():
    rows = [("M.Sc. Robotics & Automation Engineering — Universidad Europea de Madrid", "2025–now"),
            ("M.Sc. Computer Engineering — UPC-FIB", "2022–2024"),
            ("B.Sc. Computer Engineering — UPC-FIB", "2018–2022")]
    lang = "Spanish (native) · Catalan (native) · English (professional)"
    h = 250
    d = Doc(W, h, "Education. " + ". ".join(f"{a}, {b}" for a, b in rows) + ". Languages: " + lang)
    d.rect(0, 0, W, h, BG)
    d.add(d.stars(14, 41, avoid=[(0, 0, W, 190), (0, 200, 540, 50)]))
    for i, (a, b) in enumerate(rows):
        y = i * 60
        d.rect(1, y + 1, W - 2, 50, PANEL, LINE)
        d.rect(20, y + 21, 8, 8, LILAC)
        d.text(44, y + 34, a, "VT", 23, INK)
        d.text(W - 20, y + 34, b, "VT", 23, SOFT, "end")
        fit(a, "VT", 23, W - 44 - 140)
    d.text(0, 226, lang, "VT", 22, MUTED)
    d.save("education.svg")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    header()
    chip("chip-email.svg", "Email", "@")
    chip("chip-linkedin.svg", "LinkedIn", "in")
    chip("chip-location.svg", "Barcelona, Spain", ">")
    for f, t in [("title-stack.svg", "Tech Stack"), ("title-work.svg", "Where I work"),
                 ("title-project.svg", "Featured Project"), ("title-education.svg", "Education")]:
        title(f, t)
    stack(); work(); project(); education()
