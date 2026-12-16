"""Story live dei tornei a tabellone con il template A "Notte" (approvato da Andrea il 3-4/12/2026),
per qualsiasi piattaforma che abbia un adapter. Si lancia sul Mac (serve Chrome per il render):

    python3 -m live.notte live/tornei/<slug>.json            # Story nuove -> coda in live/state/<slug>.json
    python3 -m live.notte live/tornei/<slug>.json --prova DIR [--base-url URL]
        # rende TUTTE le Story possibili in DIR, senza toccare stato e coda (collaudo su un torneo passato)

Cosa esce (dal config del torneo):
- phase_stories: quando una fase di un tabellone è chiusa, le sue partite a 2 per Story ("QF · 1 of 2");
- match_stories: una Story per ogni partita finita di quelle fasi (es. terzo posto, finale).
Identità del torneo nel blocco "notte" del config: logo in alto, colore di fondo, sottotitolo,
disclaimer, nomi brevi delle categorie. Cognomi: ufficiali dalla piattaforma, eccezioni in "cognomi".
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

from live import volti as facce
from live.adapters import get_adapter
import time

from live.atlantic.genera import CARD, TILE
from live.atlantic.genera import render as _render_chrome
from live.model import Match, surname

ROOT = Path(__file__).resolve().parents[1]

PHASE_TITLE = {"trentaduesimi": "Round of 64", "sedicesimi": "Round of 32", "ottavi": "Round of 16",
               "quarti": "Quarter-finals", "semifinali": "Semi-finals", "terzo posto": "Bronze match",
               "finale": "Final"}
PHASE_FOOT = {"trentaduesimi": "R64", "sedicesimi": "R32", "ottavi": "R16", "quarti": "QF",
              "semifinali": "SF", "terzo posto": "Bronze", "finale": "Final"}


def render(h: str, png: Path) -> None:
    """Chrome headless ogni tanto fallisce tre volte di fila: si ritenta ancora due giri, con una pausa."""
    for giro in range(3):
        try:
            return _render_chrome(h, png)
        except RuntimeError:
            if giro == 2:
                raise
            time.sleep(5)


def short_event(event: str, cfg: dict) -> str:
    names = cfg.get("notte", {}).get("categorie", {})
    if event in names:
        return names[event]
    return re.sub(r",.*$", "", re.sub(r"^(APC|RTA\d*)\s+", "", event)).strip()


def side_label(team, known: dict, overrides: dict) -> str:
    return " / ".join(html.escape(surname(p, known, overrides)) for p in team.players)


def tiles(mine: list[int], theirs: list[int]) -> str:
    out = []
    for a, b in zip(mine, theirs):
        bg, fg = ("#FFFF00", "#000000") if a > b else ("#262626", "#B9B9B9")
        out.append(f'<div style="{TILE} background: {bg}; color: {fg}">{a}</div>')
    return "".join(out)


def row(name: str, mine: list[int], theirs: list[int], winner: bool, wo: str = "") -> str:
    color = "#FFFFFF" if winner else "#B9B9B9"
    right = tiles(mine, theirs) if mine else (
        f'<div style="font-family: \'Figtree\', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 2px">{wo}</div>')
    return (f'<div style="height: 128px; box-sizing: border-box; padding: 0 28px 0 36px; display: flex; align-items: center; color: {color}">'
            f'<div class="nm" style="flex: 1; min-width: 0; font-family: \'Outfit\', sans-serif; font-weight: 600; font-size: 54px; line-height: 1.1; white-space: nowrap">{name}</div>'
            f'<div style="display: flex; gap: 8px; margin-left: 24px; flex: none">{right}</div></div>')


def card(m: Match, known: dict, overrides: dict) -> str:
    a, b = side_label(m.side_a, known, overrides), side_label(m.side_b, known, overrides)
    ga = [int(s.split("-")[0]) for s in m.score]
    gb = [int(s.split("-")[1]) for s in m.score]
    if m.winner == "b":
        a, b, ga, gb = b, a, gb, ga
    return (f'<div style="{CARD}">' + row(a, ga, gb, True, "W/O") + '<div style="height: 2px; background: #262626"></div>'
            + row(b, gb, ga, False) + '</div>')


# posizioni verticali (px): template senza volti / con volti (tavola P1 approvata)
POS = {False: {"logo": 254, "chip": 544, "chip_h": 56, "chip_px": 34, "titolo": 624, "sotto": 790, "schede": 884, "vuoto": 40,
               "linea": 1482, "piede": 1525, "live": 1587, "credito": 1707},
       True: {"logo": 250, "chip": 448, "chip_h": 64, "chip_px": 40, "titolo": 536, "sotto": 702, "schede": 786, "vuoto": 24,
              "linea": 1354, "piede": 1397, "live": 1459, "credito": 1576}}


def page(cfg: dict, chip: str, title: str, foot: str, cards: list[str], con_volti: bool = False) -> str:
    n = cfg["notte"]
    y = POS[con_volti]
    # regola di Andrea (3 e 5/11/2026, ribadita 11/12/2026): ogni Story ha SEMPRE la foto di
    # sfondo al 35%, solo foto (niente loghi dentro), di Andrea o con diritti. Senza foto non si genera.
    foto_rel = n.get("foto")
    if not foto_rel or not (ROOT / foto_rel).is_file():
        raise SystemExit(f"STOP: manca la foto di sfondo del torneo (notte.foto = {foto_rel!r}). "
                         "Regola: nessuna Story senza foto di sfondo.")
    foto = (ROOT / foto_rel).resolve().as_uri()
    logo = (ROOT / n["logo"]).resolve().as_uri()
    livescore = (ROOT / "live/atlantic/assets/livescore.png").resolve().as_uri()
    return f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@600;700;800&family=Figtree:wght@500;700&display=swap" rel="stylesheet">
<style>body{{margin:0}}</style></head><body>
<div style="width: 1080px; height: 1920px; position: relative; overflow: hidden; background: {n.get('sfondo', '#000000')}; color: #FFFFFF">
  <img src="{foto}" alt="" style="position: absolute; left: 0; top: 0; width: 1080px; height: 1920px; object-fit: cover; object-position: {n.get('foto_posizione', 'center')}; opacity: {n.get('foto_opacita', 0.35)}; transform: scale({n.get('foto_zoom', 1)}); transform-origin: {n.get('foto_origine_zoom', 'center bottom')}">
  <img src="{logo}" alt="" style="position: absolute; left: 96px; top: {y["logo"]}px; width: {n.get('logo_larghezza', 300)}px; {n.get('logo_css', '')}">
  <div style="position: absolute; left: 96px; top: {y["chip"]}px; height: {y["chip_h"]}px; padding: 0 28px; display: flex; align-items: center; background: #FFFF00; color: #000000; border-radius: 32px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: {y["chip_px"]}px; letter-spacing: 1px; text-transform: uppercase">{html.escape(chip)}</div>
  <div class="tt" style="position: absolute; left: 92px; top: {y["titolo"]}px; width: 900px; font-family: 'Outfit', sans-serif; font-weight: 800; font-size: 128px; line-height: 1; letter-spacing: -2px; white-space: nowrap">{html.escape(title)}</div>
  <div style="position: absolute; left: 96px; top: {y["sotto"]}px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: 40px; line-height: 1.3; color: #D9D9D9">{html.escape(n['sottotitolo'])}</div>
  <div style="position: absolute; left: 96px; top: {y["schede"]}px; width: 888px; display: flex; flex-direction: column; gap: {y["vuoto"]}px">{''.join(cards)}</div>
  <div style="position: absolute; left: 96px; top: {y["linea"]}px; width: 888px; height: 2px; background: #262626"></div>
  <div style="position: absolute; left: 96px; top: {y["piede"]}px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 3px; text-transform: uppercase; line-height: 1; white-space: nowrap"><span class="ft">{html.escape(foot)}</span></div>
  <div style="position: absolute; left: 96px; top: {y["credito"]}px; width: 888px; font-family: 'Figtree', sans-serif; font-weight: 500; font-size: {n.get('disclaimer_px', 26)}px; line-height: 1; color: #FFFFFF; white-space: nowrap">{html.escape(n['disclaimer'])}</div>
  <img class="lsc" src="{livescore}" style="position: absolute; left: 85px; top: {y["live"]}px; width: 580px">
</div>
<script>
// caso limite dei nomi: si scende fino a 40 px su una riga; se non basta, a capo dopo " / "
// e si scende ancora fino a 34 px (12 pt sul telefono). Il titolo scende fino a 96 px.
document.fonts.ready.then(() => {{
  const fit = (el, from, min) => {{ let s = from; el.style.fontSize = s + 'px';
    while (el.scrollWidth > el.clientWidth && s > min) {{ s -= 1; el.style.fontSize = s + 'px'; }}
    return el.scrollWidth <= el.clientWidth; }};
  document.querySelectorAll('.nm').forEach(el => {{
    if (fit(el, 54, 40)) return;
    if (el.innerHTML.includes(' / ')) {{ el.innerHTML = el.innerHTML.replace(' / ', ' /<br>'); el.style.whiteSpace = 'normal'; fit(el, 44, 34); }}
  }});
  document.querySelectorAll('.tt').forEach(el => fit(el, 128, 96));
  document.querySelectorAll('.nm2').forEach(el => fit(el, 40, 34));
  // spazi del blocco in basso a passo regolare di 44 px (linea, piede, logo, disclaimer), Andrea 11/12/2026
  // «add more vertical space within the bottom elements»; blocco contenuti alzato di 16 px.
  // piede su UNA riga sopra il logo LiveScore (580 px, in basso a sinistra, sopra il disclaimer):
  // correzione di Andrea 11/12/2026 «place the logo on bottom left (above the discalimer) and use one row only text
  // for details text», sostituisce le due righe. Se il piede supera 888 px si stringe la spaziatura, mai il corpo (34 px).
  const ft = document.querySelector('.ft');
  if (ft) {{ let ls = 3; while (ft.getBoundingClientRect().width > 888 && ls > 0) {{ ls -= 0.5; ft.style.letterSpacing = ls + 'px'; }} }}
}});
</script></body></html>"""


