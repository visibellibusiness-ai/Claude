"""Story con le coppie dei 6 Sprint, una per squadra (richiesta di Andrea, 5/12/2026 00:15).

Coppie lette dal grafico "Sprint lineup" della diretta (due fotogrammi per squadra); nomi controllati
sulla pagina ufficiale APP (theapp.global/tour-schedule/2026-app-atlantic-cup, Meet the teams).
    python3 -m live.atlantic.lineup        # rende le due Story e le mette in coda
    python3 -m live.atlantic.lineup --relay   # coppie delle 6 rotazioni del Championship Relay
Relay: grafico "Championship lineup" della diretta (5/12/2026, due fotogrammi per squadra).
"""
from __future__ import annotations

import json
import sys

from live.atlantic.genera import (A, CARD, DISCLAIMER, EVENT, OUT, ROOT, SLUG, STATE, TAG, render)

LINEUP = {
    "eur": ("Team Europe", ["Turković / Cawston", "Fudge / Devilliers", "De Rueda / Carvajal-Lane",
                            "Carvajal-Lane / Cawston", "Fudge / De Rueda", "Turković / Devilliers"]),
    "usa": ("Team USA", ["Stewart / Camron", "Braverman / Schenk", "Maddox / Munro",
                         "Braverman / Camron", "Maddox / Schenk", "Stewart / Munro"]),
}
RELAY = {
    "eur": ("Team Europe", ["Turković / Devilliers", "Fudge / Cawston", "Carvajal-Lane / De Rueda",
                            "Carvajal-Lane / Cawston", "Turković / De Rueda", "Fudge / Devilliers"]),
    "usa": ("Team USA", ["Stewart / Camron", "Braverman / Schenk", "Maddox / Munro",
                         "Braverman / Camron", "Maddox / Schenk", "Stewart / Munro"]),
}


def row(n, names, pre="S"):
    return ('<div style="height: 100px; box-sizing: border-box; padding: 0 28px; display: flex; align-items: center; gap: 24px">'
            f'<div style="{TAG}">{pre}{n}</div>'
            f'<div class="nm" style="flex: 1; min-width: 0; font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 50px; white-space: nowrap">{names}</div></div>')


def page(title, pairs, chip="Sprint lineup", pre="S", foot="USA vs Europe"):
    sep = '<div style="height: 2px; background: #262626"></div>'
    card = f'<div style="{CARD}">' + sep.join(row(i, p, pre) for i, p in enumerate(pairs, 1)) + '</div>'
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800&family=Figtree:wght@500;700&display=swap" rel="stylesheet">
<style>body{{margin:0}}</style></head><body>
<div style="width: 1080px; height: 1920px; position: relative; overflow: hidden; background: #000000; color: #FFFFFF">
  <img src="{A}/foto_pubblico.jpg" style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; opacity: 0.35">
  <img src="{A}/app_logo.svg" alt="APP" style="position: absolute; left: 96px; top: 270px; width: 300px; height: 46px">
  <div style="position: absolute; left: 96px; top: 560px; height: 56px; padding: 0 28px; display: flex; align-items: center; background: #FFFF00; color: #000000; border-radius: 28px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 1px; text-transform: uppercase">{chip}</div>
  <div class="tt" style="position: absolute; left: 92px; top: 640px; width: 900px; font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 128px; line-height: 1; letter-spacing: -2px; white-space: nowrap">{title}</div>
  <div style="position: absolute; left: 96px; top: 806px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 40px; line-height: 1.3; color: #D9D9D9">{EVENT}</div>
  <div style="position: absolute; left: 96px; top: 900px; width: 888px">{card}</div>
  <div style="position: absolute; left: 96px; top: 1560px; width: 888px; height: 2px; background: #262626"></div>
  <div style="position: absolute; left: 96px; top: 1590px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 3px; text-transform: uppercase">{foot}</div>
  <div style="position: absolute; left: 96px; top: 1797px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 26px; line-height: 1; color: #D9D9D9; white-space: nowrap">{DISCLAIMER}</div>
  <img src="{A}/livescore.png" style="position: absolute; right: 96px; top: 1581px; width: 380px">
</div>
<script>
document.fonts.ready.then(() => document.querySelectorAll('.nm').forEach(el => {{
  let s = 50; while (el.scrollWidth > el.clientWidth && s > 40) {{ s -= 1; el.style.fontSize = s + 'px'; }} }}));
</script></body></html>"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    relay = "--relay" in sys.argv
    dati, pref = (RELAY, "relay_lineup") if relay else (LINEUP, "lineup")
    extra = dict(chip="Relay lineup", pre="R", foot="Championship Relay") if relay else {}
    nuove = []
    for k, (title, pairs) in dati.items():
        png = OUT / f"{pref}_{k}.png"
        render(page(title, pairs, **extra), png)
        print(f"Story pronta: {png.relative_to(ROOT)}")
        nuove.append(f"{pref}_{k}")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state["queue"] = [{"tipo": "story", "file": f"posts/live/{SLUG}/{n}.png"} for n in nuove]
    state["published_phases"] = sorted(set(state.get("published_phases", [])) | set(nuove))
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print(f"In coda: {nuove}")


if __name__ == "__main__":
    main()
