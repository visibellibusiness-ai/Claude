"""Pubblica la coda del live di un torneo, con i tag dei giocatori nelle Story (user_tags).
Se Instagram rifiuta un tag, la Story esce senza quel tag e il log lo dice.

    LIVE_CONFIG=live/tornei/<slug>.json IG_USER_ID=.. IG_ACCESS_TOKEN=.. MEDIA_BASE_URL=.. python -m live.pubblica
    PROVA=1 python -m live.pubblica     # solo l'elenco dei tag per Story, non pubblica (BASE_URL facoltativo)
"""
import json
import os
import re
from pathlib import Path

from live.adapters import get_adapter
from live.notte import short_event

ROOT = Path(__file__).resolve().parents[1]


def tag_per_story(cfg):
    snap = get_adapter(cfg["adapter"]).snapshot(os.environ.get("BASE_URL") or cfg["base_url"],
                                                events=cfg.get("events") or None, tournament=cfg["tournament"])
    handles, sempre, a_mano = cfg.get("handles", {}), cfg.get("tag_sempre", []), cfg.get("tag_a_mano", {})
    tags, manuali = {}, {}

    def segna(nome, ms):
        giocatori = [p for m in ms for s in (m.side_a, m.side_b) for p in s.players]
        t = list(sempre) + [handles[p] for p in giocatori if p in handles]
        tags[nome] = list(dict.fromkeys(x.lstrip("@") for x in t))[:20]
        manuali[nome] = [a_mano[p] for p in giocatori if p in a_mano]

    # stessi nomi di file di live.notte.stories
    for event, ms in snap.by_event().items():
        ev = re.sub(r"[^a-z0-9]+", "-", short_event(event, cfg).lower()).strip("-")
        for phase in cfg.get("phase_stories", []):
            rows = [m for m in ms if m.phase == phase and m.finished and not m.tbd]
            for i in range(0, len(rows), 2):
                segna(f"{ev}-{phase.replace(' ', '_')}-{i // 2 + 1}", rows[i:i + 2])
        for phase in cfg.get("match_stories", []):
            for m in ms:
                if m.phase == phase and m.finished and not m.tbd:
                    mid = re.sub(r"[^A-Za-z0-9]+", "-", m.match_id.split("|")[-1]).strip("-")
                    segna(f"{ev}-{phase.replace(' ', '_')}-{mid}", [m])
    return tags, manuali


def main():
    cfg = json.loads((ROOT / os.environ["LIVE_CONFIG"]).read_text())
    tags, manuali = tag_per_story(cfg)
    if os.environ.get("PROVA") == "1":
        for nome, t in tags.items():
            print(f"PROVA {nome}: {t}")
        return
    from bot.publish import _post, _wait_ready  # serve requests solo per pubblicare

    def contenitore(url, t):
        extra = {"user_tags": json.dumps([{"username": x} for x in t])} if t else {}
        c = _post(f"{os.environ['IG_USER_ID']}/media", media_type="STORIES", image_url=url, **extra)
        _wait_ready(c["id"])
        return c["id"]

    def accettato(url, tag):
        try:
            contenitore(url, [tag])  # contenitore di prova, mai pubblicato
            return True
        except Exception as e:
            print(f"::warning::tag rifiutato, da mettere a mano: {tag}: {e}")
            return False

    def pubblica(url, t):
        """Tutti i tag; se rifiutati toglie quelli non validi; poi organizzatore, poi nessuno."""
        base = [x.lstrip("@") for x in cfg.get("tag_sempre", [])]
        prove = [lambda: t, lambda: [x for x in t if accettato(url, x)], lambda: base, lambda: []]
        for i, prova_di in enumerate(prove):
            prova = prova_di()
            try:
                creato = contenitore(url, prova)
            except Exception as e:
                if i == len(prove) - 1:
                    raise
                print(f"::warning::tag rifiutati {prova}: {e}")
                continue
            return _post(f"{os.environ['IG_USER_ID']}/media_publish", creation_id=creato)["id"], prova

    state_path = ROOT / "live" / "state" / f"{cfg['slug']}.json"
    state = json.loads(state_path.read_text())
    coda = list(state.get("queue", []))
    print(f"Da pubblicare in questo giro: {len(coda)} contenuti")
    base_url = os.environ["MEDIA_BASE_URL"].rstrip("/")
    for item in coda:
        nome = Path(item["file"]).stem
        try:
            media_id, fatti = pubblica(f"{base_url}/{item['file']}", tags.get(nome, []))
        except Exception as e:
            print(f"::warning::Contenuto rimasto in coda ({nome}): {e}")
            continue
        a_mano = manuali.get(nome)
        print(f"Story pubblicata: {item['file']} -> {media_id} | tag: {', '.join(fatti) or 'nessuno'}"
              + (f" | TAG BY HAND in the app: {', '.join(a_mano)}" if a_mano else ""))
        state["queue"].remove(item)
        state_path.write_text(json.dumps(state, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
