"""Adapter Pickle Pro Tour (pickleprotour.com, circuito spagnolo).

Pagine pubbliche in HTML, senza login (verificato l'11/12/2026 su Mijas 2026, id 2340, e sul
Madrid Master Final 2026, id 2342):
- elenco tabelloni: https://pickleprotour.com/torneo_panel.ashx?panel=cuadros&id=<torneo>
  un pannello per categoria (<option value='cuadros-cat-NNN'>ABSOLUTA PRO Single MASCULINO</option>)
  con i link torneoGrupo.aspx?id=.. (gironi) e torneoCuadro.aspx?id=.. (tabellone)
- tabellone: https://pickleprotour.com/torneoCuadro.aspx?id=<cuadro>&visor=0
  div.tournament-round con div.round-header ("Cuartos", "Semi", "Final"...), poi div.match:
  match-team (classe "winner" sul vincente, span.seed, div.team-name "A / B" nei doppi),
  match-result "21-17 / 15-21 / 21-13" con i punti DELLA PRIMA SQUADRA davanti (verificato su
  Mijas: finale "20-22 / 21-22" con vincitore la seconda squadra, Syromolotov), oppure
  "12/12/2026 11:00 - Pista:1" se la partita non è ancora giocata; "0-0" con una squadra vuota = bye.
I gironi non si leggono: le Story partono dal tabellone (quarti in poi).

Uso: snapshot(base_url, events=None, fetch=None, tournament="") -> Snapshot
base_url: "https://pickleprotour.com/torneo.aspx?id=2342"
events: filtro sui nomi categoria come per gli altri adapter (esatto, altrimenti sottostringa).
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable

from live.model import Match, Snapshot, Team

SITE = "https://pickleprotour.com/"

ROUND_PHASE = {
    "final": "finale", "semi": "semifinali", "semifinal": "semifinali", "semifinales": "semifinali",
    "cuartos": "quarti", "octavos": "ottavi", "dieciseisavos": "sedicesimi",
    "treintaidosavos": "trentaduesimi",
}


def default_fetch(url: str) -> str:
    import urllib.request

    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (PickleballSpot live)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", errors="replace")


def tournament_id(base_url: str) -> int:
    m = re.search(r"[?&]id=(\d+)", base_url)
    if not m:
        raise ValueError(f"Id torneo non trovato in {base_url}")
    return int(m.group(1))


def _text(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def categories(tid: int, fetch: Callable[[str], str]) -> list[tuple[str, list[int]]]:
    """[(nome categoria, [id tabelloni])] nell'ordine del sito."""
    t = fetch(f"{SITE}torneo_panel.ashx?panel=cuadros&id={tid}")
    names = dict(re.findall(r"<option[^>]*value=['\"](cuadros-cat-\d+)['\"][^>]*>([^<]+)</option>", t))
    starts = list(re.finditer(r"id=['\"](cuadros-cat-\d+)['\"]", t))
    out = []
    for i, m in enumerate(starts):
        seg = t[m.end():(starts[i + 1].start() if i + 1 < len(starts) else len(t))]
        ids = []
        for x in re.findall(r"torneoCuadro\.aspx\?id=(\d+)", seg):
            if int(x) not in ids:
                ids.append(int(x))
        name = _text(names.get(m.group(1), m.group(1)))
        if ids:
            out.append((name, ids))
    return out


def phase_of(header: str) -> str:
    h = header.strip().lower()
    if "tercer" in h or "3" in h and "4" in h:
        return "terzo posto"
    return ROUND_PHASE.get(h, f"consolation {header.strip()}")


def parse_cuadro(page: str, event: str, surnames: dict[str, str]) -> list[Match]:
    out: list[Match] = []
    rounds = re.split(r"<div class='tournament-round", page)[1:]
    for r in rounds:
        hm = re.search(r"<div class='round-header'>(.*?)</div>", r, re.S)
        if not hm:
            continue
        phase = phase_of(_text(hm.group(1)))
        for n, block in enumerate(re.split(r"<div class='match'>", r)[1:], start=1):
            teams = re.findall(r"<div class='match-team ?(winner)? ?'>(?:<span class='seed'>\s*\d*\s*</span>)?"
                               r"<div class='team-name'>(.*?)</div>", block, re.S)
            res = re.search(r"<div class='match-result'>(.*?)</div>", block, re.S)
            if len(teams) != 2:
                continue
            sides = [[p.strip() for p in _text(name).split(" / ") if p.strip()] for _, name in teams]
            result = _text(res.group(1)) if res else ""
            if not sides[0] and not sides[1]:
                continue
            if (not sides[0] or not sides[1]) and result in ("0-0", ""):
                continue  # bye
            games = re.findall(r"(\d+)\s*-\s*(\d+)", result)
            done = bool(teams[0][0] or teams[1][0]) and bool(games) and not re.search(r"\d+/\d+/\d{4}", result)
            winner = ("a" if teams[0][0] else "b") if done else ""
            out.append(Match(
                event=event, phase=phase, side_a=Team(sides[0]), side_b=Team(sides[1]),
                score=[f"{a}-{b}" for a, b in games] if done else [], winner=winner,
                match_id=f"{event}|{phase}|{n}", tbd=not (sides[0] and sides[1])))
    return out


def _wanted(names: list[str], events: list[str] | None) -> set[str]:
    if not events:
        return set(names)
    keep = set()
    for f in events:
        exact = [n for n in names if n.lower() == f.lower()]
        keep.update(exact or [n for n in names if f.lower() in n.lower()])
    return keep


def snapshot(base_url: str, events: list[str] | None = None, fetch=None, tournament: str = "") -> Snapshot:
    fetch = fetch or default_fetch
    cats = categories(tournament_id(base_url), fetch)
    keep = _wanted([c for c, _ in cats], events)
    snap = Snapshot(tournament=tournament or base_url)
    for name, ids in cats:
        if name not in keep:
            continue
        for cid in ids:
            snap.matches.extend(parse_cuadro(fetch(f"{SITE}torneoCuadro.aspx?id={cid}&visor=0"), name, snap.surnames))
    return snap
