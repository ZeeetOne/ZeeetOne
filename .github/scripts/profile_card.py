"""Generate an animated "map paper" profile card SVG from a GitHub profile.

Name, bio, the repo pushed most recently, location, company, followers and
repo count come live from the GitHub API. Standard library only.

Usage: python profile_card.py <user> <out_file>
Set GITHUB_TOKEN to avoid the unauthenticated rate limit.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from project_map import API, data_uri, esc, fetch  # noqa: E402

W, H = 1000, 250
PAPER, INK, MUTED, ACCENT, GRID = "#f6f0e1", "#1f1a14", "#5c5346", "#c0392b", "#e4d9c0"


def wrap(text, width):
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    return lines + ([line] if line else [])


def render(user):
    p = json.loads(fetch(f"{API}/users/{user}"))
    repos = json.loads(fetch(f"{API}/users/{user}/repos?per_page=100&type=owner&sort=pushed"))
    recent = next((r["name"] for r in repos
                   if not r["fork"] and r["name"].lower() != user.lower()), None)
    avatar = data_uri(p["avatar_url"] + "&s=240", "image/png")

    bio = (p.get("bio") or "").strip()
    if recent:
        bio = f"{bio} Working on {recent} right now.".strip()
    meta = [x for x in (p.get("location"), p.get("company"),
                        f'{p["followers"]} followers', f'{p["public_repos"]} repositories') if x]

    ax, ay, ar = 840, 125, 62  # avatar
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         f'role="img" aria-label="Profile card of {esc(p.get("name") or user)}">']
    o.append(f"""<style>
  .serif {{ font-family: Georgia, 'Times New Roman', serif; }}
  .sans {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace; }}
  .route {{ stroke-dasharray: 3 7; animation: route 3s linear infinite; }}
  .needle {{ transform-origin: 940px 42px; animation: swing 4s ease-in-out infinite alternate; }}
  .pin {{ transform-box: fill-box; transform-origin: center bottom; animation: bob 2s ease-in-out infinite alternate; }}
  .ring {{ transform-box: fill-box; transform-origin: center; animation: ring 3s ease-out infinite; }}
  @keyframes route {{ to {{ stroke-dashoffset: -40; }} }}
  @keyframes swing {{ from {{ transform: rotate(-14deg); }} to {{ transform: rotate(10deg); }} }}
  @keyframes bob {{ from {{ transform: translateY(0); }} to {{ transform: translateY(-4px); }} }}
  @keyframes ring {{ 0% {{ opacity: .6; transform: scale(1); }} 100% {{ opacity: 0; transform: scale(1.25); }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>""")
    o.append(f'<defs><pattern id="grid" width="24" height="24" patternUnits="userSpaceOnUse">'
             f'<path d="M24 0H0V24" fill="none" stroke="{GRID}" stroke-width="1"/></pattern>'
             f'<clipPath id="av"><circle cx="{ax}" cy="{ay}" r="{ar - 5}"/></clipPath></defs>')
    o.append(f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="14" fill="{PAPER}" stroke="{GRID}" stroke-width="2"/>')
    o.append(f'<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="10" fill="url(#grid)" opacity=".8"/>')
    o.append(f'<rect x="8" y="8" width="{W - 16}" height="{H - 16}" rx="10" fill="none" stroke="{GRID}" '
             f'stroke-dasharray="2 4"/>')

    # dotted route from the text block to the avatar, with a pin
    o.append(f'<path class="route" d="M560 205 C640 230 690 150 {ax - ar - 10} {ay + 30}" fill="none" '
             f'stroke="{ACCENT}" stroke-width="2" opacity=".55"/>')
    o.append(f'<g class="pin"><path d="M560 205 c-7 -9 -11 -14 -11 -20 a11 11 0 0 1 22 0 c0 6 -4 11 -11 20z" '
             f'fill="{ACCENT}"/><circle cx="560" cy="185" r="4" fill="{PAPER}"/></g>')

    # text block
    o.append(f'<text class="mono" x="44" y="54" font-size="12" letter-spacing="3" fill="{ACCENT}">'
             f'◆ AI ENGINEER · HEALTH</text>')
    o.append(f'<text class="serif" x="42" y="104" font-size="42" font-weight="700" fill="{INK}">'
             f'{esc(p.get("name") or user)}</text>')
    for i, line in enumerate(wrap(bio, 68)[:2]):
        o.append(f'<text class="sans" x="44" y="{140 + i * 24}" font-size="17" fill="{MUTED}">{esc(line)}</text>')
    o.append(f'<text class="mono" x="44" y="212" font-size="12.5" fill="{MUTED}">'
             f'{esc("  ·  ".join(meta))}</text>')

    # avatar
    o.append(f'<circle class="ring" cx="{ax}" cy="{ay}" r="{ar}" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    o.append(f'<circle cx="{ax}" cy="{ay}" r="{ar}" fill="{PAPER}" stroke="{ACCENT}" stroke-width="5"/>')
    if avatar:
        o.append(f'<image href="{avatar}" x="{ax - ar + 5}" y="{ay - ar + 5}" width="{2 * ar - 10}" '
                 f'height="{2 * ar - 10}" clip-path="url(#av)"/>')

    # compass
    o.append(f'<g><circle cx="940" cy="42" r="20" fill="{PAPER}" stroke="{MUTED}" stroke-width="1.2"/>'
             f'<text class="mono" x="940" y="17" font-size="9" text-anchor="middle" fill="{INK}">N</text>'
             f'<g class="needle"><path d="M940 25 L945 42 L940 59 L935 42Z" fill="{ACCENT}"/>'
             f'<path d="M940 42 L945 42 L940 59 L935 42Z" fill="{INK}" opacity=".25"/></g>'
             f'<circle cx="940" cy="42" r="2" fill="{INK}"/></g>')
    o.append("</svg>")
    return "\n".join(o)


def main():
    user, out = sys.argv[1], sys.argv[2]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(user))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
