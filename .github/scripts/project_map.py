"""Generate an animated "project galaxy" SVG of a GitHub user's public repos.

Avatar in the middle, one hub per language around it, repos on the outer
ring. Node size follows stars; dashed lines join repos that share topics.
Writes a dark and a light variant. Standard library only.

Usage: python project_map.py <user> <out_dir> [--exclude a,b,c]
Set GITHUB_TOKEN to avoid the unauthenticated rate limit.
"""

import base64
import html
import json
import math
import os
import sys
import urllib.request

API = "https://api.github.com"
W, H = 1000, 660
CX, CY = W / 2, 315
HUB_R = 125            # radius of the language-hub ring
RING_RX, RING_RY = 310, 225  # outer ring of repos (ellipse)

LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178C6", "JavaScript": "#F1E05A",
    "HTML": "#E34C26", "Jupyter Notebook": "#DA5B0B", "Dart": "#00B4AB",
    "Java": "#B07219", "PHP": "#4F5D95", "Go": "#00ADD8", "Rust": "#DEA584",
    "Other": "#8B949E",
}
LANG_ICONS = {  # skillicons.dev ids; missing ones fall back to text
    "Python": "py", "TypeScript": "ts", "JavaScript": "js", "HTML": "html",
    "Dart": "dart", "Java": "java", "PHP": "php", "Go": "go", "Rust": "rust",
}
THEMES = {
    "dark": dict(bg="#0d1117", text="#e6edf3", muted="#8b949e", edge="#30363d",
                 topic="#2bb58f", star="#ffffff", ring="#2bb58f", card="#161b22"),
    "light": dict(bg="#ffffff", text="#1f2328", muted="#57606a", edge="#d0d7de",
                  topic="#0e7c66", star="#57606a", ring="#0e7c66", card="#f6f8fa"),
}


