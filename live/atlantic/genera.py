"""Story live dell'APP Atlantic Cup (USA contro Europa), 4/12/2026.

Template A adattato al formato a squadre, approvato da Andrea il 4/12/2026 (sfondo pubblico,
disclaimer in fondo, nome ufficiale). Si lancia sul Mac (serve Chrome per il render):

    python3 -m live.atlantic.genera            # rende le Story nuove e le mette in coda
    python3 -m live.atlantic.genera --tutte    # rende di nuovo tutto (per controllo), coda invariata

Dati in live/atlantic/dati.json, scritti a mano dalla diretta:
    {"sprints": [{"n": 1, "eur": ["Cawston / Turković", 14], "usa": ["Munro / Stewart", 11]}, ...],
     "relay": {"eur": 30, "usa": 27}}          # relay solo a partita finita
Uscita: posts/live/atlantic-cup-2026/*.png; coda in live/state/atlantic-cup-2026.json
(pubblicata dal workflow live-prova con LIVE_CONFIG=live/tornei/atlantic-cup-2026.json).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DATI = HERE / "dati.json"
SLUG = "atlantic-cup-2026"
OUT = ROOT / "posts" / "live" / SLUG
STATE = ROOT / "live" / "state" / f"{SLUG}.json"
CHROME = os.environ.get("CHROME") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

EVENT = "APP Atlantic Cup presented by Discover"
CHIP = "USA vs Europe"
DISCLAIMER = "APP logo and trademarks belong to their owners. Editorial use only."
A = (HERE / "assets").as_uri()

TILE = ("width: 88px; height: 88px; display: flex; align-items: center; justify-content: center; "
        "border-radius: 12px; font-family: 'Outfit', sans-serif; font-weight: 700; font-size: 60px; "
        "line-height: 1; font-variant-numeric: tabular-nums; flex: none;")
TAG = ("height: 56px; width: 104px; box-sizing: border-box; display: flex; align-items: center; justify-content: center; "
       "border-radius: 10px; border: 2px solid #3A3A3A; font-family: 'Figtree', sans-serif; font-weight: 700; "
       "font-size: 34px; letter-spacing: 2px; color: #FFFFFF; flex: none;")
CARD = ("background: #121212; border: 2px solid #262626; border-radius: 20px; overflow: hidden; "
        "display: flex; flex-direction: column")


def tile(v, lead):
    bg, fg = ("#FFFF00", "#000000") if lead else ("#262626", "#B9B9B9")
    return f'<div style="{TILE} background: {bg}; color: {fg}">{v}</div>'


def pair_row(tag, names, pts, other):
    win = pts > other
    color = "#FFFFFF" if win else "#B9B9B9"
    return (f'<div style="height: 128px; box-sizing: border-box; padding: 0 28px; display: flex; align-items: center; gap: 20px; color: {color}">'
            f'<div style="{TAG}">{tag}</div>'
            f'<div class="nm" style="flex: 1; min-width: 0; font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 54px; white-space: nowrap">{names}</div>'
            f'{tile(pts, win)}</div>')


def cup_row(label, eur, usa):
    return ('<div style="height: 128px; box-sizing: border-box; padding: 0 28px 0 36px; display: flex; align-items: center; gap: 8px">'
            f'<div style="flex: 1; font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 54px; color: #FFFFFF; white-space: nowrap">{label}</div>'
            f'<div style="{TAG} margin-right: 12px">EUR</div>{tile(eur, eur > usa)}{tile(usa, usa > eur)}'
            f'<div style="{TAG} margin-left: 12px">USA</div></div>')


def page(title, foot, eur, usa, cup_label, cup):
    rows = [("EUR", *eur, usa[1]), ("USA", *usa, eur[1])]
    rows.sort(key=lambda r: -r[2])  # chi vince sta sopra, come nel template A
    card1 = (f'<div style="{CARD}">' + pair_row(*rows[0]) + '<div style="height: 2px; background: #262626"></div>'
             + pair_row(*rows[1]) + '</div>')
    card2 = f'<div style="{CARD}">' + cup_row(cup_label, *cup) + '</div>'
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800&family=Figtree:wght@500;700&display=swap" rel="stylesheet">
<style>body{{margin:0}}</style></head><body>
<div style="width: 1080px; height: 1920px; position: relative; overflow: hidden; background: #000000; color: #FFFFFF">
  <img src="{A}/foto_pubblico.jpg" style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; opacity: 0.35">
  <img src="{A}/app_logo.svg" alt="APP" style="position: absolute; left: 96px; top: 270px; width: 300px; height: 46px">
  <div style="position: absolute; left: 96px; top: 560px; height: 56px; padding: 0 28px; display: flex; align-items: center; background: #FFFF00; color: #000000; border-radius: 28px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 1px; text-transform: uppercase">{CHIP}</div>
  <div class="tt" style="position: absolute; left: 92px; top: 640px; width: 900px; font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 128px; line-height: 1; letter-spacing: -2px; white-space: nowrap">{title}</div>
  <div style="position: absolute; left: 96px; top: 806px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 40px; line-height: 1.3; color: #D9D9D9">{EVENT}</div>
  <div style="position: absolute; left: 96px; top: 900px; width: 888px; display: flex; flex-direction: column; gap: 40px">{card1}{card2}</div>
  <div style="position: absolute; left: 96px; top: 1560px; width: 888px; height: 2px; background: #262626"></div>
  <div style="position: absolute; left: 96px; top: 1590px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 3px; text-transform: uppercase">{foot}</div>
  <div style="position: absolute; left: 96px; top: 1797px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 26px; line-height: 1; color: #D9D9D9; white-space: nowrap">{DISCLAIMER}</div>
  <img src="{A}/livescore.png" style="position: absolute; right: 96px; top: 1581px; width: 380px">
</div>
<script>
// testi lunghi: i nomi scendono fino a 40 px, il titolo fino a 96 px, finché la riga entra
document.fonts.ready.then(() => {{
  document.querySelectorAll('.nm').forEach(el => {{
    let s = 54; while (el.scrollWidth > el.clientWidth && s > 40) {{ s -= 1; el.style.fontSize = s + 'px'; }} }});
  document.querySelectorAll('.tt').forEach(el => {{
    let s = 128; while (el.scrollWidth > el.clientWidth && s > 96) {{ s -= 2; el.style.fontSize = s + 'px'; }} }});
}});
</script></body></html>"""


