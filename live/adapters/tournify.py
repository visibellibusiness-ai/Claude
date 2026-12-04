"""Adapter Tournify (tournifyapp.com/live/...): database Firestore pubblico in sola lettura.

La pagina live di Tournify legge tutto da Firestore con la chiave web pubblica del sito.
Lettura autorizzata da Andrea il 4/12/2026 (test APP Tanzanite Championship).

Uso: snapshot(base_url, events=None, fetch=None, tournament="") -> Snapshot
base_url: "https://tournifyapp.com/live/<liveLink>" (es. .../live/app-tanzanite-championship)
events: filtro sui nomi categoria ("Master 40+ - Mens Doubles"): nome esatto se esiste,
  altrimenti sottostringa, case-insensitive; None = tutte.
fetch: funzione (method, url, body|None) -> testo JSON, sostituibile nei test.

Come Tournify descrive un torneo (letto sui dati del Tanzanite):
- tournaments/{id}: il torneo, trovato con where liveLink == <liveLink>
- divisions: categorie; il loro id documento è il valore di team.division e poule.division
- poules: gruppi di partite. Anche la fase a eliminazione è fatta di "poule" da 2 coppie
  con nomi come "RO16 - 3", "QF 1", "SF 2", "FINALS", "3rd Place"
- teams: name "Nome Cognome/Nome Cognome" (a volte "#6  Nome / Nome": testa di serie davanti);
  appartenenza per fase nelle coppie di campi poule<X> / numInPoule<X>
  (poule0, poule1, poule1-2-<bracket>, poule1-4-<bracket>, ...)
- matches: poule, team1/team2 = posizione della coppia nella poule; score1/score2 = punti del
  game unico oppure game vinti; sets = {"0": {"score1": "11", "score2": "6"}, ...}
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable

from live.model import Match, Snapshot, Team

PROJECT = "tournamentsoftware-a1b3d"
API_KEY = "AIzaSyDpqIP2yOZBWjAcknp1szptkyh0fk6zGQI"  # chiave web pubblica della pagina live
DOCS = f"https://firestore.googleapis.com/v1/projects/{PROJECT}/databases/(default)/documents"

# prefisso del nome della poule -> fase del formato comune
PHASE_PREFIX = [
    (re.compile(r"^group\s+(.+)$", re.I), "gironi"),
    (re.compile(r"^ro\s*64\b", re.I), "trentaduesimi"),
    (re.compile(r"^ro\s*32\b", re.I), "sedicesimi"),
    (re.compile(r"^ro\s*16\b", re.I), "ottavi"),
    (re.compile(r"^(qf|quarter)", re.I), "quarti"),
    (re.compile(r"^(sf|semi)", re.I), "semifinali"),
    (re.compile(r"^(3rd|third|bronze)", re.I), "terzo posto"),
    (re.compile(r"^(finals?|gold)\b", re.I), "finale"),
]


def default_fetch(method: str, url: str, body: dict | None = None) -> str:
    import urllib.request

    headers = {"User-Agent": "Mozilla/5.0 (live results)"}
    data = None
    if method == "POST":
        data = json.dumps(body or {}).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode()


def _plain(v: dict):
    kind, x = next(iter(v.items()))
    if kind == "mapValue":
        return {k: _plain(b) for k, b in x.get("fields", {}).items()}
    if kind == "arrayValue":
        return [_plain(b) for b in x.get("values", [])]
    if kind == "integerValue":
        return int(x)
    if kind == "nullValue":
        return None
    return x


def _doc(d: dict) -> dict:
    out = {k: _plain(v) for k, v in d.get("fields", {}).items()}
    out["_id"] = d["name"].rsplit("/", 1)[-1]
    return out


def _collection(fetch, tid: str, name: str) -> list[dict]:
    out, token = [], ""
    while True:
        url = f"{DOCS}/tournaments/{tid}/{name}?key={API_KEY}&pageSize=300"
        if token:
            url += f"&pageToken={token}"
        data = json.loads(fetch("GET", url, None))
        out += [_doc(d) for d in data.get("documents", [])]
        token = data.get("nextPageToken", "")
        if not token:
            return out


def _tournament(fetch, live_link: str) -> dict:
    body = {"structuredQuery": {
        "from": [{"collectionId": "tournaments"}],
        "where": {"fieldFilter": {"field": {"fieldPath": "liveLink"}, "op": "EQUAL",
                                  "value": {"stringValue": live_link.lower()}}},
        "limit": 1}}
    rows = json.loads(fetch("POST", f"{DOCS}:runQuery?key={API_KEY}", body))
    docs = [r["document"] for r in rows if r.get("document")]
    if not docs:
        raise ValueError(f"Torneo Tournify non trovato: {live_link}")
    return _doc(docs[0])


def phase_of(poule_name: str) -> str:
    name = " ".join(poule_name.split())
    for pattern, phase in PHASE_PREFIX:
        m = pattern.match(name)
        if m:
            return f"gironi {m.group(1)}" if phase == "gironi" else phase
    return name.lower()


def players_of(team_name: str) -> list[str]:
    """"#6  Zainab Jivraj / Zaheeda Satchu" -> ["Zainab Jivraj", "Zaheeda Satchu"]."""
    name = re.sub(r"^#\d+\s*", "", team_name.strip())
    return [" ".join(p.split()) for p in name.split("/") if p.strip()]


def _score(m: dict) -> tuple[list[str], str]:
    """Game dal punto di vista di team1 e vincitore ("a", "b" o "")."""
    s1, s2 = m.get("score1"), m.get("score2")
    sets = m.get("sets") or {}
    games = []
    for k in sorted(sets, key=lambda x: int(x)):
        a, b = sets[k].get("score1"), sets[k].get("score2")
        if a in (None, "") or b in (None, ""):
            continue
        games.append(f"{int(a)}-{int(b)}")
    if s1 is None or s2 is None:
        return games, ""
    if not games:
        games = [f"{int(s1)}-{int(s2)}"]
    if int(s1) == int(s2):
        return games, ""
    return games, "a" if int(s1) > int(s2) else "b"


def to_matches(tournament: dict, divisions: list[dict], poules: list[dict],
               teams: list[dict], matches: list[dict],
               events: list[str] | None = None) -> list[Match]:
    div_name = {d["_id"]: d.get("name", "") for d in divisions}
    wanted = [w.lower() for w in events] if events else None
    exact = {w for w in (wanted or []) if w in {n.lower() for n in div_name.values()}}
    poule_by_id = {p["_id"]: p for p in poules}

    # (poule id, posizione) -> squadra, da tutte le coppie di campi poule<X>/numInPoule<X>
    slot: dict[tuple[str, int], dict] = {}
    for t in teams:
        for key, value in t.items():
            if key.startswith("poule") and isinstance(value, str) and value:
                pos = t.get("numIn" + key[0].upper() + key[1:])
                if isinstance(pos, int):
                    slot[(value, pos)] = t

    out: list[Match] = []
    for m in matches:
        poule = poule_by_id.get(m.get("poule") or "")
        if not poule:
            continue
        event = div_name.get(poule.get("division", ""), "")
        if wanted and not any(
                event.lower() == w if w in exact else w in event.lower() for w in wanted):
            continue
        ta = slot.get((poule["_id"], m.get("team1")))
        tb = slot.get((poule["_id"], m.get("team2")))
        tbd = ta is None or tb is None
        games, winner = ([], "") if tbd else _score(m)
        out.append(Match(
            event=event,
            phase=phase_of(poule.get("name", "")),
            side_a=Team(players=players_of(ta["name"]) if ta else ["TBD"]),
            side_b=Team(players=players_of(tb["name"]) if tb else ["TBD"]),
            score=games,
            winner=winner,
            match_id=m["_id"],
            tbd=tbd,
        ))
    return out


def live_link_of(base_url: str) -> str:
    m = re.search(r"/live/([^/?#]+)", base_url)
    return (m.group(1) if m else base_url).lower()


def snapshot(base_url: str, events: list[str] | None = None,
             fetch: Callable[[str, str, dict | None], str] | None = None,
             tournament: str = "") -> Snapshot:
    fetch = fetch or default_fetch
    t = _tournament(fetch, live_link_of(base_url))
    tid = t["_id"]
    data = {name: _collection(fetch, tid, name) for name in ("divisions", "poules", "teams", "matches")}
    return Snapshot(tournament=tournament or t.get("name", ""),
                    matches=to_matches(t, data["divisions"], data["poules"], data["teams"],
                                       data["matches"], events))
