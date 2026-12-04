"""Story "Support Team Europe" con spazio per l'adesivo link alla diretta YouTube (Andrea, 5/12/2026 00:35).

La pubblica Andrea dall'app (l'adesivo link non passa via API). Template A a tema Europa: blu UE piatto,
stelle gialle. Nomi dalla pagina ufficiale APP (Meet the teams).
    python3 -m live.atlantic.supporto
"""
from __future__ import annotations

import math

from live.atlantic.genera import A, DISCLAIMER, EVENT, OUT, render

BLU, BLU_SCURO, GIALLO = "#003399", "#00236B", "#FFCC00"
PLAYERS = [("Glauka", "Carvajal-Lane"), ("Ben", "Cawston"), ("Ignasi", "de Rueda"),
           ("Jay", "Devilliers"), ("Megan", "Fudge"), ("Domenika", "Turković")]


def stars(cx, cy, r, size):
    pts = []
    for i in range(12):
        a = math.radians(i * 30 - 90)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        p = " ".join(f"{x + size * (1 if k % 2 == 0 else 0.4) * math.cos(math.radians(k * 36 - 90)):.1f},"
                     f"{y + size * (1 if k % 2 == 0 else 0.4) * math.sin(math.radians(k * 36 - 90)):.1f}"
                     for k in range(10))
        pts.append(f'<polygon points="{p}" fill="{GIALLO}"/>')
    return "".join(pts)


def cell(first, last):
    return ('<div style="height: 128px; box-sizing: border-box; padding: 0 28px; display: flex; flex-direction: column; justify-content: center">'
            f'<div style="font-family: \'Figtree\', sans-serif; font-weight: 500; font-size: 34px; line-height: 1.2; color: #D9D9D9">{first}</div>'
            f'<div class="nm" style="font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 48px; line-height: 1.15; color: #FFFFFF; white-space: nowrap; overflow: hidden">{last}</div></div>')


def page():
    rows = []
    for i in range(0, 6, 2):
        rows.append('<div style="display: grid; grid-template-columns: 1fr 2px 1fr">'
                    + cell(*PLAYERS[i]) + '<div style="background: #1F4AA8"></div>' + cell(*PLAYERS[i + 1]) + '</div>')
    card = (f'<div style="background: {BLU_SCURO}; border: 2px solid #1F4AA8; border-radius: 20px; overflow: hidden">'
            + '<div style="height: 2px; background: #1F4AA8"></div>'.join(rows) + '</div>')
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800&family=Figtree:wght@500;700&display=swap" rel="stylesheet">
<style>body{{margin:0}}</style></head><body>
<div style="width: 1080px; height: 1920px; position: relative; overflow: hidden; background: {BLU}; color: #FFFFFF">
  <img src="{A}/foto_pubblico.jpg" style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; opacity: 0.18">
  <svg style="position: absolute; left: 0; top: 0" width="1080" height="1920">{stars(864, 400, 96, 22)}</svg>
  <img src="{A}/app_logo.svg" alt="APP" style="position: absolute; left: 96px; top: 270px; width: 300px; height: 46px">
  <div style="position: absolute; left: 96px; top: 560px; height: 56px; padding: 0 28px; display: flex; align-items: center; gap: 14px; background: {GIALLO}; color: #000000; border-radius: 28px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 1px; text-transform: uppercase"><span style="width: 16px; height: 16px; border-radius: 8px; background: #D0021B"></span>Live now</div>
  <div style="position: absolute; left: 92px; top: 640px; width: 900px; font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 128px; line-height: 1; letter-spacing: -2px">Support<br>Team Europe</div>
  <div style="position: absolute; left: 96px; top: 934px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 40px; line-height: 1.3; color: #D9D9D9">{EVENT}</div>
  <div style="position: absolute; left: 96px; top: 1028px; width: 888px">{card}</div>
  <div style="position: absolute; left: 96px; top: 1460px; font-family: 'Outfit', sans-serif; font-weight: 700; font-size: 54px; line-height: 1">Watch live on YouTube</div>
  <div style="position: absolute; left: 96px; top: 1530px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 34px; line-height: 1; color: #D9D9D9">Tap the link below</div>
  <img src="{A}/livescore.png" style="position: absolute; right: 96px; top: 1700px; width: 300px">
  <div style="position: absolute; left: 96px; top: 1797px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 26px; line-height: 1; color: #D9D9D9; white-space: nowrap">{DISCLAIMER}</div>
</div>
<script>
document.fonts.ready.then(() => document.querySelectorAll('.nm').forEach(el => {{
  let s = 48; while (el.scrollWidth > el.clientWidth && s > 40) {{ s -= 1; el.style.fontSize = s + 'px'; }} }}));
</script></body></html>"""


if __name__ == "__main__":
    png = OUT / "support_team_europe.png"
    render(page(), png)
    print(png)