def stories(dati: dict) -> dict[str, str]:
    out, wins = {}, [0, 0]
    sprints = sorted(dati.get("sprints", []), key=lambda s: s["n"])
    for s in sprints:
        eur, usa = s["eur"], s["usa"]
        if eur[1] == usa[1]:
            raise ValueError(f"Sprint {s['n']}: punteggio pari, serve il golden rally")
        wins[0 if eur[1] > usa[1] else 1] += 1
        out[f"sprint_{s['n']:02d}"] = page(f"Sprint {s['n']}", f"Sprint {s['n']} of 6", eur, usa,
                                           "Cup score", tuple(wins))
    r = dati.get("relay")
    if r:
        if r["eur"] == r["usa"]:
            raise ValueError("Relay: punteggio pari, serve il rally decisivo")
        out["relay_finale"] = page("Championship Relay", "Final", ("Europe", r["eur"]), ("USA", r["usa"]),
                                   "Sprints won", tuple(wins))
    return out


def render(html: str, png: Path) -> None:
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "s.html"
        src.write_text(html)
        cmd = [CHROME, *(["--no-sandbox"] if os.environ.get("CHROME") else []), "--headless=new", "--disable-gpu", "--hide-scrollbars",
               "--allow-file-access-from-files", "--window-size=1080,1920",
               f"--user-data-dir={d}/profilo", "--virtual-time-budget=6000",
               f"--screenshot={png}", src.as_uri()]
        for prova in range(3):  # Chrome headless a volte esce con errore: si riprova
            png.unlink(missing_ok=True)
            try:
                # niente pipe: un processo figlio di Chrome rimasto aperto terrebbe la pipe e il giro resterebbe appeso
                subprocess.run(cmd, timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except subprocess.TimeoutExpired:
                continue
            if png.exists() and png.stat().st_size > 100_000:
                return
        raise RuntimeError(f"Render non riuscito: {png}")


def main() -> None:
    tutte = "--tutte" in sys.argv
    dati = json.loads(DATI.read_text())
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    fatte = set(state.get("published_phases", []))
    OUT.mkdir(parents=True, exist_ok=True)
    nuove = []
    for name, html in stories(dati).items():
        if name in fatte and not tutte:
            continue
        png = OUT / f"{name}.png"
        render(html, png)
        print(f"Story pronta: {png.relative_to(ROOT)}")
        if name not in fatte:
            nuove.append(name)
    if tutte:
        return
    # la coda contiene solo le Story nuove: il workflow di prova la pubblica e non la svuota
    state["queue"] = [{"tipo": "story", "file": f"posts/live/{SLUG}/{n}.png"} for n in nuove]
    state["published_phases"] = sorted(fatte | set(nuove))
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print(f"In coda: {nuove}")


if __name__ == "__main__":
    main()
