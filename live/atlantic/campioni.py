"""Story di congratulazioni a Team USA con l'MVP (richiesta di Andrea, 5/12/2026 02:00).

Template A (Story) come lineup.py. MVP letto sul sottopancia della diretta ("Jack Munro, APP Atlantic Cup
MVP", due fotogrammi); nomi dalla pagina ufficiale APP (Meet the teams).
    python3 -m live.atlantic.campioni        # rende la Story e la mette in coda
"""
from __future__ import annotations

import json

from live.atlantic.genera import A, CARD, DISCLAIMER, EVENT, OUT, ROOT, SLUG, STATE, TAG, render

PLAYERS = [("Ronan", "Camron"), ("Christine", "Maddox"), ("Jack", "Munro"),
           ("Jill", "Braverman"), ("Aidan", "Schenk"), ("Kat", "Stewart")]
MVP = "Jack Munro"


def cell(first, last):
    return ('<div style="height: 112px; box-sizing: border-box; padding: 0 28px; display: flex; flex-direction: column; justify-content: center; background: #121212">'
            f'<div style="font-family: \'Figtree\', sans-serif; font-weight: 500; font-size: 34px; line-height: 1.2; color: #B9B9B9">{first}</div>'
            f'<div style="font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 46px; line-height: 1.15">{last}</div></div>')


def page():
    grid = ('<div style="background: #262626; border: 2px solid #262626; border-radius: 20px; overflow: hidden; '
            'display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 2px">'
            + "".join(cell(*p) for p in PLAYERS) + '</div>')
    mvp = (f'<div style="{CARD}"><div style="height: 128px; box-sizing: border-box; padding: 0 28px; display: flex; align-items: center; gap: 24px">'
           f'<div style="{TAG} background: #FFFF00; color: #000000; border-color: #FFFF00">MVP</div>'
           f'<div style="flex: 1; font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 54px; white-space: nowrap">{MVP}</div></div></div>')
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800&family=Figtree:wght@500;700&display=swap" rel="stylesheet">
<style>body{{margin:0}}</style></head><body>
<div style="width: 1080px; height: 1920px; position: relative; overflow: hidden; background: #000000; color: #FFFFFF">
  <img src="{A}/foto_pubblico.jpg" style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; opacity: 0.35">
  <img src="{A}/app_logo.svg" alt="APP" style="position: absolute; left: 96px; top: 270px; width: 300px; height: 46px">
  <div style="position: absolute; left: 96px; top: 430px; height: 56px; padding: 0 28px; display: flex; align-items: center; background: #FFFF00; color: #000000; border-radius: 28px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 1px; text-transform: uppercase">Champions</div>
  <div style="position: absolute; left: 92px; top: 510px; width: 900px; font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 128px; line-height: 1; letter-spacing: -2px">Congrats,<br>Team USA</div>
  <div style="position: absolute; left: 96px; top: 806px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 40px; line-height: 1.3; color: #D9D9D9">{EVENT}</div>
  <div style="position: absolute; left: 96px; top: 900px; width: 888px; display: flex; flex-direction: column; gap: 40px">{mvp}{grid}</div>
  <div style="position: absolute; left: 96px; top: 1560px; width: 888px; height: 2px; background: #262626"></div>
  <div style="position: absolute; left: 96px; top: 1590px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 3px; text-transform: uppercase">USA vs Europe</div>
  <div style="position: absolute; left: 96px; top: 1797px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 26px; line-height: 1; color: #D9D9D9; white-space: nowrap">{DISCLAIMER}</div>
  <img src="{A}/livescore.png" style="position: absolute; right: 96px; top: 1581px; width: 380px">
</div></body></html>"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    png = OUT / "campioni_usa.png"
    render(page(), png)
    print(f"Story pronta: {png.relative_to(ROOT)}")
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    state["queue"] = [{"tipo": "story", "file": f"posts/live/{SLUG}/campioni_usa.png"}]
    state["published_phases"] = sorted(set(state.get("published_phases", [])) | {"campioni_usa"})
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print("In coda: ['campioni_usa']")


if __name__ == "__main__":
    main()