def stories(cfg: dict, snap) -> dict[str, str]:
    """{nome Story: html} di tutte le Story che i dati permettono adesso."""
    known, overrides = snap.surnames, cfg.get("cognomi", {})
    out: dict[str, str] = {}
    volti = facce.carica(cfg)
    con = volti is not None
    scheda = lambda m: facce.card(m, known, cfg, volti) if con else card(m, known, overrides)
    for event, ms in snap.by_event().items():
        chip = short_event(event, cfg)
        ev = re.sub(r"[^a-z0-9]+", "-", chip.lower()).strip("-")
        for phase in cfg.get("phase_stories", []):
            if not snap.phase_complete(event, phase):
                continue
            rows = [m for m in ms if m.phase == phase and m.finished and not m.tbd]
            chunks = [rows[i:i + 2] for i in range(0, len(rows), 2)]
            for i, ch in enumerate(chunks, 1):
                # conta le partite, non le Story: "1-2 of 4" (Andrea, 12/12/2026)
                da = 2 * (i - 1) + 1
                a = da + len(ch) - 1
                quali = f"{da}-{a}" if a > da else f"{da}"
                foot = f"{PHASE_FOOT.get(phase, phase)} · Live results" + (f" · {quali} of {len(rows)}" if len(chunks) > 1 else "")
                out[f"{ev}-{phase.replace(' ', '_')}-{i}"] = page(
                    cfg, chip, PHASE_TITLE.get(phase, phase), foot, [scheda(m) for m in ch], con)
        for phase in cfg.get("match_stories", []):
            for m in ms:
                if m.phase == phase and m.finished and not m.tbd:
                    # piede approvato il 4/11/2026: "FINAL · Live result" (singolare), "QF · Live results"
                    foot = f"{PHASE_FOOT.get(phase, phase)} · " + ("Live result" if phase in ("finale", "terzo posto") else "Live results")
                    mid = re.sub(r"[^A-Za-z0-9]+", "-", m.match_id.split("|")[-1]).strip("-")
                    out[f"{ev}-{phase.replace(' ', '_')}-{mid}"] = page(
                        cfg, chip, PHASE_TITLE.get(phase, phase), foot, [scheda(m)], con)
    return out


