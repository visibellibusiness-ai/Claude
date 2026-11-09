"""Adapter PPA Tour (ppatour.com, ppatour.com Europe e PPA Challenger): JSON pubblico dei punteggi.

Il sito del tour legge i risultati da un endpoint JSON senza chiavi:
- {site}/api/scores/?event={id}   tutte le partite di tutte le categorie, con stato e game

Uso: snapshot(base_url, events=None, fetch=None, tournament="") -> Snapshot
base_url: "https://www.ppatour.com/api/scores/?event=<uuid evento>"
  (l'uuid si legge nella pagina dell'evento, campo eventId; vale anche per
  europe.ppatour.com e per i Challenger). Sull'evento Worlds 2026:
  ad262b1f-ea62-4dcc-af59-69732a97107c
events: filtro sui nomi categoria (sottostringhe, case-insensitive); None = tutte.
fetch: funzione url -> testo JSON, sostituibile nei test con i dati salvati.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from live.model import Match, Snapshot, Team

# etichetta del round sul sito PPA -> fase del formato comune
PHASE_MAP = {
    "round 128": "sessantaquattresimi",
    "round 64": "trentaduesimi",
    "round 32": "sedicesimi",
    "round 16": "ottavi",
    "quarter finals": "quarti",
    "quarterfinals": "quarti",
    "semi finals": "semifinali",
    "semifinals": "semifinali",
    "final": "finale",
    "finals": "finale",
    "gold medal match": "finale",
    "bronze medal match": "terzo posto",
    "bronze": "terzo posto",
    "third place": "terzo posto",
}


def default_fetch(url: str) -> str:
    import requests

    r = requests.get(url, timeout=40, headers={"User-Agent": "Mozilla/5.0 (PickleballSpot live)"})
    r.raise_for_status()
    return r.text


def _score(team_a: dict, team_b: dict) -> list[str]:
    """Game dal punto di vista di side_a. Il sito riempie i game non giocati con 0 o null."""
    out = []
    for a, b in zip(team_a.get("games", []), team_b.get("games", [])):
        if a is None or b is None or (a == 0 and b == 0):
            continue
        out.append(f"{a}-{b}")
    return out


def to_matches(data: dict, events: list[str] | None = None) -> list[Match]:
    wanted = [w.lower() for w in events] if events else None
    divisions = {m.get("division", "").lower() for m in data.get("matches", [])}
    # un filtro vale come nome esatto della categoria; solo se nessuna categoria ha quel nome
    # esatto si ricade sulla sottostringa. Senza questo, "Mixed Doubles" prenderebbe anche
    # "PPA CHALLENGER SHOWDOWN: Mixed Doubles" (altro tabellone, turni "Round 1/2/3").
    exact = {w for w in (wanted or []) if w in divisions}
    out: list[Match] = []
    for m in data.get("matches", []):
        division = m.get("division", "")
        if wanted and not any(
                division.lower() == w if w in exact else w in division.lower() for w in wanted):
            continue
        teams = m.get("teams", [])
        if len(teams) != 2:
            continue
        a, b = teams
        names_a = [n for n in a.get("players", []) if n]
        names_b = [n for n in b.get("players", []) if n]
        tbd = not names_a or not names_b or any(
            n.upper() in ("BYE", "TBD", "PENDING") for n in names_a + names_b)
        if tbd:
            names_a = names_a or ["TBD"]
            names_b = names_b or ["TBD"]
        winner = ""
        if m.get("status") == "final" and not tbd:
            winner = "a" if a.get("winner") else "b" if b.get("winner") else ""
        # il sito scrive "Semi-Finals" con il trattino (e "Finals" al plurale): si normalizza
        label = " ".join(m.get("roundLabel", "").lower().replace("-", " ").replace("_", " ").split())
        out.append(
            Match(
                event=division,
                phase=PHASE_MAP.get(label, label),
                side_a=Team(players=names_a),
                side_b=Team(players=names_b),
                score=[] if tbd else _score(a, b),
                winner=winner,
                match_id=str(m.get("id", "")),
                tbd=tbd,
            )
        )
    return out


def surnames_from_ticker(ticker: dict) -> dict[str, str]:
    """Il ticker PPA dà ogni giocatore come {"name": "A. Waters", "fullName": "Anna Leigh Waters"}:
    il `name` è "iniziale. Cognome" con la divisione nome/cognome fatta dal PPA stesso."""
    out: dict[str, str] = {}
    for m in ticker.get("matches", []):
        for team in m.get("teams", []):
            for p in team.get("players", []):
                short, full = (p.get("name") or "").strip(), (p.get("fullName") or "").strip()
                if full and ". " in short:
                    out[full] = short.split(". ", 1)[1].strip()
    return out


def snapshot(base_url: str, events: list[str] | None = None,
             fetch: Callable[[str], str] | None = None,
             tournament: str = "") -> Snapshot:
    fetch = fetch or default_fetch
    data = json.loads(fetch(base_url))
    surnames: dict[str, str] = {}
    if "/api/scores/" in base_url:
        try:  # il ticker mostra solo le 20 prossime partite: la cache si accumula giro dopo giro
            surnames = surnames_from_ticker(json.loads(fetch(base_url.replace("/api/scores/", "/api/ticker/"))))
        except Exception:
            surnames = {}
    return Snapshot(tournament=tournament or data.get("tournamentId", ""),
                    matches=to_matches(data, events), surnames=surnames)
