"""Schede delle Story con i volti dentro lo scoreboard (proposta P1, scelta da Andrea il 16/12/2026).

Si attiva solo se il config ha "notte": {"volti": "<file>.json"} e la cartella dei volti esiste.
La cartella sta FUORI dal repository (variabile LIVE_VOLTI, sul Mac la cartella delle foto approvate):
i ritagli non si committano. Senza cartella le Story escono con il template senza volti.
"""
from __future__ import annotations

import html
import json
import os
import unicodedata
from pathlib import Path

from live.model import Match, surname

CARTELLA = Path.home() / ".claude/tools/giocatori/approvati"


def _chiave(nome: str) -> str:
    n = unicodedata.normalize("NFKD", nome)
    return " ".join("".join(c for c in n if not unicodedata.combining(c)).lower().split())


def carica(cfg: dict) -> dict | None:
    """{nome normalizzato: (file, left, top, width)} oppure None se i volti non sono disponibili."""
    nome = cfg.get("notte", {}).get("volti")
    if not nome:
        return None
    cartella = Path(os.environ.get("LIVE_VOLTI") or CARTELLA)
    indice = cartella / nome
    if not indice.is_file():
        print(f"Volti assenti ({indice}): uso il template senza volti")
        return None
    out = {}
    try:  # un indice rovinato non deve fermare le Story
        for giocatore, e in json.loads(indice.read_text()).items():
            foto = cartella / Path(e["file"]).name
            if foto.is_file():
                out[_chiave(giocatore)] = (foto.resolve().as_uri(), e["left"], e["top"], e["width"])
    except (ValueError, KeyError, TypeError, AttributeError):
        print("Indice dei volti non leggibile: uso il template senza volti")
        return None
    print(f"Volti caricati: {len(out)}")
    return out


def _volto(giocatore: str, iniziale: str, volti: dict, vince: bool, sposta: int) -> str:
    e = volti.get(_chiave(giocatore))
    base = (f"width: 82px; height: 82px; border-radius: 50%; border: 3px solid {'#FFFF00' if vince else '#121212'}; "
            f"overflow: hidden; position: relative; flex: none; margin-left: {-sposta}px; ")
    if not e:
        return (f'<div style="{base}background: #262626; display: flex; align-items: center; justify-content: center; '
                f'font-size: 36px; font-weight: 700">{html.escape(iniziale.upper())}</div>')
    foto, left, top, width = e
    k = 82 / 112  # i ritagli approvati sono misurati su un cerchio da 112 px
    return (f'<div style="{base}background: #000000"><img src="{foto}" alt="" style="position: absolute; '
            f'left: {round(left * k)}px; top: {round(top * k)}px; width: {round(width * k)}px; max-width: none"></div>')


def _nome(giocatore: str, known: dict, cfg: dict) -> str:
    cognome = surname(giocatore, known, cfg.get("cognomi", {}))
    if cognome in cfg["notte"].get("iniziali", []):
        cognome = f"{giocatore[:1]}. {cognome}"
    return html.escape(cognome)


def _riga(team, mine, theirs, vince, volti, known, cfg, wo="") -> str:
    facce = "".join(_volto(p, surname(p, known, cfg.get("cognomi", {}))[:1], volti, vince, 18 if i else 0)
                    for i, p in enumerate(team.players))
    nomi = "<br>".join(_nome(p, known, cfg) for p in team.players)
    if mine:
        punti = "".join(
            f'<div style="width: 72px; height: 88px; display: flex; align-items: center; justify-content: center; border-radius: 12px; '
            f'font-size: 46px; font-weight: 700; background: {"#FFFF00" if a > b else "#262626"}; color: {"#000000" if a > b else "#BBBBBB"}">{a}</div>'
            for a, b in zip(mine, theirs))
    else:
        punti = f'<div style="font-family: \'Figtree\', sans-serif; font-weight: 700; font-size: 34px; letter-spacing: 2px">{wo}</div>'
    return (f'<div style="height: 128px; padding: 0 28px; display: flex; align-items: center; gap: 20px; color: {"#FFFFFF" if vince else "#BBBBBB"}">'
            f'<div style="display: flex; flex: none; margin-right: 20px">{facce}</div>'
            f'<div class="nm2" style="flex: 1; min-width: 0; overflow: hidden; white-space: nowrap; font-size: 40px; line-height: 1.15">{nomi}</div>'
            f'<div style="display: flex; gap: 8px; flex: none">{punti}</div></div>')


def card(m: Match, known: dict, cfg: dict, volti: dict) -> str:
    a, b = m.side_a, m.side_b
    ga = [int(s.split("-")[0]) for s in m.score]
    gb = [int(s.split("-")[1]) for s in m.score]
    if m.winner == "b":
        a, b, ga, gb = b, a, gb, ga
    return ('<div style="background: #121212; border-radius: 20px; overflow: hidden; font-family: \'Outfit\', sans-serif; font-weight: 600">'
            + _riga(a, ga, gb, True, volti, known, cfg, "W/O") + '<div style="height: 1px; background: #262626"></div>'
            + _riga(b, gb, ga, False, volti, known, cfg) + '</div>')