def main() -> None:
    args = sys.argv[1:]
    cfg = json.loads(Path(args[0]).read_text())
    prova = Path(args[args.index("--prova") + 1]) if "--prova" in args else None
    base = args[args.index("--base-url") + 1] if "--base-url" in args else cfg["base_url"]
    snap = get_adapter(cfg["adapter"]).snapshot(base, events=cfg.get("events") or None,
                                                tournament=cfg["tournament"])
    print(f"Snapshot: {len(snap.matches)} partite")
    tutte = stories(cfg, snap)
    if prova:
        prova.mkdir(parents=True, exist_ok=True)
        for name, h in tutte.items():
            if (prova / f"{name}.png").exists():
                continue
            render(h, prova / f"{name}.png")
            print(f"Prova: {prova / name}.png")
        return
    slug = cfg["slug"]
    state_path = ROOT / "live" / "state" / f"{slug}.json"
    out_dir = ROOT / "posts" / "live" / slug
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    fatte = set(state.get("published_phases", []))
    nuove = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, h in tutte.items():
        if name in fatte:
            continue
        render(h, out_dir / f"{name}.png")
        print(f"Story pronta: posts/live/{slug}/{name}.png")
        nuove.append(name)
    state["queue"] = state.get("queue", []) + [{"tipo": "story", "file": f"posts/live/{slug}/{n}.png"} for n in nuove]
    state["published_phases"] = sorted(fatte | set(nuove))
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print(f"In coda: {nuove}")


if __name__ == "__main__":
    main()