def fetch(url, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"Accept": accept, "User-Agent": "project-map"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(API):
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def data_uri(url, mime):
    try:
        return f"data:{mime};base64," + base64.b64encode(fetch(url, "*/*")).decode()
    except Exception as e:  # an icon is decoration: never fail the build over one
        print(f"warn: could not fetch {url}: {e}", file=sys.stderr)
        return None


def short(name, n=22):
    return name if len(name) <= n else name[: n - 1] + "…"


def esc(s):
    return html.escape(s, quote=True)


def build(user, exclude):
    profile = json.loads(fetch(f"{API}/users/{user}"))
    repos = json.loads(fetch(f"{API}/users/{user}/repos?per_page=100&type=owner&sort=pushed"))
    repos = [r for r in repos
             if not r["fork"] and not r["archived"] and r["name"] not in exclude
             and r["name"].lower() != user.lower()]

    groups = {}
    for r in repos:
        groups.setdefault(r["language"] or "Other", []).append(r)
    # biggest language first, "Other" last
    langs = sorted(groups, key=lambda l: (l == "Other", -len(groups[l]), l))
    for l in langs:
        groups[l].sort(key=lambda r: (-r["stargazers_count"], r["name"].lower()))

    avatar = data_uri(profile["avatar_url"] + "&s=160", "image/png")
    icons = {l: data_uri(f"https://skillicons.dev/icons?i={LANG_ICONS[l]}", "image/svg+xml")
             for l in langs if l in LANG_ICONS}

    # --- layout: each language owns a sector proportional to its repo count
    total = len(repos)
    hubs, nodes = {}, []
    angle = -math.pi / 2 - math.pi * len(groups[langs[0]]) / total  # first sector centred on top
    for l in langs:
        span = 2 * math.pi * len(groups[l]) / total
        mid = angle + span / 2
        hubs[l] = (CX + HUB_R * math.cos(mid), CY + HUB_R * 0.82 * math.sin(mid), len(groups[l]))
        k = len(groups[l])
        for i, r in enumerate(groups[l]):
            a = angle + span * (i + 0.5) / k
            jitter = 1.0 if (len(nodes) % 2 == 0) else 0.86  # two rings so labels breathe
            x = CX + RING_RX * jitter * math.cos(a)
            y = CY + RING_RY * jitter * math.sin(a)
            nodes.append(dict(repo=r, lang=l, x=x, y=y, a=a,
                              r=7 + 3.2 * math.sqrt(r["stargazers_count"])))
        angle += span

    # repo<->repo links across languages: share at least two topics
    # (repos of one language are already joined through their hub)
    links = []
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            if nodes[i]["lang"] == nodes[j]["lang"]:
                continue
            shared = set(nodes[i]["repo"]["topics"]) & set(nodes[j]["repo"]["topics"])
            if len(shared) >= 2:
                links.append((nodes[i], nodes[j], len(shared)))

    return profile, langs, groups, hubs, nodes, links, avatar, icons


def render(theme, model):
    profile, langs, groups, hubs, nodes, links, avatar, icons = model
    t = THEMES[theme]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
           f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif" '
           f'role="img" aria-label="Map of {esc(profile["login"])}\'s repositories">']
    out.append(f"""<style>
  .flow {{ stroke-dasharray: 4 7; animation: flow 2.4s linear infinite; }}
  .topic {{ stroke-dasharray: 2 6; animation: flow 4s linear infinite reverse; }}
  .pop {{ transform-box: fill-box; transform-origin: center;
          animation: pop .7s cubic-bezier(.2,1.4,.4,1); }}
  .float {{ animation: float 6s ease-in-out infinite alternate; }}
  .pulse {{ transform-box: fill-box; transform-origin: center; animation: pulse 3s ease-out infinite; }}
  .tw {{ animation: tw 3s ease-in-out infinite alternate; }}
  .orbit {{ transform-origin: {CX}px {CY}px; animation: spin 90s linear infinite; }}
  @keyframes flow {{ to {{ stroke-dashoffset: -44; }} }}
  @keyframes pop {{ from {{ transform: scale(.2); }} to {{ transform: scale(1); }} }}
  @keyframes float {{ from {{ transform: translateY(-3px); }} to {{ transform: translateY(3px); }} }}
  @keyframes pulse {{ 0% {{ opacity: .7; transform: scale(1); }} 100% {{ opacity: 0; transform: scale(1.7); }} }}
  @keyframes tw {{ from {{ opacity: .15; }} to {{ opacity: .8; }} }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  text {{ fill: {t["text"]}; }}
  .muted {{ fill: {t["muted"]}; }}
</style>""")
    out.append(f'<rect width="{W}" height="{H}" rx="16" fill="{t["bg"]}"/>')
    out.append(f'<defs><clipPath id="av"><circle cx="{CX}" cy="{CY}" r="38"/></clipPath>'
               f'<radialGradient id="glow"><stop offset="0" stop-color="{t["ring"]}" stop-opacity=".18"/>'
               f'<stop offset="1" stop-color="{t["ring"]}" stop-opacity="0"/></radialGradient></defs>')

    # starfield (deterministic pseudo-random)
    out.append('<g class="orbit">')
    seed = 7
    for i in range(70):
        seed = (seed * 1103515245 + 12345) % 2**31
        x, seed = seed % W, (seed * 1103515245 + 12345) % 2**31
        y = seed % H
        out.append(f'<circle class="tw" cx="{x}" cy="{y}" r="{0.6 + (i % 3) * 0.4}" fill="{t["star"]}" '
                   f'style="animation-delay:{(i % 10) * 0.3:.1f}s"/>')
    out.append("</g>")
    out.append(f'<circle cx="{CX}" cy="{CY}" r="260" fill="url(#glow)"/>')
    out.append(f'<ellipse cx="{CX}" cy="{CY}" rx="{RING_RX}" ry="{RING_RY}" fill="none" '
               f'stroke="{t["edge"]}" stroke-width="1" stroke-dasharray="1 5" opacity=".6"/>')

    # edges
    out.append('<g fill="none">')
    for a, b, n in links:
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        qx, qy = mx + (CX - mx) * 0.2, my + (CY - my) * 0.2  # bow slightly toward the centre
        out.append(f'<path class="topic" d="M{a["x"]:.1f},{a["y"]:.1f} Q{qx:.1f},{qy:.1f} {b["x"]:.1f},{b["y"]:.1f}" '
                   f'stroke="{t["topic"]}" stroke-width="{0.6 + 0.3 * n:.1f}" opacity=".55"/>')
    for nd in nodes:
        hx, hy, _ = hubs[nd["lang"]]
        out.append(f'<path class="flow" d="M{hx:.1f},{hy:.1f} L{nd["x"]:.1f},{nd["y"]:.1f}" '
                   f'stroke="{LANG_COLORS.get(nd["lang"], LANG_COLORS["Other"])}" stroke-width="1.2" opacity=".55"/>')
    for l in langs:
        hx, hy, _ = hubs[l]
        out.append(f'<path class="flow" d="M{CX},{CY} L{hx:.1f},{hy:.1f}" stroke="{t["muted"]}" '
                   f'stroke-width="1.4" opacity=".6"/>')
    out.append("</g>")

    # repo nodes
    for i, nd in enumerate(nodes):
        r, col = nd["repo"], LANG_COLORS.get(nd["lang"], LANG_COLORS["Other"])
        c, sn = math.cos(nd["a"]), math.sin(nd["a"])
        stars = r["stargazers_count"]
        if abs(c) < (0.3 if sn < 0 else 0.5):  # near the top or bottom: label above / below the node
            lx, anchor = nd["x"], "middle"
            ly = nd["y"] - nd["r"] - 18 if sn < 0 else nd["y"] + nd["r"] + 14
        else:
            lx = nd["x"] + (nd["r"] + 6) * (1 if c >= 0 else -1)
            anchor = "start" if c >= 0 else "end"
            ly = nd["y"] - 1
        out.append(f'<a href="{esc(r["html_url"])}"><g class="pop" style="animation-delay:{0.4 + i * 0.06:.2f}s">'
                   f'<g class="float" style="animation-delay:-{(i * 0.7) % 6:.1f}s">'
                   f'<title>{esc(r["name"])}: {esc(r["description"] or "")}</title>'
                   f'<circle cx="{nd["x"]:.1f}" cy="{nd["y"]:.1f}" r="{nd["r"] + 4:.1f}" fill="{col}" opacity=".18"/>'
                   f'<circle cx="{nd["x"]:.1f}" cy="{nd["y"]:.1f}" r="{nd["r"]:.1f}" fill="{col}" '
                   f'stroke="{t["bg"]}" stroke-width="2"/>'
                   f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="12" font-weight="600" '
                   f'text-anchor="{anchor}">{esc(short(r["name"]))}</text>'
                   f'<text class="muted" x="{lx:.1f}" y="{ly + 13:.1f}" font-size="10" '
                   f'text-anchor="{anchor}">★ {stars}</text>'
                   f'</g></g></a>')

    # language hubs
    for i, l in enumerate(langs):
        hx, hy, n = hubs[l]
        col = LANG_COLORS.get(l, LANG_COLORS["Other"])
        hr = 15 + 3 * math.sqrt(n)
        out.append(f'<g class="pop" style="animation-delay:{0.2 + i * 0.08:.2f}s"><title>{esc(l)}: {n} repos</title>'
                   f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{hr + 5:.1f}" fill="{col}" opacity=".22"/>'
                   f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{hr:.1f}" fill="{t["card"]}" stroke="{col}" stroke-width="2.5"/>')
        if icons.get(l):
            s = hr * 1.25
            out.append(f'<image href="{icons[l]}" x="{hx - s / 2:.1f}" y="{hy - s / 2:.1f}" width="{s:.1f}" height="{s:.1f}"/>')
        else:
            label = "".join(w[0] for w in l.split())[:3] if " " in l else l[:3]
            out.append(f'<text x="{hx:.1f}" y="{hy + 4:.1f}" font-size="11" font-weight="700" '
                       f'text-anchor="middle" style="fill:{col}">{esc(label)}</text>')
        out.append("</g>")

    # avatar
    out.append(f'<circle class="pulse" cx="{CX}" cy="{CY}" r="42" fill="none" stroke="{t["ring"]}" stroke-width="2"/>')
    out.append(f'<circle cx="{CX}" cy="{CY}" r="42" fill="{t["card"]}" stroke="{t["ring"]}" stroke-width="3"/>')
    if avatar:
        out.append(f'<image href="{avatar}" x="{CX - 38}" y="{CY - 38}" width="76" height="76" clip-path="url(#av)"/>')

    # legend
    x = 32
    for l in langs:
        col = LANG_COLORS.get(l, LANG_COLORS["Other"])
        label = f"{l} · {len(groups[l])}"
        out.append(f'<circle cx="{x + 5}" cy="{H - 26}" r="5" fill="{col}"/>'
                   f'<text class="muted" x="{x + 15}" y="{H - 22}" font-size="12">{esc(label)}</text>')
        x += 30 + len(label) * 6.6
    out.append(f'<text class="muted" x="{W - 32}" y="{H - 22}" font-size="11" text-anchor="end" opacity=".8">'
               f'size = stars · dashed teal = shared topics</text>')
    out.append("</svg>")
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    exclude = set()
    if "--exclude" in args:
        i = args.index("--exclude")
        exclude = {x.strip() for x in args[i + 1].split(",") if x.strip()}
        del args[i:i + 2]
    user, out_dir = args[0], args[1]
    os.makedirs(out_dir, exist_ok=True)
    model = build(user, exclude)
    for theme, name in (("dark", "project-map-dark.svg"), ("light", "project-map.svg")):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(render(theme, model))
        print(f"wrote {name}")


if __name__ == "__main__":
    main()
