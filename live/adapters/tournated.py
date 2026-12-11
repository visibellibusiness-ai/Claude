"""Adapter Tournated (piattaforma dell'RTA Pickleball Tour: play.rtapickleballtour.com).

Il sito pubblico legge i tabelloni da un'API GraphQL pubblica, senza login:
    POST https://api.tournated.com/graphql
    {"operationName": "drawsDetail",
     "variables": {"filter": {"tournament": <id>}},
     "query": "query drawsDetail($filter: ListDrawInput) { drawsDetail(filter: $filter) }"}
Una sola chiamata restituisce tutti i tabelloni del torneo (verificato il 10/12/2026 su RTA2000
Farnham, id 8510, e sulle RTA European Finals 2025, id 7487).

Uso: snapshot(base_url, events=None, fetch=None, tournament="") -> Snapshot
base_url: la pagina del torneo, es. "https://play.rtapickleballtour.com/tournament/8525"
events: filtro sui nomi categoria ("APC Mixed Doubles, 5.0+ OPEN"): nome esatto se esiste,
  altrimenti sottostringa, case-insensitive; None = tutte.
fetch: funzione (url, body) -> testo JSON, sostituibile nei test.

Come Tournated descrive un tabellone (letto sui dati veri):
- draws[]: un tabellone; categoria in tournamentCategory.category.name
- type "double-elimination-advanced": brackets upper ("UB R1".."UB Rn"), lower ("LB R1".."LB Rm"),
  final ("Grand Final"). Nel formato RTA il titolo si decide all'ultimo turno del tabellone
  vincenti (UB Rn), il terzo posto al penultimo turno dei perdenti (LB Rm-1); LB Rm e
  Grand Final restano "upcoming" e non si giocano (così alle Finals 2025 e a Farnham 2026).
  Se un giorno la Grand Final si gioca davvero, diventa lei la finale (vedi _phase_map).
- type "single-elimination": turni in draws[].rounds (es. "Place 5/6", "Place 7/8")
- seeds[]: le partite. entry1/entry2 = coppie (users[].user.name / .surname, nome e cognome
  separati: il cognome è ufficiale); winner.id = id della entry vincente;
  score "11:5 11:1" con i game DEL VINCITORE davanti (verificato su 182 partite su 182).
ATTENZIONE: la risposta contiene anche dati personali di chi ha inserito i punteggi (email,
telefono): l'adapter tiene solo nomi, cognomi e punteggi e non salva mai la risposta grezza.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable

from live.model import Match, Snapshot, Team

API = "https://api.tournated.com/graphql"
QUERY = "query drawsDetail($filter: ListDrawInput) { drawsDetail(filter: $filter) }"

# turni contati dalla fine del tabellone vincenti -> fase del formato comune
UPPER_FROM_END = ["finale", "semifinali", "quarti", "ottavi", "sedicesimi", "trentaduesimi"]


def default_fetch(url: str, body: dict) -> str:
    import urllib.request

    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"content-type": "application/json", "User-Agent": "Mozilla/5.0 (PickleballSpot live)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def tournament_id(base_url: str) -> int:
    m = re.search(r"/tournament/(\d+)", base_url)
    if not m:
        raise ValueError(f"Id torneo non trovato in {base_url}")
    return int(m.group(1))


def fetch_draws(tid: int, fetch: Callable[[str, dict], str] | None = None) -> list[dict]:
    body = {"operationName": "drawsDetail", "variables": {"filter": {"tournament": tid}}, "query": QUERY}
    data = json.loads((fetch or default_fetch)(API, body))
    if data.get("errors"):
        raise RuntimeError(f"Tournated: {data['errors'][0].get('message')}")
    x = data["data"]["drawsDetail"]
    x = json.loads(x) if isinstance(x, str) else x
    return x.get("draws") or []


def category_name(draw: dict) -> str:
    cat = (draw.get("tournamentCategory") or {}).get("category") or {}
    return (cat.get("name") or draw.get("title") or "").strip()


def players(entry: dict | None) -> list[tuple[str, str]]:
    """[(nome completo, cognome ufficiale)] di una entry."""
    out = []
    for u in (entry or {}).get("users") or []:
        user = u.get("user") or {}
        first = " ".join((user.get("name") or "").split())
        last = " ".join((user.get("surname") or "").split())
        full = f"{first} {last}".strip()
        if full:
            out.append((full, last or full))
    return out


def _grand_final_played(draw: dict) -> bool:
    for b in draw.get("brackets") or []:
        if b.get("type") == "final":
            for r in b.get("rounds") or []:
                for s in r.get("seeds") or []:
                    if s.get("status") == "completed" and s.get("winner"):
                        return True
    return False


def _phase_map(draw: dict) -> dict[str, str | None]:
    """Titolo del turno -> fase (None = turno da non mostrare)."""
    out: dict[str, str | None] = {}
    brackets = {b.get("type"): [r.get("title") for r in b.get("rounds") or []] for b in draw.get("brackets") or []}
    upper, lower, final = brackets.get("upper", []), brackets.get("lower", []), brackets.get("final", [])
    gf = _grand_final_played(draw)
    for i, title in enumerate(reversed(upper)):
        phase = UPPER_FROM_END[i] if i < len(UPPER_FROM_END) else f"consolation {title}"
        out[title] = ("finale vincenti" if (gf and i == 0) else phase)
    for i, title in enumerate(lower):
        if i == len(lower) - 1:
            out[title] = "finale perdenti" if gf else None      # turno non giocato nel formato RTA
        elif i == len(lower) - 2:
            out[title] = "terzo posto"
        else:
            out[title] = f"consolation {title}"
    for title in final:
        out[title] = "finale" if gf else None
    return out


def _score(seed: dict, a_is_winner: bool) -> list[str]:
    out = []
    for g in (seed.get("score") or "").split():
        if ":" not in g:
            continue
        w, l = g.split(":", 1)
        out.append(f"{w}-{l}" if a_is_winner else f"{l}-{w}")
    return out


def _match(event: str, phase: str, seed: dict, surnames: dict[str, str]) -> Match | None:
    if seed.get("isBye") or seed.get("isDelete"):
        return None
    e1, e2 = seed.get("entry1"), seed.get("entry2")
    p1, p2 = players(e1), players(e2)
    for full, last in p1 + p2:
        surnames[full] = last
    winner = ""
    w = (seed.get("winner") or {}).get("id")
    if seed.get("status") == "completed" and w is not None:
        if e1 and w == e1.get("id"):
            winner = "a"
        elif e2 and w == e2.get("id"):
            winner = "b"
    return Match(
        event=event, phase=phase,
        side_a=Team([f for f, _ in p1]), side_b=Team([f for f, _ in p2]),
        score=_score(seed, winner == "a") if winner and not seed.get("isWalkover") else [],
        winner=winner, match_id=str(seed.get("id") or ""), tbd=not (p1 and p2))


def _wanted(names: list[str], events: list[str] | None) -> set[str]:
    if not events:
        return set(names)
    keep = set()
    for f in events:
        exact = [n for n in names if n.lower() == f.lower()]
        keep.update(exact or [n for n in names if f.lower() in n.lower()])
    return keep


def snapshot(base_url: str, events: list[str] | None = None, fetch=None, tournament: str = "") -> Snapshot:
    draws = fetch_draws(tournament_id(base_url), fetch)
    keep = _wanted(sorted({category_name(d) for d in draws}), events)
    snap = Snapshot(tournament=tournament or base_url)
    for d in draws:
        event = category_name(d)
        if event not in keep or d.get("hide"):
            continue
        if d.get("brackets"):
            phases = _phase_map(d)
            for b in d["brackets"]:
                for r in b.get("rounds") or []:
                    phase = phases.get(r.get("title"))
                    if not phase:
                        continue
                    for s in r.get("seeds") or []:
                        m = _match(event, phase, s, snap.surnames)
                        if m:
                            snap.matches.append(m)
        else:  # single-elimination: spareggi per i piazzamenti ("Place 5/6")
            for r in d.get("rounds") or []:
                for s in r.get("seeds") or []:
                    m = _match(event, f"consolation {d.get('title', '')}".strip(), s, snap.surnames)
                    if m:
                        snap.matches.append(m)
    return snap
